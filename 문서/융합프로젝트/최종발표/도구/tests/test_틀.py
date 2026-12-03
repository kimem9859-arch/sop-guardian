import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
견본 = ROOT / "틀" / "부품견본.html"
sys.path.insert(0, str(ROOT / "도구"))
import 검사  # noqa: E402


@pytest.fixture
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(견본.as_uri() + "?static=1")
        pg.wait_for_function("window.deck !== undefined")
        yield pg
        b.close()


def test_키보드로_넘긴다(page):
    n = page.evaluate("deck.count()")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("deck.index()") == 1
    page.keyboard.press("End")
    assert page.evaluate("deck.index()") == n - 1
    page.keyboard.press("Home")
    assert page.evaluate("deck.index()") == 0


def test_쪽_번호를_채운다(page):
    nums = page.evaluate("[...document.querySelectorAll('.slide:not([data-nonum])')]"
                         ".map(s => { const e = s.querySelector('.page-num'); return e ? e.textContent : null; })")
    k = len(nums)
    있는 = [(i, x) for i, x in enumerate(nums) if x is not None]
    assert 있는, "page-num 이 하나도 없다"
    assert all(x == f"{i + 1:02d} / {k:02d}" for i, x in 있는)


def test_정적_모드는_애니메이션이_없다(page):
    for i in range(page.evaluate("deck.count()")):
        page.evaluate(f"deck.go({i})")
        names = page.evaluate("[...document.querySelectorAll('.slide.active, .slide.active *')]"
                              ".map(e => getComputedStyle(e).animationName)")
        assert all(n == "none" for n in names)


def test_창_크기가_바뀌면_무대를_다시_맞춘다(page):
    for w, h in [(1366, 768), (2560, 1440), (1280, 1024), (1920, 1200)]:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_function(f"Math.abs(document.querySelector('.stage').getBoundingClientRect().width"
                               f" - Math.min({w} / 1920, {h} / 1080) * 1920) < 1")
        x, y, bw, bh = page.evaluate("(() => { const b = document.querySelector('.stage').getBoundingClientRect();"
                                     " return [b.left, b.top, b.width, b.height]; })()")
        assert x >= -0.5 and y >= -0.5 and x + bw <= w + 0.5 and y + bh <= h + 0.5
        assert abs(bw / bh - 16 / 9) < 0.01
        assert abs(max(bw / w, bh / h) - 1) < 0.01


def test_사진_확대는_넘기지_않는다(page):
    i = page.evaluate("[...document.querySelectorAll('.slide')].findIndex(s => s.querySelector('.photo-card[data-zoom]'))")
    assert i >= 0
    page.evaluate(f"deck.go({i})")
    page.click(".slide.active .photo-card[data-zoom]")
    assert page.evaluate("deck.index()") == i
    assert page.evaluate("!!document.querySelector('.photo-card.zoomed')")
    page.keyboard.press("Escape")
    assert page.evaluate("deck.index()") == i
    assert not page.evaluate("!!document.querySelector('.photo-card.zoomed')")


def test_견본은_자동_검사를_통과한다():
    r = 검사.브라우저_검사(견본)
    assert r["넘침"] == [], r["넘침"]
    assert r["작은글자"] == [], r["작은글자"]
    assert r["외부요청"] == [], r["외부요청"]


def _사진장(page):
    i = page.evaluate("[...document.querySelectorAll('.slide')].findIndex(s => s.querySelector('.photo-card[data-zoom]'))")
    page.evaluate(f"deck.go({i})")
    return i


def _확대된_설명(page):
    return page.evaluate("(() => { const z = document.querySelector('.photo-card.zoomed'); return z ? z.querySelector('.photo-caption').textContent : null; })()")


def test_스페이스로_사진을_차례로_확대하고_복구한다(page):
    i = _사진장(page)
    설명 = page.evaluate("[...document.querySelectorAll('.slide.active .photo-card .photo-caption')].map(e => e.textContent)")
    assert len(설명) == 2
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) == 설명[0]
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) is None
    page.keyboard.press("ArrowRight")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) == 설명[1]
    page.keyboard.press("PageDown")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) is None
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i + 1 and _확대된_설명(page) is None


def test_이전_키는_사진_단계를_되돌린다(page):
    i = _사진장(page)
    page.keyboard.press("Space")
    assert _확대된_설명(page) is not None
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) is None
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("deck.index()") == i - 1


def test_뒤로_들어온_사진장은_끝_상태에서_시작한다(page):
    i = _사진장(page)
    page.evaluate(f"deck.go({i + 1})")
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) is None
    page.keyboard.press("ArrowLeft")                      # 마지막 단계(둘째 사진 복구)를 되돌림 = 둘째 사진 확대
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) is not None


def test_esc_로_닫으면_다음_키는_다음_사진으로(page):
    i = _사진장(page)
    설명 = page.evaluate("[...document.querySelectorAll('.slide.active .photo-card .photo-caption')].map(e => e.textContent)")
    page.keyboard.press("Space")
    page.keyboard.press("Escape")
    assert _확대된_설명(page) is None
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i and _확대된_설명(page) == 설명[1]


def _큰_사진장(page):
    i = page.evaluate("[...document.querySelectorAll('.slide')].findIndex(s =>"
                      " s.querySelector('.photo-card:not([data-zoom])') && !s.querySelector('.photo-card[data-zoom]'))")
    assert i >= 0
    page.evaluate(f"deck.go({i})")
    return i


def test_큰_사진은_확대_단계_없이_넘긴다(page):
    i = _큰_사진장(page)
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i + 1
    assert not page.evaluate("!!document.querySelector('.photo-card.zoomed')")


def test_큰_사진은_눌러도_확대하지_않는다(page):
    _큰_사진장(page)
    page.click(".slide.active .photo-card")
    assert not page.evaluate("!!document.querySelector('.photo-card.zoomed')")


def test_섞인_장은_격자_사진만_단계가_된다(page):
    i = page.evaluate("[...document.querySelectorAll('.slide')].findIndex(s =>"
                      " s.querySelector('.photo-card[data-zoom]') && s.querySelector('.photo-card:not([data-zoom])'))")
    assert i >= 0
    page.evaluate(f"deck.go({i})")
    n = page.evaluate("document.querySelectorAll('.slide.active .photo-card[data-zoom]').length")
    for _ in range(2 * n):
        page.keyboard.press("Space")
        assert page.evaluate("deck.index()") == i
    page.keyboard.press("Space")
    assert page.evaluate("deck.index()") == i + 1
