"""화면 표시 안 벤치 — 확대를 cv2(GIL 놓음)로 처리 스레드에서 하고 화면 스레드는 fromImage 만.

CPU 전용 · Qt offscreen · Hailo·카메라 안 씀.
"""
import glob
import os
import queue
import statistics as st
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import frame_orient  # noqa: E402
from PyQt6.QtCore import QSize, Qt  # noqa: E402
from PyQt6.QtGui import QGuiApplication, QImage, QPixmap  # noqa: E402

app = QGuiApplication(sys.argv)
FR = sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]
JP = [open(p, "rb").read() for p in FR]
maps = frame_orient.load_undistort(1024, 768)[0]
ROT = [frame_orient.apply_full(cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_COLOR), maps) for j in JP]
LW, LH = 1706, 1280


def med(fn, n=60):
    for i in range(3):
        fn(i)
    ts = []
    for i in range(n):
        t = time.perf_counter(); fn(i); ts.append((time.perf_counter() - t) * 1000)
    ts.sort()
    return st.median(ts), ts[int(n * .95) - 1]


def cv_fit(f, lw=LW, lh=LH):
    """_fit_to_label 과 같은 결과 영역(채우고 가운데 자르기)을 cv2 로 — 먼저 자르고 확대."""
    h, w = f.shape[:2]
    s = max(lw / w, lh / h)
    cw, ch = int(round(lw / s)), int(round(lh / s))
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return cv2.resize(f[y0:y0 + ch, x0:x0 + cw], (lw, lh), interpolation=cv2.INTER_LINEAR)


def to_q888(f):
    rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
    h, w, _ = rgb.shape
    return QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


def to_q32(f):
    bgra = cv2.cvtColor(f, cv2.COLOR_BGR2BGRA)
    h, w, _ = bgra.shape
    return QImage(bgra.data, w, h, 4 * w, QImage.Format.Format_RGB32).copy()


def qt_fit(q):
    s = q.scaled(QSize(LW, LH), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    return s.copy((s.width() - LW) // 2, (s.height() - LH) // 2, LW, LH)


def qt_crop_then_fit(q):
    """Qt 안에서 먼저 자르고 확대 — 결과 영역은 같고 확대 출력이 3.9 → 2.2 Mpx."""
    w, h = q.width(), q.height()
    s = max(LW / w, LH / h)
    cw, ch = int(round(LW / s)), int(round(LH / s))
    return q.copy((w - cw) // 2, (h - ch) // 2, cw, ch).scaled(QSize(LW, LH), Qt.AspectRatioMode.IgnoreAspectRatio,
                                                               Qt.TransformationMode.SmoothTransformation)


print("== 처리 스레드 쪽 추가 비용 (GIL 놓는 cv2)")
print("  cv2 자르고 확대 1706×1280 LINEAR          med %.2f p95 %.2f" % med(lambda i: cv_fit(ROT[i % 120])))
print("  + BGR2RGB + QImage RGB888 copy          med %.2f p95 %.2f" % med(lambda i: to_q888(cv_fit(ROT[i % 120]))))
print("  + BGR2BGRA + QImage RGB32 copy          med %.2f p95 %.2f" % med(lambda i: to_q32(cv_fit(ROT[i % 120]))))
Q888 = [to_q888(cv_fit(f)) for f in ROT[:20]]
Q32 = [to_q32(cv_fit(f)) for f in ROT[:20]]
QFULL = [to_q888(f) for f in ROT[:20]]
print("== 화면 스레드 쪽 (GIL 잡음)")
print("  현행 Qt Smooth 확대+자르기+fromImage      med %.2f p95 %.2f" % med(lambda i: QPixmap.fromImage(qt_fit(QFULL[i % 20]))))
print("  Qt 먼저 자르고 Smooth 확대+fromImage      med %.2f p95 %.2f" % med(lambda i: QPixmap.fromImage(qt_crop_then_fit(QFULL[i % 20]))))
print("  fromImage 만 (1706×1280 RGB888)         med %.2f p95 %.2f" % med(lambda i: QPixmap.fromImage(Q888[i % 20])))
print("  fromImage 만 (1706×1280 RGB32)          med %.2f p95 %.2f" % med(lambda i: QPixmap.fromImage(Q32[i % 20])))
# 결과 차이(참고) — Qt Smooth 와 cv2 LINEAR 는 같은 그림이 아니다(표시 전용)
a = qt_fit(QFULL[0]).convertToFormat(QImage.Format.Format_RGB888)
b = Q888[0]
pa = np.frombuffer(a.constBits().asstring(a.sizeInBytes()), np.uint8).reshape(LH, a.bytesPerLine())[:, :LW * 3]
pb = np.frombuffer(b.constBits().asstring(b.sizeInBytes()), np.uint8).reshape(LH, b.bytesPerLine())[:, :LW * 3]
d = np.abs(pa.astype(int) - pb.astype(int))
print(f"  표시 그림 차이(Qt Smooth vs cv2 LINEAR) 평균 {d.mean():.2f} · 99% {np.percentile(d, 99):.0f} (0~255)")


def real_pattern(name, cam_extra, gui_fn, frames=150):
    """처리 루프 흉내: 디코드 → 방향 → (Hailo 자리 45ms · sleep=GIL 놓음) → [cam_extra] → emit. 화면 스레드가 받아 gui_fn."""
    q = queue.Queue()
    dts, ors, gts = [], [], []

    def gui():
        while True:
            x = q.get()
            if x is None:
                return
            t = time.perf_counter(); gui_fn(x); gts.append((time.perf_counter() - t) * 1000)

    g = threading.Thread(target=gui); g.start()
    t_all = time.perf_counter()
    for i in range(frames):
        t = time.perf_counter()
        f = cv2.imdecode(np.frombuffer(JP[i % len(JP)], np.uint8), cv2.IMREAD_COLOR)
        dts.append((time.perf_counter() - t) * 1000)
        t = time.perf_counter()
        f = frame_orient.apply_full(f, maps)
        ors.append((time.perf_counter() - t) * 1000)
        time.sleep(0.045)
        q.put(cam_extra(f))
    q.put(None); g.join()
    per = (time.perf_counter() - t_all) * 1000 / frames
    dts = sorted(dts[3:]); ors = sorted(ors[3:])
    print(f"  {name:44s} 디코드 med {st.median(dts):5.2f} · 방향 med {st.median(ors):5.2f} · 화면 med {st.median(gts):5.2f} · 한 장 {per:5.1f} ms")


print("== 실제 모양(처리 스레드 + 화면 스레드)")
real_pattern("현행: 전체 QImage → Qt Smooth 확대", to_q888, lambda q: QPixmap.fromImage(qt_fit(q)))
real_pattern("안: Qt 먼저 자르고 확대", to_q888, lambda q: QPixmap.fromImage(qt_crop_then_fit(q)))
real_pattern("안: cv2 확대(처리 스레드) → fromImage RGB888", lambda f: (to_q888(f), to_q888(cv_fit(f))), lambda qq: QPixmap.fromImage(qq[1]))
real_pattern("안: cv2 확대(처리 스레드) → fromImage RGB32", lambda f: (to_q888(f), to_q32(cv_fit(f))), lambda qq: QPixmap.fromImage(qq[1]))
real_pattern("기준: 화면 없음", to_q888, lambda q: None)
