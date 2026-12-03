"""S52 모델 학습 — 설정 실험 비교(공구 · 채점 사진 재현율) → 자산/차트/S52-실험비교.png

쓰는 법: .venv/bin/python 도구/차트_실험비교.py
- 15쪽의 대표 그림 하나(사용자 2026-10-12 「대표 도식 이미지를 하나만 · 제일 중요한 또는 핵심인 결과」) — 장의 주장
  「기본값 대신 근거 있는 시작값으로 · 실험으로 비교해 고름」을 받치는 그림. 학습 곡선(도구/차트_학습곡선.py)은 쓰지 않는다.
- 값 = 각 실험의 채점 기록 그대로(~/sop-project/Rpi5/학습/결과/<실험>/채점.json · 채점 사진 292장 · 공구 정답 126 · conf 0.65 · IoU 0.5)의
  `전체.recall`. 실험 묶음 · 판정 = 저널 §12.85 · §12.87 · §12.90(채택 규칙 = 종류별 재현율 3개 · 정밀도에서 후보 최저 > 기준 최고).
- 버튼은 모든 설정이 채점 1.0(천장 · 저널 §12.88)이라 그림에 넣지 않고 아래 줄에 적는다.
- 칸(456×120)에서는 작게 보이고 사진 확대(.photo-card[data-zoom])로 키워 본다 — 그래서 글자도 그림 안에 넣는다(원고 [그래프:] 꼬리표에 같은 내용).
- 그리는 법 = 인라인 SVG + 덱 글꼴 Pretendard(data URI)를 Playwright 2배 PNG 로(파이 .venv 에 matplotlib 없음).
"""
import base64, json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
결과 = Path.home() / "sop-project/Rpi5/학습/결과"
OUT = ROOT / "자산" / "차트" / "S52-실험비교.png"
W, H = 1100, 596
RED, INK, GRAY, LINE, BAND, MUTE = "#D63027", "#2B2B2B", "#6B5F57", "#E4D6CB", "#FBE8D8", "#A99A8F"

# (이름, 실험 폴더 시드 0·1·2, 판정, 종류) — 종류: start · base · try · demo
줄 = [
    ("처음 시작값 · 일찍 멈춤", ["E0b-tool-s0", "E0b-tool-s1", "E0b-tool-s2"], "→ 끝까지 학습으로 바꿈", "start"),
    ("지금 설정 · 120 에폭 끝까지", ["E0c-tool-f120", "E0c-tool-f120s1", "E0c-tool-f120s2"], "기준", "base"),
    ("학습률 0.0005", ["E4c-tool-f120lr0005", "E4c-tool-f120lr0005s1", "E4c-tool-f120lr0005s2"], "기각 · 기준과 겹침", "try"),
    ("입력 768×1024", ["E1c-tool-f120in1024", "E1c-tool-f120in1024s1", "E1c-tool-f120in1024s2"], "기각 · 기준과 겹침", "try"),
    ("학습률 · 입력 둘 다", ["E7c-tool-f120both", "E7c-tool-f120boths1", "E7c-tool-f120boths2"], "기각 · 기준과 겹침", "try"),
    ("자동 탐색 상위 1", ["E8-tool-T1t002", "E10-tool-t002s1", "E10-tool-t002s2"], "기각 · 기준과 겹침", "try"),
    ("자동 탐색 상위 2", ["E8-tool-T1t000", "E10-tool-t000s1", "E10-tool-t000s2"], "기각 · 기준과 겹침", "try"),
    ("자동 탐색 상위 3", ["E8-tool-T1t016", "E10-tool-t016s1", "E10-tool-t016s2"], "기각 · 기준과 겹침", "try"),
    ("가림 증강", ["E11-tool-cutmix03", "E11-tool-cutmix03s1", "E11-tool-cutmix03s2"], "기각 · 기준과 겹침", "try"),
    ("SGD 최적화기", ["E12-tool-sgd", "E12-tool-sgds1", "E12-tool-sgds2"], "기각 · 기준과 겹침", "try"),
    ("흐림 증강", ["E14-tool-blur", "E14-tool-blurs1", "E14-tool-blurs2"], "기각 · driver 낮아짐", "try"),
    ("시연 모델 판 · 같은 설정", ["E13-tool-base", "E13-tool-bases1", "E13-tool-bases2"], "★ = 시연 모델(시드 0)", "demo"),
]


def recall(run):
    j = json.load(open(결과 / run / "채점.json", encoding="utf-8"))
    assert j["사진"] == 292 and abs(j["conf"] - 0.65) < 1e-9, (run, j["사진"], j["conf"])
    return j["전체"]["recall"]


rows = [(n, [recall(r) for r in rs], v, k) for n, rs, v, k in 줄]
base = next(v for n, v, _, k in rows if k == "base")
lo_b, hi_b = min(base), max(base)

LX, PX0, PX1, VX = 262, 300, 790, 812           # 이름 오른쪽 끝 · 그림 x 범위 · 판정 글 시작
V0, V1 = 0.65, 0.85
TOP, ROWH = 112, 29


def X(v):
    return PX0 + (v - V0) / (V1 - V0) * (PX1 - PX0)


def Y(i):
    return TOP + i * ROWH + ROWH / 2


bottom = TOP + len(rows) * ROWH
s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
     f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
     f'<text x="20" y="42" class="title">설정 실험 비교 · 공구 모델 · 채점 사진 재현율</text>',
     f'<text x="20" y="72" class="sub">채점 사진 = 장소1 292장(공구 126개) · 시연과 같은 신뢰도 0.65 · 점 = 같은 설정을 시드만 바꿔 3번 · 띠 = 지금 설정의 범위</text>']
# 지금 설정 범위 띠 · 눈금
s.append(f'<rect x="{X(lo_b):.1f}" y="{TOP - 6}" width="{X(hi_b) - X(lo_b):.1f}" height="{bottom - TOP + 12}" fill="{BAND}"/>')
for t in (0.65, 0.70, 0.75, 0.80, 0.85):
    s.append(f'<line x1="{X(t):.1f}" y1="{TOP - 6}" x2="{X(t):.1f}" y2="{bottom + 6}" stroke="{LINE}" stroke-width="1"/>')
    s.append(f'<text x="{X(t):.1f}" y="{bottom + 28}" class="tick" text-anchor="middle">{t:.2f}</text>')
s.append(f'<text x="{(PX0 + PX1) / 2:.1f}" y="{bottom + 52}" class="axis" text-anchor="middle">재현율 = 공구 126개 가운데 놓치지 않은 비율</text>')
s.append(f'<text x="{X(hi_b) + 6:.1f}" y="{TOP - 12}" class="band">지금 설정 범위</text>')
for i, (n, v, verdict, k) in enumerate(rows):
    y = Y(i)
    if i in (2, 11):                                  # 실험 묶음 · 시연 모델 줄 앞 구분선
        s.append(f'<line x1="20" y1="{y - ROWH / 2:.1f}" x2="{W - 20}" y2="{y - ROWH / 2:.1f}" stroke="{LINE}" stroke-width="1" stroke-dasharray="3 4"/>')
    col = {"start": MUTE, "base": RED, "try": INK, "demo": RED}[k]
    s.append(f'<text x="{LX}" y="{y + 6:.1f}" class="{"lab b" if k in ("base", "demo") else "lab"}" text-anchor="end">{n}</text>')
    s.append(f'<line x1="{X(min(v)):.1f}" y1="{y:.1f}" x2="{X(max(v)):.1f}" y2="{y:.1f}" stroke="{col}" stroke-width="2.4" stroke-opacity="0.55"/>')
    for j, a in enumerate(v):
        if k == "demo" and j == 0:
            cx, cy = X(a), y
            pts = " ".join(f"{cx + r * __import__('math').cos(__import__('math').pi / 2 + q * __import__('math').pi / 5):.1f},"
                           f"{cy - r * __import__('math').sin(__import__('math').pi / 2 + q * __import__('math').pi / 5):.1f}"
                           for q, r in zip(range(10), [10, 4.3] * 5))
            s.append(f'<polygon points="{pts}" fill="{RED}" stroke="#FFFFFF" stroke-width="1.6"/>')
        else:
            s.append(f'<circle cx="{X(a):.1f}" cy="{y:.1f}" r="6" fill="{col}" stroke="#FFFFFF" stroke-width="1.8"/>')
    vcls = "v red" if k in ("start", "base", "demo") else "v"
    s.append(f'<text x="{VX}" y="{y + 6:.1f}" class="{vcls}">{verdict}</text>')
mean = lambda v: sum(v) / len(v)                     # noqa: E731
start = next(v for n, v, _, k in rows if k == "start")
s.append(f'<text x="20" y="{H - 40}" class="foot">판정 = 종류별 재현율 3개 · 정밀도에서 후보의 최저가 기준의 최고를 넘을 때만 채택(시드 3번씩)</text>')
s.append(f'<text x="20" y="{H - 14}" class="foot">끝까지 학습은 평균 {mean(start):.2f} → {mean(base):.2f}로 올라 바꿈 · 흐림은 같은 판 기준과 비교 · 버튼은 모든 설정이 1.00(천장)이라 비교에서 뺌</text>')
s.append("</svg>")

font = ROOT / "자산" / "글꼴"
furl = lambda n: "data:font/woff2;base64," + base64.b64encode((font / n).read_bytes()).decode()   # noqa: E731
html = f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: P; font-weight: 400; src: url({furl('Pretendard-Regular.woff2')}); }}
@font-face {{ font-family: P; font-weight: 600; src: url({furl('Pretendard-SemiBold.woff2')}); }}
@font-face {{ font-family: P; font-weight: 800; src: url({furl('Pretendard-ExtraBold.woff2')}); }}
html, body {{ margin: 0; background: #fff; }}
svg text {{ font-family: P, sans-serif; fill: {INK}; }}
.title {{ font-size: 29px; font-weight: 800; }}
.sub {{ font-size: 16.5px; fill: {GRAY}; }}
.tick, .axis {{ font-size: 16px; fill: {GRAY}; font-variant-numeric: tabular-nums; }}
.lab {{ font-size: 17px; }}
.lab.b {{ font-weight: 800; }}
.v {{ font-size: 16.5px; fill: {GRAY}; }}
.v.red {{ fill: {RED}; font-weight: 800; }}
.band {{ font-size: 15px; font-weight: 600; fill: {RED}; }}
.foot {{ font-size: 15px; fill: {GRAY}; }}
</style>{''.join(s)}"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
    pg.set_content(html)
    pg.evaluate("document.fonts.ready")
    assert pg.evaluate("document.fonts.check('800 29px P') && document.fonts.check('400 16px P')"), "Pretendard 를 못 불러옴"
    over = pg.evaluate(f"[...document.querySelectorAll('text')].filter(t => {{ const b = t.getBBox(); return b.x < 0 || b.x + b.width > {W} }}).map(t => t.textContent)")
    assert not over, f"글자가 그림 밖으로 나감: {over}"
    pg.locator("svg").screenshot(path=str(OUT))
    b.close()
print(OUT, {n: [round(a, 3) for a in v] for n, v, _, _ in rows})
