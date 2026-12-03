"""제출 파일에 학교명 · 학과 · 실명이 없는지 검사한다(공고문 블라인드 · 설계서 D8).

사용: python 도구/검사_블라인드.py <파일 …> [--실명허용] [--금지어 도구/금지어.txt]
금지어 파일(git 밖) = 「[학교]」「[학과]」「[실명]」 묶음 아래에 한 줄에 하나씩.
범위 = docx · pptx 안의 모든 XML(본문 · 표 · 머리말 · 문서 정보 · 메모) · 그림 파일 이름 · md · txt · html · pdf(pdftotext).
사진 속 글자는 이 도구가 못 본다 — 장 마감 절차 P8 에서 눈으로 본다.
종료 코드 0 = 없음 · 1 = 있음.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

기본 = Path(__file__).resolve().parent / "금지어.txt"


def 금지어_읽기(f: Path) -> dict[str, list[str]]:
    묶음, 현재 = {}, None
    for 줄 in f.read_text("utf8").splitlines():
        줄 = 줄.strip()
        if m := re.fullmatch(r"\[(.+)\]", 줄):
            현재 = m.group(1)
            묶음[현재] = []
        elif 줄 and not 줄.startswith("#") and 현재:
            묶음[현재].append(줄)
    return 묶음


def _조각들(파일: Path):
    if zipfile.is_zipfile(파일):
        with zipfile.ZipFile(파일) as z:
            for n in z.namelist():
                yield f"파일이름 {n}", n
                if n.endswith((".xml", ".rels")):
                    yield n, re.sub(r"<[^>]+>", "", z.read(n).decode("utf8", "ignore"))
    elif 파일.suffix.lower() == ".pdf":
        yield "pdf", subprocess.run(["pdftotext", str(파일), "-"], capture_output=True, text=True).stdout
    else:
        yield 파일.name, 파일.read_text("utf8", "ignore")


def 찾기(파일: Path, 금지어: dict[str, list[str]], 실명허용: bool = False) -> list[tuple[str, str, str]]:
    걸림 = []
    for 어디, 글 in _조각들(파일):
        for 종류, 낱말들 in 금지어.items():
            if 실명허용 and 종류 == "실명":
                continue
            for 낱말 in 낱말들:
                if 낱말.lower() in 글.lower():
                    걸림.append((어디, 종류, 낱말))
    return 걸림


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("파일", type=Path, nargs="+")
    a.add_argument("--실명허용", action="store_true")
    a.add_argument("--금지어", type=Path, default=기본)
    o = a.parse_args()
    금지 = 금지어_읽기(o.금지어)
    합 = 0
    for f in o.파일:
        for 어디, 종류, 낱말 in 찾기(f, 금지, o.실명허용):
            print(f"🔴 {f.name} · {어디} · {종류} · 「{낱말}」")
            합 += 1
    print("✅ 블라인드 통과" if 합 == 0 else f"🔴 {합}건")
    sys.exit(1 if 합 else 0)
