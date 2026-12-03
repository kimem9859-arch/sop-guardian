"""그림 2(나노바나나 · 스킬 사용 2번째) 보정 — ① 오른쪽 아래 제미나이 반짝이(반투명 흰 별) 걷어 냄 ② 부제 「 」 지움
③ 시연 콘솔 키보드 아이콘 → 스킬 사용 1번째의 버튼 아이콘 ④ 위 마름모 「아니오」 붙임(1번째 그림 글자) · 「계속 지켜봄」 아래로 ⑤ 맨 위 제목 줄 잘라 냄.
쓰는 법: python 그림2보정.py <2번째.png> <1번째.png> <출력.png>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
src, src1, out = sys.argv[1:4]
im = Image.open(src).convert("RGB"); px = im.load()
b1 = Image.open(src1).convert("RGB")
lum = lambda c: (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000

# ① 반짝이 = 흰색을 약 46% 덮은 별꼴(아스트로이드) — 덮은 만큼 빼서 원래 색으로: t = (o − 255α) / (1 − α)
#   값(중심 · 크기 · 가장자리 폭)은 별 둘레의 남은 선이 가장 옅은 것을 골랐다 · 그래도 남는 분홍 바탕 선은 별 바깥 분홍에 맞춘 매끈한 면 색으로 채움
cx, cy, R, A, W = 2641, 1423, 49, 0.46, 2.2
star = lambda x, y: (abs(x - cx) ** (2 / 3) + abs(y - cy) ** (2 / 3)) ** 1.5
for y in range(cy - 56, cy + 57):
    for x in range(cx - 56, cx + 57):
        a = A * max(0.0, min(1.0, (R + W / 2 - star(x, y)) / W))
        if a > 0:
            px[x, y] = tuple(max(0, min(255, round((v - 255 * a) / (1 - a)))) for v in px[x, y])
분홍 = lambda c: c[0] > 238 and 190 < c[1] < 228 and 190 < c[2] < 228
견본 = [(x, y, px[x, y]) for y in range(1366, 1468) for x in range(2584, 2671) if star(x, y) > R + 5 and 분홍(px[x, y])]
def 면(k):   # c = p + q·x + r·y 최소제곱(3×3 정규방정식)
    import itertools
    n = len(견본); sx = sum(t[0] for t in 견본); sy = sum(t[1] for t in 견본)
    sxx = sum(t[0] ** 2 for t in 견본); syy = sum(t[1] ** 2 for t in 견본); sxy = sum(t[0] * t[1] for t in 견본)
    sc = sum(t[2][k] for t in 견본); sxc = sum(t[0] * t[2][k] for t in 견본); syc = sum(t[1] * t[2][k] for t in 견본)
    M = [[n, sx, sy, sc], [sx, sxx, sxy, sxc], [sy, sxy, syy, syc]]
    for i in range(3):
        for j in range(i + 1, 3):
            f = M[j][i] / M[i][i]
            M[j] = [M[j][t] - f * M[i][t] for t in range(4)]
    r = M[2][3] / M[2][2]; q = (M[1][3] - M[1][2] * r) / M[1][1]; p0 = (M[0][3] - M[0][1] * q - M[0][2] * r) / M[0][0]
    return lambda x, y: p0 + q * x + r * y
면들 = [면(k) for k in range(3)]
어두움 = {(x, y) for y in range(1340, 1480) for x in range(2570, 2690) if lum(px[x, y]) < 150}
글자곁 = lambda x, y: any((x + i, y + j) in 어두움 for i in range(-2, 3) for j in range(-2, 3))
for y in range(1360, 1468):              # 별 둘레 밖 9px 까지의 분홍 바탕(글자 · 테두리 곁 2px 제외)
    for x in range(2580, 2672):
        c = px[x, y]
        if star(x, y) < R + 9 and lum(c) > 200 and c[0] > 230 and c[1] > 180 and not 글자곁(x, y):
            px[x, y] = tuple(max(0, min(255, round(m(x, y)))) for m in 면들)
for y in range(1360, 1486):              # 카드 바깥 회색 칸(빨간 테두리 바깥 ~ 칸 끝)
    for x in range(2680, 2708):
        if star(x, y) < R + 9 and lum(px[x, y]) > 200 and not 글자곁(x, y):
            px[x, y] = (238, 239, 238)

# ② 부제 괄호 — 네 칸의 첫 덩이 「 · 마지막 덩이 」(폭 13px · 글자 y 271~315)를 띠 바탕색으로
띠 = px[57, 290]
for x0, x1 in ((80, 92), (609, 621), (892, 905), (1164, 1177), (1583, 1595), (1845, 1857), (2213, 2225), (2574, 2586)):
    for y in range(262, 326):
        for x in range(x0 - 2, x1 + 3):
            px[x, y] = 띠

# ③ 키보드(263~441 × 1045~1183) 지우고 1번째 그림의 버튼 아이콘(299~447 × 1100~1218)을 같은 높이로 맞춰 가운데에
for y in range(1039, 1190):
    for x in range(257, 448):
        px[x, y] = (255, 255, 255)
아이콘 = b1.crop((295, 1096, 451, 1222)); s = 130 / 아이콘.height
아이콘 = 아이콘.resize((round(아이콘.width * s), 130), Image.LANCZOS)
가림 = 아이콘.convert("L").point(lambda v: 0 if v > 250 else min(255, (255 - v) * 6))
im.paste(아이콘, (352 - 아이콘.width // 2, 1114 - 65), 가림)

# ④ 「계속 지켜봄」(1519~1708 × 978~1026)을 52px 아래 · 14px 왼쪽으로 · 그 자리에 「아니오」(1번째 그림 1417~1536 × 685~735 · 높이 44로) 오른쪽 맞춤
바탕 = px[1500, 1000]
글 = im.crop((1515, 975, 1709, 1030))
for y in range(975, 1030):
    for x in range(1515, 1709):
        px[x, y] = 바탕
글가림 = 글.convert("L").point(lambda v: 0 if v > 225 else min(255, (240 - v) * 3))
im.paste(글, (1515 - 14, 975 + 52), 글가림)   # 화살촉과 띄움
아니오 = b1.crop((1417, 685, 1536, 735)); s = 44 / 아니오.height
아니오 = 아니오.resize((round(아니오.width * s), 44), Image.LANCZOS)
아가림 = 아니오.convert("L").point(lambda v: 0 if v > 215 else min(255, (230 - v) * 3))
im.paste(Image.new("RGB", 아니오.size, (20, 20, 25)), (1706 - 14 - 아니오.width, 980), 아가림)

# ⑥ 「아니오 · 계속 지켜봄」 → 마름모로 되돌아오는 고리 화살표(사용자 2026-10-19 「둥근 화살표가 뭔지 구분이 안 돼 · 마름모로 다시 돌아오는 화살표로」)
#    지우기 = 마름모 사이(아래로 내려가던 화살표 · 「아니오」 「계속 지켜봄」 · 둥근 화살표) · 그리기 = 아래 꼭짓점에서 내려가 왼쪽 입력선으로 되돌아감
#    좌표는 잘라 내기 전(+117) · 입력선 = x 1380~1395 세로(위 마름모 왼 꼭짓점으로 들어가는 선)
o = 117
for y in range(842 + o, 958 + o):
    for x in range(1440, 1896):
        px[x, y] = (240, 242, 241)
for y in range(800 + o, 842 + o):                       # 둥근 화살표 윗부분 — 마름모 오른쪽 아래 변(꼭짓점에서 기울기 약 1.25) 바깥만
    변x = 1727 + (836 + o - y) * 1.25
    for x in range(int(변x) + 12, 1896):
        px[x, y] = (240, 242, 241)
d = ImageDraw.Draw(im)
선색, 굵기 = (8, 42, 105), 11
꼭짓x, 꼭짓y, 고리y, 입력x = 1727, 836 + o, 905 + o, 1396
d.line((꼭짓x, 꼭짓y - 2, 꼭짓x, 고리y), fill=선색, width=굵기)
d.line((꼭짓x + 굵기 // 2, 고리y, 입력x + 26, 고리y), fill=선색, width=굵기)
d.polygon([(입력x, 고리y), (입력x + 34, 고리y - 19), (입력x + 34, 고리y + 19)], fill=선색)   # 입력선으로 들어가는 화살촉
글꼴 = ImageFont.truetype(str(Path.home() / ".fonts" / "Pretendard-SemiBold.otf"), 40)
d.text((꼭짓x + 22, 868 + o), "아니오", font=글꼴, fill=(17, 17, 17), anchor="lm")
d.text(((입력x + 꼭짓x) / 2 + 10, 고리y - 24), "계속 지켜봄", font=글꼴, fill=(17, 17, 17), anchor="md")

# ⑤ 제목 줄 잘라 냄 — 머리띠(y 141) 위 24px 남김
im.crop((0, 117, im.width, im.height)).save(out, optimize=True)
print("저장", out, im.width, im.height - 117)
