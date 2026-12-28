# CVSS, EPSS, KEV를 결합한 취약점 패치 우선순위

> **re:Invent 2026 시리즈 · 10편**\
> **자료 기준**: CISA KEV 2026.12.23판, EPSS 월초 파일 18개(2025년 7월~2026년 12월), NVD 미러\
> **자료 수집일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

스캐너의 심각도 등급(대부분 CVSS)만으로 패치 순서를 정하면 무엇을 놓치는지 18개월치 공개 자료로 채점하고, 순서를 다시 정하는 절차를 정리합니다. AWS 자원은 사용하지 않았습니다.

## 1. 세 자료가 답하는 질문

| 자료 | 질문 | 형식 |
|---|---|---|
| [CVSS](https://www.first.org/cvss/v4-0/specification-document) | 악용되면 얼마나 심각한가 | 0~10점(9.0 이상 Critical, 7.0 High, 4.0 Medium) |
| [EPSS](https://www.first.org/epss/) | 30일 안에 악용 시도가 관측될 확률 | 0~100%, 매일 갱신 |
| [KEV](https://www.cisa.gov/known-exploited-vulnerabilities) | 실제 악용이 확인됐나 | CISA 목록 등재 여부 |

CVSS 사용 설명서는 [Base 점수만으로 위험을 판단하지 말라](https://www.first.org/cvss/v4-0/user-guide)고 적습니다. 점수는 CVE 하나마다 매기므로 **같은 서버의 다른 취약점과 연결되는지**도 알 수 없습니다. 2025년 7월 SharePoint 공격에서 CISA는 두 취약점(Microsoft 점수 기준 모두 9.0 미만)을 [이어 쓴 공격](https://www.cisa.gov/news-events/alerts/2025/07/20/update-microsoft-releases-guidance-exploitation-sharepoint-vulnerabilities)이라고 밝혔고, KEV 등재(7월 22일) 당일까지 [EPSS는 1% 미만](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)이었습니다.

## 2. 채점 방법

"KEV부터 고치면 KEV를 잘 막는다"는 순환 논리를 피하려고 시점을 분리했습니다.

```mermaid
flowchart LR
    A[매월 1일의<br/>CVSS·EPSS] --> B[기존 KEV 제외]
    B --> C[CVSS순 / EPSS순<br/>상위 k개 선택]
    C --> D[다음 1일까지<br/>새로 KEV에 오른 CVE를 채점]
```

- 18회 반복, 회차당 줄 세운 CVE 28만~41만 개. `k`는 그날 Critical(9.0 이상) 개수(전체의 약 14%). 채점 대상은 새로 KEV에 오른 494개 중 순서를 정한 날 이미 공개돼 있던 243개이며, 무작위 선택 기대치는 34개입니다.
- 점수는 **그날의 것**을 씁니다. NVD는 [KEV 항목을 우선 분석](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth)하므로 현재 점수에는 사후 정보가 섞입니다.
- 규칙은 결과를 보기 전에 [파일로 고정](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)했습니다. 동점은 무작위 선택의 기댓값으로 셉니다(2025-07-01 기준 9.8점만 25,490개).

## 3. 결과

- KEV 1,867개 중 CVSS 7.0 미만은 **214개(11.5%)**입니다. 전체 CVE에서는 47.3%입니다. CVSS가 쓸모없는 것은 아니지만, 7점 미만을 통째로 미루면 악용된 것의 약 9개 중 1개를 놓칩니다.
- 채점 대상 243개 중 "Critical만"은 112개를 잡고 **131개를 놓쳤습니다**(High 99, 7점 미만 30, 점수 없음 2).

| 조건(CVSS 대 EPSS, 미리 고친 개수) | 결과 | 판정 |
|---|---|---|
| 18개월, Critical 개수만큼 | 112 대 101 | 차이를 말할 수 없음(McNemar p=0.33) |
| 뒤 6개월(EPSS v5), Critical 개수만큼 | 52 대 29 | CVSS 우세(p=0.0008) |
| 앞 12개월(EPSS v4), 상위 10% | 36 대 65 | EPSS 우세 |

1~5%처럼 적게 고칠 때는 전체 기간에서 EPSS가 더 잡았지만 최근 모델 기간에는 확인되지 않았습니다. Critical 개수만큼 고칠 때 두 순서가 함께 잡은 것은 54개뿐이어서, 한쪽만 보면 다른 쪽이 잡은 47~58개를 놓칩니다.

**순서보다 큰 빈틈**: 18개월 동안 새로 KEV에 오른 494개 중 **251개(51%)는 순서를 정한 날 공개되지 않은 취약점**이었습니다. 공개 후 1일 이내 등재가 29%, 7일 이내 44%, 30일 이내 59%, 중앙값 12일(결과를 본 뒤 추가한 계산)입니다. 월 1회 주기로는 순서와 관계없이 늦습니다.

## 4. 권장 순서

다음은 측정 결과와 공식 지침을 합친 **작성자의 판단**입니다.

1. **KEV 등재 항목 우선.** 점수가 낮아도 먼저 고칩니다([FIRST도 EPSS와 무관하게 우선하도록 안내](https://www.first.org/epss/using-epss)). 예외: KEV에 없어도 인터넷에 열려 있고 공격을 자동화할 수 있으며 악용되면 전부 장악되는 것은 기한 14일의 내부 서버 KEV보다 앞에 둡니다.
2. 그 안에서는 **인터넷에 노출된 서버**부터.
3. 나머지는 CVSS 순서와 EPSS 순서에서 **번갈아** 선택. 추가 계산에서 Critical 개수만큼 고칠 때 115개로, 한쪽만 본 112개에 뒤지지 않았습니다(1%에서는 EPSS 단독이 더 많음: 34 대 38).
4. 노출 서버는 이미지 교체·재시작 때 Medium도 함께 처리(효과는 측정하지 못함).
5. **매일 다시** KEV 신규 등재를 대조합니다. 바로 패치할 수 없으면 접근 차단이나 기능 비활성화가 먼저입니다.

기한이 필요하면 CISA [BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk)(미국 연방기관 대상)를 출발점으로 쓸 수 있습니다. 노출 여부, KEV, 자동화 가능성, 전체 장악 여부를 묻습니다.

| 위치 | KEV 있음 | KEV 없음 |
|---|---|---|
| 인터넷 노출 | 3일(자동화 불가·부분 장악이면 14일) | 자동화+전체 장악 3일, 하나만이면 14일, 둘 다 아니면 60일 |
| 내부 | 자동화+전체 장악 3일, 아니면 14일 | 자동화 60일, 아니면 시스템 업그레이드 때 |

## 5. 내 목록에 적용

[`patch_order.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)는 Python 3.9 이상, 추가 설치 없이 동작합니다. 실행 전에 내용을 읽어 확인합니다.

```bash
curl -fsSLO https://blog.atomai.click/assets/data/patch-order/scripts/patch_order.py
python3 patch_order.py cves.txt              # 한 줄에 CVE 하나
python3 patch_order.py inspector-report.csv  # Amazon Inspector CSV 보고서
```

```text
순서  묶음  CVE              KEV 등재일    EPSS     CVSS
1     KEV   CVE-2025-4123    2026-12-16    98.81%   6.1
...
6     다음  CVE-2023-38545   -             78.32%   9.8
```

- CVE를 하나씩 조회하지 않고 KEV·EPSS 파일 전체를 받아 로컬에서 대조하므로 **보유 취약점 목록이 외부로 나가지 않습니다.**
- 자료를 받지 못하면 "없음"이 아니라 `확인 불가`로 표시하고 종료 코드 2를 반환합니다. `GHSA-` 같은 CVE 없는 항목은 개수만 알립니다.
- 서버 노출 여부는 알 수 없어 2단계는 직접 수행합니다. Inspector는 [CSV 보고서](https://docs.aws.amazon.com/inspector/latest/user/findings-managing-exporting-reports.html) 열 이름으로 만든 예시 파일로만 시험했습니다.

번갈아 선택하는 부분은 두 정렬 목록을 `zip`으로 묶고 이미 나온 CVE를 건너뛰며, 동점은 다른 점수와 CVE 번호로 풀어 결과가 재현됩니다.

## 6. 지표

발견 수 대신 **시작**(KEV 등재 시각, 이미 있었다면 최초 탐지 시각)부터 **끝**(재스캔에서 사라진 것을 확인한 시각)까지를 재고, 평균보다 **가장 오래 남은 항목**을 보고합니다. 패치 뒤에도 옛 kernel이 실행 중일 수 있으므로 배포 시각을 종료로 쓰지 않습니다.

## 한계

- "이어 쓰는 공격"의 빈도는 이 자료로 직접 재지 못합니다. 낮은 등급도 실제 악용된다는 것까지입니다.
- KEV는 악용 사례의 일부이며 늦게 오르기도 합니다. EPSS는 [악용 관측으로 학습](https://www.first.org/epss/how-it-works)하고 더 넓은 악용 시도를 예측하므로, 이 채점은 EPSS의 성능 평가가 아닙니다.
- McNemar 검정은 CVE의 독립을 가정해 p가 작게 나올 수 있습니다. 동점이 많은 구간은 달 단위 bootstrap 95% 구간으로 판정했습니다.
- 한 조직의 목록에서 같은 비율이 나오는지는 확인하지 않았습니다. NVD 자료를 사용하지만 NVD의 보증은 없으며 EPSS는 [FIRST](https://www.first.org/epss) 자료입니다.

## 참고 자료

- [원문: 심각도 점수만 본 패치 순서의 빈틈](https://blog.atomai.click/patch-order/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)
- [CISA·FBI Ivanti CSA 보고서](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-022a) · [EPSS 내려받기](https://www.first.org/epss/data) · [NVD](https://nvd.nist.gov/)
- [퀴즈](../quizzes/security/25-patch-prioritization-quiz.md)
