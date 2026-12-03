"""[그림 3] 하드웨어 구성도 — Claude 직접 그림(사용자 2026-10-19).
2판: 같은 크기 3×3 격자는 흐름이 안 보인다(사용자) → 「입력 → 연산과 통신 → 출력과 제어」 세 칸을 왼쪽에서 오른쪽으로 · 가운데 파이 1 을 크게 ·
출력 쪽은 위에서부터 타워램프 · 릴레이 · 아두이노 · 디스플레이(아두이노 · 디스플레이가 파이 1 높이에 와 선이 곧음 · 아두이노 → 릴레이 → 타워램프는 위로) · 입력 쪽 카드는 연산 칸 줄 높이에 맞춤 · 공유기 사진은 바로 선 판(그림/사진/p03_공유기_조정.jpg).
3판(사용자 2026-10-19 「중요한 하드웨어가 상단 · 파이 1 · 아두이노 위 · 스마트 글라스 사진 크게 · 파이 1 사진 작게」) —
위 줄 = 스마트 글라스 · 파이 1 ⇄ 아두이노 · 아래 줄 = 버튼 · 공유기 ⇢ 파이 2(사용자 「스마트 글라스를 상단에」) · 글라스–공유기(점선)와
버튼–파이 1(실선)이 한 번 교차 → 버튼 선이 반원으로 넘어감(브리지) · 출력 칸 = 아두이노 → 릴레이 → 타워램프(아래로) · 디스플레이 맨 아래.
색 · 글씨 = 그림 1 · 2(남색 (3,38,96) · 칸 바탕 연회색 · Pretendard).  쓰는 법: python 그림3_하드웨어구성.py <출력.png>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

여기 = Path(__file__).resolve().parent
나노사진 = 여기.parent / "나노바나나" / "사진"
보고서사진 = 여기.parent.parent / "그림" / "사진"
글꼴 = Path.home() / ".fonts"
F = lambda 굵기, 크기: ImageFont.truetype(str(글꼴 / f"Pretendard-{굵기}.otf"), 크기)
남색, 테두리, 글자, 옅은글자, 칸바탕 = (3, 38, 96), (169, 169, 169), (0, 0, 0), (40, 40, 40), (240, 242, 244)

W, H = 2752, 1800
M, 띠 = 40, 100
A = (M, 620); B = (820, 1800); C = (2000, W - M)          # 세 칸의 x 범위(칸 사이 200 = 연결 글씨 자리)
위, 아래 = M + 띠 + 30, H - M - 30                        # 칸 안 카드가 놓이는 y 범위

def 사진(이름):
    return Image.open((보고서사진 / 이름) if 이름.startswith("p0") else (나노사진 / 이름)).convert("RGB")

im = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(im)
for (x0, x1), 제목 in ((A, "입력"), (B, "연산과 통신"), (C, "출력과 제어")):
    d.rounded_rectangle((x0, M, x1, H - M), 26, fill=칸바탕)
    d.rounded_rectangle((x0, M, x1, M + 띠), 26, fill=남색)
    d.rectangle((x0, M + 띠 - 26, x1, M + 띠), fill=남색)
    d.text(((x0 + x1) / 2, M + 띠 / 2), 제목, font=F("Bold", 62), fill=(255, 255, 255), anchor="mm")

# 줄바꿈 = 빈칸에서만 · \u00a0(나뉘지 않는 빈칸)으로 묶은 낱말은 한 줄에
# 카드 자리: (x0, y0, x1, y1), 놓임(세로 = 사진 위 · 글 아래 / 가로 = 사진 왼쪽 · 글 오른쪽), 사진, 이름, 둘째 줄, 역할, 자를 곳, 사진 최대 (폭, 높이)
ax0, ax1 = A[0] + 28, A[1] - 28
bx0, bx1 = B[0] + 28, B[1] - 28
cx0, cx1 = C[0] + 28, C[1] - 28
윗줄 = (위, 960)                                             # 위 줄 = 버튼 · 파이 1
아랫줄 = (1100, 아래)                                          # 아래 줄 = 스마트 글라스 · 공유기 · 파이 2
C높이 = (아래 - 위 - 3 * 64) // 4
C줄 = [(위 + i * (C높이 + 64), 위 + i * (C높이 + 64) + C높이) for i in range(4)]
카드 = {
    "글라스": ((ax0, 윗줄[0], ax1, 윗줄[1]), "세로", "글라스.jpg", "스마트 글라스", "XIAO ESP32-S3 Sense", "작업자 시점 영상 촬영과 음성\u00a0입출력", None, (9999, 9999)),
    # 파이 1 = 칸 안 양옆 150px 를 비워 화살표 자리(사용자 2026-10-19)
    "파이1": ((bx0 + 150, 윗줄[0], bx1 - 150, 윗줄[1]), "세로", "파이1.jpg", "Raspberry\u00a0Pi\u00a05 (파이\u00a01)", "Hailo-8 AI 가속 칩", "영상 인식, 순서 판정, 화면\u00a0출력,\u00a0음성\u00a0처리", None, (9999, 320)),
    "버튼": ((ax0, 아랫줄[0], ax1, 아랫줄[1]), "세로", "버튼.jpg", "아케이드 버튼 4개와 비상정지", None, "정비 단계 조작과 비상정지\u00a0입력", None, (9999, 340)),
    "공유기": ((bx0, 아랫줄[0], bx0 + 360, 아랫줄[1]), "세로", "p03_공유기_조정.jpg", "공유기", None, "장치\u00a0사이 네트워크\u00a0통신\u00a0중계", None, (9999, 300)),
    "파이2": ((bx1 - 360, 아랫줄[0], bx1, 아랫줄[1]), "세로", "파이2.jpg", "Raspberry\u00a0Pi\u00a05 (파이 2)", None, "생성형\u00a0AI 답변\u00a0전용", None, (9999, 300)),
    "아두이노": ((cx0, C줄[0][0], cx1, C줄[0][1]), "가로", "아두이노.jpg", "Arduino UNO R4 Minima", None, "타워램프와 부저\u00a0제어", None, None),
    "릴레이": ((cx0, C줄[1][0], cx1, C줄[1][1]), "가로", "릴레이.jpg", "릴레이 8채널", None, "타워램프와 부저\u00a0전원\u00a0개폐", None, None),
    "타워램프": ((cx0, C줄[2][0], cx1, C줄[2][1]), "가로", "타워램프.jpg", "부저 내장 타워램프", None, "작업 상태 색 표시와 차단 때 경고음", (0, 0.08, 1, 0.80), None),
    "디스플레이": ((cx0, C줄[3][0], cx1, C줄[3][1]), "가로", "디스플레이.jpg", "10.5인치 터치 디스플레이", None, "작업자 화면 표시와 차단 해제 입력", None, None),
}

# 카드 그림자
그림자 = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(그림자)
for (x0, y0, x1, y1), *_ in 카드.values():
    gd.rounded_rectangle((x0 + 3, y0 + 8, x1 + 3, y1 + 8), 26, fill=55)
그림자 = 그림자.filter(ImageFilter.GaussianBlur(10))
im.paste(Image.new("RGB", (W, H), (150, 150, 150)), (0, 0), 그림자.point(lambda v: v * 0.5))
d = ImageDraw.Draw(im)

def 줄바꿈(글, 글꼴, 폭):
    줄들, 지금 = [], ""
    for 말 in 글.split(" "):
        시험 = (지금 + " " + 말).strip()
        if d.textlength(시험, font=글꼴) <= 폭: 지금 = 시험
        else: 줄들.append(지금); 지금 = 말
    return 줄들 + [지금]

def 사진넣기(p, 칸):
    x0, y0, x1, y1 = 칸
    s = min((x1 - x0) / p.width, (y1 - y0) / p.height)
    p = p.resize((max(1, round(p.width * s)), max(1, round(p.height * s))), Image.LANCZOS)
    px0, py0 = x0 + (x1 - x0 - p.width) // 2, y0 + (y1 - y0 - p.height) // 2
    가림 = Image.new("L", p.size, 0); ImageDraw.Draw(가림).rounded_rectangle((0, 0, p.width - 1, p.height - 1), 14, fill=255)
    im.paste(p, (px0, py0), 가림)
    d.rounded_rectangle((px0, py0, px0 + p.width - 1, py0 + p.height - 1), 14, outline=(205, 205, 205), width=2)

for k, ((x0, y0, x1, y1), 놓임, 파일, 이름, 둘째, 역할, 자름, 최대) in 카드.items():
    굵게 = k == "파이1"
    d.rounded_rectangle((x0, y0, x1, y1), 26, fill=(255, 255, 255), outline=남색 if 굵게 else 테두리, width=8 if 굵게 else 3)
    p = 사진(파일)
    if 자름:
        p = p.crop((int(자름[0] * p.width), int(자름[1] * p.height), int(자름[2] * p.width), int(자름[3] * p.height)))
    if 놓임 == "세로":
        글폭 = x1 - x0 - 44
        크 = 64 if 굵게 else 56
        while 크 > 40 and max(d.textlength(조각, font=F("Bold", 크)) for 조각 in 이름.split(" ")) > 글폭:   # 안 나뉘는 낱말이 폭을 넘으면 글씨를 줄임
            크 -= 2
        줄들 = [(줄, F("Bold", 크), 글자) for 줄 in 줄바꿈(이름, F("Bold", 크), 글폭)]
        if 둘째: 줄들.append((둘째, F("SemiBold", 52 if 굵게 else 48), 남색 if 굵게 else 옅은글자))
        줄들 += [(줄, F("Medium", 50 if 굵게 else 46), 옅은글자) for 줄 in 줄바꿈(역할, F("Medium", 50 if 굵게 else 46), 글폭)]
        글높이 = sum(f.size + 10 for _, f, _ in 줄들) - 10
        y = y1 - 30 - 글높이
        for 글, f, 색 in 줄들:
            d.text(((x0 + x1) / 2, y), 글, font=f, fill=색, anchor="ma"); y += f.size + 10
        칸 = [x0 + 30, y0 + 28, x1 - 30, y1 - 30 - 글높이 - 22]
        if 최대:                                          # 사진 최대 크기 — 넘치면 칸을 가운데로 줄임
            dw, dh = max(0, 칸[2] - 칸[0] - 최대[0]) // 2, max(0, 칸[3] - 칸[1] - 최대[1]) // 2
            칸 = [칸[0] + dw, 칸[1] + dh, 칸[2] - dw, 칸[3] - dh]
        사진넣기(p, tuple(칸))
    else:
        사진폭 = 230
        사진넣기(p, (x0 + 24, y0 + 22, x0 + 24 + 사진폭, y1 - 22))
        글x0 = x0 + 24 + 사진폭 + 26; 글폭 = x1 - 24 - 글x0
        줄들 = [(줄, F("Bold", 54), 글자) for 줄 in 줄바꿈(이름, F("Bold", 54), 글폭)]
        줄들 += [(줄, F("Medium", 46), 옅은글자) for 줄 in 줄바꿈(역할, F("Medium", 46), 글폭)]
        글높이 = sum(f.size + 10 for _, f, _ in 줄들) - 10
        y = (y0 + y1) / 2 - 글높이 / 2
        for 글, f, 색 in 줄들:
            d.text((글x0, y), 글, font=f, fill=색, anchor="la"); y += f.size + 10

# 연결선
def 화살촉(x, y, 방향):
    a, b = 30, 17
    dx, dy = {"오": (1, 0), "왼": (-1, 0), "아": (0, 1), "위": (0, -1)}[방향]
    d.polygon([(x, y), (x - dx * a - dy * b, y - dy * a - dx * b), (x - dx * a + dy * b, y - dy * a + dx * b)], fill=남색)
def 선(점들, 시작촉=None, 끝촉=None, 점선=False):
    for (ax, ay), (bx, by) in zip(점들, 점들[1:]):
        if not 점선:
            d.line((ax, ay, bx, by), fill=남색, width=7)
        else:
            길이 = abs(bx - ax) + abs(by - ay)
            for i in range(int(길이 // 36) + 1):
                t0, t1 = i * 36 / 길이, min((i * 36 + 22) / 길이, 1)
                d.line((ax + (bx - ax) * t0, ay + (by - ay) * t0, ax + (bx - ax) * t1, ay + (by - ay) * t1), fill=남색, width=7)
    for (x, y), (px, py), 촉 in ((점들[0], 점들[1], 시작촉), (점들[-1], 점들[-2], 끝촉)):
        if 촉: 화살촉(x, y, 촉)
def 글씨(x, y, 글, 기준="mm"):
    f = F("SemiBold", 50)
    l, t, r, b = d.textbbox((x, y), 글, font=f, anchor=기준)
    d.rounded_rectangle((l - 10, t - 6, r + 10, b + 6), 10, fill=(255, 255, 255))
    d.text((x, y), 글, font=f, fill=글자, anchor=기준)
k = lambda n: 카드[n][0]
g = 4
# 1) 스마트 글라스 ↔ 공유기 — 무선(점선) · 글라스 오른변 → 연산 칸 안쪽 왼 여백(xg)에서 아래로 → 공유기 윗변
xg, xb = k("공유기")[0] + 52, A[1] + 80                     # 무선 선이 내려가는 x(칸 안 여백) · 버튼 선이 올라가는 x(칸 사이 틈)
yg = (k("글라스")[1] + k("글라스")[3]) // 2
선([(k("글라스")[2] + g, yg), (xg, yg), (xg, k("공유기")[1] - g)], "왼", "아", 점선=True)
글씨((k("글라스")[2] + xg) / 2, yg - 50, "무선"); 글씨((k("글라스")[2] + xg) / 2, yg + 50, "영상, 소리")
# 2) 버튼 → 파이 1 — GPIO · 버튼 오른변 → xb 에서 위로 → 파이 1 왼변 · 무선 선(xg)과 만나는 곳은 반원으로 넘어감
yb = k("버튼")[1] + 170; yp = k("파이1")[3] - 110; 반지름 = 18
선([(k("버튼")[2] + g, yb), (xb, yb), (xb, yp), (xg - 반지름, yp)])
d.arc((xg - 반지름, yp - 반지름, xg + 반지름, yp + 반지름), 180, 360, fill=남색, width=7)
선([(xg + 반지름, yp), (k("파이1")[0] - g, yp)], None, "오")
글씨((xb + xg) / 2, yp - 50, "GPIO")
# 2b) 파이 1 ↔ 아두이노 — USB 시리얼(위 줄 · 아두이노 높이 가운데)
y = (k("아두이노")[1] + k("아두이노")[3]) // 2; a, b = k("파이1")[2] + g, k("아두이노")[0] - g
선([(a, y), (b, y)], "왼", "오"); 글씨((B[1] + C[0]) / 2, y - 50, "USB 시리얼"); 글씨((B[1] + C[0]) / 2, y + 50, "명령, 응답")
# 3) 파이 1 ↔ 공유기 — 유선(세로)
x = k("공유기")[2] - 110; a, b = k("파이1")[3] + g, k("공유기")[1] - g        # 공유기 윗변 오른쪽(왼쪽은 무선 선) · 파이 1 아래변 안
선([(x, a), (x, b)], "위", "아"); 글씨(x + 26, (a + b) / 2, "유선", "lm")
y = (k("공유기")[1] + k("공유기")[3]) // 2
# 5) 공유기 ↔ 파이 2 — 유선
a, b = k("공유기")[2] + g, k("파이2")[0] - g
선([(a, y), (b, y)], "왼", "오"); 글씨((a + b) / 2, y - 50, "유선"); 글씨((a + b) / 2, y + 50, "질문, 답변")
# 6) 파이 1 ↔ 디스플레이 — 파이 1 오른변 아래쪽에서 칸 사이 틈으로 내려가 디스플레이로
yp = k("파이1")[3] - 70; yd = (k("디스플레이")[1] + k("디스플레이")[3]) // 2; xm = (B[1] + C[0]) // 2
선([(k("파이1")[2] + g, yp), (xm, yp), (xm, yd), (k("디스플레이")[0] - g, yd)], "왼", "오")
글씨(xm, (yp + yd) / 2, "화면, 터치")
# 7) 아두이노 → 릴레이 → 타워램프 — 아래로(카드 사이 짧은 세로 화살표 · 사진 가운데 줄)
xa = k("아두이노")[0] + 24 + 125
for 앞, 뒤 in (("아두이노", "릴레이"), ("릴레이", "타워램프")):
    선([(xa, k(앞)[3] + g), (xa, k(뒤)[1] - g)], None, "아")

im.save(sys.argv[1], optimize=True)
print("저장", sys.argv[1], im.size)
