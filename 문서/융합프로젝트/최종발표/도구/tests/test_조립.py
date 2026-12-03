import base64
import re
import shutil
import sys
from io import BytesIO
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 조립  # noqa: E402

폰트 = Path.home() / ".fonts" / "Pretendard-Regular.otf"
PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
글꼴_필요 = pytest.mark.skipif(not 폰트.exists(), reason="~/.fonts/Pretendard-Regular.otf 없음")


def 작업본(tmp_path):
    d = tmp_path / "작업본"
    d.mkdir()
    (d / "img.png").write_bytes(PNG_1x1)
    (d / "실콘솔 전면.png").write_bytes(PNG_1x1)
    shutil.copy(폰트, d / "Pretendard-Regular.otf")
    (d / "style.css").write_text(
        '@font-face{font-family:"Pretendard";src:url("Pretendard-Regular.otf")}'
        'body{font-family:"Pretendard";background:url(img.png)}', encoding="utf-8")
    (d / "app.js").write_text('document.body.dataset.ok = "1";', encoding="utf-8")
    (d / "index.html").write_text(
        '<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="style.css"></head>'
        '<body><p>안녕 발표</p><img src="img.png"><img src="실콘솔%20전면.png"><img src="실콘솔 전면.png">'
        '<script src="app.js"></script></body></html>', encoding="utf-8")
    return d / "index.html"


@글꼴_필요
def test_한_파일로_합친다(tmp_path):
    out = tmp_path / "발표.html"
    조립.조립(작업본(tmp_path), out)
    h = out.read_text(encoding="utf-8")
    assert 'href="style.css"' not in h and 'src="app.js"' not in h
    assert len(re.findall(r'src="data:image/png;base64,', h)) == 3
    assert "url(data:image/png;base64," in h
    assert "data:font/woff2;base64," in h and 'dataset.ok = "1"' in h


@글꼴_필요
def test_글꼴은_쓴_글자만_남긴다(tmp_path):
    from fontTools.ttLib import TTFont
    out = tmp_path / "발표.html"
    조립.조립(작업본(tmp_path), out)
    b64 = re.search(r"data:font/woff2;base64,([A-Za-z0-9+/=]+)", out.read_text(encoding="utf-8")).group(1)
    cmap = TTFont(BytesIO(base64.b64decode(b64))).getBestCmap()
    assert ord("안") in cmap and ord("발") in cmap and ord("A") in cmap
    assert ord("뷁") not in cmap


def test_바깥_주소면_멈춘다(tmp_path):
    d = tmp_path / "w"
    d.mkdir()
    (d / "index.html").write_text('<img src="https://example.com/a.png">', encoding="utf-8")
    with pytest.raises(조립.바깥주소):
        조립.조립(d / "index.html", tmp_path / "o.html")


def test_크기_경고():
    assert 조립.크기_경고(10_000_000) is None
    assert "초과" in 조립.크기_경고(60_000_000)


@글꼴_필요
def test_합친_파일은_인터넷_없이_열리고_글꼴이_적용된다(tmp_path):
    from playwright.sync_api import sync_playwright
    out = tmp_path / "발표.html"
    조립.조립(작업본(tmp_path), out)
    외부 = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.on("request", lambda r: None if r.url.startswith(("file:", "data:")) else 외부.append(r.url))
        pg.goto(out.as_uri())
        pg.evaluate("document.fonts.ready.then(() => 1)")
        loaded = pg.evaluate("[...document.fonts].some(f => f.family.replace(/\"/g, '') === 'Pretendard'"
                             " && f.status === 'loaded')")
        ok = pg.evaluate("document.body.dataset.ok")
        b.close()
    assert 외부 == [] and loaded and ok == "1"
