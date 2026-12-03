# 국내 IT 기업 테크 컨퍼런스 발표(2024–2026)의 장표 디자인과 스토리텔링

> **조사 방법과 표기 규칙 (먼저 읽기)**
> - **[직접 관찰]** = YouTube 공식 채널 영상의 자동 스토리보드(10초 간격, 320×180 프레임)를 내려받아 몽타주로 만들어 직접 본 것. 핵심 프레임은 2배 확대해 글자를 재확인했다. 저해상도라 **작은 글씨·수치는 틀릴 수 있으며**, 그런 곳은 "(저해상도 판독)"으로 표시했다. 인용 링크의 `&t=`는 해당 프레임 시각이다.
> - **[설명 기반]** = 블로그·후기·공식 글에 적힌 내용(직접 보지 않음).
> - 직접 본 발표 12편: 토스 SLASH 24 3편, 2024 당근 테크 밋업 2편, 우아콘 2024 2편, if(kakaoAI)2024 1편, kakao tech 2025 AI 코딩 에이전트 1편, 팀네이버 DAN 24 1편, SDC24 Korea 1편, LY Tech-Verse 2026 1편.
> - "kakao tech 2025 AI 코딩 에이전트" 발표([VdElizwWE4s](https://www.youtube.com/watch?v=VdElizwWE4s))는 kakao tech 채널에 약 1년 전 올라왔고, 장표 안 로드맵에 25.03~25.07이 적혀 있어 2025년 발표로 본다. if(kakao)25 세션인지는 **확인하지 못했다**.
> - 발표 PDF 원본은 한 건도 받지 못했다. if(kakao)·우아콘·당근 사이트는 JS 렌더링이라 PDF 링크를 찾지 못했고, Speaker Deck 검색도 결과가 없었다(Gaps 참조). 그래서 관찰은 모두 **영상 속 장표**에 기반한다.

---

## Q1. 각 컨퍼런스 장표는 어떤 시각 체계를 쓰는가(배경·글자 크기·텍스트 양·일러스트·모션·코드/도식 스타일)?

### Takeaway
2024–2026 국내 테크 컨퍼런스 장표는 거의 모두 **"검정 전면 배경 + 흰 글씨 + 브랜드색 강조 1개"** 체계를 쓴다(토스=청록, 카카오=노랑, 당근=주황+파랑 간지, LY=초록, 우아콘=여러 네온색). 흰 배경은 이번에 본 것 중 SDC24 Korea 한 곳뿐이었다. 강조색은 장식이 아니라 **"지금 봐야 할 곳"**을 가리키는 데만 쓴다.

### Cited Findings
**토스 SLASH 24 (오프라인, COEX)** — [직접 관찰]
- 세 발표 모두 같은 틀을 쓴다. 검정 전면 배경, 우상단에 작은 `SLASH 24` 로고, 표지는 왼쪽 정렬 굵은 제목 두 줄 + 이름·소속 작은 글씨. 영상은 장표(왼쪽 약 2/3)와 연사 카메라(오른쪽 약 1/3)를 합성해 편집했다. — [SSE 발표 0:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=0s), [ClickHouse 발표 0:00](https://www.youtube.com/watch?v=8P2OL7cwFEU&t=0s), [오프라인 결제 발표 0:00](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=0s)
- 강조색은 **청록(cyan) 하나**다. 도식 박스는 짙은 회색, "새로 도입한 부분"만 청록으로 칠한다(Polling 구조 → Push Layer 도입). — [SSE 1:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=80s) → [SSE 2:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=140s)
- 본문 슬라이드는 왼쪽 위 작은 제목(예: "SSE", "broadcasting", "Redis pub/sub", "성능 테스트", "TO-BE", "정리") + 도식 하나가 기본이다. 글은 대부분 3줄 이하다. — [SSE 4:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=240s), [SSE 18:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=1100s)
- 도구 소개는 **로고 한 개만 화면 가운데**(kafka), 또는 **단어 하나만**("NATS") 놓는다. — [SSE 12:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=740s), [SSE 14:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=840s)
- 문장 안 핵심어만 청록 또는 빨강으로 칠한다. 예: "유선으로 연결되는 경우 시리얼포트(RS-232)로 통신 / 물리적 간섭으로 인한 **데이터 유실**, 누락 가능성 존재"에서 '데이터 유실'만 빨강. 아래에 빨강·청록으로 꼬인 케이블 아이콘이 붙는다. — [오프라인 결제 13:20](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=800s)
- ClickHouse 발표는 불릿 4–6줄짜리 슬라이드도 섞여 있다. 그때도 핵심 문장 한 줄만 청록으로 칠한다. — [ClickHouse 3:40](https://www.youtube.com/watch?v=8P2OL7cwFEU&t=220s)

**2024 당근 테크 밋업** — [직접 관찰]
- 본문은 검정 배경이다. **목차·연사 소개·챕터 간지는 전면 로열블루**로 바꿔 구간을 끊는다(예: "1 문제의식", "2 기존 해결방안"). 강조는 당근 주황이다. — [LLM 업자탐지 발표 1:30 목차](https://www.youtube.com/watch?v=UGjRhqZygHg&t=90s), [2:00 간지](https://www.youtube.com/watch?v=UGjRhqZygHg&t=120s)
- 표지 제목을 발표 주제(사기 판매글 말투)에 맞춰 "ㅎㅖ어져서 팝니ㄷr ☆"처럼 장난스럽게 썼다. — [LLM 발표 0:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=30s)
- 아이콘 시스템 발표는 자사 3D 브랜드 일러스트(당근, 도구 아이콘을 원 안에 배치)로 "문제" 슬라이드를 만들었다. 해결책은 로고 세 개를 나란히 둔 한 장(피그마 플러그인·npm 아이콘 생성기·아이콘 패키지)으로 보였다. — [아이콘 발표 17:00](https://www.youtube.com/watch?v=34nhOoRYMmc&t=1020s), [5:30](https://www.youtube.com/watch?v=34nhOoRYMmc&t=330s)
- 마지막 장은 "E.O.D" 한 단어와 당근 로고뿐이다. — [LLM 발표 29:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1770s)

**우아콘 2024** — [직접 관찰]
- 회색 방송 프레임 안에 검정 장표, 왼쪽 위에 연사 PIP를 둔다. 장표 왼쪽 위에는 작은 알약 모양 **현재 파트 표시(breadcrumb)**가 있다. — [추천모델 발표 1:20](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=80s), [14:00](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=840s)
- 도식 색이 토스보다 많다(노랑·분홍·초록·주황·청록). 🤔 이모지 한 개 + "이게 과연 최선일까...?"만 있는 슬라이드와 캐릭터 일러스트가 나온다. — [추천 14:00](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=840s), [19:20](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=1160s), [28:40](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=1720s)
- 로봇 추론 최적화 발표는 노랑(기준)·파랑/분홍(비교) 막대와 색칠한 숫자 행렬로 개념을 설명한다. — [로봇 발표 7:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=440s), [32:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=1960s)

**if(kakaoAI)2024 / kakao tech 2025** — [직접 관찰]
- 검정 + **카카오 노랑 하나**. 제목은 왼쪽 위 굵은 흰 글씨다. 파이프라인은 선 아이콘(Human, LLMs, SFT, DPO)으로 그린다. — [LLM 발표 8:00](https://www.youtube.com/watch?v=I94RXaNCuIc&t=480s)
- 도입부에 "LLM"과 "Service" 두 단어만 크게 좌우로 놓아 발표의 긴장 축을 세운다. — [LLM 발표 1:20](https://www.youtube.com/watch?v=I94RXaNCuIc&t=80s)
- 2025 AI 코딩 에이전트 발표도 같은 검정+노랑이다. 핵심 한 문장을 크게 쓰고 키워드만 노랑으로 키운다("생산성 2배 / "그 이상의 **가능성**을 발견하다.""). — [에이전트 발표 12:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=720s)
- 텍스트 밀도는 높은 편이다. 평가표 전체, 인터뷰 인용 여러 줄을 한 장에 넣은 슬라이드가 많다. — [LLM 발표 16:00](https://www.youtube.com/watch?v=I94RXaNCuIc&t=960s), [에이전트 34:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=2040s)

**팀네이버 DAN 24 (Creative Highlight Session)** — [직접 관찰]
- 초대형 와이드 LED 무대용 **키노트형**이다. 한 장에 한 문장("긴 문장형으로 질문하는 방식은 변화했지만 대화형으로 이어서 질문하는 방식은 아직 어색하다." — 저해상도 판독)만 둔다. 검정 위에 휴대폰 목업을 비스듬히 띄우고, 그라데이션 구, 영화 스틸 같은 문화 이미지("생성형 AI의 등장")를 쓴다. 영상은 연사 클로즈업과 무대 전경 사이를 자주 오간다. — [DAN24 검색 인터페이스 4:20](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=260s), [6:40](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=400s), [7:40](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=460s), [10:20](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=620s)
- 기능 이름만 브랜드 초록 글씨로 띄운 슬라이드("AI Briefing")가 있다. 마지막은 흰 배경 "DAN24" 엔드카드다. — [11:40](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=700s), [15:20](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=920s)

**SDC24 Korea (삼성)** — [직접 관찰]
- 이번 표본에서 유일한 **흰 배경** 기업형 템플릿이다. 상단에 작은 헤더, 우측에 사전 녹화한 착석 연사 PIP. 간지는 남색 + 빨간 사선 장식("02 Real-World Use Cases"). 사례 슬라이드마다 **제품 사진 + 모델 구조도(파랑/청록 블록)**를 짝지어 넣었다. — [Sound 인식 발표 0:40](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=40s), [2:40](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=160s), [9:40](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=580s)

**LY Tech-Verse 2026** — [직접 관찰] ⚠️ 연사가 일본 LY 본사 소속이고 장표도 영어다. 채널이 제목만 한국어로 달았다. **엄밀히는 국내 발표가 아니므로 참고용.**
- 검정 + LINE 초록. 헤드라인이 대부분 질문형이다("What is Confidential VM?", "Why can client trust Attestation Report?"). — [CVM 발표 4:00](https://www.youtube.com/watch?v=qe6feWN5F0Q&t=240s)

**공식 브랜딩 맥락** — [설명 기반]
- SLASH 21–23은 3D 그래픽 키비주얼을 썼다. SLASH 23은 캐릭터 2D 애니메이션 오프닝을, SLASH 24는 "No Limit" 주제의 클라이밍 콘셉트를 오프닝 필름·웹·현장·굿즈에 일관 적용했다. — [토스피드: SLASH 4년의 여정](https://toss.im/tossfeed/article/slash-four-year-journey)
- 카카오는 연사에게 표지·목차·간지·내지·아이콘이 든 **발표 템플릿**을 준다(2022 기준). — [카카오페이 if(kakao) 발표 준비 과정](https://tech.kakaopay.com/post/ifkakao2022-kakaopay-dr-02/) *(2022, 구자료)*

### Inferences
- 같은 행사 안에서 표지·헤더·강조색이 똑같다(토스 3편, 우아콘 2편, 당근 2편). 행사가 **공통 템플릿**을 배포하는 것으로 보인다. 카카오는 이를 명시했다.
- 이 조합이 거의 표준이다: **검정 배경 + 흰 글씨 + 강조색 1개(의미 고정)**. SOP 가디언 덱의 크림+빨강/주황은 밝은 쪽 예외에 가깝다. 크림을 유지하려면 적어도 ① **빨강 = "위반·차단"에만** 쓰고 ② 초점은 별도의 한 색(예: 청록 계열)으로 잡는다. 도식·데모 구간만 검정 "무대"로 바꾸는 혼합안도 가능하다. 당근이 본문 검정 + 간지 파랑으로 구간을 나눈 방식이 그 선례다.
- "사람이 만든 듯한 표현력"은 화려한 장식에서 나오지 않는다. 이번 표본에서 그 인상을 만든 것은 **발표마다 다른 소품**이었다. 토스는 꼬인 케이블·불꽃·Wi-Fi 끊김 아이콘, 당근은 사기글 말투 제목, 우아콘은 🤔 이모지, 카카오는 두 단어 대비를 썼다.

### Gaps
- 모션(전환 애니메이션)은 10초 간격 스토리보드로는 판별할 수 없다. 점진적 빌드는 보였지만 이동 애니메이션인지 컷 전환인지는 확인하지 못했다.
- 글꼴명(토스 Product Sans / Pretendard 등)은 확인할 출처를 찾지 못했다.
- NHN FORWARD는 YouTube 검색에서 "NHN FORWARD 22"(2022)가 최신이었다. 2023년 이후 개최 여부는 확인하지 못했다(구자료라 제외).
- DEVIEW가 DAN으로 통합됐다는 내용은 검색 요약에만 나왔고 원문으로 확인하지 못했다.

---

## Q2. 기술 시스템을 단계적으로 어떻게 설명하는가(점진적 도식, 한 부품 확대, 데이터 흐름, 전/후, 문제→시도→실패→해결)?

### Takeaway
가장 흔한 문법은 두 가지다. **"같은 도식을 여러 장 반복하며 한 부분씩 색을 바꾸는 점진적 빌드"**, 그리고 **"TRY 1 → 한계 → TRY 2 → 한계 → TRY 3"처럼 실패를 명시하는 서사**다. 챕터 사이는 **가운데 정렬 질문 한 줄**로 넘긴다.

### Cited Findings
**점진적 빌드 / 한 부분 강조** — [직접 관찰]
- 토스 SSE: 기존 Polling 아키텍처(Client → Polling 3s → Aggregation API → Resource Layer)를 먼저 보여 준다. 다음 장들에서 같은 배치를 유지한 채 Push Layer와 이벤트 박스만 청록으로 켜 간다(1:20→1:40→2:00→2:20, 20초마다 한 단계). — [1:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=80s), [2:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=140s)
- 토스 SSE: SSE 흐름도도 4:00→5:00 사이 단계별로 박스가 붙는다. — [4:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=260s), [5:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=300s)
- 우아콘 로봇 발표: 양자화 개념을 **숫자 3×3 행렬 하나**로 설명한다. 같은 행렬로 "Range Mapping → Rounding → Clipping" 세 단계를 한 장씩 진행하고, 바뀌는 칸을 색칠한다. — [7:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=440s), [8:00](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=480s), [9:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=560s)
- 우아콘 로봇 발표: 먼저 TensorRT 최적화 4가지(Quantization, Layer/Tensor Fusion, Kernel Auto Tuning, DLA)를 목록으로 예고한다. 이어 각각을 챕터로 풀고, 끝의 "마치며…"에서 같은 4개를 다시 나열한다. — [6:00](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=360s), [34:00](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=2040s)
- 우아콘 로봇 발표: 모델 변환 경로를 **로고 3개와 화살표**(PyTorch → ONNX → TensorRT)로만 표현했다. — [4:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=280s)
- LY: 같은 보안 구조도를 10장 넘게 반복하며 "소프트웨어가 변조되면?", "공격자가 Attestation Report를 재사용하면?" 같은 **공격 시나리오별로 빨간 표시만 바꾼다**(위협 워크스루). — [8:30](https://www.youtube.com/watch?v=qe6feWN5F0Q&t=510s), [10:00](https://www.youtube.com/watch?v=qe6feWN5F0Q&t=600s)
- 당근 아이콘 발표: 요구사항 3개 옆에 해결 도구 로고(Sanity·Figma·Webhook+Cloudflare)를 "="로 붙인다. 초반에 낸 요구사항이 **체크리스트처럼 하나씩 풀리는** 구조다. — [27:00](https://www.youtube.com/watch?v=34nhOoRYMmc&t=1620s)

**실패를 드러내는 서사** — [직접 관찰]
- 당근 LLM 발표: 목차부터 "1. 문제의식 → 2. 기존 해결방안 → 3. 새로운 해결방안 → 4. 성과 → 5. 결론"이다. 3장 안에서 "TRY 1: Few-Shot Classification → 한계점 → TRY 2: Zero-Shot → 한계점 → TRY 3: Zero-Shot with Auto-Generated Prompt"로 시도마다 한계 슬라이드를 따로 둔다. — [1:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=90s), [17:00](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1020s), [19:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1170s)
- 토스 SSE: 장애 부분을 **도식 위 불꽃 아이콘**으로 표시한다(FCM 서버 옆 🔥). 이어 kafka → Redis pub/sub → NATS 후보를 차례로 검토한다. — [11:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=660s), [12:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=740s), [14:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=840s)
- 토스 오프라인 결제: 끊기는 Wi-Fi를 빨간 사선 Wi-Fi 아이콘으로, 브로드캐스트 탐색을 "196.128.90.xxx(0~255) 256번의 호출" 부채꼴 점 도식(빨간 점 1개 → 청록 점 여러 개)으로 보여 준다. — [15:40](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=940s), [16:00](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=960s)
- 우아콘 2022 비하인드: 연사들이 프로젝트의 고군분투·시행착오·실패 교훈 같은 **작은 에피소드도** 나누도록 권장받았다. — [우아한형제들 기술블로그: 우아콘2022 비하인드](https://techblog.woowahan.com/9524/) *(2022, 구자료, [설명 기반])*
- 우아콘 2025 소개글은 "우아콘은 단지 기술을 '어떻게'가 아니라, '왜' 그렇게 했는지를 나누는 자리"라고 밝힌다. — [우아한형제들 기술블로그: WOOWACON 2025](https://techblog.woowahan.com/24289/) [설명 기반]

**질문으로 넘기는 전환** — [직접 관찰]
- 토스: 도식 사이에 가운데 정렬 질문 한 줄을 끼운다. "하지만 유저별은 어떻게..? 개인화된 데이터를 이용한 이벤트 푸쉬는..?"(SSE 7:20), "더 나은 구조는 없을까?"(ClickHouse 3:00), "어떻게 하면 이런 복잡한 코드를 **안전**하고 **확장성** 있게 만들 수 있을까요?"(오프라인 결제 18:40, 키워드 청록). — [SSE 7:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=440s), [ClickHouse 3:00](https://www.youtube.com/watch?v=8P2OL7cwFEU&t=180s), [오프라인 18:40](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=1120s)
- 당근: "아이콘을 어떻게 개발단으로 옮길 수 있을까?" 질문 슬라이드로 1장을 연다. 끝의 "Recap"에서 같은 질문("피그마에 존재하는 아이콘을 개발단에 배포하고 유지할 수 있을까")을 다시 띄워 수미상관을 만든다. — [4:30](https://www.youtube.com/watch?v=34nhOoRYMmc&t=270s), [28:30](https://www.youtube.com/watch?v=34nhOoRYMmc&t=1710s)
- 우아콘: 🤔 이모지 + "이게 과연 최선일까...?"로 다음 개선 단계를 연다. — [추천 14:00](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=840s)
- 카카오 2025 에이전트 발표: 전체를 네 개의 질문 챕터로 짰다. "The Spark: 우리는 왜 이 실험을 시작했는가? / The Experiment: 우리는 무엇을 어떻게 실험했는가? / The Discoveries: 우리는 무엇을 발견했는가? / The Meaning". 소제목도 "Q. AI 도구 없이 개발 가능한가?"처럼 설문 질문을 그대로 헤드라인으로 쓴다. — [1:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=60s), [14:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=840s)

**진행 위치 표시** — [직접 관찰]
- 카카오 LLM 발표: "LLM as Data Extractor / as General Chat Bot / as Agent" 세 줄 중 현재 항목만 밝히고 나머지는 흐리게 둔다. — [9:20](https://www.youtube.com/watch?v=I94RXaNCuIc&t=560s)
- LY: 중반에 목차를 다시 띄우고 현재 항목을 초록으로 칠한다. — [1:30](https://www.youtube.com/watch?v=qe6feWN5F0Q&t=90s), [16:30](https://www.youtube.com/watch?v=qe6feWN5F0Q&t=990s)
- 우아콘: "Part 1~4" 알약 라벨로 목차를 만들고 매 장 왼쪽 위에 현재 파트를 표시한다. — [추천 1:20](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=80s)

**하드웨어가 있는 시스템의 도입** — [직접 관찰]
- 토스 오프라인 결제: 첫 1분을 **단말기 실물 사진 3장**(매장에서 손님이 결제하는 장면)으로 연다. — [0:20](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=20s)
- 우아콘 로봇: "배민이 로봇을?" 배달로봇 사진 다음에 **로봇 카메라 시점의 보도 영상 프레임**을 보여 주고, "험난한 배달 환경"으로 넘어간다. — [0:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=40s), [1:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=80s)
- 우아콘 로봇: "로봇을 위한 컴퓨터, 엣지 디바이스 NVIDIA Jetson Orin NX 16GB" 사양표 뒤에 A100과의 비교를 놓아 **엣지 제약**을 수치로 세운다. 다음 장이 "엣지 디바이스를 제대로 사용하려면?" 질문이다. — [2:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=160s), [3:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=200s), [4:00](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=240s)
- SDC24: 사례마다 "제품 사진(버즈·세탁기·반려동물 기기) + 모델 구조도 + (연도)"를 한 장에 넣어 기술이 제품에 들어간 모습을 보인다. — [3:00](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=180s), [9:40](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=580s)

### Inferences
- SOP 가디언에 바로 옮길 수 있는 문법 여섯 가지.
  - ① **실물로 연다.** 스마트글라스 1인칭 영상이나 PECVD 콘솔 버튼 사진으로 시작한다(토스 단말기, 우아콘 로봇 시점).
  - ② **엣지 제약을 사양표로 세운다.** Pi 5 + Hailo 대 데스크톱 GPU(우아콘 Jetson 대 A100).
  - ③ **변환 경로를 로고와 화살표로.** `.pt → ONNX → Hailo DFC → .hef`(우아콘 PyTorch→ONNX→TensorRT).
  - ④ **전체 구조도 하나를 고정하고 한 부분씩 강조색으로 켠다.** 카메라 → 검출 → 순서 FSM → 차단 순서로 진행한다(토스 SSE).
  - ⑤ **순서 위반을 같은 도식 위 빨간 표시로 재현한다**(LY 위협 워크스루, 토스 불꽃 아이콘).
  - ⑥ **시도마다 한계 장을 둔다**(당근 TRY 1/2/3).
- "원인 오진 → 실측 → 진짜 원인" 같은 개발 일화는 당근·토스식 실패 서사와 잘 맞는다. 다만 수치는 정본을 확인한 뒤 써야 한다.
- 챕터 전환은 질문 한 줄로 충분하다. 크림 배경에서도 쓸 수 있고, 텍스트 카드 연속보다 리듬이 생긴다.

### Gaps
- 확대(zoom-in) 애니메이션, 데이터가 흐르는 애니메이션 여부는 10초 간격 스토리보드로 판별하지 못했다. 정지 프레임상으로는 "같은 도식 반복 + 색 변화"만 확인된다.

---

## Q3. 지표와 결과는 어떻게 보여 주는가(큰 숫자 한 장, 주석 차트, 비교)?

### Takeaway
결과 슬라이드에는 네 가지 패턴이 반복된다. **① 가운데 한 줄 결과 문장, ② 기존(회색/노랑) 대 신규(브랜드색) 막대를 한 장씩 추가, ③ 도넛 가운데 큰 %, ④ 차트 위 "도입 시점" 세로선 + 추세 화살표.** 수치 옆에는 거의 항상 변화량(→, −15.1%)을 붙인다.

### Cited Findings
- **가운데 한 줄 결과**: 토스 "Android/iOS 토스 포스 출시까지 / **1개월 소요**". 검정 화면에 두 줄만 있다. — [오프라인 결제 10:00](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=600s) [직접 관찰]
- **전→후를 한 줄로**: 토스 "Electron vs WebView Bundle" 가로 막대 두 개 아래에 "다운로드 크기 100MB 이상 → 5MB 이내 / 배포 속도 20분 → 1분 이내"(저해상도 판독). — [오프라인 결제 5:00](https://www.youtube.com/watch?v=wMKmr6AwEjk&t=300s) [직접 관찰]
- **막대를 한 장씩 추가**: 토스 "성능 테스트". 첫 장은 기존안 노란 막대 하나, 몇 분 뒤 같은 차트에 새 안(NATS) 청록 막대를 더해 차이를 보여 준다. — [SSE 13:40](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=820s) → [16:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=980s) [직접 관찰]
- **우리 것만 브랜드색**: 카카오 "Formatting 평가"에서 비교 모델(GPT-4-Turbo 등)은 회색, 자사 최종 모델만 노랑이다. 2025 에이전트 발표의 도넛도 "독립적인 에이전트" 같은 핵심 조각만 노랑이고 나머지는 회색 단계다. — [LLM 8:40](https://www.youtube.com/watch?v=I94RXaNCuIc&t=520s), [에이전트 21:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=1260s) [직접 관찰]
- **도넛 중앙에 큰 %**: 카카오 "Q. AI가 작성한 코드 비율은?" 도넛 중앙에 "절반 이상 AI가 작성 응답률 **72%**", "Q. AI 코딩 에이전트는 당신에게 어떤 존재에 가장 가깝습니까?"에 "**55%** 유능한 동료 이상". — [에이전트 18:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=1080s), [21:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=1260s) [직접 관찰]
- **동그라미 안 큰 숫자**: 우아콘 "Content-based 인코더 학습 결과"에서 원 안에 "99.5% Accuracy"를 넣고 아래에 평가 Task를 설명한다. — [추천 28:00](https://www.youtube.com/watch?v=zRLS3_vD1FM&t=1680s) [직접 관찰]
- **변화량을 강조색으로 쓴 표**: 우아콘 로봇 "모든 최적화 방법 적용 결과(Segmentation 모델, Jetson Orin)"에서 Latency 5.438ms → 4.614ms **(−15.1%)**, Layers 142 → 117 **(−19.0%)**. 괄호 속 변화량만 노랑이다. — [로봇 28:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=1720s) [직접 관찰]
- **트레이드오프를 나란히**: 우아콘 "INT8로 모델 변환 및 시각화"에서 FP32/FP16/INT8의 FPS 막대(상승 화살표)와 mAP 막대(하락 화살표)를 좌우에 둔다. 속도가 오르는 만큼 정확도가 내려가는 것이 한눈에 보인다. — [로봇 10:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=640s) [직접 관찰]
- **조건별 비교**: 우아콘 "GPU와 DLA의 소비 전력 비교"는 Power Mode(Max/Normal/Min)별로 파랑·분홍 막대 쌍을 놓았다. — [로봇 32:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=1960s) [직접 관찰]
- **주석 달린 추세**: 당근 "사용자 신고 수 추세"는 일별 막대 위에 주황 세로선 "LLM 로직 도입"과 빨간 하락 화살표를 긋고, 아래 캡션에 "2024년 전문판매업자에 대한 사용자 신고 수 감소 중!"이라고 쓴다. — [LLM 26:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1590s) [직접 관찰]
- **비용을 한 숫자로**: 당근 "LLM 호출 비용"은 사용량 대시보드 캡처 일부를 주황 테두리로 감싸고, 화살표 → "**$545 / month**"(주황, 저해상도 판독)로 맺는다. — [LLM 27:00](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1620s) [직접 관찰]
- **두 방식 대비 파이**: 당근 "Precision"에서 유사 콘텐츠 로직(파랑, 약 98.7%)과 LLM 로직(주황, 약 69.4%)을 파이 두 개로 나란히 놓았다(저해상도 판독). — [LLM 25:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=1530s) [직접 관찰]
- **규모를 숫자 하나로**: 당근 "대역폭" 장은 "5,000,000 X 1MB" 한 줄뿐이다. — [아이콘 21:30](https://www.youtube.com/watch?v=34nhOoRYMmc&t=1290s) [직접 관찰]
- **정성 결과를 따로 세움**: 카카오는 "Productivity", "Quality" 한 단어 간지로 정량 결과를 나눈다. 이어 "숫자가 말해주지 않는 것들 / Qualitative Outcomes" 간지 뒤에 인터뷰 인용을 모은다. — [에이전트 19:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=1140s), [29:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=1740s), [36:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=2160s) [직접 관찰]
- 카카오 발표 자료 검토 체크리스트에는 "그래프(강조)"와 "결론(최대 3개)" 항목이 있다. — [카카오페이 기술블로그](https://tech.kakaopay.com/post/ifkakao2022-kakaopay-dr-02/) *(2022, [설명 기반])*

### Inferences
- SOP 가디언의 측정값(검출 성능, 지연, FPS, 차단 성공률 등)은 "기준 = 회색, 우리 = 강조색" 막대에 **변화량을 괄호로** 붙이는 방식이 가장 손이 덜 가고 효과가 크다(카카오·우아콘).
- 속도와 정확도의 맞교환(양자화 `.hef` 등)은 우아콘처럼 **FPS 막대와 mAP 막대를 좌우 대칭**으로 놓으면 설명 없이 읽힌다.
- 결론 수치 하나는 토스처럼 **가운데 한 줄 문장**으로 따로 세울 만하다.
- 시뮬레이터 수치를 쓸 때는 프로젝트 규칙(시뮬레이션 정책 병기)대로 차트 캡션에 조건을 적는다. 당근의 "LLM 로직 도입" 세로선처럼 조건을 차트 안에 주석으로 넣는 방식도 참고할 만하다.

### Gaps
- 수치 애니메이션(카운트업, 막대가 자라는 동작)은 정지 프레임이라 확인하지 못했다.
- 작은 축 라벨·범례의 정확한 값은 저해상도라 대부분 읽지 못했다. 위에 적은 수치 외에는 인용하지 말 것.

---

## Q4. 데모(화면 녹화·반복 영상·라이브 데모)와 전환은 어떻게 넣는가?

### Takeaway
이번에 본 녹화 세션에서 **라이브 데모는 확인되지 않았다.** 대신 ① 실물·현장 사진이나 기기 시점 영상 프레임, ② 앱·도구 화면 캡처, 코드 캡처에 빨간 사각형, ③ 휴대폰 목업을 검정 위에 띄우는 방식(DAN)이 데모 역할을 한다. 전환은 대체로 **컷 + 같은 배치 유지 빌드**이고, 당근 연사는 Keynote "이동 마법사(Magic Move)"를 썼다고 밝혔다.

### Cited Findings
- 우아콘 로봇: 로봇 카메라 시점 영상으로 보이는 프레임을 장표 전면에 띄웠다. 스틸인지 영상인지는 10초 간격 스토리보드로 구분할 수 없다. 3D Object Detection 결과 장에도 주행 장면 프레임과 성능표를 함께 넣었다. — [1:20](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=80s), [18:40](https://www.youtube.com/watch?v=zOJQ4l6cooQ&t=1120s) [직접 관찰]
- 토스 SSE: 코드 캡처 위에 빨간 사각형을 쳐서 볼 줄을 지정한다. 실제 관리 화면·로그 캡처("현상")도 형광 표시로 강조한다. — [8:00](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=480s), [17:20](https://www.youtube.com/watch?v=ovGgdPPUZ2I&t=1040s) [직접 관찰]
- 당근 아이콘: 피그마 플러그인과 GitHub PR 화면 캡처를 여러 장 이어 보여 주며 작업 흐름을 따라간다(15:00–15:30). — [15:30](https://www.youtube.com/watch?v=34nhOoRYMmc&t=930s) [직접 관찰]
- 당근 LLM: 실제 사기 판매글 캡처를 증거로 먼저 보여 주고 문제를 정의한다. — [2:30](https://www.youtube.com/watch?v=UGjRhqZygHg&t=150s) [직접 관찰]
- DAN 24: 검정 무대 위에 휴대폰 화면 여러 장을 원근감 있게 띄워 서비스 흐름을 보여 준다. 대형 곡면 LED 전체를 흰 검색 UI로 채운 장면도 있다. — [4:20](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=260s), [8:20](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=500s), [12:00](https://www.youtube.com/watch?v=jAeBHAqh5N0&t=720s) [직접 관찰]
- SDC24: 제품 홍보 이미지("Look after your pets anytime, anywhere")를 한 장 전면에 넣었다. — [3:20](https://www.youtube.com/watch?v=_3nJUzAJzTc&t=200s) [직접 관찰]
- 당근 연사 회고: 제작 과정에 "이미지 첨부 → **영상 제작 및 첨부**" 단계가 따로 있었다. Keynote "이동 마법사" 애니메이션으로 전환을 자연스럽게 만들었고, 대본의 `<클릭>` 표시와 화면 변화를 맞췄다. — [정현수 기술 블로그: 당근 테크밋업 발표를 하고](https://junghyeonsu.com/posts/daangn-tech-meetup-retrospect/) [설명 기반]
- 토스 SLASH 21–23은 온라인 사전 녹화 방식이었다. 녹화 때 대본이 고정돼 있어 실수 하나에도 재촬영해야 했다는 연사 증언이 있다. — [토스피드: SLASH 21 비하인드](https://toss.im/tossfeed/article/slash21-behind), [토스피드: SLASH 4년의 여정](https://toss.im/tossfeed/article/slash-four-year-journey) *(SLASH 21/22 구자료, [설명 기반])*

### Inferences
- SOP 가디언은 HTML 덱이다. 우아콘·DAN처럼 **1인칭 카메라 화면 + 검출 박스 + "차단" 표시를 짧은 반복 영상**(`<video autoplay muted loop>`)으로 넣으면, 토스식 정지 캡처보다 한 단계 더 생생하다. 실물 시연을 할 계획이라면 녹화본을 백업으로 둔다. 이번 표본에 라이브 데모가 없었다는 점은 "녹화본이 기본"이라는 신호로 읽힌다.
- Keynote Magic Move에 해당하는 HTML 기법은 "같은 요소의 위치와 크기를 유지하며 다음 상태로 전환"하는 것이다(CSS transition, View Transitions API 등). 적용 여부와 구현은 따로 판단해야 하며, 이 조사는 기능을 검증하지 않았다.

### Gaps
- 라이브 데모 사례는 찾지 못했다. 이번 표본이 전부 녹화·편집본이어서 라이브 데모가 편집됐을 가능성도 배제할 수 없다.
- 장표 안 반복 영상(loop)이 있었는지는 10초 간격 프레임으로 확정하지 못했다.

---

## Q5. 장표 밀도(장표당 단어 수, 분당 장표 수)는 어느 정도인가?

### Takeaway
20분 안팎의 토스 SLASH 발표는 **분당 약 2.6–3.2회 화면이 바뀌고**, 가장 촘촘한 당근 아이콘 발표는 **분당 약 3.7장(애니메이션 포함 약 4.9단계)**이다. 카카오·우아콘·LY의 30–57분 발표는 분당 1–2회로 느리다. 대신 한 장에 담긴 글이 많다. 15–20분 발표라면 **45–60개 화면 상태**가 토스·당근 수준이다.

### Cited Findings
- 연사가 직접 밝힌 수치: 당근 아이콘 발표는 **115장(애니메이션 포함 약 150장)**, 제작 약 100시간. — [정현수 기술 블로그](https://junghyeonsu.com/posts/daangn-tech-meetup-retrospect/) [설명 기반]. 영상 길이 30:53이므로 **약 3.7장/분, 약 4.9단계/분**이다. — [YouTube 영상](https://www.youtube.com/watch?v=34nhOoRYMmc) (계산은 필자)
- 연사가 직접 밝힌 수치: if(kakao) 2022 카카오페이 40분 발표에 **130장**(약 3.25장/분). — [카카오페이 기술블로그 인터뷰](https://tech.kakaopay.com/post/benny-cado-2022-ifkakao-presentation/) *(2022, 구자료, [설명 기반])*
- 카카오 스피치 코치의 조언: "한 장표에 많은 내용을 담기보다, 내용을 세분화하여 여러 장표에 표현하는 것이 좋다". — [카카오페이 if(kakao) 발표 준비 과정](https://tech.kakaopay.com/post/ifkakao2022-kakaopay-dr-02/) *(2022, [설명 기반])*
- SLASH 21은 발표당 20분 형식이었다. 연사들은 일반 40분 발표보다 내용을 크게 덜어내야 했다고 말했다. — [토스피드: SLASH 21 비하인드](https://toss.im/tossfeed/article/slash21-behind) *(2021, [설명 기반])*
- 당근 연사는 "한 문장, 한 문장이 진행될 때 화면이 조금씩이라도 바뀌도록" 만들었다고 밝혔다. — [정현수 기술 블로그](https://junghyeonsu.com/posts/daangn-tech-meetup-retrospect/) [설명 기반]
- **[직접 측정]** 스토리보드 프레임을 10초 간격으로 비교해, 장표 영역이 눈에 띄게 바뀐 횟수를 셌다. 연사 카메라 영역은 제외했고, 두 임계값의 범위로 적는다. 10초 안의 빠른 빌드는 놓치므로 **하한값**이다. 당근 아이콘 발표의 측정값(3.5–4.2/분)이 연사 자기 보고(3.7장/분, 4.9단계/분)와 비슷해 방법이 대체로 타당하다고 본다.

| 발표 (길이) | 화면 변화/분 (하한) | 밀도 관찰 |
|---|---|---|
| 토스 SLASH24 SSE ([19:31](https://www.youtube.com/watch?v=ovGgdPPUZ2I)) | 2.8–3.2 | 대부분 도식 1개 + 3줄 이하. 로고 1개·단어 1개·질문 1줄 장 다수 |
| 토스 SLASH24 ClickHouse ([16:43](https://www.youtube.com/watch?v=8P2OL7cwFEU)) | 2.7–2.9 | 불릿 4–6줄 장 섞임. 핵심 1줄만 청록 |
| 토스 SLASH24 오프라인 결제 ([21:19](https://www.youtube.com/watch?v=wMKmr6AwEjk)) | 2.6–2.8 | 2인 발표. 가운데 1–2줄 결과 장, 아이콘 장 |
| 당근 아이콘·에셋 ([30:53](https://www.youtube.com/watch?v=34nhOoRYMmc)) | 3.5–4.2 | 로고 3개, 숫자 1줄, 요구사항 3줄 |
| 당근 LLM 업자탐지 ([29:09](https://www.youtube.com/watch?v=UGjRhqZygHg)) | 2.1–2.4 | 불릿 3–5줄 + 흐름도 |
| SDC24 Korea Sound ([17:10](https://www.youtube.com/watch?v=_3nJUzAJzTc)) | 2.1–2.4 | 흰 배경, 사진 + 구조도 + 불릿 |
| 우아콘 추천모델 ([39:08](https://www.youtube.com/watch?v=zRLS3_vD1FM)) | 1.7–1.8 | 다색 도식 + 설명 불릿 |
| 우아콘 로봇 추론 ([35:22](https://www.youtube.com/watch?v=zOJQ4l6cooQ)) | 1.3–1.6 | 행렬·차트·표 |
| LY Tech-Verse CVM ([27:11](https://www.youtube.com/watch?v=qe6feWN5F0Q)) | 1.5–1.6 | 같은 도식 반복 + 우측 설명 불릿 |
| 카카오 LLM 부스터 ([35:15](https://www.youtube.com/watch?v=I94RXaNCuIc)) | 1.1–1.2 | 평가표·본문 단락이 많음 |
| 카카오 AI 코딩 에이전트 ([56:43](https://www.youtube.com/watch?v=VdElizwWE4s)) | 1.1–1.2 | 큰 문장 장과 인용 가득한 장이 교차 |
| DAN 24 Creative ([15:22](https://www.youtube.com/watch?v=jAeBHAqh5N0)) | 측정 불가 | 카메라 컷이 잦아 분리 불가. 한 장에 한 문장 |

(주: 스토리보드 끝 채움 프레임 때문에 계산에 쓴 길이가 실제보다 약 5–8% 길다. 그래서 분당 값은 약간 과소 추정이다.)

### Inferences
- 15–20분 SOP 가디언 발표에 토스 수준(분당 약 3회 변화)을 적용하면 **약 45–60개 화면 상태**다. 장 수로는 30–40장에 장마다 1–2단계 빌드가 들어가는 규모다. 지금처럼 흰 카드 + 불릿 위주로 20장 안팎이라면, 한 장을 "도식 1개 + 1–3줄"로 쪼개는 것이 가장 직접적인 개선이다.
- 짧은 발표일수록 밀도가 아니라 **전환 빈도**를 높인다(토스 20분 ≈ 3/분, 카카오 35–57분 ≈ 1/분). 발표가 짧을수록 한 장에 머무는 시간이 짧다.

### Gaps
- 장표당 단어 수는 저해상도 탓에 OCR로 셀 수 없었다. 위 표의 "밀도 관찰"은 눈으로 본 정성 평가다.
- 공식 가이드에서 "장당 몇 단어" 같은 수치 규칙은 찾지 못했다.

---

## Q6. 이 회사들이 장표 제작 방법을 공개한 가이드·회고가 있는가?

### Takeaway
**장표 "디자인 템플릿" 자체를 공개한 글은 찾지 못했다.** 다만 제작 **과정**을 밝힌 글은 여럿이다. 카카오(템플릿 제공, 브랜드 디자인 3단계 리뷰, 체크리스트, 리허설 3회), 토스(브랜드 디자이너의 장표 수정, 비개발자 리뷰로 "지식의 저주" 방지, 스피치 코치), 당근 연사 회고(115장, 점진적 공개, 확대·네모 강조, 챕터 요약), 우아콘(동료 리허설·리뷰)이 있다.

### Cited Findings
**카카오 if(kakao)** *(2022, 구자료지만 가장 구체적)* — [카카오페이: if(kakao) 발표 준비 과정 엿보기](https://tech.kakaopay.com/post/ifkakao2022-kakaopay-dr-02/)
- 일정: 행사 약 5개월 전 준비 시작, 행사 3주 전 디자인 최종 완료.
- 템플릿: 표지·목차·간지·내지·아이콘 제공. 브랜드 디자인팀이 3단계로 리뷰한다(1차 리허설 후 일부 장, 2차 리허설 후 전체, 최종 수정 중 상시).
- 리허설 3회: 1차 팀원·팀장·전략팀(흐름·문장), 2차 외부 스피치 코치 1:1, 3차 CTO·경영진 참석.
- 체크리스트: 발표 목적 / 제목 / 목차 / **결론(최대 3개)** / 약어 설명 / **시작과 끝의 일치** / 내부 용어 설명 / 용어 일관성 / 핵심 문구 / 이미지 / **그래프(강조)** / 보안 / 출처.
- 코치 조언: "오프닝에는 청중이 궁금해하는 것을 질문으로 던지고, 클로징에선 청중이 얻어갈 것을 콕 집어 얘기해 줍니다."
- 같은 회사 연사 인터뷰: 장표에 담을 내용을 먼저 텍스트로 다 적고, 카테고리로 나눈 뒤, 도식화·이미지화한다. "전체적인 흐름을 우선 구조를 잡고 세부적인 부분을 나중에". 40분에 130장. 이전 if(kakao) 세션을 보라고 권하는데, 발표 흐름과 템플릿이 해마다 크게 바뀌지 않기 때문이다. — [카카오페이: if(kakao) 발표 어땠어요?](https://tech.kakaopay.com/post/benny-cado-2022-ifkakao-presentation/)

**토스 SLASH** *(21/22 구자료)*
- SLASH 21: 사전 리허설 → 피드백 → "브랜드 디자이너가 장표를 수정하는 등 다양한 과정". 기술 리더·개발자·비개발 직군이 대본을 검토해 "지식의 저주"를 막았다. 20분 형식이다. — [토스피드: SLASH 21 비하인드](https://toss.im/tossfeed/article/slash21-behind)
- SLASH 22: 3단계 검토(엔지니어링 챕터 리드 → 테크니컬 라이터 → 커뮤니케이션팀). 전문 스피치 코치가 강조할 곳과 쉬어 갈 곳을 짚어 주고, 촬영 전 리허설을 했다. — [토스피드: SLASH 4년의 여정](https://toss.im/tossfeed/article/slash-four-year-journey)
- SLASH 24 현장 후기(toss.tech)에는 장표 제작 과정이 거의 없다. — [Toss Tech: SLASH24 현장 A to Z](https://toss.tech/article/slash24)

**당근 테크 밋업 2024** — [정현수 기술 블로그: 당근 테크밋업 발표를 하고](https://junghyeonsu.com/posts/daangn-tech-meetup-retrospect/)
- 순서: 주제 구상 → 대단락 설정 → 텍스트 초안 → 대본 → 이미지 첨부 → 영상 제작·첨부 → 리허설 → 장표 수정 반복. 약 3개월.
- 원칙: 청자를 명확히 하기. 한 문장마다 화면이 바뀌게(대본 `<클릭>`과 동기화). "확대를 해주거나, 네모를 쳐서 어디를 봐야 하는지 확실하게". 챕터 사이 요약 반복. 당연해 보이는 개념도 짧게 설명.
- 도구: Keynote(이동 마법사), 발표 모드로 서서 리허설.

**우아콘**
- 2025: "발표 전 리허설과 리뷰에는 수많은 동료들이 함께 참여해, 발표자들이 자신 있게 무대에 설 수 있도록 뒤에서 완성도를 함께 다듬었습니다." 41세션·58명. — [우아한형제들 기술블로그: WOOWACON 2025](https://techblog.woowahan.com/24289/)
- 2022: 주제를 통째로 바꾸거나 발표를 둘로 나누는 등 반복 수정이 있었다. — [우아콘2022 비하인드](https://techblog.woowahan.com/9524/) *(구자료)*

**네이버 DAN 24**
- UX 에이전시 뉴타입의 포트폴리오에는 "UX 기획과 디자인, 인터랙션" 범위만 있고, 장표 템플릿 설명은 없다. — [newtype: NAVER DAN24 UX Design](https://newtype.design/works/article/naver-dan24-ux-design)

### Inferences
- 공개 가이드에 공통으로 나오는 절차: **텍스트로 전체 흐름 → 대본 → 도식·이미지 → 리허설마다 장표 수정.** 장표를 먼저 꾸미지 않는다. SOP 가디언 덱이 "텍스트 카드" 느낌인 이유는 이 흐름의 앞 단계(텍스트 구조)에서 멈췄기 때문일 수 있다. 다음 단계는 **텍스트 카드마다 "이걸 도식·사진·숫자 하나로 바꿀 수 있나"를 묻는 것**이다.
- 카카오 체크리스트 가운데 학생 팀이 그대로 쓸 수 있는 항목: 결론 최대 3개 / 시작과 끝의 일치 / 약어·내부 용어 설명 / 같은 뜻 용어 통일 / 그래프 강조. "SOP", "PM", "FSM", "HOI", ".hef" 같은 약어가 많은 발표라 특히 해당된다.
- AI 코딩 에이전트로 개발한 과정을 다루는 절에는 카카오 2025 에이전트 발표 틀을 참고할 만하다. **왜 시작했나(Spark) → 어떻게 실험했나(로드맵·규칙) → 무엇을 발견했나(정량 도넛 + 정성 인용) → 의미(한 문장)** 네 질문 구조다. 이 발표는 에이전트 활용을 "AI 마일리지 제도 / 에이전틱 코딩 가이드북" 같은 **제도·규칙**으로 보여 줬다([7:00](https://www.youtube.com/watch?v=VdElizwWE4s&t=420s)). 학생 팀도 "CLAUDE.md 규칙·관문·스킬" 같은 운영 규칙을 한 장으로 보이면 같은 효과를 낼 수 있다(추론).

### Gaps
- 토스 디자인팀이 SLASH 장표 템플릿을 설명한 글은 찾지 못했다(검색·toss.tech 모두).
- 2024–2026년 카카오의 발표 준비 글, 네이버 DAN·LY·삼성 SDC 연사 가이드는 찾지 못했다.
- if(kakao)·우아콘 세션 PDF의 공개 여부와 링크 형식은 확인하지 못했다(JS 렌더링 사이트).
- 인프콘(인프랩)은 1차 자료 제출 → 발표자 사전 모임 → 대면 피드백 절차가 있다는 검색 요약만 봤고 원문은 확인하지 못했다. 대상 기업 목록 밖이기도 하다.
