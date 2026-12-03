"""코어 사용 벤치 — cv2 스레드 수 · 디코드 병렬(스레드·프로세스) · 다중 프로세스 전처리 흉내.

CPU 전용 · Qt·Hailo·카메라 안 씀. 자식 프로세스는 spawn(cv2·numpy·frame_orient 만 import).
"""
import glob
import multiprocessing as mp
import os
import statistics as st
import sys
import threading
import time

DEMO = "/home/pi/sop-project/Rpi5/Demo"
sys.path.insert(0, DEMO)
import cv2  # noqa: E402
import numpy as np  # noqa: E402

FR = sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]


def load():
    return [open(p, "rb").read() for p in FR]


def med_ms(fn, n=80):
    for i in range(3):
        fn(i)
    ts = []
    for i in range(n):
        t = time.perf_counter(); fn(i); ts.append((time.perf_counter() - t) * 1000)
    return st.median(ts)


# ---------- 자식 프로세스 작업 ----------
def _decode_worker(n, out_q):
    import cv2 as c2
    import numpy as npx
    c2.setNumThreads(1)
    jp = load()
    t = time.perf_counter()
    for i in range(n):
        c2.imdecode(npx.frombuffer(jp[i % len(jp)], npx.uint8), c2.IMREAD_COLOR)
    out_q.put(n / (time.perf_counter() - t))


def _pre_worker(shm_name, shape, seq, stop):
    """디코드+방향 보정을 계속 해 공유 메모리 두 칸에 번갈아 쓴다. seq = 마지막으로 다 쓴 번호."""
    from multiprocessing import shared_memory
    import cv2 as c2
    import numpy as npx
    import frame_orient as fo
    jp = load()
    maps = fo.load_undistort(1024, 768)[0]
    shm = shared_memory.SharedMemory(name=shm_name)
    bufs = npx.ndarray((2,) + shape, npx.uint8, buffer=shm.buf)
    i = 0
    while not stop.is_set():
        f = fo.apply_full(c2.imdecode(npx.frombuffer(jp[i % len(jp)], npx.uint8), c2.IMREAD_COLOR), maps)
        slot = (i + 1) % 2
        bufs[slot][...] = f
        with seq.get_lock():
            seq.value = i + 1
        i += 1
        time.sleep(0.04)          # 카메라 약 25fps 흉내 — 받는 대로 처리
    del bufs
    shm.close()


def main():
    jp = load()
    import frame_orient as fo
    maps = fo.load_undistort(1024, 768)[0]
    raw = [cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_COLOR) for j in jp]
    rot = [fo.apply_full(f, maps) for f in raw]

    print(f"== ① cv2 스레드 수 — getNumThreads() 기본값 {cv2.getNumThreads()} · 코어 {os.cpu_count()}")
    ops = {
        "imdecode XGA": lambda i: cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR),
        "remap 16SC2": lambda i: cv2.remap(raw[i % 120], maps[0], maps[1], cv2.INTER_LINEAR),
        "rotate CCW90": lambda i: cv2.rotate(raw[i % 120], cv2.ROTATE_90_COUNTERCLOCKWISE),
        "resize 640×640": lambda i: cv2.resize(rot[i % 120], (640, 640)),
        "cvtColor BGR2RGB 전체": lambda i: cv2.cvtColor(rot[i % 120], cv2.COLOR_BGR2RGB),
    }
    for nm, fn in ops.items():
        r = []
        for k in (1, 2, 4):
            cv2.setNumThreads(k); r.append(med_ms(fn))
        print(f"  {nm:22s} 스레드1 {r[0]:5.2f} · 2 {r[1]:5.2f} · 4 {r[2]:5.2f} ms")
    cv2.setNumThreads(4)

    print("== ② 디코드 처리량(장/초) — 한 장은 한 코어에서만 풀린다(libjpeg-turbo)")
    for k in (1, 2, 4):
        cnt = [0]
        stop = threading.Event()

        def th():
            i = 0
            while not stop.is_set():
                cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR); i += 1
            cnt[0] += i
        ts = [threading.Thread(target=th) for _ in range(k)]
        t0 = time.perf_counter()
        [t.start() for t in ts]; time.sleep(2.0); stop.set(); [t.join() for t in ts]
        print(f"  스레드 {k}개: {cnt[0]/(time.perf_counter()-t0):6.1f} 장/초")
    ctx = mp.get_context("spawn")
    for k in (1, 2, 4):
        q = ctx.Queue()
        ps = [ctx.Process(target=_decode_worker, args=(400, q)) for _ in range(k)]
        [p.start() for p in ps]; r = [q.get() for _ in ps]; [p.join() for p in ps]
        print(f"  프로세스 {k}개: {sum(r):6.1f} 장/초")

    print("== ③ 다중 프로세스 전처리 흉내 — 주 스레드는 「GIL 잡는 추론 33ms」만, 디코드+방향은 자식 프로세스")
    N = 200000
    t = time.perf_counter(); sum(range(N)); N = int(N * 0.033 / (time.perf_counter() - t))

    def serial(i):
        f = fo.apply_full(cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR), maps)
        sum(range(N))
        return f
    print(f"  한 스레드 직렬(지금 모양): 한 장 {med_ms(serial, 60):5.1f} ms")
    from multiprocessing import shared_memory
    shape = rot[0].shape
    shm = shared_memory.SharedMemory(create=True, size=2 * rot[0].nbytes)
    seq = ctx.Value("i", 0)
    stop = ctx.Event()
    p = ctx.Process(target=_pre_worker, args=(shm.name, shape, seq, stop))
    p.start()
    bufs = np.ndarray((2,) + shape, np.uint8, buffer=shm.buf)
    while seq.value < 2:
        time.sleep(0.01)
    cp = []

    def mp_step(i):
        t = time.perf_counter()
        with seq.get_lock():
            s = seq.value
        f = bufs[s % 2].copy()          # 최신 칸 복사(실제 구현은 칸 잠금 필요)
        cp.append((time.perf_counter() - t) * 1000)
        sum(range(N))
        return f
    print(f"  자식 프로세스 전처리: 한 장 {med_ms(mp_step, 60):5.1f} ms · 그중 공유 메모리에서 가져오기 {st.median(cp):4.2f} ms")
    stop.set(); p.join()
    del bufs
    shm.close(); shm.unlink()


if __name__ == "__main__":
    main()
