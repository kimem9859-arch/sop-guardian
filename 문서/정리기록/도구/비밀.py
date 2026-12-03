"""비밀 값 · 개인 정보를 찾고(검사) 걷는다(걷기). 값은 절대 출력하지 않는다 — 이름표 · 건수 · 위치만."""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path

집 = os.path.expanduser("~")
기본값파일 = os.path.join(집, "정리작업", "비밀값.json")
건너뜀확장자 = {"jpg", "jpeg", "png", "bmp", "gif", "webp", "tif", "tiff", "ico", "mp4", "mov", "mkv", "avi", "webm",
               "h264", "wav", "mp3", "m4a", "flac", "ogg", "opus", "pt", "pth", "onnx", "hef", "tflite", "engine",
               "npy", "npz", "woff", "woff2", "ttf", "otf"}
허용메일 = r"(?:users\.noreply\.github\.com|anthropic\.com|invalid|example\.com|github\.com)"


def 개인목록() -> list:
    """(이름표, 정규식, 바꿀 말). 팀원 · 학교 · 교수 이름은 넣지 않는다(사용자 결정)."""
    기본 = [("이메일", r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?!" + 허용메일 + r"\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<이메일>"),
            ("전화번호", r"(?<![0-9])01[016789]-?[0-9]{3,4}-?[0-9]{4}(?![0-9])", "<전화번호>"),
            ("집 와이파이", r"<집 와이파이>(?:_[0-9.]+G)?", "<집 와이파이>")]
    추가파일 = os.path.expanduser("~/정리작업/개인추가.json")      # 이름 · 주소처럼 소스에 적어 둘 수 없는 것(값 파일과 같은 취급)
    if os.path.exists(추가파일):
        기본 += [tuple(x) for x in json.load(open(추가파일, encoding="utf-8"))]
    return 기본


def 토큰목록() -> list:
    머리, 꼬리 = "-----BEGIN ", "PRIVATE KEY-----"          # 이 파일이 커밋 검사에 걸리지 않게 나눠 쓴다
    return [("Anthropic 키 모양", r"sk-ant-[A-Za-z0-9_-]{20,}"), ("GitHub 토큰 모양", r"gh[pousr]_[A-Za-z0-9]{30,}"),
            ("GitHub 토큰 모양", r"github_pat_[A-Za-z0-9_]{22,}"), ("Google 키 모양", r"AIza[0-9A-Za-z_-]{35}"),
            ("Slack 토큰 모양", r"xox[baprs]-[A-Za-z0-9-]{10,}"),
            ("Discord 토큰 모양", r"[MN][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"),
            ("Tailscale 키 모양", r"tskey-[A-Za-z0-9-]{10,}"),
            ("개인 키", re.escape(머리) + r"[A-Z ]*" + re.escape(꼬리))]


def 값정리(값: dict) -> dict:
    return {k: v for k, v in 값.items() if v and len(v) >= 6}


_비번줄 = [re.compile(r'const\s+char\s*\*\s*\w*(?:pass|psk|pwd)\w*\s*=\s*"([^"]+)"', re.I),
          re.compile(r'#define\s+\w*(?:PASS|PSK|PWD)\w*\s+"([^"]+)"', re.I),
          re.compile(r'WiFi\.begin\(\s*"[^"]*"\s*,\s*"([^"]+)"'),
          re.compile(r'''(?:password|passwd|psk)\s*[:=]\s*["']([^"'\s]{6,})["']''', re.I)]
_쌍 = re.compile(r'\{\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\}')
_맥락 = re.compile(r"ssid|wifi|cred|순위", re.I)


def 이력값(글: str) -> list:
    """코드 · 패치 글에서 와이파이 비밀번호로 보이는 값만 뽑는다(와이파이 이름은 뽑지 않는다)."""
    줄들, 찾음 = 글.splitlines(), set()
    for i, 줄 in enumerate(줄들):
        for 식 in _비번줄:
            찾음.update(식.findall(줄))
        m = _쌍.search(줄)
        if m and any(_맥락.search(x) for x in 줄들[max(0, i - 6):i + 1]):
            찾음.add(m.group(2))
    return [v for v in 찾음 if len(v) >= 6]


def _환경값(글: str) -> dict:
    return {k.strip(): v.strip().strip("\"'") for k, _, v in (l.partition("=") for l in 글.splitlines())
            if _ and not k.strip().startswith("#") and re.search(r"KEY|TOKEN|SECRET|PASS|PSK|PWD", k, re.I)}


def _sudo글(경로: str) -> str:
    return subprocess.run(["sudo", "-n", "cat", 경로], capture_output=True, text=True).stdout


def _NM값(앞말: str) -> dict:
    값 = {}
    폴더 = "/etc/NetworkManager/system-connections"
    for 이름 in subprocess.run(["sudo", "-n", "ls", 폴더], capture_output=True, text=True).stdout.splitlines():
        글 = _sudo글(f"{폴더}/{이름}")
        psk, ssid = re.search(r"^psk=(.*)$", 글, re.M), re.search(r"^ssid=(.*)$", 글, re.M)
        if psk:
            값[f"{앞말} 와이파이 ({ssid.group(1) if ssid else 이름})"] = psk.group(1).strip()
    return 값


def 원격수집() -> dict:
    """파이2 에서 돈다 — 저장 와이파이 · 보관함의 .env · 스케치 · 옛 git 이력."""
    값 = _NM값("파이2")
    for 보관 in (f"{집}/보관", f"{집}/SOP가디언/큰자료/보관"):
        for 폴더, 하위, 파일들 in os.walk(보관):
            if ".git" in 하위:
                g = 폴더
                글 = subprocess.run(["git", "-C", g, "log", "--all", "-p", "--no-color"], capture_output=True,
                                    text=True, errors="replace").stdout
                for i, v in enumerate(이력값(글)):
                    값[f"파이2 이력 비밀번호 {os.path.basename(g)} #{i + 1}"] = v
                하위.remove(".git")
            for f in 파일들:
                p = os.path.join(폴더, f)
                if f == ".env" or f.endswith(".env"):
                    for k, v in _환경값(open(p, errors="replace").read()).items():
                        값[f"파이2 보관 .env {k} ({os.path.relpath(p, 보관)})"] = v
                elif f.rsplit(".", 1)[-1] in {"ino", "h", "cpp", "c", "py", "yaml", "yml", "json", "sh", "ini", "cfg"}:
                    try:
                        for i, v in enumerate(이력값(open(p, errors="replace").read())):
                            값[f"파이2 보관 코드 비밀번호 ({os.path.relpath(p, 보관)}) #{i + 1}"] = v
                    except OSError:
                        pass
    return 값


def 값목록(파이2: bool = True) -> dict:
    값 = {}
    정본 = f"{집}/sop-project/Rpi5/arduino/wifi_credentials.h"
    if os.path.exists(정본):
        글 = open(정본).read()
        for ssid, pw in _쌍.findall(글):
            값[f"와이파이 정본 ({ssid})"] = pw
        for i, v in enumerate(이력값(글)):
            값.setdefault(f"와이파이 정본 #{i + 1}", v)
    값.update(_NM값("파이1"))
    for 경로, 앞말 in ((f"{집}/sop-project/Rpi5/.env", "Rpi5 .env"),
                      (f"{집}/.config/sop-discord-bot/discord/.env", "디스코드 봇 .env")):
        if os.path.exists(경로):
            for k, v in _환경값(open(경로).read()).items():
                값[f"{앞말} {k}"] = v
    if os.path.exists(f"{집}/.config/sop-discord-bot/anthropic.key"):
        값["디스코드 봇 Anthropic 키"] = open(f"{집}/.config/sop-discord-bot/anthropic.key").read().strip()
    for 경로, 이름 in ((f"{집}/.config/anthropic/key", "음성비서 Anthropic 키"), (f"{집}/.roboflow_key", "Roboflow 키 파일")):
        if os.path.exists(경로) and open(경로).read().strip():
            값[이름] = open(경로).read().strip()
    if os.path.exists(f"{집}/.git-credentials"):
        for i, m in enumerate(re.finditer(r"://[^:/]*:([^@]+)@", open(f"{집}/.git-credentials").read())):
            값[f"GitHub 토큰 #{i + 1}"] = m.group(1)
    for 저장소 in ("sop-project", "sop-project/Rpi5", "project-docs", "lab/discord-bot"):
        g = f"{집}/{저장소}"
        if os.path.isdir(f"{g}/.git"):
            글 = subprocess.run(["git", "-C", g, "log", "--all", "-p", "--no-color"], capture_output=True,
                                text=True, errors="replace").stdout
            for i, v in enumerate(이력값(글)):
                값[f"이력 비밀번호 {저장소} #{i + 1}"] = v
    if 파이2:
        r = subprocess.run(["ssh", "pi2", "python3 - 원격수집"], input=open(__file__).read(),
                           capture_output=True, text=True, check=True)
        값.update(json.loads(r.stdout))
    return 값정리(값)


def _큰식(값: dict, 개인: list):
    """값(긴 것부터) → 토큰 모양 → 개인 정보 순서의 한 정규식. 그룹 이름 → (이름표, 바꿀 말)."""
    조각, 뜻 = [], {}
    for i, (이름표, v) in enumerate(sorted(값.items(), key=lambda kv: -len(kv[1]))):
        조각.append(f"(?P<v{i}>" + re.escape(v) + ")"); 뜻[f"v{i}"] = (이름표, "***")
    for i, (이름표, 식) in enumerate(토큰목록()):
        조각.append(f"(?P<t{i}>{식})"); 뜻[f"t{i}"] = (이름표, "***")
    for i, (이름표, 식, 바꿈) in enumerate(개인):
        조각.append(f"(?P<p{i}>{식})"); 뜻[f"p{i}"] = (이름표, 바꿈)
    return re.compile("|".join(조각).encode()), 뜻


_머리글 = (b"sk-ant-", b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_", b"github_pat_", b"AIza", b"xox", b"tskey-",
          b"PRIVATE KEY-----")
_낱식 = {}


def _후보(식, 데이터: bytes) -> bool:
    """큰 식(가지 수십 개 · 1MB 에 1초 넘음)을 돌리기 전의 빠른 거름 — 걸릴 수 없는 파일을 바로 넘긴다."""
    낱 = _낱식.get(식)
    if 낱 is None:
        값들 = [re.sub(rb"\\(.)", rb"\1", m) for m in re.findall(rb"\(\?P<v\d+>((?:[^()\\]|\\.)*)\)", 식.pattern)]
        낱식들 = [re.compile(x.encode()) for _, x in 토큰목록() if x.startswith("[")]       # 고정 머리글이 없는 것
        낱식들 += [re.compile(x.encode()) for _, x, _ in 개인목록()]
        낱 = _낱식[식] = (값들, 낱식들)
    값들, 낱식들 = 낱
    return (any(v in 데이터 for v in 값들) or any(h in 데이터 for h in _머리글)
            or any(x.search(데이터) for x in 낱식들))


def _셈(식, 뜻, 데이터: bytes) -> dict:
    건수 = {}
    if not _후보(식, 데이터):
        return 건수
    for m in 식.finditer(데이터):
        이름표 = 뜻[m.lastgroup][0]; 건수[이름표] = 건수.get(이름표, 0) + 1
    return 건수


def _바이너리(데이터: bytes) -> bool:
    return b"\0" in 데이터[:8192]


def _파일들(뿌리: Path, 제외: list):
    제외 = [os.path.abspath(x) for x in 제외]
    for 폴더, 하위, 파일들 in os.walk(뿌리):
        하위[:] = [d for d in 하위 if d != ".git" and os.path.abspath(os.path.join(폴더, d)) not in 제외]
        for f in 파일들:
            p = os.path.join(폴더, f)
            if os.path.islink(p) or not os.path.isfile(p) or os.path.abspath(p) in 제외:   # 통로(FIFO) · 장치는 읽으면 멈춘다
                continue
            yield Path(p)


건너뜀수 = {}


def _읽을까(p: Path) -> bool:
    확 = p.name.rsplit(".", 1)[-1].lower() if "." in p.name else ""
    if 확 in 건너뜀확장자:
        건너뜀수[확] = 건너뜀수.get(확, 0) + 1
        return False
    return True


def 검사(뿌리들: list, 값: dict, 개인: list, 제외: list | tuple = (), git=None) -> list:
    식, 뜻 = _큰식(값, 개인)
    걸림 = []
    for 뿌리 in 뿌리들:
        뿌리 = Path(뿌리)
        목록 = [뿌리] if 뿌리.is_file() else _파일들(뿌리, list(제외))
        for p in 목록:
            if not _읽을까(p):
                continue
            try:
                데이터 = p.read_bytes()
            except OSError:
                continue
            for 이름표, n in _셈(식, 뜻, 데이터).items():
                걸림.append({"위치": str(p.relative_to(뿌리)) if p != 뿌리 else str(p), "이름표": 이름표, "건수": n,
                             "바이너리": _바이너리(데이터)})
    if git:
        걸림 += _git검사(Path(git), 식, 뜻)
    return 걸림


def _git검사(g: Path, 식, 뜻) -> list:
    경로 = {}
    for 줄 in subprocess.run(["git", "-C", str(g), "rev-list", "--all", "--objects"], capture_output=True).stdout.splitlines():
        sha, _, p = 줄.decode(errors="replace").partition(" ")
        if p:
            경로.setdefault(sha, p)
    흐름 = subprocess.run(["git", "-C", str(g), "cat-file", "--batch-all-objects", "--batch"], capture_output=True).stdout
    걸림, i = [], 0
    while i < len(흐름):
        끝 = 흐름.index(b"\n", i)
        sha, 종류, 크기 = 흐름[i:끝].decode().split()
        데이터 = 흐름[끝 + 1:끝 + 1 + int(크기)]
        i = 끝 + 1 + int(크기) + 1
        if 종류 == "tree":
            continue
        이름 = 경로.get(sha, "")
        if 종류 == "blob" and "." in 이름 and 이름.rsplit(".", 1)[-1].lower() in 건너뜀확장자:
            continue
        for 이름표, n in _셈(식, 뜻, 데이터).items():
            걸림.append({"위치": f"{종류} {sha[:7]} {이름}".strip(), "이름표": 이름표, "건수": n, "바이너리": _바이너리(데이터)})
    return 걸림


class 멈춤(Exception):
    pass


def 걷기(뿌리, 값: dict, 개인: list, 허용: int = 50, 제외: list | tuple = ()) -> list:
    """텍스트 파일의 비밀 → ***, 개인 정보 → 자리 표시. 바이너리 걸림은 바꾸지 않고 기록에 「바이너리」로 남긴다."""
    뿌리 = Path(뿌리)
    식, 뜻 = _큰식(값, 개인)
    할일, 바이너리들, 합 = [], [], {}
    for p in _파일들(뿌리, list(제외)):
        if not _읽을까(p):
            continue
        데이터 = p.read_bytes()
        건수 = _셈(식, 뜻, 데이터)
        if not 건수:
            continue
        if _바이너리(데이터):
            바이너리들.append({"경로": str(p.relative_to(뿌리)), "건수": 건수, "바이너리": True})
            continue
        할일.append((p, 데이터, 건수))
        for k, n in 건수.items():
            합[k] = 합.get(k, 0) + n
    넘침 = {k: n for k, n in 합.items() if n > 허용}
    if 넘침:
        raise 멈춤("허용 넘음 — " + " · ".join(f"{k} {n}건" for k, n in 넘침.items()))
    바꿈 = lambda m: 뜻[m.lastgroup][1].encode()
    기록 = []
    for p, 데이터, 건수 in 할일:
        새것 = 식.sub(바꿈, 데이터)
        p.write_bytes(새것)
        기록.append({"경로": str(p.relative_to(뿌리)), "건수": 건수, "새md5": hashlib.md5(새것).hexdigest()})
    return 기록 + 바이너리들


def 바꿈파일(값: dict, 개인: list) -> str:
    줄들 = [f"{v}==>***" for v in sorted(값.values(), key=len, reverse=True)]
    줄들 += [f"regex:{식}==>***" for _, 식 in 토큰목록()]
    줄들 += [f"regex:{식}==>{바꿈}" for _, 식, 바꿈 in 개인]
    return "\n".join(줄들) + "\n"


def _값읽기(경로: str) -> dict:
    if os.path.exists(경로):
        return json.load(open(경로))
    print("값 목록 없음 — 토큰 모양 · 개인 정보만 본다")
    return {}


def _비공개쓰기(경로: str, 글: str):
    fd = os.open(경로, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(글)
    os.chmod(경로, 0o600)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="일", required=True)
    s = sub.add_parser("값목록"); s.add_argument("-o", required=True); s.add_argument("--파이2없이", action="store_true")
    sub.add_parser("원격수집")
    s = sub.add_parser("검사"); s.add_argument("뿌리들", nargs="*"); s.add_argument("--git")
    s.add_argument("--제외", nargs="*", default=[]); s.add_argument("--값", default=기본값파일)
    s = sub.add_parser("걷기"); s.add_argument("뿌리"); s.add_argument("-o", required=True)
    s.add_argument("--값", default=기본값파일); s.add_argument("--허용", type=int, default=50)
    s.add_argument("--제외", nargs="*", default=[])
    s = sub.add_parser("바꿈파일"); s.add_argument("-o", required=True); s.add_argument("--값", default=기본값파일)
    a = ap.parse_args()
    if a.일 == "원격수집":
        print(json.dumps(원격수집(), ensure_ascii=False)); return
    if a.일 == "값목록":
        값 = 값목록(not a.파이2없이)
        _비공개쓰기(a.o, json.dumps(값, ensure_ascii=False))
        print(f"값 {len(값)}개 → {a.o}(600)")
        for k in 값:
            print(f"  {k}")
        return
    값 = _값읽기(a.값)
    if a.일 == "바꿈파일":
        _비공개쓰기(a.o, 바꿈파일(값, 개인목록())); print(f"바꿈 파일 → {a.o}(600)"); return
    if a.일 == "검사":
        걸림 = 검사(a.뿌리들, 값, 개인목록(), a.제외, a.git)
        for x in 걸림:
            print(f"걸림: {x['위치']} · {x['이름표']} · {x['건수']}건" + (" · 바이너리" if x["바이너리"] else ""))
        if 건너뜀수:
            print("건너뜀(사진 · 영상 · 모델 등): " + " · ".join(f"{k} {n}" for k, n in sorted(건너뜀수.items())))
        print(f"걸림 {len(걸림)}곳")
        sys.exit(1 if 걸림 else 0)
    if a.일 == "걷기":
        try:
            기록 = 걷기(a.뿌리, 값, 개인목록(), a.허용, a.제외)
        except 멈춤 as e:
            print(f"멈춤: {e} — 아무것도 바꾸지 않음"); sys.exit(1)
        with open(a.o, "w", encoding="utf-8") as f:
            for r in 기록:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        바이너리 = [r for r in 기록 if r.get("바이너리")]
        print(f"바꾼 파일 {len(기록) - len(바이너리)}개 → {a.o}")
        for r in 바이너리:
            print(f"  바이너리 걸림(안 바꿈): {r['경로']} · " + " · ".join(f"{k} {n}건" for k, n in r["건수"].items()))
        sys.exit(1 if 바이너리 else 0)


if __name__ == "__main__":
    main()
