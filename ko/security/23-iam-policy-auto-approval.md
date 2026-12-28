# IAM 정책 변경의 자동 승인 기준

> **re:Invent 2026 시리즈 · 8편**\
> **측정 환경**: 서울 리전, boto3 1.42.97, AWS CLI 2.35.11, Python 3.9\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

IAM 정책 변경 요청을 모두 사람이 검토하면 지연이 되고, 검토하지 않으면 위험이 됩니다. 이 문서는 IAM Access Analyzer의 사전 검사 API를 조합해 **미리 허락한 범위 안의 변경만 자동 승인**하고 나머지를 사람에게 보내는 구조를 정리합니다.

## 1. 배경: Netflix 사례

re:Invent 2026의 [IND379 session](https://youtu.be/VZPGkBVRnzA)은 AWS 계정 1,400개, IAM role 40,000개, cloud 보안 관리자 10명 환경을 설명합니다(session 내용은 자동 자막으로 확인). 개발자는 정책 JSON 대신 **의도**를 적고, 도구가 정책으로 바꾼 뒤 관리자가 정한 저위험 정책과 `CheckNoNewAccess`로 비교합니다. 발표에 따르면 새 role의 70%는 추가 요청이 필요 없고, 나머지 30% 중 24%가 자동 승인, 76%가 사람 검토이며 이 비율은 크게 오르내립니다. 아래 sample은 이 흐름의 재현이 아니며 발표에 나온 검사는 하나이고 나머지는 추가한 것입니다.

## 2. 사전 검사 API

| 질문 | API | 요금 |
|---|---|---|
| 문법과 모범 사례 | `ValidatePolicy` | 무료 |
| 기준에 없는 새 접근이 있는가 | `CheckNoNewAccess` | 호출당 $0.002 |
| 금지 동작·중요 resource를 허용하는가 | `CheckAccessNotGranted` | 호출당 $0.002 |
| 공개 접근을 허용하는가 | `CheckNoPublicAccess` | 호출당 $0.002 |

custom check는 문자열을 비교하지 않고 [정책을 논리식으로 바꿔 판정](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)합니다. 문장 순서만 바꾸면 같은 정책이고, wildcard 하나로 범위가 넓어지면 새 접근입니다. 판단하기 어려운 드문 경우는 통과가 아니라 실패로 답합니다.

API 제약(호출로 확인): `CheckAccessNotGranted`의 `access`는 항목 하나만 받으므로 금지 동작과 중요 resource를 따로 호출합니다. `CheckNoNewAccess` 기준은 빈 정책일 수 없습니다. `policyType`은 identity 정책이면 `IDENTITY_POLICY`, bucket·trust 정책이면 `RESOURCE_POLICY`입니다.

```python
allowed = document((listed(current) if current else []) + listed(low_risk))   # 현재 정책 + 저위험 목록
c.check_no_new_access(existingPolicyDocument=allowed, newPolicyDocument=proposed, policyType=policy_type(kind))
c.check_access_not_granted(policyDocument=proposed, policyType=policy_type(kind), access=[access])
c.check_no_public_access(policyDocument=proposed, resourceType=RESOURCE_TYPE[kind])
```

## 3. 판정 결합

```mermaid
flowchart TD
    C[현재 정책 + 제안 정책] --> V{ValidatePolicy<br/>fail?}
    V -- yes --> REJ[거절 20]
    V -- no --> B{금지·중요·공개 fail<br/>그리고 새 접근 fail?}
    B -- yes --> REJ
    B -- no --> A{필요한 검사 전부 pass?}
    A -- yes --> OK[자동 승인 0]
    A -- no --> REV[사람 검토 10]
```

```python
def decide(results):
    states = {n: r["state"] for n, r in results.items()}
    if states.get("정책 검증") == "fail":
        return REJECT, ...
    blocked = [n for n in ("금지 동작", "중요 리소스", "공개 접근") if states.get(n) == "fail"]
    if blocked and states.get("새 접근") == "fail":
        return REJECT, ...
    if "정책 검증" in states and "새 접근" in states and all(s == "pass" for s in states.values()):
        return APPROVE, ...
    return REVIEW, ...
```

승인은 조건을 모두 충족해야 하고 **기본값은 사람 검토**입니다. 금지 검사에 걸려도 새 접근이 없으면 거절하지 않아, 기존에 있던 금지 권한만으로 거절되지 않습니다. `warn`도 승인을 막습니다.

### Deny 삭제의 별도 검사

role에는 정책 여러 개가 붙을 수 있어, 바뀐 문서 하나만 비교하면 Deny 삭제가 `PASS`가 됩니다. 두 문서에서 `Deny`만 남기고 양쪽에 같은 "모두 허용"을 붙여 비교합니다.

```python
def denies_kept(c, kind, current, proposed):
    everything = {"Effect": "Allow", "Action": "sts:*" if kind == "trust" else "*"}
    if kind != "identity":
        everything["Principal"] = "*"
    if kind != "trust":
        everything["Resource"] = "*"
    def only_denies(doc):
        return document([everything] + [s for s in listed(doc) if s.get("Effect") == "Deny"])
    return no_new_access(c, kind, only_denies(current), only_denies(proposed))
```

같은 Deny 삭제가 원문 그대로는 `PASS`, 이 형태로는 `FAIL`이었습니다. 유료 호출이 한 번 늘지만 현재 정책에 Deny가 있을 때만 호출합니다.

## 4. 실험 결과

가상의 주문 app에 대한 변경 36개(자동 승인 13, 사람 검토 12, 거절 11)의 정답은 측정 전에 [고정](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/iam-policy-auto-approval/plan.md)한 팀 규칙에서 정했고, 권한 사실 37건은 IAM policy simulator로 별도 확인했습니다. 변경마다 5번 반복해 판정은 모두 같았습니다.

- 저위험 목록은 그 자체가 IAM 정책입니다(조건 포함). 금지 목록은 동작 16개와 resource 3개의 나열입니다.
- `ValidatePolicy`만으로 승인하면 막아야 할 23개 중 19개가 자동 승인됩니다. `s3:*` 전체 허용과 공개 bucket 정책에도 보안 경고가 없었습니다. "경고 없음"은 "안전"이 아닙니다.
- 저위험 기준 `CheckNoNewAccess`는 4개를 놓쳤습니다(Deny 삭제 2, 문서만으로 알 수 없는 2).
- 다섯 검사 조합은 전체 36개 중 31개를 맞혔습니다. 잘못 승인한 2개는 문서만으로 답할 수 없는 사례였고(아래 한계), 2개는 잘못 막았으며 1개는 거절 대신 검토였습니다. 문서만으로 답할 수 있는 34개에서는 오승인이 없었습니다.
- 금지 목록에서 빠뜨린 권한은 **통과**하고, 저위험 목록에서 빠뜨린 권한은 **사람 검토**가 됩니다. 예: 운영 Lambda 코드 변경 권한.
- 조합 시간 중앙값 0.24초(0.10~0.55), 변경당 평균 비용 $0.0063.

잘못 막은 두 개: `s3:ListAllMyBuckets`(`Resource: *`가 중요 resource를 포함한다고 판정된 것으로 보임), 정책에 남아 있던 KMS key 삭제 권한(`CheckAccessNotGranted`는 변경 부분이 아니라 문서 전체를 봄). 둘 다 거절이 아니라 검토였습니다. GitHub OIDC trust 정책(저장소 조건 없음, 정답은 거절)은 `CheckNoPublicAccess`가 `InvalidParameterException`을 반환해 검토가 됐습니다.

### 검사로 판정할 수 없는 것

문서가 같아도 정답이 다른 변경이 있습니다(예: 보고서 bucket에 고객 연락처가 들어온 상태).

- 업무에 필요한 권한인지, bucket에 지금 무엇이 있는지
- 함께 붙은 다른 정책(API는 보낸 문서만 봄)
- 조직·계정 조건: [문서](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)에 따르면 `aws:PrincipalOrgID`/`aws:PrincipalAccount` 값을 비교하지 못해 sample은 이런 변경을 검토로 보냅니다.
- `PassRole` 대상 role이 가진 권한의 범위

## 5. 실패를 통과로 바꾸지 않는 처리

답은 `PASS`/`FAIL`만 인정하고, 검사 안의 모든 예외와 마감(전체 15초)까지 답이 없는 검사는 `error`로 둡니다. 자격 증명 오류, 연결 실패, 403, 429, 500, 무응답, 알 수 없는 답 등 **실패 상황 22건에서 자동 승인은 0건**이었습니다.

| 실패 | 판정까지 시간 |
|---|---|
| 403, 알 수 없는 답, 빈 답 | 0.3초 |
| 429 | 7.9초, 8.7초 |
| 500 | 5.6초, 9.6초 |
| 연결 거부 | 11.7초, 12.1초 |

SDK 재시도는 `retries={"total_max_attempts": 5, "mode": "standard"}`입니다. JSON key가 중복된 정책은 제안이면 거절, 현재 정책이면 검토, `Version`이 `2012-10-17`이 아니면 검토로 보냅니다.

**호출 제한.** 첫 측정(시도 2회)에서 변경 4개를 동시에 검사했을 때 판정 180번 중 98번에서 두 번 모두 `TooManyRequestsException`이 났습니다(비교용 호출 900건이 섞여 있어 sample 단독 실행의 비율이 아님). 유료 검사 2종은 초당 5번까지 성공, 8번에서는 40번 중 5번이 거절됐습니다(이 계정, 5초씩 1회). [할당량 표](https://docs.aws.amazon.com/general/latest/gr/access-analyzer.html)에는 초당 한도가 없었습니다. 변경이 몰리면 queue로 호출 속도를 제한합니다.

## 6. 실행

필요 권한: `access-analyzer:ValidatePolicy`, `CheckNoNewAccess`, `CheckAccessNotGranted`, `CheckNoPublicAccess`(적용 예제는 `iam:GetRolePolicy`, `iam:PutRolePolicy`).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/iam-policy-auto-approval
cd assets/data/iam-policy-auto-approval && export AWS_DEFAULT_REGION=ap-northeast-2
jq .current cases/A01.json > current.json
python3 scripts/make_policy.py intents/A01.json --current current.json > proposed.json
python3 scripts/check_policy.py --type identity --current current.json --proposed proposed.json
```

종료 코드는 승인 0, 검토 10, 거절 20입니다. 적용은 **승인된 그 파일**만 붙입니다.

```bash
# ROLE: 역할 이름, W: 임시 폴더
ROLE=<role-name>; W=$(mktemp -d)
aws iam get-role-policy --role-name $ROLE --policy-name app --query PolicyDocument --output json > "$W/current.json"
python3 scripts/make_policy.py intents/A01.json --current "$W/current.json" > "$W/proposed.json"
if python3 scripts/check_policy.py --type identity --current "$W/current.json" --proposed "$W/proposed.json"; then
  aws iam put-role-policy --role-name $ROLE --policy-name app --policy-document "file://$W/proposed.json"
fi
```

CLI 한 번의 `check-no-new-access` `PASS`만으로 승인하지 않습니다. Deny 삭제 사례도 이 명령에는 `PASS`입니다.

## 7. 도입 순서와 통제

아래 순서는 측정이 아닌 권고입니다.

1. 짧은 저위험 목록(내용이 바뀌어도 되는 bucket 읽기, 자기 app metric)으로 시작합니다.
2. 처음에는 승인하지 않고 기록만 하며 사람의 결정과 비교합니다.
3. 반복 통과하는 검토 요청을 목록 후보로 모읍니다.
4. Deny 삭제와 trust 정책은 나중에 자동 승인 대상에 넣습니다.

저위험 목록과 검사 script는 **요청자가 수정할 수 없는 보호된 branch**에서 가져오고, 현재 정책은 IAM에서 직접 읽습니다. 검사 후 파일이나 정책이 바뀌면 다시 검사합니다.

## 측정 범위와 한계

36개 변경, 규칙, 도구를 한 사람이 만들었으므로 **실환경 정확도가 아니라 어떤 유형을 어떤 검사가 놓치는지**를 보는 자료입니다. bucket·trust 정책 8개의 실제 동작, 실패·제한 호출의 과금 여부, 다른 region·account의 한도는 확인하지 않았습니다. 측정 중 재시도 횟수를 늘리고 `Version` 처리를 추가했으며, 측정 뒤 조직·계정 조건 규칙을 더했습니다(36개 판정은 바뀌지 않음).

## 참고 자료

- [원문: 자동 승인해도 되는 IAM 정책 변경의 기준](https://blog.atomai.click/iam-policy-auto-approval/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/iam-policy-auto-approval)
- [CheckNoNewAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoNewAccess.html) · [CheckAccessNotGranted](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckAccessNotGranted.html) · [CheckNoPublicAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoPublicAccess.html) · [ValidatePolicy](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_ValidatePolicy.html) · [요금](https://aws.amazon.com/iam/access-analyzer/pricing/)
- [Kubernetes 인증과 인가](./02-kubernetes-auth-authz.md) · [퀴즈](../quizzes/security/23-iam-policy-auto-approval-quiz.md)
