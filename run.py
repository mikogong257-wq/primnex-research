"""Recompute the three studies offline. Use python -B run.py --check."""
import csv,io,json,sys,random,subprocess,hashlib
from collections import Counter,defaultdict
from pathlib import Path
root=Path(__file__).resolve().parent
from experiment import rows,boundaries

def veto(arm):
    assert arm in ['baseline','settle','guarded']
    path=root/('baseline.cjs' if arm=='baseline' else 'guarded.cjs')
    src=path.read_text('utf8')
    if arm=='settle':
        line='if (!voice?.pendingAnswer?.()) return true;'
        assert src.count(line)==1
        src=src.replace(line,'return true; // timing check alone')
    obs=json.loads(subprocess.run(['node','-'],input=src.encode(),stdout=subprocess.PIPE,check=True,timeout=45).stdout)
    assert len(obs)==len(set(tuple(r[:4]) for r in obs))==400
    conf='onset active pending split overlap gap overload'.split()
    retry='retry error yes faint_tick'.split()
    for rate,device,hand,case,held,waiting,fresh,end,released in obs:
        group=('conflict' if case in conf else 'renew' if case in retry else
               'ordinary' if case in ['normal','silent','settled'] else 'other')
        yield dict(arm=arm,hz=rate,gesture=device,manual_only=hand,scenario=case,
                   group=group,held=held,waiting=waiting,fresh=fresh,outcome=end,released=released)

def csvbytes(records):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(records)
    return f.getvalue().encode()

def speech():
    f=root/'mandarin.csv'
    rows=list(csv.DictReader(f.read_text('utf8').splitlines()))
    acc=defaultdict(Counter)
    clusters=defaultdict(Counter)
    keys=set()
    for r in rows:
        split,p,g=[r.pop(k) for k in ['split','phrase','condition']]
        assert split in ('voice','unseen') and g in ('normal-quiet','normal-speech','fast-quiet','fast-speech')
        assert (split,p,g) not in keys
        keys.add((split,p,g))
        z=Counter({k:int(v) for k,v in r.items()})
        n=z['n']
        assert n==(1 if split=='voice' else 3) and all(0<=v<=n for v in z.values())
        assert z['base']+z['gained']-z['lost']==z['candidate']
        assert z['lost']<=z['base']<=n-z['gained']
        for prefix in ('veto','yes'):
            assert max(z[prefix+'_base'],z[prefix+'_candidate'])<=z[prefix+'_n']
        for level in ('all',split,g):acc[level].update(z)
        clusters[split][p]+=z['candidate']-z['base']
    assert len(keys)==224 and [len(clusters[t]) for t in ['voice','unseen']]==[36,20]
    # Percentile interval for a fixed mixture, not a population confidence claim.
    rng=random.Random(27122026)
    sets=[list(clusters[k].values()) for k in ['voice','unseen']]
    boot=sorted(sum(sum(rng.choices(a,k=len(a))) for a in sets) for _ in range(20000))
    pooled=acc['all']
    print('Speech',[(k,v['base'],v['candidate'],v['n']) for k,v in acc.items()])
    print('Gains by phrase', [dict(Counter(a)) for a in sets], '95% percentile range, counts',boot[499],boot[19499])
    assert [pooled[k] for k in ['n','base','candidate','gained','lost','veto_n','veto_base','veto_candidate','yes_n','yes_candidate','literal_base','literal_candidate']]==[384,267,292,25,0,152,84,100,4,0,152,173]
    return dict(counts=dict(acc),bootstrap_count_range=[boot[499],boot[19499]],phrase_deltas=[dict(Counter(a)) for a in sets])

def main():
    if not __debug__:raise SystemExit('Assertions required')
    assert sys.argv[1:] in (['--check'],['--write'])
    def verify(name,data):
        file=root/name
        if sys.argv[1]=='--write':file.write_bytes(data)
        else:assert data==file.read_bytes(),name
    scores=speech()
    obs=[]
    for a in ('baseline','settle','guarded'):
        arm=list(veto(a))
        obs+=arm
        def allowed(group):return sum(r['outcome']=='allow' and r['group']==group for r in arm)
        early=sum(r['scenario']=='early' and r['gesture']=='key' and not r['held'] for r in arm)
        renew=sum(r['group']=='renew' and r['fresh'] and r['outcome']=='allow' for r in arm)
        print(a,allowed('conflict'),early,allowed('ordinary'),renew)
        assert (allowed('conflict'),early,allowed('ordinary'),renew)==(0 if a=='guarded' else 112,8 if a=='baseline' else 0,48,64 if a=='guarded' else 0)
        assert all(r['outcome']!='allow' for r in arm if r['scenario'] in ('cancel','stop','lost','abort','expire','late','foreign','deny_before'))
    verify('veto.csv',csvbytes(obs))
    boundaries()
    grid=list(rows())
    assert len(grid)==384
    for k,expected in [(0,0),(1,64),(3,112)]:
        group=[r for r in grid if r['budget']==k]
        n=sum(r['resolved'] for r in group)
        print('Receipt budget',k,n,len(group),sum(r['post_queries'] for r in group),dict(Counter(r['final'] for r in group)))
        assert n==expected and len(group)==128 and all(r['bodies']==1 for r in group)
    verify('handoff.csv',csvbytes(grid))
    verify('speech.json',(json.dumps(scores,sort_keys=True,indent=2)+'\n').encode())
    print('PASS')
if __name__=='__main__':main()

