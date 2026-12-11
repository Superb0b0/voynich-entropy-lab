"""Local real training geometry replay. No scientific endpoint, no full corpus."""
import ctypes, errno, hashlib, io, json, os, resource, socket, subprocess, sys, tempfile, contextlib, zipfile
from pathlib import Path
import audit_training_replay as audit
EXPECTED={'audit_training_replay.py':'d5896e9e5b894ab2d63cba29ad7eb0c167af3c6d66bb1ca3984821a54e1e6ec4','ZL3b-n.txt':'aba161811f3400c6810d43803f7a3ced5243ea29dd862eeb8c9b1ad144a9e38d','IT2a-n.txt':'44891f0545382e51a09a607d1f62b88dbfb34acb44b4ca7db56001d54b0e1bd3','ZL3b-ref.json':'5bac285b02363fa94d6121463e6e46ca5436fe20a648acea7d9de550a2ce5b7c','IT2a-ref.json':'feb80623ba6bb798dcbd68d39d0358f0a990e11510c005b2895ea98b15b050c2'}
ALLOW='read write close openat newfstatat fstat lseek getdents64 readlinkat statx mmap mprotect munmap brk mremap madvise futex clock_gettime getrandom rt_sigaction rt_sigprocmask rt_sigreturn exit exit_group getuid geteuid getgid getegid getgroups getpid gettid fcntl getcwd pread64 pwrite64'.split()
def need(ok,msg):
 if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def deny(fn,allowed):
 try:fn()
 except OSError as e:need(e.errno in allowed,'unexpected errno');return True
 raise RuntimeError('forbidden operation succeeded')
def sandbox(root):
 lib=ctypes.CDLL('libseccomp.so.2',use_errno=True);libc=ctypes.CDLL(None,use_errno=True)
 lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
 lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
 lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
 lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_release.argtypes=[ctypes.c_void_p]
 ctx=lib.seccomp_init(0x00050000|errno.EPERM);need(bool(ctx),'seccomp init')
 for name in ALLOW:
  nr=lib.seccomp_syscall_resolve_name(name.encode());need(nr>=0 and lib.seccomp_rule_add(ctx,0x7fff0000,nr,0)==0,'seccomp rule')
 os.environ.clear();resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_FSIZE,(65536,65536));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));os.closerange(3,64)
 os.chroot(root);os.chdir('/');os.setgroups([]);os.setgid(65534);os.setuid(65534)
 need(libc.prctl(38,1,0,0,0)==0 and libc.prctl(39,0,0,0,0)==1,'no_new_privs')
 need(lib.seccomp_load(ctx)==0,'seccomp load');lib.seccomp_release(ctx)
def child(root,sentinel):
 sandbox(root)
 checks={'network_ipv4':deny(lambda:socket.socket(socket.AF_INET,socket.SOCK_STREAM),{errno.EPERM}), 'network_ipv6':deny(lambda:socket.socket(socket.AF_INET6,socket.SOCK_STREAM),{errno.EPERM}), 'network_unix':deny(lambda:socket.socket(socket.AF_UNIX,socket.SOCK_STREAM),{errno.EPERM}), 'external_file':deny(lambda:Path(sentinel).read_bytes(),{errno.ENOENT,errno.EACCES}), 'input_read_only':deny(lambda:Path('/input/ZL3b-n.txt').write_bytes(b'x'),{errno.EPERM,errno.EACCES,errno.EROFS}), 'environment_empty':not os.environ, 'unprivileged':os.geteuid()==os.getegid()==65534 and not os.getgroups(), 'fork_denied':deny(os.fork,{errno.EPERM}), 'exec_denied':deny(lambda:os.execve('/nonexistent',['nonexistent'],{}),{errno.EPERM}), 'proc_absent':not Path('/proc').exists()}
 need(all(checks.values()),'isolation')
 key=Path('/input/key').read_bytes();report={};maps={}
 for s in audit.PINS:
  raw=Path('/input/'+s+'-n.txt').read_bytes();ref_raw=Path('/input/'+s+'-ref.json').read_bytes()
  need(sha(raw)==EXPECTED[s+'-n.txt'] and sha(ref_raw)==EXPECTED[s+'-ref.json'],'pins')
  ref=json.loads(ref_raw);cand,st=audit.scan(raw,s,key);diff=audit.compare(ref,cand)
  need(not diff['pairs_symdiff'] and not any(diff[k][j] for k in ('rows','blocks') for j in ('left_only','right_only','changed')),'parity')
  report[s]=st;report[s]['difference']=diff;maps[s]=audit.geometry(cand)
 a,b=maps.values();common=a.keys()&b.keys();exact=[k for k in common if a[k]==b[k] and a[k][0] in ('A','B')]
 report['cross']={'common_blocks':len(common),'exact_AB_blocks':len(exact),'exact_pairs':sum(len(a[k][2]) for k in exact)}
 need(report['cross']=={'common_blocks':548,'exact_AB_blocks':521,'exact_pairs':2241},'cross counts')
 print(json.dumps({'scope':'REAL_TRAINING_GEOMETRY_ONLY','checks':checks,'report':report,'gate_ready':False},sort_keys=True))
def main():
 base=Path(__file__).resolve().parent
 for name,d in EXPECTED.items():need(sha((base/name).read_bytes())==d,'code/input digest mismatch')
 with tempfile.TemporaryDirectory(prefix='w47-real-isolation-') as tmp:
  root=Path(tmp)/'root';root.mkdir();inp=root/'input';inp.mkdir();sentinel=Path(tmp)/'outside.txt';sentinel.write_text('artificial outside data')
  names=['ZL3b-n.txt','IT2a-n.txt','ZL3b-ref.json','IT2a-ref.json','key']; contents={n:(base/n).read_bytes() for n in names}
  for n,b in contents.items():p=inp/n;p.write_bytes(b);p.chmod(0o444)
  inp.chmod(0o555);root.chmod(0o555)
  def run():
   p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',str(root),str(sentinel)],env={'DUMMY_SECRET':'fictional'},stdin=subprocess.DEVNULL,close_fds=True,capture_output=True,timeout=30)
   need(p.returncode==0,'worker exit '+str(p.returncode)+': '+p.stderr.decode()[-1500:]);return p.stdout
  first=run();second=run();need(first==second,'nondeterministic replay');need(all((inp/n).read_bytes()==v for n,v in contents.items()),'input changed');need(sentinel.read_text()=='artificial outside data','outside changed')
  print(first.decode().strip());print('PASS: identical real-data structural replay twice; report SHA256',sha(first))
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='--worker':child(sys.argv[2],sys.argv[3])
 else:main()
