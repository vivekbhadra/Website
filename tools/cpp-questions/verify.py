"""Compile and run every test in a batch. Usage: python3 -I verify.py [--repeat N] <batch_dir>

--repeat N runs every test N times and passes it only if all N runs pass; use it
(for example --repeat 5) for batches with threads, where a test can be timing-sensitive.

Test modes (tuple: (mode, source, expected[, "-std=c++NN"])):
  out        run; stdout must equal expected and exit code 0
  outndebug  as out, compiled with -DNDEBUG
  fail       must fail to compile
  failpedantic must fail to compile with -pedantic-errors (GCC extension otherwise)
  linkfail   must fail with an undefined reference
  link2      source is a header included by two TUs; link must fail with expected text
  link2ok    as link2, but the link must succeed
  warn       compiles with -Wall; stderr must contain expected (e.g. a flag name)
  warnx      as warn, with -Wall -Wextra
  nowarn     compiles with -Wall -Wextra and produces no warning at all (expected ignored)
  nowarnwall compiles with -Wall alone and produces no warning at all (expected ignored)
  asan       AddressSanitizer report must contain expected
  asanret    as asan, with detect_stack_use_after_return=1
  asan20     as asan, forced to -std=c++20
  ub         UBSan must report a runtime error
  tsan       ThreadSanitizer must report a data race
  tsanok     ThreadSanitizer must report no warning at all
  debugfail  libstdc++ debug mode (-D_GLIBCXX_DEBUG) must abort
  assertfail libstdc++ assertions (-D_GLIBCXX_ASSERTIONS) must abort
  abort      must terminate (std::terminate), handler output must not appear
  segv       must die with SIGSEGV
  valgrind   run under Valgrind Memcheck; its report must contain expected
  valgrindok run under Valgrind Memcheck; it must report 0 errors
"""
import subprocess, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import load

STD = {'C++23+': '-std=c++23', 'C++20+': '-std=c++20', 'C++17+': '-std=c++17', 'C++14+': '-std=c++14'}

def sh(cmd, env=None, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)

def run(mode, src, exp, std):
    d = tempfile.mkdtemp(); f = os.path.join(d, 't.cpp'); open(f, 'w').write(src); exe = os.path.join(d, 't')
    fl = std if std.startswith('-std') else STD.get(std, '-std=c++11')
    if mode == 'asan20' or 'ranges' in src or '<compare>' in src: fl = '-std=c++20'
    base = ['g++', fl, '-O1', '-Wall', '-pthread', f, '-o', exe]
    if mode in ('fail', 'failpedantic'):
        if mode == 'failpedantic': base.insert(2, '-pedantic-errors')
        r = sh(base); return r.returncode != 0, ''
    if mode == 'linkfail':
        r = sh(base); return r.returncode != 0 and 'undefined reference' in r.stderr, r.stderr[-300:]
    if mode in ('link2', 'link2ok'):
        open(os.path.join(d, 'config.h'), 'w').write(src)
        open(os.path.join(d, 'a.cpp'), 'w').write('#include "config.h"\nint main(){}\n')
        open(os.path.join(d, 'b.cpp'), 'w').write('#include "config.h"\nint fb(){return 0;}\n')
        r = sh(['g++', fl, os.path.join(d, 'a.cpp'), os.path.join(d, 'b.cpp'), '-o', exe])
        return ((r.returncode != 0 and exp in r.stderr) if mode == 'link2' else r.returncode == 0), r.stderr[-300:]
    if mode in ('nowarn', 'nowarnwall'):
        if mode == 'nowarn': base.insert(2, '-Wextra')
        base = base[:-2] + ['-c', '-o', exe + '.o']
        r = sh(base); return r.returncode == 0 and 'warning' not in r.stderr, r.stderr[-400:]
    if mode in ('warn', 'warnx'):
        if mode == 'warnx': base.insert(2, '-Wextra')
        base = base[:-2] + ['-c', '-o', exe + '.o']
        r = sh(base); return exp in r.stderr and r.returncode == 0, r.stderr[-400:]
    env = None
    if mode in ('asan', 'asan20', 'asanret'): base[3:3] = ['-fsanitize=address', '-g', '-O0']
    if mode == 'asanret': env = dict(os.environ, ASAN_OPTIONS='detect_stack_use_after_return=1')
    if mode == 'ub': base[3:3] = ['-fsanitize=undefined', '-g', '-O0']
    if mode in ('tsan', 'tsanok'): base[3:3] = ['-fsanitize=thread', '-g', '-O1']
    if mode == 'debugfail': base.insert(2, '-D_GLIBCXX_DEBUG')
    if mode == 'assertfail': base.insert(2, '-D_GLIBCXX_ASSERTIONS')
    if mode == 'outndebug': base.insert(2, '-DNDEBUG')
    if mode == 'segv': base[3] = '-O0'
    if mode in ('valgrind', 'valgrindok'): base[2:3] = ['-O0', '-g']
    r = sh(base)
    if r.returncode != 0: return False, r.stderr[:600]
    if mode in ('valgrind', 'valgrindok'):
        p = sh(['valgrind', '--tool=memcheck', '--error-exitcode=99', exe])
        if mode == 'valgrind': return exp in p.stderr and p.returncode == 99, p.stderr[-400:]
        return 'ERROR SUMMARY: 0 errors' in p.stderr and p.returncode == 0, p.stderr[-400:]
    p = sh((['setarch', '-R'] if mode in ('tsan', 'tsanok') else []) + [exe], env=env)
    if mode in ('out', 'outndebug'): return p.stdout == exp and p.returncode == 0, repr(p.stdout) + p.stderr[:200]
    if mode in ('asan', 'asan20', 'asanret'): return exp in p.stderr, p.stderr[:300]
    if mode == 'ub': return 'runtime error' in p.stderr, p.stderr[:200]
    if mode == 'tsan': return 'data race' in p.stderr, p.stderr[:200]
    if mode == 'tsanok': return p.returncode == 0 and 'ThreadSanitizer' not in p.stderr, p.stderr[:200]
    if mode in ('debugfail', 'assertfail'): return p.returncode != 0 and ('Error' in p.stderr or 'Assertion' in p.stderr), p.stderr[:200]
    if mode == 'abort': return p.returncode != 0 and 'caught' not in p.stdout and 'terminate' in p.stderr, p.stderr[:200]
    if mode == 'segv': return p.returncode == -11, str(p.returncode)
    return False, 'unknown mode ' + mode

def main():
    args = sys.argv[1:]; repeat = 1
    if args[0] == '--repeat': repeat = int(args[1]); args = args[2:]
    Q = load(args[0]); ok = True; untested = 0
    for i, x in enumerate(Q):
        t = x['test']; tag = f"{i:02d} {x['category']}: {x['prompt'][:55]}"
        if t is None:
            untested += 1; print(tag, '| NO TEST (must be justified from the standard/docs)'); continue
        for tt in (t if isinstance(t, list) else [t]):
            m, s, e = tt[:3]; std = tt[3] if len(tt) > 3 else x['standard']
            for attempt in range(repeat):
                try: good, info = run(m, s, e, std)
                except subprocess.TimeoutExpired: good, info = False, 'timeout'
                if not good:
                    if repeat > 1: info = f'(failed on run {attempt + 1} of {repeat}) ' + info
                    break
            print(tag, '|', m, 'PASS' if good else 'FAIL', '' if good else info); ok &= good
    print(f"{len(Q)} questions, {untested} without tests" + (f", every test run {repeat} times" if repeat > 1 else ''))
    print('ALL PASS' if ok else 'FAILURES'); sys.exit(0 if ok else 1)

main()
