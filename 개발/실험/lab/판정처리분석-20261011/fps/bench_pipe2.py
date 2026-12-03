"""파이프라인 비교 — 공급 50fps(20ms 틱)로 처리 쪽이 병목이 되게 한다. 주 스레드 = GIL 잡는 추론 33ms.
A 직렬(지금 모양) · B 전처리 스레드 · C 전처리 자식 프로세스(공유 메모리). CPU 전용."""
import glob, os, sys, threading, time, statistics as st, multiprocessing as mp
sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import cv2, numpy as np
FR = sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]
TICK = 0.020

def gil_n():
    N = 200000
    t = time.perf_counter(); sum(range(N)); return int(N * 0.033 / (time.perf_counter() - t))

def proc_worker(name, shape, seq, stop):
    from multiprocessing import shared_memory
    import cv2 as c2, numpy as npx, frame_orient as fo
    jp = [open(p, "rb").read() for p in FR]; maps = fo.load_undistort(1024, 768)[0]
    shm = shared_memory.SharedMemory(name=name); bufs = npx.ndarray((2,) + shape, npx.uint8, buffer=shm.buf)
    i = 0; nxt = time.perf_counter()
    while not stop.is_set():
        nxt += TICK
        f = fo.apply_full(c2.imdecode(npx.frombuffer(jp[i % len(jp)], npx.uint8), c2.IMREAD_COLOR), maps)
        bufs[(i + 1) % 2][...] = f
        with seq.get_lock(): seq.value = i + 1
        i += 1
        d = nxt - time.perf_counter()
        if d > 0: time.sleep(d)
    del bufs; shm.close()

def main():
    import frame_orient as fo
    jp = [open(p, "rb").read() for p in FR]; maps = fo.load_undistort(1024, 768)[0]; N = gil_n()
    # A 직렬
    ts = []
    for i in range(60):
        t0 = time.perf_counter()
        fo.apply_full(cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR), maps); sum(range(N))
        ts.append((time.perf_counter() - t0) * 1000)
    print(f"A 직렬(지금 모양)        한 장 med {st.median(ts[3:]):5.1f} ms → {1000/st.median(ts[3:]):4.1f} fps")
    # B 스레드
    latest = [None, 0]; lock = threading.Lock(); stop = threading.Event(); pre = []
    def prep():
        i = 0; nxt = time.perf_counter()
        while not stop.is_set():
            nxt += TICK; t0 = time.perf_counter()
            f = fo.apply_full(cv2.imdecode(np.frombuffer(jp[i % 120], np.uint8), cv2.IMREAD_COLOR), maps)
            pre.append((time.perf_counter() - t0) * 1000)
            with lock: latest[0], latest[1] = f, latest[1] + 1
            i += 1; d = nxt - time.perf_counter()
            if d > 0: time.sleep(d)
    th = threading.Thread(target=prep); th.start(); time.sleep(0.2)
    ts = []; last = 0
    for k in range(60):
        t0 = time.perf_counter()
        while True:
            with lock:
                if latest[1] != last: f, last = latest[0], latest[1]; break
            time.sleep(0.0005)
        sum(range(N)); ts.append((time.perf_counter() - t0) * 1000)
    stop.set(); th.join()
    print(f"B 전처리 스레드          한 장 med {st.median(ts[3:]):5.1f} ms → {1000/st.median(ts[3:]):4.1f} fps · 전처리 스레드 디코드+방향 med {st.median(pre[3:]):4.1f} ms")
    # C 프로세스
    from multiprocessing import shared_memory
    ctx = mp.get_context("spawn")
    f0 = fo.apply_full(cv2.imdecode(np.frombuffer(jp[0], np.uint8), cv2.IMREAD_COLOR), maps)
    shm = shared_memory.SharedMemory(create=True, size=2 * f0.nbytes); seq = ctx.Value("i", 0); stp = ctx.Event()
    p = ctx.Process(target=proc_worker, args=(shm.name, f0.shape, seq, stp)); p.start()
    bufs = np.ndarray((2,) + f0.shape, np.uint8, buffer=shm.buf)
    while seq.value < 2: time.sleep(0.01)
    ts = []; last = 0
    for k in range(60):
        t0 = time.perf_counter()
        while True:
            with seq.get_lock(): s = seq.value
            if s != last: last = s; f = bufs[s % 2].copy(); break
            time.sleep(0.0005)
        sum(range(N)); ts.append((time.perf_counter() - t0) * 1000)
    stp.set(); p.join(); del bufs; shm.close(); shm.unlink()
    print(f"C 전처리 자식 프로세스   한 장 med {st.median(ts[3:]):5.1f} ms → {1000/st.median(ts[3:]):4.1f} fps")

if __name__ == "__main__":
    main()
