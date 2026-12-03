"""그림 1(나노바나나 3차) 보정 — ① 정상 카드 타워램프의 빨강 · 노랑 칸 끄기 ② 오른쪽 아래 제미나이 반짝이 표식 지우기 ③ 위 여백 줄이고 아래 띠 모서리 둥글게."""
import sys
from PIL import Image, ImageChops
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB"); w, h = im.size; px = im.load()
k = 1.376  # 화면 좌표(2000 폭) → 원본

def bbox(x0, y0, x1, y1, ok):
    xs, ys = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            if ok(px[x, y]): xs.append(x); ys.append(y)
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)

빨 = lambda c: c[0] > 150 and c[1] < 90 and c[2] < 90
노 = lambda c: c[0] > 200 and c[1] > 150 and c[2] < 110
회 = lambda c: abs(c[0] - c[1]) < 12 and abs(c[1] - c[2]) < 12 and 170 < c[0] < 225
X0, X1 = int(1845 * k), int(1915 * k)
# ① 정상 램프(위) 빨강 · 노랑 칸 → 경고 램프(가운데 카드)의 위 회색 칸을 같은 크기로 옮겨 붙임
r = bbox(X0, int(285 * k), X1, int(340 * k), 빨)
y_ = bbox(X0, int(330 * k), X1, int(375 * k), 노)
g = bbox(X0, int(535 * k), X1, int(590 * k), 회)
print("빨강", r, "노랑", y_, "회색 견본", g)
조각 = im.crop(g)
for b in (r, y_):
    im.paste(조각.resize((b[2] - b[0], b[3] - b[1])), b[:2])
# ② 오른쪽 아래 반짝이 — 그림이 좌우 대칭(왼쪽 · 오른쪽 여백 같음)이라 왼쪽 끝을 거울로 비춰 덮음(맨 아래 띠와 칸 아랫변 줄만)
y띠 = int(1375)
왼 = im.crop((0, y띠, 260, h)).transpose(Image.FLIP_LEFT_RIGHT)
im.paste(왼, (w - 260, y띠))
# ③ 내용 범위(흰색 아닌 곳)로 위 여백 자르기 · 아래 띠의 잘린 아랫변은 띠 윗변 모서리를 뒤집어 둥글게 + 흰 여백
흰 = Image.new("RGB", im.size, (255, 255, 255))
diff = ImageChops.difference(im, 흰).convert("L").point(lambda v: 255 if v > 20 else 0)
bx = diff.getbbox(); print("내용 범위", bx)
띠위 = next(y for y in range(1400, h) if 회(px[w // 2 - 600, y]) and all(회(px[w // 2 - 600, y + d]) for d in range(1, 8)))   # 띠 윗변 = 회색이 8줄 이어지는 첫 줄(칸 아랫변 남색 선이 아님)
print("띠 윗변", 띠위)
R = 22
모서리 = im.crop((0, 띠위, w, 띠위 + R)).transpose(Image.FLIP_TOP_BOTTOM)
위 = max(bx[1] - 24, 0)
새h = h - 위 + 18
새 = Image.new("RGB", (w, 새h), (255, 255, 255))
새.paste(im.crop((0, 위, w, h)), (0, 0))
새.paste(모서리, (0, h - 위 - R))
새.save(out, optimize=True)
print("저장", out, 새.size)
