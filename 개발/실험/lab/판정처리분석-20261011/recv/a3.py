import csv, os, glob, json
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
for d in sorted(glob.glob(base+"/2026*"))+sorted(glob.glob(base+"/폐기/2026*")):
    vf=d+"/voice_events.csv"
    if not os.path.exists(vf) or not os.path.exists(d+"/frames.csv"): continue
    V=list(csv.DictReader(open(vf)))
    ps=[(float(r["t_ms"]),r["kind"],r["data"]) for r in V if r["kind"] in("play_start","play_end")]
    ps.sort()
    if not ps: 
        from collections import Counter
        print(os.path.basename(d), "no play", dict(Counter(r['kind'] for r in V))); continue
    R=[(float(r["t_recv_ms"]),int(r["recv_seq"])) for r in csv.DictReader(open(d+"/frames.csv")) if r["recv_seq"]]
    tr=np.array([x[0] for x in R]); sq=np.array([x[1] for x in R])
    # intervals of play
    ivs=[]; cur=None
    for t,k,_ in ps:
        if k=="play_start": cur=t
        elif k=="play_end" and cur is not None: ivs.append((cur,t)); cur=None
    inplay=np.zeros(len(tr)-1,bool)
    mid=(tr[1:]+tr[:-1])/2
    for a,b in ivs: inplay|=(mid>=a)&(mid<=b)
    dt=np.diff(tr)/1000; ds=np.diff(sq)
    ok=dt<2
    r_in=ds[inplay&ok].sum()/dt[inplay&ok].sum() if (inplay&ok).any() else float('nan')
    r_out=ds[~inplay&ok].sum()/dt[~inplay&ok].sum()
    print(os.path.basename(d), "plays",len(ivs),"play_sec %.1f"%dt[inplay&ok].sum(), "recv in-play %.2f out %.2f"%(r_in,r_out))
