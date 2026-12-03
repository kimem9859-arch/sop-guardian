"""글자가 안에 들어 있는 문서(PDF · 한글 · 오피스)에서 글자를 꺼내 비밀 · 개인 정보를 센다. 값은 출력하지 않는다.
쓰는 법: python3 문서검사.py <폴더> [<폴더> …]  → 걸린 파일 · 이름표 · 건수"""
import sys, os, re, zipfile, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import 비밀
HWP = os.path.expanduser("~/정리작업/venv/bin/hwp5txt")


def 글자(p: Path) -> bytes:
    e = p.suffix.lower()
    try:
        if e == ".pdf":
            return subprocess.run(["pdftotext", "-q", str(p), "-"], capture_output=True, timeout=120).stdout
        if e == ".hwp":
            return subprocess.run([HWP, str(p)], capture_output=True, timeout=120).stdout
        if e in (".hwpx", ".docx", ".pptx", ".xlsx"):
            z = zipfile.ZipFile(p)
            t = b"\n".join(z.read(n) for n in z.namelist() if n.endswith(".xml"))
            return re.sub(rb"<[^>]+>", b" ", t)
    except Exception as x:
        return ("<꺼내기 실패 " + type(x).__name__ + ">").encode()
    return b""


def main():
    값 = 비밀._값읽기(비밀.기본값파일)
    식, 뜻 = 비밀._큰식(값, 비밀.개인목록())
    n = 실패 = 걸림 = 0
    for 뿌리 in sys.argv[1:]:
        for p in sorted(Path(뿌리).rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".pdf", ".hwp", ".hwpx", ".docx", ".pptx", ".xlsx"):
                continue
            n += 1; t = 글자(p)
            if t.startswith("<꺼내기 실패".encode()):
                실패 += 1; print(f"꺼내기 실패: {p.relative_to(뿌리)} · {t.decode()}"); continue
            c = 비밀._셈(식, 뜻, t)
            if c:
                걸림 += 1; print(f"걸림: {p.relative_to(뿌리)} · " + " · ".join(f"{k} {v}건" for k, v in c.items()))
    print(f"문서 {n}개 · 걸림 {걸림} · 꺼내기 실패 {실패}")


if __name__ == "__main__":
    main()
