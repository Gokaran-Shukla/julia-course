"""Run every runnable example and exercise of the course with a local Julia.

Usage:  python3 tools/check.py [module-prefixes] [block-number]
        python3 tools/check.py            # everything
        python3 tools/check.py 07,19      # modules starting with 07 or 19
        SHOW=1 python3 tools/check.py 19 4  # show the output of block 4 of module 19

Blocks are run as the online runner runs them (one thread, the same error wrapper); exercise
solutions must pass their tests and starters must not.  Needs `julia` (1.11) on the PATH and
a previous `python3 tools/build.py`, which writes docs/assets/check-data.json.
"""
import json, sys, subprocess, base64, re, time, os, tempfile
repo=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d=json.load(open(f'{repo}/docs/assets/check-data.json')); H=open(f'{repo}/assets/harness.jl').read()
pref=sys.argv[1].split(',') if len(sys.argv)>1 else ['']; only=sys.argv[2] if len(sys.argv)>2 else None
FLAGS={}
def wrap(segs):
    lst=",\n".join(f'("{n}", "{base64.b64encode(c.encode()).decode()}")' for n,c in segs)
    return f'''import Base64
let segs = [{lst}]
    files = Set(first.(segs))
    try
        for (name, b) in segs
            include_string(Main, String(Base64.base64decode(b)), name)
        end
    catch err
        e = err isa LoadError ? err.error : err
        flush(stdout); print(stderr, "ERROR: "); showerror(stderr, e); println(stderr)
        for fr in stacktrace(catch_backtrace())[1:min(end,60)]
            f = basename(string(fr.file)); f in files && f != "harness.jl" && println(stderr, "  ", fr.func, " at ", f, ":", fr.line)
        end
        err isa LoadError && println(stderr, "in expression starting at ", err.file, ":", err.line)
        exit(1)
    end
end
'''
def run(segs, flags='', stdin='', tmo=60):
    f=tempfile.mktemp(suffix='.jl'); open(f,'w').write(wrap(segs))
    args=['julia','--startup-file=no']+sum((FLAGS[w] for w in flags.split() if w in FLAGS),[])+[f]
    t=time.time()
    try:
        p=subprocess.run(args,input=stdin,capture_output=True,text=True,timeout=tmo)
        return p.returncode,p.stdout,p.stderr,time.time()-t,False
    except subprocess.TimeoutExpired as e:
        return -1,(e.stdout or b'').decode() if isinstance(e.stdout,bytes) else (e.stdout or ''),'',time.time()-t,True
def verdict(k,code,err,to):
    he='ERROR' in err; hw=bool(re.search('Warning|WARNING',err))
    if to: return 'timed out'
    if k=='': return '' if code==0 and not he and not hw else f'expected clean: code {code}'
    if k=='error': return '' if code!=0 and he else f'expected ERROR: code {code}'
    if k=='warn': return '' if code==0 and hw else f'expected warn: code {code}'
    if k=='exit': return '' if code!=0 and not he else f'expected exit: code {code}'
    return ''
def passes(code,out):
    m=re.search(r'@@CM:END@@(\d+)/(\d+)',out); return code==0 and m and m[1]==m[2] and int(m[2])>0
bad=0
for mid,items in d.items():
    if not any(mid.startswith(p) for p in pref): continue
    for it in items:
        if it['t']=='code':
            if only and str(it['n'])!=only: continue
            c,o,e,t,to=run([['main.jl',it['code']]],it['flags'],it.get('stdin',''))
            v=verdict(it['kind'],c,e,to)
            slow=' SLOW' if t>8 else ''
            print(f"{'FAIL' if v else 'ok'} {mid} b{it['n']} [{it['kind']}{' '+it['flags'] if it['flags'] else ''}] {t:.1f}s{slow} {v}")
            if v or os.environ.get('SHOW'): print('   OUT:',o[-1500:].replace('\n','\n   ')); print('   ERR:',e[-1500:].replace('\n','\n   '))
            bad+=bool(v)
        else:
            if only: continue
            c,o,e,t,to=run([['harness.jl',H],['your_code.jl',it['solution']],['tests.jl',it['tests']]],it['flags'])
            ok=passes(c,o)
            c2,o2,e2,t2,_=run([['harness.jl',H],['your_code.jl',it['starter']],['tests.jl',it['tests']]],it['flags'])
            st=passes(c2,o2)
            print(f"{'ok' if ok and not st else 'FAIL'} {it['eid']} sol {t:.1f}s{' SLOW' if t>8 else ''} {'' if ok else 'SOLUTION FAILS'} {'STARTER PASSES' if st else ''}")
            if not ok: print('   OUT:',o[-1500:]); print('   ERR:',e[-1500:])
            bad+= (not ok) or st
print('failures:',bad)
