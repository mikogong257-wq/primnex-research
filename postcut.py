"""Bounded tests for OpenSky UX. Standard library only. See README.md."""
import csv, hashlib, io, subprocess, sys, itertools
from pathlib import Path
from collections import Counter
from gap_oracle import TIMES, outcome

ROOT=Path(__file__).resolve().parent
if not __debug__:raise SystemExit('Do not use -O')
def js(source):
    return subprocess.check_output(['node','-'],input=source.encode(),cwd=ROOT,timeout=90)
def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def read(s):return (ROOT/s).read_text('utf8')
def table(n,header,rows):
    f=io.StringIO()
    w=csv.writer(f,lineterminator='\n')
    w.writerow(header.split())
    w.writerows(rows)
    data=f.getvalue().encode()
    path=ROOT/('postcut_'+n)
    if sys.argv[1:]==['--write']:path.write_bytes(data)
    else:assert path.read_bytes()==data,n
    print(n,len(rows),'rows verified')
def veto():
    import json
    records=list(csv.DictReader(io.StringIO(read('veto.csv'))))
    output=[]
    for arm in ['baseline','settle','guarded']:
        code=read(('baseline' if arm=='baseline' else 'guarded')+'.cjs')
        if arm=='settle':code=replace(code,'if (!voice?.pendingAnswer?.()) return true;','return true;')
        rows=json.loads(js(code))
        subset=[r for r in records if r['arm']==arm]
        assert len(set(tuple(r[:4]) for r in rows))==400==len(subset)
        for a,b in zip(rows,subset):
            assert list(map(str,a))==[b[f] for f in 'hz gesture manual_only scenario held waiting fresh outcome released'.split()]
        for g in ['conflict','renew','ordinary']:
            sub=[r for r in subset if r['group']==g]
            output.append([arm,g,len(sub),sum(r['outcome']=='allow' for r in sub),sum(r['outcome']=='no' for r in sub),sum(int(r['fresh']) for r in sub)])
    table('pending.csv','arm group n allow refuse fresh',output)

def dense():
    # One active cut, panel ready, speech cleared. Only change the post-cut rule.
    src=read('gap_events.cjs').split('function sweep(')[0]
    src=replace(src,'(key || !(performance.now() - cutAt >= settle))','((key && lock) || performance.now() - cutAt < lag)')
    lags=[0,100,200,300,399,400,401,500,600,800,1000,1201]
    run="""
const arr=[];
for(const lock of [false,true])for(const lag of LAGS){
  // Pass parameters explicitly, preserving the original virtual clock.
  for(let d=0;d<=1200;d++)for(const q of [0,1,5,6,7,8]){
    const [a,b]=exercise(true,3,d,0,q,lock,lag);
    arr.push(8*a+b);
  }
}
process.stdout.write(Buffer.from(arr));
""".replace('LAGS',str(lags))
    stream=iter(js(replace(src,'delay,scene,seq){','delay,scene,seq,lock,lag){')+run))
    rows=[]
    intervals=[]
    for lock,lag in itertools.product([False,True],lags):
        counts=Counter()
        traces={q:[] for q in (0,1,5,6,7,8)}
        for d in range(1201):
            single=int(d>=lag)
            key=single*(not lock)
            retry=int(d+801>=lag)
            for q,expected in [(0,(single,single)),(1,(key,key)),(5,(key,retry*(not lock))),(6,(key,retry)),(7,(single,1 if single else 2)),(8,(key,1 if key else 3))]:
                a,b=divmod(next(stream),8)
                assert (a,b)==expected,(lock,lag,d,q,a,b,expected)
                traces[q].append((a,b))
                counts['early']+=q==0 and d<400 and a==1
                counts['lost']+=q==0 and d>=400 and a!=1
                counts['late_key']+=q==1 and d>=400 and a==1
                counts['repeat']+=q==5 and b==1
                counts['retry']+=q==6 and a==0 and b==1
                counts['cancel']+=q==7 and d<400 and b==2
                counts['stop']+=q==8 and b==3
        for q,events in traces.items():
            start=0
            for pair,group in itertools.groupby(events):
                end=start+len(list(group))
                intervals.append([int(lock),lag,q,start,end-1,*pair])
                start=end
        rows.append([int(lock),lag,*[counts[k] for k in 'early lost late_key repeat retry cancel stop'.split()]])
    assert next(stream,None) is None
    table('sweep.csv','lock lag early lost late_key repeat retry cancel stop',rows)
    table('ranges.csv','lock lag sequence first_ms last_ms first_status last_status',intervals)

# Each isolated change applies to the candidate only. The event alphabet is fixed.
MUTATIONS={
'omit_activity':('this.speech.active || this.speech.loud || this.inFlight;', 'this.speech.loud || this.inFlight;'),
'omit_onset':('this.speech.active || this.speech.loud || this.inFlight;', 'this.speech.active || this.inFlight;'),
'omit_decoder':('this.speech.active || this.speech.loud || this.inFlight;', 'this.speech.active || this.speech.loud;'),
'count_silence':('if (cut) this.lastCutAt','if (true) this.lastCutAt'),
'first_cut_only':('if (cut) this.lastCutAt','if (cut && this.lastCutAt===undefined) this.lastCutAt'),
'late_one':('cutAt >= settle','cutAt > settle'),
'early_one':('cutAt >= settle','cutAt >= settle-1'),
'key_as_click':('key || !(performance','false || !(performance'),
'block_all':('key || !(performance','true || !(performance'),
'ignore_pending':('!blocked && !voice?.pendingAnswer?.()', '!blocked'),
'ignore_read':('!ready || !read ||','!ready ||'),
'display_one':('ready < settle','ready <= settle'),
'deadline_one':('performance.now() < expiresAt','performance.now() <= expiresAt'),
# Exploratory additions after reviewing the first 13 cases
'second_key':('key || !(performance', '(key && ++keyCalls===1) || !(performance'),
'latch_after_block':('if (!blocked && !voice?.pendingAnswer?.())','if (!wasBlocked && !blocked && !voice?.pendingAnswer?.())'),
'lose_stop':('if (answer === "stop") {','if (wasBlocked && answer==="stop") return; if (answer === "stop") {'),
'lose_cancel':('if (answer === "stop") {','if (wasBlocked && answer===false) return; if (answer === "stop") {'),
}
def mutants():
    src=read('gap_events.cjs').split('function sweep(')[0]
    program="""
const out=[];
for(let s=0;s<11;s++) for(const d of delays) for(let w=0;w<10;w++) for(let q=0;q<10;q++){
  const [a,b]=exercise(true,s,d,w,q);out.push(8*a+b);
}
process.stdout.write(Buffer.from(out));
"""
    grid=list(itertools.product(range(11),TIMES,range(10),range(10)))
    expected=bytes(8*a+b for a,b in (outcome(*x,True) for x in grid))
    assert js(src+program)==expected
    # Smaller suites are projections of the same measured traces.
    suites=[lambda s,d,w,q:w==0 and s in (0,1) and q in (0,1),
            lambda s,d,w,q:w==0 and s==3 and q in (0,1),
            lambda s,d,w,q:w==0 and s in (1,2,3,4,8,9) and q in (0,1),
            lambda s,d,w,q:w==0 and q in (0,1),
            lambda s,d,w,q:q in (0,1),
            lambda *x:True,
            lambda s,d,w,q:d in (0,200,400,600,800,1200) and q in (0,1,5,6,7,8),
            lambda s,d,w,q:d in (199,200,399,400,599,600) and q in (0,1,5,6,7,8)]
    masks=[[i for i,x in enumerate(grid) if f(*x)] for f in suites]
    out=[];examples=[]
    for name,(old,new) in MUTATIONS.items():
        assert old in src
        # Source contains the reference branch too. Replace first cut test
        # or both readiness checks (only the candidate is executed).
        variant=src.replace(old,new,1 if name.startswith('omit_') else -1)
        if name=='second_key':
            variant=replace(variant,'let manual=false;', 'let manual=false,keyCalls=0;')
        if name in ('latch_after_block','lose_cancel','lose_stop'):
            variant=replace(variant,'let manual=false;', 'let manual=false,wasBlocked=false;')
            variant=replace(variant,'if (!wasBlocked && !blocked' if name=='latch_after_block' else 'if (!blocked && !voice', 'if(blocked)wasBlocked=true; '+('if (!wasBlocked && !blocked' if name=='latch_after_block' else 'if (!blocked && !voice'))
        stream=js(variant+program)
        assert len(stream)==len(expected)
        diffs=[sum(stream[i]!=expected[i] for i in m) for m in masks]
        out.append([name,*diffs])
        for i,v in enumerate(stream):
            if v!=expected[i]:
                examples.append([name,*grid[i],*divmod(expected[i],8),*divmod(v,8)])
                break
    hdr='ordinary one_cut histories all_audio all_panels full coarse edges'
    table('mutants.csv','change '+hdr,out)
    table('witnesses.csv','change stream delay panel sequence expected_first expected_final actual_first actual_final',examples)
    table('coverage.csv','suite schedules initial added total',[[k,len(m),sum(r[i+1]>0 for r in out[:13]),sum(r[i+1]>0 for r in out[13:]),len(out)] for i,(k,m) in enumerate(zip(hdr.split(),masks))])

if __name__=='__main__':
    assert sys.argv[1:] in ([],['--write'])
    for line in read('postcut_input.sha256').splitlines():
        h,f=line.split()
        assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f
    subprocess.run([sys.executable,'-B',str(ROOT/'check_gap.py')],check=True)
    veto()
    dense()
    mutants()

