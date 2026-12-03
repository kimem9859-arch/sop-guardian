#!/usr/bin/env python3
"""1학기 팀 보고서 HWP 용량 줄이기 — 그림만 바꾸고 글·배치는 그대로.

원본 86MB 의 대부분 = 압축 안 된 BMP 화면 그림(장당 73MB)과 원본 크기 휴대폰 사진(5712×4284).
  · 작은 BMP → PNG(무손실) · 긴 변 2400px 넘는 JPEG·BMP(BMP 로 저장된 사진) → JPEG 2400px(품질 90)
  · 줄인 그림은 그 그림을 쓰는 <hp:pic> 의 imgDim·imgClip(픽셀 ×75)을 같은 비율로 고친다
    (안 고치면 한글이 옛 픽셀 기준으로 잘라 보여 줄 수 있다)
쓰는 법: ~/projects/dev/ai_model/.venv/bin/python 용량줄이기.py <입력.hwp> <출력.hwp>   (PIL 필요)
"""
import io
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

RHWP = str(Path.home() / ".local/bin/rhwp")
MAX = 2400


def rhwp(*a):
    r = subprocess.run([RHWP, *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"rhwp {a[:2]} 실패\n{r.stdout}{r.stderr}")


def main(src, dst):
    with tempfile.TemporaryDirectory() as tmp:
        hx = Path(tmp) / "a.hwpx"
        rhwp("export-hwpx", src, str(hx))
        zin = zipfile.ZipFile(hx)
        hpf = zin.read("Contents/content.hpf").decode()
        secs = {n: zin.read(n).decode() for n in zin.namelist() if re.match(r"Contents/section\d+\.xml", n)}
        newdata, rename = {}, {}
        for it in re.findall(r"<opf:item [^>]*?/>", hpf):
            iid = re.search(r'id="([^"]+)"', it).group(1)
            href = re.search(r'href="([^"]+)"', it).group(1)
            if not href.startswith("BinData/"):
                continue
            raw = zin.read(href)
            im = Image.open(io.BytesIO(raw))
            buf = io.BytesIO()
            big = max(im.size) > MAX
            if href.lower().endswith(".bmp") and not big:
                im.save(buf, "PNG", optimize=True)
                nh = re.sub(r"\.bmp$", ".png", href, flags=re.I)
                hpf = hpf.replace(it, it.replace(f'href="{href}"', f'href="{nh}"').replace("image/bmp", "image/png"))
                rename[href] = nh
                newdata[nh] = buf.getvalue()
                print(f"{href}: BMP {len(raw)//1024}KB → PNG {len(newdata[nh])//1024}KB")
            elif big and re.search(r"\.(jpe?g|bmp)$", href, re.I):  # 큰 BMP = BMP 로 저장된 사진 → JPEG
                w, h = im.size
                s = MAX / max(w, h)
                im2 = im.convert("RGB").resize((round(w * s), round(h * s)), Image.LANCZOS)
                im2.save(buf, "JPEG", quality=90)
                if href.lower().endswith(".bmp"):
                    nh = re.sub(r"\.bmp$", ".jpg", href, flags=re.I)
                    hpf = hpf.replace(it, it.replace(f'href="{href}"', f'href="{nh}"').replace("image/bmp", "image/jpeg"))
                    rename[href] = nh
                    newdata[nh] = buf.getvalue()
                else:
                    newdata[href] = buf.getvalue()
                fx, fy = im2.size[0] / w, im2.size[1] / h
                for n, sec in secs.items():
                    def fix(m):
                        p = m.group(0)
                        p = re.sub(r'<hp:imgDim dimwidth="(\d+)" dimheight="(\d+)"/>',
                                   lambda d: f'<hp:imgDim dimwidth="{round(int(d[1]) * fx)}" dimheight="{round(int(d[2]) * fy)}"/>', p)
                        p = re.sub(r'<hp:imgClip left="(\d+)" right="(\d+)" top="(\d+)" bottom="(\d+)"/>',
                                   lambda c: (f'<hp:imgClip left="{round(int(c[1]) * fx)}" right="{round(int(c[2]) * fx)}" '
                                              f'top="{round(int(c[3]) * fy)}" bottom="{round(int(c[4]) * fy)}"/>'), p)
                        return p
                    secs[n] = re.sub(rf'<hp:pic [^>]*>(?:(?!</hp:pic>).)*binaryItemIDRef="{iid}".*?</hp:pic>', fix, sec, flags=re.S)
                print(f"{href}: {w}×{h} {len(raw)//1024}KB → {im2.size[0]}×{im2.size[1]} {len(buf.getvalue())//1024}KB")
        out = Path(tmp) / "b.hwpx"
        with zipfile.ZipFile(out, "w") as z:
            for i in zin.infolist():
                n = i.filename
                if n in rename:
                    zi = zipfile.ZipInfo(rename[n], i.date_time)
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(zi, newdata[rename[n]])
                    continue
                data = (hpf.encode() if n == "Contents/content.hpf" else
                        secs[n].encode() if n in secs else
                        newdata.get(n, zin.read(n)))
                z.writestr(i, data)
        rhwp("convert", str(out), dst)
    print(dst, Path(dst).stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
