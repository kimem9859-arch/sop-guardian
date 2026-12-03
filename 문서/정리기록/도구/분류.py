"""규칙 TSV(위에서부터 처음 맞는 것)로 목록의 파일마다 갈곳 · 새 자리를 정한다."""
import argparse, json, os, re, sys
from pathlib import Path

영상 = {"mp4", "mov", "mkv", "webm", "avi", "h264"}
큰확장자 = 영상 | {"wav", "mp3", "m4a", "flac", "ogg", "opus", "pt", "pth", "onnx", "hef", "tflite", "engine",
                  "db", "sqlite", "sqlite3", "npy", "npz", "pkl", "parquet", "log"}
큰폴더 = {"recordings", "logs", "dataset", "datasets", "raw", "frames", "shots"}
집 = os.path.expanduser("~")


def 확장자(경로: str) -> str:
    return 경로.rsplit(".", 1)[-1].lower() if "." in 경로.rsplit("/", 1)[-1] else ""


def 큰자료(경로: str, 크기: int) -> bool:
    return 크기 > 50 * 2**20 or 확장자(경로) in 큰확장자 or any(조각 in 큰폴더 for 조각 in 경로.split("/")[:-1])


갈곳들 = {"깃허브", "드라이브", "지움"}


def 조건맞음(조건: str, 경로: str, 크기: int) -> bool:
    if 조건.startswith("표본:"):                 # 그 규칙에 맞은 것을 모은 뒤 표본() 이 폴더별로 고른다
        return True
    return {"전부": True, "영상": 확장자(경로) in 영상, "큰자료": 큰자료(경로, 크기),
            "작은자료": not 큰자료(경로, 크기)}[조건]


def 무늬(원본: str):
    """'기기:패턴' → (기기, 정규식, 기준 끝 그룹 이름). 끝이 '/' 면 그 아래 전부."""
    기기, 패턴 = 원본.split(":", 1)
    패턴 = 패턴.replace("~", 집, 1) if 패턴.startswith("~") else 패턴
    접두 = 패턴.endswith("/")
    조각들 = 패턴.rstrip("/").split("/")
    식, 기준 = "", False
    for i, 조각 in enumerate(조각들):
        앞 = "/" if i else ""
        if not 기준 and 조각 != "*" and "*" in 조각:      # 처음 나오는 무늬 조각 앞이 원본 기준
            식 += "(?P<기준끝>)"; 기준 = True
        if 조각 == "**":
            식 += "(?:/.*)?"
        elif 조각 == "*" and not 기준:
            식 += 앞 + "(?P<폴더>[^/]+)"
        else:
            식 += 앞 + re.escape(조각).replace(r"\*", "[^/]*")
    if 접두:
        식 += ("" if 기준 else "(?P<기준끝>)") + "/.+"
    elif not 기준:
        앞쪽, 끝조각 = 식.rsplit("/", 1)
        식 = 앞쪽 + "(?P<기준끝>)/" + 끝조각
    return 기기, re.compile(식 + r"\Z", re.S)


def 분류(규칙들: list, 항목: dict) -> list:
    전체 = 항목["뿌리"].rstrip("/") + "/" + 항목["경로"]
    for r in 규칙들:
        기기, 식 = r.setdefault("_무늬", 무늬(r["원본"]))
        m = 식.match(전체)
        if 기기 != 항목["기기"] or not m or not 조건맞음(r["조건"], 항목["경로"], 항목["크기"]):
            continue
        끝 = m.start("기준끝")
        원본기준, 상대 = 전체[:끝], 전체[끝:].lstrip("/")
        새자리 = r["새자리"].replace("<폴더>", m.groupdict().get("폴더") or "").rstrip("/")
        배정 = [dict(항목, 갈곳=g, 이유=r["이유"], 원본기준=원본기준, 상대=상대, 새자리=새자리,
                     새경로=(f"{새자리}/{상대}" if g != "지움" else "")) for g in r["갈곳"].split("+")]
        if r["조건"].startswith("표본:"):
            for b in 배정:
                b["_표본"] = int(r["조건"].split(":", 1)[1])
        return 배정
    return []


def 표본(줄들: list) -> list:
    """`_표본`=N 이 붙은 줄을 (기기 · 새경로의 부모 폴더)별로 이름순으로 고르게 N개만 남기고 나머지는 지움(「표본 밖」)."""
    묶음 = {}
    for x in 줄들:
        if x.get("_표본") and x["갈곳"] != "지움":
            묶음.setdefault((x["기기"], x["갈곳"], x["새경로"].rsplit("/", 1)[0]), []).append(x)
    for 무리 in 묶음.values():
        무리.sort(key=lambda x: x["새경로"])
        n, 전체 = 무리[0]["_표본"], len(무리)
        고름 = set(range(전체)) if 전체 <= n else {round(i * (전체 - 1) / (n - 1)) for i in range(n)} if n > 1 else {0}
        for i, x in enumerate(무리):
            if i not in 고름:
                x.update(갈곳="지움", 이유="표본 밖", 새경로="")
    for x in 줄들:
        x.pop("_표본", None)
    return 줄들


한벌최소 = 10 * 2**20     # 이보다 작은 파일은 사본을 그대로 둔다 — 데이터셋 같은 묶음의 구성이 깨지지 않게


def 한벌(줄들: list) -> list:
    """갈곳이 드라이브인 줄 가운데 내용(md5)이 같은 큰 파일(10MiB 이상)은 새경로 이름순 첫 줄만 남기고 나머지는 지움."""
    묶음 = {}
    for x in 줄들:
        if x["갈곳"] == "드라이브" and x.get("종류") in ("f", "파일") and x.get("md5") and x.get("크기", 0) >= 한벌최소:
            묶음.setdefault(x["md5"], []).append(x)
    for 무리 in 묶음.values():
        무리.sort(key=lambda x: x["새경로"])
        for x in 무리[1:]:
            x.update(갈곳="지움", 이유=f"같은 내용 — 남은 자리 {무리[0]['새경로']}", 새경로="")
    return 줄들


def 규칙읽기(tsv: Path) -> list:
    줄들 = [l.rstrip("\n").split("\t") for l in open(tsv, encoding="utf-8") if l.strip() and not l.startswith("#")]
    머리 = 줄들[0]
    return [dict(zip(머리, 칸)) for 칸 in 줄들[1:]]


def 사람크기(n: int) -> str:
    for 단위 in ("B", "KB", "MB", "GB"):
        if n < 1024 or 단위 == "GB":
            return f"{n:.1f}{단위}" if 단위 != "B" else f"{n}B"
        n /= 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("규칙"); ap.add_argument("목록", nargs="+"); ap.add_argument("-o", required=True)
    a = ap.parse_args()
    규칙들, 합, 미정, 자리, 줄들 = 규칙읽기(Path(a.규칙)), {}, [], {}, []
    틀린 = sorted({g for r in 규칙들 for g in r["갈곳"].split("+")} - 갈곳들)
    if 틀린:
        sys.exit(f"규칙의 갈곳 이름이 틀림: {틀린} — {sorted(갈곳들)} 만 쓴다")
    for 파일 in a.목록:
        for l in open(파일, encoding="utf-8"):
            항목 = json.loads(l)
            배정 = 분류(규칙들, 항목)
            if not 배정:
                미정.append(항목)
            줄들 += 배정
    줄들 = 한벌(표본(줄들))
    with open(a.o, "w", encoding="utf-8") as out:
        for b in 줄들:
            if b["갈곳"] != "지움":
                자리.setdefault((b["갈곳"], b["새경로"]), set()).add(f"{b['기기']}:{b['뿌리']}/{b['경로']}")
            out.write(json.dumps(b, ensure_ascii=False) + "\n")
            n, 크 = 합.get(b["갈곳"], (0, 0)); 합[b["갈곳"]] = (n + 1, 크 + b["크기"])
    for g, (n, s) in sorted(합.items()):
        print(f"{g}: {n}개 · {사람크기(s)}")
    겹침 = {k: v for k, v in 자리.items() if len(v) > 1}
    print(f"미정 {len(미정)} · 겹침 {len(겹침)}")
    for (g, 새경로), 원본들 in list(겹침.items())[:20]:
        print(f"  겹침: {g}:{새경로} ← " + " · ".join(sorted(원본들)))
    for 항목 in 미정[:20]:
        print(f"  미정: {항목['기기']}:{항목['뿌리']}/{항목['경로']}")
    sys.exit(1 if 미정 or 겹침 else 0)


if __name__ == "__main__":
    main()
