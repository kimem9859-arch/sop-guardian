"""개발보고서 도식(그림 1~6)을 제작설계서용으로 크기만 줄인다 — 같은 그림(설계서 D12) · 글자 · 배치는 그대로.

쓰는 법(hanium-장려상/ 에서): .venv/bin/python 제작설계서/도구/그림_줄이기.py
원본 = 개발보고서/그림/도식/그림N_*.png → 제작설계서/그림/재사용/그림N_*.jpg(긴 변 1800px · 품질 90 · git 밖)
원본이 바뀌면(개발보고서 쪽에서 고치면) 다시 돌린다 — 원본보다 오래된 사본만 다시 만든다.
"""
from pathlib import Path

from PIL import Image

H = Path(__file__).resolve().parents[2]
원본 = H / "개발보고서" / "그림" / "도식"
사본 = H / "제작설계서" / "그림" / "재사용"
사본.mkdir(parents=True, exist_ok=True)
for p in sorted(원본.glob("그림*.png")):
    q = 사본 / (p.stem + ".jpg")
    if q.exists() and q.stat().st_mtime >= p.stat().st_mtime:
        continue
    im = Image.open(p).convert("RGB")
    im.thumbnail((1800, 1800), Image.LANCZOS)
    im.save(q, quality=90, optimize=True)
    print(f"{p.name} → {q.name} {im.size} {q.stat().st_size // 1024}KB")
