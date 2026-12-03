"""시연 UI 이전/개선 부품 CPU 비교용 시험 화면 — 카메라 없음(버림용 · 저장소 밖).

사용: python3 ui_harness.py old|new
- old = 저장소 overlay · overlay_menu 그대로(시연 기본값: 패널 배경 끔 · 불빛 끔)
- new = 계획서(2026-10-14) Task 2~8 의 그리기 방식을 옮긴 시제품(배경 켬 · 불빛 켬 · 상태 막대 직접 그리기 ·
        경고 줄어드는 줄 · 동그란 해제 버튼 · 각진 메뉴 시트)
갱신 주기는 콘솔과 같게: 연결 막대 1초 · 서브 작업 200ms 마다 게이지 갱신 + 전체 다시 배치.
장면은 stdin 한 줄 명령으로 바꾼다(idle · work · static · warn · block · menu · quit).
"""
import os
import sys
import threading

sys.path.insert(0, os.path.expanduser("~/sop-project/Rpi5/Demo"))
from PyQt6.QtCore import Qt, QRect, QTimer, QPointF, QRectF, QEasingCurve, pyqtSignal, QObject
from PyQt6.QtGui import QPainter, QPainterPath, QColor, QPen
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout

import anim
import config
import theme
import overlay
from overlay import StatusPanel, GaugePanel, GlowFrame, AlertBanner, ConnBar, place
from overlay_menu import MenuPanel
from sub_task import SubTask

VARIANT = sys.argv[1]
STEPS = [{"order": 1, "button": "B1", "name": "공정 정지"}, {"order": 2, "button": "B2", "name": "냉각"},
         {"order": 3, "button": "B3", "name": "가스 퍼지"}, {"order": 4, "button": "B4", "name": "챔버 벤트"}]
WAIT = {"type": "wait", "sec": 10, "label": "플라즈마 클린 진행"}


# ----------------------------------------------------------------------------- 개선 시제품
def cut_corner_path(rect, c):
    r = QRectF(rect); p = QPainterPath()
    p.moveTo(r.left() + c, r.top()); p.lineTo(r.right(), r.top())
    p.lineTo(r.right(), r.bottom() - c); p.lineTo(r.right() - c, r.bottom())
    p.lineTo(r.left(), r.bottom()); p.lineTo(r.left(), r.top() + c); p.closeSubpath()
    return p


def qc(css):
    if css.startswith("rgba"):
        r, g, b, a = [x.strip() for x in css[css.index("(") + 1:-1].split(",")]
        return QColor(int(r), int(g), int(b), int(float(a) * 255))
    return QColor(css)


class NewConnBar(QWidget):
    ITEMS = (("camera", "카메라"), ("interlock", "인터락"), ("gpio", "버튼"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFont(config.font("body", 600))
        self._states = {k: None for k, _ in self.ITEMS}; self._fps = None

    def update_state(self, states, fps=None):
        new = dict(self._states); new.update(states or {})
        if new != self._states or fps != self._fps:
            self._states, self._fps = new, fps; self.update()

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(cut_corner_path(self.rect().adjusted(0, 0, -1, -1), 10), qc("rgba(12, 14, 16, 0.68)"))
        fm = p.fontMetrics(); x = 16; y = (self.height() + fm.ascent() - fm.descent()) // 2
        for i, (k, n) in enumerate(self.ITEMS):
            if i:
                p.setPen(qc("#555555")); p.drawText(x, y, "│"); x += fm.horizontalAdvance("│") + 12
            p.setPen(qc("#e6e8ea")); p.drawText(x, y, n); x += fm.horizontalAdvance(n) + 8
            v = self._states[k]
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc("#7dffa8" if v else "#ff6b6b" if v is False else "#d5dade"))
            p.drawEllipse(QPointF(x + 6, self.height() / 2), 6, 6); x += 20
        p.end()

    def apply_theme(self):
        self.update()


class ReleaseButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__("차단\n해제", parent)
        self.setFont(config.font("banner", 800)); self.hide()
        self.setStyleSheet("QPushButton { background-color: #ff6b6b; color: #ffffff;"
                           " border: 4px solid rgba(255,107,107,0.45); border-radius: 100px; }")


class NewAlert(AlertBanner):
    """이전 배너 + 계획서 Task 5: 큰 글자 · 0.82 바탕 · 경고 줄어드는 줄 · 동그란 해제 버튼(배너 밖)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._release.hide(); self._release.setParent(None)
        self.release_button = ReleaseButton(parent)
        self._title.setFont(config.font("banner", 800)); f = self._title.font(); f.setPointSize(34); self._title.setFont(f)
        for l, s in ((self._line1, 22), (self._line2, 20)):
            f = l.font(); f.setPointSize(s); l.setFont(f)
        self._track = QWidget(); self._track.setFixedHeight(6)
        self._track.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._track.setStyleSheet("background: rgba(255,255,255,0.15);")
        self._fill = QWidget(self._track); self._fill.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._fill.setStyleSheet("background: #ff9d45;")
        self.layout().itemAt(1).layout().addWidget(self._track)
        self._count = None

    def show_order_violation(self, b, n):
        super().show_order_violation(b, n)
        self._release.hide()
        self.release_button.hide()
        self._track.show()
        w = max(1, self._track.width())
        self._count = anim.tween(self._fill, 3000,
                                 lambda t: self._fill.setGeometry(0, 0, int(self._track.width() * (1 - float(t))), 6),
                                 curve=QEasingCurve.Type.Linear)

    def show_block(self, *a, **k):
        super().show_block(*a, **k)
        self._release.hide(); self._track.hide()
        self.release_button.show(); self.release_button.raise_()

    def raise_(self):
        super().raise_(); self.release_button.raise_()

    def hide_all(self):
        super().hide_all(); self.release_button.hide()

    def relayout(self, r):
        super().relayout(r)
        self.release_button.setGeometry(QRect(126, 870, 200, 200))


class NewMenuItem(QPushButton):
    def __init__(self, icon, title, desc, parent=None):
        super().__init__(parent)
        self.setFixedHeight(96)
        h = QHBoxLayout(self); h.setContentsMargins(22, 0, 22, 0); h.setSpacing(20)
        ic = QLabel(icon); ic.setFixedSize(56, 56); ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setStyleSheet("background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.18); color: #e6e8ea;")
        col = QVBoxLayout(); t = QLabel(title); d = QLabel(desc)
        f = config.font("body", 800); f.setPointSize(21); t.setFont(f)
        f = config.font("small", 500); f.setPointSize(13); d.setFont(f)
        t.setStyleSheet("color: #f2f4f5; background: transparent;"); d.setStyleSheet("color: #aab3bb; background: transparent;")
        col.addWidget(t); col.addWidget(d)
        ch = QLabel("›"); ch.setStyleSheet("color: #7c858d; background: transparent;")
        h.addWidget(ic); h.addLayout(col, 1); h.addWidget(ch)
        self.setStyleSheet("QPushButton { background: transparent; border: 1px solid rgba(255,255,255,0.1); }"
                           "QPushButton:hover { background: rgba(255,215,92,0.14); border: 2px solid #ffd75c; }")


class NewMenu(QWidget):
    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self); lay.setContentsMargins(30, 34, 30, 28); lay.setSpacing(10)
        for txt, size in (("MENU", 11), ("메뉴", 33), ("작업 진행 중 · 2단계 냉각", 13)):
            l = QLabel(txt); f = config.font("body", 800); f.setPointSize(size); l.setFont(f)
            l.setStyleSheet("color: #f2f4f5; background: transparent;"); lay.addWidget(l)
        for icon, t, d in (("〜", "점검 (연결)", "카메라 · 인터락 · 버튼 입력 상태"), ("☰", "로그", "시스템이 남긴 최근 기록"),
                           ("⚙", "설정", "공구 · 테마 · 화면 표시"), ("↺", "작업 초기화", "「작업 시작」 전으로 되돌립니다")):
            lay.addWidget(NewMenuItem(icon, t, d))
        lay.addStretch()
        box = QWidget(); box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        box.setStyleSheet("background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1);")
        bl = QVBoxLayout(box)
        for n in ("안경 카메라", "인터락", "버튼 입력 (GPIO)", "AI 가속칩"):
            l = QLabel(f"●  {n}"); l.setStyleSheet("color: #e6e8ea; border: none; background: transparent;"); bl.addWidget(l)
        lay.addWidget(box)
        self.hide()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = cut_corner_path(self.rect().adjusted(0, 0, -1, -1), 28)
        p.fillPath(path, qc("rgba(10, 12, 14, 0.94)")); p.setPen(QPen(qc("rgba(255,255,255,0.14)"), 1)); p.drawPath(path); p.end()

    def apply_theme(self):
        pass

    def relayout(self, r):
        self.setGeometry(QRect(1201, 100, 580, 1148))


# ----------------------------------------------------------------------------- 시험 화면
class Win(QMainWindow):
    def __init__(self):
        super().__init__()
        new = VARIANT == "new"
        theme.PANEL_BACKGROUND = new
        theme.GLOW_BORDER = new
        root = QWidget(); root.setStyleSheet("background: #000000;"); self.setCentralWidget(root); self.root = root
        self.cam = QLabel("카메라 연결 대기 중...", root); self.cam.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cam.setStyleSheet("background-color: #000000; color: #8d949a;")
        self.scrim = QWidget(root); self.scrim.setStyleSheet("background-color: rgba(0, 0, 0, 0.55);"); self.scrim.hide()
        self.status = StatusPanel(STEPS, root)
        self.gauge = GaugePanel(root)
        self.glow = GlowFrame(root)
        self.alert = NewAlert(root) if new else AlertBanner(root)
        self.conn = NewConnBar(root) if new else ConnBar(root)
        self.menu = NewMenu(root) if new else MenuPanel(root)
        self.btn_menu = QPushButton("☰", root); self.btn_notify = QPushButton("🔔", root)
        for w in (self.status, self.gauge, self.glow, self.alert, self.conn, self.menu):
            w.apply_theme()
        if new:
            self.glow.relayout = lambda r: self.glow.setGeometry(self.cam.geometry())
            self.glow._SPEC = {"warn": ("warn", 6, 60), "block": ("danger", 12, 90)}
        self.sub = None
        self.ct = QTimer(self); self.ct.timeout.connect(self._conn); self.ct.start(1000)
        self.st = QTimer(self); self.st.timeout.connect(self._tick)
        self.state = "IDLE"
        self.relayout()

    def relayout(self):
        r = self.root.rect(); pw, ph = r.width(), r.height()
        vh = ph; vw = int(vh * 4 / 3)
        self.cam.setGeometry((pw - vw) // 2, 0, vw, vh)
        vr = self.cam.geometry()
        for w in (self.status, self.gauge, self.glow, self.alert, self.menu):
            w.relayout(r)
        if VARIANT == "new":
            self.conn.setGeometry(QRect(1401, 1204, 380, 44))
        else:
            self.conn.relayout(vr)
        place(self.btn_menu, r, right=0.14, top=0.05); place(self.btn_notify, r, left=0.14, bottom=0.05)
        self.scrim.setGeometry(r)

    def resizeEvent(self, e):
        super().resizeEvent(e); self.relayout()

    def _conn(self):
        if VARIANT == "new":
            self.conn.update_state({"camera": False, "interlock": False, "gpio": True}, fps=None)
        else:
            self.conn.update_state({"camera": False, "interlock": False, "gpio": True})

    def _tick(self):
        if self.sub is None:
            return
        self.sub.tick(); self.gauge.update_view(self.sub); self.relayout()
        if not self.sub.is_active:
            self.st.stop(); self.sub = None; self.gauge.update_view(None)

    def dim(self, on):
        self.scrim.setVisible(on)
        if on:
            self.scrim.raise_()
            for w in (self.glow, self.alert, self.menu, self.btn_menu, self.btn_notify):
                if not w.isHidden():
                    w.raise_()

    def scene(self, name):
        if name == "work":
            self.state = "PROCESS RUN"; self.status.update_view(self.state, 1)
            self.sub = SubTask(WAIT); self.gauge.update_view(self.sub); self.st.start(200)
        elif name == "static":
            self.status.update_view("PROCESS RUN", 2)
        elif name == "warn":
            self.status.update_view("WARNING", 2); self.glow.set_level("warn")
            self.alert.show_order_violation("B2", "냉각"); self.relayout(); self.dim(True)
        elif name == "unwarn":
            self.status.update_view("MONITOR", 2); self.glow.set_level(None); self.alert.hide_all(); self.dim(False)
        elif name == "block":
            self.status.update_view("BLOCK", 2); self.glow.set_level("block")
            self.alert.show_block("B2 차례에 B3 버튼을 눌러 차단했습니다"); self.relayout(); self.dim(True)
        elif name == "menu":
            self.menu.show(); self.menu.raise_(); self.dim(True)
        elif name == "quit":
            QApplication.quit()


class Bridge(QObject):
    cmd = pyqtSignal(str)


app = QApplication(sys.argv)
w = Win(); w.showFullScreen()
br = Bridge(); br.cmd.connect(w.scene)
threading.Thread(target=lambda: [br.cmd.emit(l.strip()) for l in sys.stdin], daemon=True).start()
print("ready", flush=True)
app.exec()
