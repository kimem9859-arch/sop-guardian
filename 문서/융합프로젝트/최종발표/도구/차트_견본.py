"""관문 ① 비교용 — 파이썬(matplotlib)으로 따로 만든 차트 이미지 견본.

쓰는 법: .venv/bin/python 도구/차트_견본.py  →  자산/차트/견본-막대.svg
- 글자는 도형(path)으로 바꿔 담는다 — 발표 PC 에 글꼴이 없어도 똑같이 보인다.
- 크기 = 무대에서 보일 크기(760×380px). 글자 15pt = 무대 20px(96/72 배).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
글꼴 = Path.home() / ".fonts" / "Pretendard-Medium.otf"
font_manager.fontManager.addfont(str(글꼴))
plt.rcParams.update({"font.family": "Pretendard", "svg.fonttype": "path", "axes.unicode_minus": False})

W, H = 760, 380
fig, ax = plt.subplots(figsize=(W / 96, H / 96), dpi=96)
fig.patch.set_alpha(0)
ax.set_facecolor("none")
ax.bar(["견본 A", "견본 B"], [200, 290], width=0.45, color=["#E85D2F", "#D63027"])
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color("#D8D2CC")
ax.set_yticks([])
ax.tick_params(axis="x", length=0, labelsize=15, labelcolor="#2B2B2B", pad=8)
fig.tight_layout()
out = ROOT / "자산" / "차트" / "견본-막대.svg"
fig.savefig(out, format="svg", transparent=True)
print(out)
