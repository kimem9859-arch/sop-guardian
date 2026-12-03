"""최종 발표 자동 검사 — 설계서 §6 ①~⑥.

쓰는 법:
  .venv/bin/python 도구/검사.py <발표 HTML> [--원고 원고.md] [--캡처 검수/캡처] [--모아보기 검수/모아보기.png]
종료 코드 0 = 전부 통과 · 1 = 하나라도 실패.

HTML 은 틀/동작.js 의 약속을 따른다 — `.stage`(기본 1920×1080 · `--무대`) · `section.slide[data-id]` ·
`window.deck.count()/go(i)` · 주소 끝에 `?static=1` 이면 애니메이션 없음.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

하한 = {"본문": 28, "주석": 20, "출처": 16}   # 설계서 §4 나 — 관문 ① 에서만 바꾼다
시간_범위 = (8 * 60, 10 * 60)                   # 설계서 §11 — 부록 제외 · 최대 10분(모의 발표 뒤 사용자 2026-10-07)
허용_스킴 = ("file:", "data:", "blob:", "about:")
출처_표시 = re.compile(r"\[(통합|저널|설계|계획|지정|일반)[^\]]*\]")
필드 = re.compile(r"^- (구분|시간|화면|출처|대본):\s*(.*)$")

측정_JS = r"""
([limits, W]) => {
  const stage = document.querySelector('.stage');
  const S = stage.getBoundingClientRect();
  const scale = S.width / W;
  const slide = document.querySelector('.slide.active');
  const out = {overflow: [], small: []};
  const name = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '');
  const skip = el => el.closest('[data-allow-overflow], .deco');   // 넘침 검사 제외 = 의도한 잘라내기·장식
  const skipText = el => el.closest('.deco');                      // 글자 크기 검사 제외 = 장식만
  for (const el of slide.querySelectorAll('*')) {
    if (skip(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.left < S.left - 1 || r.top < S.top - 1 || r.right > S.right + 1 || r.bottom > S.bottom + 1)
      out.overflow.push(name(el) + ' 무대 밖');
    if (/(hidden|auto|scroll|clip)/.test(cs.overflowX + cs.overflowY) &&
        (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1))
      out.overflow.push(name(el) + ' 상자 넘침');
  }
  // 본문 칸 밖 — 가운데 맞춘 본문이 칸보다 길면 위로 넘쳐 제목을 덮는다(무대 안 · 잘리지 않는 상자라 위 검사로는 못 잡음)
  for (const body of slide.querySelectorAll('.slide-body')) {
    const B = body.getBoundingClientRect();
    const 밖 = el => {
      if (skip(el)) return;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') return;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && (r.top < B.top - 1 || r.bottom > B.bottom + 1)) {
        out.overflow.push(name(el) + ' 본문 칸 밖');
        return;
      }
      for (const c of el.children) 밖(c);
    };
    for (const c of body.children) 밖(c);
  }
  const walker = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode.textContent.trim();
    const el = walker.currentNode.parentElement;
    if (!t || !el || seen.has(el) || skipText(el)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    let px = parseFloat(cs.fontSize);
    if (el instanceof SVGElement && el.getScreenCTM()) px = px * el.getScreenCTM().a / scale;
    const kind = el.closest('.cite') ? '출처' : el.closest('.note, table, figure, svg, .chart') ? '주석' : '본문';
    if (px + 0.01 < limits[kind])
      out.small.push(`${name(el)} ${px.toFixed(1)}px < ${kind} ${limits[kind]}px 「${t.slice(0, 20)}」`);
  }
  return out;
}
"""


def 원고_읽기(path) -> list[dict]:
    장들, 장, 칸 = [], None, None
    for 줄 in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (S\d+) · (.+?)\s*$", 줄)
        if m:
            장 = {"id": m[1], "제목": m[2], "구분": None, "시간초": None, "화면": []}
            장들.append(장)
            칸 = None
            continue
        if 장 is None:
            continue
        m = 필드.match(줄)
        if m:
            칸, 값 = m[1], m[2].strip()
            if 칸 == "구분":
                장["구분"] = 값
            elif 칸 == "시간":
                t = re.fullmatch(r"(\d+):([0-5]\d)", 값)
                장["시간초"] = int(t[1]) * 60 + int(t[2]) if t else None
            elif 칸 == "화면" and 값:
                장["화면"].append(값)
            continue
        if 칸 == "화면" and 줄.startswith("  ") and 줄.strip():
            장["화면"].append(줄.strip())
    return 장들


def 출처_누락(장들) -> list[str]:
    return [f"{장['id']}: {구절}" for 장 in 장들 for 구절 in 장["화면"]
            if re.search(r"\d", 구절) and not 출처_표시.search(구절)]


def 시간_합계(장들) -> tuple[int, list[str]]:
    빠짐 = [장["id"] for 장 in 장들 if 장["시간초"] is None]
    합계 = sum(장["시간초"] or 0 for 장 in 장들 if 장["구분"] != "부록")
    return 합계, 빠짐


def 원고_대조(장들, ids, 제목들) -> list[str]:
    다듬기 = lambda x: re.sub(r"\s+", " ", x or "").strip()  # noqa: E731
    ids = list(ids)
    문제 = []
    원고_ids = [장["id"] for 장 in 장들]
    if 원고_ids != ids:
        문제.append(f"순서·번호 다름 — 원고 {원고_ids} / HTML {ids}")
    for 장 in 장들:
        if 장["id"] not in ids or 장["구분"] not in ("본문", "간지", "부록"):
            continue
        html_제목 = 다듬기(제목들[ids.index(장["id"])])
        if html_제목 != 다듬기(장["제목"]):
            문제.append(f"{장['id']}: 제목 다름 — 원고 「{장['제목']}」 / HTML 「{html_제목}」")
    return 문제


def 무대_읽기(s: str) -> tuple[int, int]:
    from pptx_만들기 import 무대_읽기 as 읽기
    return 읽기(s)


def 하한_읽기(s: str) -> dict:
    """'22,18,16' → 본문 · 주석 · 출처 하한(px)."""
    본문, 주석, 출처 = (int(x) for x in s.split(","))
    return {"본문": 본문, "주석": 주석, "출처": 출처}


def 브라우저_검사(html, 캡처=None, 무대=(1920, 1080), 하한=하한) -> dict:
    from playwright.sync_api import sync_playwright
    외부, 넘침, 작은글자 = [], [], []
    with sync_playwright() as p:
        브라우저 = p.chromium.launch()
        pg = 브라우저.new_page(viewport={"width": 무대[0], "height": 무대[1]})
        pg.on("request", lambda r: None if r.url.startswith(허용_스킴) else 외부.append(r.url))
        pg.route(re.compile(r"^(https?|wss?|ftp):"), lambda route: route.abort())
        pg.goto(Path(html).resolve().as_uri() + "?static=1")
        pg.wait_for_function("window.deck !== undefined")
        pg.evaluate("document.fonts.ready.then(() => 1)")
        ids = pg.evaluate("[...document.querySelectorAll('.slide')].map(s => s.dataset.id || null)")
        제목들 = pg.evaluate("[...document.querySelectorAll('.slide')].map(s => {"
                          " const t = s.querySelector('.slide-title, .cover-title'); return t ? t.innerText : null; })")
        for i in range(pg.evaluate("deck.count()")):
            pg.evaluate(f"deck.go({i})")
            r = pg.evaluate(측정_JS, [하한, 무대[0]])
            sid = ids[i] or f"#{i + 1}"
            넘침 += [f"{sid}: {x}" for x in r["overflow"]]
            작은글자 += [f"{sid}: {x}" for x in r["small"]]
            if 캡처:
                Path(캡처).mkdir(parents=True, exist_ok=True)
                pg.screenshot(path=str(Path(캡처) / f"{i + 1:02d}_{sid}.png"))
        브라우저.close()
    return {"ids": ids, "제목들": 제목들, "넘침": 넘침, "작은글자": 작은글자, "외부요청": 외부}


def 모아보기(캡처, 출력, 열=4) -> Path:
    from PIL import Image, ImageDraw
    파일들 = sorted(Path(캡처).glob("*.png"))
    if not 파일들:
        raise FileNotFoundError(f"캡처가 없다: {캡처}")
    W, H, 띠 = 480, 270, 24
    행 = (len(파일들) + 열 - 1) // 열
    판 = Image.new("RGB", (열 * W, 행 * (H + 띠)), "white")
    그림 = ImageDraw.Draw(판)
    for k, f in enumerate(파일들):
        x, y = (k % 열) * W, (k // 열) * (H + 띠)
        판.paste(Image.open(f).convert("RGB").resize((W, H)), (x, y + 띠))
        그림.text((x + 6, y + 5), f.stem, fill="black")
    Path(출력).parent.mkdir(parents=True, exist_ok=True)
    판.save(출력)
    return Path(출력)


def 분초(초: int) -> str:
    return f"{초 // 60}:{초 % 60:02d}"


def 시간_읽기(글: str) -> tuple[int, int]:
    """「4:00-5:00」 → (240, 300)."""
    def 초(x):
        m, s = x.strip().split(":")
        return int(m) * 60 + int(s)
    앞, 뒤 = 글.split("-")
    return 초(앞), 초(뒤)


def 검사(html, 원고=None, 캡처=None, 모아=None, 시간=시간_범위, 무대=(1920, 1080), 하한=하한) -> dict:
    """시간=None 이면 ⑥ 발표 시간을 보지 않는다(읽는 문서 — 장려상 제작설계서)."""
    b = 브라우저_검사(html, 캡처, 무대=무대, 하한=하한)
    항목 = {"①넘침": b["넘침"], "②글자크기": b["작은글자"], "③외부요청": b["외부요청"]}
    정보 = {"슬라이드 수": len(b["ids"])}
    if 원고:
        장들 = 원고_읽기(원고)
        항목["④원고대조"] = 원고_대조(장들, b["ids"], b["제목들"])
        항목["⑤출처누락"] = 출처_누락(장들)
        if 시간 is not None:
            합계, 빠짐 = 시간_합계(장들)
            문제 = [f"시간 빠짐: {x}" for x in 빠짐]
            if not 시간[0] <= 합계 <= 시간[1]:
                문제.append(f"합계 {분초(합계)} — {분초(시간[0])}~{분초(시간[1])} 밖(부록 제외)")
            항목["⑥시간"] = 문제
            정보["발표 시간"] = f"{합계 // 60}:{합계 % 60:02d}"
    if 캡처 and 모아:
        정보["모아보기"] = str(모아보기(캡처, 모아))
    return {"통과": all(not v for v in 항목.values()), "항목": 항목, "정보": 정보}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="최종 발표 자동 검사(설계서 §6)")
    ap.add_argument("html")
    ap.add_argument("--원고")
    ap.add_argument("--캡처")
    ap.add_argument("--모아보기")
    ap.add_argument("--시간", type=lambda x: None if x == "없음" else 시간_읽기(x), default=시간_범위,
                    help="발표 시간 범위 M:SS-M:SS(기본 8:00-10:00 · 본선 4:00-5:00 · 「없음」 = 보지 않음)")
    ap.add_argument("--무대", type=무대_읽기, default=(1920, 1080), help="무대 크기 WxH(제작설계서 1440x1080)")
    ap.add_argument("--하한", type=하한_읽기, default=하한, help="글자 크기 하한 본문,주석,출처(px)")
    a = ap.parse_args(argv)
    r = 검사(a.html, a.원고, a.캡처, a.모아보기, a.시간, a.무대, a.하한)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["통과"] else 1


if __name__ == "__main__":
    sys.exit(main())
