---
name: 융합프로젝트 최종 발표
description: 5월 연습 중간발표 HTML 의 포맷을 1920×1080 무대로 옮긴 발표 디자인 체계
colors:
  signal-red: "#D63027"
  signal-red-deep: "#B8241C"
  signal-green: "#2B8A3E"
  table-brown: "#6B4A3E"
  ember-orange: "#E85D2F"
  apricot-light: "#F4A261"
  paper-cream: "#FDF4ED"
  paper-cream-deep: "#FBE8D8"
  ink: "#2B2B2B"
  ash-gray: "#6B6B6B"
  sand-line: "#D8D2CC"
  white: "#FFFFFF"
typography:
  display:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "72px"
    fontWeight: 800
    lineHeight: 1.1
  headline:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "52px"
    fontWeight: 800
    lineHeight: 1.1
  title:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "36px"
    fontWeight: 700
  subtitle:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "30px"
    fontWeight: 700
  body:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "28px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "20px"
    fontWeight: 500
    letterSpacing: "0.1em"
  cite:
    fontFamily: "Pretendard, sans-serif"
    fontSize: "16px"
    fontWeight: 400
rounded:
  sm: "4px"
  md: "8px"
  lg: "12px"
  full: "50%"
spacing:
  xs: "9.6px"
  sm: "19.2px"
  md: "28.8px"
  lg: "38.4px"
  gap-sm: "15.36px"
  gap-md: "23.04px"
  gap-xl: "38.4px"
components:
  section-number:
    backgroundColor: "{colors.signal-red}"
    textColor: "{colors.white}"
    rounded: "{rounded.full}"
    size: "57.6px"
  card:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.lg}"
    padding: "{spacing.sm}"
  slide:
    backgroundColor: "{colors.paper-cream}"
---

<!-- impeccable document(scan) · 원본 = 참고/5월-최종.html · 글자 단계는 설계서 §4 나 하한(본문 28 · 주석 20 · 출처 16)에 맞춰 5월 값(본문 19.2px)에서 올린 것.
     ✋ 분위기 이름(North Star)·색 이름은 impeccable 이 사용자에게 묻는 단계를 건너뛰고 Claude 가 5월 파일에서 추정했다 — 관문 ① 에서 확인. -->

# Design System: 융합프로젝트 최종 발표

## Overview

**Creative North Star: "안전 신호등이 있는 작업 노트"** ✋

크림색 종이 위에 빨강과 주황이 경고 신호처럼 박히는 체계다. 바탕은 따뜻하고 조용한 크림(종이)이고, 눈길을 끌어야 하는 자리 — 절 번호 동그라미, 표지 왼쪽 판, 강조 띠, 진행 막대 — 만 빨강에서 주황으로 흐르는 그라데이션을 쓴다. 산업 안전(휴먼 에러 차단)이라는 주제를 색으로 말하되, 경고등을 남발하지 않고 한 장에 한두 곳에만 켠다.

화면은 1920×1080 무대에 고정되고 창 크기에 맞춰 통째로 확대·축소된다. 장마다 같은 머리(번호 동그라미 + 제목 + 영어 부제 + 오른쪽으로 사라지는 강조 선)가 위를 잡고, 본문은 여백 5% 안에서 짠다. 움직임은 부드럽게 떠오르는 등장(2.4초 · cubic-bezier(0.2, 0.8, 0.2, 1))이 기본이고, 인트로는 도형이 튕기는 물리 시뮬레이션, 표지는 좌우에서 밀려 들어오는 연출이다.

**Key Characteristics:**
- 크림 바탕 + 빨강·주황 신호색 두 가지(그 밖의 색은 회색 계열뿐)
- 모든 장에 같은 제목 머리 · 오른쪽 아래 쪽 번호
- 흰 카드 + 아주 옅은 빨강 그림자 + 윗변 주황 띠
- 둥근 모서리 12px(카드) · 8px(작은 칸) · 원(번호)
- 등장은 부드럽게 떠오름 · 장식 원이 모서리에서 천천히 떠다님

## Colors

따뜻한 종이색 위에 경고 신호 두 색을 올린 팔레트다.

### Primary
- **Signal Red** (`signal-red`): 24px 보다 작은 강조 글자(영어 부제 · 목차 하위 번호 — 크림 바탕 대비 4.5:1), 강조 숫자, Q&A 큰 글자, 표지 왼쪽 판의 중심색. 「멈춰 봐야 할 곳」에만.
- **Signal Red Deep** (`signal-red-deep`): 빨강 그라데이션의 어두운 끝(표지 왼쪽 판 가장자리 · Q&A 글자 아래쪽) · 장 머리의 영어 부제(20px · 크림 바탕 대비 5.85:1 — Signal Red 는 4.49:1 로 4.5 에 모자라 바꿈 · 2026-10-02 전체 검토).

### Secondary
- **Ember Orange** (`ember-orange`): 제목 머리 번호 동그라미 바탕, 카드 윗변 띠, 큰 글자(표지 부제), 진행 막대 끝. 작은 글자에는 쓰지 않는다(크림 바탕 대비 3.2:1).
- **Apricot Light** (`apricot-light`): 목차 항목 왼쪽 선 같은 옅은 구분선.

### Neutral
- **Paper Cream** (`paper-cream`): 모든 장의 바탕.
- **Paper Cream Deep** (`paper-cream-deep`): 모서리 장식 원, 아이콘 칸 바탕, 자리 표시 그라데이션.
- **Ink** (`ink`): 제목과 본문 글자.
- **Ash Gray** (`ash-gray`): 보조 설명, 출처 글자.
- **Sand Line** (`sand-line`): 가는 구분선.

### Named Rules
**The Two Signals Rule.** 신호색은 빨강·주황 둘뿐이다. **표 머리(사용자 선택 2026-10-02)** — 표 머리는 빨강 채움 대신 짙은 갈색 `table-brown`(#6B4A3E · 흰 글자 7.85:1)을 쓴다. 빨강은 「즉시 차단」 같은 위험 · 차단 표시에만 남긴다. **예외(사용자 요청 2026-10-02)** — 초록 `signal-green`(#2B8A3E · 크림 대비 4.0)은 판정 흐름의 「정답 버튼」 화살표 · 범례에만 쓴다(타워램프 녹과 같은 뜻). 파랑·초록·보라 같은 새 색은 넣지 않는다(인트로 도형의 여러 색은 5월 연출 그대로 두는 예외).
**The Quiet Paper Rule.** 바탕은 늘 크림이다. 흰색은 카드 안에만 쓴다.

## Typography

**Display Font:** Pretendard (with sans-serif)
**Body Font:** Pretendard (with sans-serif)

**Character:** 한 글꼴(Pretendard)의 굵기 차이로만 위계를 만든다. 제목은 800 으로 단단하게, 본문은 400 으로 담백하게. 라틴 글자는 Pretendard 안의 Inter 계열 글리프를 쓴다.

### Hierarchy
- **Display** (800, 72px, 1.1): 표지·간지의 큰 제목.
- **Headline** (800, 52px, 1.1): 장 제목(간결한 주제어).
- **Title** (700, 36px): 카드 제목, 절 번호 동그라미 안 숫자.
- **Subtitle** (700, 30px): 표지 부제·과목명 같은 둘째 제목.
- **Body** (400, 28px, 1.5): 본문 구절. 발표장 뒷자리 기준 하한.
- **Label** (500, 20px, letter-spacing 0.1em): 영어 부제, 쪽 번호, 표·차트 칸 글자, 사진 설명.
- **Cite** (400, 16px): 부록 출처 목록만.

### Named Rules
**The Floor Rule.** 본문 28px · 라벨 20px · 출처 16px 밑으로 내리지 않는다. 넘치면 글자를 줄이지 말고 장을 나눈다.

## Layout

1920×1080 고정 무대. 장마다 머리 영역(위 3% · 좌우 5% 여백)과 본문 영역(좌우 5% · 아래 4%)으로 나뉜다. 간격은 5월 비율 단계(9.6 · 19.2 · 28.8 · 38.4px)와 틈 단계(15.36 · 23.04 · 38.4px)를 쓴다. 표지는 왼쪽 38% 빨강 판 + 오른쪽 크림 판의 좌우 분할이다. 모서리 장식 원(오른쪽 위 268.8px · 왼쪽 아래 192px)이 바탕에 깔린다.

## Elevation & Depth

평평한 종이 위에 카드만 살짝 뜨는 방식이다. 카드는 아주 옅은 빨강 그림자로만 뜨고, 무대 전체는 어두운 바깥 배경(#1a1a1a) 위에 깊은 그림자로 놓인다.

### Shadow Vocabulary
- **Card** (`box-shadow: 0 2px 12px rgba(214,48,39,0.08)`): 흰 카드 · 사진 카드 · 부록 카드.
- **Stage** (`box-shadow: 0 20px 60px rgba(0,0,0,0.4)`): 무대(슬라이드) 자체.

## Shapes

카드 12px · 작은 칸 8px · 태그 4px · 번호는 완전한 원. 강조는 **3px 띠**로 한다 — 카드 윗변 주황 띠, 목차 항목 왼쪽 연주황 선, 제목 오른쪽으로 사라지는 그라데이션 선. (impeccable 검출기는 이 띠를 「AI 티」로 지적하지만 5월 포맷의 정체성이라 유지한다.)

## Components

### Section Header
- 주황 원(57.6px) 안에 흰 절 번호(36px · 800) → 제목(52px · 800 · 먹색) → 그 아래 영어 부제(20px · 빨강 · 자간 0.1em) → 오른쪽 끝까지 주황에서 투명으로 사라지는 3px 선.
- 등장: 왼쪽에서 밀려 들어옴(2.7초, 0.45초 뒤).

### Cards / Containers
- **Corner Style:** 12px
- **Background:** 흰색
- **Shadow Strategy:** Card
- **Border:** 윗변 주황 3px
- **Internal Padding:** 19.2px(작은 카드) · 28.8px(큰 카드)

### Photo Card
- 큰 사진(화면 절반 이상)은 확대 없음 — 청중에게 이미 보인다(설계서 §9 ④). 한 장에 여러 장을 작게 넣은 사진 카드에만 `data-zoom` — 넘기기 키가 그 사진마다 [확대 → 복구] 를 한 단계씩 진행한 뒤 다음 장으로 간다(파워포인트 애니메이션처럼). 확대 = 화면 가운데 창의 82% · 뒤는 어두워짐. 클릭 · Esc · 바깥 클릭으로도 열고 닫는다.

### 배치 부품 (개정 2026-10-01 · 설계서 §9 — 한 장 주인공 하나)
- **사진 한 장** `.hero`(+`.tall` 세로 사진 · `.flip` 좌우 바꿈) — 사진(`.shot`)이 무대 절반 이상 · 옆 칸에 한 줄 주장(`.claim` 44px) + 구절(`.say` · 1px 줄 · 위험 구절만 빨간 줄). 생성형 이미지는 `.ai-mark`「생성형 AI로 제작」.
- **사진 격자** `.split` + `.grid4`/`.grid2` — 작은 사진 카드마다 `data-zoom`(스페이스 확대) · 설명은 주석 크기.
- **큰 숫자** `.num-stage` — 카드 없이 무대에 숫자(`.n` 200px · 빨강은 위험 뜻일 때만) · 전 값은 회색 `.n-from` · 조건은 `.n-cond`. 여러 숫자는 `.n-row`.
- **인용** `.quotes` — 카드 대신 가는 세로줄로 나눈 시간순 띠 · 날짜는 큰 주황 글자.
- **도식** `.chain` + `.node`(+`.key` 주황 테 · `.risk` 빨간 테) + 화살표 `.to`(CSS 선 · `.both` · `.up` · `.risk`) — 유니코드 화살표 쓰지 않음.
- 지침과 5월 포맷이 부딪힌 곳은 `검수/디자인-지침.md`(git 제외).

### Cover
- 왼쪽 판: 빨강 그라데이션 + 오른쪽 끝 주황 세로 띠 · 과목명 → 흰 원 안 「4조」 → 학과 → 지도교수·학년 → 세로쓰기 팀원 이름.
- 오른쪽 판: 크림 · 주황 해시태그 띠 → 큰 제목 → 짧은 주황 선 → 주황 부제 · 아래 학교 이름.

### Navigation
- 위 3px 진행 막대(주황→빨강) · 아래 가운데 도움말 알약(처음 4초 · H 로 다시) · 키보드 →/← 등 · 화면 왼쪽 30%/오른쪽 30% 클릭으로 넘김 · F 전체 화면.

## Do's and Don'ts

### Do:
- **Do** 장 제목은 간결한 주제어로 쓴다(예: 배경 및 필요성 · SW 파이프라인 · HW 설계).
- **Do** 신호색은 한 장에 한두 곳에만 쓴다(The Two Signals Rule).
- **Do** 카드는 흰 바탕 + Card 그림자 + 윗변 주황 3px 로 통일한다.
- **Do** 글자는 The Floor Rule 을 지킨다.

### Don't:
- **Don't** 새 색·새 글꼴·새 효과를 사용자 확인 없이 넣는다.
- **Don't** 5월 내용용 클래스 이름(`kpi-card` 등)을 다시 쓴다.
- **Don't** 넘치는 글을 글자 크기로 욱여넣는다 — 장을 나눈다.
