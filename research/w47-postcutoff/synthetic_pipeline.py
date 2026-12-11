#!/usr/bin/env python3
"""Synthetic end-to-end harness, NOT a scientific runner or authorization.
The only accepted data are the deterministic artificial fixtures below.
Linux root and libseccomp are required in a disposable test environment.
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

import reconcile_geometry as geo
import snapshot_guard as guard
import synthetic_isolation_probe as iso

RUN = '123'
HEAD = 'a' * 40
SCOPE = 'TRAINING_ONLY_TWO_TRANSCRIPTIONS'
CASES = ('valid', 'changed_data', 'rewritten_manifest', 'extra_file',
         'wrong_run', 'wrong_head', 'wrong_receipt')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def fixture():
    def rows(page, n, lang):
        return [dict(page=page, locus=str(i), lang=lang, starts=i == 0,
                     ends=i == n - 1) for i in range(n)]
    old = rows('synthetic-a', 4, 'A') + rows('synthetic-b', 3, 'B')
    raw = [['synthetic-a', ['0', '1', '2', '3']], ['synthetic-b', ['0', '1', '2']]]
    return dict(zip(guard.NAMES, (encode(raw), encode(old))))


def pins():
    return {name: {'original_sha256': guard.digest(b'fictional source ' + name.encode()),
                   'training_sha256': guard.digest(data)} for name, data in fixture().items()}


def manifest_for(data):
    return {'scope': SCOPE, 'protected_contents_exported': False,
            'scientific_test_executed': False,
            'source': {name: dict(pins()[name], training_sha256=guard.digest(body),
                                  training_bytes=len(body)) for name, body in data.items()}}


def receipt_for(manifest):
    return encode({'schema': 1, 'scope': SCOPE, 'run_id': RUN, 'head': HEAD,
                   'manifest_sha256': guard.digest(manifest)})


def enter(root):
    require(os.geteuid() == 0, 'root required')
    lib, ctx = iso.filter_init()
    libc = ctypes.CDLL(None, use_errno=True)
    os.environ.clear()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    # subprocess close_fds closes inherited descriptors before loading the worker.
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.closerange(3, 64)
    os.chroot(root)
    os.chdir('/')
    os.setgroups([])
    os.setgid(iso.UID)
    os.setuid(iso.UID)
    require(libc.prctl(38, 1, 0, 0, 0) == 0, 'no_new_privs failed')
    require(libc.prctl(39, 0, 0, 0, 0) == 1, 'no_new_privs not set')
    require(lib.seccomp_load(ctx) == 0, 'seccomp failed')
    lib.seccomp_release(ctx)


def worker(root, case, sentinel):
    require(case in CASES, 'unknown fixture')
    trusted = pins()
    expected_receipt = receipt_for(encode(manifest_for(fixture())))
    enter(root)
    require(os.geteuid() == iso.UID and not os.environ, 'worker environment unsafe')
    require(iso.deny(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), {errno.EPERM}), 'network')
    require(iso.deny(lambda: Path(sentinel).read_bytes(), {errno.ENOENT, errno.EACCES}), 'external file')
    require(iso.deny(lambda: Path('/snapshot/data/' + guard.NAMES[0]).write_bytes(b'x'),
                     {errno.EACCES, errno.EPERM, errno.EROFS}), 'input write')
    raw_receipt = Path('/receipt.json').read_bytes()
    try:
        data = guard.validate_snapshot('/snapshot', raw_receipt, guard.digest(expected_receipt), trusted,
                                       '124' if case == 'wrong_run' else RUN,
                                       'b'*40 if case == 'wrong_head' else HEAD)
    except guard.Rejected:
        return 23  # no geometry call, no output
    require(case == 'valid', 'invalid fixture passed guard')
    structural = [(page, tuple(loci)) for page, loci in guard.strict_json(data[guard.NAMES[0]])]
    historical = geo.historical_blocks(guard.strict_json(data[guard.NAMES[1]]))
    result = geo.reconcile(structural, historical)
    Path('/output/result.json').write_bytes(encode({'scope': 'SYNTHETIC_ONLY', 'geometry': result}))
    return 0


def run_case(case):
    with tempfile.TemporaryDirectory(prefix='w47-integrated-') as tmp:
        base = Path(tmp)
        sentinel = base / 'outside.txt'
        sentinel.write_bytes(b'fictional outside data')
        root = base / 'root'
        root.mkdir()
        for path in ('snapshot', 'snapshot/data', 'snapshot/report', 'output'):
            (root / path).mkdir(mode=0o755)
        (root / 'output').chmod(0o700)
        os.chown(root / 'output', iso.UID, iso.UID)
        data = fixture()
        original_manifest = encode(manifest_for(data))
        if case in ('changed_data', 'rewritten_manifest'):
            data[guard.NAMES[0]] = b'changed artificial fixture'
        manifest = encode(manifest_for(data)) if case == 'rewritten_manifest' else original_manifest
        receipt = receipt_for(manifest)
        if case == 'wrong_receipt':
            receipt += b' '
        files = {'snapshot/data/' + name: body for name, body in data.items()}
        files.update({'snapshot/report/input-manifest.json': manifest, 'receipt.json': receipt})
        if case == 'extra_file':
            files['snapshot/data/extra.txt'] = b'fictional extra'
        for path, body in files.items():
            file = root / path
            file.write_bytes(body)
            file.chmod(0o444)
        for path in ('snapshot/data', 'snapshot/report', 'snapshot', ''):
            (root / path).chmod(0o555)
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker',
                               str(root), case, str(sentinel)], env={'DUMMY_SECRET': 'dummy'},
                              stdin=subprocess.DEVNULL, close_fds=True, capture_output=True, timeout=15)
        require(proc.returncode == (0 if case == 'valid' else 23),
                f'{case}: unexpected exit {proc.returncode}: {proc.stderr.decode(errors="replace")}')
        require(all((root / p).read_bytes() == v for p, v in files.items()), 'fixture mutated')
        require(sentinel.read_bytes() == b'fictional outside data', 'outside fixture mutated')
        outputs = list((root / 'output').iterdir())
        if case != 'valid':
            require(not outputs, 'rejected input produced output')
            return None
        require([p.name for p in outputs] == ['result.json'] and not outputs[0].is_symlink(), 'unexpected output')
        expected = {'scope': 'SYNTHETIC_ONLY', 'geometry': {'structural': 2, 'historical': 1,
                    'exact': 1, 'structural_only': 1, 'historical_only': 0,
                    'historical_only_reasons': {}, 'status': 'GEOMETRY_AUDIT_ONLY_NOT_GATE_EVIDENCE'}}
        require(outputs[0].read_bytes() == encode(expected), 'unexpected geometry or output schema')
        return outputs[0].read_bytes()


def main():
    if len(sys.argv) == 5 and sys.argv[1] == '--worker':
        return worker(*sys.argv[2:])
    require(len(sys.argv) == 1 and sys.platform.startswith('linux') and os.geteuid() == 0,
            'run only in disposable Linux root environment; no inputs accepted')
    results = {case: run_case(case) for case in CASES}
    require(results['valid'] == run_case('valid'), 'non-deterministic output')
    print(json.dumps({'scope': 'SYNTHETIC_ONLY', 'cases': {case: 'PASS' for case in CASES},
                      'deterministic_replay': True, 'result_sha256': hashlib.sha256(results['valid']).hexdigest()},
                     sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
