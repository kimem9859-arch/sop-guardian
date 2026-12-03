"""CPU 전용 벤치 — Hailo·카메라·시연 프로그램을 쓰지 않는다.

입력 = ~/lab/화면검사/20261011_②A_뒤/f*.jpg (카메라 원본 XGA 1024×768 JPEG · cam_grab 저장본)
보정 = Demo/camera_calibration_1024x768.npz (frame_orient.load_undistort 그대로)
"""
import glob
import os
import statistics as st
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
DEMO = "/home/pi/sop-project/Rpi5/Demo"
sys.path.insert(0, DEMO)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import config  # noqa: E402
import frame_orient  # noqa: E402

FR = sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]
JP = [open(p, "rb").read() for p in FR]
print(f"frames {len(JP)} · jpeg bytes med {st.median(len(j) for j in JP)} · cv2 threads {cv2.getNumThreads()}")


def bench(name, fn, n=None, warm=3):
    data = JP if n is None else JP[:n]
    for j in data[:warm]:
        fn(j)
    ts = []
    for j in data:
        t = time.perf_counter()
        fn(j)
        ts.append((time.perf_counter() - t) * 1000)
    ts.sort()
    print(f"  {name:48s} med {st.median(ts):6.2f}  p95 {ts[int(len(ts)*0.95)-1]:6.2f} ms")
    return st.median(ts)


def dec(j):
    return cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_COLOR)


F0 = [dec(j) for j in JP]
H, W = F0[0].shape[:2]
print(f"raw frame {W}x{H}")
maps, status, path = frame_orient.load_undistort(W, H)
print(f"calib {status} {os.path.basename(path or '')}")

print("== ① 디코드")
bench("cv2.imdecode IMREAD_COLOR (현행)", dec)
bench("cv2.imdecode IMREAD_REDUCED_COLOR_2", lambda j: cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_REDUCED_COLOR_2))
try:
    import simplejpeg
    bench("simplejpeg.decode_jpeg BGR", lambda j: simplejpeg.decode_jpeg(j, colorspace="BGR"))
    bench("simplejpeg.decode_jpeg BGR fastdct+fastupsample", lambda j: simplejpeg.decode_jpeg(j, colorspace="BGR", fastdct=True, fastupsample=True))
    a = dec(JP[0]); b = simplejpeg.decode_jpeg(JP[0], colorspace="BGR")
    print(f"    simplejpeg vs cv2 max|diff| {int(np.abs(a.astype(int)-b.astype(int)).max())}")
except Exception as e:  # noqa: BLE001
    print("  simplejpeg 없음", e)

print("== ② 방향 보정")
it = iter(range(10**9))


def cur_orient(j, _c=[0]):
    f = F0[_c[0] % len(F0)]; _c[0] += 1
    return frame_orient.rotate(frame_orient.undistort(frame_orient.flip(f), maps))


def only(fn):
    def g(j, _c=[0]):
        f = F0[_c[0] % len(F0)]; _c[0] += 1
        return fn(f)
    return g


bench("flip+remap+rotate (현행)", cur_orient)
bench("  flip 만", only(lambda f: cv2.flip(f, 0)))
bench("  remap 만 (16SC2 · LINEAR)", only(lambda f: cv2.remap(f, maps[0], maps[1], cv2.INTER_LINEAR)))
bench("  rotate 만", only(lambda f: cv2.rotate(f, cv2.ROTATE_90_COUNTERCLOCKWISE)))

# 합친 맵: 출력(회전 뒤 768×1024) 좌표 → 원본(반전 전) 좌표
mx, my = cv2.convertMaps(maps[0], maps[1], cv2.CV_32FC1)      # 반전된 영상 기준 원본 좌표(float)
my_raw = (H - 1) - my                                          # 반전 풀기: 반전 영상 y → 원본 y
cmx = cv2.rotate(mx, cv2.ROTATE_90_COUNTERCLOCKWISE)           # 출력 픽셀 (i,j) 는 회전 전 (j, W-1-i)
cmy = cv2.rotate(my_raw, cv2.ROTATE_90_COUNTERCLOCKWISE)
c16 = cv2.convertMaps(cmx, cmy, cv2.CV_16SC2)
bench("합친 맵 remap 한 번 (16SC2 · LINEAR)", only(lambda f: cv2.remap(f, c16[0], c16[1], cv2.INTER_LINEAR)))
bench("합친 맵 remap 한 번 (32F · LINEAR)", only(lambda f: cv2.remap(f, cmx, cmy, cv2.INTER_LINEAR)))
diffs = []
for f in F0[:30]:
    a = frame_orient.rotate(frame_orient.undistort(frame_orient.flip(f), maps))
    b = cv2.remap(f, c16[0], c16[1], cv2.INTER_LINEAR)
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    diffs.append((int(d.max()), float((d > 0).mean() * 100), float((d > 2).mean() * 100), a.shape == b.shape))
print(f"    합친 맵 vs 현행 — max|diff| {max(x[0] for x in diffs)} · 다른 화소 {st.median(x[1] for x in diffs):.2f}% · "
      f">2 차이 {st.median(x[2] for x in diffs):.3f}% · 모양 같음 {all(x[3] for x in diffs)}")
# 반전·회전은 정수 이동이라 맵에 넣으면 보간 위치만 바뀐다 — 맵 없는(보정 꺼짐) 갈래와 비교용
rot = [frame_orient.rotate(frame_orient.undistort(frame_orient.flip(f), maps)) for f in F0]

print("== ③ 검출 전처리 · 손 전처리 · 화면 넘기기")
bench("detector: resize 640×640 + BGR2RGB", only(lambda f: cv2.cvtColor(cv2.resize(f, (640, 640)), cv2.COLOR_BGR2RGB)) if False else
      (lambda j, _c=[0]: cv2.cvtColor(cv2.resize(rot[(_c.__setitem__(0, _c[0]+1) or _c[0]) % len(rot)], (640, 640)), cv2.COLOR_BGR2RGB)))
bench("hand: BGR2RGB 전체(768×1024)", lambda j, _c=[0]: cv2.cvtColor(rot[(_c.__setitem__(0, _c[0]+1) or _c[0]) % len(rot)], cv2.COLOR_BGR2RGB))
bench("hand: resize 192 (팜 입력)", lambda j, _c=[0]: cv2.resize(rot[(_c.__setitem__(0, _c[0]+1) or _c[0]) % len(rot)], (144, 192)))
bench("frame.copy() (hand_in 사본)", lambda j, _c=[0]: rot[(_c.__setitem__(0, _c[0]+1) or _c[0]) % len(rot)].copy())

from PyQt6.QtCore import QSize, Qt  # noqa: E402
from PyQt6.QtGui import QGuiApplication, QImage, QPixmap  # noqa: E402
app = QGuiApplication(sys.argv)


def to_qimage(f):
    rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    return QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()


bench("출력: BGR2RGB + QImage(...).copy() (현행 emit 전)", lambda j, _c=[0]: to_qimage(rot[(_c.__setitem__(0, _c[0]+1) or _c[0]) % len(rot)]))
QIMG = [to_qimage(f) for f in rot[:20]]


def fit(q, size):
    s = q.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    return s.copy((s.width() - size.width()) // 2, (s.height() - size.height()) // 2, size.width(), size.height())


LABEL_FULL = QSize(1706, 1280)   # 1920×1280 전체 화면 · 4:3 높이 채움(_relayout)
LABEL_WIN = QSize(960, 720)      # 1280×720 창
for nm, sz in (("1706×1280 전체화면", LABEL_FULL), ("960×720 창", LABEL_WIN)):
    bench(f"GUI: _fit_to_label Smooth → {nm}", lambda j, _c=[0], sz=sz: fit(QIMG[_c[0] % 20], sz), n=40)
    bench(f"GUI: _fit_to_label + QPixmap.fromImage → {nm}", lambda j, _c=[0], sz=sz: QPixmap.fromImage(fit(QIMG[_c[0] % 20], sz)), n=40)
    bench(f"GUI: Fast(최근접) 변환 → {nm}", lambda j, _c=[0], sz=sz: QPixmap.fromImage(
        QIMG[_c[0] % 20].scaled(sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.FastTransformation)), n=40)

print("== ④ GIL 시험 — 디코드 스레드가 도는 동안 주 스레드가 무엇을 하나")


def run_decoder(sec, out, stop):
    i = 0
    while not stop.is_set():
        t = time.perf_counter()
        cv2.imdecode(np.frombuffer(JP[i % len(JP)], np.uint8), cv2.IMREAD_COLOR)
        out.append((time.perf_counter() - t) * 1000)
        i += 1


def trial(name, main_work, sec=3.0):
    out, stop = [], threading.Event()
    th = threading.Thread(target=run_decoder, args=(sec, out, stop))
    th.start()
    t_end = time.perf_counter() + sec
    k = 0
    while time.perf_counter() < t_end:
        main_work(k); k += 1
    stop.set(); th.join()
    out = out[3:]
    out.sort()
    print(f"  {name:52s} 디코드 med {st.median(out):6.2f} p95 {out[int(len(out)*.95)-1]:6.2f} ms · n {len(out)} · 주 스레드 반복 {k}")


trial("주 스레드 쉼(sleep)", lambda k: time.sleep(0.01))
trial("주 스레드 = QImage.scaled Smooth 1706×1280 연속", lambda k: QPixmap.fromImage(fit(QIMG[k % 20], LABEL_FULL)))
big = cv2.cvtColor(rot[0], cv2.COLOR_BGR2RGB)
trial("주 스레드 = cv2.resize CUBIC 1706×2275 연속(GIL 놓음·대조)", lambda k: cv2.resize(big, (1706, 2275), interpolation=cv2.INTER_CUBIC))
trial("주 스레드 = 순수 파이썬 루프(GIL 잡음·대조)", lambda k: sum(range(20000)))


# 실제 모양 — 처리 루프가 emit 하자마자 다음 프레임 디코드 · 화면은 그 프레임을 1번 그린다
def real_pattern(name, gui_fn, frames=150):
    import queue
    q = queue.Queue()
    dts = []

    def gui():
        while True:
            x = q.get()
            if x is None:
                return
            gui_fn(x)

    g = threading.Thread(target=gui); g.start()
    for i in range(frames):
        t = time.perf_counter()
        f = cv2.imdecode(np.frombuffer(JP[i % len(JP)], np.uint8), cv2.IMREAD_COLOR)
        dts.append((time.perf_counter() - t) * 1000)
        f = frame_orient.rotate(frame_orient.undistort(frame_orient.flip(f), maps))
        time.sleep(0.045)                       # Hailo 검출+손 자리(약 45ms · GIL 놓음 가정)
        q.put(to_qimage(f))                     # emit
    q.put(None); g.join()
    dts = dts[3:]; dts.sort()
    print(f"  {name:52s} 디코드 med {st.median(dts):6.2f} p95 {dts[int(len(dts)*.95)-1]:6.2f} ms")


real_pattern("실제 모양 · 화면 = Smooth 1706×1280 + fromImage", lambda q: QPixmap.fromImage(fit(q, LABEL_FULL)))
real_pattern("실제 모양 · 화면 없음", lambda q: None)
