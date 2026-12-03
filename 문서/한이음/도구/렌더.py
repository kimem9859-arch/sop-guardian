"""docx · pptx → PDF(Word · PowerPoint = 제출용 · LibreOffice = 빠른 확인) · 쪽 그림 · 모아보기.

사용: .venv/bin/python 도구/렌더.py <docx|pptx> [--엔진 word|powerpoint|libre] [--쪽그림 <폴더>]
- 엔진을 안 주면 확장자로 고른다(.pptx = powerpoint · 그 밖 = word).
- powerpoint = Windows PowerPoint 를 PowerShell 로 열어 PDF 저장(장려상 제작설계서).
- word = Windows Word 를 PowerShell 로 열어 PDF 저장. 쪽 나눔이 제출본과 같다(1차 docx → 34쪽 · 2026-10-16).
- libre = LibreOffice. 쪽 나눔이 다를 수 있어 쪽수 판정에 쓰지 않는다(1차 docx → 31쪽).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import uuid
from pathlib import Path

from PIL import Image

PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
윈임시 = Path("/mnt/c/Users/kimem/AppData/Local/Temp/장려상")
윈경로 = "C:\\Users\\kimem\\AppData\\Local\\Temp\\장려상\\"


def 출력_읽기(b: bytes) -> str:
    """PowerShell 출력 — UTF-8 이 아니면 한국어 Windows 코드페이지(CP949)로 읽는다."""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp949", "replace")


def word_pdf(docx: Path, pdf: Path) -> int:
    윈임시.mkdir(parents=True, exist_ok=True)
    k = uuid.uuid4().hex[:8]
    src, out = 윈임시 / f"{k}.docx", 윈임시 / f"{k}.pdf"
    shutil.copyfile(docx, src)
    cmd = ("$w=New-Object -ComObject Word.Application; $w.Visible=$false; "
           f"try {{ $d=$w.Documents.Open('{윈경로}{src.name}', $false, $true); $d.SaveAs2('{윈경로}{out.name}', 17); "
           "$n=$d.ComputeStatistics(2); $d.Close($false); 'pages ' + $n } finally { $w.Quit() }")
    try:
        r = subprocess.run([PS, "-NoProfile", "-Command", cmd], capture_output=True, timeout=300)
        출력 = 출력_읽기(r.stdout)
        if not out.exists():
            raise SystemExit("🔴 Word PDF 실패 — " + (출력 + 출력_읽기(r.stderr))[-400:])
        pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out, pdf)
        return int(출력.strip().split()[-1])
    finally:
        src.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def 엔진_고르기(파일: Path, 엔진: str | None) -> str:
    if 엔진:
        return 엔진
    return "powerpoint" if 파일.suffix.lower() == ".pptx" else "word"


def powerpoint_pdf(pptx: Path, pdf: Path) -> int:
    """PowerPoint 로 PDF 저장 → 장 수. 글꼴은 PowerPoint 가 PDF 에 넣는다(제출 전 pdffonts 로 확인)."""
    윈임시.mkdir(parents=True, exist_ok=True)
    k = uuid.uuid4().hex[:8]
    src, out = 윈임시 / f"{k}.pptx", 윈임시 / f"{k}.pdf"
    shutil.copyfile(pptx, src)
    cmd = ("$p=New-Object -ComObject PowerPoint.Application; "
           f"try {{ $d=$p.Presentations.Open('{윈경로}{src.name}', -1, 0, 0); $n=$d.Slides.Count; "
           f"$d.SaveAs('{윈경로}{out.name}', 32); $d.Close(); 'slides ' + $n }} finally {{ $p.Quit() }}")
    try:
        r = subprocess.run([PS, "-NoProfile", "-Command", cmd], capture_output=True, timeout=600)
        출력 = 출력_읽기(r.stdout)
        if not out.exists():
            raise SystemExit("🔴 PowerPoint PDF 실패 — " + (출력 + 출력_읽기(r.stderr))[-400:])
        pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out, pdf)
        return int(출력.strip().split()[-1])
    finally:
        src.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def libre_pdf(docx: Path, pdf: Path) -> None:
    pdf.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(pdf.parent), str(docx)],
                   check=True, capture_output=True, timeout=300)
    (pdf.parent / (docx.stem + ".pdf")).replace(pdf)


def 쪽그림(pdf: Path, 폴더: Path, dpi: int = 50) -> list[Path]:
    폴더.mkdir(parents=True, exist_ok=True)
    for f in 폴더.glob("쪽-*.png"):
        f.unlink()
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), str(폴더 / "쪽")], check=True)
    return sorted(폴더.glob("쪽-*.png"))


def 모아보기(그림들: list[Path], 출력: Path, 열: int = 6, 폭: int = 300) -> Path:
    작은 = []
    for g in 그림들:
        im = Image.open(g).convert("RGB")
        im.thumbnail((폭, 폭 * 2))
        작은.append(im)
    h = max(i.height for i in 작은)
    행 = (len(작은) + 열 - 1) // 열
    판 = Image.new("RGB", (열 * (폭 + 10), 행 * (h + 10)), "white")
    for k, im in enumerate(작은):
        판.paste(im, ((k % 열) * (폭 + 10), (k // 열) * (h + 10)))
    판.save(출력)
    return 출력


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("docx", type=Path)
    a.add_argument("--엔진", choices=["word", "powerpoint", "libre"])
    a.add_argument("--쪽그림", type=Path)
    o = a.parse_args()
    pdf = o.docx.with_suffix(".pdf")
    엔진 = 엔진_고르기(o.docx, o.엔진)
    if 엔진 == "word":
        print(f"쪽수 {word_pdf(o.docx, pdf)} · {pdf}")
    elif 엔진 == "powerpoint":
        print(f"장 수 {powerpoint_pdf(o.docx, pdf)} · {pdf}")
    else:
        libre_pdf(o.docx, pdf)
        print(f"(LibreOffice — 쪽수 판정에 쓰지 않음) {pdf}")
    if o.쪽그림:
        g = 쪽그림(pdf, o.쪽그림)
        print(f"쪽 그림 {len(g)}장 · 모아보기 {모아보기(g, o.쪽그림 / '모아보기.png')}")
