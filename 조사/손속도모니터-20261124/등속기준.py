#!/usr/bin/env python3
"""감속 · 등속 · 가속 기준을 10월 측정 자료에서 정한다(11-25).

실행(Rpi5/Demo): python3 ../조사/손속도모니터-20261124/등속기준.py
자료 = Demo/measure/2026*/frames.csv 의 손끝(tip_x · tip_y · 화면 px) · t_recv_ms

1) 옛 방식(monitor_view 첫 판): 이웃 두 장 속도 → 절반씩 섞기 → 한 장 사이 변화율 · 경계 ±1,200 px/s²
2) 새 방식: 최근 V_WIN 초 손끝 위치에 직선을 맞춰 속도(기울기) → 최근 A_WIN 초 속도에 직선을 맞춰 가속도
            → 경계 = 「손이 거의 멈춘 구간」의 가속도 흔들림 95번째 백분위 × 1.5(잡음 위만 가속 · 감속)
            → 색이 바뀌려면 새 구분이 HOLD 초 이어져야 한다(깜빡임 막기)
비교 지표: 손끝이 보이는 동안 1초에 색이 바뀌는 횟수 · 구분별 비율 · 한 번 이어지는 길이 중앙값
"""
import csv, glob, os, sys, statistics as S
HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
GAP = 0.25


def tracks():
    """세션마다 손끝이 끊기지 않고 이어진 토막들 — [(t초, x, y), …]"""
    out = []
    for f in sorted(glob.glob(os.path.join(DEMO, "measure", "2026*", "frames.csv"))):
        seg, prev = [], None
        for r in csv.DictReader(open(f, encoding="utf-8")):
            t = float(r["t_recv_ms"]) / 1000
            if not r.get("tip_x"):
                if len(seg) > 3: out.append(seg)
                seg, prev = [], None; continue
            if prev is not None and t - prev > GAP:
                if len(seg) > 3: out.append(seg)
                seg = []
            seg.append((t, float(r["tip_x"]), float(r["tip_y"]))); prev = t
        if len(seg) > 3: out.append(seg)
    return out


def slope(ts, vs):
    n = len(ts); mt = sum(ts) / n; mv = sum(vs) / n
    den = sum((t - mt) ** 2 for t in ts)
    return 0.0 if den == 0 else sum((t - mt) * (v - mv) for t, v in zip(ts, vs)) / den


def old_way(seg, thr=1200.0):
    res, ema, prev = [], None, None
    for t, x, y in seg:
        if prev is None:
            res.append((t, None, None)); prev = (t, x, y); continue
        raw = ((x - prev[1]) ** 2 + (y - prev[2]) ** 2) ** 0.5 / (t - prev[0])
        if ema is None:
            v, c = raw, None
        else:
            v = ema * 0.5 + raw * 0.5; a = (v - ema) / (t - prev[0])
            c = "accel" if a > thr else "decel" if a < -thr else "steady"
        ema = v; prev = (t, x, y); res.append((t, v, c))
    return res


def new_way(seg, v_win, a_win, thr, hold):
    """(t, 속도, 가속도, 구분) — 직선 맞추기 두 번 + 머무름(hold)."""
    res, pos, spd = [], [], []
    shown, cand, cand_t = None, None, None
    for t, x, y in seg:
        pos.append((t, x, y))
        while pos and t - pos[0][0] > v_win: pos.pop(0)
        if len(pos) < 3:
            res.append((t, None, None, None)); continue
        ts = [p[0] for p in pos]
        vx, vy = slope(ts, [p[1] for p in pos]), slope(ts, [p[2] for p in pos])
        v = (vx * vx + vy * vy) ** 0.5
        spd.append((t, v))
        while spd and t - spd[0][0] > a_win: spd.pop(0)
        if len(spd) < 3:
            res.append((t, v, None, None)); continue
        a = slope([s[0] for s in spd], [s[1] for s in spd])
        raw = None if thr is None else ("accel" if a > thr else "decel" if a < -thr else "steady")
        if raw is not None:
            if shown is None:
                shown = raw
            elif raw != shown:
                if cand != raw: cand, cand_t = raw, t
                if t - cand_t >= hold: shown, cand = raw, None
            else:
                cand = None
        res.append((t, v, a, shown))
    return res


def flicker(rows):
    """손끝이 보이는 동안 1초당 색 바뀜 · 구분별 비율 · 이어지는 길이 중앙값."""
    ch, dur, runs, cnt = 0, 0.0, [], {"decel": 0, "steady": 0, "accel": 0}
    for seg in rows:
        last, start = None, None
        for i, (t, *_, c) in enumerate(seg):
            if c is None: continue
            cnt[c] += 1
            if i: dur += t - seg[i - 1][0]
            if last is not None and c != last:
                ch += 1; runs.append(t - start); start = t
            if last is None: start = t
            last = c
    n = sum(cnt.values()) or 1
    return ch / max(dur, 1e-9), {k: round(100 * v / n) for k, v in cnt.items()}, (S.median(runs) if runs else 0)


def main():
    segs = tracks()
    nfr = sum(len(s) for s in segs); dur = sum(s[-1][0] - s[0][0] for s in segs)
    print(f"자료 — 손끝이 이어진 토막 {len(segs)}개 · 장면 {nfr:,} · {dur / 60:.1f}분")
    o = [old_way(s) for s in segs]
    f, share, run = flicker(o)
    print(f"\n[옛 방식] 1초에 색 바뀜 {f:.1f}번 · 비율 {share} · 한 번 이어지는 길이 중앙 {run * 1000:.0f}ms")
    for v_win, a_win in ((0.20, 0.25), (0.25, 0.30), (0.30, 0.40)):
        rows = [new_way(s, v_win, a_win, None, 0) for s in segs]
        # 거의 멈춘 구간 = 최근 0.3초 이동 거리 < 12px(화면) — 그때의 가속도 흔들림이 잡음
        still, allabs = [], []
        for seg, r in zip(segs, rows):
            for i, (t, v, a, _c) in enumerate(r):
                if a is None: continue
                allabs.append(abs(a))
                back = [p for p in seg[max(0, i - 12):i + 1] if t - p[0] <= 0.3]
                if len(back) >= 4 and ((back[-1][1] - back[0][1]) ** 2 + (back[-1][2] - back[0][2]) ** 2) ** 0.5 < 12:
                    still.append(abs(a))
        still.sort(); allabs.sort()
        if not allabs:
            print(f"\n[새 방식 {v_win} · {a_win}] 계산된 가속도가 없다 — 창이 너무 좁다"); continue
        p95 = still[int(len(still) * 0.95)] if still else 0
        thr = round(p95 * 1.5, -1)
        print(f"\n[새 방식 속도창 {v_win:.2f}s · 가속창 {a_win:.2f}s] 멈춘 구간 {len(still):,}장 · 그때 |가속도| 95% = {p95:,.0f} → 경계 {thr:,.0f} px/s²"
              f" · 전체 |가속도| 중앙 {allabs[len(allabs) // 2]:,.0f} · 90% {allabs[int(len(allabs) * .9)]:,.0f}")
        for hold in (0.0, 0.10, 0.20):
            rr = [new_way(s, v_win, a_win, thr, hold) for s in segs]
            f, share, run = flicker(rr)
            print(f"   머무름 {hold:.2f}s → 1초에 색 바뀜 {f:.1f}번 · 비율 {share} · 이어지는 길이 중앙 {run * 1000:.0f}ms")


if __name__ == "__main__":
    main()
