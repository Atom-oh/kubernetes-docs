# SSH鍵交換、ホスト鍵、ユーザー鍵のラボ

> **難易度**: 初級
> **所要時間の目安**: 30分
> **検証環境**: Docker 25.0.16、Ubuntu 26.04 LTS コンテナ（OpenSSH 10.2p1）、Linux arm64
> **最終更新日**: 2026年12月23日

## 学習目標

- `ssh -v` の出力で、鍵交換、ホスト鍵、ユーザー鍵が使われている箇所を見つける。
- サーバー上で直接読み取ったフィンガープリントと、接続時に表示されるもの、および `known_hosts` に記録されたものを比較する。
- ホスト鍵が変更された場合とユーザー鍵がない場合に、接続がどこで停止するかを見分ける。
- 3つの要素を1つずつ変更し、残りの2つが変わらないことを確認する。

[SSHの鍵交換、ホスト鍵、ユーザー鍵の原則](../../../networking/beginner/05-ssh-access-key-principles.md)では、それぞれの結果が生じる理由を説明しています。

## 前提条件

- [ ] Docker が起動しており、インターネットに接続できること（イメージとパッケージの取得に必要）。`docker version` に `Server` セクションが表示されれば、Docker は使用可能です。Docker を使うのが初めてなら、まず[コンテナ技術のラボ](../../basics/03-container-technology-lab.md)から始めてください。
- [ ] bash。すべてのコマンドを**新しく開いた1つのターミナル**で順番に実行してください。途中で別のターミナルに切り替えた場合は、ステップ0の2つの関数をもう一度定義してください。

この手順は Linux arm64 でのみ実行し、Linux x86_64、macOS、Windows（WSL2）では確認していません。

**このラボでは、あなたのSSH設定を使いません。** クライアントもサーバーもコンテナで実行し、鍵と記録はすべてコンテナ内だけで作成します。お使いのコンピューターの `~/.ssh`、ssh-agent、sshd を読み取ったり変更したりすることはなく、ポートも開きません。

フィンガープリント、IPアドレス、コンテナIDは実行ごとに異なります。値そのものではなく、**どの値同士が一致するか**を比べてください。

## ステップ0: クライアントとサーバーを準備する

クライアントとサーバーの両方に使うイメージを1つビルドします。完了まで約1分かかり、最後にイメージIDが1つ表示されます。

```bash
docker build -q -t sshkey-lab - <<'EOF'
FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server openssh-client \
 && rm -f /etc/ssh/ssh_host_* \
 && useradd -m -s /bin/bash lab
EOF
```

パッケージをインストールすると、ホスト鍵も生成されます。イメージ内に残したままにすると、そこから起動したすべてのサーバーで**同じホスト鍵**が使われるため、削除しました。サーバーは起動時に `ssh-keygen -A` を使って独自の鍵を作成します。

外部との接続がない専用ネットワーク上で、2つのコンテナを起動します。

```bash
docker network create --internal sshkey-lab
docker run -d --init --name sshkey-lab-server \
  --network sshkey-lab --network-alias server --hostname server sshkey-lab \
  sh -c 'mkdir -p /run/sshd && ssh-keygen -A && exec /usr/sbin/sshd -D -e \
    -o LogLevel=VERBOSE -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no'
docker run -d --init --name sshkey-lab-client \
  --network sshkey-lab --hostname client --user lab --workdir /home/lab sshkey-lab \
  sleep infinity
```

各コマンドがどちらのコンピューターで実行されるか分かるように、2つの関数を定義します。`on_server` はサーバーのコンソールを直接操作するようなものです。SSHを経由しないため、サーバーの本当のフィンガープリントを確認するための**信頼できる経路**です。

```bash
on_client() { docker exec sshkey-lab-client "$@"; }
on_server() { docker exec sshkey-lab-server "$@"; }
on_client ssh -V
```

```text
OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026
```

## ステップ1: ラボ用ユーザー鍵を作成する

クライアント上で鍵ペアを作成します。`-N ''` はパスフレーズを設定しないという意味です。この鍵は**使い捨てにする**ため、ここではパスフレーズを省略します。[SSHを使ったリモートアクセス](../../../networking/beginner/05-ssh-access.md)で説明しているように、実際の鍵はパスフレーズで保護してください。

```bash
on_client ssh-keygen -q -t ed25519 -N '' -C lab-user-key -f id_ed25519
on_client ls
on_client ssh-keygen -lf id_ed25519.pub
```

```text
id_ed25519
id_ed25519.pub
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

`id_ed25519` は秘密鍵、`id_ed25519.pub` は公開鍵です。最後の行は**ユーザー鍵のフィンガープリント**です。ステップ2でもう一度表示されるので、最初の数文字を覚えておいてください。

公開鍵だけをサーバーの `authorized_keys` に追加します。実際のサーバーでは、`ssh-copy-id` や管理ツールを使って追加します。

```bash
on_server install -d -m 700 -o lab -g lab /home/lab/.ssh
on_client cat id_ed25519.pub | docker exec -i sshkey-lab-server \
  sh -c 'cd /home/lab/.ssh && cat >> authorized_keys && chown lab: authorized_keys && chmod 600 authorized_keys'
on_server ls /home/lab/.ssh
on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys
```

```text
authorized_keys
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

公開鍵の行が1つだけサーバーに追加されました。そのフィンガープリントはクライアント上のユーザー鍵と一致し、秘密鍵ファイルはありません。

接続設定を専用ファイルに記述し、毎回 `-F lab.conf` で指定します。`-F` を指定すると、ssh は `~/.ssh/config` もシステム全体の設定ファイルも読み込みません。

```bash
docker exec -i sshkey-lab-client sh -c 'cat > lab.conf' <<'EOF'
Host server
  User lab
  IdentitiesOnly yes
  IdentityAgent none
  PreferredAuthentications publickey
  UserKnownHostsFile /home/lab/known_hosts
  GlobalKnownHostsFile /dev/null
  StrictHostKeyChecking ask
EOF
```

| 設定 | このラボでの役割 |
|---|---|
| `IdentitiesOnly yes`、`IdentityAgent none` | `-i` で指定した鍵だけを提示するため、別の鍵でのログインを成功と誤認することがありません |
| `UserKnownHostsFile`、`GlobalKnownHostsFile` | サーバーの記録はラボ用ファイルだけから読み書きします |
| `StrictHostKeyChecking ask` | 未知のサーバーについて確認し、記録と異なるサーバーは拒否します。これは OpenSSH のデフォルト設定です |

## ステップ2: `ssh -v` で3つの要素を見つける

接続する**前に**、サーバーのコンソールでホスト鍵のフィンガープリントを読み取ります。

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

次に、初めて接続します。`-v` は各ステップの詳細を表示し、`-E first.log` はその出力をファイルに保存します。質問への回答が必要なコマンドは、`docker exec -it` で実行します。

```bash
docker exec -it sshkey-lab-client \
  ssh -v -E first.log -F lab.conf -i id_ed25519 server whoami
```

質問が表示されたら、`yes` と入力しないでください。サーバーのコンソールで読み取ったばかりの **`SHA256:…` フィンガープリントを貼り付けます。** ssh は、サーバーが送ったものと完全に一致する場合にだけ接続を続けるため、目視で違いを見落とすことはありません。

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
lab
```

最後の行の `lab` は、サーバー上で実行した `whoami` の結果です。ログインできました。`-E` を指定したため、サーバーの記録を保存したことを示す `Permanently added` の通知は画面ではなくファイルに出力されました。ログから重要な行を抜き出してみましょう。

```bash
on_client grep -E 'remote software|kex: (algorithm|host key)|Server host key|NEWKEYS received|Offering|accepts key|Authenticated' first.log
```

```text
debug1: Remote protocol version 2.0, remote software version OpenSSH_10.2p1 Ubuntu-2ubuntu3.8
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: kex: host key algorithm: ssh-ed25519
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

上から順に、接続の進行に沿って表示されています。

| 行 | 意味 | 要素 |
|---|---|---|
| `Remote protocol version` | 相手側のバージョン | ネゴシエーション |
| `kex: algorithm` | 選択された鍵交換方式 | **鍵交換** |
| `kex: host key algorithm` | 選択されたホスト鍵の署名方式 | **ホスト鍵** |
| `Server host key` | サーバーが送ったホスト鍵のフィンガープリント | **ホスト鍵** |
| `SSH2_MSG_NEWKEYS received` | 以降、サーバーから送られるデータは新しいセッション鍵で暗号化されます | 鍵交換の結果 |
| `Offering public key` | 自分の公開鍵が受け入れ可能か確認します | **ユーザー鍵** |
| `Server accepts key` | 許可リストに登録されています。まだログインは完了していません | **ユーザー鍵** |
| `Authenticated to` | 署名が検証され、ログインしました | **ユーザー鍵** |

フィンガープリントは2種類あります。`Server host key` のフィンガープリントは、ステップ2の最初にサーバーのコンソールで読み取ったものと一致する必要があります。`Offering public key` のフィンガープリントは、ステップ1で作成したユーザー鍵と一致する必要があります。

## ステップ3: `known_hosts` の記録とフィンガープリント

フィンガープリントを確認したため、ssh はサーバーのホスト公開鍵を記録しました。

```bash
on_client cat known_hosts
on_client ssh-keygen -lf known_hosts
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
server ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAzrgJuFTSoVSQeZlhfO/ZBdFXY2nCqO/wQaBLVhrO2d
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 server (ED25519)
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

1行目には、`server` という名前のサーバーがこの公開鍵を使うことが記録されています。その下に表示された2つのフィンガープリントは一致しています。フィンガープリントは公開鍵のハッシュなので、一致していれば同じ鍵として扱えます。普段使う `~/.ssh/known_hosts` では、サーバー名がハッシュで隠されている場合があります。その場合は `ssh-keygen -F servername` で該当するエントリを探します。

もう一度接続すると、質問は表示されません。

```bash
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 | grep -E 'Server host key|is known|Authenticated'
```

```text
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: Host 'server' is known and matches the ED25519 host key.
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

`is known and matches` は、サーバーが送った鍵が記録と照合され、一致したことを意味します。

## ステップ4: ホスト鍵を変更して警告を確認する

サーバーを再インストールした状況を再現します。ホスト鍵を削除してサーバーを再起動すると、`ssh-keygen -A` が新しい鍵を作成します。

```bash
on_server rm /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub
docker restart -t 2 sshkey-lab-server
sleep 2
on_client ssh -v -E changed.log -F lab.conf -i id_ed25519 server true
echo "exit code: $?"
```

```text
sshkey-lab-server
exit code: 255
```

理由はログに記録されています。

```bash
on_client grep -v '^debug1' changed.log
echo "--- Offering: $(on_client grep -c 'Offering public key' changed.log)"
```

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Someone could be eavesdropping on you right now (man-in-the-middle attack)!
It is also possible that a host key has just been changed.
The fingerprint for the ED25519 key sent by the remote host is
SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40.
Please contact your system administrator.
Add correct host key in /home/lab/known_hosts to get rid of this message.
Offending ED25519 key in /home/lab/known_hosts:1
  remove with:
  ssh-keygen -f '/home/lab/known_hosts' -R 'server'
Host key for server has changed and you have requested strict checking.
Host key verification failed.
--- Offering: 0
```

この警告は、誰かが通信に割り込んだ可能性と、ホスト鍵が実際に変更された可能性の2つを示しています。**ssh は両者を見分けられません。** 最後の行の `0` は、公開鍵が提示されるより前に接続が停止したことを意味します。

どちらなのかを見分けるため、もう一度サーバーのコンソールでフィンガープリントを読み取ります。

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 root@server (ED25519)
```

警告に表示されたフィンガープリントと一致するため、これは先ほど変更した鍵です。**確認できたので**、古い記録だけを削除します。

```bash
on_client ssh-keygen -R server -f known_hosts
```

```text
# Host server found: line 1
known_hosts updated.
Original contents retained as known_hosts.old
```

注意してください。`-f known_hosts` を指定しないと、このコマンドは `~/.ssh/known_hosts` を編集します。もう一度接続し、読み取ったばかりの**新しいフィンガープリント**で質問に答えます。

```bash
docker exec -it sshkey-lab-client ssh -F lab.conf -i id_ed25519 server whoami
```

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
Warning: Permanently added 'server' (ED25519) to the list of known hosts.
lab
```

<details>
<summary>サーバーのフィンガープリントを確認できない場合</summary>

記録を削除しないでください。作業を中断し、サーバーの管理者にホスト鍵が変更されたかどうかを尋ね、SSH以外の経路で新しいフィンガープリントを入手してください。チェックを無効にしても（`StrictHostKeyChecking no`）、警告の問題は解決しません。偽のサーバーを見破る手段をなくすだけです。

</details>

## ステップ5: `authorized_keys` の鍵を削除して復元する

今度は接続先にあるリストを変更します。サーバー上の `authorized_keys` を空にして接続します。

```bash
on_server cp -p /home/lab/.ssh/authorized_keys /home/lab/.ssh/saved_keys
on_server truncate -s 0 /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'is known|NEWKEYS received|Offering|accepts key|Authenticated|Permission denied'
```

```text
debug1: Host 'server' is known and matches the ED25519 host key.
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
lab@server: Permission denied (publickey).
```

ステップ4とは別の箇所で停止しました。ホスト鍵の確認は通り、`NEWKEYS` まで完了しました。**ユーザー鍵は拒否されましたが、暗号化されたチャネルはすでに確立されています。** これは、ユーザー鍵が通信を暗号化しているわけではないことを示しています。`Offering` はありますが `Server accepts key` はないため、サーバーはこの公開鍵を許可しませんでした。

鍵を復元して、もう一度接続します。

```bash
on_server mv /home/lab/.ssh/saved_keys /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'Offering|accepts key|Authenticated|Permission denied'
docker logs sshkey-lab-server 2>&1 | grep 'Accepted publickey' | tail -n 1
```

```text
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
Accepted publickey for lab from 172.26.0.3 port 42602 ssh2: ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q
```

最後の行はサーバーのログからのものです。どのアカウントにどのフィンガープリントの鍵でログインしたかが記録されています。これはステップ1のユーザー鍵と一致します。

## ステップ6: 3つの要素を1つずつ変更する

3つの要素だけを表示する関数を定義し、現在の状態を確認します。

```bash
show_three() {
  on_client ssh -v -F lab.conf "$@" server true 2>&1 |
    grep -E 'kex: algorithm|Server host key|accepts key|^\*\*|IDENTIFICATION|Offending|verification failed|Permission denied'
}
show_three -i id_ed25519
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

**鍵交換だけを変更します。** サーバーが `curve25519-sha256` だけを提示するよう設定します。クライアントのコマンドはそのままです。

```bash
on_server sh -c 'echo "KexAlgorithms curve25519-sha256" > /etc/ssh/sshd_config.d/10-lab.conf'
docker restart -t 2 sshkey-lab-server
sleep 2
show_three -i id_ed25519
```

```text
sshkey-lab-server
debug1: kex: algorithm: curve25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
** WARNING: connection is not using a post-quantum key exchange algorithm.
** This session may be vulnerable to "store now, decrypt later" attacks.
** The server may need to be upgraded. See https://openssh.com/pq.html
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

サーバーがクライアントの第一候補を提示しなくなったため、両者が対応している別の方式で合意しました。ホスト鍵とユーザー鍵のフィンガープリントは変わっていません。`**` で始まる3行は OpenSSH 10.1 で追加された通知で、原則のページの[耐量子セクション](../../../networking/beginner/05-ssh-access-key-principles.md#post-quantum)で説明しています。この設定を元に戻します。

```bash
on_server rm /etc/ssh/sshd_config.d/10-lab.conf
docker restart -t 2 sshkey-lab-server
sleep 2
```

**ホスト鍵だけを変更します。** `ssh-keygen -A` はサーバー用の ECDSA ホスト鍵も作成しています。クライアントがその種類だけを受け入れるように指定します。

```bash
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
Offending ED25519 key in /home/lab/known_hosts:1
Host key verification failed.
```

サーバーは変更していませんが、ステップ4の警告が再び表示されました。手がかりは `Offending ED25519 key` です。`known_hosts` には `server` の ED25519 鍵しかなく、サーバーは ECDSA 鍵を送信しました。ホスト鍵は**種類ごとに**確認して記録する必要があります。

今回は質問に答えるのではなく、信頼できる経路であるサーバーのコンソールから公開鍵を読み取り、自分で記録します。

```bash
echo "server $(on_server cat /etc/ssh/ssh_host_ecdsa_key.pub)" |
  docker exec -i sshkey-lab-client sh -c 'cat >> known_hosts'
on_client ssh-keygen -lf known_hosts
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 server (ED25519)
256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM root@server (ECDSA)
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

変わったのは `Server host key` だけです。

**ユーザー鍵だけを変更します。** 新しい ECDSA ユーザー鍵を作成してサーバーに追加し、その鍵で接続します。

```bash
on_client ssh-keygen -q -t ecdsa -N '' -C lab-user-key-2 -f id_ecdsa
on_client cat id_ecdsa.pub | docker exec -i sshkey-lab-server \
  sh -c 'cat >> /home/lab/.ssh/authorized_keys'
show_three -i id_ecdsa
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ecdsa ECDSA SHA256:Yc3QrDWaZnb/Li4qHTe8DzB8vZ7E8HkIWrguG7sHvwg explicit
```

今回は `Server accepts key` だけが変わりました。結果をまとめると次のとおりです。

| 変更したもの | 鍵交換 | ホスト鍵 | ユーザー鍵 |
|---|---|---|---|
| なし | `mlkem768x25519-sha256` | ED25519 | ED25519 |
| サーバー上の `KexAlgorithms` | **`curve25519-sha256`** | ED25519 | ED25519 |
| クライアント上の `HostKeyAlgorithms` | `mlkem768x25519-sha256` | **ECDSA** | ED25519 |
| `-i` で選択した鍵 | `mlkem768x25519-sha256` | ED25519 | **ECDSA** |

1つの要素から他の要素を推測することはできません。3つの行を個別に確認してください。

## ステップ7: 後片付け

鍵と記録はすべてコンテナ内にあるため、コンテナを削除すればそれらも削除されます。このラボで作成した名前のものだけを削除してください。

```bash
docker rm -f sshkey-lab-client sshkey-lab-server
docker network rm sshkey-lab
docker image rm sshkey-lab
unset -f on_client on_server show_three
docker ps -a --filter name=sshkey-lab --format '{{.Names}}'
docker network ls --filter name=sshkey-lab --format '{{.Name}}'
```

最後の2つのコマンドで何も表示されなければ完了です。ダウンロードした Ubuntu イメージと Docker のビルドキャッシュは、ほかの作業で使う可能性があるため残ります。

## 行き詰まった場合

| 症状 | 確認すること |
|---|---|
| `Conflict. The container name … is already in use` | 前回の実行で作成したものが残っています。ステップ7を実行してから、ステップ0に戻ってやり直してください |
| `Could not resolve hostname server` | `docker ps` にサーバーが表示されない場合は、`docker logs sshkey-lab-server` を確認してください |
| `Connection refused` | サーバーが再起動した直後です。数秒待ってからもう一度試してください |
| ステップ2で `Permission denied (publickey)` | ステップ1で公開鍵を登録したか、`on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys` で確認してください |
| フィンガープリントを貼り付けた後に `Please type 'yes', 'no' or the fingerprint` と表示される | フィンガープリントが一致していません。`SHA256:` から末尾までをすべてコピーしたことと、ED25519 のフィンガープリントであることを確認してください |

## 検証範囲

このページの `bash` ブロックを、上記の環境で2026年12月23日に最初から最後まで順番に実行し、出力を記録しました。フィンガープリントを尋ねられる2か所では、直前のステップで読み取ったフィンガープリントを入力しました。Ubuntu のパッケージ更新により、OpenSSH の正確なバージョンや表示文言が変わる場合があります。

## 次のステップ

- [クイズで出力と症状を読み解く](../../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)
- [SSHを使ったリモートアクセス](../../../networking/beginner/05-ssh-access.md): 2台のVMで実際のログインポリシーを変更します。
