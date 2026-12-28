# Agent skill 목록의 크기와 선택 정확도

> **re:Invent 2026 시리즈 · 32편**\
> **측정 환경**: 도쿄 리전 Amazon Bedrock Converse, Claude Haiku 5.5·Sonnet 5.5(`jp` inference profile, effort `low`), Cohere Embed v4, 합성 skill 1,000개와 질문 200개(정답 150, `NONE` 50)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

Skill의 이름과 설명 목록은 **요청마다** prompt에 들어갑니다. 이 실험에서는 한 줄이 약 73 token, 1,000개가 약 73,000 token이었습니다. 목록을 좁히면 token은 줄지만 필요한 skill이 빠질 수 있으므로, 실패를 **목록에 없음**과 **있는데 오선택**으로 나눠 셉니다.

```mermaid
flowchart LR
  Q[요청] --> A{좁히는 방식}
  A -->|전체| L[1,000개]
  A -->|역할| R[부서 200개]
  A -->|검색| S[top-k]
  L --> M[model: 이름 1개 또는 NONE]
  R --> M
  S --> M
  M --> V{이름이 보여 준 목록에 있나}
  V -->|아니오| N[NONE 처리]
```

## 1. 결과

| 목록 | Haiku 정답(150) | Sonnet 정답(150) |
|---|---:|---:|
| 10개 | 150 | 149 |
| 1,000개 전체 | 148 | 150 |
| 검색 top-5 | 129 | 132 |
| 검색 top-20 | 140 | 140 |
| 역할(맞는 부서) | 150 | 150 |
| 역할(다른 부서) | 0 | 0 |

Haiku 값은 3회(전체 목록은 5회) 반복의 다수결이고 Sonnet은 1회입니다. 호출 단위로 Haiku는 전체 목록 750회 중 22회(2.9%), 맞는 부서 목록 450회 중 0회를 틀렸습니다.

검색의 실패는 거의 "목록에 없음"이었습니다. top-20에서 놓친 9개 중 8개는 **대상은 맞고 행위가 다른 이웃**만 올라왔습니다(create/cancel 혼동). Model을 바꿔도 목록에 없는 skill은 고를 수 없습니다.

`NONE`이 정답인 50개에서 Sonnet은 50, Haiku는 38이었습니다. Haiku는 비슷한 이웃을 고르거나 없는 이름을 만들었습니다(전체 목록 250회 중 없는 이름 17회, 목록의 다른 skill 35회). 이름 검증은 코드로 합니다.

```python
picked = answer if answer in shown_names else "NONE"
```

이 한 줄로 Haiku는 38 → 43이 됩니다(사후 계산). 목록에 있는 **이웃을 고르는 오류**는 코드로 잡지 못하므로 실행 단계의 승인·권한이 필요합니다([tool call 통제](./11-agent-tool-call-authorization.md)). 이웃 skill의 설명에 "취소는 하지 않는다"처럼 하지 않는 일을 적는 방법도 있지만, 효과는 측정하지 않았습니다.

## 2. 역할 목록과 "없으면 전체"

다른 부서 요청 150개에서 Sonnet은 143개를 `NONE`으로 답했습니다. `NONE`이면 전체 목록으로 다시 물으면 143개, top-20 검색이면 133개를 맞혔습니다(기록을 이어 붙인 계산). `NONE`이면 전체 목록으로 다시 묻는 구성에서 다른 부서 요청이 10%면 Sonnet 정답률은 약 99.5%(역할만 쓰면 90%), 30%면 98.6%(70%)입니다. **먼저 셀 값은 이 비율**입니다.

## 3. 비용과 prompt caching

질문 1,000개의 input 비용(Sonnet 5.5, 도쿄 요금, cache 유지 가정): 전체 USD 8.06, 역할 1.63, top-20 3.68, top-5 1.26. 역할 목록은 byte가 같아 cache를 쓰지만 검색 목록은 질문마다 달라 못 씁니다. 역할 1.63에는 `NONE`일 때의 두 번째 호출이 없습니다. 전체 목록으로 다시 묻는 비용까지 넣으면 다른 부서 요청 10%에서 약 USD 2.44, 30%에서 약 4.05이며, 30%에서는 top-20(3.68)보다 비쌉니다.

```python
system = [{"text": skill_list}, {"cachePoint": {"type": "default"}}]
```

- TTL은 5분이며 읽을 때 갱신됩니다. 최소 길이는 두 model 모두 512 token입니다.
- `usage.inputTokens`는 cache 밖의 부분만 셉니다. `cacheReadInputTokens`, `cacheWriteInputTokens`를 더해야 전체입니다.
- 첫 호출이 끝나기 전 병렬 호출을 보내는 경우는 측정하지 않았습니다. 스크립트는 첫 호출을 기다렸습니다.
- cache write를 포함하면 Sonnet은 역할 목록을 약 20회, Haiku는 약 90회 이상 불러야 top-20보다 쌉니다.
- Haiku 5.5는 요청이 100k token을 넘으면 요금이 5배입니다(문서).

## 4. 적용 순서

1. 전체 목록으로 먼저 잽니다.
2. 비용이 문제면 역할로 좁히고, `NONE`이면 전체로 다시 묻습니다.
3. 역할을 나눌 수 없거나 cache를 못 쓰면 검색을 쓰되 k를 먼저 측정합니다.
4. 어느 경우든 반환한 이름이 목록에 있는지 검증합니다.

```bash
python3 scripts/skillcheck.py --skills skills.jsonl --questions example-questions.tsv --dry-run
```

스크립트는 [원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)에 있습니다. 필요한 권한은 `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`이며 skill 설명과 질문이 Bedrock으로 전송됩니다.

## 5. 한계

합성 skill은 설명이 가지런해 실제보다 쉽습니다. Skill 선택 뒤의 작업 성공, multi-turn, 여러 skill이 필요한 요청, tool use API 방식은 재지 않았습니다. 정답은 작성자 검토만 거쳤고 Sonnet은 질문당 1회입니다.

## 참고 자료

- [에이전트에게 보여 줄 스킬의 수](https://blog.atomai.click/agent-skill-count/) · [scripts와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)
- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)
- [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

[퀴즈](../quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
