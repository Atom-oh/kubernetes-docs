# 형식 검증된 VM 격리의 보장 범위

> **re:Invent 2026 시리즈 · 5편**\
> **시험 환경**: Verus 0.2026.12.20, Rust 1.100.1, arm64 Linux의 Ubuntu 24.04 컨테이너\
> **마지막 업데이트**: 2026년 12월 28일

AWS Nitro Isolation Engine은 VM 사이의 격리를 기계가 검사하는 증명으로 확인했다고 발표된 구성 요소입니다. 이 문서는 그 증명이 **어떤 명세를, 어떤 모형에서, 무엇을 가정하고** 보장하는지를 정리합니다. 작은 Rust 모형을 Verus로 직접 증명한 결과로 형식 검증의 실패 유형 세 가지를 확인합니다.

이 문서는 엔진을 시험한 결과가 아닙니다. 아래 실험 결과는 Nitro Isolation Engine이 안전하다는 증거도, 위험하다는 증거도 아닙니다.

## 1. Nitro Isolation Engine의 위치

Nitro Isolation Engine은 hypervisor에서 VM 격리를 담당하는 부분을 분리한 Rust 프로그램입니다. 나머지 hypervisor는 guest 메모리에 직접 접근하지 않고 정해진 hypercall로 엔진에 요청합니다. AWS 발표에 따르면 2025년 re:Invent에서 처음 공개됐고, 2026년 6월 11일부터 [모든 Graviton5 instance에 제공](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/)됩니다.

```mermaid
flowchart TB
    VMA[Guest VM A] --> HV
    VMB[Guest VM B] --> HV
    HV[Hypervisor<br/>scheduling, device] -->|hypercall| NIE[Nitro Isolation Engine<br/>Rust, VM 생성, vCPU, 메모리]
    NIE --> HW[Graviton5 hardware]
    PROOF[Isabelle/HOL proof<br/>µRust model] -. 검증 대상 .-> NIE
```

증명 크기는 자료 시점에 따라 약 26만 줄([TYPES 공지](https://lists.seas.upenn.edu/pipermail/types-announce/2025/012222.html), 2025년 12월)에서 약 33만 줄([백서](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf), 2026년 6월)입니다. 이는 **모형과 증명**의 줄 수이며 엔진 코드의 크기도, 보장 범위도 아닙니다.

## 2. 증명과 시험의 차이

| 구분 | 무작위 시험 | 형식 검증 |
|---|---|---|
| 확인 대상 | 실제로 실행한 입력 | 모형 안의 모든 입력 |
| 전제 | 시험 설정이 결함 조건에 도달해야 함 | 모형과 가정이 실제와 같아야 함 |
| 실패의 의미 | 반례가 실행으로 나옴 | 명세를 만족한다고 **보이지 못함** |

백서의 예로, 64비트 인자 3개를 받는 명령 하나의 입력 공간은 2^192입니다. 전수 시험은 불가능하고, 증명은 "임의의 값"을 한 번에 다룹니다.

## 3. 재현 가능한 작은 모형

Hypervisor가 VM에 page를 나눠 주고 회수하는 동작을 약 90줄의 Rust로 옮기고, 명세와 증명 hint 약 110줄을 붙였습니다. page의 `owner[p]`가 0이면 빈 page, `vm + 1`이면 해당 VM의 page입니다. 명세 두 개는 백서의 **single ownership**과 **scrub-before-reuse**를 본떴습니다.

```mermaid
sequenceDiagram
    participant A as VM A
    participant E as page allocator
    participant B as VM B
    A->>E: alloc(slot)
    E-->>A: 0으로 채워진 page p, owner[p]=A+1
    A->>E: write(p, secret)
    A->>E: release(slot)
    E->>E: scrub(p): 모든 word를 0으로
    E->>E: owner[p]=0
    B->>E: alloc(slot)
    E-->>B: page p (내용은 0)
```

할당 성공 시의 사후 조건은 새 page가 0이고 **다른 VM이 보는 내용은 바뀌지 않는다**는 것을 함께 말합니다.

```rust
if ok {
    &&& valid(w, vm, slot)
    &&& !mapped(w, vm, slot)
    &&& w2 =~~= put(w, vm, slot, Some(zeros(words)))
}
```

소유자가 하나라는 성질은 표 전체에 대한 전칭 명제입니다. `forall`이므로 VM이 4개든 256개든 같은 증명이 적용됩니다.

Verus는 [함수 단위로](https://verus-lang.github.io/verus/guide/requires_ensures.html) 검증합니다. `release`를 검증할 때는 `scrub`의 본문이 아니라 `scrub`의 `ensures`만 사용합니다.

```rust
pub fn release(&mut self, vm: usize, slot: usize) -> (ok: bool)
    requires old(self).inv(),
    ensures final(self).inv(), final(self).words == old(self).words, final(self).slots == old(self).slots,
        release_ok(old(self).world(), final(self).world(), vm, slot, ok),
{
    match self.lookup(vm, slot) {
        None => false,
        Some(p) => {
            self.scrub(p);
            self.table[vm][slot] = None;
            self.owner[p] = 0;
            true
        }
    }
}
```

반복문도 [분리해서 검증](https://verus-lang.github.io/verus/guide/while.html)하므로 `invariant`와 종료를 보이는 `decreases`가 필요합니다.

### 실행 방법

git과 Docker만 필요합니다(이미지 약 1GB, AWS 계정 불필요, x86에서는 실행하지 않았습니다).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/verified-vm-isolation
cd assets/data/verified-vm-isolation/scripts
docker build -t page-proof .
docker run --rm -it page-proof
```

```text
$ verus --no-cheating src/main.rs
verification results:: 13 verified, 0 errors
$ patch -p1 < variants/01-bug.patch      # release()에서 scrub 호출 제거
$ verus src/main.rs
error: postcondition not satisfied
verification results:: 12 verified, 1 errors
```

`--no-cheating`은 `external_body`처럼 검증을 건너뛰고 믿게 하는 표시를 거부하는 option입니다.

## 4. 결함 10개에 대한 비교

결함과 시험 횟수를 [실행 전에 고정](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/verified-vm-isolation/plan.md)했습니다. 시험은 값을 고르게 뽑는 `uniform`과 0, 최댓값, VM 255~257개 같은 경계값을 섞는 `edge` 두 가지입니다. 각 동작마다 별도로 작성한 reference model과 모든 VM의 내용을 비교합니다.

- **7개 결함**은 `uniform` 시험도 중앙값 19~2,102번째(가장 늦은 것 5,967번째) 동작에서 잡았습니다.
- **7번**(값의 하위 32비트만 확인하고 scrub 생략): `edge`는 바로 잡았고 `uniform`은 놓쳤습니다.
- **8번**(owner 번호를 `u8`에 저장, 256번째 VM이 "주인 없음"이 됨): VM 4개로 고정한 `uniform`은 도달할 수 없습니다(`edge`는 VM 255~257개 판을 섞습니다).
- **9번**(쓰기 횟수를 `u8`로 세어 256번이면 0): 판당 200 동작인 시험은 도달할 수 없습니다. 판당 5,000 동작으로 늘려도(`uniform`만) 잡지 못했습니다.
- **증명은 10개를 모두 거부**했습니다. 무작위 시험은 10억 번씩 실행해도 `uniform` 3개, `edge` 1개를 놓쳤습니다.

증명은 값을 찾아 주는 것이 아니라 **성립한다고 보일 수 없는 줄**을 보고합니다.

```text
error: invariant not satisfied before loop
  --> src/pages.rs:76:23
76 |             invariant me == vm + 1, *self == *old(self), self.inv(), p <= self.owner@.len(),
   |                       ^^^^^^^^^^^^
note: recommendation not met: value may be out of range of the target type …
73 |         let me = (vm + 1) as u8;
```

반대로 **증명 실패가 곧 결함은 아닙니다.** page를 뒤에서부터 지우도록 바꾸면 결과는 같지만 "앞의 i칸이 0"이라는 `invariant`가 맞지 않아 거부되고, `invariant`와 `decreases` 두 줄을 고치면 통과합니다. 코드를 바꿀 때 증명도 유지해야 하는 비용입니다.

## 5. 증명을 통과하지만 정보가 새는 세 가지 유형

세 변형 모두 `13 verified, 0 errors`를 받았습니다.

| 유형 | 변형 | `--no-cheating` | 무작위 시험 10억 번 |
|---|---|---|---|
| A. 명세 누락 | 할당 사후 조건과 invariant에서 "0으로 채움"을 빼고 scrub 제거 | 통과 | 두 방식 모두 시드 5개에서 검출(16~88번째 동작) |
| B. 잘못된 신뢰 가정 | 16 word를 지운다고 `external_body`로 선언하고 8 word만 지움 | **거부** | 두 방식 모두 통과(호출 경로에 도달하지 않음) |
| C. 모형 밖의 channel | 쓴 적 없는 page는 scrub 생략 | 통과 | 통과 |

**A. 명세 누락.** 도구는 적어 둔 명세를 정확히 확인합니다. "0으로 채운다"를 빼면 새 VM이 이전 VM의 값을 읽는 코드도 통과합니다.

```text
$ /tmp/A-spec-gap peek
VM 1이 새 페이지를 받음: true
VM 1이 읽은 내용: VM0-secret-key-0123456789-abcdef
```

**B. 신뢰 가정.** [`external_body`](https://verus-lang.github.io/verus/guide/reference-attributes.html)는 함수 본문을 보지 않고 명세를 참으로 가정합니다. 본문과 명세가 달라도 기본 설정은 알리지 않습니다. 시험의 page가 8 word 이하라 이 경로를 호출하지 않았고, `uniform` 방식에서 page만 32 word로 키우자 시드 5개 모두 141번째 동작 안에 잡았습니다. 시험은 증명이 가정한 부분을 보완하지만, **그 코드가 실제로 호출되는 설정에서만** 그렇습니다.

**C. 시간 channel.** 모형에는 시간이 없으므로 시간에 관한 성질은 표현할 수 없습니다. 256 page(1MiB)를 정리하는 `destroy` 호출의 시간으로 VM이 메모리에 썼는지 추정한 결과입니다(시드 25개, 코드마다 25,000번).

| 코드 | 맞힌 횟수 |
|---|---|
| 쓴 page만 scrub(C) | 24,999 / 25,000 |
| 항상 scrub(정상) | 12,824 / 25,000 (51.3%) |

C의 시간은 "안 씀"이 약 0.7µs, "씀"이 대개 약 52µs이며(가끔 90µs 이상), 다른 작업이 도는 장비라 절대값보다 두 분포가 갈린다는 점만 의미가 있습니다. 정상 코드의 51.3%는 시드 단위로 다시 계산하면 t≈2.1로, 실제 치우침일 가능성은 있으나 강한 근거는 아니며 원인은 확인하지 못했습니다. 한 프로그램 안에서의 측정이며 VM 사이를 잰 것이 아닙니다.

두 명세를 모두 지켜도 **안전성 이외의 성질**은 따로 적어야 합니다. page가 1개일 때 "남은 page가 없다"는 응답만으로 VM 0이 VM 1에 값을 전달할 수 있었고, 반납 후 `owner`를 되돌리지 않는 코드는 `13 verified`를 받고도 세 번째 할당부터 실패했습니다.

## 6. 엔진 문서가 밝힌 가정과 범위

아래는 AWS 문서의 내용을 옮긴 것이며 직접 확인하지 않았습니다(2026년 12월 27일 확인).

| 구분 | 문서의 내용 | 보완 수단(문서) |
|---|---|---|
| 명세 | 명세가 의도와 같다고 가정. 허용하는 정보 흐름을 너무 넓게 적으면 증명은 되지만 보장이 약해짐 | 개발팀과 검증팀이 명세를 공유하고 declassification 항목을 명시 |
| 신뢰 가정 | Rust compiler, Graviton5 hardware, bootloader와 firmware, Isabelle kernel과 runtime, Rust→µRust 수작업 번역, page table bit layout 단순화 | compiler·번역·page table은 실제 binary의 실행 기록을 모형에 대입하는 시험(hardware는 일부만). bootloader·firmware는 옳다고 가정 |
| 모형 밖 | cache, branch prediction, speculative execution | 비밀을 엔진 주소 공간에서 제외(해당 VM을 실행하는 구간은 예외), L1 cache 비공유 |
| 범위 | VM 생성·설정, vCPU와 메모리 관리. abort 처리는 일부. 장치 관리, virtual interrupt, live update와 migration은 미포함. 다중 CPU 동시 실행은 모형에 없음 | 일반 시험, lock 규칙. lock은 Iris와 Verus로 별도 증명. 다만 모형 밖 코드의 오류는 증명을 무효화할 수 있음 |

문서가 말하는 성질은 confidentiality와 integrity, functional correctness, runtime error 부재, memory safety입니다. **availability는 포함되지 않습니다.** 다룬 동작이 종료하고 lock에서 deadlock이 없다는 것과 "server가 멈추지 않는다"는 다릅니다. guest 안의 취약점이나 security group 설정도 이 증명과 무관합니다.

백서는 scrub-before-reuse가 항상 수행되고, scrub이 끝나기 전에는 새 owner가 page를 볼 수 없음을 증명했다고 적습니다. 글자 그대로면 이미 0인 page도 건너뛰지 않습니다. 증명한 명세가 "scrub 동작이 일어난다"인지 "새 owner가 보는 내용이 0이다"인지는 문서의 문장만으로 가릴 수 없었습니다. 후자라면 유형 C와 같은 생략 코드도 통과할 수 있습니다(이 부분은 해석입니다). 처리 시간 자체로 새는 channel을 어떻게 다루는지는 백서에서 찾지 못했습니다.

## 7. "형식 검증됨"을 평가하는 점검 항목

1. 어떤 성질을 증명했는가(confidentiality, memory safety, functional correctness 등).
2. 범위는 어디까지이며 빠진 기능은 무엇으로 확인하는가.
3. 무엇을 신뢰 가정으로 두었는가(compiler, hardware, proof tool, 수작업 모형).
4. 모형에 없는 channel(시간, cache, concurrency, resource exhaustion)은 무엇으로 막는가.
5. 증명한 code와 실행 중인 code가 같은가. 백서는 boot 시 검증된 version인지 원격으로 확인하고 live update에는 서명된 기록을 이어 붙인다고 설명합니다(update 기능 자체는 증명 범위 밖). 배포마다 재증명하는지는 문서에서 찾지 못했습니다.
6. 제3자가 확인할 수 있는가. AWS는 2026년 6월에 source와 proof를 검토 가능하게 **할 계획**이라고 밝혔고, 이후 공개 여부는 확인하지 못했습니다. 증명에 쓴 [AutoCorrode](https://github.com/awslabs/AutoCorrode)는 공개되어 있습니다.

## 측정 범위와 한계

- 직접 실행: 코드 24벌의 증명, 결함마다 두 방식의 무작위 시험(시드 5개, 시드마다 최대 2억 번), 시간 추정 실험(코드마다 25,000번).
- 사후에 추가: 32 word page 시험, 판당 5,000 동작 시험, 시간 실험 시드 25개로 재측정(처음 5개의 정상 코드 52.3%는 본문 값에 넣지 않음).
- 모형은 단일 CPU의 순차 실행만 다룹니다. multi-CPU, device, cache는 없습니다.
- 확인하지 못한 것: 엔진의 실제 동작과 proof 파일, x86 실행.

## 참고 자료

- [수학으로 증명한 VM 격리의 보장과 빈틈(원문)](https://blog.atomai.click/verified-vm-isolation/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/verified-vm-isolation)
- [Nitro Isolation Engine 소개](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/) · [백서](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)
- [Amazon Science: 증명 구조](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) · [ITP 2026 초록](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2026.1)
- [Verus guide](https://verus-lang.github.io/verus/guide/) · [Kani](https://model-checking.github.io/kani/)
- [커널 공유 컨테이너](../kernel/04-containers-share-kernel.md) · [퀴즈](../quizzes/security/21-verified-vm-isolation-quiz.md)
