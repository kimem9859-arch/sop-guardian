"""작업본 → 발표.html 한 파일 — 설계서 §3-1.

쓰는 법: .venv/bin/python 도구/조립.py 작업본/index.html 발표.html
- <link rel="stylesheet" href> · <script src> 는 파일 안으로 넣는다.
- 사진·그림·영상(src · poster · SVG <image href>)과 CSS url(...) 은 data: 주소로 바꾼다.
- 글꼴(.otf · .ttf · .woff · .woff2)은 발표에 쓰인 글자만 남긴 woff2 로 줄여 넣는다.
- 바깥 인터넷 주소(http · https · //)를 만나면 멈춘다(설계서 §6 ③).
"""
from __future__ import annotations

import base64
import mimetypes
import re
import sys
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
        ".gif": "image/gif", ".svg": "image/svg+xml", ".mp4": "video/mp4", ".webm": "video/webm"}
글꼴_확장자 = {".otf", ".ttf", ".woff", ".woff2"}
크기_한도_MB = 50

LINK = re.compile(r"<link\b[^>]*\brel=[\"']stylesheet[\"'][^>]*\bhref=[\"']([^\"']+)[\"'][^>]*>", re.I)
SCRIPT = re.compile(r"<script\b[^>]*\bsrc=[\"']([^\"']+)[\"'][^>]*>\s*</script>", re.I)
STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.I | re.S)
ATTR = re.compile(r"\b(src|poster)=([\"'])([^\"']+)\2", re.I)
SVG_HREF = re.compile(r"(<(?:image|use)\b[^>]*?\s)((?:xlink:)?href)=([\"'])([^\"']+)\3", re.I)
STYLE_ATTR = re.compile(r"\bstyle=([\"'])(.*?)\1", re.I | re.S)
CSS_URL = re.compile(r"url\(\s*([\"']?)([^\"')]+)\1\s*\)")


class 바깥주소(ValueError):
    pass


def _건너뜀(u: str) -> bool:
    return u.startswith(("data:", "#", "blob:", "about:", "mailto:", "javascript:"))


def _바깥(u: str) -> bool:
    return re.match(r"^(https?:)?//", u, re.I) is not None


def 글자_모으기(texts) -> str:
    chars = set("".join(texts)) | {chr(c) for c in range(0x20, 0x7F)}
    return "".join(sorted(c for c in chars if c.isprintable()))


def 글꼴_줄이기(path, chars) -> bytes:
    from fontTools import subset
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    font = subset.load_font(str(path), opts)
    sub = subset.Subsetter(opts)
    sub.populate(text=chars)
    sub.subset(font)
    buf = BytesIO()
    subset.save_font(font, buf, opts)
    return buf.getvalue()


def 파일_주소(u: str, base: Path, chars: str) -> str:
    if _바깥(u):
        raise 바깥주소(u)
    p = (base / unquote(u.split("#")[0].split("?")[0])).resolve()
    if p.suffix.lower() in 글꼴_확장자:
        return "data:font/woff2;base64," + base64.b64encode(글꼴_줄이기(p, chars)).decode()
    mime = MIME.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def css_바꾸기(css: str, base: Path, chars: str) -> str:
    def rep(m):
        u = m.group(2).strip()
        return m.group(0) if _건너뜀(u) else f"url({파일_주소(u, base, chars)})"
    return CSS_URL.sub(rep, css)


def 조립(src, out) -> int:
    src, out = Path(src), Path(out)
    base = src.parent
    html = src.read_text(encoding="utf-8")
    refs = LINK.findall(html) + SCRIPT.findall(html)
    for u in refs:
        if _바깥(u):
            raise 바깥주소(u)
    chars = 글자_모으기([html] + [(base / unquote(u)).read_text(encoding="utf-8") for u in refs])

    def link_rep(m):
        p = (base / unquote(m.group(1))).resolve()
        return "<style>\n" + css_바꾸기(p.read_text(encoding="utf-8"), p.parent, chars) + "\n</style>"

    def script_rep(m):
        p = (base / unquote(m.group(1))).resolve()
        return "<script>\n" + p.read_text(encoding="utf-8").replace("</script", "<\\/script") + "\n</script>"

    def attr_rep(m):
        u = m.group(3)
        return m.group(0) if _건너뜀(u) else f"{m.group(1)}={m.group(2)}{파일_주소(u, base, chars)}{m.group(2)}"

    def svg_rep(m):
        u = m.group(4)
        return m.group(0) if _건너뜀(u) else f"{m.group(1)}{m.group(2)}={m.group(3)}{파일_주소(u, base, chars)}{m.group(3)}"

    html = LINK.sub(link_rep, html)
    html = SCRIPT.sub(script_rep, html)
    html = STYLE.sub(lambda m: m.group(1) + css_바꾸기(m.group(2), base, chars) + m.group(3), html)
    html = STYLE_ATTR.sub(lambda m: f"style={m.group(1)}{css_바꾸기(m.group(2), base, chars)}{m.group(1)}", html)
    html = ATTR.sub(attr_rep, html)
    html = SVG_HREF.sub(svg_rep, html)
    남음 = LINK.findall(html) + SCRIPT.findall(html)
    if 남음:
        raise RuntimeError(f"안 들어간 참조: {남음}")
    out.write_text(html, encoding="utf-8")
    return out.stat().st_size


def 크기_경고(n_bytes: int, 한도_MB: int = 크기_한도_MB):
    mb = n_bytes / 1e6
    return f"⚠️ 발표.html {mb:.1f}MB — {한도_MB}MB 초과 · 사진을 더 줄인다" if mb > 한도_MB else None


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("쓰는 법: 조립.py <작업본 index.html> <발표.html>")
    n = 조립(sys.argv[1], sys.argv[2])
    print(f"발표.html {n / 1e6:.1f}MB")
    경고 = 크기_경고(n)
    if 경고:
        print(경고)
