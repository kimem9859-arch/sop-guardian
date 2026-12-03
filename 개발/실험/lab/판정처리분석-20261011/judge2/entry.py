"""바꾼 틀 — 버튼 안 속도 = 들어오기 직전 장 → 안쪽 첫 장 사이 상대 속도(안쪽 1장으로 판정)."""
import math, collections
import newrule as N, rules as R, sim, branch as B
from common import *

def annotate(F):
    G = N.annotate(F)
    Gt = R.annotate_toward(F)
    for i, g in enumerate(G):
        g["tow"] = Gt[i]["tow"]
        g["en_b"] = g["en_s"] = None
        roi = g["roi"]
        if g["off"] or g["tip"] is None or roi is None or g["lv"] != 2 or roi not in g["hb"]:
            continue
        for k in range(i - 1, max(-1, i - 4), -1):
            h = G[k]
            if g["t"] - h["t"] > N.NB_MS: break
            if h["tip"] is None: continue
            if h["off"] or roi not in h["hb"]: break
            dt = (g["t"] - h["t"]) / 1000
            c, ch = N.ctr(g["hb"][roi]), N.ctr(h["hb"][roi])
            x, y = g["tip"][:2]
            g["en_b"] = math.hypot((x - c[0]) - (h["tip"][0] - ch[0]), (y - c[1]) - (h["tip"][1] - ch[1])) / dt
            g["en_s"] = math.hypot(x - h["tip"][0], y - h["tip"][1]) / dt
            break
    return G

class EntryDecel(N.Decel):
    def __init__(self, mode="b", **kw):
        super().__init__(mode, **kw)
        self.name = f"바꾼틀({'버튼' if mode == 'b' else '화면'}기준 진입감속)"
    def start(self, roi, t, f):
        self.mem = {"appr": None, "entered": False, "en": None, "t_en": None}
    def observe(self, roi, lv, t, f, held):
        if not held and f["roi"] == roi and lv == 2 and not self.mem["entered"]:
            self.mem.update(entered=True, appr=f["appr_" + self.mode], en=f["en_" + self.mode], t_en=t)
    def fire(self, roi, lv, t, t0, f, held):
        if lv != 2: return False
        a = self.mem["appr"]; known = a is not None and a > 0
        if known and t == self.mem["t_en"] and self.mem["en"] is not None and self.mem["en"] <= self.ratio * a:
            self.br[t] = 1; return True
        if t0 != t and (t - t0) >= self.thr * 1000 - 1e-6:
            self.br[t] = 3 if known else 4; return True
        return False

if __name__ == "__main__":
    import sys
    if sys.argv[1] == "T":
        for g, n in (("조정", TUNE), ("홀드", HOLD)):
            for sc in (1.0, 0.66, 0.5):
                for r in (R.SpeedGate(700, name="안B"), R.SpeedGateRing(700, 400, 50), N.Decel("b"), EntryDecel("b"), EntryDecel("s")):
                    t = R.agg2(n, r, sc, annotate)
                    print(g, sc, f"{r.name:28s} KPI1 {t['k_same']}/{t['n']} 스침 {t['graze_w']}/{t['graze_n']} 정상 {t['norm_alarm']}/{t['norm_n']} 머묾 {t['stay_w']}/{t['stay_n']} 선행med {t['lead_med'] and round(t['lead_med'],3)}")
