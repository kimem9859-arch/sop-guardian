"""S52 모델 학습 — 에폭별 검증 사진(val) mAP50 학습 곡선(지금 시연 모델 기준) → 자산/차트/S52-학습곡선.png

쓰는 법: .venv/bin/python 도구/차트_학습곡선.py
- 값 = 시연 모델의 학습 기록 그대로 — 버튼 E15-button-base · 공구 E13-tool-base(+ 같은 설정 · 다른 시드 s1 · s2)의
  results.csv `metrics/mAP50(B)`(~/sop-project/Rpi5/학습/결과/). 점 = 시연에 쓴 가중치(best.pt)의 에폭 = 요약.json best_epoch.
- 검증 사진 = 학습 도구(ultralytics)가 에폭마다 재는 val 묶음 · 장소1 · 학습과 같은 장소에서 시간 간격을 두고 고름 · 장수 = 나눔 파일 공통.val.
  🔴 「채점 사진」(채점.json · 292장 · 설정을 고를 때 쓴 묶음)과 다르다 — 2026-10-12 처음 판에서 「채점 사진」으로 잘못 적었다가 고침.
- 슬라이드 칸(456×120)에서는 작게 보이고 사진 확대(.photo-card[data-zoom])로 키워 본다(사용자 2026-10-12) — 그래서 글자도 그림 안에 넣는다
  (확대할 때 그림만 커지므로). 이 글자는 원고 대조 · 글자 하한 검사 밖이라 원고에 같은 내용을 적어 둔다.
- 그리는 법 = 인라인 SVG + 덱 글꼴(자산/글꼴/Pretendard) HTML 을 Playwright 로 2배 해상도 PNG 로 찍음(파이 .venv 에 matplotlib 없음).
"""
import csv, json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
학습 = Path.home() / "sop-project/Rpi5/학습"
OUT = ROOT / "자산" / "차트" / "S52-학습곡선.png"
W, H = 1100, 500                                   # CSS px · 2배로 찍음 → 2200×1000
RED, INK, GRAY, LINE, LIGHT = "#D63027", "#2B2B2B", "#6B5F57", "#E4D6CB", "#F3ECE4"
모델 = [("버튼", "E15-button-base", RED, "place1_v2b", "button"), ("공구", "E13-tool-base", INK, "place1_v1", "tool")]


def mAP(run):
    v = [float(r["metrics/mAP50(B)"]) for r in csv.DictReader(open(학습 / "결과" / run / "results.csv"))]
    assert len(v) == 120, (run, len(v))
    return v


data = []
for 이름, run, 색, 나눔, g in 모델:
    best = json.load(open(학습 / "결과" / run / "요약.json", encoding="utf-8"))["best_epoch"]
    val = len(json.load(open(학습 / "나눔" / f"{나눔}.json", encoding="utf-8"))["공통"]["val"])
    data.append(dict(이름=이름, 색=색, main=mAP(run), seeds=[mAP(run + s) for s in ("s1", "s2")], best=best, val=val))

# 판 두 개 — (x0, x1, y_top, y_bot, v_lo, v_hi)
A = (78, 640, 120, 400, 0.0, 1.0)
B = (752, 1062, 120, 400, 0.85, 1.0)


def pt(p, ep, v):
    x0, x1, yt, yb, lo, hi = p
    return x0 + (ep - 1) / 119 * (x1 - x0), yb - (v - lo) / (hi - lo) * (yb - yt)


def poly(p, vals, color, w, op):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(p, i + 1, v) for i, v in enumerate(vals)))
    return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{w}" stroke-opacity="{op}" stroke-linejoin="round" stroke-linecap="round"/>'


def panel(p, cid, yticks, title):
    x0, x1, yt, yb, lo, hi = p
    s = [f'<clipPath id="{cid}"><rect x="{x0}" y="{yt - 3}" width="{x1 - x0}" height="{yb - yt + 6}"/></clipPath>',
         f'<rect x="{x0}" y="{yt}" width="{x1 - x0}" height="{yb - yt}" fill="{LIGHT}" fill-opacity="0.45"/>',
         f'<text x="{x0}" y="{yt - 14}" class="ph">{title}</text>']
    for v in yticks:
        y = pt(p, 1, v)[1]
        s.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{LINE}" stroke-width="1"/>')
        s.append(f'<text x="{x0 - 10}" y="{y + 5.5:.1f}" class="tick" text-anchor="end">{v:.2f}'.rstrip("0").rstrip(".") + "</text>" if False else
                 f'<text x="{x0 - 10}" y="{y + 5.5:.1f}" class="tick" text-anchor="end">{("%.2f" % v) if hi - lo < 0.5 else ("%.1f" % v)}</text>')
    for ep in (1, 20, 40, 60, 80, 100, 120):
        x = pt(p, ep, lo)[0]
        s.append(f'<line x1="{x:.1f}" y1="{yb}" x2="{x:.1f}" y2="{yb + 6}" stroke="{GRAY}" stroke-width="1"/>')
        s.append(f'<text x="{x:.1f}" y="{yb + 26}" class="tick" text-anchor="middle">{ep}</text>')
    s.append(f'<line x1="{x0}" y1="{yb}" x2="{x1}" y2="{yb}" stroke="{GRAY}" stroke-width="1.2"/>')
    s.append(f'<g clip-path="url(#{cid})">')
    for d in data:
        for sv in d["seeds"]:
            s.append(poly(p, sv, d["색"], 1.6, 0.28))
    for d in data:
        s.append(poly(p, d["main"], d["색"], 3.2, 1))
    s.append("</g>")
    for d in data:
        bx, by = pt(p, d["best"], d["main"][d["best"] - 1])
        s.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="6.5" fill="{d["색"]}" stroke="#FFFFFF" stroke-width="2.4"/>')
    return s


btn, tool = data
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
       f'<text x="{A[0] - 46}" y="44" class="title">에폭별 검증 사진 mAP50 · 지금 시연 모델</text>',
       f'<text x="{A[0] - 46}" y="74" class="sub">검증 사진 = 학습 중 에폭마다 재는 장소1 사진 · 버튼 {btn["val"]}장 · 공구 {tool["val"]}장 · 채점 사진 · 다른 장소 시험과는 다른 묶음</text>']
svg += panel(A, "ca", (0.0, 0.2, 0.4, 0.6, 0.8, 1.0), "전체")
svg += panel(B, "cb", (0.85, 0.90, 0.95, 1.00), "위쪽 확대 · 0.85~1.00(그 아래는 잘림)")
# 확대 판 이름표 — 점 옆
bx, by = pt(B, btn["best"], btn["main"][btn["best"] - 1])
svg.append(f'<text x="{bx - 12:.1f}" y="{by + 26:.1f}" class="lab" fill="{RED}" text-anchor="end">버튼 {btn["main"][btn["best"] - 1]:.3f} · {btn["best"]} 에폭</text>')
tx, ty = pt(B, tool["best"], tool["main"][tool["best"] - 1])
lx2, ly2 = B[1] - 6, pt(B, 1, 0.885)[1]
svg.append(f'<line x1="{tx:.1f}" y1="{ty + 9:.1f}" x2="{tx:.1f}" y2="{ly2 - 26:.1f}" stroke="{INK}" stroke-width="1.2"/>')
svg.append(f'<text x="{lx2:.1f}" y="{ly2:.1f}" class="lab" fill="{INK}" text-anchor="end">공구 {tool["main"][tool["best"] - 1]:.3f}</text>')
svg.append(f'<text x="{lx2:.1f}" y="{ly2 + 24:.1f}" class="lab2" fill="{INK}" text-anchor="end">{tool["best"]} 에폭</text>')
# 축 이름
svg.append(f'<text x="{A[1]}" y="{A[3] + 52}" class="axis" text-anchor="end">에폭(학습 사진을 다 본 횟수)</text>')
svg.append(f'<text x="{B[1]}" y="{B[3] + 52}" class="axis" text-anchor="end">에폭</text>')
# 범례
lx, ly = A[0] - 46, 486
leg = [("line", RED, 3.2, 1, "버튼"), ("line", INK, 3.2, 1, "공구"), ("line", GRAY, 1.6, 0.45, "옅은 선 = 같은 설정 · 시드만 바꿔 두 번 더"), ("dot", INK, 0, 1, "점 = 시연에 쓴 가중치")]
for kind, c, w, op, t in leg:
    mark = (f'<line x1="0" y1="{ly - 6}" x2="30" y2="{ly - 6}" stroke="{c}" stroke-width="{w}" stroke-opacity="{op}" stroke-linecap="round"/>'
            if kind == "line" else f'<circle cx="15" cy="{ly - 6}" r="6" fill="{c}" stroke="#FFFFFF" stroke-width="2"/>')
    svg.append(f'<g class="legi">{mark}<text x="40" y="{ly}" class="leg">{t}</text></g>')
svg.append("</svg>")

import base64
font = ROOT / "자산" / "글꼴"
def furl(n):
    return "data:font/woff2;base64," + base64.b64encode((font / n).read_bytes()).decode()
html = f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: P; font-weight: 400; src: url({furl('Pretendard-Regular.woff2')}); }}
@font-face {{ font-family: P; font-weight: 600; src: url({furl('Pretendard-SemiBold.woff2')}); }}
@font-face {{ font-family: P; font-weight: 800; src: url({furl('Pretendard-ExtraBold.woff2')}); }}
html, body {{ margin: 0; background: #fff; }}
svg text {{ font-family: P, sans-serif; fill: {INK}; }}
.title {{ font-size: 30px; font-weight: 800; }}
.sub {{ font-size: 17px; fill: {GRAY}; }}
.ph {{ font-size: 18px; font-weight: 600; fill: {GRAY}; }}
.tick {{ font-size: 16px; fill: {GRAY}; font-variant-numeric: tabular-nums; }}
.axis {{ font-size: 16px; fill: {GRAY}; }}
.lab {{ font-size: 19px; font-weight: 800; }}
.lab2 {{ font-size: 17px; font-weight: 600; }}
.leg {{ font-size: 17px; fill: {INK}; }}
</style>{''.join(svg)}"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
    pg.set_content(html)
    pg.evaluate("document.fonts.ready")
    ok = pg.evaluate("document.fonts.check('800 30px P') && document.fonts.check('400 16px P')")
    assert ok, "Pretendard 를 못 불러옴"
    pg.evaluate(f"""() => {{ let x = {lx}; document.querySelectorAll('g.legi').forEach(g => {{
        g.setAttribute('transform', 'translate(' + x + ',0)'); x += g.getBBox().width + 36; }}); }}""")
    pg.wait_for_timeout(200)
    pg.locator("svg").screenshot(path=str(OUT))
    b.close()
print(OUT, {d["이름"]: (d["best"], round(d["main"][d["best"] - 1], 3), d["val"]) for d in data})
