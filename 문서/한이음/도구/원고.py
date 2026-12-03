"""원고(md) → 블록 목록. 표기 = 융합프로젝트 계획서 원고 머리말의 기호를 개발보고서용으로 줄인 것.

  @키: 값                 표지 · 요약본 값(@프로젝트명 · @날짜 · @주제영역 · @기술분야 · @성과목표 · @요약.소개 · @요약.배경 · @요약.특장점 · @요약.기능 · @요약.기대효과)
  # Ⅰ. 제목              장           ## 1. 제목   절
  새 쪽                  바로 다음 절을 새 쪽 맨 위에서 시작하고 절 앞 빈 줄은 넣지 않는다(쪽 맨 위 빈 줄이 제목을 밀어 낼 때 · 2026-10-28)
  ### 제목               소제목(1) 2) 번호는 절마다 자동 — 원고에 번호를 쓰지 않는다 · 절 없이 쓰면 멈춤)
  #### ① 제목            항목
  - 글                  글머리        * 글   내어쓰기 글머리(「문제:」「해결:」처럼 머리말이 붙는 줄)
  !그림 파일 너비 | 제목    그림 + [그림 N] 제목(번호 자동 · 너비 = 본문 폭의 % · 「80」 「80%」 둘 다 됨)
  |표 2,3,5|             (열 비율 뒤 c = 굵게 · 가운데 · b = 「•」 글머리 — 예 |표 2c,5b|) 다음 줄부터 빈 줄 전까지 표 — 첫 줄 = 머리 행 · 칸 = " | " · ^ = 위 칸과 병합 · < = 왼쪽 칸과 병합 · " / " = 칸 안 줄바꿈 · {사진:파일} = 칸 안 사진({사진:파일 80} = 칸 너비의 80%)
  |틀표 14|              틀(1차 docx)의 14번째 표를 그대로 쓰고, 다음 줄부터 빈 줄 전까지 「옛 글 => 새 글」로 칸 글만 바꾼다(수행일정처럼 복잡한 표)
                         「칠 추진내용 => 7,9,10」 = 그 행의 달 칸을 노랗게(나머지 달은 지움 · 수행일정 막대) · 「칠 표시」 한 줄 = 1차에 없던 달은 주황(확인용)
                         「머리 2」 = 앞 2행을 머리 행으로(쪽이 넘어가면 다시 찍힘) · 「한 쪽」 = 표를 통째로 한 쪽에(쪽 끝에 머리만 걸리지 않게 · 사용자 2026-10-20)
  틀표 새 글의 「 / 」 = 같은 칸에 줄을 더함(「옛 => 옛 / 더할 줄」)
  |양식표 27|            --앞부분 양식(결과보고서 양식)의 27번째 표 — 틀표와 같은 줄을 쓴다(비워 둘 양식 칸 · 2026-10-24)
  틀표 · 양식표 「칸 2,3 => 글」 = 2행 3칸(1부터 · 세로 병합 칸도 한 칸으로 셈)의 글을 바꿈 — 빈 칸 채우기(2026-10-26)
  {빨강:글} · {지움:글}   검토 변경 표시 — 빨간 글자 · 빨간 취소선(문장 · 표 칸 · 작은 글씨 · 틀표 새 글 전체) · 확인 뒤 걷어 냄
                         「( | 비전 추론용 | ) => 」 처럼 「|」로 이어진 글 조각 여러 개를 한 번에(새 글은 첫 조각에 · 나머지는 비움)
  글 끝의 [^1]            위첨자 출처 번호 — 본문 괄호 출처 대신(사용자 2026-10-16)
  ※ [^1] 출처 글          절 아래 작은 글씨 출처 한 줄
  ※ - 조건                작은 글씨 머리 줄(예: ※ 측정 조건) 아래 들여 쓴 한 줄 — 조건마다 한 줄 · 마지막 줄 뒤는 띄움(사용자 2026-10-17)
  <!-- … -->             주석(여러 줄 가능)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


class 원고오류(ValueError):
    pass


@dataclass
class 블록:
    종류: str
    글: str = ""
    파일: str = ""
    너비: int = 0
    비율: list[int] = field(default_factory=list)
    칸서식: list[str] = field(default_factory=list)   # 열마다 "" · "c"(굵게 · 가운데) · "b"(「•」 글머리)
    행: list[list[str]] = field(default_factory=list)
    표번호: int = 0
    바꾸기: list[tuple[str, str]] = field(default_factory=list)
    칠하기: list[tuple[str, list[int]]] = field(default_factory=list)   # 틀표 행(추진내용 글) · 노랗게 칠할 달
    칠표시: bool = False                    # 틀표 「칠 표시」 — 1차에 없던 달을 주황으로(사용자 확인용)
    머리: int = 0                           # 틀표 「머리 N」 — 앞 N행이 머리 행
    한쪽: bool = False                      # 틀표 「한 쪽」 — 표를 통째로 한 쪽에
    양식: bool = False                      # |양식표 N| — 틀이 아니라 --앞부분 양식의 표
    칸: list[tuple[int, int, str]] = field(default_factory=list)   # 틀표 「칸 행,열 => 글」
    새쪽: bool = False                      # 절 — 앞에 「새 쪽」 줄이 있었음
    줄: int = 0


머리 = {1: "장", 2: "절", 3: "소제목", 4: "항목"}


def 읽기(본문: str) -> tuple[dict[str, str], list[블록]]:
    값: dict[str, str] = {}
    블록들: list[블록] = []
    줄들 = 본문.splitlines()
    i, 주석, 절안, 새쪽 = 0, False, False, False
    while i < len(줄들):
        n, s = i + 1, 줄들[i].rstrip()
        i += 1
        if 주석:
            주석 = "-->" not in s
            continue
        if s.lstrip().startswith("<!--"):
            주석 = "-->" not in s
            continue
        if not s.strip():
            continue
        if s.strip() == "새 쪽":
            새쪽 = True
            continue
        if m := re.match(r"^@([\w.]+):\s*(.*)$", s):
            값[m.group(1)] = m.group(2).strip()
        elif m := re.match(r"^(#{1,4}) (.+)$", s):
            종류 = 머리[len(m.group(1))]
            if 종류 == "장":
                절안 = False
            elif 종류 == "절":
                절안 = True
            elif 종류 == "소제목" and not 절안:
                raise 원고오류(f"{n}줄: 소제목 앞에 절(## …)이 없다")
            블록들.append(블록(종류, m.group(2).strip(), 줄=n, 새쪽=새쪽 and 종류 == "절"))
            새쪽 = False
        elif s.startswith("- "):
            블록들.append(블록("글머리", s[2:].strip(), 줄=n))
        elif s.startswith("* "):
            블록들.append(블록("내어쓰기", s[2:].strip(), 줄=n))
        elif s.startswith("※ "):
            t = s[2:].strip()
            if t.startswith("- "):                  # 「※ - 조건」 = 작은 글씨 머리 줄 아래 들여 쓴 한 줄
                블록들.append(블록("출처항목", t[2:].strip(), 줄=n))
            else:
                블록들.append(블록("출처", t, 줄=n))
        elif m := re.match(r"^!그림 (\S+) (\d+)%? \| (.+)$", s):
            블록들.append(블록("그림", m.group(3).strip(), 파일=m.group(1), 너비=int(m.group(2)), 줄=n))
        elif m := re.match(r"^\|표 ([\dcb,]+)\|$", s):
            토큰 = [re.fullmatch(r"(\d+)([cb]?)", x) for x in m.group(1).split(",")]
            if not all(토큰):
                raise 원고오류(f"{n}줄: 표 비율은 숫자 뒤에 c · b 만 붙일 수 있다 — {m.group(1)}")
            비율, 칸서식 = [int(t.group(1)) for t in 토큰], [t.group(2) for t in 토큰]
            행 = []
            while i < len(줄들) and 줄들[i].strip():
                칸 = [c.strip() for c in 줄들[i].strip().strip("|").strip().split(" | ")]
                if len(칸) != len(비율):
                    raise 원고오류(f"{i + 1}줄: 표 칸 수 {len(칸)} ≠ 비율 수 {len(비율)}")
                행.append(칸)
                i += 1
            if not 행:
                raise 원고오류(f"{n}줄: 표에 행이 없다")
            블록들.append(블록("표", 비율=비율, 칸서식=칸서식, 행=행, 줄=n))
        elif m := re.match(r"^\|(틀표|양식표) (\d+)\|$", s):
            바꾸기, 칠하기, 칠표시, 머리행, 한쪽, 칸 = [], [], False, 0, False, []
            while i < len(줄들) and 줄들[i].strip():
                if 줄들[i].strip() == "칠 표시":
                    칠표시, i = True, i + 1
                    continue
                if m2 := re.fullmatch(r"머리 (\d+)", 줄들[i].strip()):
                    머리행, i = int(m2.group(1)), i + 1
                    continue
                if 줄들[i].strip() == "한 쪽":
                    한쪽, i = True, i + 1
                    continue
                if " => " not in 줄들[i]:
                    raise 원고오류(f"{i + 1}줄: 틀표 바꾸기는 「옛 글 => 새 글」")
                a, b = 줄들[i].split(" => ", 1)
                if m3 := re.fullmatch(r"칸 (\d+),(\d+)", a.strip()):
                    칸.append((int(m3.group(1)), int(m3.group(2)), b.strip()))
                elif a.startswith("칠 "):
                    달 = [int(d) for d in re.findall(r"\d+", b)]
                    if not 달 or any(not 1 <= d <= 12 for d in 달):
                        raise 원고오류(f"{i + 1}줄: 틀표 칠하기는 「칠 추진내용 => 4,5,10」(1~12월)")
                    칠하기.append((a[2:].strip(), 달))
                else:
                    바꾸기.append((a.strip(), b.strip()))
                i += 1
            블록들.append(블록("틀표", 표번호=int(m.group(2)), 바꾸기=바꾸기, 칠하기=칠하기, 칠표시=칠표시, 머리=머리행, 한쪽=한쪽,
                              양식=m.group(1) == "양식표", 칸=칸, 줄=n))
        else:
            raise 원고오류(f"{n}줄: 알 수 없는 표기 — {s[:40]}")
    return 값, 블록들
