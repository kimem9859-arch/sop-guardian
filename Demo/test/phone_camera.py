#!/usr/bin/env python3
"""휴대폰 카메라 다리 — 휴대폰 앱(IP Webcam 등)이 내보내는 영상(MJPEG · RTSP · 파일)을 받아 **안경과 같은 형식**
(포트 8888 · 4바이트 길이(<I) + JPEG)으로 시연 프로그램에 넘긴다(2026-11-25 현장 — 안경 카메라 고장 대비 · 사용자 제안).

실행(Rpi5/Demo):
  python3 test/phone_camera.py --url http://<휴대폰 주소>:8080/video [--rotate 0|90|180|270] [--fps 20] [--port 8888]
시연(다른 창):
  SOP_CAMERA_HOST=127.0.0.1 SOP_GLASS_FINDER=0 ./run_demo.sh

🔑 시연 프로그램은 받은 장을 「상하 반전 → 보정 → 반시계 90°」로 돌린다(frame_orient) — 그래서 여기서 거꾸로 돌려 보낸다
   (fake_camera.unorient 와 같은 규칙). 휴대폰을 세로로 들고 찍은 장이 시연 화면에 똑바로 서게 --rotate 로 맞춘다.
🔑 보내는 크기 = 960×720 — 안경 보정 파일(1024×768 · 640×480)과 크기가 달라 **안경 렌즈용 왜곡 펴기가 걸리지 않는다**
   (휴대폰 렌즈에 안경 보정을 걸면 오히려 휜다 · 보정 파일은 크기로 고른다 — frame_orient.calibration_path).
🔴 잃는 것 = 안경 마이크 · 스피커(음성비서) — 화면 · 판정 · 차단 · 모니터링은 그대로 돈다.
"""
import argparse
import os
import socket
import struct
import sys
import threading
import time

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fake_camera import unorient  # noqa: E402  — 같은 폴더(test/)

OUT_W, OUT_H = 720, 960          # 시연 화면 방향(세로) 크기 — 보낼 때는 960×720(가로)이 된다


class Latest:
    """휴대폰 영상(MJPEG)을 **바이트 그대로** 계속 읽어 가장 최근 JPEG 한 장만 들고 있는다.
    🔑 풀기 · 돌리기 · 다시 압축은 보낼 때(1초 fps 번)만 — 처음 판은 모든 장을 풀고 다시 압축해 CPU 83% 를 쓰고,
       영상 읽기 도구(FFmpeg)가 안쪽에 장면을 쌓아 휴대폰보다 늦게 보였다(11-25 현장 사용자 「반응 속도 차이」)."""

    def __init__(self, url, rotate):
        self.url, self.rotate = url, rotate
        self.raw, self.n, self.err = None, 0, ""
        self._lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def fit(self, raw):
        import numpy as np
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return None
        rot = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(self.rotate)
        if rot is not None:
            img = cv2.rotate(img, rot)
        h, w = img.shape[:2]                       # 세로 3:4 로 가운데를 잘라 맞춘다
        if w / h > OUT_W / OUT_H:
            nw = int(h * OUT_W / OUT_H); x = (w - nw) // 2; img = img[:, x:x + nw]
        elif w / h < OUT_W / OUT_H:
            nh = int(w * OUT_H / OUT_W); y = (h - nh) // 2; img = img[y:y + nh]
        if img.shape[1] != OUT_W or img.shape[0] != OUT_H:
            img = cv2.resize(img, (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", unorient(img), [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buf.tobytes() if ok else None

    def _run(self):
        import urllib.request
        while True:
            try:
                r = urllib.request.urlopen(self.url, timeout=5)
                self.err, buf = "", b""
                while True:
                    c = r.read1(65536) if hasattr(r, "read1") else r.read(16384)
                    if not c:
                        raise EOFError("휴대폰 영상이 끝났다")
                    buf += c
                    last = None
                    while True:                       # 다 받은 JPEG(FFD8 … FFD9) 중 마지막 것만 남긴다
                        a = buf.find(b"\xff\xd8")
                        b = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
                        if a < 0 or b < 0:
                            break
                        last, buf = buf[a:b + 2], buf[b + 2:]
                    if len(buf) > 4_000_000:
                        buf = b""
                    if last is not None:
                        with self._lock:
                            self.raw, self.n = last, self.n + 1
            except Exception as e:                    # noqa: BLE001
                self.err = f"휴대폰 영상 끊김({type(e).__name__}) — 다시 연다"
                time.sleep(1)

    def get(self):
        with self._lock:
            return self.raw, self.n


def serve(src, port, fps):
    """시연에 보낸다 — 🔑 새 손님이 오면 옛 손님을 버리고 갈아탄다(안경 펌웨어와 같은 규칙).
    🔴 처음 판은 휴대폰이 멈춘 동안 옛 연결을 붙든 채 새 연결을 못 받아, 시연이 5번 실패하고 재시도를 멈췄다(11-25 현장)."""
    import select
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port)); srv.listen(4)
    print(f"[휴대폰 다리] 포트 {port} 에서 시연 프로그램을 기다린다 · 1초 최대 {fps:g}장", flush=True)
    cli, last, t0, sent = None, -1, time.time(), 0
    while True:
        if select.select([srv], [], [], 0 if cli else 1.0)[0]:
            new, addr = srv.accept()
            if cli is not None:
                cli.close()
                print("[휴대폰 다리] 새 연결이 와서 옛 연결을 버린다", flush=True)
            cli, last = new, -1
            print(f"[휴대폰 다리] 시연 연결 {addr[0]}", flush=True)
        if cli is None:
            continue
        raw, n = src.get()
        if raw is None or n == last:
            time.sleep(0.005); continue
        last = n
        jpg = src.fit(raw)
        if jpg is None:
            continue
        try:
            cli.sendall(struct.pack("<I", len(jpg)) + jpg)
        except OSError as e:
            print(f"[휴대폰 다리] 시연 연결 끊김 — {e}", flush=True)
            cli.close(); cli = None
            continue
        sent += 1
        if time.time() - t0 >= 10:
            print(f"[휴대폰 다리] {sent / (time.time() - t0):.1f}장/초 보냄{' · ' + src.err if src.err else ''}", flush=True)
            t0, sent = time.time(), 0
        time.sleep(max(0.0, 1.0 / fps - 0.002))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="휴대폰 영상 주소(MJPEG · 예: http://10.183.227.149:8080/video)")
    ap.add_argument("--rotate", type=int, default=0, choices=(0, 90, 180, 270), help="시계 방향으로 돌려 똑바로 세우기")
    ap.add_argument("--fps", type=float, default=20.0)
    ap.add_argument("--port", type=int, default=8888)
    a = ap.parse_args()
    src = Latest(a.url, a.rotate)
    for _ in range(100):
        if src.get()[0] is not None:
            break
        time.sleep(0.1)
    print(f"[휴대폰 다리] 휴대폰 영상 {'받는 중' if src.get()[0] is not None else '아직 없음 — ' + (src.err or '기다리는 중')}", flush=True)
    serve(src, a.port, a.fps)


if __name__ == "__main__":
    main()
