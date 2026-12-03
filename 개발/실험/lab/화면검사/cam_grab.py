#!/usr/bin/env python3
"""ESP32 카메라 화면 저장 + 화면 이상 지표 (읽기 전용 · 2026-10-10 배터리 비교용).

  저장+분석:  python3 cam_grab.py grab <출력폴더> [초=30] [host]
  다시 분석:  python3 cam_grab.py analyze <폴더>        (저장된 f*.jpg + times.csv)
  비교:       python3 cam_grab.py compare <폴더A> <폴더B>

지표(표시 방향 = 파이 화면과 같게 frame_orient.apply 뒤):
  env 6개  = camera_thread._env_metrics 와 같은 정의(밝기·대비·포화%·채도·lab a·lab b)
  가는줄   = 채널별 열 평균에서 5열 중앙값을 뺀 튐 중 가장 큰 8열의 평균(B·G·R 중 최댓값).
             굵은 물체 경계(기둥·콘솔 모서리)는 중앙값이 따라가 0 에 가깝고, 1~3픽셀 세로줄만 남는다.
             🔑 눈으로 대조(10/10 충전 전): 0.8 깨끗 · 3.0 가는 색줄 보임 · 6.0 여러 줄 · 20 화면 전체 초록 + 줄
  세로줄   = 열 평균에서 31열 이동평균을 뺀 표준편차 — 장면 구조(기둥)에 크게 흔들려 참고만
"""
import csv
import json
import os
import socket
import struct
import sys
import time

import cv2
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import config          # noqa: E402  (.camera_ip · 포트)
import frame_orient    # noqa: E402  (화면과 같은 방향)

GAP_SEC = 0.5          # 이보다 긴 받기 간격 = 끊김
THIN_VISIBLE = 3.0     # 가는줄 이 값 넘으면 눈에 보이는 줄(위 눈 대조)


def env_metrics(frame):
    """camera_thread._env_metrics 와 같은 정의."""
    im = cv2.resize(frame, (max(1, frame.shape[1] // 4), max(1, frame.shape[0] // 4)), interpolation=cv2.INTER_AREA)
    y = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    s = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1]
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    return [round(float(y.mean()), 2), round(float(y.std()), 2), round(float((y >= 250).mean() * 100), 3),
            round(float(s.mean()), 2), round(float(lab[..., 1].mean() - 128), 3), round(float(lab[..., 2].mean() - 128), 3)]


def _hp_std(v, k=31):
    pad = k // 2
    smooth = np.convolve(np.pad(v, pad, mode="reflect"), np.ones(k) / k, mode="valid")
    return float((v - smooth).std())


def thin_lines(frame):
    best = 0.0
    for c in range(3):
        v = frame[..., c].astype(np.float32).mean(axis=0)
        m = np.median(sliding_window_view(np.pad(v, 2, mode="edge"), 5), axis=1)
        best = max(best, float(np.sort(np.abs(v - m))[-8:].mean()))
    return round(best, 3)


def stripe_metrics(frame):
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return [thin_lines(frame), round(_hp_std(g.mean(axis=0)), 3)]


def recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def grab(out, secs=30.0, host=None):
    host = host or config.CAMERA_TCP_HOST
    os.makedirs(out, exist_ok=True)
    sock = socket.create_connection((host, config.CAMERA_TCP_PORT), timeout=10)
    sock.settimeout(config.TCP_RECV_TIMEOUT_SEC)
    frames = []                       # (t, bytes) — 받는 동안엔 저장·계산하지 않는다(FPS 를 깎지 않게)
    t0 = time.monotonic()
    try:
        while time.monotonic() - t0 < secs:
            h = recv_exact(sock, 4)
            if h is None:
                break
            n = struct.unpack("<I", h)[0]
            if n == 0 or n > config.TCP_MAX_FRAME_BYTES:
                print(f"비정상 프레임 크기 {n} — 멈춤")
                break
            d = recv_exact(sock, n)
            if d is None:
                break
            frames.append((time.monotonic() - t0, d))
    finally:
        sock.close()
    with open(os.path.join(out, "times.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t_sec", "jpeg_bytes"])
        for i, (t, d) in enumerate(frames):
            with open(os.path.join(out, f"f{i:04d}.jpg"), "wb") as g:
                g.write(d)
            w.writerow([i, round(t, 3), len(d)])
    with open(os.path.join(out, "host.txt"), "w") as f:
        f.write(f"{host} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    analyze(out)


def analyze(out):
    times = list(csv.DictReader(open(os.path.join(out, "times.csv"))))
    rows, bad = [], 0
    for r in times:
        i, t, nb = int(r["frame"]), float(r["t_sec"]), int(r["jpeg_bytes"])
        fr = cv2.imread(os.path.join(out, f"f{i:04d}.jpg"))
        if fr is None:
            bad += 1
            rows.append([i, t, nb, "", ""] + [""] * 8)
            continue
        disp = frame_orient.apply(fr)
        rows.append([i, t, nb, fr.shape[1], fr.shape[0]] + env_metrics(disp) + stripe_metrics(disp))
    hdr = ["frame", "t_sec", "jpeg_bytes", "w", "h", "brightness", "contrast", "clip_pct", "saturation",
           "lab_a", "lab_b", "thin_lines", "stripe_v"]
    with open(os.path.join(out, "frames.csv"), "w", newline="") as f:
        csv.writer(f).writerows([hdr] + rows)

    good = [r for r in rows if r[3] != ""]
    ts = [r[1] for r in rows]
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    dur = ts[-1] - ts[0] if len(ts) > 1 else 0.0

    def col(name):
        j = hdr.index(name)
        return np.array([r[j] for r in good], dtype=float)

    def stat(name):
        v = col(name)
        return {"중앙": round(float(np.median(v)), 3), "90%": round(float(np.percentile(v, 90)), 3),
                "최대": round(float(v.max()), 3)} if len(v) else None

    thin, sat = col("thin_lines"), col("saturation")
    summ = {
        "받은_프레임": len(rows), "깨진_프레임": bad,
        "FPS": round((len(ts) - 1) / dur, 2) if dur > 0 else None,
        "최대_받기간격_초": round(max(gaps), 3) if gaps else None,
        f"끊김_{GAP_SEC}초초과": sum(g > GAP_SEC for g in gaps),
        f"줄보이는_장면(가는줄>{THIN_VISIBLE})": f"{int((thin > THIN_VISIBLE).sum())}/{len(thin)} ({(thin > THIN_VISIBLE).mean() * 100:.1f}%)",
        "색틀어짐_장면(채도>32)": f"{int((sat > 32).sum())}/{len(sat)}",
        **{k: stat(k) for k in ["thin_lines", "saturation", "lab_a", "lab_b", "brightness", "stripe_v", "jpeg_bytes"]},
    }
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(summ, f, ensure_ascii=False, indent=1)

    # 훑어보기 판(8장 고르게) + 가는줄 최댓값 장면 원본 크기
    if good:
        j = hdr.index("thin_lines")
        idx = np.linspace(0, len(good) - 1, min(8, len(good))).astype(int)
        tiles = []
        for k in idx:
            fr = frame_orient.apply(cv2.imread(os.path.join(out, f"f{good[k][0]:04d}.jpg")))
            t = cv2.resize(fr, (300, int(300 * fr.shape[0] / fr.shape[1])))
            cv2.putText(t, f"#{good[k][0]} {good[k][1]:.1f}s L{good[k][j]:.1f}", (6, 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            tiles.append(t)
        while len(tiles) % 4:
            tiles.append(np.zeros_like(tiles[0]))
        sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)])
        cv2.imwrite(os.path.join(out, "훑어보기.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
        worst = max(good, key=lambda r: r[j])
        cv2.imwrite(os.path.join(out, "가는줄최대.png"),
                    frame_orient.apply(cv2.imread(os.path.join(out, f"f{worst[0]:04d}.jpg"))))
        summ["가는줄최대_프레임"] = worst[0]
    print(json.dumps(summ, ensure_ascii=False, indent=1))


def compare(a, b):
    sa, sb = (json.load(open(os.path.join(p, "summary.json"))) for p in (a, b))
    na, nb = (os.path.basename(p.rstrip("/")) for p in (a, b))
    print(f"| 지표 | {na} | {nb} |\n|---|---|---|")
    for k in sa:
        va, vb = sa[k], sb.get(k)
        f = lambda v: f"중앙 {v['중앙']} · 90% {v['90%']} · 최대 {v['최대']}" if isinstance(v, dict) else v
        print(f"| {k} | {f(va)} | {f(vb)} |")


if __name__ == "__main__":
    if sys.argv[1] == "grab":
        grab(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 30.0, sys.argv[4] if len(sys.argv) > 4 else None)
    elif sys.argv[1] == "analyze":
        analyze(sys.argv[2])
    elif sys.argv[1] == "compare":
        compare(sys.argv[2], sys.argv[3])
