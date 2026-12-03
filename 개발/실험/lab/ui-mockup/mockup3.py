"""🗑️ 버리는 목업 3 — 공구 문구 시인성 안 비교 (맥박은 「중」으로 고정).

문제: 공구 문구가 밝은 배경(노란 책상) 위에서 묻힌다.
      theme.py 설계 원칙은 "불투명도를 올리지 않고 **글자 쪽으로** 대비를 얻는다"이고,
      지금 상시 오버레이는 판 배경이 꺼져 있어(theme.PANEL_BACKGROUND=False)
      글자가 영상 위에 그냥 떠 있다.

키:
    0  현재
    1  색만 변경 — 두 줄 다 노랑(current)
    2  검정 판 — 공구 칸에만 반투명 검정 판을 깐다
    3  검정 외곽선 — 판 없이 글자에 검은 테두리를 두른다
    t  공구 상태: 찾는 중 ↔ 쥠
    l  테마: 다크 ↔ 화이트
    q  종료
"""
import os
import sys
import math

DEMO = os.path.expanduser("~/sop-project/Rpi5/Demo")
sys.path.insert(0, DEMO)

from PyQt6.QtCore import Qt, QRect, QTimer
from PyQt6.QtGui import (QPixmap, QPainter, QColor, QPen, QFont, QPainterPath,
                         QBrush)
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
    @property
    def progress(self):
        return 1.0

    @property
    def elapsed_sec(self):
        return 10.0


class OutlineLabel(QLabel):
    """검은 외곽선을 두른 글자. 판을 깔지 않고도 배경에서 떨어진다.

    🔑 QGraphicsDropShadowEffect 를 쓰지 않는다 — overlay.py 가 금지한다
       (페인터 충돌로 화면이 안 그려졌다). 여기서는 QPainterPath 로 **직접** 그린다.
    """

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.fill = QColor("#ffffff")
        self.stroke = QColor(0, 0, 0, 235)
        self.stroke_w = 3.0

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fm = self.fontMetrics()
        path = QPainterPath()
        path.addText(0, fm.ascent(), self.font(), self.text())
        p.setPen(QPen(self.stroke, self.stroke_w, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self.fill))
        p.drawPath(path)
        p.end()


class Video(QWidget):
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
            lr = QRect(box.left() - 2, box.top() - fm.height() - 8,
                       fm.horizontalAdvance(label) + 12, fm.height() + 4)
            p.fillRect(lr, QColor(0, 0, 0, 210))
            p.setPen(QPen(c))
            p.drawText(lr, Qt.AlignmentFlag.AlignCenter, label)
        p.end()


class Mock(QWidget):
    MODES = {0: "현재", 1: "색만 변경 — 노랑 통일",
             2: "검정 판", 3: "검정 외곽선"}

    FLOOR = 0.40      # 「중」 강도
    PERIOD = 1.6

    def __init__(self):
        super().__init__()
        self.setWindowTitle("공구 문구 시인성 목업 (버리는 코드)")
        self.resize(1280, 720)
        self.mode = 2
        self.grasped = False
        self._t = 0.0

        self.video = Video(self)
        self.gauge = overlay.GaugePanel(self)
        self.sub = _Sub(SPEC)

        # 외곽선 안을 위해 라벨 두 개를 갈아 끼운다(목업 전용).
        self._plain_text = self.gauge._tool_text
        self._plain_state = self.gauge._tool_state
        self._out_text = OutlineLabel("")
        self._out_text.setFont(self._plain_text.font())
        self._out_state = OutlineLabel("")
        self._out_state.setFont(self._plain_state.font())
        self._outline_on = False
        self._tb_margins = self.gauge._tool_box.layout().contentsMargins()

        self.hint = QLabel(self)
        self.hint.setStyleSheet(
            "color:#fff; background: rgba(0,0,0,0.75); padding:6px 10px;"
            "border-radius:6px; font-size:13px;")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)
        self._apply()

    # -------------------------------------------------------------- 라벨 교체
    def _use_outline(self, on):
        if on == self._outline_on:
            return
        lay = self.gauge._tool_box.layout()
        if on:
            lay.replaceWidget(self._plain_text, self._out_text)
            lay.replaceWidget(self._plain_state, self._out_state)
            self._plain_text.hide()
            self._plain_state.hide()
            self._out_text.show()
            self._out_state.show()
        else:
            lay.replaceWidget(self._out_text, self._plain_text)
            lay.replaceWidget(self._out_state, self._plain_state)
            self._out_text.hide()
            self._out_state.hide()
            self._plain_text.show()
            self._plain_state.show()
        self._outline_on = on

    # ------------------------------------------------------------------ 맥박
    def _pulse(self):
        return 0.5 + 0.5 * math.sin(self._t * (2 * math.pi / self.PERIOD))

    def _style(self):
        """모드별로 공구 칸의 색·판·외곽선을 입힌다. 맥박 알파도 여기서 먹인다."""
        g = self.gauge
        pulsing = not self.grasped
        a = (self.FLOOR + (1.0 - self.FLOOR) * self._pulse()) if pulsing else 1.0

        # 상태줄 색 토큰 — 쥐었으면 완료색
        s_token = "done" if self.grasped else "current"

        if self.mode == 3:
            self._use_outline(True)
            fill_text = QColor("#ffffff")
            fill_state = QColor(theme.C(s_token))
            fill_text.setAlphaF(a)
            fill_state.setAlphaF(a)
            self._out_text.setText(g._tool_text.text())
            self._out_state.setText(g._tool_state.text())
            self._out_text.fill = fill_text
            self._out_state.fill = fill_state
            self._out_text.update()
            self._out_state.update()
            g._tool_box.setStyleSheet("")
            g._tool_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
            g._tool_box.layout().setContentsMargins(self._tb_margins)
            self._tint(g._tool_icon, "current", 400, a)
            return

        self._use_outline(False)

        if self.mode == 2:
            # 공구 칸에만 반투명 검정 판 — 글자는 흰색으로 최대 대비
            g._tool_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            g._tool_box.setStyleSheet(
                "background-color: rgba(0,0,0,0.68); border-radius: 6px;")
            g._tool_box.layout().setContentsMargins(10, 8, 10, 8)
            self._tint(g._tool_text, None, 800, a, "#ffffff")
            self._tint(g._tool_state, s_token, 700, a)
        else:
            g._tool_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
            g._tool_box.setStyleSheet("")
            g._tool_box.layout().setContentsMargins(self._tb_margins)
            if self.mode == 1:
                self._tint(g._tool_text, "current", 800, a)
                self._tint(g._tool_state, s_token, 700, a)
            else:
                self._tint(g._tool_text, "text", 800, a)
                self._tint(g._tool_state, s_token, 600, a)
        self._tint(g._tool_icon, "current", 400, a)

    def _tint(self, label, token, weight, a, literal=None):
        c = QColor(literal if literal else theme.C(token))
        label.setStyleSheet(
            f"color: rgba({c.red()},{c.green()},{c.blue()},{a:.3f});"
            f"font-weight: {weight}; border: none; background: transparent;")

    def _tick(self):
        self._t += 0.033
        self._style()

    def _apply(self):
        self.sub.set_tool("wrench" if self.grasped else None)
        self.gauge.apply_theme()
        self.gauge.update_view(self.sub)
        self._style()
        self.gauge.adjustSize()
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
