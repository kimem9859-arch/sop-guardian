import csv, os, glob
import numpy as np
base="/home/pi/sop-project/Rpi5/Demo/measure"
for d in sorted(glob.glob(base+"/2026*"))+sorted(glob.glob(base+"/폐기/2026*")):
    f=d+"/frames.csv"
    if not os.path.exists(f): continue
    R=list(csv.DictReader(open(f)))
    if len(R)<50: continue
    inact=[r for r in R if r["detect_ms"]==""]
    # first rows: time from connect to first processed
    ev=list(csv.DictReader(open(d+"/events.csv")))
    con=[float(r["t_ms"]) for r in ev if r["kind"]=="camera" and "connected" in r["data"]]
    first=R[0]
    print(os.path.basename(d), "rows",len(R),"inactive",len(inact), "first frame t-con %.0fms seq %s"%(float(first["t_recv_ms"])-con[0], first["recv_seq"]) if con else "")
