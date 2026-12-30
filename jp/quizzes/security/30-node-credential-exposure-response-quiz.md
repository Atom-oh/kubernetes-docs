# Podからノード認証情報へのアクセス遮断とセッション失効に関するクイズ

1. Pod Identityを使用するPodのIMDSへの経路について、正しい記述はどれですか？
   - A) Pod Identityが経路を自動的に遮断する
   - B) ノードロールが削除される
   - C) IMDSv1のみが遮断される
   - D) 経路が遮断されていない限り、ノードロールの認証情報を取得できる

<details>
<summary>解答を表示</summary>

**解答: D) 経路が遮断されていない限り、ノードロールの認証情報を取得できる**

**解説:**
SDKは専用ロールを最初に使用するだけです。

</details>

2. ホップ制限1で遮断できないものはどれですか？
   - A) hostNetwork Pod
   - B) 通常のPodからのIMDSv2トークンリクエスト
   - C) すべてのNamespaceの通常のPod
   - D) IRSAを使用する通常のPod

<details>
<summary>解答を表示</summary>

**解答: A) hostNetwork Pod**

**解説:**
hostNetworkはノードのネットワークを直接使用します。

</details>

3. 先に失効させてIMDSを開放したままにすると、どうなりますか？
   - A) 認証情報は発行されない
   - B) 新しい認証情報を再び取得できる
   - C) ノードがNotReadyになる
   - D) ロールが無効になる

<details>
<summary>解答を表示</summary>

**解答: B) 新しい認証情報を再び取得できる**

**解説:**
カットオフ後に新しいセッションが発行されます。先に遮断してください。

</details>

4. 失効後、すべてのノードがReadyと表示されています。次に何をすべきですか？
   - A) 失効に失敗した
   - B) S3へのアクセスは正常
   - C) 新しいPodを起動し、イメージのプル、IP、Pod Identityを確認する
   - D) 問題はない

<details>
<summary>解答を表示</summary>

**解答: C) 新しいPodを起動し、イメージのプル、IP、Pod Identityを確認する**

**解説:**
GetCallerIdentityは拒否できないため、ノードはReadyのままです。

</details>

[ドキュメントに戻る](../../security/30-node-credential-exposure-response.md)
