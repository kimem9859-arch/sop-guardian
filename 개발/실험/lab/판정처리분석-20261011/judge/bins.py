import bisect
from common import *
import sim, rules, avail
def per_press(names, rule, sc):
    out = []
    for nm in names:
        S, F, presses, viol, runs = rules.ctx(nm)
        G = rules.retime(S, rules.annotate_speed(F), sc)
        fires, _ = sim.run(nm, rule, G, (S, presses, viol, runs))
        term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
        av = {(r["btn"], i): r for i, r in enumerate(avail.avail(nm))}
        AV = avail.avail(nm)
        for i, p in enumerate(viol):
            b = [x for x in fires if x[2] < p["t"]]
            ok = False
            if b:
                x = b[-1]
                k = bisect.bisect_right(term, x[2])
                ok = (term[k] if k < len(term) else 1e30) >= p["t"] and x[3] == p["button"]
            out.append({"A": AV[i]["A"], "ok": ok, "rec": p["state"] == "WARNING", "sim_any": bool(b)})
    return out
# 1) 지금 규칙 — 누름마다 기록 상태와 일치
for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
    tot = agree = 0
    for nm in names:
        S, F, presses, viol, runs = rules.ctx(nm)
        fires, _ = sim.run(nm, rules.Dwell(0.3), F, (S, presses, viol, runs))
        term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
        for p in viol:
            b = [x for x in fires if x[2] < p["t"]]
            ok = False
            if b:
                x = b[-1]; k = bisect.bisect_right(term, x[2])
                ok = (term[k] if k < len(term) else 1e30) >= p["t"]
            tot += 1; agree += int(ok == (p["state"] == "WARNING"))
    print(g, "누름별 일치(지금 규칙 · 누름 순간 WARNING 여부)", agree, "/", tot)
# 2) 구역→누름 시간 구간별 성공률
bins = [(0, .15), (.15, .25), (.25, .35), (.35, 9)]
for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
    for sc in (1.0, 0.66):
        P = per_press(names, rules.SpeedGate(700), sc)
        cells = []
        for lo, hi in bins:
            s = [p for p in P if p["A"] is not None and lo <= p["A"] < hi]
            cells.append(f"{lo:.2f}~{hi if hi < 9 else '':}: {sum(p['ok'] for p in s)}/{len(s)}")
        none = [p for p in P if p["A"] is None]
        print(g, f"느린손끝 지연x{sc}", " | ".join(cells), f"| 구역 못봄 {sum(p['ok'] for p in none)}/{len(none)}")
