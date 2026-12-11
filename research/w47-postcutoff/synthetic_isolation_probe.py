#!/usr/bin/env python3
"""Linux root-only synthetic isolation smoke test; no manuscript inputs.
Not a production runner, not authorization, not a proof against a hostile kernel.
Uses chroot, UID/GID drop, no_new_privs and default-deny seccomp.
"""
import ctypes
import errno
import hashlib
import json
import os
import resource
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOW = ('read', 'write', 'close', 'openat', 'newfstatat', 'fstat', 'lseek',
         'getdents64', 'readlinkat', 'statx', 'mmap', 'mprotect', 'munmap',
         'brk', 'mremap', 'madvise', 'futex', 'clock_gettime', 'getrandom',
         'rt_sigaction', 'rt_sigprocmask', 'rt_sigreturn', 'exit', 'exit_group',
         'getuid', 'geteuid', 'getgid', 'getegid', 'getgroups', 'getpid',
         'gettid', 'fcntl', 'getcwd', 'pread64', 'pwrite64')
UID = 65534
FAKE = b'synthetic training bytes only\n'


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def deny(fn, codes):
    try:
        fn()
    except OSError as exc:
        require(exc.errno in codes, 'unexpected denial errno: ' + str(exc.errno))
        return True
    raise RuntimeError('forbidden operation succeeded')


def filter_init():
    lib = ctypes.CDLL('libseccomp.so.2', use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    require(bool(ctx), 'seccomp init failed')
    for name in ALLOW:
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        require(nr >= 0 and lib.seccomp_rule_add(ctx, 0x7fff0000, nr, 0) == 0,
                'seccomp allowlist failed: ' + name)
    return lib, ctx


def child(root, sentinel):
    require(os.geteuid() == 0, 'root required to establish chroot')
    libc = ctypes.CDLL(None, use_errno=True)
    lib, ctx = filter_init()
    os.environ.clear()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    # subprocess launches with close_fds=True; additionally close all non-stdio FDs.
    os.closerange(3, 64)
    os.chroot(root)
    os.chdir('/')
    os.setgroups([])
    os.setgid(UID)
    os.setuid(UID)
    require(libc.prctl(38, 1, 0, 0, 0) == 0, 'no_new_privs failed')
    require(libc.prctl(39, 0, 0, 0, 0) == 1, 'no_new_privs not set')
    require(lib.seccomp_load(ctx) == 0, 'seccomp load failed')
    lib.seccomp_release(ctx)
    checks = {}
    checks['uid_gid_dropped'] = os.getuid() == os.geteuid() == os.getgid() == os.getegid() == UID and os.getgroups() == []
    checks['environment_empty'] = not os.environ
    data = Path('/input/training.txt').read_bytes()
    checks['synthetic_input_integrity'] = hashlib.sha256(data).digest() == hashlib.sha256(FAKE).digest()
    checks['host_file_denied'] = deny(lambda: Path(sentinel).read_bytes(), {errno.ENOENT, errno.EACCES})
    checks['parent_traversal_denied'] = deny(lambda: Path('/../../' + sentinel.lstrip('/')).read_bytes(), {errno.ENOENT, errno.EACCES})
    checks['proc_absent'] = deny(lambda: Path('/proc/self/environ').read_bytes(), {errno.ENOENT, errno.EACCES})
    checks['input_read_only'] = deny(lambda: Path('/input/training.txt').write_bytes(b'changed'), {errno.EACCES, errno.EPERM, errno.EROFS})
    checks['root_not_writable'] = deny(lambda: Path('/unexpected').write_bytes(b'x'), {errno.EACCES, errno.EPERM, errno.EROFS})
    checks['ipv4_socket_denied'] = deny(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), {errno.EPERM})
    checks['ipv6_socket_denied'] = deny(lambda: socket.socket(socket.AF_INET6, socket.SOCK_STREAM), {errno.EPERM})
    checks['unix_socket_denied'] = deny(lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM), {errno.EPERM})
    checks['socketpair_denied'] = deny(socket.socketpair, {errno.EPERM})
    checks['fork_denied'] = deny(os.fork, {errno.EPERM})
    checks['exec_denied'] = deny(lambda: os.execve('/nonexistent', ['nonexistent'], {}), {errno.EPERM})
    checks['privilege_regain_denied'] = deny(lambda: os.setuid(0), {errno.EPERM})
    checks['chroot_escape_denied'] = deny(lambda: os.chroot('/output'), {errno.EPERM})
    Path('/output/result.json').write_text(json.dumps({'scope': 'SYNTHETIC_ONLY', 'checks': checks}, sort_keys=True))
    require(all(checks.values()), 'check failed')


def main():
    if len(sys.argv) == 4 and sys.argv[1] == '--child':
        child(sys.argv[2], sys.argv[3])
        return
    require(sys.platform.startswith('linux') and os.geteuid() == 0, 'Linux root required for local smoke test')
    with tempfile.TemporaryDirectory(prefix='w47-synthetic-') as tmp:
        base = Path(tmp)
        sentinel = base / 'outside-synthetic.txt'
        sentinel.write_bytes(b'fictional outside data')
        root = base / 'root'
        root.mkdir(mode=0o755)
        (root / 'input').mkdir(mode=0o755)
        (root / 'output').mkdir(mode=0o700)
        os.chown(root / 'output', UID, UID)
        f = root / 'input' / 'training.txt'
        f.write_bytes(FAKE)
        f.chmod(0o444)
        (root / 'input').chmod(0o555)
        root.chmod(0o555)
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--child', str(root), str(sentinel)],
                           env={'SYNTHETIC_SECRET': 'dummy'}, close_fds=True, capture_output=True, timeout=15)
        require(p.returncode == 0, 'sandbox child failed: ' + p.stderr.decode(errors='replace'))
        out = root / 'output' / 'result.json'
        report = json.loads(out.read_text())
        require(report['scope'] == 'SYNTHETIC_ONLY' and all(report['checks'].values()), 'invalid report')
        require(f.read_bytes() == FAKE and sentinel.read_bytes() == b'fictional outside data', 'fixture changed')
        report['checks']['output_allowlist'] = sorted(x.name for x in (root / 'output').iterdir()) == ['result.json']
        report['checks']['outside_fixture_unchanged'] = True
        require(all(report['checks'].values()), 'parent checks failed')
        print(json.dumps(report, indent=2, sort_keys=True))
        print('PASS:', len(report['checks']), 'synthetic isolation checks')


if __name__ == '__main__':
    main()
