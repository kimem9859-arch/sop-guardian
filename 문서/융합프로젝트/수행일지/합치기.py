#!/usr/bin/env python3
"""출력/ 의 수행일지(hwp) 전부를 날짜순으로 한 파일에 — 파일마다 한 구역(쪽 설정 그대로).

rhwp 에 문서 합치기가 없어 HWPX 에서 합친다.
  ① 파일마다 rhwp export-hwpx
  ② 서식 목록(header)이 다른 묶음은 번호를 뒤로 밀어 첫 묶음 목록 끝에 붙인다
     (글꼴=언어별 · 테두리·번호매기기=1부터 · 글자·문단·탭·스타일=0부터)
  ③ 본문(section0)은 그 묶음의 밀린 번호로 고쳐 section{i}.xml 로 · 그림 id·표/그림 고유 번호는 겹치지 않게
  ④ rhwp convert 로 hwp
쓰는 법: python3 합치기.py <합본.hwp> [원본 폴더 — 기본 출력/]
"""
import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RHWP = str(Path.home() / ".local/bin/rhwp")
HERE = Path(__file__).resolve().parent
SRC = HERE / "출력"
LISTS = {  # 태그: (목록 태그, 1부터?)
    "borderFill": ("borderFills", True), "charPr": ("charProperties", False), "tabPr": ("tabProperties", False),
    "numbering": ("numberings", True), "paraPr": ("paraProperties", False), "style": ("styles", False),
}
ATTR = {"borderFillIDRef": "borderFill", "charPrIDRef": "charPr", "tabPrIDRef": "tabPr",
        "paraPrIDRef": "paraPr", "styleIDRef": "style", "nextStyleIDRef": "style", "outlineShapeIDRef": "numbering"}
LANGS = ["HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER"]


def rhwp(*a):
    r = subprocess.run([RHWP, *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"rhwp {a[:2]} 실패\n{r.stdout}{r.stderr}")
    return r.stdout


def ids(h, tag):
    return [int(x) for x in re.findall(rf'<hh:{tag} id="(\d+)"', h)]


def make_shift(base_h, h):
    """h 묶음의 번호를 base 뒤로 미는 함수와, base 에 붙일 h 의 항목들."""
    off = {t: len(ids(base_h, t)) for t in LISTS}
    rng = {t: (min(ids(h, t), default=0), max(ids(h, t), default=-1)) for t in LISTS}
    foff = {L: int(re.search(rf'<hh:fontface lang="{L}" fontCnt="(\d+)"', base_h).group(1)) for L in LANGS}

    def sh(t, v):
        v = int(v)
        lo, hi = rng[t]
        return v + off[t] if lo <= v <= hi else v  # 범위 밖(없음 표시 등)은 그대로

    def fix(xml):
        xml = re.sub(r'\b(\w+IDRef)="(\d+)"',
                     lambda m: f'{m[1]}="{sh(ATTR[m[1]], m[2])}"' if m[1] in ATTR else m[0], xml)
        xml = re.sub(r'<hh:heading type="(NUMBER)" idRef="(\d+)"',
                     lambda m: f'<hh:heading type="{m[1]}" idRef="{sh("numbering", m[2])}"', xml)
        xml = re.sub(r'<hh:fontRef ([^>]*)/>',
                     lambda m: "<hh:fontRef " + re.sub(r'(\w+)="(\d+)"', lambda a: f'{a[1]}="{int(a[2]) + foff[a[1].upper()]}"', m[1]) + "/>", xml)
        return xml
    return fix, off, foff


def merge_header(base_h, h, fix, off, foff):
    for L in LANGS:  # 글꼴
        fb = re.search(rf'(<hh:fontface lang="{L}" fontCnt=")(\d+)(">)(.*?)(</hh:fontface>)', h, re.S)
        add = re.sub(r'<hh:font id="(\d+)"', lambda m: f'<hh:font id="{int(m[1]) + foff[L]}"', fb[4])
        n = foff[L] + int(fb[2])
        base_h = re.sub(rf'(<hh:fontface lang="{L}" fontCnt=")\d+(">)(.*?)(</hh:fontface>)',
                        lambda m: f"{m[1]}{n}{m[2]}{m[3]}{add}{m[4]}", base_h, count=1, flags=re.S)
    for t, (lst, _) in LISTS.items():
        body = re.search(rf'<hh:{lst} itemCnt="\d+">(.*?)</hh:{lst}>', h, re.S)[1]
        body = re.sub(rf'<hh:{t} id="(\d+)"', lambda m: f'<hh:{t} id="{int(m[1]) + off[t]}"', fix(body))
        n = off[t] + len(re.findall(rf'<hh:{t} id=', body))
        base_h = re.sub(rf'(<hh:{lst} itemCnt=")\d+(">)(.*?)(</hh:{lst}>)',
                        lambda m: f"{m[1]}{n}{m[2]}{m[3]}{body}{m[4]}", base_h, count=1, flags=re.S)
    return base_h


def main(dst, src=SRC):
    files = sorted(p for p in Path(src).glob("2026.*_수행일지.hwp"))
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        docs = []
        for i, f in enumerate(files):
            hx = t / f"{i:02d}.hwpx"
            rhwp("export-hwpx", str(f), str(hx))
            docs.append(zipfile.ZipFile(hx))
        base = docs[0]
        base_h = base.read("Contents/header.xml").decode()
        fixes = {hashlib.md5(base.read("Contents/header.xml")).hexdigest(): (lambda x: x)}
        sections, bins = [], []  # bins: (새 id, 새 href, media-type, bytes)
        for i, z in enumerate(docs):
            hraw = z.read("Contents/header.xml")
            key = hashlib.md5(hraw).hexdigest()
            if key not in fixes:
                fix, off, foff = make_shift(base_h, hraw.decode())
                base_h = merge_header(base_h, hraw.decode(), fix, off, foff)
                fixes[key] = fix
            sec = fixes[key](z.read("Contents/section0.xml").decode())
            hpf = z.read("Contents/content.hpf").decode()
            ren = {}
            for it in re.findall(r'<opf:item [^>]*?/>', hpf):
                iid, href = re.search(r'id="([^"]+)"', it)[1], re.search(r'href="([^"]+)"', it)[1]
                if href.startswith("BinData/"):
                    nid = f"image{len(bins) + 1}"
                    ext = href.rsplit(".", 1)[1]
                    mt = re.search(r'media-type="([^"]+)"', it)[1]
                    bins.append((nid, f"BinData/{nid}.{ext}", mt, z.read(href)))
                    ren[iid] = nid
            sec = re.sub(r'binaryItemIDRef="([^"]+)"', lambda m: f'binaryItemIDRef="{ren.get(m[1], m[1])}"', sec)
            # 표·그림 고유 번호 겹침 방지(0 은 그대로)
            sec = re.sub(r'(<hp:(?:tbl|pic|rect|line|container|ole|equation) id=")(\d+)"',
                         lambda m: f'{m[1]}{int(m[2]) + i * 1000000 if int(m[2]) else 0}"', sec)
            sec = re.sub(r'\binstid="(\d+)"', lambda m: f'instid="{int(m[1]) + i * 1000000}"', sec)
            sections.append(sec)
        base_h = re.sub(r'secCnt="\d+"', f'secCnt="{len(sections)}"', base_h, count=1)
        hpf = base.read("Contents/content.hpf").decode()
        man = ['<opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>']
        man += [f'<opf:item id="section{i}" href="Contents/section{i}.xml" media-type="application/xml"/>' for i in range(len(sections))]
        man += ['<opf:item id="settings" href="settings.xml" media-type="application/xml"/>']
        man += [f'<opf:item id="{nid}" href="{href}" media-type="{mt}" isEmbeded="1"/>' for nid, href, mt, _ in bins]
        spine = '<opf:spine><opf:itemref idref="header" linear="yes"/>' + "".join(
            f'<opf:itemref idref="section{i}" linear="yes"/>' for i in range(len(sections))) + "</opf:spine>"
        hpf = re.sub(r"<opf:manifest>.*?</opf:manifest>", "<opf:manifest>" + "".join(man) + "</opf:manifest>", hpf, flags=re.S)
        hpf = re.sub(r"<opf:spine>.*?</opf:spine>", spine, hpf, flags=re.S)
        out = t / "merged.hwpx"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in base.infolist():
                n = info.filename
                if n.startswith("BinData/") or re.match(r"Contents/section\d+\.xml", n):
                    continue
                data = (base_h.encode() if n == "Contents/header.xml" else
                        hpf.encode() if n == "Contents/content.hpf" else base.read(n))
                zo.writestr(info, data)
                if n == "Contents/header.xml":
                    for i, s in enumerate(sections):
                        zo.writestr(f"Contents/section{i}.xml", s.encode())
            for _, href, _, data in bins:
                zo.writestr(href, data)
        hwpx_dst = Path(dst).with_suffix(".hwpx")
        hwpx_dst.write_bytes(out.read_bytes())
        rhwp("convert", str(out), dst)
    print(f"{len(files)}개 → {dst} ({Path(dst).stat().st_size // 1024} KB) · HWPX 사본 {hwpx_dst.name}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
