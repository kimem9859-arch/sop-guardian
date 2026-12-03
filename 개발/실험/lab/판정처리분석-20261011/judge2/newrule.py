"""새 틀 — 버튼 기준 감속(0.5) 즉시 경고 + 체류 0.3 · 읽기 전용 모의. judge/ 의 sim·rules 를 재사용."""
import sys, math, bisect
sys.path.insert(0, "/tmp/claude-1000/-home-pi-sop-project/183f443b-99f9-48fd-8368-00778d8f1de2/scratchpad/judge")
from common import *
import sim, rules as R

PRE_MS, RATIO, NB_MS = 500, 0.5, 250

def ctr(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)

def annotate(F):
    """프레임마다: held 상자(마지막 track 상자) · 들어온 프레임이라면의 다가오던 속도(버튼/화면) · 버튼 안 속도(버튼/화면)."""
    G = R.annotate_speed(F)
    held = {}
    for g in G:
        if g["flip"]:
            held = {}
        for k, v in (g["boxes"] or {}).items():
            held[k] = v
        g["hb"] = dict(held)
    for i, g in enumerate(G):
        g["appr_b"] = g["appr_s"] = g["in_b"] = g["in_s"] = None
        g["npre"] = 0
        roi = g["roi"]
        if g["off"] or g["tip"] is None or roi is None or g["lv"] != 2 or roi not in g["hb"]:
            continue
        x, y = g["tip"][:2]
        c_now = ctr(g["hb"][roi])
        # 다가오던 속도 — 0.5초 안 이전 장(손끝·상자 있는) 중 처음과 마지막
        pre = []
        for k in range(i - 1, -1, -1):
            h = G[k]
            if g["t"] - h["t"] >= PRE_MS:
                break
            if h["flip"] and k != i:
                pass
            if h["off"] or h["tip"] is None or roi not in h["hb"]:
                continue
            pre.append(h)
        pre.reverse()
        g["npre"] = len(pre)
        if len(pre) >= 2:
            a, b = pre[0], pre[-1]
            dt = (b["t"] - a["t"]) / 1000
            if dt > 0:
                ca, cb = ctr(a["hb"][roi]), ctr(b["hb"][roi])
                g["appr_b"] = (math.dist(a["tip"][:2], ca) - math.dist(b["tip"][:2], cb)) / dt
                g["appr_s"] = (math.dist(a["tip"][:2], c_now) - math.dist(b["tip"][:2], c_now)) / dt
        # 버튼 안 속도 — 바로 앞 장이 같은 버튼 안쪽일 때만
        for k in range(i - 1, max(-1, i - 4), -1):
            h = G[k]
            if g["t"] - h["t"] > NB_MS:
                break
            if h["tip"] is None:
                continue
            if h["off"] or h["roi"] != roi or h["lv"] != 2 or roi not in h["hb"]:
                break
            dt = (g["t"] - h["t"]) / 1000
            ch = ctr(h["hb"][roi])
            g["in_b"] = math.hypot((x - c_now[0]) - (h["tip"][0] - ch[0]), (y - c_now[1]) - (h["tip"][1] - ch[1])) / dt
            g["in_s"] = math.hypot(x - h["tip"][0], y - h["tip"][1]) / dt
            g["cspd"] = math.dist(c_now, ch) / dt
            break
    return G

class Decel(sim.Rule):
    """1 감속 즉시 · 2 스침(경고 없음) · 3 체류 0.3 · 4 판단불가→3. mode = 'b'(버튼 기준) / 's'(화면 기준)."""
    def __init__(self, mode="b", ratio=RATIO, thr=0.3, gap=0.3, name=None):
        super().__init__(thr, gap, (2,))
        self.mode, self.ratio = mode, ratio
        self.fire_on_entry = True
        self.name = name or f"새틀({'버튼' if mode == 'b' else '화면'}기준 감속{ratio})"
        self.br = {}
    def start(self, roi, t, f):
        self.mem = {"appr": None, "entered": False}
    def observe(self, roi, lv, t, f, held):
        if not held and f["roi"] == roi and lv == 2 and not self.mem["entered"]:
            self.mem["entered"] = True
            self.mem["appr"] = f["appr_" + self.mode]
    def fire(self, roi, lv, t, t0, f, held):
        if lv != 2:
            return False
        a = self.mem["appr"]
        known = a is not None and a > 0
        if known and not held and f["roi"] == roi:
            v = f["in_" + self.mode]
            if v is not None and v <= self.ratio * a:
                self.br[t] = 1
                return True
        if t0 != t and (t - t0) >= self.thr * 1000 - 1e-6:
            self.br[t] = 3 if known else 4
            return True
        return False
