---
name: label-batch-order-is-filename
description: 검토 묶음의 「앞 N장」= X-AnyLabeling 목록 = 파일 이름순 — manifest.json 의 images 순서와 다르다
metadata:
  node_type: memory
  type: feedback
  originSessionId: ce485d0f-1fb9-4d3c-9161-4c65558b0b2b
  modified: 2026-10-07T14:14:58.315Z
---

사용자가 검토 묶음(b0xx)의 「앞 N장」·「N번째」를 말하면 **파일 이름순**으로 센다. X-AnyLabeling 이 파일 목록을 이름순으로 보여 주기 때문이다. `manifest.json` 의 `images` 순서는 이름순이 아니다(b016 = 종류가 섞인 순서).

**Why:** 2026-10-07 b016 「앞 300장」을 manifest 순서로 세어 300번째를 `…185814__f00387` 로 잘못 안내했다. 실제로 받은 300장은 이름순 앞 300장(300번째 `…191017__f00112`)과 정확히 같았다.

**How to apply:** 경계 파일 이름을 말하기 전에 `sorted(파일 이름)` 으로 센다. 받은 파일 집합과 이름순 앞 N장이 같은지 대조한 뒤 보고한다. X-AnyLabeling 은 고친 것이 없는 사진을 저장하지 않으므로, 버전이 초벌 그대로인 사진이 섞여 와도 이상이 아니다. 각 사진에 「검토함」을 켜 달라고 부탁하면 검토 흔적이 남는다. [[label-assist-train-vs-infer]]
