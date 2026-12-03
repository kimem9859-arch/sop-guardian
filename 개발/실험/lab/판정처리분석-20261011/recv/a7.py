import csv, os, sys
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
for n in sys.argv[1:]:
    R=[r for r in csv.DictReader(open(os.path.join(base,n,"frames.csv")))]
    f=lambda r,k: float(r[k]) if r[k]!="" else 0.0
    rels_det=[];rels_hand=[];inside=0;exp=0;cnt=0
    inside_h=0;exp_h=0
    for a,b in zip(R,R[1:]):
        if int(b["recv_seq"])-int(a["recv_seq"])!=1: continue
        ts=f(a,"t_start_ms"); td=f(a,"t_done_ms")
        d0=ts+f(a,"orient_ms"); d1=d0+f(a,"detect_ms")
        tr=f(b,"t_recv_ms")
        # only arrivals within a's processing span
        if not (ts<=tr<=td): continue
        cnt+=1
        span=td-ts
        rels_det.append((tr-d0))
        if d0<=tr<=d1: inside+=1
        exp+= (d1-d0)/span
    rel=np.array(rels_det)
    h,e=np.histogram(rel,bins=np.arange(-40,101,5))
    print("==",n,"arrivals within prev processing:",cnt," inside detect: %d (%.1f%%) expected if uniform %.1f%%"%(inside,inside/cnt*100,exp/cnt*100))
    print("  rel to detect start(ms): "+" ".join(f"{int(x)}:{c}" for x,c in zip(e,h)))
