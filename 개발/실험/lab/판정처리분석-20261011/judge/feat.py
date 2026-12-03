"""오답 버튼 체류(그림자 · 게이트 안)마다 특징 — 결말: 누름(위반)·머묾·지나감. 조정 세션만."""
import bisect, math, sys
from common import *
import sim

def tip_feats(F, i, roi):
    f = F[i]
    out = {"speed": None, "depth": None, "score": None, "toward": None}
    if f["tip"] is None or f["roi"] != roi:
        return out
    x, y, sc = f["tip"]
    out["score"] = sc
    b = (f["boxes"] or {}).get(roi)
    if b:
        x1, y1, x2, y2 = b
        hw, hh = max((x2 - x1) / 2, 1), max((y2 - y1) / 2, 1)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        out["depth"] = max(abs(x - cx) / hw, abs(y - cy) / hh)   # <1 안쪽 · 0 중심
    # 직전 손끝(0.25초 안)
    for k in range(i - 1, max(-1, i - 4), -1):
        g = F[k]
        if g["tip"] is not None and f["t"] - g["t"] <= 250:
            dt = (f["t"] - g["t"]) / 1000
            dx, dy = x - g["tip"][0], y - g["tip"][1]
            out["speed"] = math.hypot(dx, dy) / dt
            if b:
                d0 = math.hypot(g["tip"][0] - cx, g["tip"][1] - cy)
                d1 = math.hypot(x - cx, y - cy)
                out["toward"] = (d0 - d1) / dt
            break
    return out

def dwells(name):
    S, F, presses, viol, runs = build(name, with_boxes=True)
    # 지금 규칙의 갭메우기·게이트를 그대로 따라 「오답 체류」 구간을 뽑는다 — 발화는 무시(끝까지 이어서)
    class Never(sim.Rule):
        def fire(self, *a):
            return False
    fires, filled = sim.run(name, Never(0.3, 0.3), F, (S, presses, viol, runs))
    vt = [(p["t_at"], p["button"]) for p in viol]
    segs = []
    cur = None
    for i, f in enumerate(F):
        r = filled[i]
        ok = f["st"] in sim.RUN and r is not None and r not in (f["exp"], "EMO")
        if ok and cur is not None and cur["roi"] == r:
            cur["idx"].append(i)
        else:
            if cur:
                segs.append(cur)
            cur = {"roi": r, "idx": [i]} if ok else None
    if cur:
        segs.append(cur)
    out = []
    for s in segs:
        t0, t1 = F[s["idx"][0]]["t"], F[s["idx"][-1]]["t"]
        hit = [ta for ta, b in vt if b == s["roi"] and t0 <= ta <= t1 + 300]
        kind = "press" if hit else ("long" if (t1 - t0) >= 1000 else "pass")
        fr = []
        for i in s["idx"]:
            ft = tip_feats(F, i, s["roi"])
            ft.update(lv=F[i]["lv"], rlv=F[i]["rlv"], el=(F[i]["t"] - t0) / 1000, raw=F[i]["roi"] == s["roi"])
            fr.append(ft)
        pre = F[s["idx"][0] - 1] if s["idx"][0] > 0 else None
        out.append({"sess": name, "roi": s["roi"], "kind": kind, "dur": (t1 - t0) / 1000, "fr": fr,
                    "A": (hit[0] - t0) / 1000 if hit else None,
                    "came_from": filled[s["idx"][0] - 1] if s["idx"][0] > 0 else None})
    return out

if __name__ == "__main__":
    import pickle
    names = sys.argv[1:] or TUNE
    allD = []
    for nm in names:
        allD += dwells(nm)
    pickle.dump(allD, open(HERE + "/dwells_%s.pkl" % ("tune" if names == TUNE else "x"), "wb"))
    for kind in ("press", "pass", "long"):
        D = [d for d in allD if d["kind"] == kind]
        anyin = [d for d in D if any(x["rlv"] == 2 for x in d["fr"])]
        print(f"== {kind}: n={len(D)} 안쪽 포함={len(anyin)} dur med={med([d['dur'] for d in D]):.3f}")
        def col(key, sel=lambda x: True):
            return [x[key] for d in D for x in d["fr"] if x[key] is not None and sel(x)]
        for key in ("speed", "depth", "score", "toward"):
            v = col(key, lambda x: x["rlv"] == 2)
            if v:
                print(f"   안쪽 프레임 {key}: n={len(v)} p10={pq(v,.1):.2f} p25={pq(v,.25):.2f} med={med(v):.2f} p75={pq(v,.75):.2f} p90={pq(v,.9):.2f}")
        # 첫 안쪽 프레임의 특징
        firsts = []
        for d in anyin:
            x = next(x for x in d["fr"] if x["rlv"] == 2)
            firsts.append(x)
        for key in ("speed", "depth", "toward"):
            v = [x[key] for x in firsts if x[key] is not None]
            if v:
                print(f"   첫 안쪽 프레임 {key}: n={len(v)} p10={pq(v,.1):.2f} p25={pq(v,.25):.2f} med={med(v):.2f} p75={pq(v,.75):.2f} p90={pq(v,.9):.2f}")
        mx = [max((sum(1 for _ in g) for k, g in __import__('itertools').groupby(d['fr'], key=lambda x: x['rlv'] == 2) if k), default=0) for d in D]
        print("   최장 연속 안쪽 프레임 분포:", {k: mx.count(k) for k in sorted(set(mx))})
        cf = {}
        for d in D:
            cf[d["came_from"] or "-"] = cf.get(d["came_from"] or "-", 0) + 1
        print("   들어오기 직전 구역:", cf)
