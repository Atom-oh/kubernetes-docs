# Lambda Web Functions의 동시성, 전역 상태와 비용

> **re:Invent 2026 시리즈 · 23편**\
> **측정 환경**: 서울 리전, Node.js 24, Express 5.3.0, CloudFront → `IamAuth` endpoint\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

기본 Lambda의 이벤트 함수는 실행 환경 하나가 한 번에 요청 하나를 처리합니다([Managed Instances](./02-lambda-managed-instances-break-even.md)는 환경 하나가 여러 요청을 처리합니다). [Lambda Web Functions](https://docs.aws.amazon.com/lambda/latest/dg/web-functions.html)는 한 환경이 여러 요청을 동시에 받습니다(상한 1~128, 기본 64, 환경당 2 vCPU·2 GB).

## 1. 동적 한도

설정한 상한은 **보장이 아닙니다.** [실제 한도](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-scaling.html)는 Lambda가 정하며 새 함수에서는 낮게 시작합니다.

| 동시 요청 200개에 답한 환경 | 수 |
|---|---|
| 이벤트 함수 | 191~198 |
| 갓 만든 Web Function | 59~73 |
| 분 단위 지속 부하 뒤 | 2~3 |

갓 만든 함수의 환경당 동시 처리는 2개였고 켜진 환경은 142~145개였습니다. 지속 부하 뒤에는 64개, 환경 5개였습니다. slot 수(환경 수 × 환경당 concurrency)가 동시 요청의 약 1.4~1.6배였으므로 약 70% 점유에서 새 환경을 켠 것과 맞는 숫자입니다(결과에서 역산한 값, 문서에 없음). 리전 기본 vCPU 할당량 2,000개는 환경 1,000개이므로, 한도 2인 함수는 동시 1,400개 안팎에서 할당량에 닿는다는 계산이 나옵니다.

`maxEnvironments`는 동시 처리량을, `rateLimit`은 초당 요청 수를 막습니다. 문서상 상한에 닿고 모두 차면 대기 없이 429이고, `lambda-web-error-type` header가 없는 503은 Lambda의 부하 차단입니다. 재시도는 idempotent 요청에만 backoff와 jitter로 합니다.

## 2. 전역 상태 결함

```js
// 결함: 모든 요청이 공유
let currentUser;
app.get('/me', async (req, res) => {
  currentUser = req.user;
  await loadProfile();            // 이 사이에 다른 요청이 덮어씀
  res.json({ user: currentUser });
});
// 수정: 요청 범위 변수
app.get('/me', async (req, res) => {
  const user = req.user;
  await loadProfile();
  res.json({ user });
});
```

서로 다른 사용자 40명의 동시 요청에서 다른 사람의 값을 받은 수입니다.

| 상태 | 답한 환경 | 전역 변수 | 수정 코드 |
|---|---|---|---|
| 새 함수 | 18 | 20~22 | 미측정 |
| 200개 요청 직후 | 40 | 0 | 0 |
| 지속 부하 뒤 | 4~5 | 33~36 | 0 |

**환경이 많이 떠 있으면 결함이 숨습니다.** 고정된 이름의 `/tmp` 파일도 같은 문제를 만들며 요청마다 고유한 이름을 써야 합니다. 배포 전에는 서버를 **한 프로세스**로 띄우고 서로 다른 사용자로 동시에 호출합니다(원문의 `scripts/local.sh`, 39/40 혼입 재현). 임시방편은 `maxConcurrencyPerEnvironment: 1`입니다.

## 3. 요금(서울 공개 단가로 추정)

이벤트 함수는 요청 수와 실행 시간×메모리를, Web Function은 요청 수, 실제 CPU 시간, **환경이 떠 있는 동안의 메모리**를 과금합니다.

- 90초 SSE 연결 200개: Web Function이 이벤트 함수(512 MB)의 약 1/8, 환경이 줄면 약 1/73.
- 0.2초 I/O 대기의 짧은 몰림: 지속 부하 전에는 Web Function이 약 33~35배 비쌌습니다. 요청 뒤에도 환경이 약 300초 떠 메모리가 요금의 약 90%였습니다.
- 지속 부하 뒤에는 약 1.4~1.5배였습니다. 하루 종일 지속하는 부하는 측정하지 않았습니다.

## 4. CPU bound handler

`pbkdf2Sync`가 event loop를 점유한 환경에서 가벼운 요청은 149~321 ms, 비동기 `pbkdf2`는 27~42 ms였습니다. 긴 JavaScript 계산은 `worker_threads`나 낮은 동시성이 필요합니다(측정하지 않음).

## 5. 배포와 보안

- Endpoint는 `AuthType: IamAuth`로 두고 CloudFront OAC와 `aws:SourceArn`이 지정한 배포만 허용합니다. 이는 호출 경로를 CloudFront로 제한할 뿐이므로 application 수준 인증(token 검증 등)을 함께 둡니다. 인증을 지정하지 않는 `aws lambda-web deploy`는 `ApplicationManaged`(공개) endpoint를 만듭니다.
- 새 revision은 설정을 상속하지 않으므로 기존 설정을 복사합니다. Weighted revision으로 10%부터 전환합니다. `Successful`은 2.2~3.2초에 됐지만 100% 전환 뒤에도 이전 버전 응답이 3.3~6.9초까지 왔습니다(rollback 뒤 v2 응답은 8.2~8.6초까지).
- Revision은 S3 원본 code를 참조하므로 artifact를 지우면 rollback할 수 없습니다([문서](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-code-s3.html)).
- Streaming timeout은 200이 유지된 채 내용만 끊기므로 종료 표식을 확인합니다. 환경 종료 시 `SIGTERM` 보장이 없으니 종료 시점 저장에 의존하지 않습니다.

## 한계

한도를 올리는 정확한 조건과 기억 기간, 상한 128, Python, 다른 리전은 측정하지 않았습니다. 62,865개 요청 중 2개가 500이었고 원인은 모릅니다.

## 참고 자료

- [원문](https://blog.atomai.click/lambda-web-functions-200-requests/) · [앱·template·script·원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-web-functions-200-requests)
- [퀴즈](../quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
