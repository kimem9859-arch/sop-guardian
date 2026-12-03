"""그림 4(나노바나나 · 스킬 사용 2번째) 보정 — ① 오른쪽 아래 제미나이 반짝이(반투명 흰 별) 걷어 냄 ② 그림 바깥 바탕(연한 회청색)을 흰색으로
③ 사용자 2026-10-19 — 「모델 을림」 → 「모델 올림」 · 「질문,」 「영상,」 쉼표 지움 · 두 줄 설명 여덟 개를 한 줄로(Pretendard · 바꾸지 않은 「버튼 눌림 입력 수신」 크기에 맞춤).
쓰는 법: python 그림4보정.py <2번째.png> <출력.png>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
src, out = sys.argv[1:3]
im = Image.open(src).convert("RGB"); px = im.load()
lum = lambda c: (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000

# ① 별 = 흰색 약 46% · 아스트로이드 · 중심 (2287, 1679) 반지름 47(회색 칸 쪽 끝 · 확대 그림의 아래 끝으로 잼)
cx, cy, R, A, W = 2287, 1679, 47, 0.46, 2.2
star = lambda x, y: (abs(x - cx) ** (2 / 3) + abs(y - cy) ** (2 / 3)) ** 1.5
for y in range(cy - R - 4, cy + R + 5):
    for x in range(cx - R - 4, cx + R + 5):
        a = A * max(0.0, min(1.0, (R + W / 2 - star(x, y)) / W))
        if a > 0:
            px[x, y] = tuple(max(0, min(255, round((v - 255 * a) / (1 - a)))) for v in px[x, y])
어두움 = {(x, y) for y in range(cy - R - 8, cy + R + 9) for x in range(cx - R - 8, cx + R + 9) if lum(px[x, y]) < 150}
글자곁 = lambda x, y: any((x + i, y + j) in 어두움 for i in range(-2, 3) for j in range(-2, 3))
카드끝x, 카드끝y = 2323, 1722                     # 흰 카드 오른쪽 · 아래 테두리 안쪽
for y in range(cy - R - 6, cy + R + 7):           # 남은 둘레 선 — 흰 카드 안은 카드 흰색, 바깥 회색 칸은 칸 회색으로
    for x in range(cx - R - 6, cx + R + 7):
        if star(x, y) > R + 6 or 글자곁(x, y):
            continue
        c = px[x, y]
        if x < 카드끝x and y < 카드끝y and lum(c) > 228:
            px[x, y] = (253, 253, 253)
        elif (x > 카드끝x + 6 or y > 카드끝y + 6) and lum(c) > 239:
            px[x, y] = (236, 237, 241)

for x0, y0, x1, y1 in ((2326, 1670, 2348, 1690), (2276, 1724, 2300, 1745)):   # 카드 테두리 그림자 위에 남은 별 오른쪽 · 아래 끝
    for y in range(y0, y1):
        for x in range(x0, x1):
            if lum(px[x, y]) > 238:
                px[x, y] = (236, 237, 241)

# ② 그림 바깥 바탕 → 흰색(네 구석에서 채우기 · 칸 안 회색과 테두리는 그대로)
for 점 in ((2, 2), (im.width - 3, 2), (2, im.height - 3), (im.width - 3, im.height - 3)):
    ImageDraw.floodfill(im, 점, (255, 255, 255), thresh=14)
# ③ 글자 고치기
d = ImageDraw.Draw(im)
글꼴 = lambda 굵기, 크기: ImageFont.truetype(str(Path.home() / ".fonts" / f"Pretendard-{굵기}.otf"), 크기)
def 줄들(x0, y0, x1, y1, 문턱=140):
    """칸 안의 글 줄 — (위, 아래, 왼, 오른)."""
    ys = [y for y in range(y0, y1) if any(lum(px[x, y]) < 문턱 for x in range(x0, x1, 2))]
    묶음 = []
    for y in ys:
        if 묶음 and y - 묶음[-1][1] <= 5: 묶음[-1][1] = y
        else: 묶음.append([y, y])
    return [(a, b, min(x for x in range(x0, x1) for yy in range(a, b + 1, 2) if lum(px[x, yy]) < 문턱),
             max(x for x in range(x0, x1) for yy in range(a, b + 1, 2) if lum(px[x, yy]) < 문턱)) for a, b in 묶음]
def 맞는크기(글, 굵기, 폭):
    return min(range(24, 80), key=lambda s: abs(d.textlength(글, font=글꼴(굵기, s)) - 폭))
def 쓰기(글, f, 가운데x, 글위, 색=(17, 17, 17)):
    l, t, r, b = d.textbbox((0, 0), 글, font=f, anchor="la")
    d.text((가운데x - (r - l) / 2 - l, 글위 - t), 글, font=f, fill=색, anchor="la")
    return 글위 + (b - t)
# 기준 = gpiozero 설명 「버튼 눌림 입력 수신」(바꾸지 않음)
_, _, gl, gr = 줄들(693, 1520, 1109, 1710)[-1]
설명f = 글꼴("SemiBold", 맞는크기("버튼 눌림 입력 수신", "SemiBold", gr - gl + 1))   # 원래 글 굵기에 가깝게 SemiBold
# 카드 안쪽(테두리 14px 안) · 제목 줄 수 · 새 설명
카드 = [((220, 1214, 540, 1478), 1, "영상 보정과 표시"), ((562, 1214, 872, 1478), 2, "버튼, 공구 검출"),
        ((895, 1214, 1212, 1478), 1, "손끝 위치 추출"), ((220, 1506, 658, 1724), 1, "인식 모델 가속 실행"),
        ((1145, 1506, 1600, 1724), 1, "경고, 차단 명령 전송"), ((1256, 898, 1590, 1148), 1, "음성 받아쓰기"),
        ((1256, 1170, 1590, 1456), 1, "음성 합성"), ((1824, 598, 2322, 860), 1, "질문에 답하는 AI 모델")]
for (x0, y0, x1, y1), 제목줄, 새글 in 카드:
    x0, y0, x1, y1 = x0 + 14, y0 + 14, x1 - 14, y1 - 14
    ls = 줄들(x0, y0, x1, y1)
    제목위, 제목아래 = ls[0][0], ls[제목줄 - 1][1]
    if 제목줄 == 1 and ls[0][1] - ls[0][0] > 80:          # 두 줄 제목이 한 묶음으로 잡힌 경우(MediaPipe)
        제목아래 = ls[0][1]
    설명아래 = ls[-1][1]
    바탕 = px[x0 + 3, y0 + 3]
    제목 = im.crop((x0, 제목위 - 4, x1, 제목아래 + 5))
    d.rectangle((x0, 제목위 - 6, x1, 설명아래 + 6), fill=바탕)
    l, t, r, b = d.textbbox((0, 0), 새글, font=설명f, anchor="la")
    높이 = (제목아래 - 제목위 + 9) + 23 + (b - t)
    위 = round((제목위 + 설명아래) / 2 - 높이 / 2)
    im.paste(제목, (x0, 위))
    쓰기(새글, 설명f, (x0 + x1) / 2, 위 + 제목.height + 23)
    print("설명", 새글, "· 폭", round(d.textlength(새글, font=설명f)), "/ 칸", x1 - x0)
# 「모델 을림」 → 「모델 올림」(크기 = 옛 글 폭에 맞춤 · 왼쪽 맞춤 그대로)
(a, b, l, r), = 줄들(1385, 565, 1600, 618)                 # 화살표(x 1349~1376) 오른쪽만
f = 글꼴("SemiBold", 맞는크기("모델 을림", "SemiBold", r - l + 1))
d.rectangle((l - 4, a - 4, r + 4, b + 4), fill=(255, 255, 255))
lb, tb, rb, bb = d.textbbox((0, 0), "모델 올림", font=f, anchor="la")
d.text((l - lb, a - tb), "모델 올림", font=f, fill=(17, 17, 17), anchor="la")
# 「질문,」 「영상,」 쉼표 지움 — 맨 오른쪽 덩이(쉼표)를 지우고 남은 글을 쉼표 폭의 절반만큼 오른쪽으로(원래 가운데 유지)
for 윗칸 in ((1660, 760, 1782, 814), (1660, 1625, 1782, 1679)):     # 칸 테두리(x 1794~) · 화살촉(y 815~) 밖
    (a, b, l, r), = 줄들(*윗칸)
    xs = [x for x in range(l, r + 1) if any(lum(px[x, y]) < 140 for y in range(a, b + 1))]
    덩이 = []
    for x in xs:
        if 덩이 and x - 덩이[-1][1] <= 3: 덩이[-1][1] = x
        else: 덩이.append([x, x])
    쉼표 = 덩이[-1]; 글오른 = 덩이[-2][1]
    글 = im.crop((l - 2, a - 3, 글오른 + 3, b + 3))
    d.rectangle((l - 3, a - 3, r + 3, b + 2), fill=(255, 255, 255))
    im.paste(글, (l - 2 + (r - 글오른) // 2, a - 3))
    print("쉼표 지움", 쉼표, "· 글", l, 글오른)

im.save(out, optimize=True)
print("저장", out, im.size)
