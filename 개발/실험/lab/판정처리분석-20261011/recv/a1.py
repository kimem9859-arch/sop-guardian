import csv, json, sys, os, glob, statistics as st
base="/home/pi/sop-project/Rpi5/Demo/measure"
dirs=sorted(glob.glob(base+"/2026*"))+sorted(glob.glob(base+"/폐기/2026*"))
def segs(rows):
    # split on recv_seq gaps/time gaps > 2s
    out=[[rows[0]]]
    for a,b in zip(rows,rows[1:]):
        if b[0]-a[0]>2000: out.append([b])
        else: out[-1].append(b)
    return out
for d in dirs:
    f=d+"/frames.csv"
    if not os.path.exists(f): continue
    rows=[]
    for r in csv.DictReader(open(f)):
        try: rows.append((float(r["t_recv_ms"]), int(r["recv_seq"]), float(r["t_done_ms"]), float(r["t_start_ms"]), float(r["decode_ms"] or 0)))
        except: pass
    if len(rows)<50: continue
    ss=json.load(open(d+"/session.json"))
    ev=[r for r in csv.DictReader(open(d+"/events.csv"))]
    cams=[ (r["t_ms"], r["data"]) for r in ev if r["kind"]=="camera"]
    tot_n=0; tot_t=0
    for s in segs(rows):
        if len(s)<20: continue
        tot_n+=s[-1][1]-s[0][1]; tot_t+=(s[-1][0]-s[0][0])/1000
    proc=len(rows)/((rows[-1][0]-rows[0][0])/1000)
    print(f"{os.path.relpath(d,base):36s} 음성={ss.get('음성')} 전원={ss['입력'].get('안경전원')} recv/s={tot_n/tot_t:6.2f} proc/s={proc:5.2f} dur={tot_t:6.0f}s ncam={len(cams)} {[c[1] for c in cams][:6]}")
