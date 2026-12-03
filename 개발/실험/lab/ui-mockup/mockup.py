"""🗑️ 버리는 목업 — 설계 판단용. 프로젝트 코드가 아니다.

공구 서브작업 시인성 3안 + 박스 색상안을 눈으로 비교한다.
실제 theme.py / anim.py / overlay.py 를 그대로 불러 쓴다.

키:
    0  현재 (지금 화면 그대로)
    1  안 A — 중앙 큰 카드 + 화면 테두리 맥박
    2  안 B — 화면 속 공구 박스 지목
    3  안 C — 둘 다
    b  박스 색: 초록 고정 ↔ 클래스별 색
    t  공구 상태: 찾는 중 ↔ 쥠
    l  테마: 다크 ↔ 화이트
    q  종료
"""
import os
import sys

DEMO = os.path.expanduser("~/sop-project/Rpi5/Demo")
sys.path.insert(0, DEMO)

from PyQt6.QtCore import Qt, QRect, QTimer, QEasingCurve
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QFont
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout,
                             QHBoxLayout)

import theme
import config
import anim
import overlay
from sub_task import SubTask

BG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bg.png")

# --------------------------------------------------------------- 색상안(제안)
BTN_COLORS = {                    # 실물 버튼 색 그대로
    "B1": "#FFD400",   # 노랑
    "B2": "#FFFFFF",   # 흰
    "B3": "#FF69B4",   # 핑크
    "B4": "#2E7DFF",   # 파랑
    "EMO": "#FF3B30",  # 빨강(비상)
}
TOOL_COLORS = {                   # 공구 — 버튼 5색과 겹치지 않게
    "driver":  "#00E5FF",  # 시안
    "wrench":  "#B36BFF",  # 보라
    "pliers":  "#7CFF4F",  # 라임
}
TOOL_NAMES = {"driver": "드라이버", "wrench": "렌치", "pliers": "플라이어"}

# bg.png(1280x720) 안의 버튼 박스 좌표 — 목업 전용 하드코딩
BOXES = [
    ("B2", 505, 248, 582, 316, 0.95),
    ("B3", 783, 220, 857, 284, 0.90),
    ("EMO", 620, 353, 737, 464, 0.91),
    ("B1", 510, 558, 597, 647, 0.94),
    ("B4", 828, 528, 914, 612, 0.90),
]
# 합성 공구 박스(실제 영상엔 렌치가 없어 목업용으로 그린다)
TOOL_BOX = ("wrench", 60, 380, 300, 470, 0.83)

SPEC = {"type": "wait_tool", "sec": 10, "label": "N2 퍼지", "tool": "wrench",
        "tools": ["driver", "wrench", "pliers"], "tool_names": TOOL_NAMES}


class _Sub(SubTask):
    """시간·공구를 마음대로 조작하는 목업용 SubTask."""
    def __init__(self):
        super().__init__(SPEC)
        self._p = 1.0

    @property
    def progress(self):
        return self._p

    @property
    def elapsed_sec(self):
        return self._p * 10


# ============================================================ 안 A: 중앙 카드
class ToolCard(overlay._Panel):
    """화면 중앙 큰 공구 카드."""
    KIND = "sheet"

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(18)
        self._icon = QLabel("🔧")
        f = QFont(config.UI_FONT_FAMILY)
        f.setPointSize(48)
        self._icon.setFont(f)
        row.addWidget(self._icon)

        col = QVBoxLayout()
        col.setSpacing(4)
        self._title = QLabel("렌치를 쥐세요")
        tf = QFont(config.UI_FONT_FAMILY)
        tf.setPointSize(28)
        tf.setWeight(QFont.Weight.Black)
        self._title.setFont(tf)
        self._state = QLabel("○ 손에 쥐면 확인됩니다")
        sf = QFont(config.UI_FONT_FAMILY)
        sf.setPointSize(15)
        sf.setWeight(QFont.Weight.DemiBold)
        self._state.setFont(sf)
        col.addWidget(self._title)
        col.addWidget(self._state)
        row.addLayout(col)
        row.addStretch()
        lay.addLayout(row)
        self.hide()

    def update_view(self, grasped):
        self.apply_theme()
        tok = "done" if grasped else "current"
        self._icon.setText("✅" if grasped else "🔧")
        self._title.setText("렌치를 쥐었습니다" if grasped else "렌치를 쥐세요")
        self._title.setStyleSheet(theme.text_qss(tok, 900))
        self._state.setText("잠시 후 다음 단계로 진행합니다" if grasped
                            else "○ 손에 쥐면 확인됩니다")
        self._state.setStyleSheet(theme.text_qss("label", 600))
        self.show()

    def relayout(self, r):
        overlay.place(self, r, width=0.42, top=0.62)


class ToolGlow(QWidget):
    """화면 테두리 발광 — info 색으로 천천히 맥박(목업용).

    overlay.GlowFrame 은 warn/block 2색만 있어 여기서 따로 만든다.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.phase = 0.0
        self.on = False
        self.token = "info"
        self.hide()

    def paintEvent(self, e):
        if not self.on:
            return
        p = QPainter(self)
        c = QColor(theme.C(self.token))
        for i, (w, a) in enumerate(((14, 0.10), (9, 0.22), (5, 0.55))):
            cc = QColor(c)
            cc.setAlphaF(min(1.0, a * (0.45 + 0.55 * self.phase) * 2.2))
            p.setPen(QPen(cc, w))
            off = 14 - i * 5
            p.drawRect(self.rect().adjusted(off // 2, off // 2,
                                            -off // 2, -off // 2))
        p.end()


# ============================================================ 영상 + 박스 그리기
class Video(QWidget):
    """배경 프레임 + 박스. 박스 색·공구 강조를 여기서 그린다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pm = QPixmap(BG)
        self.colored = True
        self.point_tool = False
        self.grasped = False
        self.phase = 0.0

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap(self.rect(), self._pm)
        sx = self.width() / self._pm.width()
        sy = self.height() / self._pm.height()

        for name, x1, y1, x2, y2, sc in BOXES:
            c = QColor(BTN_COLORS[name] if self.colored else "#00FF00")
            self._box(p, sx, sy, x1, y1, x2, y2, c, f"{name} {sc:.2f}", 4)

        if self.point_tool:
            name, x1, y1, x2, y2, sc = TOOL_BOX
            c = QColor(TOOL_COLORS[name])
            # 맥박 — 두께와 알파가 함께 뛴다
            t = self.phase
            w = 4 + int(6 * t)
            c.setAlphaF(0.55 + 0.45 * t)
            self._box(p, sx, sy, x1, y1, x2, y2, c,
                      f"👉 {TOOL_NAMES[name]}를 집으세요", w)

        p.end()

    def _box(self, p, sx, sy, x1, y1, x2, y2, color, label, w):
        r = QRect(int(x1 * sx), int(y1 * sy),
                  int((x2 - x1) * sx), int((y2 - y1) * sy))
        # 옛 초록 박스를 덮기 위해 살짝 키운 어두운 테두리를 먼저 깐다
        p.setPen(QPen(QColor(0, 0, 0, 200), w + 4))
        p.drawRect(r.adjusted(-1, -1, 1, 1))
        p.setPen(QPen(color, w))
        p.drawRect(r)
        # 라벨 — 옛 글자를 가리도록 채운 판 위에 쓴다
        f = QFont(config.UI_FONT_FAMILY)
        f.setPointSize(11)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(label) + 12
        th = fm.height() + 4
        lr = QRect(r.left() - 2, r.top() - th - 4, tw, th)
        p.fillRect(lr, QColor(0, 0, 0, 210))
        p.setPen(QPen(color))
        p.drawText(lr, Qt.AlignmentFlag.AlignCenter, label)


# ============================================================ 창
class Mock(QWidget):
    MODES = {0: "현재", 1: "안 A — 중앙 카드 + 테두리 맥박",
             2: "안 B — 화면 속 공구 지목", 3: "안 C — 둘 다"}

    def __init__(self):
        super().__init__()
        self.setWindowTitle("공구 시인성 목업 (버리는 코드)")
        self.resize(1280, 720)
        self.mode = 1
        self.grasped = False

        self.video = Video(self)
        self.gauge = overlay.GaugePanel(self)
        self.glow = ToolGlow(self)
        self.card = ToolCard(self)

        self.hint = QLabel(self)
        self.hint.setStyleSheet(
            "color:#fff; background: rgba(0,0,0,0.75); padding:6px 10px;"
            "border-radius:6px; font-size:13px;")

        self.sub = _Sub()
        self._t = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)
        self._apply()

    def _tick(self):
        import math
        self._t += 0.033
        self.video.phase = 0.5 + 0.5 * math.sin(self._t * 3.0)
        self.glow.phase = self.video.phase
        if self.mode in (2, 3):
            self.video.update()
        if self.glow.on:
            self.glow.update()

    def _apply(self):
        theme_ok = self.grasped
        self.sub.set_tool("wrench" if theme_ok else None)
        self.video.colored = getattr(self.video, "colored", True)
        self.video.point_tool = self.mode in (2, 3) and not theme_ok
        self.video.grasped = theme_ok

        self.gauge.apply_theme()
        self.gauge.update_view(self.sub)
        if self.mode in (1, 3):
            self.card.update_view(theme_ok)
            self.glow.token = "done" if theme_ok else "info"
            self.glow.on = not theme_ok
            self.glow.setVisible(self.glow.on)
            self.glow.raise_()
        else:
            self.card.hide()
            self.glow.on = False
            self.glow.hide()

        self.hint.setText(
            f"[{self.mode}] {self.MODES[self.mode]}   |   "
            f"박스색 {'클래스별' if self.video.colored else '초록 고정'}(b)   "
            f"공구 {'쥠' if theme_ok else '찾는 중'}(t)   "
            f"테마 {theme.current()}(l)   |   0/1/2/3 전환, q 종료")
        self.hint.adjustSize()
        self._relayout()
        self.video.update()

    def _relayout(self):
        r = self.rect()
        self.video.setGeometry(r)
        self.gauge.relayout(r)
        self.glow.setGeometry(r)
        self.card.relayout(r)
        self.card.raise_()
        self.hint.move(16, r.height() - self.hint.height() - 16)
        self.hint.raise_()

    def resizeEvent(self, e):
        self._relayout()

    def keyPressEvent(self, e):
        k = e.text().lower()
        if k in "0123":
            self.mode = int(k)
        elif k == "b":
            self.video.colored = not self.video.colored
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
