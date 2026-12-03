"""공통 — 세션 적재(프로젝트 로더 결과 pickle) + 손끝 좌표·박스·손 판정 끔 + 누름 · 읽기 전용."""
import sys, os, csv, pickle, bisect, statistics as st
DEMO = "/home/pi/sop-project/Rpi5/Demo"
sys.path.insert(0, DEMO); sys.path.insert(0, DEMO + "/test")
import measure_count as MC
HERE = os.path.dirname(os.path.abspath(__file__))
MDIR = DEMO + "/measure/"
TUNE = ["20261011_154012_장소1_위반", "20261011_161939_장소1_위반", "20261011_163528_장소1_장갑",
        "20261011_181841_장소1_장갑", "20261010_185933_장소1_정상", "20261010_191404_장소1_음성끔"]
HOLD = ["폐기/20261010_201441_장소1_위반", "폐기/20261010_202036_장소1_위반", "폐기/20261010_210720_장소1_위반",
        "폐기/20261011_180504_장소1_음성"]
_ALL = None

def sessions():
    global _ALL
    if _ALL is None:
        with open(HERE + "/sessions.pkl", "rb") as f:
            _ALL = pickle.load(f)
    return _ALL

def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None

def build(name, with_boxes=False):
    S = sessions()[name]
    d = MDIR + name
    tip = {}
    with open(d + "/frames.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = _f(r["t_recv_ms"])
            if t is None:
                continue
            x, y = _f(r["tip_x"]), _f(r["tip_y"])
            tip[t] = (x, y, _f(r["tip_score"])) if x is not None else None
    boxes = {}
    if with_boxes:
        with open(d + "/boxes.csv", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] != "track" or r["confirmed"] != "1":
                    continue
                t = _f(r["t_recv_ms"])
                boxes.setdefault(t, {})[r["cls_name"]] = tuple(int(float(r[k])) for k in ("x1", "y1", "x2", "y2"))
    fsm = {r["t"]: r for r in S["fsm"]}
    gate = sorted((t, d_.get("off")) for t, k, d_ in S["events"] if k == "hand_gate")
    resets = sorted(t for t, k, d_ in S["events"] if k == "stream_reset")
    warn_frames = {d_.get("frame_t_ms") for t, k, d_ in S["events"] if k == "state" and d_.get("new") == "WARNING"}
    F = []
    gi, off = 0, False
    for fr in S["frames"]:
        t = fr["t"]
        g = fsm.get(t)
        if g is None:
            continue
        flip = False
        while gi < len(gate) and gate[gi][0] <= t + 1e-6:
            new = bool(gate[gi][1])
            if new and not off:
                flip = True
            off = new
            gi += 1
        F.append({"t": t, "tg": g["t_gui"], "roi": fr["roi"], "lv": fr["level"], "tip": tip.get(t),
                  "rroi": g["roi"], "rlv": g["level"], "st": g["state"], "exp": g["expected"],
                  "off": off, "flip": flip, "frame": fr["frame"], "wcause": t in warn_frames,
                  "boxes": boxes.get(t) if with_boxes else None})
    # 경고를 낸 프레임 = WARNING 줄이 처음 나온 프레임(상태 사건의 frame_t_ms 는 그 앞 프레임 시각이다 — _last_frame_t 가 갱신 뒤에 바뀐다)
    for k, f in enumerate(F):
        f["wcause"] = f["st"] == "WARNING" and (k == 0 or F[k - 1]["st"] != "WARNING")
    # 카메라 재연결 — 그 시각 뒤 첫 프레임에서 관측을 버린다(근사)
    for tr in resets:
        i = bisect.bisect_left([f["t"] for f in F], tr)
        if i < len(F):
            F[i]["flip"] = True
    presses = MC.pair_presses(S["events"])
    viol = MC.violations(S)
    runs = MC.split_runs(S["events"])
    return S, F, presses, viol, runs

def med(v):
    return st.median(v) if v else None

def pq(v, q):
    if not v:
        return None
    v = sorted(v)
    k = (len(v) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)
