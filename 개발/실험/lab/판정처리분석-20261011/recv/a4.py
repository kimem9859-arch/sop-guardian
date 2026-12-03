import csv, os, sys
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
def hist(x, edges):
    h,_=np.histogram(x,edges); return " ".join(f"{int(a)}-{int(b)}:{c}" for a,b,c in zip(edges,edges[1:],h))
E=[0,20,30,35,40,45,50,55,60,70,80,90,100,120,150,300]
for n in sys.argv[1:]:
    d=os.path.join(base,n)
    R=[(float(r["t_recv_ms"]),int(r["recv_seq"])) for r in csv.DictReader(open(d+"/frames.csv")) if r["recv_seq"]]
    tr=np.array([x[0] for x in R]); sq=np.array([x[1] for x in R])
    dt=np.diff(tr); ds=np.diff(sq)
    for k in (1,2):
        x=dt[ds==k]
        print(n[:22],"dseq=%d n=%d med %.1f p10 %.1f p90 %.1f"%(k,len(x),np.median(x),np.percentile(x,10),np.percentile(x,90)))
        print("   ",hist(x,E))
