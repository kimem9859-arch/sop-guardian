#!/usr/bin/env python3
"""1학기-1주차(3/5 회의) — 「프로젝트 1주차 보고서.docx」 내용을 1학기 팀 보고서 양식으로 옮긴다.

틀 = 교정본(2~8주차)의 2주차 쪽(1~2쪽). 순서:
  ① rhwp 로 글자 칸 채우기(hwp) ② HWPX 로 바꿔 사진 2장을 docx 의 화이트보드 사진으로 교체하고
     이 쪽에서 안 쓰는 그림을 지움 ③ 다시 hwp 로.
쓰는 법: python3 1주차_만들기.py <교정본 2~8주차.hwp> <화이트보드1.jpg> <화이트보드2.jpg> <출력.hwp>
내용 근거 = docx(3/5 작성 · 작성자 8명) — 기록에 없는 것은 쓰지 않는다(문제 칸 = 해당 없음).
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RHWP = str(Path.home() / ".local/bin/rhwp")

TEXT = {  # (표, 행, 열): 글자 — 2주차 쪽의 표 번호(0부터)
    (2, 1, 0): "휴먼 에러 상황을 구현하기 위한 기계 장비 모방 방안 논의",
    (2, 2, 0): "작업자 인식용 카메라, AI 동작용 카메라, 작업 과정 표시 디스플레이 구성 논의",
    (2, 3, 0): "작업 동작 버튼, 휴먼 에러 시 경고등 및 비프음, 장비 구현용 틀 구성 논의",
    (2, 4, 0): "작업 디스플레이 설치 방법 및 자석 부착식 하드웨어 조립 방법 논의",
    (2, 5, 0): "화이트보드에 장비 조립도를 스케치하며 새로운 아이디어 도출",
    (4, 1, 1): "화이트보드(조립도 스케치)",
    (4, 2, 1): "Microsoft Word(회의 보고서 작성)",
    (5, 1, 0): "해당 없음(기획 회의)",
    (5, 1, 1): "-",
    (5, 1, 2): "-",
    (5, 1, 3): "-",
    (6, 1, 1): "팀원 전원이 참여한 회의 및 화이트보드 토의",
    (6, 2, 1): "프로젝트 보고서는 팀원 모두가 순서대로 돌아가며 작성",
    (7, 1, 1): "장비 모방 콘솔의 하드웨어 구성 요소와 조립 방법 정리",
    (7, 2, 1): "아이디어 도출(판 수직 운동, 물 순환, 상태 대시보드, 머리 부착형 카메라, 경고 로그 변환)",
    (7, 3, 1): "하드웨어 규격 선정, 세부 조립도 구현",
    (8, 0, 0): "휴먼 에러 상황 재현을 위한 하드웨어 구성 요소와 카메라 촬영 구도 검토",
}
STATUS = ["현재 진행 상황: 조립도 및 하드웨어 구현 방안 논의, 하드웨어 재료 선정",
          "다음 주 목표: 하드웨어 규격 선정 및 세부 조립도 구현"]
PLAN = ["하드웨어 규격 선정", "세부적인 조립도 구현", "AI 학습", "라즈베리파이 및 아두이노 초기 설정 방법 조사"]


def rhwp(*a):
    r = subprocess.run([RHWP, *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"rhwp {a[:3]} 실패\n{r.stdout}{r.stderr}")
    return r.stdout


def jpeg_size(p):
    with open(p, "rb") as f:
        assert f.read(2) == b"\xff\xd8"
        while True:
            b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            m, ln = b[0], int.from_bytes(f.read(2), "big")
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                f.read(1)
                h, w = int.from_bytes(f.read(2), "big"), int.from_bytes(f.read(2), "big")
                return w, h
            f.seek(ln - 2, 1)


def main(src, img1, img2, dst):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        n = [0]

        def step(*a):
            cur = t / f"s{n[0]}.hwp"
            n[0] += 1
            nxt = t / f"s{n[0]}.hwp"
            rhwp("edit", a[0], str(cur), *a[1:], "-o", str(nxt))

        rhwp("extract-pages", src, str(t / "s0.hwp"), "--from", "1", "--to", "2")
        step("replace-text", "--find", "2026. 03. 11. / 1학기-2주차", "--replace", "2026. 03. 05. / 1학기-1주차")
        # 2. 프로젝트 상황 — 두 문단 칸: 문단마다 통째로 바꾼다
        cur = json.loads(rhwp("export-tables", str(t / f"s{n[0]}.hwp"), "--json"))["tables"]
        old = next(c["text"] for c in cur[1]["cells"] if c["row"] == 1).split("\n")
        for o, new in zip(old, STATUS):
            step("replace-text", "--find", o, "--replace", new)
        for (tb, r, c), s in TEXT.items():
            step("set-cell", "--table", str(tb), "--row", str(r), "--col", str(c), "--text", s)
        # 9. 다음 계획 — 2줄 → 4줄
        step("insert-row", "--table", "9", "--row", "2", "--below")
        step("insert-row", "--table", "9", "--row", "3", "--below")
        for i, s in enumerate(PLAN, 1):
            step("set-cell", "--table", "9", "--row", str(i), "--col", "0", "--text", s)
        # 끝의 빈 문단(2주차 쪽을 떼어 올 때 따라온 쪽 넘김 자리)은 마지막 하나만 남긴다 — 넘치면 한글에서 빈 쪽이 생긴다
        dump = rhwp("dump", str(t / f"s{n[0]}.hwp"))
        paras = re.findall(r"--- 문단 0\.(\d+) --- cc=\d+, text_len=(\d+), controls=(\d+)", dump)
        last = int(paras[-1][0])
        empties = []
        for idx, tl, ctl in reversed(paras):
            if tl == "0" and ctl == "0":
                empties.append(int(idx))
            else:
                break
        for idx in sorted(empties, reverse=True):
            if idx != last:
                step("delete-paragraph", "--section", "0", "--para", str(idx))
        hwp = t / f"s{n[0]}.hwp"

        # ② HWPX — 사진 교체 + 안 쓰는 그림 정리
        hx = t / "w.hwpx"
        rhwp("export-hwpx", str(hwp), str(hx))
        zin = zipfile.ZipFile(hx)
        sec = zin.read("Contents/section0.xml").decode("utf-8")
        hpf = zin.read("Contents/content.hpf").decode("utf-8")
        pics = list(re.finditer(r"<hp:pic .*?</hp:pic>", sec, re.S))
        assert len(pics) == 2, f"사진 수 {len(pics)}"
        new_bins = {}
        out_sec, last = [], 0
        for m, img in zip(pics, (img1, img2)):
            p = m.group(0)
            ref = re.search(r'binaryItemIDRef="([^"]+)"', p).group(1)
            cw, ch = map(int, re.search(r'<hp:curSz width="(\d+)" height="(\d+)"', p).groups())
            w, h = jpeg_size(img)
            nh = round(cw * h / w)  # 칸 너비 그대로 · 비율 유지
            dw, dh = w * 75, h * 75  # imgDim·imgClip = 픽셀 ×75
            p = re.sub(r'<hp:orgSz width="\d+" height="\d+"/>', f'<hp:orgSz width="{cw}" height="{nh}"/>', p)
            p = re.sub(r'<hp:curSz width="\d+" height="\d+"/>', f'<hp:curSz width="{cw}" height="{nh}"/>', p)
            p = re.sub(r'<hp:imgRect>.*?</hp:imgRect>',
                       f'<hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="{cw}" y="0"/><hc:pt2 x="{cw}" y="{nh}"/><hc:pt3 x="0" y="{nh}"/></hp:imgRect>', p)
            p = re.sub(r'<hp:imgClip [^>]*/>', f'<hp:imgClip left="0" right="{dw}" top="0" bottom="{dh}"/>', p)
            p = re.sub(r'<hp:imgDim [^>]*/>', f'<hp:imgDim dimwidth="{dw}" dimheight="{dh}"/>', p)
            p = re.sub(r'(<hp:sz width=")\d+(" widthRelTo="[^"]+" height=")\d+', rf'\g<1>{cw}\g<2>{nh}', p)
            p = re.sub(r'(<hc:scaMatrix e1=")[^"]+(" e2="0" e3="0" e4="0" e5=")[^"]+', r'\g<1>1\g<2>1', p)
            p = re.sub(r'(<hp:rotationInfo angle="0" centerX=")\d+(" centerY=")\d+', rf'\g<1>{cw // 2}\g<2>{nh // 2}', p)
            k = 1 if img == img1 else 2
            p = re.sub(r'<hp:shapeComment>.*?</hp:shapeComment>',
                       f'<hp:shapeComment>그림입니다.&#13;\n원본: 프로젝트 1주차 보고서(2026-03-05 작성) 첨부 이미지 {k} — 회의 화이트보드 조립도 스케치&#13;\n원본 그림의 크기: 가로 {w}pixel, 세로 {h}pixel</hp:shapeComment>', p, flags=re.S)
            new_bins[ref] = img
            out_sec += [sec[last:m.start()], p]
            last = m.end()
        out_sec.append(sec[last:])
        sec = "".join(out_sec)
        # content.hpf 의 그림 항목: 쓰는 둘만 남기고, 확장자 jpg 로
        items = re.findall(r'<opf:item [^>]*?/>', hpf)
        keep_href = {}
        for it in items:
            iid = re.search(r'id="([^"]+)"', it).group(1)
            href = re.search(r'href="([^"]+)"', it).group(1)
            if not href.startswith("BinData/"):
                continue
            if iid in new_bins:
                nhref = re.sub(r"\.\w+$", ".jpg", href)
                keep_href[nhref] = new_bins[iid]
                hpf = hpf.replace(it, re.sub(r'media-type="[^"]+"', 'media-type="image/jpeg"',
                                             it.replace(f'href="{href}"', f'href="{nhref}"')))
            else:
                hpf = hpf.replace(it, "")
        out = t / "w2.hwpx"
        with zipfile.ZipFile(out, "w") as z:
            for i in zin.infolist():
                if i.filename.startswith("BinData/"):
                    continue
                data = (sec.encode() if i.filename == "Contents/section0.xml" else
                        hpf.encode() if i.filename == "Contents/content.hpf" else zin.read(i.filename))
                z.writestr(i, data)
            for href, img in keep_href.items():
                z.write(img, href, compress_type=zipfile.ZIP_STORED)
        rhwp("convert", str(out), str(dst))
    print(dst)


if __name__ == "__main__":
    main(*sys.argv[1:5])
