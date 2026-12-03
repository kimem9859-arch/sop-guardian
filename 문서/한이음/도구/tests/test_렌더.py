import shutil
from pathlib import Path
import pytest
from 도구.렌더 import word_pdf, 쪽그림, 모아보기, PS

원본 = Path.home() / "project-docs/백업/한이음/01_개발보고서/원본·최종본/2026 한이음 드림업 개발보고서_최종.docx"


@pytest.mark.skipif(not Path(PS).exists(), reason="Windows Word 없음")
def test_word_pdf_는_1차와_같은_쪽수(tmp_path):
    src = tmp_path / "1차.docx"
    shutil.copyfile(원본, src)
    assert word_pdf(src, tmp_path / "1차.pdf") == 34


def test_쪽그림_모아보기(tmp_path):
    pdf = Path("/mnt/d/문서/카카오톡 받은 파일/2026 한이음 드림업 개발보고서_KCPS_최종.pdf")
    그림 = 쪽그림(pdf, tmp_path / "쪽")
    assert len(그림) == 34
    assert 모아보기(그림, tmp_path / "모아보기.png").exists()


def test_파워셸_출력_한국어_코드페이지도_읽는다():
    """한국어 Windows 의 PowerShell 오류는 CP949 로 온다 — UTF-8 로만 읽으면 오류 대신 해독 실패로 죽는다(2026-10-16)."""
    from 도구.렌더 import 출력_읽기
    assert 출력_읽기("파일이 손상되었습니다.".encode("cp949")) == "파일이 손상되었습니다."
    assert 출력_읽기("pages 34".encode("utf-8")) == "pages 34"


def test_엔진_고르기():
    from 도구.렌더 import 엔진_고르기
    assert 엔진_고르기(Path("a.pptx"), None) == "powerpoint"
    assert 엔진_고르기(Path("a.docx"), None) == "word"
    assert 엔진_고르기(Path("a.pptx"), "libre") == "libre"


@pytest.mark.skipif(not Path(PS).exists(), reason="Windows PowerPoint 없음")
def test_powerpoint_pdf_는_1차_제작설계서_55쪽(tmp_path):
    from 도구.렌더 import powerpoint_pdf
    src = tmp_path / "1차.pptx"
    shutil.copyfile(Path.home() / "project-docs/백업/한이음/02_제작설계서/원본·최종본/[서식2] 2026년_제작설계서_응용하드웨어 KCPS.pptx", src)
    assert powerpoint_pdf(src, tmp_path / "1차.pdf") == 55
