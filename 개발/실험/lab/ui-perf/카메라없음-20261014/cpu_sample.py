"""프로세스(스레드별) CPU 표본 — 사용: cpu_sample.py <pid> <초> <이름표> → 스레드 이름별 CPU% (코어 1개 = 100%)"""
import os, sys, time, json
pid, sec, tag = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
HZ = os.sysconf("SC_CLK_TCK")
def snap():
    out = {}
    for t in os.listdir(f"/proc/{pid}/task"):
        try:
            s = open(f"/proc/{pid}/task/{t}/stat").read()
            comm = s[s.index("(")+1:s.rindex(")")]
            f = s[s.rindex(")")+2:].split()
            out[t] = (comm, int(f[11]) + int(f[12]))
        except Exception:
            pass
    return out
a = snap(); t0 = time.time(); time.sleep(sec); b = snap(); dt = time.time() - t0
by = {}
for t, (comm, v) in b.items():
    d = v - a.get(t, (comm, 0))[1]
    name = "GUI(주 스레드)" if t == str(pid) else comm
    by[name] = by.get(name, 0) + d / HZ / dt * 100
tot = sum(by.values())
top = sorted(by.items(), key=lambda x: -x[1])[:5]
print(json.dumps({"tag": tag, "sec": round(dt, 1), "total": round(tot, 2),
                  "top": [(k, round(v, 2)) for k, v in top]}, ensure_ascii=False))
