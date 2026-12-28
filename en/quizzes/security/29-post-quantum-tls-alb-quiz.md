# Verifying Post-Quantum TLS on ALB and AWS APIs Quiz

1. Default policy of an HTTPS listener created by CLI without one?
   - A) ELBSecurityPolicy-2016-08
   - B) TLS13-1-2-Res-PQ-2025-09
   - C) TLS13-1-3-PQ
   - D) Creation fails

<details>
<summary>Show Answer</summary>

**Answer: A) ELBSecurityPolicy-2016-08**

**Explanation:**
It has no TLS 1.3, so no PQ.

</details>

2. With a PQ policy enabled, what about classical clients?
   - A) TLS errors
   - B) They still connect classically
   - C) All are rejected
   - D) They become PQ

<details>
<summary>Show Answer</summary>

**Answer: B) They still connect classically**

**Explanation:**
PQ policies do not enforce PQ (TLS 1.3-only ones reject TLS 1.2 clients).

</details>

3. How is the ALB-to-target policy decided?
   - A) Independently per listener
   - B) Chosen by the client
   - C) Per load balancer from its listener policies
   - D) Set per target group

<details>
<summary>Show Answer</summary>

**Answer: C) Per load balancer from its listener policies**

**Explanation:**
Any PQ listener applies the PQ backend policy.

</details>

4. Why does AL2023 OpenSSL 3.5.8 not offer PQ by default?
   - A) Version too old
   - B) ALB refuses
   - C) No TLS 1.3
   - D) The system crypto policy lacks ML-KEM

<details>
<summary>Show Answer</summary>

**Answer: D) The system crypto policy lacks ML-KEM**

**Explanation:**
Apply `DEFAULT:PQ`.

</details>

5. What properly proves PQ was negotiated?
   - A) Key exchange field in ALB connection log or CloudTrail keyExchange
   - B) Seeing TLSv1.3
   - C) The cipher suite name
   - D) HTTP 200

<details>
<summary>Show Answer</summary>

**Answer: A) Key exchange field in ALB connection log or CloudTrail keyExchange**

**Explanation:**
TLS 1.3 suite names omit key exchange.

</details>

[Back to the document](../../security/29-post-quantum-tls-alb.md)
