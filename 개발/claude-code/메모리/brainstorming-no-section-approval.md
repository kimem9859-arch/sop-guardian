---
name: brainstorming-no-section-approval
description: brainstorming 의 「절마다 승인」을 쓰지 않는다 — 기술 결정은 Claude 가 정하고 설계서 고정 요약으로 한 번 검토받는다
metadata:
  node_type: memory
  type: feedback
  originSessionId: 74b44e63-9a5c-4307-8d24-3ef0af3cec09
  modified: 2026-10-04T06:51:49.661Z
---

brainstorming 스킬의 「설계를 절마다 보여 주고 승인받기」를 이 프로젝트에서는 하지 않는다. 기술 결정(카드 구성·출력 형식·그물·시험 방법 등)은 Claude 가 증거로 정하고, 사용자에게는 ⓐ목표·우선순위 ⓑ실물 사실 ⓒ되돌리기 어려운 일 ⓓ밖으로 나가는 것만 묻는다. 검토는 설계서를 쓴 뒤 CLAUDE.md 고정 형식 요약(①절마다 한 줄 ②버린 대안 ③확인 질문) 한 번이다.

**Why:** 2026-10-04 음성비서 통역사 재설계에서 절마다 승인을 받았더니 사용자가 「규칙과 달리 절마다 물어보고 진행했다 — 처음부터 규칙대로 다시 하라」고 정정했다. 답변 방식 ⑤(기술 선택은 묻지 않는다)가 스킬보다 우선이다. 절마다 받은 「승인」은 기술 검증이 아니어서 다시 검증해야 했다.

**How to apply:** brainstorming 을 부르면 ⓐ~ⓓ 질문만 하고(같은 종류 여럿이면 추천값 표 하나), 기술 결정은 스스로 내린 뒤 설계서 → 고정 요약으로 보고한다. 관련 [[label-assist-train-vs-infer]] 처럼 사용자가 놓칠 전제는 먼저 말한다.
