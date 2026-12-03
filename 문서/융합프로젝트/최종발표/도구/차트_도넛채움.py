"""S07 입체 도넛을 두 겹으로 나눈다 — 5쪽 「그래프가 차는」 애니메이션용(2026-10-13 사용자).

쓰는 법: .venv/bin/python 도구/차트_도넛채움.py
  읽음  자산/차트/S07-비정형작업-입체.svg (직접 그린 원본 · 그대로 둠)
  씀    자산/차트/S07-비정형작업-입체-바탕.svg — 그림자 + 바탕 고리 + 54% 조각을 바탕 색으로(빈 고리)
        자산/차트/S07-비정형작업-입체-채움.svg — 54% 조각(빨강 옆면 · 윗면 · 윗면 빛줄)만 · 나머지는 투명
두 장을 겹치면 원본과 같은 그림이 된다(원본도 빨강 조각을 맨 나중에 그린다). 화면에서는 채움 장을
가운데에서 시계 방향으로 쓸며 드러낸다(틀 CSS 의 원뿔 가림).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "자산" / "차트" / "S07-비정형작업-입체.svg"
BASE = SRC.with_name("S07-비정형작업-입체-바탕.svg")
FILL = SRC.with_name("S07-비정형작업-입체-채움.svg")

svg = SRC.read_text(encoding="utf-8")
head, body = svg.split("</defs>", 1)
head += "</defs>"
body = body.replace("</svg>", "")
shapes = re.findall(r"<(?:path|ellipse)\b[^>]*/>", body)
assert "".join(shapes).replace("\n", "") == body.replace("\n", ""), "원본에 path · ellipse 밖의 요소가 있다 — 나누는 규칙을 다시 볼 것"

red = [s for s in shapes if 'url(#rt)' in s or 'url(#rs)' in s or 'stroke="#FFFFFF"' in s]
rest = [s for s in shapes if s not in red]
assert len(red) == 48 and len(rest) == 32, (len(red), len(rest))   # 빨강 옆면 46 + 윗면 1 + 빛줄 1 · 그림자 1 + 바탕 옆면 30 + 윗면 1

recolored = [s.replace("url(#rt)", "url(#bt)").replace("url(#rs)", "url(#bs)") for s in red if 'stroke="#FFFFFF"' not in s]
BASE.write_text(head + "\n" + "\n".join(rest + recolored) + "\n</svg>\n", encoding="utf-8")
FILL.write_text(head + "\n" + "\n".join(red) + "\n</svg>\n", encoding="utf-8")
print(BASE.name, len(rest) + len(recolored), "도형 ·", FILL.name, len(red), "도형")
