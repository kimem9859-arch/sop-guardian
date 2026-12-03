#!/usr/bin/env python3
"""사실 검증 결과(🟡·❓·❌)를 빨간 글자로 칠한 확인용 판 — 제출용(출력/)은 그대로 두고 검토표시/ 에 따로 만든다.

  python3 검토표시.py <audit 폴더>
입력: audit/NN.json(사실검증지침.md 형식 · "원문" = 원고 값에서 글자 그대로 자른 부분) + 수동 표시(아래 EXTRA)
출력: 검토표시/<원래 이름>.hwp(칠한 파일만 · 나머지는 출력/ 그대로 복사) → 합치기.py 로 검토표시 합본
칠하는 법: HWPX 에서 그 글이 든 글 덩어리(<hp:run>)를 찾아 해당 부분만 떼어 빨간 글자 모양(원래 모양 복제 + textColor)으로.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RHWP = str(Path.home() / ".local/bin/rhwp")
HERE = Path(__file__).resolve().parent
OUT = HERE / "출력"
DST = HERE / "검토표시"
RED = "#FF0000"
ARRAYS = {"수행내용", "배운내용", "다음계획", "자소서"}

# 개인 보고서 밖에서 사람이 확인할 곳(작성자가 고른 것) — 파일 이름 앞부분: [(앵커, 칠할 부분)]
EXTRA = {
    "2026.03.05_1학기-1주차": [  # docx 에 없는 것을 미루어 쓴 칸
        ("Microsoft Word(회의 보고서 작성)", "Microsoft Word(회의 보고서 작성)"),
        ("팀원 전원이 참여한 회의 및 화이트보드 토의", "팀원 전원이 참여한 회의 및 화이트보드 토의"),
        ("휴먼 에러 상황 재현을 위한 하드웨어 구성 요소와 카메라 촬영 구도 검토",
         "휴먼 에러 상황 재현을 위한 하드웨어 구성 요소와 카메라 촬영 구도 검토"),
    ],
    "2026.03.11_1학기-2~8주차": [  # 맞춤법을 넘어 뜻을 바로잡은 곳(교정.tsv)
        ("best.pt 포맷 변환 테스트", "best.pt"),
        ("best.pt를 Hailo 형식에 맞게", "best.pt"),
        ("Hailo 형식에 맞게 변환", "Hailo 형식"),
        ("학습 모델 정상 구동", "학습 모델 정상 구동"),
    ],
}


def rhwp(*a):
    r = subprocess.run([RHWP, *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"rhwp {a[:2]} 실패\n{r.stdout}{r.stderr}")


def targets_from_audit(audit_dir, n):
    """원고 NN 의 (앵커=그 줄 전체, 칠할 부분) 목록."""
    spec = json.loads((HERE / "원고" / f"{n:02d}주차.json").read_text(encoding="utf-8"))
    p = Path(audit_dir) / f"{n:02d}.json"
    if not p.exists():
        return spec, []
    items = json.loads(p.read_text(encoding="utf-8"))
    items = items if isinstance(items, list) else next(v for v in items.values() if isinstance(v, list))
    out = []
    for it in items:
        if it.get("판정") not in ("🟡", "❓", "❌"):
            continue
        key = it["키"].split(".")[0].split("[")[0]
        sub = it["키"].split(".", 1)[1] if "." in it["키"] else None
        val = spec.get(key)
        if isinstance(val, dict):  # 문제.상황 등
            val = val.get(sub or "", None) or " ".join(val.values())
        if key in ARRAYS and isinstance(val, list):
            line = it.get("줄")
            cands = [val[line]] if isinstance(line, int) and line < len(val) else val
        else:
            cands = [val] if isinstance(val, str) else []
        raw = (it.get("원문") or "").strip()
        hit = [c for c in cands if raw and raw in c]
        if hit:
            out.append((hit[0], raw, it["판정"]))
        elif cands:  # 원문이 없거나 안 맞으면 그 줄 전체
            out.append((cands[0], cands[0], it["판정"]))
    return spec, out


def paint(hwp_in, hwp_out, marks):
    """marks: [(앵커, 부분)] — 앵커가 든 run 안에서 부분을 빨갛게."""
    with tempfile.TemporaryDirectory() as tmp:
        hx = Path(tmp) / "a.hwpx"
        rhwp("export-hwpx", str(hwp_in), str(hx))
        z = zipfile.ZipFile(hx)
        h = z.read("Contents/header.xml").decode()
        sec = z.read("Contents/section0.xml").decode()
        red_of = {}

        def red(cp):
            if cp not in red_of:
                src = re.search(rf'<hh:charPr id="{cp}"[ >].*?</hh:charPr>', h, re.S).group(0)
                nid = len(re.findall(r"<hh:charPr id=", h)) + len(red_of)
                red_of[cp] = (nid, re.sub(r'id="\d+"', f'id="{nid}"', src, count=1)
                              .replace(re.search(r'textColor="[^"]+"', src).group(0), f'textColor="{RED}"'))
            return red_of[cp][0]

        missed = []
        # 긴 표시부터(짧은 표시가 먼저 줄을 쪼개면 긴 표시를 못 찾는다) · 같은 말이 여러 칸에 있으면 한 곳만
        for anchor, part in sorted(set(marks), key=lambda x: -len(x[1])):
            ea, ep = html.escape(anchor, quote=False), html.escape(part, quote=False)
            cand = [m for m in re.finditer(r'<hp:run charPrIDRef="(\d+)"><hp:t>([^<]*)</hp:t></hp:run>', sec)
                    if ea in m[2] and ep in m[2]]
            exact = [m for m in cand if re.sub(r"^\d+\. ", "", m[2]) == ea]
            runs = (exact or cand)[:1]
            if not runs:  # 같은 줄의 앞 표시로 run 이 쪼개졌으면 — 아직 안 칠한 조각에서 부분만으로 찾는다
                reds = {str(v[0]) for v in red_of.values()}
                runs = [m for m in re.finditer(r'<hp:run charPrIDRef="(\d+)"><hp:t>([^<]*)</hp:t></hp:run>', sec)
                        if ep in m[2] and m[1] not in reds][:1]
                if not runs:
                    reds_txt = [m[2] for m in re.finditer(r'<hp:run charPrIDRef="(\d+)"><hp:t>([^<]*)</hp:t></hp:run>', sec) if m[1] in reds]
                    if not any(ep in x for x in reds_txt):  # 이미 더 긴 빨간 구간 안이면 된 것
                        missed.append(part)
                    continue
            # 뒤에서부터 바꿔야 앞 위치가 안 밀린다
            for m in reversed(runs):
                cp, txt = m[1], m[2]
                i = txt.find(ep)
                pre, mid, post = txt[:i], txt[i:i + len(ep)], txt[i + len(ep):]
                rid = red(cp)
                new = "".join(f'<hp:run charPrIDRef="{c}"><hp:t>{s}</hp:t></hp:run>'
                              for c, s in ((cp, pre), (rid, mid), (cp, post)) if s)
                sec = sec[:m.start()] + new + sec[m.end():]
        if red_of:
            add = "".join(x[1] for x in sorted(red_of.values()))
            cnt = len(re.findall(r"<hh:charPr id=", h)) + len(red_of)
            h = re.sub(r'(<hh:charProperties itemCnt=")\d+(">)(.*?)(</hh:charProperties>)',
                       lambda m: f"{m[1]}{cnt}{m[2]}{m[3]}{add}{m[4]}", h, count=1, flags=re.S)
        out = Path(tmp) / "b.hwpx"
        with zipfile.ZipFile(out, "w") as zo:
            for info in z.infolist():
                n = info.filename
                data = (h.encode() if n == "Contents/header.xml" else
                        sec.encode() if n == "Contents/section0.xml" else z.read(n))
                zo.writestr(info, data)
        rhwp("convert", str(out), str(hwp_out))
        return missed


def main(audit_dir):
    sys.path.insert(0, str(HERE))
    from 만들기 import week_label
    from datetime import date
    DST.mkdir(exist_ok=True)
    for f in DST.glob("*.hwp"):
        f.unlink()
    plan = {}
    report = []
    for n in range(1, 19):
        spec, ts = targets_from_audit(audit_dir, n)
        day = date(*map(int, spec["날짜"].replace(" ", "").rstrip(".").split(".")))
        stem = f"{day:%Y.%m.%d}_{week_label(day)}"
        plan[stem] = [(a, p) for a, p, _ in ts]
        report += [(stem, j, p) for a, p, j in ts]
    for stem, marks in EXTRA.items():
        plan.setdefault(stem, []).extend(marks)
        report += [(stem, "수동", p) for _, p in marks]
    for f in sorted(OUT.glob("2026.*_수행일지.hwp")):
        stem = f.name.replace("_수행일지.hwp", "")
        marks = plan.get(stem, [])
        if marks:
            missed = paint(f, DST / f.name, marks)
            print(f"{stem}: {len(marks)}곳 칠함" + (f" · 못 찾음 {missed}" if missed else ""))
        else:
            shutil.copy(f, DST / f.name)
    (DST / "표시목록.tsv").write_text("".join(f"{s}\t{j}\t{p}\n" for s, j, p in report), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
