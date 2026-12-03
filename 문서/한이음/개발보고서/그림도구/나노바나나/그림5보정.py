"""그림 5(나노바나나 · 스킬 사용 2번째) 보정 — 오른쪽 아래 분홍 「틀린 버튼이면」 칸 위의 제미나이 반짝이(반투명 흰 별) 걷어 냄.
별 중심 · 크기는 둘레 분홍이 가장 고르게 되는 값을 찾고, 덮인 만큼 빼서 되살린 뒤 남은 둘레 선은 둘레 분홍에 맞춘 매끈한 면 색으로 채운다.
② 사용자 2026-10-19 검토 #3 — 맨 위 참여자 상자 여섯 개를 회색 → 남색 바탕 · 흰 글씨(다른 그림의 남색 머리와 맞춤 · 글자 모양은 그대로 밝기만 뒤집음).
쓰는 법: python 그림5보정.py <2번째.png> <출력.png>"""
import sys, itertools
from PIL import Image
src, out = sys.argv[1:3]
im = Image.open(src).convert("RGB"); px = im.load()
lum = lambda c: (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000
star = lambda x, y, cx, cy: (abs(x - cx) ** (2 / 3) + abs(y - cy) ** (2 / 3)) ** 1.5
분홍 = lambda c: c[0] > 235 and 195 < c[1] < 232 and 195 < c[2] < 232
A, W = 0.46, 2.2

def 되살림(cx, cy, R, p):
    t = {}
    for y in range(cy - R - 3, cy + R + 4):
        for x in range(cx - R - 3, cx + R + 4):
            a = A * max(0.0, min(1.0, (R + W / 2 - star(x, y, cx, cy)) / W))
            if a > 0:
                t[x, y] = tuple(max(0, min(255, round((v - 255 * a) / (1 - a)))) for v in p[x, y])
    return t
# 바깥 분홍 견본 = 별에서 떨어진 분홍(면 맞추기 · 점수용)
견본 = [(x, y, px[x, y]) for y in range(1600, 1745, 3) for x in range(2160, 2330, 3) if 분홍(px[x, y]) and star(x, y, 2288, 1680) > 60]
def 면(k):
    n = len(견본); sx = sum(t[0] for t in 견본); sy = sum(t[1] for t in 견본)
    sxx = sum(t[0] ** 2 for t in 견본); syy = sum(t[1] ** 2 for t in 견본); sxy = sum(t[0] * t[1] for t in 견본)
    sc = sum(t[2][k] for t in 견본); sxc = sum(t[0] * t[2][k] for t in 견본); syc = sum(t[1] * t[2][k] for t in 견본)
    M = [[n, sx, sy, sc], [sx, sxx, sxy, sxc], [sy, sxy, syy, syc]]
    for i in range(3):
        for j in range(i + 1, 3):
            f = M[j][i] / M[i][i]; M[j] = [M[j][q] - f * M[i][q] for q in range(4)]
    r = M[2][3] / M[2][2]; q = (M[1][3] - M[1][2] * r) / M[1][1]; p0 = (M[0][3] - M[0][1] * q - M[0][2] * r) / M[0][0]
    return lambda x, y: p0 + q * x + r * y
면들 = [면(k) for k in range(3)]
best = None
for cx, cy, R in itertools.product(range(2280, 2297, 2), range(1672, 1689, 2), (44, 46, 48, 50)):
    t = 되살림(cx, cy, R, px)
    e = [abs(v[1] - 면들[1](x, y)) for (x, y), v in t.items() if 분홍(px[x, y]) or 분홍(v)]
    s = sum(e) / max(len(e), 1)
    if best is None or s < best[0]: best = (s, cx, cy, R)
_, cx, cy, R = best
print("별", cx, cy, R, round(best[0], 2))
for (x, y), v in 되살림(cx, cy, R, px).items():
    px[x, y] = v
어두움 = {(x, y) for y in range(cy - R - 18, cy + R + 19) for x in range(cx - R - 18, cx + R + 19) if lum(px[x, y]) < 200}
곁 = lambda x, y: any((x + i, y + j) in 어두움 for i in range(-2, 3) for j in range(-2, 3))
회색 = lambda c: lum(c) < 170 and max(c) - min(c) < 30          # 칸 테두리(회색)
def 칸안(x, y):
    """칸 안 = 그 줄에서 오른쪽으로 · 그 열에서 아래로 회색 테두리를 만나기 전(둥근 모서리 포함)."""
    오른 = any(회색(px[xx, y]) for xx in range(x, min(x + 140, im.width)))
    아래 = any(회색(px[x, yy]) for yy in range(y, min(y + 140, im.height)))
    return 오른 and 아래
for y in range(cy - R - 14, cy + R + 15):          # 실제 별은 아스트로이드보다 통통 — 둘레 상자 안 밝은 곳을 모두 다시 채움
    for x in range(cx - R - 14, cx + R + 15):
        c = px[x, y]
        if not 곁(x, y) and lum(c) > 205:
            px[x, y] = tuple(max(0, min(255, round(m(x, y)))) for m in 면들) if 칸안(x, y) else (255, 255, 255)
# ② 참여자 상자 — 바탕(밝기 약 236) → 남색 · 글자(검정 · 회색) → 흰색 · 테두리(밝기 약 112) → 남색
남색 = (3, 38, 96)
섞기 = lambda t: tuple(round(t * n + (1 - t) * 255) for n in 남색)
for x0, x1 in ((22, 389), (440, 800), (839, 1198), (1233, 1591), (1625, 1983), (2018, 2376)):
    for y in range(17, 240):
        for x in range(x0 - 1, x1 + 2):
            c = px[x, y]; L = lum(c)
            테두리 = y < 25 or y > 231 or x < x0 + 6 or x > x1 - 6
            if 테두리:
                t = max(0.0, min(1.0, (255 - L) / (255 - 112)))      # 테두리 · 바깥 흰 바탕 사이 경계
            else:
                t = max(0.0, min(1.0, (L - 20) / (236 - 20)))         # 바탕 = 1(남색) · 글자 = 0(흰색)
            px[x, y] = 섞기(t)
im.save(out, optimize=True)
print("저장", out, im.size)
