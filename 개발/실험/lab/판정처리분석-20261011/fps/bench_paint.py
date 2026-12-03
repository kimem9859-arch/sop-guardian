"""화면 확대를 어디서 하느냐에 따른 처리 스레드 대기 — 이벤트 루프(app.exec)까지 흉내.

처리 스레드: 디코드(잼) → 방향 보정 → 「Hailo 자리」 = GIL 을 잡은 C 호출 약 33ms(HailoRT 4.23 infer 는 GIL 을 놓지 않음)
             → QImage 만들어 신호(emit, 큐 연결)
화면 스레드: app.exec() 이벤트 루프 · 슬롯이 setPixmap
  A 현행    : 슬롯이 Qt Smooth 확대+자르기 후 setPixmap (파이썬 호출 안 = GIL 잡음)
  B 먼저자름: 슬롯이 먼저 자르고 Qt Smooth 확대
  C 칠할때확대: 슬롯은 4:3 로 자른 원본 크기 pixmap 만 setPixmap, QLabel.setScaledContents(True) —
              확대는 QLabel::paintEvent(C++ · 이벤트 루프 안)에서
CPU 전용 · offscreen · Hailo·카메라 안 씀.
"""
import glob
import os
import statistics as st
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, "/home/pi/sop-project/Rpi5/Demo")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import frame_orient  # noqa: E402
from PyQt6.QtCore import QObject, QRect, QSize, Qt, pyqtSignal  # noqa: E402
from PyQt6.QtGui import QImage, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel  # noqa: E402

MODE = sys.argv[1]
LW, LH = 1706, 1280
app = QApplication(sys.argv[:1])
FR = sorted(glob.glob(os.path.expanduser("~/lab/화면검사/20261011_②A_뒤/f*.jpg")))[:120]
JP = [open(p, "rb").read() for p in FR]
maps = frame_orient.load_undistort(1024, 768)[0]

# GIL 을 잡은 채 도는 C 호출 — 33ms 가 되게 맞춘다
N = 200000
t = time.perf_counter(); sum(range(N)); one = time.perf_counter() - t
N = int(N * 0.033 / one)
t = time.perf_counter(); sum(range(N)); print(f"[{MODE}] GIL 잡는 자리 {1000*(time.perf_counter()-t):.1f}ms")

label = QLabel()
label.resize(LW, LH)
if MODE == "C":
    label.setScaledContents(True)
label.show()


def crop_rect(w, h):
    s = max(LW / w, LH / h)
    cw, ch = int(round(LW / s)), int(round(LH / s))
    return QRect((w - cw) // 2, (h - ch) // 2, cw, ch)


def slot(q):
    if MODE == "A":
        s = q.scaled(QSize(LW, LH), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        label.setPixmap(QPixmap.fromImage(s.copy((s.width() - LW) // 2, (s.height() - LH) // 2, LW, LH)))
    elif MODE == "B":
        label.setPixmap(QPixmap.fromImage(q.copy(crop_rect(q.width(), q.height())).scaled(
            QSize(LW, LH), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)))
    elif MODE == "C":
        label.setPixmap(QPixmap.fromImage(q.copy(crop_rect(q.width(), q.height()))))
    else:
        pass


class Bus(QObject):
    frame = pyqtSignal(QImage)
    done = pyqtSignal()


bus = Bus()
bus.frame.connect(slot)
bus.done.connect(app.quit)
dts, ors, per = [], [], []
main_tid = threading.get_native_id()


def tid_cpu(tid):
    with open(f"/proc/self/task/{tid}/stat") as f:
        v = f.read().rsplit(")", 1)[1].split()
    return (int(v[11]) + int(v[12])) / os.sysconf("SC_CLK_TCK")


def worker():
    time.sleep(0.5)
    c0 = tid_cpu(main_tid)
    t_all = time.perf_counter()
    for i in range(150):
        t0 = time.perf_counter()
        f = cv2.imdecode(np.frombuffer(JP[i % len(JP)], np.uint8), cv2.IMREAD_COLOR)
        dts.append((time.perf_counter() - t0) * 1000)
        t = time.perf_counter()
        f = frame_orient.apply_full(f, maps)
        ors.append((time.perf_counter() - t) * 1000)
        sum(range(N))                                      # Hailo 자리(GIL 잡음)
        rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        bus.frame.emit(QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy())
        per.append((time.perf_counter() - t0) * 1000)
    el = time.perf_counter() - t_all
    gui_cpu = tid_cpu(main_tid) - c0
    time.sleep(0.3)
    d, o, p = sorted(dts[3:]), sorted(ors[3:]), sorted(per[3:])
    print(f"[{MODE}] 디코드 med {st.median(d):5.2f} p95 {d[int(len(d)*.95)-1]:5.2f} · 방향 med {st.median(o):5.2f} · "
          f"한 장 med {st.median(p):5.1f} → {1000/st.median(p):4.1f} fps · 화면 스레드 CPU {100*gui_cpu/el:4.1f}%")
    bus.done.emit()


threading.Thread(target=worker, daemon=True).start()
app.exec()
img = label.grab().toImage()
print(f"[{MODE}] 라벨 그림 {img.width()}×{img.height()} 평균 밝기 {np.frombuffer(img.constBits().asstring(img.sizeInBytes()), np.uint8).mean():.0f}")
