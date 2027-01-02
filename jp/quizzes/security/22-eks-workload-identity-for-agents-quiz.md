# EKS ワークロード ID：発行、アクセス制御、外部 API 認証クイズ

1. 1 つの ServiceAccount に属する 3 つの Pod が、デフォルトテンプレートから ID を取得します。どうなりますか？
   - A) ID は発行されない
   - B) 3 つすべてが同じ ID を取得する
   - C) Pod 名ごとに異なる ID を取得する
   - D) ノードごとに異なる ID を取得する

<details>
<summary>回答を表示</summary>

**回答: B) 3 つすべてが同じ ID を取得する**

**説明:**
デフォルトの方式では、ServiceAccount ごとに ID が割り当てられます。

</details>

2. バケットポリシーで組み合わせて確認すべき条件キーはどれですか？
   - A) `aws:PrincipalArn` と `s3:prefix`
   - B) `sts:RoleSessionName` と `aws:Region`
   - C) `aws:OriginIdentity/Subject` と `aws:OriginIdentity/Issuer`
   - D) `aws:SourceIp` と `aws:UserAgent`

<details>
<summary>回答を表示</summary>

**回答: C) `aws:OriginIdentity/Subject` と `aws:OriginIdentity/Issuer`**

**説明:**
名前はプロバイダー内でのみ一意です。

</details>

3. ワークロードをアテステーションポリシーの対象から除外しました。実行中の Pod について正しいのはどれですか？
   - A) すべてのトークンが直ちに失効する
   - B) JWT だけが直ちに無効になる
   - C) Pod が自動的に削除される
   - D) 更新されるまでは、最大 6 時間 ID を保持できる

<details>
<summary>回答を表示</summary>

**回答: D) 更新されるまでは、最大 6 時間 ID を保持できる**

**説明:**
発行済みの認証情報は取り消せません。

</details>

4. AWS への呼び出しを引き続き機能させながら、新しい JWT だけをブロックするにはどうすればよいですか？
   - A) ロールで、その Subject と Issuer に対する `sts:GetWebIdentityToken` を拒否する
   - B) アテステーションポリシーで対象から除外する
   - C) プロバイダーを削除する
   - D) テンプレートを削除する

<details>
<summary>回答を表示</summary>

**回答: A) ロールで、その Subject と Issuer に対する `sts:GetWebIdentityToken` を拒否する**

**説明:**
ほかの方法では、AWS 認証情報にも影響します。

</details>

5. サービスが JWT の署名を検証しました。ほかに何をする必要がありますか？
   - A) CSR を要求する
   - B) 認可のために `iss`、`aud`、`exp`、`sub` を確認する
   - C) 毎回 AWS に問い合わせる
   - D) トークンをログに保存する

<details>
<summary>回答を表示</summary>

**回答: B) 認可のために `iss`、`aud`、`exp`、`sub` を確認する**

**説明:**
署名からわかるのは、そのトークンが発行されたということだけです。

</details>

[ドキュメントに戻る](../../security/22-eks-workload-identity-for-agents.md)
