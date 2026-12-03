"""🗑️ 버리는 목업 2 — 기존 UI 그대로 + 공구 문구 맥박만.

1차 목업(중앙 카드·테두리 발광)이 과하다는 판단에 따라, **화면 구성은 지금 그대로 두고**
게이지 패널 안 공구 문구에만 맥박(천천히 밝아졌다 어두워짐)을 넣는다.

키:
    0  현재 (맥박 없음)
    1  약 — 아래 상태줄만 맥박
    2  중 — 상태줄 + 「렌치가 필요합니다」 문구 함께 맥박
    3  강 — 위 둘 + 🔧 아이콘도 함께 맥박
    t  공구 상태: 찾는 중 ↔ 쥠
    l  테마: 다크 ↔ 화이트
    q  종료
"""
import os
import sys
import math

DEMO = os.path.expanduser("~/sop-project/Rpi5/Demo")
sys.path.insert(0, DEMO)

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QFont
from PyQt6.QtWidgets import QApplication, QWidget, QLabel

import theme
import config
import overlay
from sub_task import SubTask

BG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bg.png")

BTN_COLORS = {"B1": "#FFD400", "B2": "#FFFFFF", "B3": "#FF69B4",
              "B4": "#2E7DFF", "EMO": "#FF3B30"}
TOOL_NAMES = {"driver": "드라이버", "wrench": "렌치", "pliers": "플라이어"}
BOXES = [
    ("B2", 505, 248, 582, 316, 0.95),
    ("B3", 783, 220, 857, 284, 0.90),
    ("EMO", 620, 353, 737, 464, 0.91),
    ("B1", 510, 558, 597, 647, 0.94),
    ("B4", 828, 528, 914, 612, 0.90),
]
SPEC = {"type": "wait_tool", "sec": 10, "label": "N2 퍼지", "tool": "wrench",
        "tools": ["driver", "wrench", "pliers"], "tool_names": TOOL_NAMES}


class _Sub(SubTask):
    """진행도를 고정하는 목업용 SubTask (시간은 다 찼고 공구만 남은 상태)."""

    @property
    def progress(self):
        return 1.0

    @property
    def elapsed_sec(self):
        return 10.0


class Video(QWidget):
    """배경 프레임 + 확정된 색상안대로 그린 버튼 박스."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pm = QPixmap(BG)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap(self.rect(), self._pm)
        sx = self.width() / self._pm.width()
        sy = self.height() / self._pm.height()
        for name, x1, y1, x2, y2, sc in BOXES:
            c = QColor(BTN_COLORS[name])
            r = self.rect()
            from PyQt6.QtCore import QRect
            box = QRect(int(x1 * sx), int(y1 * sy),
                        int((x2 - x1) * sx), int((y2 - y1) * sy))
            p.setPen(QPen(QColor(0, 0, 0, 200), 8))
            p.drawRect(box.adjusted(-1, -1, 1, 1))
            p.setPen(QPen(c, 4))
            p.drawRect(box)
            f = QFont(config.UI_FONT_FAMILY)
            f.setPointSize(11)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            fm = p.fontMetrics()
            label = f"{name} {sc:.2f}"
            from PyQt6.QtCore import QRect as R2
            lr = R2(box.left() - 2, box.top() - fm.height() - 8,
                    fm.horizontalAdvance(label) + 12, fm.height() + 4)
            p.fillRect(lr, QColor(0, 0, 0, 210))
            p.setPen(QPen(c))
            p.drawText(lr, Qt.AlignmentFlag.AlignCenter, label)
        p.end()


class Mock(QWidget):
    """기존 GaugePanel 을 그대로 쓰고, 그 안 라벨에만 맥박을 덧입힌다."""

    MODES = {0: "현재 — 맥박 없음",
             1: "약 — 상태줄만",
             2: "중 — 상태줄 + 문구",
             3: "강 — 상태줄 + 문구 + 아이콘"}

    # 맥박 알파 하한 — 값이 낮을수록 깜빡임이 세다
    FLOOR = {1: 0.45, 2: 0.40, 3: 0.35}
    PERIOD = 1.6          # 초. 한 번 밝아졌다 어두워지는 데 걸리는 시간

    def __init__(self):
        super().__init__()
        self.setWindowTitle("공구 문구 맥박 목업 (버리는 코드)")
        self.resize(1280, 720)
        self.mode = 2
        self.grasped = False
        self._t = 0.0

        self.video = Video(self)
        self.gauge = overlay.GaugePanel(self)
        self.sub = _Sub(SPEC)

        self.hint = QLabel(self)
        self.hint.setStyleSheet(
            "color:#fff; background: rgba(0,0,0,0.75); padding:6px 10px;"
            "border-radius:6px; font-size:13px;")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)
        self._apply()

    # ------------------------------------------------------------------ 맥박
    def _pulse(self):
        """0.0~1.0 을 오가는 값. 사인이라 켜지고 꺼지는 지점이 부드럽다."""
        return 0.5 + 0.5 * math.sin(self._t * (2 * math.pi / self.PERIOD))

    def _paint_pulse(self):
        """게이지 패널 안 라벨의 글자색 알파를 흔든다.

        🔑 색만 바꾼다 — 크기·두께를 건드리면 레이아웃이 밀려 글자가 흔들린다
           (anim.py 가 이미 금지하고 있는 것).
        """
        if self.mode == 0 or self.grasped:
            return
        t = self._pulse()
        floor = self.FLOOR[self.mode]
        a = floor + (1.0 - floor) * t

        def tint(label, token, weight):
            c = QColor(theme.C(token))
            label.setStyleSheet(
                f"color: rgba({c.red()},{c.green()},{c.blue()},{a:.3f});"
                f"font-weight: {weight}; border: none; background: transparent;")

        g = self.gauge
        tint(g._tool_state, "current", 600)
        if self.mode >= 2:
            tint(g._tool_text, "text", 800)
        if self.mode >= 3:
            tint(g._tool_icon, "current", 400)

    def _tick(self):
        self._t += 0.033
        self._paint_pulse()

    # ------------------------------------------------------------------ 갱신
    def _apply(self):
        self.sub.set_tool("wrench" if self.grasped else None)
        self.gauge.apply_theme()
        self.gauge.update_view(self.sub)
        self._paint_pulse()
        self.hint.setText(
            f"[{self.mode}] {self.MODES[self.mode]}   |   "
            f"공구 {'쥠' if self.grasped else '찾는 중'}(t)   "
            f"테마 {theme.current()}(l)   |   0/1/2/3 전환, q 종료")
        self.hint.adjustSize()
        self._relayout()
        self.video.update()

    def _relayout(self):
        r = self.rect()
        self.video.setGeometry(r)
        self.gauge.relayout(r)
        self.gauge.raise_()
        self.hint.move(16, r.height() - self.hint.height() - 16)
        self.hint.raise_()

    def resizeEvent(self, e):
        self._relayout()

    def keyPressEvent(self, e):
        k = e.text().lower()
        if k in "0123":
            self.mode = int(k)
        elif k == "t":
            self.grasped = not self.grasped
        elif k == "l":
            theme.set_theme("light" if theme.current() == "dark" else "dark")
        elif k == "q":
            self.close()
            return
        self._apply()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Mock()
    w.show()
    sys.exit(app.exec())
