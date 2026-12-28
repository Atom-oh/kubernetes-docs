# EKS Workload Identity: Issuance, Access Control and External API Authentication Quiz

1. Three Pods of one ServiceAccount get identities from the default template. What is the result?
   - A) No identity is issued
   - B) All three get the same identity
   - C) A different identity per Pod name
   - D) A different identity per node

<details>
<summary>Show Answer</summary>

**Answer: B) All three get the same identity**

**Explanation:**
The default path is per ServiceAccount.

</details>

2. Which two condition keys should a bucket policy check together?
   - A) `aws:PrincipalArn` and `s3:prefix`
   - B) `sts:RoleSessionName` and `aws:Region`
   - C) `aws:OriginIdentity/Subject` and `aws:OriginIdentity/Issuer`
   - D) `aws:SourceIp` and `aws:UserAgent`

<details>
<summary>Show Answer</summary>

**Answer: C) `aws:OriginIdentity/Subject` and `aws:OriginIdentity/Issuer`**

**Explanation:**
Names are unique only within a provider.

</details>

3. You excluded a workload from the attestation policy. What is true for running Pods?
   - A) All tokens are revoked immediately
   - B) Only JWTs fail immediately
   - C) The Pods are deleted automatically
   - D) They can keep the identity up to 6 hours until renewal

<details>
<summary>Show Answer</summary>

**Answer: D) They can keep the identity up to 6 hours until renewal**

**Explanation:**
Issued credentials cannot be revoked.

</details>

4. How do you block only new JWTs while AWS calls keep working?
   - A) Deny `sts:GetWebIdentityToken` for that Subject and Issuer on the role
   - B) Exclude it in the attestation policy
   - C) Delete the provider
   - D) Delete the template

<details>
<summary>Show Answer</summary>

**Answer: A) Deny `sts:GetWebIdentityToken` for that Subject and Issuer on the role**

**Explanation:**
The other methods also affect AWS credentials.

</details>

5. A service verified the JWT signature. What else must it do?
   - A) Request a CSR
   - B) Check `iss`, `aud`, `exp` and `sub` to authorize
   - C) Ask AWS each time
   - D) Store the token in logs

<details>
<summary>Show Answer</summary>

**Answer: B) Check `iss`, `aud`, `exp` and `sub` to authorize**

**Explanation:**
A signature only shows it was issued.

</details>

[Back to the document](../../security/22-eks-workload-identity-for-agents.md)
