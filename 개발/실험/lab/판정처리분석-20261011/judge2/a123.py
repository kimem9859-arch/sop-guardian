"""A1 목표 방향 거르기 · A2 지연 보정 · A3 신호 투표 — 바꾼 틀/안 B 위에 조합. 읽기 전용 모의."""
import math, bisect, collections
import newrule as N, entry as E, rules as R, sim, roi_zones
from common import *

RING, CAP, ANG, VB, RATIO, C_MS = 40, 0.15, 30.0, 700, 0.5, 150

def _prev_tip(F, i, lim=250):
    f = F[i]
    for k in range(i - 1, max(-1, i - 4), -1):
        h = F[k]
        if f["t"] - h["t"] > lim:
            return None
        if h["tip"] is not None:
            return h
    return None

def a2zone(F, scale, mode="b"):
    """처리 지연(배율 적용)만큼 손끝을 직전 속도로 앞당겨(상한 0.15초) 구역을 다시 정한다. 버튼 기준 = 손끝 속도 − 공통 상자 중심 평균 속도."""
    G = []
    for i, f in enumerate(F):
        g = dict(f)
        g["a2"] = False
        if f["tip"] is not None and not f["off"] and f["boxes"]:
            h = _prev_tip(F, i)
            lag = min((f["tg"] - f["t"]) * scale / 1000, CAP)
            if h is not None and lag > 0:
                dt = (f["t"] - h["t"]) / 1000
                vx, vy = (f["tip"][0] - h["tip"][0]) / dt, (f["tip"][1] - h["tip"][1]) / dt
                if mode == "b" and h["boxes"]:
                    com = [k for k in f["boxes"] if k in h["boxes"]]
                    if com:
                        sx = sum(N.ctr(f["boxes"][k])[0] - N.ctr(h["boxes"][k])[0] for k in com) / len(com) / dt
                        sy = sum(N.ctr(f["boxes"][k])[1] - N.ctr(h["boxes"][k])[1] for k in com) / len(com) / dt
                        vx, vy = vx - sx, vy - sy
                px, py = f["tip"][0] + vx * lag, f["tip"][1] + vy * lag
                bx = [(k, *v) for k, v in f["boxes"].items()]
                g["roi"], g["lv"] = roi_zones.zone_at_point(px, py, bx, RING)
                g["a2"] = True
        G.append(g)
    return G

def annotate(F):
    G = E.annotate(F)
    for i, g in enumerate(G):
        g["spd_b"] = g["dir_b"] = g["dir_s"] = None
        roi = g["roi"]
        if g["off"] or g["tip"] is None or roi is None or g["lv"] != 2 or roi not in g["hb"]:
            continue
        c = N.ctr(g["hb"][roi])
        h = _prev_tip(G, i)
        if h is not None and roi in h["hb"]:
            dt = (g["t"] - h["t"]) / 1000
            ch = N.ctr(h["hb"][roi])
            g["spd_b"] = math.hypot((g["tip"][0] - c[0]) - (h["tip"][0] - ch[0]), (g["tip"][1] - c[1]) - (h["tip"][1] - ch[1])) / dt
        pre = []
        for k in range(i - 1, -1, -1):
            h = G[k]
            if g["t"] - h["t"] >= N.PRE_MS:
                break
            if h["off"] or h["tip"] is None or roi not in h["hb"]:
                continue
            pre.append(h)
        if len(pre) >= 2:
            a, b = pre[-1], pre[0]          # 가장 이른 장 → 가장 늦은 장
            ca, cb = N.ctr(a["hb"][roi]), N.ctr(b["hb"][roi])
            g["dir_b"] = ((b["tip"][0] - cb[0]) - (a["tip"][0] - ca[0]), (b["tip"][1] - cb[1]) - (a["tip"][1] - ca[1]))
            g["dir_s"] = (b["tip"][0] - a["tip"][0], b["tip"][1] - a["tip"][1])
    return G

def on_path(f, roi, mode):
    d = f["dir_" + mode]
    exp = f["exp"]
    if d is None or (d[0] == 0 and d[1] == 0) or exp is None or exp == roi or exp not in f["hb"] or roi not in f["hb"]:
        return False
    x, y = f["tip"][:2]
    ce, cr = N.ctr(f["hb"][exp]), N.ctr(f["hb"][roi])
    tx, ty = ce[0] - x, ce[1] - y
    if tx == 0 and ty == 0:
        return False
    cosv = (d[0] * tx + d[1] * ty) / (math.hypot(*d) * math.hypot(tx, ty))
    return math.degrees(math.acos(max(-1, min(1, cosv)))) <= ANG and math.dist((x, y), ce) > math.dist((x, y), cr)

class Combo(sim.Rule):
    def __init__(self, kind, mode="b", a1=False, name=None):
        super().__init__(0.3, 0.3, (2,))
        self.kind, self.mode, self.a1 = kind, mode, a1
        self.fire_on_entry = True
        self.name = name or kind
        self.br, self.paths = {}, []
    def start(self, roi, t, f):
        self.mem = {"entered": False, "appr": None, "en": None, "t_en": None, "path": False}
    def observe(self, roi, lv, t, f, held):
        if not held and f["roi"] == roi and lv == 2 and not self.mem["entered"]:
            p = on_path(f, roi, self.mode)
            self.mem.update(entered=True, appr=f["appr_" + self.mode], en=f["en_" + self.mode], t_en=t, path=p)
            if p:
                self.paths.append((t, roi))
    def fire(self, roi, lv, t, t0, f, held):
        if lv != 2:
            return False
        m = self.mem
        actual = not held and f["roi"] == roi
        known = m["appr"] is not None and m["appr"] > 0
        a_sig = known and m["en"] is not None and m["en"] <= RATIO * m["appr"]
        spd = f["spd_b"] if self.mode == "b" else f["spd"]
        d_sig = actual and spd is not None and spd <= VB
        imm = not (self.a1 and m["path"])
        if self.kind == "entry" and imm and a_sig and t == m["t_en"]:
            self.br[t] = 1; return True
        if self.kind == "B" and imm and d_sig:
            self.br[t] = 1; return True
        if self.kind == "A3" and m["entered"]:
            b_sig = known and not m["path"]
            c_sig = t - m["t_en"] >= C_MS - 1e-6
            if a_sig + b_sig + c_sig + d_sig >= 2:
                self.br[t] = 1; return True
        if t0 != t and (t - t0) >= 300 - 1e-6:
            self.br[t] = 3 if known else 4; return True
        return False

_ann = {}
def prep(nm, scale, a2, mode):
    key = (nm, scale if a2 else None, a2, mode if a2 else None)
    if key not in _ann:
        S, F, presses, viol, runs = R.ctx(nm)
        G = a2zone(F, scale, mode) if a2 else F
        _ann[key] = annotate(G)
    S, F, presses, viol, runs = R.ctx(nm)
    return R.retime(S, _ann[key], scale)

def run1(nm, rule, scale, a2):
    S, F, presses, viol, runs = R.ctx(nm)
    G = prep(nm, scale, a2, rule.mode)
    fires, _ = sim.run(nm, rule, G, (S, presses, viol, runs))
    res, _ = R.score(S, G, presses, viol, runs, fires)
    return res, fires, G

def detail(nm, G, fires):
    """위반별 같은 버튼 적중 · 구역 구간별 경고(R.score 와 같은 규칙)."""
    S, F, presses, viol, runs = R.ctx(nm)
    term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
    hits = []
    for p in viol:
        before = [x for x in fires if x[2] < p["t"]]
        ok = False
        if before:
            x = before[-1]
            k = bisect.bisect_right(term, x[2])
            ok = (term[k] if k < len(term) else 1e18) >= p["t"] and x[3] == p["button"]
        hits.append(ok)
    gap = float(S["settings"].get("FSM_GAP_FILL_SEC") or 0)
    Fr = [f["frame"] for f in G]; Tt = [f["t"] / 1000 for f in G]
    idx = {f["frame"]: i for i, f in enumerate(G)}
    ps = [p for p in presses if p["source"] == "gpio"]
    passes = []
    for roi, f0, f1, dur in MC.hoi_metrics.segments([f["rroi"] for f in G], Fr, Tt):
        if roi == "EMO": continue
        t0, t1 = G[idx[f0]]["t"], G[idx[f1]]["t"]
        if any(p["button"] == roi and t0 <= p["t_at"] <= t1 + gap * 1000 for p in ps): continue
        if G[idx[f0]]["exp"] == roi: continue
        w = any(x[3] == roi and t0 - 500 <= x[1] <= t1 for x in fires)
        raw_in = any(F[k]["roi"] == roi and F[k]["lv"] == 2 and not F[k]["off"] for k in range(idx[f0], idx[f1] + 1))
        passes.append({"roi": roi, "t0": t0, "t1": t1, "w": w, "stay": False, "dur": dur, "raw_in": raw_in})
    if S["script"] is not None:
        for r in runs:
            te = r["t1"] if r["t1"] is not None else float("inf")
            cand = [x for x in passes if r["t0"] <= x["t0"] <= te]
            for row in S["script"]:
                if int(row["판"]) != r["i"] or row["행동"] != "머묾": continue
                mine = [x for x in cand if x["roi"] == row["대상"]]
                if mine:
                    m = max(mine, key=lambda x: x["dur"]); m["stay"] = True; cand.remove(m)
    return hits, passes

COMBOS = [("지금 규칙", "now", False, False), ("안 B+(참고·화면)", "Bplus", False, False),
          ("바꾼 틀", "entry", False, False), ("바꾼 틀+A1", "entry", True, False), ("바꾼 틀+A2", "entry", False, True), ("바꾼 틀+A1+A2", "entry", True, True),
          ("안 B", "B", False, False), ("안 B+A1", "B", True, False), ("안 B+A2", "B", False, True), ("안 B+A1+A2", "B", True, True),
          ("A3", "A3", False, False), ("A3+A2", "A3", False, True)]

def make(kind, a1, mode="b", name=None):
    if kind == "Bplus":
        r = R.SpeedGateRing(700, 400, 50); r.mode = "s"; return r
    if kind == "now":
        r = R.Dwell(0.3); r.mode = "b"; return r
    return Combo(kind, mode, a1, name)

def agg(names, label, kind, a1, a2, scale, mode="b"):
    tot = collections.Counter(); leads = []
    for nm in names:
        rule = make(kind, a1, mode, label)
        res, fires, G = run1(nm, rule, scale, a2)
        leads += res.pop("leads")
        tot.update(res)
    tot["lead"] = med(leads)
    return tot

if __name__ == "__main__":
    import sys
    scales = [float(s) for s in sys.argv[1].split(",")]
    for g, names in (("조정", TUNE), ("홀드", HOLD)):
        for sc in scales:
            for label, kind, a1, a2 in COMBOS:
                t = agg(names, label, kind, a1, a2, sc)
                print(f"{g}\tx{sc}\t{label}\tKPI {t['k_same']}/{t['n']}\t스침 {t['graze_w']}/{t['graze_n']}\t정상 {t['norm_alarm']}/{t['norm_n']}\t머묾 {t['stay_w']}/{t['stay_n']}\t헛발화 {t['false']}\t선행 {t['lead'] and round(t['lead'],3)}", flush=True)
