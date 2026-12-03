"""Hailo InferVStreams.infer 가 GIL 을 쥐는지 실측 — 추론 스레드가 도는 동안 주 스레드의 파이썬 계산량을 비교."""
import sys
import threading
import time

import numpy as np

sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import detector  # noqa: E402

SEC = 5.0


def count_loop(sec):
    n, end = 0, time.perf_counter() + sec
    while time.perf_counter() < end:
        n += 1
    return n


def with_worker(work):
    stop = threading.Event()
    calls = [0]

    def run():
        while not stop.is_set():
            work()
            calls[0] += 1
    th = threading.Thread(target=run, daemon=True)
    th.start()
    time.sleep(0.5)
    n = count_loop(SEC)
    stop.set()
    th.join()
    return n, calls[0]


det = detector.HailoDetector()
img = np.zeros((768, 1024, 3), dtype=np.uint8)
t = time.perf_counter()
for _ in range(20):
    det.detect(img)
per = (time.perf_counter() - t) / 20
print(f"추론 한 번 {per * 1000:.1f}ms")

base = count_loop(SEC)
print(f"혼자          : 주 스레드 계산 {base:,}")
n, c = with_worker(lambda: time.sleep(per))
print(f"+ sleep 스레드: 주 스레드 계산 {n:,} ({n / base:.0%}) · 잠 {c}번  ← GIL 놓는 대조")
n, c = with_worker(lambda: det.detect(img))
print(f"+ 추론 스레드 : 주 스레드 계산 {n:,} ({n / base:.0%}) · 추론 {c}번")

x = {det._in_name: np.zeros((1, 640, 640, 3), dtype=np.uint8)}
t = time.perf_counter()
for _ in range(20):
    det._pipeline.infer(x)
print(f"infer 호출만 한 번 {(time.perf_counter() - t) / 20 * 1000:.1f}ms")
n, c = with_worker(lambda: det._pipeline.infer(x))
print(f"+ infer 호출만: 주 스레드 계산 {n:,} ({n / base:.0%}) · 추론 {c}번")
