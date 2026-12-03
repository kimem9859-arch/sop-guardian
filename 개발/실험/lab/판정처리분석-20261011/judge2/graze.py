import collections, statistics as st, math
import newrule as N, rules as R, sim
from common import *

def passes(nm):
    S, F, presses, viol, runs = R.ctx(nm)
    G = N.annotate(F)
    gap = float(S["settings"].get("FSM_GAP_FILL_SEC") or 0)
    Fr = [f["frame"] for f in G]; Tt = [f["t"] / 1000 for f in G]
    idx = {f["frame"]: i for i, f in enumerate(G)}
    ps = [p for p in presses if p["source"] == "gpio"]
    out = []
    for roi, f0, f1, dur in MC.hoi_metrics.segments([f["rroi"] for f in G], Fr, Tt):
        if roi == "EMO": continue
        i0, i1 = idx[f0], idx[f1]
        t0, t1 = G[i0]["t"], G[i1]["t"]
        if any(p["button"] == roi and t0 <= p["t_at"] <= t1 + gap * 1000 for p in ps): continue
        if G[i0]["exp"] == roi: continue
        Win = [g for g in G[i0:i1 + 1] if g["roi"] == roi and g["lv"] == 2 and not g["off"]]
        out.append((nm, roi, dur, Win))
    stay = set()
    if S["script"] is not None:
        for r in runs:
            te = r["t1"] if r["t1"] is not None else float("inf")
            cand = [x for x in out if r["t0"] <= x[3][0]["t"] <= te] if False else [x for x in out if x[3] and r["t0"] <= x[3][0]["t"] <= te]
    return out, G

for g, names in (("조정", TUNE), ("홀드", HOLD)):
    c = collections.Counter(); mr = []
    for nm in names:
        out, G = passes(nm)
        for _, roi, dur, Win in out:
            if not Win: c["안쪽0"] += 1; continue
            a = Win[0]["appr_b"]
            if len(Win) < 2: c["안쪽1장"] += 1; continue
            if a is None or a <= 0: c["안쪽2+·속도모름"] += 1; continue
            r = [w["in_b"] / a for w in Win[1:] if w["in_b"] is not None]
            if r: mr.append(min(r)); c["안쪽2+·속도앎"] += 1
            else: c["안쪽2+·연속아님"] += 1
    print(g, "구역 구간(머묾 포함)", sum(c.values()), dict(c), "최소비 ≤0.5:", sum(1 for x in mr if x <= 0.5), "/", len(mr), "값", sorted(round(x, 2) for x in mr))
