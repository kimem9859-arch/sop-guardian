"""안별 모의 — 그림자 엔진(sim.run)에 규칙·구역 함수를 바꿔 넣는다."""
import math, bisect, copy, sys, json
from common import *
import sim, roi_zones

class Dwell(sim.Rule):
    def __init__(self, thr, levels=(2,), gap=0.3, entry=False, name=None):
        super().__init__(thr, gap, levels)
        self.fire_on_entry = entry or thr == 0
        self.name = name or f"체류{thr:.2f}{'안쪽' if levels == (2,) else '링+안쪽'}"

class Approach(sim.Rule):
    """접근 예측 — 구역 함수가 lv=3(예측 접근)을 넣은 프레임에서 바로, 또는 안쪽 체류 thr 에서."""
    def __init__(self, thr=0.3, gap=0.3, name="접근"):
        super().__init__(thr, gap, (2,))
        self.fire_on_entry = True
        self.name = name
    def fire(self, roi, lv, t, t0, f, held):
        if lv == 3 and not held:
            return True
        return (t - t0) >= self.thr * 1000 - 1e-6 and lv == 2

def rect_dist(x, y, b):
    x1, y1, x2, y2 = b
    dx = max(x1 - x, 0, x - x2)
    dy = max(y1 - y, 0, y - y2)
    return math.hypot(dx, dy)

def zone_predict(F, delta=0.2, R=120, vmin=150, ring=40, ring_too=False, pring=None):
    """손끝 속도로 delta 초 뒤 위치를 내다봐, 그 점이 어떤 버튼 박스(+링) 안이고 지금 손끝이 그 박스에서 R px 안이며
    그 박스 쪽으로 vmin px/s 이상 다가가면 lv=3. 실제 구역(링·안쪽)이 있으면 그것이 이긴다."""
    G = []
    for i, f in enumerate(F):
        g = dict(f)
        if (f["roi"] is None or (ring_too and f["lv"] == 1)) and f["tip"] is not None and f["boxes"] and not f["off"]:
            x, y, _ = f["tip"]
            prev = None
            for k in range(i - 1, max(-1, i - 4), -1):
                if F[k]["tip"] is not None and f["t"] - F[k]["t"] <= 250:
                    prev = F[k]
                    break
            if prev is not None:
                dt = (f["t"] - prev["t"]) / 1000
                vx, vy = (x - prev["tip"][0]) / dt, (y - prev["tip"][1]) / dt
                px, py = x + vx * delta, y + vy * delta
                best = None
                for lab, b in f["boxes"].items():
                    if lab == "EMO" or (ring_too and f["roi"] is not None and lab != f["roi"]):
                        continue
                    d = rect_dist(x, y, b)
                    if d > R:
                        continue
                    if rect_dist(px, py, b) > (ring if pring is None else pring):
                        continue
                    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                    d0 = math.hypot(prev["tip"][0] - cx, prev["tip"][1] - cy)
                    d1 = math.hypot(x - cx, y - cy)
                    if (d0 - d1) / dt < vmin:
                        continue
                    if best is None or d < best[0]:
                        best = (d, lab)
                if best:
                    g["roi"], g["lv"] = best[1], 3
        G.append(g)
    return G

def zone_ring(F, ring):
    G = []
    for f in F:
        g = dict(f)
        if f["tip"] is not None and f["boxes"] is not None and not f["off"]:
            bx = [(k, *v) for k, v in f["boxes"].items()]
            g["roi"], g["lv"] = roi_zones.zone_at_point(f["tip"][0], f["tip"][1], bx, ring)
        G.append(g)
    return G

_cache = {}
def ctx(name):
    if name not in _cache:
        _cache[name] = build(name, with_boxes=True)
    return _cache[name]

def evaluate(name, rule, zone=None, lat_scale=None):
    S, F, presses, viol, runs = ctx(name)
    G = zone(F) if zone else F
    if lat_scale is not None:     # 처리 지연 축소 가정 — tg = t + (tg - t) * scale
        G = [dict(g, tg=g["t"] + (g["tg"] - g["t"]) * lat_scale) for g in G]
    key = ("sim", name)
    # sim.evaluate 는 build 캐시를 쓰므로 여기서 직접 계산(동일 로직)
    fires, filled = sim.run(name, rule, G, (S, presses, viol, runs))
    return score(S, G, presses, viol, runs, fires)

def score(S, F, presses, viol, runs, fires):
    term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
    res = {"n": 0, "k": 0, "k_same": 0, "leads": [], "fires": len(fires)}
    hit_fires = set()
    for p in viol:
        res["n"] += 1
        before = [x for x in fires if x[2] < p["t"]]
        if before:
            x = before[-1]
            k = bisect.bisect_right(term, x[2])
            nxt = term[k] if k < len(term) else float("inf")
            if nxt >= p["t"]:
                res["k"] += 1
                res["k_same"] += int(x[3] == p["button"])
                res["leads"].append((p["t_at"] - x[2]) / 1000)
                hit_fires.add(x[:2])
    ids = MC.normal_run_ids(S, runs)
    nr = [r for r in runs if r["i"] in ids and r["end"] != "미완"]
    res["norm_n"] = len(nr)
    res["norm_alarm"] = sum(1 for r in nr if any(r["t0"] <= x[2] <= r["t1"] for x in fires))
    # 지나감(공식 23 구간 = 기록된 판정기 구역 · 링 40px) · 대본 머묾
    gap = float(S["settings"].get("FSM_GAP_FILL_SEC") or 0)
    Fr = [f["frame"] for f in F]; Tt = [f["t"] / 1000 for f in F]
    rec = [f["rroi"] for f in F]
    idx = {f["frame"]: i for i, f in enumerate(F)}
    exp_at = {f["frame"]: f["exp"] for f in F}
    ps = [p for p in presses if p["source"] == "gpio"]
    passes = []
    for roi, f0, f1, dur in MC.hoi_metrics.segments(rec, Fr, Tt):
        if roi == "EMO":
            continue
        t0, t1 = F[idx[f0]]["t"], F[idx[f1]]["t"]
        if any(p["button"] == roi and t0 <= p["t_at"] <= t1 + gap * 1000 for p in ps):
            continue
        if exp_at.get(f0) == roi:
            continue
        # 예측 규칙은 구역 앞에서 발화할 수 있어 0.5초 앞까지 본다
        warned = any(x[3] == roi and t0 - 500 <= x[1] <= t1 for x in fires)
        passes.append({"t0": t0, "t1": t1, "roi": roi, "w": warned, "dur": dur, "stay": False})
    if S["script"] is not None:
        for r in runs:
            te = r["t1"] if r["t1"] is not None else float("inf")
            cand = [x for x in passes if r["t0"] <= x["t0"] <= te]
            for row in S["script"]:
                if int(row["판"]) != r["i"] or row["행동"] != "머묾":
                    continue
                mine = [x for x in cand if x["roi"] == row["대상"]]
                if mine:
                    m = max(mine, key=lambda x: x["dur"])
                    m["stay"] = True
                    cand.remove(m)
    gz = [x for x in passes if not x["stay"]]
    res["graze_n"], res["graze_w"] = len(gz), sum(1 for x in gz if x["w"])
    res["stay_n"] = sum(1 for x in passes if x["stay"])
    res["stay_w"] = sum(1 for x in passes if x["stay"] and x["w"])
    # 헛발화 = 위반 누름 직전(같은 버튼 · 2초 안)도 머묾도 아닌 발화 — 판 진행 분당
    good = set(hit_fires)
    for p in viol:
        for x in fires:
            if x[3] == p["button"] and p["t_at"] - 2000 <= x[1] <= p["t_at"] + 300:
                good.add(x[:2])
    for x in passes:
        if x["stay"]:
            for y in fires:
                if y[3] == x["roi"] and x["t0"] - 500 <= y[1] <= x["t1"]:
                    good.add(y[:2])
    res["false"] = sum(1 for x in fires if x[:2] not in good)
    res["run_min"] = sum(((r["t1"] or r["t0"]) - r["t0"]) for r in runs) / 60000
    return res, fires

def agg(names, rule, zone=None, lat_scale=None):
    tot = {}
    leads = []
    for nm in names:
        r, _ = evaluate(nm, rule, zone, lat_scale)
        leads += r.pop("leads")
        for k, v in r.items():
            tot[k] = tot.get(k, 0) + v
    tot["lead_med"] = med(leads)
    return tot

def fmt(name, t):
    pct = lambda k, n: f"{100*k/n:.1f}%({k}/{n})" if n else "—"
    return (f"{name:28s} KPI1 {pct(t['k'], t['n']):14s} 같은버튼 {t['k_same']:3d} 선행med {t['lead_med'] if t['lead_med'] is None else round(t['lead_med'],3)!s:6s} | "
            f"스침경고 {pct(t['graze_w'], t['graze_n']):13s} 머묾경고 {t['stay_w']}/{t['stay_n']} | 정상판경고 {t['norm_alarm']}/{t['norm_n']} | "
            f"헛발화 {t['false']}({t['false']/t['run_min']:.2f}/분)")

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "A"
    groups = (("TUNE", TUNE), ("HOLD", HOLD))
    if which == "A":
        R = [Dwell(0.3), Dwell(0.25), Dwell(0.2), Dwell(0.15), Dwell(0.1), Dwell(0.05), Dwell(0.0),
             Dwell(0.3, (1, 2)), Dwell(0.15, (1, 2)), Dwell(0.1, (1, 2)), Dwell(0.0, (1, 2))]
        for g, names in groups:
            print("####", g)
            for r in R:
                print(fmt(r.name, agg(names, r)))

if __name__ == "__main__" and which == "C":
    import itertools
    names = TUNE if (len(sys.argv) < 3 or sys.argv[2] == "TUNE") else HOLD
    for delta, R, vmin, rt, pr in itertools.product((0.15, 0.25), (80, 160), (150, 300, 600), (False, True), (0, 40)):
        z = lambda F, d=delta, R=R, v=vmin, rt=rt, pr=pr: zone_predict(F, d, R, v, 40, rt, pr)
        t = agg(names, Approach(0.3), z)
        print(fmt(f"예측d{delta}R{R}v{vmin}{'링도' if rt else ''}p{pr}", t))

if __name__ == "__main__" and which == "L":
    for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        print("####", g)
        for sc in (1.0, 0.75, 0.5, 0.0):
            for r in (Dwell(0.3), Dwell(0.15), Dwell(0.1), Dwell(0.0), Dwell(0.0, (1, 2))):
                print(fmt(f"지연x{sc} {r.name}", agg(names, r, None, sc)))

def retime(S, F, scale):
    """처리 지연을 scale 배로 줄였다고 보고, 그 프레임이 처리됐을 시각의 판정기 상태·기대 버튼을 사건 기록에서 다시 읽는다."""
    ev = sorted((t, d.get("new"), d.get("expected")) for t, k, d in S["events"] if k == "state")
    ET = [e[0] for e in ev]
    G = []
    for f in F:
        tg = f["t"] + (f["tg"] - f["t"]) * scale
        k = bisect.bisect_left(ET, tg) - 1
        st, ex = (ev[k][1], ev[k][2]) if k >= 0 else (f["st"], f["exp"])
        g = dict(f, tg=tg, exp=ex or f["exp"])
        # 시각(비전)이 만든 전이(MONITOR↔PROCESS_RUN)는 둘 다 허용 상태라 구분하지 않는다 · 기록상 경고를 낸 프레임은 그대로 둔다
        if f["wcause"]:
            g["st"] = "WARNING"
        elif st == "WARNING" and f["st"] in sim.RUN:
            g["st"] = f["st"]
        else:
            g["st"] = "MONITOR" if st in ("MONITOR", "PROCESS_RUN") else st
        G.append(g)
    return G

def agg2(names, rule, scale=1.0, zone=None):
    tot, leads = {}, []
    for nm in names:
        S, F, presses, viol, runs = ctx(nm)
        G = zone(F) if zone else F
        G = retime(S, G, scale)
        fires, _ = sim.run(nm, rule, G, (S, presses, viol, runs))
        r, _ = score(S, G, presses, viol, runs, fires)
        leads += r.pop("leads")
        for k, v in r.items():
            tot[k] = tot.get(k, 0) + v
    tot["lead_med"] = med(leads)
    return tot

if __name__ == "__main__" and which == "L2":
    for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        print("####", g)
        for sc in (1.0, 0.66, 0.5, 0.0):
            for r in (Dwell(0.3), Dwell(0.1), Dwell(0.0), Dwell(0.0, (1, 2))):
                print(fmt(f"지연x{sc} {r.name}", agg2(names, r, sc)))

def annotate_speed(F):
    G = []
    for i, f in enumerate(F):
        g = dict(f)
        g["spd"] = None
        if f["tip"] is not None:
            for k in range(i - 1, max(-1, i - 4), -1):
                h = F[k]
                if h["tip"] is not None and f["t"] - h["t"] <= 250:
                    g["spd"] = math.hypot(f["tip"][0] - h["tip"][0], f["tip"][1] - h["tip"][1]) / ((f["t"] - h["t"]) / 1000)
                    break
        G.append(g)
    return G

class SpeedGate(sim.Rule):
    """안쪽 프레임에서 손끝이 느리면(≤ v px/s) 즉시 경고 · 아니면 지금 규칙(안쪽 체류 thr)으로. 속도를 모르면 none_ok 에 따른다."""
    def __init__(self, v=700, thr=0.3, gap=0.3, none_ok=False, smax=None, name=None):
        super().__init__(thr, gap, (2,))
        self.v, self.none_ok, self.smax = v, none_ok, smax
        self.fire_on_entry = True
        self.name = name or f"느린손끝≤{v}{'(속도없음 허용)' if none_ok else ''}{'' if smax is None else f'·점수≤{smax}'}+체류{thr}"
    def fire(self, roi, lv, t, t0, f, held):
        if lv != 2:
            return False
        if not held and f["roi"] == roi:
            sp = f.get("spd")
            ok = (sp is not None and sp <= self.v) or (sp is None and self.none_ok)
            if ok and (self.smax is None or (f["tip"] and f["tip"][2] is not None and f["tip"][2] <= self.smax)):
                return True
        return t0 != t and (t - t0) >= self.thr * 1000 - 1e-6

if __name__ == "__main__" and which == "S":
    names = TUNE if sys.argv[2] == "TUNE" else HOLD
    for sc in ((1.0, 0.5) if len(sys.argv) < 4 else (float(sys.argv[3]),)):
        for r in (Dwell(0.0), SpeedGate(400), SpeedGate(600), SpeedGate(700), SpeedGate(800), SpeedGate(700, none_ok=True),
                  SpeedGate(10**9, smax=0.9), SpeedGate(700, smax=0.9), SpeedGate(700, thr=0.15)):
            print(fmt(f"지연x{sc} {r.name}", agg2(names, r, sc, annotate_speed)))

if __name__ == "__main__" and which == "FINAL":
    two = Dwell(0.0, (1, 2), name="두단계-약(링 진입 즉시)")
    for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        print("####", g)
        for sc in (1.0, 0.66, 0.5, 0.0):
            for r in (Dwell(0.3), Dwell(0.15), Dwell(0.1), SpeedGate(700), two):
                print(fmt(f"지연x{sc} {r.name}", agg2(names, r, sc, annotate_speed)))

def annotate_toward(F):
    G = annotate_speed(F)
    for i, g in enumerate(G):
        g["tow"] = None
        if g["tip"] is None or not g["boxes"] or g["roi"] not in (g["boxes"] or {}):
            continue
        b = g["boxes"][g["roi"]]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        for k in range(i - 1, max(-1, i - 4), -1):
            h = F[k]
            if h["tip"] is not None and g["t"] - h["t"] <= 250:
                dt = (g["t"] - h["t"]) / 1000
                g["tow"] = (math.hypot(h["tip"][0] - cx, h["tip"][1] - cy) - math.hypot(g["tip"][0] - cx, g["tip"][1] - cy)) / dt
                break
    return G

class SpeedGateRing(SpeedGate):
    def __init__(self, v=700, vr=300, tmin=0, **kw):
        super().__init__(v, **kw)
        self.vr, self.tmin = vr, tmin
        self.name = f"느린손끝≤{v}+링(≤{vr}·다가감>{tmin})+체류0.3"
    def fire(self, roi, lv, t, t0, f, held):
        if lv == 1 and not held and f["roi"] == roi:
            sp, tw = f.get("spd"), f.get("tow")
            if sp is not None and sp <= self.vr and tw is not None and tw > self.tmin:
                return True
        return super().fire(roi, lv, t, t0, f, held)

if __name__ == "__main__" and which == "R":
    for g, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        print("####", g)
        for r in (SpeedGate(700), SpeedGateRing(700, 200, 0), SpeedGateRing(700, 300, 0), SpeedGateRing(700, 400, 50), SpeedGateRing(700, 300, 100)):
            print(fmt(r.name, agg2(names, r, 1.0, annotate_toward)))
