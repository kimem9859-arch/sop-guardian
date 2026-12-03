import csv, os, sys, glob
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
H=float(os.environ.get("H","3000"))
print("세션 | env n | 밝기 중앙 | 대비 중앙 | 채도 | r(recv,대비) | r(recv,밝기) | r(recv,손ms)")
for n in sys.argv[1:]:
    d=os.path.join(base,n)
    F=[r for r in csv.DictReader(open(d+"/frames.csv"))]
    tr=np.array([float(r["t_recv_ms"]) for r in F]); sq=np.array([int(r["recv_seq"]) for r in F])
    hm=np.array([float(r["hand_ms"] or 0) for r in F])
    E=[r for r in csv.DictReader(open(d+"/env.csv"))]
    rows=[]
    for e in E:
        t=float(e["t_recv_ms"])
        m=np.where((tr>=t-H)&(tr<=t+H))[0]
        if len(m)<10: continue
        i0,i1=m[0],m[-1]
        if tr[i1]-tr[i0]<1.6*H: continue
        rate=(sq[i1]-sq[i0])/((tr[i1]-tr[i0])/1000)
        rows.append((rate,float(e["contrast"]),float(e["brightness"]),float(e["saturation"]),hm[m].mean()))
    A=np.array(rows)
    c=lambda j: np.corrcoef(A[:,0],A[:,j])[0,1]
    print(f"{n[:24]} | {len(A)} | {np.median(A[:,2]):.1f} | {np.median(A[:,1]):.1f} | {np.median(A[:,3]):.1f} | {c(1):.2f} | {c(2):.2f} | {c(4):.2f}")
