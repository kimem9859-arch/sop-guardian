"""개발보고서 그림의 틀린 글자를 덧씌워 고친 사본을 만든다(원본 docx 는 건드리지 않는다).

실행:  <Pillow 가 깔린 파이썬> 덧씌우기.py   → 같은 폴더 image2.png · image4.png (만들기.py 가 docx 보다 먼저 쓴다)
방법: ① 영역 안에서 배경색과 다른 점(글자)의 경계를 찾고 ② 그 네모를 배경색으로 칠한 뒤
      ③ 같은 자리에 바른 글을 Noto Sans KR 굵게로 쓴다 — 높이는 원래 글자 높이에, 폭은 글자 간격으로 맞춘다.
한계: 배경이 단색인 곳만 깔끔하다 · 화살표·도형은 바꾸지 못한다.
"""
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
DOCX = Path.home() / "project-docs/백업/한이음/01_개발보고서/원본·최종본/2026 한이음 드림업 개발보고서_최종.docx"
FONT = "/mnt/c/Windows/Fonts/NotoSansKR-VF.ttf"

# (그림 파일, 찾을 영역 x0,y0,x1,y1, 원래 글, 바른 글, 굵기)
FIXES = [
    ("image2.png", (610, 388, 870, 445), "순서 위반 (역순)", "순서 위반 (누락)", 700),       # [그림 1] 2→4 는 건너뜀 = 누락(본문 정의)
    ("image2.png", (1100, 348, 1395, 394), "강행 시 인터록 차단", "강행 시 인터락 차단", 700),  # 본문 표기 「인터락」
    ("image2.png", (1255, 1098, 1412, 1143), "인터록 차단", "인터락 차단", 700),
    ("image4.png", (80, 205, 226, 227), "I2S 엠프 DFR0954", "I2S 앰프 DFR0954", 700),          # [그림 2] 오타
    ("image4.png", (946, 205, 1006, 236), "인터록", "인터락", 600),                            # 작은 글씨는 원래도 덜 굵다
]


def band(img, box, bg):
    """영역 안 글자 점의 경계 — 세로로 가장 긴 연속 줄만(다른 줄이 걸쳐도 섞지 않게)."""
    px = img.load()
    x0, y0, x1, y1 = box
    far = lambda c: sum(abs(a - b) for a, b in zip(c, bg)) > 90
    rows = [y for y in range(y0, y1) if any(far(px[x, y]) for x in range(x0, x1))]
    runs, cur = [], [rows[0]]
    for y in rows[1:]:
        if y - cur[-1] <= 2:
            cur.append(y)
        else:
            runs.append(cur); cur = [y]
    runs.append(cur)
    ys = max(runs, key=len)
    pts = [(x, y) for y in ys for x in range(x0, x1) if far(px[x, y])]
    xs = [p[0] for p in pts]
    ink = sorted(pts, key=lambda p: -sum(abs(a - b) for a, b in zip(px[p], bg)))[: max(1, len(pts) // 5)]
    color = tuple(sorted(px[p][i] for p in ink)[len(ink) // 2] for i in range(3))
    return (min(xs), ys[0], max(xs), ys[-1]), color


def fix(img, box, new, weight):
    px = img.load()
    x0, y0, x1, y1 = box
    edge = [px[x, y] for x in range(x0, x1) for y in (y0, y1 - 1)] + [px[x, y] for y in range(y0, y1) for x in (x0, x1 - 1)]
    bg = Counter(edge).most_common(1)[0][0]
    (bx0, by0, bx1, by1), color = band(img, box, bg)
    d = ImageDraw.Draw(img)
    d.rectangle([bx0 - 2, by0 - 2, bx1 + 2, by1 + 2], fill=bg)
    h, w = by1 - by0 + 1, bx1 - bx0 + 1
    size = max(6, h - 6)
    while True:                                  # 잉크 높이가 원래 글자 높이와 같아지는 크기
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_axes([weight])
        if ink(f, new, 0)[3] - ink(f, new, 0)[1] >= h or size > 3 * h:
            break
        size += 1
    lo, hi = -2.0, 8.0                           # 잉크 폭이 원래 폭과 같아지는 글자 간격(이분 탐색)
    for _ in range(30):
        mid = (lo + hi) / 2
        b = ink(f, new, mid)
        lo, hi = (mid, hi) if b[2] - b[0] < w else (lo, mid)
    track = (lo + hi) / 2
    b = ink(f, new, track)
    x, top = bx0 - (b[0] - PAD), by0 - (b[1] - PAD)
    for ch in new:
        d.text((x, top), ch, font=f, fill=color)
        x += d.textlength(ch, font=f) + track
    return bg, color, f"{size}px · 간격 {track:+.1f}"


PAD = 20


def ink(f, text, track):
    """글자를 한 자씩 track 간격으로 찍었을 때 실제 잉크가 차지하는 네모(여백 PAD 기준 좌표)."""
    canvas = Image.new("L", (int(f.size * len(text) * 2) + 2 * PAD, int(f.size * 2) + 2 * PAD))
    d = ImageDraw.Draw(canvas)
    x = PAD
    for ch in text:
        d.text((x, PAD), ch, font=f, fill=255)
        x += d.textlength(ch, font=f) + track
    return canvas.getbbox()


if __name__ == "__main__":
    media = zipfile.ZipFile(DOCX)
    imgs = {}
    for name, box, old, new, weight in FIXES:
        img = imgs.setdefault(name, Image.open(media.open(f"word/media/{name}")).convert("RGB"))
        bg, color, size = fix(img, box, new, weight)
        print(f"{name}: 「{old}」 → 「{new}」 · 배경 {bg} · 글자색 {color} · {size}")
    for name, img in imgs.items():
        img.save(HERE / name)
        print(f"저장: {name}")
