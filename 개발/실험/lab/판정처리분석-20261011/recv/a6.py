import csv, glob, os
import numpy as np
base=os.path.expanduser("~/lab/화면검사")
allb=[];alld=[]
for d in sorted(glob.glob(base+"/2026*")):
    f=d+"/times.csv"
    if not os.path.exists(f): continue
    R=list(csv.DictReader(open(f)))
    t=np.array([float(r["t_sec"]) for r in R])*1000; b=np.array([int(r["jpeg_bytes"]) for r in R])/1024
    host=open(d+"/host.txt").read().split()[0] if os.path.exists(d+"/host.txt") else "?"
    dt=np.diff(t); bb=b[1:]
    # fraction of long gaps (>60ms = skipped sensor frame)
    print("%-26s %s n=%4d KB med %.1f fps %.2f  gap>60ms %.1f%%  mean dt %.1f"%(os.path.basename(d),host,len(t),np.median(b),(len(t)-1)/((t[-1]-t[0])/1000),(dt>60).mean()*100,dt.mean()))
    if host=="192.168.1.9": allb+=list(bb); alld+=list(dt)
allb=np.array(allb); alld=np.array(alld)
for lo,hi in [(15,20),(20,23),(23,25),(25,27),(27,28.5),(28.5,30),(30,35),(35,60)]:
    m=(allb>=lo)&(allb<hi)
    if m.sum()>5: print("KB %4.1f-%4.1f n=%4d mean dt %.1f ms (=%.1f fps) gap>60 %.1f%%"%(lo,hi,m.sum(),alld[m].mean(),1000/alld[m].mean(),(alld[m]>60).mean()*100))
