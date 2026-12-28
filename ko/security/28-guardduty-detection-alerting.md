# GuardDuty 탐지에서 알림까지: 지연, 집계, 누락 점검

> **re:Invent 2026 시리즈 · 15편**\
> **측정 환경**: 오하이오 리전(us-east-2), 기존 detector 설정 변경 없음(S3·Lambda protection 활성, finding 갱신 주기 6시간)\
> **측정일**: 2026년 12월 27일\
> **마지막 업데이트**: 2026년 12월 28일

GuardDuty가 켜져 있는 것과 알림이 도착하는 것은 별개입니다. 이 문서는 무해한 행동으로 탐지와 알림 시각을 재고, 알림에서 정보가 빠지는 지점과 점검 방법을 정리합니다. Runtime Monitoring은 [Runtime Security](./08-runtime-security.md)를 함께 보세요.

## 1. 경로

```mermaid
flowchart LR
    E[CloudTrail, S3 data events,<br/>Lambda network logs, S3 object scan] --> D[Detector<br/>리전마다]
    D --> F[Finding]
    F --> B[EventBridge 규칙] --> T[SNS·SQS·ticket]
```

- **EventBridge 규칙이 없으면 알림이 없습니다.** (Security Hub CSPM·S3 export는 별도 경로)
- 입력마다 켜는 단위가 다릅니다. CloudTrail management event는 [항상](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_data-sources.html), S3 data event는 S3 protection, **S3 object 내용 검사는 bucket별 [Malware Protection plan](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html)**입니다.

## 2. 측정 결과

각 행동을 12분 간격 5회 수행했습니다(시험 파일은 [EICAR](https://www.eicar.org/download-anti-malware-testfile/) 표준 문자열, 행동·CreatedAt·SQS 도착 시각 기록).

| 행동 | 탐지 유형(심각도) | 탐지 생성 중앙값(최소~최대) | 알림 도착 |
|---|---|---|---|
| EICAR upload | `Object:S3/MaliciousFile`(8.0) | 1.1초(0.8~1.5) | 26.2초 |
| Public Access Block 해제 | `Policy:S3/BucketBlockPublicAccessDisabled`(2.0) | 8분 58초(7:32~9:28) | 9분 6초 |
| Server access logging 해제 | `Stealth:S3/ServerAccessLoggingDisabled`(2.0) | 8분 55초(7:18~9:28) | 9분 7초(1회차) |

AWS는 [로그 기반 탐지에 약 15분](https://aws.amazon.com/blogs/security/get-to-know-amazon-guardduty-runtime-monitoring-for-amazon-ec2/)이 걸리며 SLA가 없다고 설명합니다. 위 값은 하루의 표본입니다.

**끝 상태가 같아도 결과가 다릅니다.** Logging을 켜 두었다가 끈 bucket은 5/5 탐지, 처음부터 꺼진 bucket은 0/5였고, plan을 켜기 전에 올라온 파일이나 plan이 없는 bucket의 파일도 0/5였습니다. GuardDuty finding은 **행동**을 봅니다. 기존 설정 상태는 [Security Hub CSPM S3 control](https://docs.aws.amazon.com/securityhub/latest/userguide/s3-controls.html)이나 AWS Config로, 기존 object는 [on-demand scan](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-on-demand.html)으로 확인합니다.

## 3. Finding 집계

같은 role이 bucket 5개의 logging을 껐을 때 첫 bucket만 새 알림이 왔고, 나머지는 [기존 finding에 합쳐졌습니다](https://docs.aws.amazon.com/guardduty/latest/ug/finding-aggregation.html)(`Count` 5). 갱신 알림은 [정해진 주기](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html)에 한 번 왔고 **마지막 bucket 하나만** 표시했습니다. 2~4번 bucket은 어느 알림에도 없었습니다. 합치는 기준은 유형마다 다릅니다.

따라서 "조용함"을 "멈춤"으로 읽지 말고, 해당 호출을 CloudTrail에서 모두 조회합니다.

```bash
aws cloudtrail lookup-events --region us-east-2 --start-time 2026-12-27T03:10:00Z \
  --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketLogging \
  --query 'Events[].CloudTrailEvent' --output json |
jq -r '.[] | fromjson
  | select(.errorCode == null and .requestParameters.BucketLoggingStatus.LoggingEnabled == null)
  | [.eventTime, .requestParameters.bucketName,
     .userIdentity.sessionContext.sessionIssuer.userName // .userIdentity.arn] | @tsv'
```

갱신 주기는 15분·1시간으로 줄일 수 있고 [Detective 문서](https://docs.aws.amazon.com/detective/latest/userguide/detective-recommendations.html)는 15분을 권합니다(GuardDuty 비용 영향 없음, 이 실험에서는 변경하지 않음).

```bash
# 미실행. Organizations에서 관리하면 관리자 계정에서만 가능
aws guardduty update-detector --detector-id <detector-id> --finding-publishing-frequency FIFTEEN_MINUTES
```

## 4. 심각도 filter

[문서 예시](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html)처럼 `"severity": [{"numeric": [">=", 4]}]`로 받으면 위 bucket 설정 finding(Low)은 한 번도 오지 않습니다. 제외 자체는 유효한 선택이지만 "알림 없음 = 아무 일 없음"은 아닙니다. 심각도로 버리기보다 High 이상은 당직 호출, Low·Medium은 일일 확인 채널로 **수신처를 나눕니다.**

## 5. 탐지되지 않았던 행동

처음 쓰는 role의 대량 읽기·삭제, VPC 밖 Lambda의 시험용 domain 조회, 문서용 예약 주소를 넣은 threat list 접속 시도는 5회 모두 finding이 없었습니다. **GuardDuty가 탐지하지 못한다는 뜻은 아닙니다.** 이상 행동 finding은 학습한 평소 모습과의 비교이고([S3 유형](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_finding-types-s3.html)), [Lambda protection](https://docs.aws.amazon.com/guardduty/latest/ug/lambda-protection.html)은 현재 flow log를 보며, threat list는 [공개 라우팅 주소에만](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_upload-lists.html) 적용됩니다. EC2용 시험 절차를 Lambda에 그대로 적용하지 않습니다. re:Invent 2026 [SEC501](https://youtu.be/OJh5UYolGPM)은 악성 이벤트 비율이 낮으면 정확한 탐지기도 경보의 대부분이 오탐이 되므로 개별 event가 아니라 **묶음**에 경보를 낸다고 설명합니다.

## 6. 점검 절차

[`check-gaps.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)(읽기 전용, Python·boto3)는 꺼진 protection, scan 대상이 아닌 bucket, 알림이 없는 심각도를 찾습니다. 종료 코드 0/10/30(정상/빈틈/읽기 실패). Detector가 리전별이므로 리전마다 실행하며, 기본 event bus만 읽고 수신처는 확인하지 않습니다.

```bash
python3 check-gaps.py --region us-east-2 --bucket <bucket-name>
```

알림 연결의 최소 구성은 SNS topic, 해당 rule만 publish하도록 `aws:SourceArn`을 건 topic policy, `detail.service.count`를 포함한 input transformer입니다. `count`가 늘었다면 CloudTrail에서 반복 호출을 확인합니다.

### Sample finding의 한계

`create-sample-findings`는 규칙과 수신처 연결만 확인합니다. API·EventBridge의 제목에는 `[SAMPLE]`이 없었으므로 `service.additionalInfo.sample`로 구분합니다. 반복 sample은 바로 와서 **갱신 알림 지연은 재현되지 않고**, scan 대상 여부와 탐지 시간도 확인할 수 없습니다.

## 권장 순서

1. 사용하는 리전마다 점검해 detector와 알림 누락을 확인합니다.
2. 외부 upload bucket에 Malware Protection plan을 켜고 [`ACTIVE` 확인 후](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html) 시험합니다([비용](https://aws.amazon.com/guardduty/pricing/)).
3. 갱신 주기를 정합니다.
4. 기존 설정 문제는 Security Hub CSPM/Config로 찾습니다.
5. 조직 고유의 금지 행동은 [Custom Detection Rules](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html)를 검토합니다(미시험).

## 한계

행동 11가지를 5회씩(Lambda 반복은 독립 표본이 아님), 한 리전에서 180분 이상 기다린 결과입니다. 갱신 알림 시각, 반복 sample 알림은 1회 관찰입니다. 이상 행동 finding의 발생 조건, 공개 주소 threat list, [preview 기능](https://docs.aws.amazon.com/guardduty/latest/ug/what-is-guardduty.html)(Investigation)은 확인하지 않았습니다.

## 참고 자료

- [원문: GuardDuty 탐지부터 알림까지의 시간과 빈틈](https://blog.atomai.click/guardduty-detection-gaps/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)
- [IND3350 Visa 발표](https://youtu.be/U-u1nGpLzyY) · [퀴즈](../quizzes/security/28-guardduty-detection-alerting-quiz.md)
