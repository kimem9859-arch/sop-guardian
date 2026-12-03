"""S07 비정형 작업 비율 — 도넛형 미터(값 하나 · 같은 계열 바탕 고리 위에 채움).

쓰는 법: .venv/bin/python 도구/차트_도넛.py  →  자산/차트/S07-비정형작업.svg
- dataviz: 값 하나는 조각 2개 원 그래프가 아니라 미터 — 바탕 고리 = 크림(같은 따뜻한 계열) · 채움 = 빨강.
- 숫자 글자는 SVG 에 넣지 않고 HTML 로 고리 가운데에 겹친다(원고 대조·글자 하한 검사가 그대로 걸리게).
- 크기 = 무대에서 보일 크기 520×520px. 값은 원고 S07 의 출처(통합 §2.1)에서만.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge

ROOT = Path(__file__).resolve().parents[1]
값 = 54          # 통합 §2.1 「약 54%」
W = 520
fig = plt.figure(figsize=(W / 96, W / 96), dpi=96)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_aspect("equal"); ax.axis("off")
fig.patch.set_alpha(0)
두께 = 0.17
ax.add_patch(Wedge((0, 0), 0.98, 0, 360, width=두께, facecolor="#FBE8D8", edgecolor="none"))          # 바탕 고리(진크림)
끝 = 90 - 360 * 값 / 100
ax.add_patch(Wedge((0, 0), 0.98, 끝, 90, width=두께, facecolor="#D63027", edgecolor="none"))           # 12시부터 시계 방향
out = ROOT / "자산" / "차트" / "S07-비정형작업.svg"
fig.savefig(out, format="svg", transparent=True)
print(out)
