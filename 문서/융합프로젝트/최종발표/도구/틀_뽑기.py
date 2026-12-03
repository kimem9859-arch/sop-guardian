"""5월 연습 중간발표 HTML 에서 포맷만 뽑는다(설계서 §3-1 `틀/`). 한 번 쓰는 도구 — 기록으로 남긴다.

쓰는 법: .venv/bin/python 도구/틀_뽑기.py 참고/5월-최종.html
만드는 것: 참고/5월.css(전체 CSS) · 틀/포맷.css(바탕 + 포맷 절 · vw→px) · 틀/인트로.js · 참고/5월-부품.html
🔴 틀/포맷.css 가 이미 있으면 멈춘다 — 그 뒤로는 포맷.css 를 손으로 고치므로 다시 돌리면 고친 것이 날아간다.
"""
import re
import sys
from pathlib import Path

포맷_절 = ["[통일 진입 애니메이션]", "[추가 시각 효과]", "발표 준비 (인트로) 슬라이드", "Flip 카드 컨테이너",
          "뒷면 카드 (프로젝트명) 전용", "표지", "공통", "목차", "22번 슬라이드: 2x2 사진 카드 그리드",
          "[22번 슬라이드] 사진 클릭 확대(라이트박스)", "Q&A", "부록"]
# body 에 붙는 요소 — 창 기준 단위 그대로(확대 사진은 body 로 옮겨지고, 진행 막대·도움말은 무대 밖에 있다)
창_단위_유지 = re.compile(r"zoomed|photo-zoom-backdrop|(?<![\w-])\.progress(?![\w-])|(?<![\w-])\.nav-hint(?![\w-])")

바탕 = """/* 포맷.css — 5월 연습 중간발표 HTML 의 포맷(설계서 §1).
   「바탕」은 새로 쓴 것 · 그 아래는 5월 절을 그대로 옮기고 vw→px(1920 무대 기준 1vw=19.2px · 1vh=10.8px)만 바꾼 것. */
@font-face { font-family: "Pretendard"; font-weight: 400; src: url("../자산/글꼴/Pretendard-Regular.woff2") format("woff2"); }
@font-face { font-family: "Pretendard"; font-weight: 500; src: url("../자산/글꼴/Pretendard-Medium.woff2") format("woff2"); }
@font-face { font-family: "Pretendard"; font-weight: 600; src: url("../자산/글꼴/Pretendard-SemiBold.woff2") format("woff2"); }
@font-face { font-family: "Pretendard"; font-weight: 700; src: url("../자산/글꼴/Pretendard-Bold.woff2") format("woff2"); }
@font-face { font-family: "Pretendard"; font-weight: 800; src: url("../자산/글꼴/Pretendard-ExtraBold.woff2") format("woff2"); }
@font-face { font-family: "Pretendard"; font-weight: 900; src: url("../자산/글꼴/Pretendard-Black.woff2") format("woff2"); }
* { margin: 0; padding: 0; box-sizing: border-box; }
:root {
  --red: #D63027; --red-dark: #B8241C; --orange: #E85D2F; --orange-light: #F4A261;
  --cream: #FDF4ED; --cream-deep: #FBE8D8; --ink: #2B2B2B; --gray: #6B6B6B; --gray-light: #D8D2CC; --white: #FFFFFF;
  /* 글자 단계 — 설계서 §4 나 하한(본문 28 · 주석 20 · 출처 16)에 맞춰 5월 단계를 올림 · 관문 ① 에서 조정 */
  --fs-display: 72px; --fs-title: 52px; --fs-h3: 36px; --fs-h4: 30px; --fs-body: 28px;
  --fs-note: 20px; --fs-mini: 20px; --fs-cite: 16px;
  /* 간격 — 5월 값(vw)을 1920 무대 px 로 */
  --p-xs: 9.6px; --p-sm: 19.2px; --p-md: 28.8px; --p-lg: 38.4px;
  --p-xs-asy: 9.6px 11.52px; --p-sm-asy: 19.2px 23.04px; --p-md-asy: 24px 28.8px; --p-lg-asy: 31.68px 38.4px;
  --gap-xs: 7.68px; --gap-sm: 15.36px; --gap-md: 23.04px; --gap-lg: 28.8px; --gap-xl: 38.4px;
  --r-sm: 4px; --r-md: 8px; --r-lg: 12px; --r-full: 50%;
  --shadow-card: 0 2px 12px rgba(214,48,39,0.08); --shadow-slide: 0 20px 60px rgba(0,0,0,0.4);
  --grad-bar: linear-gradient(180deg, var(--orange), var(--red));
  --grad-bar-h: linear-gradient(90deg, var(--orange), var(--red));
  --grad-accent: linear-gradient(90deg, var(--orange), transparent);
  --grad-placeholder: linear-gradient(135deg, var(--cream-deep), #f5dcc5);
}
html, body { width: 100%; height: 100%; overflow: hidden; font-family: "Pretendard", sans-serif; background: #1a1a1a; color: var(--ink); }
.stage { position: absolute; left: 50%; top: 50%; width: 1920px; height: 1080px; transform: translate(-50%, -50%); transform-origin: center center; }
.slide { position: absolute; inset: 0; background: var(--cream); display: none; overflow: hidden; box-shadow: var(--shadow-slide); font-size: var(--fs-body); line-height: 1.5; }
.slide.active { display: block; }
.slide.cover { display: none; }
.slide.cover.active { display: flex; }
.note { font-size: var(--fs-note); }
.cite { font-size: var(--fs-cite); color: var(--gray); }
/* 정적 모드(?static=1) — 검사·캡처 때 애니메이션 없이 최종 모습 */
html.static *, html.static *::before, html.static *::after { animation: none !important; transition: none !important; }
"""


def 절_나누기(css):
    marks = [(m.start(), re.sub(r"[=\s]+", " ", m.group(1)).strip())
             for m in re.finditer(r"/\*\s*=+\s*\n?\s*([^*]*?)\s*(?:=+\s*)?\*/", css)]
    절 = [("시작부", css[:marks[0][0]])]
    for i, (pos, t) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(css)
        절.append((t, css[pos:end]))
    return 절


def vw_px(css):
    def 블록(m):
        sel, body = m.group(1), m.group(2)
        if 창_단위_유지.search(sel):
            return m.group(0)
        body = re.sub(r"(-?\d*\.?\d+)vw", lambda k: f"{round(float(k[1]) * 19.2, 2):g}px", body)
        body = re.sub(r"(-?\d*\.?\d+)vh", lambda k: f"{round(float(k[1]) * 10.8, 2):g}px", body)
        return sel + "{" + body + "}"
    return re.sub(r"([^{}]+)\{([^{}]*)\}", 블록, css)


def main(src):
    if Path("틀/포맷.css").exists():
        sys.exit("틀/포맷.css 가 이미 있다 — 손으로 고친 것을 덮어쓰지 않도록 멈춘다")
    s = Path(src).read_text(encoding="utf-8")
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", s, re.S))
    Path("참고/5월.css").write_text(css, encoding="utf-8")
    고른 = [(t, c) for t, c in 절_나누기(css) if any(t.startswith(k) for k in 포맷_절)]
    assert len(고른) == len(포맷_절), [t[:20] for t, _ in 고른]
    뽑음 = "\n".join(f"/* ── 5월 절: {t[:40]} ── */\n{c}" for t, c in 고른)
    뽑음 = vw_px(뽑음).replace("impl-photo", "photo")
    Path("틀/포맷.css").write_text(바탕 + "\n" + 뽑음, encoding="utf-8")
    js = re.findall(r"<script[^>]*>(.*?)</script>", s, re.S)
    assert "인트로 물리 시뮬레이션" in js[0]
    가드 = ("(function() {\n    if (new URLSearchParams(location.search).has('static')) return;"
          "  // 검사·캡처 때는 돌리지 않는다")
    인트로 = js[0].replace("(function() {", 가드, 1)
    assert "has('static')" in 인트로
    Path("틀/인트로.js").write_text(
        "/* 인트로.js — 5월 연습 중간발표 HTML 의 인트로 물리 시뮬레이션(정적 모드 가드만 추가) */\n" + 인트로,
        encoding="utf-8")
    secs = re.findall(r"<section\b[^>]*>.*?</section>", s, re.S)
    Path("참고/5월-부품.html").write_text(
        "\n\n<!-- ─── -->\n\n".join([secs[0], secs[1], secs[2], secs[28]]), encoding="utf-8")  # 인트로·표지·목차·Q&A
    print("ok", len(고른), "절")


if __name__ == "__main__":
    main(sys.argv[1])
