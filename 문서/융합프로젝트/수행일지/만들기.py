#!/usr/bin/env python3
"""주차별 수행일지 — 원고/NN주차.json → 출력/NN주차_수행일지.hwp (rhwp 로 양식 칸 채우기).

쓰는 법: python3 만들기.py [원고 json ...]   (인자 없으면 원고/ 전부)
양식 칸 좌표 = rhwp export-tables 격자(0부터). 이미지 칸(표 5)은 비워 둔다.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

RHWP = str(Path.home() / ".local/bin/rhwp")
HERE = Path(__file__).resolve().parent
FORM = HERE / "양식.hwp"
OUT = HERE / "출력"

# 모든 주차 공통
COMMON = {
    "프로젝트명": "Vision AI 기반 웨어러블 연동 작업자 Human Error 사전 예방 안전 시스템",
    "학번이름": "<학번> / 김응민",
    "팀내역할": "팀장, 비전 AI 모델 개발 및 시스템 통합",
}


# 주차 = 청주캠퍼스 2026 학사일정(2년제학위과정) 기준 — 기준일 「이후 첫 수요일」이 그 구간의 1주차
#   1학기 개강 3/3 · 1학기 종강 6/29(기말시험 끝, 6/30~ 하계방학) · 2학기 개강 8/18
#   출처 https://www.kopo.ac.kr/cheongju/content.do?menu=6092 (2026-10-07 확인)
TERMS = [("1학기", date(2026, 3, 3)), ("여름", date(2026, 6, 29)), ("2학기", date(2026, 8, 18))]


def first_wed_after(d):
    return d + timedelta(days=(2 - d.weekday()) % 7 or 7)


def week_label(day):
    name, start = [(n, first_wed_after(a)) for n, a in TERMS if first_wed_after(a) <= day][-1]
    return f"{name}-{(day - start).days // 7 + 1}주차"


def run(*args):
    r = subprocess.run([RHWP, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"rhwp {' '.join(args[:2])} 실패: {r.stdout}{r.stderr}")
    return r.stdout


class Doc:
    def __init__(self, src, work):
        self.work = Path(work)
        self.n = 0
        self.cur = self.work / "s0.hwp"
        shutil.copy(src, self.cur)

    def _next(self):
        self.n += 1
        return self.work / f"s{self.n}.hwp"

    def edit(self, sub, *args):
        nxt = self._next()
        run("edit", sub, str(self.cur), *args, "-o", str(nxt))
        self.cur = nxt

    def cell(self, t, r, c, text):
        self.edit("set-cell", "--table", str(t), "--row", str(r), "--col", str(c), "--text", text)

    def paras(self, t, r, c):
        tables = json.loads(run("export-tables", str(self.cur), "--json"))["tables"]
        cell = next(x for x in tables[t]["cells"] if x["row"] == r and x["col"] == c)
        return cell["text"].count("\n") + 1

    def cell_lines(self, t, r, c, lines):
        """한 칸에 여러 문단 — 양식 문단을 하나로 합치고(set-cell 은 남은 문단을 빈 줄로 둔다)
        이어 쓴 뒤 뒤에서부터 나눈다(앞 오프셋이 안 바뀌게)."""
        for _ in range(self.paras(t, r, c) - 1):
            self.edit("merge-paragraph-in-cell", "--table", str(t), "--row", str(r),
                      "--col", str(c), "--cell-para", "1")
        self.cell(t, r, c, "".join(lines))
        cuts, pos = [], 0
        for ln in lines[:-1]:
            pos += len(ln)
            cuts.append(pos)
        for off in reversed(cuts):
            self.edit("split-paragraph-in-cell", "--table", str(t), "--row", str(r),
                      "--col", str(c), "--cell-para", "0", "--offset", str(off))

    def replace(self, find, rep):
        self.edit("replace-text", "--find", find, "--replace", rep)



def wrap_words(text, cap=12.8):
    """좁은 칸(6번 표 · 칸 너비 13188 = 10pt 한글 약 13자)의 줄을 어절 경계에서 미리 나눈다.
    rhwp PDF 는 「어절 단위 줄 나눔」 설정을 무시하고 낱말 중간에서 줄을 바꾼다(「전체 / 를」) — 한글에서는 설정대로라 영향 없다.
    너비: 한글 1 · 띄어쓰기 0.5 · 영문·숫자 0.6 · 부호 0.35 (렌더 대조로 맞춘 값)"""
    def w(s):
        return sum(1.0 if ord(ch) > 0x2000 else 0.5 if ch == " " else 0.35 if ch in ".,()/%·:-~" else 0.6 for ch in s)
    lines, cur = [], ""
    for word in text.split(" "):
        if cur and w(cur) + 0.5 + w(word) > cap:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    lines.append(cur)
    return lines


def jpeg_size(path):
    """JPEG 가로·세로(SOF 표지) — PIL 없이."""
    with open(path, "rb") as f:
        assert f.read(2) == b"\xff\xd8", f"JPEG 아님: {path}"
        while True:
            b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            marker = b[0]
            ln = int.from_bytes(f.read(2), "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                f.read(1)
                h = int.from_bytes(f.read(2), "big")
                w = int.from_bytes(f.read(2), "big")
                return w, h
            f.seek(ln - 2, 1)


# 사진 칸(1×2) 한 칸의 쓸 수 있는 크기(HWPUNIT) — 칸 26646×22574 · 여백 좌우 510·위아래 141 · 줄 간격 여유
PHOTO_MAX_W, PHOTO_MAX_H = 25400, 21000
CENTER_PARA = "19"  # 양식의 가운데 정렬 문단 모양


def post_hwpx(hwp_in, photos, hwp_out, tmp):
    """① 6번 「문제 발생 및 해결」 표(2×4) 내용 칸을 왼쪽 정렬로 — 양쪽 정렬이면 좁은 칸에서 긴 낱말이
    다음 줄로 넘어갈 때 윗줄 띄어쓰기가 벌어져 오타처럼 보인다(사용자 2026-10-09).
    ② 사진을 「수행 사진」 표 칸 안에 글자처럼(treatAsChar) 넣는다 — 표가 움직여도 사진이 칸을 따라간다.
    (예전: 쪽 좌표에 띄워 붙여 한글에서 칸과 어긋남 · 사용자 2026-10-09)"""
    import html
    import re
    import zipfile
    hx = Path(tmp) / "p.hwpx"
    run("export-hwpx", str(hwp_in), str(hx))
    z = zipfile.ZipFile(hx)
    sec = z.read("Contents/section0.xml").decode()
    hpf = z.read("Contents/content.hpf").decode()
    head = z.read("Contents/header.xml").decode()
    # ① 왼쪽 정렬 문단 모양 = 0번(양쪽 정렬) 복제
    p0 = re.search(r'<hh:paraPr id="0"[ >].*?</hh:paraPr>', head, re.S)[0]
    left_id = len(re.findall(r"<hh:paraPr id=", head))
    head = re.sub(r'(<hh:paraProperties itemCnt=")\d+(">)(.*?)(</hh:paraProperties>)',
                  lambda m: f"{m[1]}{left_id + 1}{m[2]}{m[3]}"
                            + re.sub(r'id="0"', f'id="{left_id}"', p0, count=1).replace('horizontal="JUSTIFY"', 'horizontal="LEFT"')
                            + m[4], head, count=1, flags=re.S)
    prob = re.search(r'<hp:tbl [^>]*rowCnt="2" colCnt="4"[^>]*>.*?</hp:tbl>', sec, re.S)[0]
    fixed = re.sub(r'<hp:tc .*?</hp:tc>',
                   lambda c: re.sub(r'(<hp:p [^>]*paraPrIDRef=")\d+(")', rf'\g<1>{left_id}\g<2>', c[0])
                   if 'rowAddr="1"' in c[0] else c[0], prob, flags=re.S)
    sec = sec.replace(prob, fixed, 1)
    if not any(photos):
        photos = []
    tbls = [m for m in re.finditer(r'<hp:tbl [^>]*rowCnt="1" colCnt="2"[^>]*>.*?</hp:tbl>', sec, re.S)
            if int(re.search(r'<hp:cellSz width="\d+" height="(\d+)"', m[0])[1]) > 15000]
    assert len(tbls) == 1, f"사진 표 {len(tbls)}개"
    tbl = tbls[0][0]
    tcs = list(re.finditer(r'<hp:tc .*?</hp:tc>', tbl, re.S))
    n0 = len(re.findall(r'<opf:item [^>]*href="BinData/', hpf))
    bins, new_tbl, last = [], [], 0
    for k, (tc, img) in enumerate(zip(tcs, photos)):
        if not img or not Path(img).exists():
            continue
        w, h = jpeg_size(img)
        s = min(PHOTO_MAX_W / w, PHOTO_MAX_H / h)
        W, H = round(w * s), round(h * s)
        bid = f"image{n0 + len(bins) + 1}"
        bins.append((bid, img))
        pid = 1900000000 + k
        note = html.escape(f"그림입니다.\n원본: {Path(img).name} (선정 기록 = 사진/선정_*.json)")
        pic = (f'<hp:pic id="{pid}" zOrder="{20 + k}" numberingType="PICTURE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
               f'lock="0" dropcapstyle="None" href="" groupLevel="0" instid="{pid - 1000}" reverse="0">'
               f'<hp:offset x="0" y="0"/><hp:orgSz width="{W}" height="{H}"/><hp:curSz width="{W}" height="{H}"/>'
               f'<hp:flip horizontal="0" vertical="0"/><hp:rotationInfo angle="0" centerX="{W // 2}" centerY="{H // 2}" rotateimage="0"/>'
               '<hp:renderingInfo><hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>'
               '<hc:scaMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/><hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/></hp:renderingInfo>'
               f'<hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="{W}" y="0"/><hc:pt2 x="{W}" y="{H}"/><hc:pt3 x="0" y="{H}"/></hp:imgRect>'
               f'<hp:imgClip left="0" right="{w * 75}" top="0" bottom="{h * 75}"/><hp:inMargin left="0" right="0" top="0" bottom="0"/>'
               f'<hp:imgDim dimwidth="{w * 75}" dimheight="{h * 75}"/>'
               f'<hc:img binaryItemIDRef="{bid}" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/><hp:effects></hp:effects>'
               f'<hp:sz width="{W}" widthRelTo="ABSOLUTE" height="{H}" heightRelTo="ABSOLUTE" protect="0"/>'
               '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
               'vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
               f'<hp:outMargin left="0" right="0" top="0" bottom="0"/><hp:shapeComment>{note}</hp:shapeComment></hp:pic>')
        cell = tc[0]
        pm = re.search(r'<hp:p (id="\d+") paraPrIDRef="\d+"([^>]*)>.*?</hp:p>', cell, re.S)
        cp = re.search(r'<hp:run charPrIDRef="(\d+)"', pm[0])[1]
        newp = (f'<hp:p {pm[1]} paraPrIDRef="{CENTER_PARA}"{pm[2]}><hp:run charPrIDRef="{cp}">{pic}</hp:run>'
                f'<hp:linesegarray><hp:lineseg textpos="0" vertpos="0" vertsize="{H}" textheight="{H}" baseline="{round(H * 0.85)}" '
                f'spacing="600" horzpos="0" horzsize="25624" flags="393216"/></hp:linesegarray></hp:p>')
        new_tbl += [tbl[last:tc.start()], cell.replace(pm[0], newp, 1)]
        last = tc.end()
    new_tbl.append(tbl[last:])
    sec = sec.replace(tbl, "".join(new_tbl), 1)
    items = "".join(f'<opf:item id="{bid}" href="BinData/{bid}.jpg" media-type="image/jpeg" isEmbeded="1"/>' for bid, _ in bins)
    hpf = hpf.replace("</opf:manifest>", items + "</opf:manifest>", 1)
    out = Path(tmp) / "q.hwpx"
    with zipfile.ZipFile(out, "w") as zo:
        for info in z.infolist():
            data = (sec.encode() if info.filename == "Contents/section0.xml" else
                    hpf.encode() if info.filename == "Contents/content.hpf" else
                    head.encode() if info.filename == "Contents/header.xml" else z.read(info.filename))
            zo.writestr(info, data)
        for bid, img in bins:
            zo.write(img, f"BinData/{bid}.jpg", compress_type=zipfile.ZIP_STORED)
    run("convert", str(out), str(hwp_out))


def build(spec_path, out_dir=None):
    s = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        d = Doc(FORM, tmp)
        day = date(*map(int, s["날짜"].replace(" ", "").rstrip(".").split(".")))
        label = week_label(day)
        d.replace("2026. 03. 10. / 2주차", f"{s['날짜']} / {label}")
        # 1. 기본 정보
        d.cell(0, 0, 1, COMMON["프로젝트명"])
        d.cell(0, 1, 1, COMMON["학번이름"])
        d.cell(0, 2, 1, COMMON["팀내역할"])
        # 2. 프로젝트 상황
        d.cell(1, 1, 0, s["상황"])
        # 3. 맡은 역할과 책임
        d.cell(2, 1, 1, s["담당역할"])
        d.cell(2, 2, 1, s["담당업무"])
        d.cell(2, 3, 1, s["수행목적"])
        d.cell(3, 0, 0, s["역할설명"])
        # 4. 수행 내용 — 양식 5줄. 첫 줄은 문단 자동 번호(1.)라 번호를 붙이지 않는다
        acts = s["수행내용"]
        assert 1 <= len(acts) <= 5, "수행내용은 1~5줄"
        for i, a in enumerate(acts):
            d.cell(4, i + 1, 0, a if i == 0 else f"{i + 1}. {a}")
        for r in range(5, len(acts), -1):  # 남는 줄은 아래부터 지운다
            d.edit("delete-row", "--table", "4", "--row", str(r))
        # 5. 사용 장비 / SW
        d.cell(6, 1, 1, s["사용장비"])
        d.cell(6, 2, 1, s["사용SW"])
        # 6. 문제 발생 및 해결
        p = s["문제"]
        for col, key in enumerate(["상황", "원인", "해결", "결과"]):
            lines = wrap_words(p[key])
            if len(lines) > 1:
                d.cell_lines(7, 1, col, lines)
            else:
                d.cell(7, 1, col, p[key])
        d.cell(8, 0, 0, s["문제설명"])
        # 7. 팀 협업
        d.cell(9, 1, 1, s["협업방식"])
        d.cell(9, 2, 1, s["역할분담"])
        d.cell(9, 3, 1, s["본인기여"])
        d.cell(10, 0, 0, s["협업설명"])
        # 8. 결과
        d.cell(11, 1, 1, s["수행결과"])
        d.cell(11, 2, 1, s["성과"])
        d.cell(11, 3, 1, s["미완료"])
        d.cell(12, 0, 0, s["결과설명"])
        # 9. 배운 기술
        d.cell_lines(13, 1, 0, s["배운내용"])
        d.cell(14, 0, 0, s["배운설명"])
        # 10. 다음 계획 — 양식 2줄
        plans = s["다음계획"]
        assert len(plans) == 2, "다음계획은 2줄"
        for i, pl in enumerate(plans):
            d.cell(15, i + 1, 0, f"{i + 1}. {pl}")
        # 11. 자소서 문장
        d.cell_lines(16, 1, 0, s["자소서"])
        # 수행 사진 — 사진/NN_1.jpg·NN_2.jpg 가 있을 때만(날짜·주제 확인 기록 = 사진/선정_*.json)
        photos = [HERE / "사진" / f"{int(s['주차']):02d}_{k}.jpg" for k in (1, 2)]
        photos = [p if p.exists() else None for p in photos]

        out = Path(out_dir) if out_dir else OUT  # 시안은 따로(제출용 출력/ 을 덮지 않게)
        out.mkdir(exist_ok=True)
        dst = out / f"{day:%Y.%m.%d}_{label}_수행일지.hwp"  # 날짜로 시작 — 1학기분과 함께 날짜순 정렬
        post_hwpx(d.cur, photos, dst, tmp)
        return dst


if __name__ == "__main__":
    specs = sys.argv[1:] or sorted(str(p) for p in (HERE / "원고").glob("*.json"))
    for sp in specs:
        print(build(sp))
