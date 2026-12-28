# S3와 DynamoDB 기반의 chunk 단위 파일 저장 퀴즈

1. 파일 앞에 1 byte를 끼워도 대부분의 chunk가 유지되는 방식은?
   - A) 파일 전체 hash
   - B) multipart 8MiB
   - C) content-defined chunking
   - D) 64KiB 고정 분할

<details>
<summary>정답 보기</summary>

**정답: C) content-defined chunking**

**설명:**
경계가 내용으로 정해집니다.

</details>

2. `IfNoneMatch="*"`가 막는 것은?
   - A) 중복 전송
   - B) 모든 요청 요금
   - C) gc
   - D) 같은 key의 중복 저장

<details>
<summary>정답 보기</summary>

**정답: D) 같은 key의 중복 저장**

**설명:**
거절된 요청도 body를 보내며 과금됩니다.

</details>

3. gc가 업로드 중인 파일을 깨뜨리는 이유는?
   - A) 새 chunk가 아직 어떤 이름에서도 닿지 않는다
   - B) S3가 eventually consistent해서
   - C) DynamoDB가 느려서
   - D) chunk가 암호화되어서

<details>
<summary>정답 보기</summary>

**정답: A) 새 chunk가 아직 어떤 이름에서도 닿지 않는다**

**설명:**
조각을 먼저 올리고 이름을 마지막에 쓰기 때문입니다.

</details>

4. 효과가 거의 사라지는 처리 순서는?
   - A) 비압축 log의 chunking
   - B) client-side 암호화 후 chunking
   - C) chunking 후 chunk별 압축
   - D) S3 server-side 암호화

<details>
<summary>정답 보기</summary>

**정답: B) client-side 암호화 후 chunking**

**설명:**
암호화는 같은 내용도 다른 byte로 만듭니다.

</details>

[본문으로 돌아가기](../../storage/04-chunked-file-storage.md)
