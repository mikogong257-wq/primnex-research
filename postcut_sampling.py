"""Exact equal-budget comparison for the published OpenSky UX case. No network."""
from pathlib import Path
import sys, itertools, subprocess, collections, csv, io, hashlib, math
from gap_oracle import outcome, TIMES
from postcut import MUTATIONS,replace,js,read,ROOT

def export(name,cols,rows):
    f=io.StringIO()
    csv.writer(f,lineterminator='\n').writerows([cols.split(),*rows])
    path=ROOT/name
    if sys.argv[1:]==['--write']:path.write_bytes(f.getvalue().encode())
    else:assert f.getvalue().encode()==path.read_bytes(),name
def main():
    assert sys.argv[1:] in ([],['--write'])
    src=read('gap_events.cjs').split('function sweep(')[0]
    # Apply exactly the same isolated changes as postcut.py.

    code="""const out=[];
for (const d of delays) for(let s=0;s<11;s++)for(let w=0;w<10;w++)for(const q of [0,1,5,6,7,8]){
  const [a,b]=exercise(true,s,d,w,q); out.push(a*8+b);
}
process.stdout.write(Buffer.from(out));"""
    grid=list(itertools.product(TIMES,range(11),range(10),(0,1,5,6,7,8)))
    reference=bytes(8*a+b for a,b in (outcome(s,d,w,q,True) for d,s,w,q in grid))
    assert reference==js(src+code)
    masks=[0]*30
    final_masks=[0]*30
    first_masks=[0]*30
    rows=[]; variant_names=list(MUTATIONS)
    for j,(name,(old,new)) in enumerate(MUTATIONS.items()):
        assert old in src
        # Source contains the reference branch too. Replace first cut test
        # or both readiness checks (only the candidate is executed).
        variant=src.replace(old,new,1 if name.startswith('omit_') else -1)
        if name=='second_key':
            variant=replace(variant,'let manual=false;', 'let manual=false,keyCalls=0;')
        if name in ('latch_after_block','lose_cancel','lose_stop'):
            variant=replace(variant,'let manual=false;', 'let manual=false,wasBlocked=false;')
            variant=replace(variant,'if (!wasBlocked && !blocked' if name=='latch_after_block' else 'if (!blocked && !voice', 'if(blocked)wasBlocked=true; '+('if (!wasBlocked && !blocked' if name=='latch_after_block' else 'if (!blocked && !voice'))
        stream=js(variant+code)
        assert len(stream)==len(reference)
        for k,d in enumerate(TIMES):
            lo=k*660
            diffs=[(x,y) for x,y in zip(stream[lo:lo+660],reference[lo:lo+660]) if x!=y]
            first=sum(x//8!=y//8 for x,y in diffs)
            last=sum(x%8!=y%8 for x,y in diffs)
            if diffs:masks[k]|=1<<j
            if first:first_masks[k]|=1<<j
            if last:final_masks[k]|=1<<j
            rows.append([name,d,len(diffs),first,last])
    export('postcut_by_delay.csv','change ms either first final',rows)
    def hist(ms):
        h=collections.Counter()
        for a,b,c,d,e,f in itertools.combinations(ms,6):
            h[(a|b|c|d|e|f).bit_count()]+=1
        assert sum(h.values())==math.comb(30,6)
        return h
    summary=[]
    for tag,m in [('both',masks),('first',first_masks),('final',final_masks)]:
        h=hist(m)
        print(tag,sorted(h.items()),sum(x*n for x,n in h.items())/sum(h.values()))
        for k,v in sorted(h.items()):summary.append([tag,k,v])
        for label,ds in [('coarse',(0,200,400,600,800,1200)),('edges',(199,200,399,400,599,600))]:
            mask=0
            for x in ds:mask|=m[TIMES.index(x)]
            print(tag,label,mask.bit_count(),[n for i,n in enumerate(variant_names) if not mask&(1<<i)])
    export('postcut_sample_hist.csv','observation detected subsets',summary)
    print('delay support',[(n,sum((x>>i)&1 for x in masks)) for i,n in enumerate(variant_names)])
if __name__=='__main__':main()
