"""Independent conditions for bounded virtual hand/voice interruptions. No app code."""
import hashlib

TIMES=(0,1,19,20,21,159,160,161,199,200,201,379,380,381,398,399,400,401,419,420,421,599,600,601,799,800,801,1199,1200,1201)
CLEAR={0,1}
CUT={2,3,4,6,8,9}
BUSY={5,7,10}


def outcome(s,d,w,q,protect):
    # Compute first answer eligibility and the earliest further eligible
    # instant directly. Do not execute an event handler or a timer.
    if w==8:return 0,0
    if w in (6,7):return 4,4
    if q==4:return 0,0
    if q==2:return 2,2
    if q==3:return 3,3
    settle=int(w==3)
    never=w in (1,2) or s in BUSY
    keyed=q in (1,5,6,8)
    if protect and s in CUT:
        settle=max(settle,(600 if s==9 and d>=200 else 400)-d)
    value=5 if w in (4,5) else 1
    blocked_key=protect and s in CUT
    if not never and not settle and not (keyed and blocked_key):return value,value
    if q==7:return 0,2
    if q==8:return 0,3
    if never:return 0,0
    ok=(q==5 and not blocked_key and settle<=801) or (q==6 and settle<=801) or (q==9 and settle<=400)
    return 0,value if ok else 0


def predict(protect):
    stream=bytearray()
    hist=[0]*6
    positive=held=after=new=usual=illegal=refuse=0
    for s in range(11):
        for d in TIMES:
            at_risk=d<400 or s==9 and 400<=d<600
            for w in range(10):
                for q in range(10):
                    start,final=outcome(s,d,w,q,protect)
                    stream.append(start*8+final)
                    hist[final]+=1
                    if not w and s in CUT:
                        positive+=int(q in (0,1) and at_risk and start==1)
                        held+=int(q==5 and final==1)
                        after+=int(q==0 and not at_risk and start==1)
                        new+=int(q==6 and not start and final==1)
                        refuse+=int((q==7 and at_risk and final==2) or (q==8 and final==3))
                    usual+=int(not w and s in CLEAR and q in (0,1) and final==1)
                    illegal+=int((start==1 or final==1) and (q in (2,3,4) or s in BUSY or
                        w in (1,2,4,5,6,7,8) or w==3 and start==1))
    return dict(n=len(stream),trace=hashlib.sha256(stream).hexdigest(),counts=hist,early=positive,
                repeat=held,ordinary=usual,later=after,fresh=new,refused=refuse,bad=illegal)


def evaluate():
    return [predict(False),predict(True)]
