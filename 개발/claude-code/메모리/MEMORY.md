- [Pi 첫부팅설정=cloud-init](rpi-os-firstboot-cloudinit.md) — 2026-06-18 이미지부터 custom.toml 무시, user-data/meta-data/network-config + 빈 ssh 파일

<!--
규칙·선호 28건은 2026-09-21 에 git 에 올라가는 자리로 옮겼다 — auto memory 는 머신 로컬이라
데스크톱이 보지 못했기 때문이다. 행선지는 sop-project/.claude/rules/규칙배치.md 가 답한다.
여기에는 「이 머신 고유 사실이고 코드·CLAUDE.md 가 말하지 않는 것」만 남긴다.
-->
- [라벨링 보조 학습=Colab·추론=파이](label-assist-train-vs-infer.md) — 파이에서 모델 돌리기 전 「학습 아님·추론」을 먼저 말한다
- [brainstorming 절마다 승인 금지](brainstorming-no-section-approval.md) — 기술 결정은 Claude 가 정하고 설계서 고정 요약으로 한 번 검토
- [짧은 답의 범위 = 그 질문](answer-scope-follows-question.md) — 영상 질문의 답을 테스트 제외로 넓혀 읽은 사례(10-06) · 넓힌 해석은 한 줄로 확인
- [검토 묶음 「앞 N장」=파일 이름순](label-batch-order-is-filename.md) — manifest 순서 아님 · b016 300번째를 잘못 안내(10-07)
- [소리 비교 = 번호마다 먼저 알림](listening-test-announce-first.md) — 이전/바뀐·망가진 소리 경고를 재생 전에 · 10-11 지적
- [기능 수치값 = 설정값](numeric-values-means-parameters.md) — 체류 0.3초 같은 파라미터가 기본 · 목표값(§4.1)부터 답했다가 정정(10-12)
- [실콘솔 측정 목적=설정값 다시 고르기](console-measure-purpose-retune.md) — 목표 판정만으로 흐르면 짚는다 · 목록은 설정값-근거-점검 표(10-12)
- [측정·재생 시작=사용자 신호 뒤](measure-start-on-user-signal.md) — 「확인해봐」·「재생해줘」는 시작 신호 아님 · E1 30초 무효(10-12) · 안내 재생 2문장 만에 멈춤(10-21)
- [실행기 답 = 매번 12문항 전체](runner-answers-full-table.md) — 「두 칸만 다름」으로 줄이지 않기(10-12)
- [개발 작업은 그 갈래 세션에서](separate-session-for-dev-work.md) — 발표 세션에서 음성비서 해결을 시작했다가 중단(10-12) · 다른 갈래 요청은 착수 전 세션부터 확인
- [미리보기 의견 = 모아서 한 번에](batch-artifact-comments.md) — 바로 고치지 않음 · 사용자가 「처리해 줘」 할 때 한 번에 반영 · 10-13
- [한국어 검사 = 3종 실제 호출](korean-check-means-skills.md) — 자체 훑기를 「검사」로 보고하지 않음 · 대본 39곳 놓침(10-13)
- [「투명도 낮춰」= 더 비치게](transparency-means-see-through.md) — 알파↓ · 74→90 으로 반대로 했다가 정정(10-13) · 방향을 숫자로 밝히기
- [시안 = 정본 · 모양 그대로](design-comp-is-spec.md) — 글 설명만 보고 단순화했다가 「설계와 많이 달라짐」 지적(10/14) · 좌표 기준 확인 · 성능 차이는 미리 말하기
- [정리·개선 = 「최종」 · 대회용 아님](final-not-contest-framing.md) — 대회 · 한이음 평가 뒤 종료 · 출발 문서 docs/최종-기능현황.md(10-15)
- [속도 의견 = 방향부터 확인](speed-opinion-direction.md) — 「속도가 빠른 의견」이 「빠르게 하자」였음 · 느린 견본부터 틀었다 정정(10-22) · 배율로 확인
