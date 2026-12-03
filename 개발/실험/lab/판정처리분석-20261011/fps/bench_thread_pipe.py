"""스레드 파이프라인 흉내 — 전처리 스레드(디코드+방향) + 주 스레드(GIL 잡는 추론 33ms). CPU 전용."""
import glob, os, sys, threading, time, statistics as st
sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import cv2, numpy as np, frame_orient as fo
jp = [open(p, "rb").read() for p in sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]]
maps = fo.load_undistort(1024, 768)[0]
N = 200000
t = time.perf_counter(); sum(range(N)); N = int(N * 0.033 / (time.perf_counter() - t))
latest = [None]; lock = threading.Lock(); ev = threading.Event(); stop = threading.Event(); pre = []
def prep():
    i = 0
    while not stop.is_set():
        t0 = time.perf_counter()
        f = fo.apply_full(cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR), maps)
        pre.append((time.perf_counter() - t0) * 1000)
        with lock: latest[0] = f
        ev.set(); i += 1
        time.sleep(0.04)  # 카메라 약 25fps
th = threading.Thread(target=prep); th.start()
ts = []
for k in range(80):
    t0 = time.perf_counter()
    ev.wait(); ev.clear()
    with lock: f = latest[0]
    sum(range(N))
    ts.append((time.perf_counter() - t0) * 1000)
stop.set(); th.join()
print(f"스레드 파이프라인: 한 장 med {st.median(ts[5:]):5.1f} ms · 전처리 스레드의 디코드+방향 med {st.median(pre[5:]):5.1f} ms (혼자면 약 10.7)")
