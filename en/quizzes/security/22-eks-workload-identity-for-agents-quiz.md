# EKS Workload Identity: Issuance, Access Control and External API Authentication Quiz

1. Three Pods of one ServiceAccount get identities from the default template. What is the result?
   - A) All three get the same identity
   - B) A different identity per Pod name
   - C) A different identity per node
   - D) No identity is issued

<details>
<summary>Show Answer</summary>

**Answer: A) All three get the same identity**

**Explanation:**
The default path is per ServiceAccount.

</details>

2. Which two condition keys should a bucket policy check together?
   - A) `aws:OriginIdentity/Subject` and `aws:OriginIdentity/Issuer`
   - B) `aws:SourceIp` and `aws:UserAgent`
   - C) `aws:PrincipalArn` and `s3:prefix`
   - D) `sts:RoleSessionName` and `aws:Region`

<details>
<summary>Show Answer</summary>

**Answer: A) `aws:OriginIdentity/Subject` and `aws:OriginIdentity/Issuer`**

**Explanation:**
Names are unique only within a provider.

</details>

3. You excluded a workload from the attestation policy. What is true for running Pods?
   - A) They can keep the identity up to 6 hours until renewal
   - B) All tokens are revoked immediately
   - C) Only JWTs fail immediately
   - D) The Pods are deleted automatically

<details>
<summary>Show Answer</summary>

**Answer: A) They can keep the identity up to 6 hours until renewal**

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
   - A) Check `iss`, `aud`, `exp` and `sub` to authorize
   - B) Ask AWS each time
   - C) Store the token in logs
   - D) Request a CSR

<details>
<summary>Show Answer</summary>

**Answer: A) Check `iss`, `aud`, `exp` and `sub` to authorize**

**Explanation:**
A signature only shows it was issued.

</details>

[Back to the document](../../security/22-eks-workload-identity-for-agents.md)
