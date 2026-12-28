# EBS Multi-AZ 볼륨을 이용한 EC2 자체 운영 DB의 장애 전환 퀴즈

1. Primary instance가 죽었습니다. EBS Multi-AZ 볼륨은 무엇을 합니까?
   - A) 자동으로 standby에 전환한다
   - B) DB를 시작한다
   - C) DNS를 바꾼다
   - D) 데이터를 다른 AZ에 유지할 뿐 전환은 직접 호출해야 한다

<details>
<summary>정답 보기</summary>

**정답: D) 데이터를 다른 AZ에 유지할 뿐 전환은 직접 호출해야 한다**

**설명:**
`FailoverVolumes` 호출은 직접 구현합니다.

</details>

2. M 구성의 RTO를 주로 결정하는 것은?
   - A) 남은 redo·WAL의 crash recovery
   - B) 볼륨 전환 시간
   - C) DNS TTL만
   - D) 인스턴스 타입 이름

<details>
<summary>정답 보기</summary>

**정답: A) 남은 redo·WAL의 crash recovery**

**설명:**
측정에서 공백의 84~90%가 복구였습니다.

</details>

3. `SourceActiveAvailabilityZone`은 어떻게 설정해야 합니까?
   - A) 비워 둠
   - B) Primary의 원래 AZ를 설정값으로 고정
   - C) 매번 DescribeVolumes 값
   - D) standby AZ

<details>
<summary>정답 보기</summary>

**정답: B) Primary의 원래 AZ를 설정값으로 고정**

**설명:**
매번 읽으면 전환을 되돌릴 수 있습니다.

</details>

4. PostgreSQL 장애 감지에 TCP 연결 확인이 부족한 이유는?
   - A) 방화벽이 항상 막는다
   - B) 포트가 매번 바뀐다
   - C) 종료 중에도 listen하면서 연결을 거절한다
   - D) TCP를 쓰지 않는다

<details>
<summary>정답 보기</summary>

**정답: C) 종료 중에도 listen하면서 연결을 거절한다**

**설명:**
프로토콜 수준으로 확인합니다.

</details>

5. 오판 전환 시 fencing이 보장하지 않는 것은?
   - A) 옛 primary의 I/O 차단
   - B) 데이터 분기 방지
   - C) 새 primary의 쓰기
   - D) 옛 primary에 붙은 client 연결을 끊는 것

<details>
<summary>정답 보기</summary>

**정답: D) 옛 primary에 붙은 client 연결을 끊는 것**

**설명:**
Client timeout이 필요합니다.

</details>

[본문으로 돌아가기](../../storage/03-ebs-multi-az-db-failover.md)
