# SSH鍵交換、ホスト鍵、ユーザー鍵の原則クイズ

> **最終更新日**: 2026年12月23日

[レッスン](../../../networking/beginner/05-ssh-access-key-principles.md) | [ラボ](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [コース](../../../networking/beginner/README.md)

出力や症状を読み、それが鍵交換、ホスト鍵、ユーザー鍵のどれに関係するかを判断する練習をしましょう。指紋は `SHA256:AAAA…` のように短縮してあります。

1. 接続に失敗しました。`ssh -v` の重要な行を以下に示します。正しい解釈はどれですか？

   ```text
   debug1: Host 'server' is known and matches the ED25519 host key.
   debug1: SSH2_MSG_NEWKEYS received
   debug1: Offering public key: id_ed25519 ED25519 SHA256:BBBB… explicit
   lab@server: Permission denied (publickey).
   ```

   - A) サーバーが送信したホスト鍵が記録と異なるため、クライアントが停止した。
   - B) 暗号化されたチャネルは確立されたが、サーバーがユーザー鍵を受け入れなかった。
   - C) ユーザー鍵が拒否されたため、セッション鍵は作成されず、通信も暗号化されなかった。
   - D) 双方に共通の鍵交換方式がなく、ネゴシエーションに失敗した。

<details>
<summary>答えを表示</summary>

**答え: B) 暗号化されたチャネルは確立されたが、サーバーがユーザー鍵を受け入れなかった。**

**解説:**
最初の行はサーバーの確認に成功したことを示し、`NEWKEYS` はセッション鍵が使われ始めたことを示しています。その後に提示されたユーザー鍵に対して、`Server accepts key` は表示されていません。次に、サーバーのアカウント、`authorized_keys`、ファイル権限、許可されている鍵の種類を確認してください。セッション鍵は通信を暗号化するため、ユーザー鍵が拒否された場合でも通信は暗号化されています。

</details>

2. サーバーのコンソールで `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` を実行し、指紋を確認しました。接続ログのどの行に同じ指紋が表示されるはずですか？

   - A) `Offering public key: id_ed25519 ED25519 SHA256:…`
   - B) `Server accepts key: id_ed25519 ED25519 SHA256:…`
   - C) 1回の接続では1つの鍵を使うため、3つすべての行。
   - D) `Server host key: ssh-ed25519 SHA256:…`

<details>
<summary>答えを表示</summary>

**答え: D) `Server host key: ssh-ed25519 SHA256:…`**

**解説:**
`/etc/ssh/ssh_host_…` はサーバーのホスト鍵です。A と B には、クライアントが提示したユーザー鍵の指紋が表示されます。これは `ssh-keygen -lf id_ed25519.pub` の結果と一致するはずです。どちらも ED25519 なので、種類だけでは判断を誤る可能性があります。指紋がどの行に表示されているかを確認してください。

</details>

3. 昨日まで問題なく動作していたサーバーで、今になって `REMOTE HOST IDENTIFICATION HAS CHANGED!` と表示されます。最初に何をすべきですか？

   - A) SSH以外の経路で新しい指紋を入手し、警告に表示された指紋と照合する。
   - B) `ssh-keygen -R` で古い記録を削除してから再接続し、`yes` と入力する。
   - C) このサーバーに限り `StrictHostKeyChecking no` を設定してから接続する。
   - D) 新しいユーザー鍵を作成し、`authorized_keys` に登録する。

<details>
<summary>答えを表示</summary>

**答え: A) SSH以外の経路で新しい指紋を入手し、警告に表示された指紋と照合する。**

**解説:**
ssh では、再インストールされたサーバーと中間者を見分けられません。管理者に鍵が変わった理由を尋ね、指紋を警告に表示されたものと照合してください。B のコマンドを実行するのは、**指紋を確認した後**です。先に実行すると、偽サーバーの鍵を記録してしまう可能性があります。C は原因を解決せずに確認を無効にします。D のユーザー鍵は、この手順とは関係ありません。

</details>

4. サーバーは再インストールされていません。クライアント設定に `HostKeyAlgorithms ecdsa-sha2-nistp256` を追加してから、同じ警告が出るようになりました。以下の出力から考えられる最も可能性の高い説明は何ですか？

   ```text
   debug1: Server host key: ecdsa-sha2-nistp256 SHA256:CCCC…
   @    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
   Offending ED25519 key in /home/lab/known_hosts:1
   ```

   - A) この設定によって、サーバーの ED25519 ホスト鍵が ECDSA 鍵に変換された。
   - B) ユーザー鍵が ED25519 であり、ECDSA ホスト鍵を使うサーバーに適合しない。
   - C) サーバーが、記録にない種類のホスト鍵を送信した。
   - D) 鍵交換に失敗し、古い鍵が再利用された。

<details>
<summary>答えを表示</summary>

**答え: C) サーバーが、記録にない種類のホスト鍵を送信した。**

**解説:**
`Server host key` は ECDSA で、`Offending` は ED25519 なので、種類が異なります。サーバーには複数種類のホスト鍵を設定でき、`known_hosts` には種類ごとに記録されます。設定を変更したタイミングとも合致します。ただし、推測だけで判断しないでください。サーバーのコンソールで ECDSA の指紋を確認してから、記録を追加してください。

</details>

5. すべての接続で `connection is not using a post-quantum key exchange algorithm` という通知が表示されます。同僚が「耐量子ユーザー鍵を登録すれば表示されなくなる」と言っています。どう答えるべきですか？

   - A) そのとおり。鍵交換方式はユーザー鍵の種類に従う。
   - B) いいえ。サーバーで耐量子鍵交換が許可されているか確認してください。
   - C) いいえ。サーバーのホスト鍵を耐量子方式で再生成する必要があります。
   - D) そのとおり。ただし、まず古いユーザー鍵を `authorized_keys` から削除する必要があります。

<details>
<summary>答えを表示</summary>

**答え: B) いいえ。サーバーで耐量子鍵交換が許可されているか確認してください。**

**解説:**
鍵交換、ホスト鍵、ユーザー鍵はそれぞれ別々に決まります。1つを変更しても、ほかはそのままです。この通知が示しているのは鍵交換なので、サーバーの OpenSSH のバージョンと `KexAlgorithms` の設定を確認してください。通常はサーバーを更新すると解決します。

</details>

6. 攻撃者が先月からサーバーの SSH 通信を記録しています。今日、そのサーバーの**ホスト秘密鍵**が漏えいしました。すべての接続では、鍵交換に `mlkem768x25519-sha256` が使われていました。攻撃者は今、何ができますか？

   - A) ホスト秘密鍵からセッション鍵を計算し、記録済みの通信を読み取る。
   - B) ホスト秘密鍵で署名し、`authorized_keys` に登録されているユーザーとしてログインする。
   - C) 過去のログイン時の署名から、ユーザーの秘密鍵を計算する。
   - D) ユーザーの接続を傍受し、そのサーバーになりすます。

<details>
<summary>答えを表示</summary>

**答え: D) ユーザーの接続を傍受し、そのサーバーになりすます。**

**解説:**
ホスト鍵はサーバーの身元を保護します。接続を傍受できる立場にある攻撃者は、サーバーになりすますことができます。ホスト秘密鍵を持つ者は、`known_hosts` の記録と一致する署名を作成できるため、警告は表示されません。過去の通信は接続ごとに新たに生成される一時鍵によって保護されており、ホスト鍵では復号できません。ログインするにはユーザー秘密鍵が必要です。漏えいしたホスト鍵を再生成し、新しい指紋を別の経路でユーザーに伝えてください。

</details>

7. 新しいサーバーにログインする必要があります。管理者から「鍵を送ってくれれば登録します」と言われました。何を送り、何を受け取るべきですか？

   - A) `id_ed25519.pub` を送り、ホスト鍵の指紋を受け取る。
   - B) `id_ed25519` を送り、サーバーの `authorized_keys` ファイルを受け取る。
   - C) `id_ed25519.pub` を送り、サーバーのホスト秘密鍵を受け取る。
   - D) パスフレーズとともに `id_ed25519` を送り、何も受け取らない。

<details>
<summary>答えを表示</summary>

**答え: A) `id_ed25519.pub` を送り、ホスト鍵の指紋を受け取る。**

**解説:**
サーバーにはあなたを確認するためのユーザー**公開**鍵が必要で、あなたにはサーバーを確認するためのホスト鍵の指紋が必要です。確認の方向は互いに逆なので、双方でやり取りします。どちらも秘密鍵を送ることはありません。指紋を入手しておけば、初回接続時に根拠をもって判断できます。

</details>

8. 2つの接続ログから、以下の行だけを比較しました。2つの接続の間で何が変わりましたか？

   ```text
   # First
   debug1: kex: algorithm: mlkem768x25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit

   # Second
   debug1: kex: algorithm: curve25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit
   ```

   - A) 鍵交換方式が異なるため、別のサーバーに接続した。
   - B) 鍵交換方式に合わせて、別のユーザー鍵でログインした。
   - C) 鍵交換方式だけが変わり、サーバーとユーザー鍵は同じ。
   - D) セッション鍵は同じままで、署名方式だけが変わった。

<details>
<summary>答えを表示</summary>

**答え: C) 鍵交換方式だけが変わり、サーバーとユーザー鍵は同じ。**

**解説:**
ホスト鍵とユーザー鍵の指紋は、どちらの接続でも同じです。異なるのは `kex: algorithm` だけです。サーバーまたはクライアントで `KexAlgorithms` やバージョンが変わっていないか確認してください。D は誤りです。鍵交換方式が同じでも、セッション鍵は接続ごとに新たに作られます。

</details>

## 関連ページ

- [SSH鍵交換、ホスト鍵、ユーザー鍵の原則](../../../networking/beginner/05-ssh-access-key-principles.md)
- [SSH鍵交換、ホスト鍵、ユーザー鍵のラボ](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)
- [SSHによるリモートアクセス](../../../networking/beginner/05-ssh-access.md)
