"""Deterministic loss schedules over real Sender, Inbox and ReceiptJournal code."""
from itertools import product
from tempfile import TemporaryDirectory
from pathlib import Path
from handoff_demo import CalendarLab, Unavailable, ReceiptJournal

def run(lost,accept,stop,probe,mask,budget):
    with TemporaryDirectory() as d:
        path=Path(d)/'lab.db'
        x=CalendarLab(path)
        start=x.offer(lose_reply=bool(lost))['state']
        assert start==('unknown' if lost else 'pending')
        assert '仅本机保留' not in x.phone.inspect(x.key)
        if probe:
            assert x.check_receipt()['state']=='pending'
        if stop:x.pc.stop_waiting(x.key)
        x.decide(accept=bool(accept))
        expected='accepted' if accept else 'declined'
        calls=0
        for bit in mask[:budget]:
            calls+=1
            if x.check_receipt(lose_reply=bit=='1')['state']==expected:break
        final=x.status()['state']
        persisted=ReceiptJournal(path).history()[0]['state']
        assert final==persisted
        assert final==(expected if '0' in mask[:budget] else 'pending' if probe else start)
        try:x.offer()
        except Unavailable:pass
        else:raise AssertionError("second offer exposed")
        assert x.transcript==[('preview',True)]+[('receipt',False)]*(calls+probe)
        return dict(ack_lost=lost,accept=accept,stop=stop,pre_probe=probe,loss_mask=mask,
                    budget=budget,initial=start,final=final,after_reopen=persisted,
                    resolved=int(final==expected),post_queries=calls,bodies=sum(b for _,b in x.transcript))

def rows():
    for a,b,c,d,i,j in product(range(2),range(2),range(2),range(2),range(8),(0,1,3)):
        yield run(a,b,c,d,format(i,'03b'),j)

def boundaries():
    with TemporaryDirectory() as d:
        x=CalendarLab(Path(d)/'test.db')
        x.offer(lose_reply=True)
        x.seconds=121
        assert x.check_receipt()['state']=='expired'
    with TemporaryDirectory() as d:
        x=CalendarLab(Path(d)/'test.db')
        x.offer(lose_reply=True)
        x.decide(accept=False)
        x.seconds=1801
        try:x.check_receipt()
        except Unavailable:pass
        else:raise AssertionError("expired grant accepted")
        assert x.status()['state']=='unknown'
        assert x.transcript==[('preview',True)]
if __name__=='__main__':
    boundaries()
    print('Boundary checks passed')
    print(run(1,1,1,0,'110',3))

