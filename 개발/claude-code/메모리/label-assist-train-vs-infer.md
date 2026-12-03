---
name: label-assist-train-vs-infer
description: "라벨링 보조 모델은 학습=Colab T4, 초벌(추론)=파이 CPU — 파이에서 모델을 돌리기 전 「학습이 아니라 추론」임을 먼저 말한다"
metadata:
  node_type: memory
  type: feedback
  originSessionId: bd53ab70-ca26-44a2-b0f2-4bc987dddc0c
  modified: 2026-09-28T17:20:01.913Z
---

라벨링 보조 모델(tool_rN 등)은 **학습만 Colab T4**(파이에서 colab CLI)이고, 묶음 초벌 그리기(추론)는 **파이 CPU(rfenv)** 에서 돈다. 사용자는 「학습은 Colab」 합의를 기억하고 있어, 파이 CPU 로 모델을 돌리는 명령을 설명 없이 실행하면 합의 위반으로 보고 중단시킨다(2026-09-29 — 큰 모델 추론 시간 측정을 막고 「colab으로 학습하기로 했는데 왜 파이 cpu로 실행해?」).

**Why:** 학습/추론 구분이 사용자에게 드러나 있지 않았다 — 설명 없이 실행한 것이 원인.
**How to apply:** 파이에서 모델을 돌리는 측정·실행 전에 「이건 학습이 아니라 초벌(추론) 시간 측정 — 학습은 그대로 Colab」을 한 줄로 먼저 말하고 실행한다.
