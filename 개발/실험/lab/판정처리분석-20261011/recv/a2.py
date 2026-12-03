import csv, json, sys, os, glob, statistics as st
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
names=sys.argv[1:]
W=float(os.environ.get("W","10"))*1000
for n in names:
    d=os.path.join(base,n)
    R=[]
    for r in csv.DictReader(open(d+"/frames.csv")):
        try:
            R.append(dict(tr=float(r["t_recv_ms"]), seq=int(r["recv_seq"]), ts=float(r["t_start_ms"]), td=float(r["t_done_ms"]),
                dec=float(r["decode_ms"] or 0), det=float(r["detect_ms"] or 0), hand=float(r["hand_ms"] or 0),
                tool=(r["tool_ms"]!=""), toolms=float(r["tool_ms"] or 0)))
        except Exception as e: pass
    tr=np.array([x["tr"] for x in R]); seq=np.array([x["seq"] for x in R])
    proc=np.array([x["dec"]+x["td"]-x["ts"] for x in R])
    tool=np.array([x["tool"] for x in R]); hand=np.array([x["hand"] for x in R]); det=np.array([x["det"] for x in R])
    dseq=np.diff(seq); dt=np.diff(tr)
    # per processed-frame stats
    print("==",n, "N",len(R))
    print(" dseq hist", {k:int((dseq==k).sum()) for k in range(0,6)}, ">5",int((dseq>5).sum()))
    print(" proc ms med/p90", np.median(proc).round(1), np.percentile(proc,90).round(1), " det med",np.median(det).round(1)," hand med",np.median(hand).round(1))
    # implied per-frame recv interval for dseq==1: dt between consecutive received
    # window analysis
    t0=tr[0]; rows=[]
    k=0
    while t0+W<=tr[-1]:
        m=(tr>=t0)&(tr<t0+W)
        idx=np.where(m)[0]
        if len(idx)>5:
            i0,i1=idx[0],idx[-1]
            if tr[i1]-tr[i0]>0.8*W:
                rate=(seq[i1]-seq[i0])/((tr[i1]-tr[i0])/1000)
                prate=(i1-i0)/((tr[i1]-tr[i0])/1000)
                busy=proc[idx].sum()/W
                rows.append((rate,prate,np.mean(proc[idx]),tool[idx].mean(),np.mean(hand[idx]),busy))
        t0+=W
    A=np.array(rows)
    print(" windows",len(A)," recv rate med %.2f p10 %.2f p90 %.2f min %.2f max %.2f"%(np.median(A[:,0]),np.percentile(A[:,0],10),np.percentile(A[:,0],90),A[:,0].min(),A[:,0].max()))
    for j,nm in [(1,"proc_rate"),(2,"proc_ms"),(3,"tool_frac"),(4,"hand_ms"),(5,"busy")]:
        c=np.corrcoef(A[:,0],A[:,j])[0,1]
        print("  corr recv_rate vs %-9s r=%.2f"%(nm,c))
    # tool on vs off windows
    on=A[A[:,3]>0.5,0]; off=A[A[:,3]<0.05,0]
    if len(on) and len(off): print("  tool-on windows recv %.2f (n=%d) vs off %.2f (n=%d)"%(np.median(on),len(on),np.median(off),len(off)))
