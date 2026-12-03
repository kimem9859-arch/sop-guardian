"""계획서 [그림] FSM 상태전이도 — 개발보고서 그림(draw.io)과 같은 배치·색으로 다시 그린다.

실행:  <Pillow 가 깔린 파이썬> 그리기_FSM.py   → 같은 폴더 fsm_state.png
내용 기준 = 통합문서 §7.2 상태도 · §7.3 전이 시나리오 · 펌웨어(경고 = 황색등, 부저는 차단 때만)
옛 그림과 달라진 곳: WARNING 「시청각 경고」 → 화면 팝업·황색등 · BLOCK 에 적색등·부저 · 정답 뒤 대기·공구 조건 ·
                    READY → PROCESS RUN 「즉시 진행」 · 차단 해제 = 기대 단계 유지 · EMO 해제 = IDLE
좌표는 1배 기준으로 적고 K 배로 그린다(인쇄용 2배).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "fsm_state.png"
FONTS = Path("/mnt/c/Windows/Fonts")
K = 2
W, H = 1240, 935

BLUE, BLUE_FILL, MON_FILL = "#4A72C0", "#EAF0FA", "#DCE6F7"
ORANGE, ORANGE_FILL = "#E0A030", "#FFF3E0"
RED, RED_FILL = "#C8504D", "#FADCDC"
TEXT, LINE, DARK, GRAY = "#333333", "#4D4D4D", "#111111", "#9AA3AF"

img = Image.new("RGB", (W * K, H * K), "white")
d = ImageDraw.Draw(img)
font = lambda size, bold=False: ImageFont.truetype(str(FONTS / ("malgunbd.ttf" if bold else "malgun.ttf")), size * K)
F_STATE, F_SUB, F_LABEL, F_NOTE = font(22), font(21), font(19), font(18)


def s(*v):
    return [x * K for x in v]


def box(x0, y0, x1, y1, lines, border=BLUE, fill=BLUE_FILL, width=3):
    d.rounded_rectangle(s(x0, y0, x1, y1), radius=18 * K, fill=fill, outline=border, width=width * K)
    fonts = [F_STATE] + [F_SUB] * (len(lines) - 1)
    heights = [f.getbbox("가Ag")[3] for f in fonts]
    gap = 6 * K
    total = sum(heights) + gap * (len(lines) - 1)
    y = (y0 + y1) / 2 * K - total / 2
    for text, f, h in zip(lines, fonts, heights):
        d.text(((x0 + x1) / 2 * K, y), text, font=f, fill=TEXT, anchor="mt")
        y += h + gap


def label(x, y, text, bg="white", f=None):
    f = f or F_LABEL
    lines = text.split("\n")
    lh = f.getbbox("가Ag")[3] + 4 * K
    wmax = max(d.textlength(t, font=f) for t in lines)
    top = y * K - lh * len(lines) / 2
    d.rectangle([x * K - wmax / 2 - 6 * K, top - 3 * K, x * K + wmax / 2 + 6 * K, top + lh * len(lines) + 1 * K], fill=bg)
    for i, t in enumerate(lines):
        d.text((x * K, top + i * lh), t, font=f, fill=TEXT, anchor="mt")


def arrow(points, color=LINE, width=2.5):
    pts = [(x * K, y * K) for x, y in points]
    d.line(pts, fill=color, width=round(width * K), joint="curve")
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    size = 11 * K
    if xa == xb:                       # 세로 화살
        sign = 1 if yb > ya else -1
        tri = [(xb, yb), (xb - size * 0.6, yb - sign * size), (xb + size * 0.6, yb - sign * size)]
    else:                              # 가로 화살
        sign = 1 if xb > xa else -1
        tri = [(xb, yb), (xb - sign * size, yb - size * 0.6), (xb - sign * size, yb + size * 0.6)]
    d.polygon(tri, fill=color)


# ── 상태 6개 ──
box(470, 10, 810, 106, ["IDLE", "작업 시작 전·완료 대기"])
box(470, 176, 810, 272, ["READY", "다음 단계 준비"])
box(450, 342, 830, 438, ["PROCESS RUN", "정상 공정 진행"])
box(430, 508, 850, 612, ["MONITOR", "손-버튼 구역 감시"], fill=MON_FILL, width=5)
box(500, 718, 780, 840, ["WARNING", "시각 경고", "화면 팝업 · 황색등"], border=ORANGE, fill=ORANGE_FILL)
box(930, 718, 1180, 840, ["BLOCK", "인터락 차단", "적색등 · 부저"], border=RED, fill=RED_FILL)

# ── 전이 ──
arrow([(640, 106), (640, 176)]);  label(640, 141, "작업 시작 · 레시피 로드")
arrow([(640, 272), (640, 342)]);  label(640, 307, "즉시 진행")
arrow([(640, 438), (640, 508)]);  label(640, 473, "손끝이 버튼 구역 진입")
arrow([(430, 560), (150, 560), (150, 224), (470, 224)])
label(150, 392, "정답 버튼 눌림\n→ 대기·공구 조건 충족 후\n다음 단계\n(마지막 단계면 IDLE)")
arrow([(850, 545), (905, 545), (905, 390), (830, 390)]);  label(905, 468, "구역 이탈(스침)")
arrow([(850, 588), (1055, 588), (1055, 718)]);  label(1055, 652, "오답 버튼 눌림")
arrow([(560, 612), (560, 718)], color=DARK, width=3);  label(560, 665, "오답 구역 체류 0.3초", bg="#EEEEEE")
arrow([(720, 718), (720, 612)], color=DARK, width=3);  label(720, 665, "경고 해제")
arrow([(780, 779), (930, 779)]);  label(855, 779, "강행 눌림")
arrow([(1180, 779), (1222, 779), (1222, 224), (810, 224)], color=DARK, width=3)
label(1016, 224, "작업자 해제(기대 단계 유지)")

# ── 메모 ──
d.text((40 * K, 872 * K), "비상정지(EMO)는 어느 상태에서든 즉시 BLOCK 으로 가고, 해제하면 IDLE(작업 시작 전 대기)로 돌아간다",
       font=F_NOTE, fill=TEXT, anchor="lm")
d.text((40 * K, 906 * K), "주황 = 경고 상태(버튼 입력은 막지 않음) · 빨강 = 차단 상태(버튼 입력 차단)",
       font=F_NOTE, fill=GRAY, anchor="lm")

img.save(OUT)
print(f"저장: {OUT.name} · {img.size[0]}×{img.size[1]}")
