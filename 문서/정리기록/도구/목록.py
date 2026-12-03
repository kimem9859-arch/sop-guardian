"""뿌리 아래 모든 파일 · 링크의 목록(경로 · 종류 · 크기 · md5)을 JSONL 로 낸다. 링크는 따라가지 않는다."""
import argparse, hashlib, json, os, sys
from pathlib import Path


def 지문(p: Path, 종류: str) -> tuple[int, str, str]:
    if 종류 == "l":
        대상 = os.readlink(p)
        return len(대상.encode()), hashlib.md5(대상.encode()).hexdigest(), 대상
    h = hashlib.md5()
    with open(p, "rb") as f:
        for 조각 in iter(lambda: f.read(1 << 20), b""):
            h.update(조각)
    return p.stat().st_size, h.hexdigest(), ""


def 한개(뿌리: Path, 상대: str) -> dict:
    p = 뿌리 / 상대
    if p.is_symlink():
        종류 = "l"
    elif p.is_file():
        종류 = "f"
    else:
        return {"경로": 상대, "종류": "없음", "크기": 0, "md5": "", "링크": ""}
    크기, md5, 링크 = 지문(p, 종류)
    return {"경로": 상대, "종류": 종류, "크기": 크기, "md5": md5, "링크": 링크}


def 목록(뿌리: Path, 제외: tuple[str, ...] = ()):
    뿌리 = Path(뿌리)
    for 폴더, 하위, 파일들 in os.walk(뿌리, followlinks=False):
        상대폴더 = os.path.relpath(폴더, 뿌리)
        상대폴더 = "" if 상대폴더 == "." else 상대폴더 + "/"
        남김 = []
        for d in sorted(하위):
            상대 = 상대폴더 + d
            if any(상대 == x or 상대.startswith(x + "/") for x in 제외):
                continue
            if os.path.islink(os.path.join(폴더, d)):
                yield 한개(뿌리, 상대)
            else:
                남김.append(d)
        하위[:] = 남김
        for f in sorted(파일들):
            상대 = 상대폴더 + f
            if any(상대 == x or 상대.startswith(x + "/") for x in 제외):
                continue
            yield 한개(뿌리, 상대)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("뿌리"); ap.add_argument("--기기", required=True)
    ap.add_argument("--제외", nargs="*", default=[]); ap.add_argument("-o")
    ap.add_argument("--경로들", help="'-' = 표준 입력의 NUL 구분 상대 경로만")
    a = ap.parse_args()
    뿌리 = Path(os.path.expanduser(a.뿌리)).resolve()
    if a.경로들:
        항목들 = (한개(뿌리, x) for x in sys.stdin.read().split("\0") if x)
    else:
        항목들 = 목록(뿌리, tuple(a.제외))
    out = open(a.o, "w", encoding="utf-8") if a.o else sys.stdout
    for e in 항목들:
        e.update(기기=a.기기, 뿌리=str(뿌리))
        out.write(json.dumps(e, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
