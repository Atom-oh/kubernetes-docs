# 5. SSHによるリモートアクセス

> **サポート対象バージョン**: Ubuntu Server 24.04 LTS（主対象）、Rocky Linux 9（代替）
> **最終更新日**: 2026年12月23日

[前へ: DNSと接続](04-dns-connectivity.md) | [コース](README.md) | [小テスト](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [次へ: ホストのセキュリティ](06-firewalls-host-security.md)

SSHを使うと、別のコンピューター上で暗号化された端末を利用できます。しかし、暗号化だけでは不十分です。クライアントはサーバーを識別し、サーバーはアカウントを認証する必要があります。ログインポリシーを変更する前に、この2つの身元確認をそれぞれ行います。

[SSH鍵交換、ホスト鍵、ユーザー鍵の原則](05-ssh-access-key-principles.md)では、接続のどの段階で各鍵が使われるのか、また実際に何が通信を暗号化するのかを説明します。まずVMを使わずにコンテナーで確認するには、[ラボ](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)から始めてください。

## 前提条件、到達目標、復旧範囲

レッスン1〜4を完了してください。クライアント `192.0.2.10/24` とサーバー `192.0.2.20/24` は、MACアドレスを照合済みの内部専用NICを使います。ラボのDHCP、ゲートウェイ、アップリンクは使用しません。NAT/DHCP用の管理NICは変更しません。通常のアカウントを使い、**作業中はサーバーのハイパーバイザーコンソールを開いたままにしてください**。サーバーでsudoを使えること、公開鍵をインストールするための通常アカウントのパスワードまたはコンソールアクセスがあること、パッケージのダウンロードに既存の管理用接続を使えることが必要です。

SSHツールをインストールまたは確認し、ホストのフィンガープリントを検証し、パスフレーズで保護したユーザー鍵を作成して公開鍵だけをインストールします。その後、独立した2回目の鍵のみのログインを確認し、サーバーの有効な設定を調べてから、変更を元に戻します。以下の例は説明用であり、**実際のVMで実行した記録ではありません**。以下のコマンドはすべて指定されたゲスト上で実行してください。物理ホストやドキュメント作成用ホストでは実行しないでください。予期しないエラーが起きたら作業を止めてください。

両方のゲストのスナップショットを `before-ssh-lesson` という名前で作成します。インストール前に、既存のSSHリスナーとサービス／ソケットの状態を記録してください。パッケージや依存関係の変更を完全に元に戻すにはスナップショットを使います。パッケージを削除しても、正確に元の状態へ戻るわけではありません。例に合わせるために、既存の鍵や設定ファイルを置き換えないでください。

## 1. クライアントとサーバーを確認する

**SSHクライアント**は、接続時に実行する `ssh` コマンドです。**SSHサーバー**は接続を待ち受ける `sshd` で、通常はTCP 22番ポートを使います。**ホスト鍵**はサーバーに属し、その身元を証明します。**ユーザー鍵**は利用者に属し、アカウントを使う権限があることを証明します。フィンガープリントは公開鍵を短く表したもので、信頼できる経路で照合するのに適しています。

**両方のゲスト、通常ユーザー。まず状態を確認します:**

```bash
hostname
cat /etc/os-release
ip -br link
ip -4 -br address
command -v ssh
```

NICのMACアドレスをハイパーバイザーの記録と照合し、役割に応じたアドレスが設定されていることを確認します。クライアントで `ip -4 route get 192.0.2.20` を実行すると、ラボNICが選択され、送信元が `.10` になるはずです。解釈についてはレッスン2を参照してください。

**Ubuntuサーバー、通常ユーザー。状態を記録し、不足している場合のみインストールします:**

```bash
dpkg-query -W openssh-server
systemctl status ssh.service ssh.socket --no-pager
```

インストールされていない場合は、`sudo apt update` を実行してから `sudo apt install openssh-server` を実行します。Ubuntu 24.04では `ssh.socket` によるソケットアクティベーションを使用できます。`ssh.service` も引き続きサービス名として使われます。ソケットを無効化するのではなく、両方を確認してください。このレッスンでは既存の待ち受けアドレス／ポートを維持するため、ソケットのバインド設定を変更する必要はありません。

**Rockyサーバー、通常ユーザー。状態を記録し、不足している場合のみインストールします:**

```bash
rpm -q openssh-server
systemctl status sshd.service --no-pager
```

インストールされていない場合は、`sudo dnf install openssh-server` を実行します。Ubuntuクライアントでは `openssh-client`、Rockyクライアントでは `openssh-clients` がツールを提供します。不足している場合は、レッスン1のディストリビューション別パッケージマネージャーの手順に従って、記載されたパッケージをインストールします。トランザクションの内容を確認してください。OpenSSHのためにリポジトリを追加してはいけません。

**サーバー**で、ディストリビューションを確認してからサービス変数を設定します:

```bash
# Ubuntu server only:
SSH_UNIT=ssh.service
```

```bash
# Rocky server only:
SSH_UNIT=sshd.service
```

**サーバー、通常ユーザー。記載箇所ではsudoを使います:**

```bash
sudo /usr/sbin/sshd -t
sudo systemctl start "$SSH_UNIT"
systemctl cat "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo ss -ltnp 'sport = :22'
```

`sshd -t` は設定と鍵の妥当性を確認します。通常、成功時には何も表示されません。検証エラーがある場合は、起動や再読み込みをしないでください。`start` は現在の実行状態に作用し、起動時の有効化には作用しません。`systemctl cat` でユニットとオーバーライドを確認できます。この手順は通常の設定パスを前提としています。カスタムの `ExecStart`／環境オプションで `-f` または `-o` を指定している場合は、後続の検証や有効設定の確認でも同じオプションを使い、別の設定を検証しないようにしてください。`0.0.0.0:22`／`[::]:22` で待ち受けている場合、ラボ用アドレス以外からも接続できます。これは接続元の制限ではありません。ネットワークのバインド設定を変更すると管理用アクセスが失われる可能性があるため、ここでは変更しないでください。レッスン6では接続元とインターフェースによってラボの通信を制限します。

現在のファイアウォールがラボ接続をブロックしている場合は、レッスン6の**該当するファイアウォール分岐だけ**を実行して `.10` から `.20` へのTCP 22番ポートを許可し、その後ここに戻ってください。コンソールアクセスは維持し、ファイアウォールを無効にしないでください。「Connection refused」はリスナーが存在しないか、拒否されたことを示す場合がよくあります。タイムアウトはフィルタリングまたは経路障害を示す可能性があります。レッスン4の証拠確認手順に従ってください。

## 2. コンソール経由でサーバーのホスト鍵を検証する

**サーバーのハイパーバイザーコンソール、通常ユーザー。sudoを使います:**

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

完全な `SHA256:...` フィンガープリントと、それが **ED25519ホスト鍵**であることを記録します。このパスは公開ホスト鍵を指しており、これから作成するユーザー鍵ではありません。`/etc/ssh/ssh_host_ed25519_key` は対応する秘密鍵なので、表示したりコピーしたりしてはいけません。このパスは通常の非FIPSゲスト環境を前提としています。暗号化ポリシーでEd25519が許可されていない場合は、セキュリティポリシーを無効化するのではなく、承認済みのアルゴリズムを使う手順が必要です。

**クライアント、通常ユーザー:**

```bash
SSH_LAB_DIR=$(mktemp -d "$HOME/network-beginner-ssh.XXXXXX")
printf '%s\n' "$SSH_LAB_DIR"
read -r -p 'Normal account name on the server: ' SERVER_USER
```

ディレクトリとアカウントを記録します。作成に失敗した場合、パスが空の場合、またはアカウントがrootの場合は中止してください。この専用ディレクトリにはコース用の鍵とホスト記録を格納し、既存のクライアント側 `~/.ssh` ファイルには手を加えません。

**クライアント、通常ユーザー:**

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=ask \
  "$SERVER_USER@192.0.2.20"
```

初回のホスト鍵確認プロンプトが表示されたら、フィンガープリントの**全文**をサーバーコンソールの表示と照合します。完全に一致する場合に限り `yes` と入力してください。一致しない場合は中止し、VMとアドレスを確認してください。ホスト鍵の確認を無効にしたり、保存済みの記録を考えずに削除したりしてはいけません。`ssh-keyscan` で鍵を収集できますが、それだけでは鍵の提供元が誰かを証明できません。

パスワードログインが許可されている場合は、**サーバーアカウントのパスワード**を入力します。リモート側で `hostname`、`whoami`、`printf '%s\n' "$SSH_CONNECTION"` を確認し、`exit` してクライアントに戻ります。`SSH_CONNECTION` にはクライアントのIP／ポートとサーバーのIP／ポートが含まれます。ラボの `.10` と `.20` が表示されることを確認してください。独立したハイパーバイザーコンソールは使える状態にしておきます。パスワードログインがすでに無効になっている場合、認証に失敗しても認証前のホスト鍵検証までは完了できます。その場合は、パスワードを有効にせず、以下のコンソールを使ったインストール方法を利用してください。

## 3. ユーザー鍵を作成し、サーバー側の権限を整える

**クライアント、通常ユーザー、同じシェル:**

```bash
ssh-keygen -t ed25519 -a 64 -f "$SSH_LAB_DIR/id_ed25519" \
  -C "network-beginner-$(basename "$SSH_LAB_DIR")"
ssh-keygen -lf "$SSH_LAB_DIR/id_ed25519.pub"
ls -l "$SSH_LAB_DIR"
```

空でないパスフレーズを2回入力します。これはディスク上の秘密鍵を暗号化するもので、サーバーアカウントのパスワードではありません。`-a 64` は鍵導出の作業係数を指定します。`id_ed25519` はクライアントに残し、サーバーに送るのは `id_ed25519.pub` だけです。一意のディレクトリを使うことで、既存の鍵を誤って置き換えるのを防ぎます。予期しない上書き確認が表示された場合は、`yes` と答えずに中止してください。

インストール前に、`SERVER_USER` で指定した**同じ通常のサーバーアカウント**用に、復旧用の記録を準備します。

**サーバーコンソール、対象の通常アカウントでログイン:**

```bash
SERVER_NOTE=$(mktemp -d "$HOME/network-beginner-ssh-state.XXXXXX")
printf '%s\n' "$SERVER_NOTE"
stat -c '%a %U %n' "$HOME"
ls -ld "$HOME/.ssh" "$HOME/.ssh/authorized_keys"
```

ディレクトリの作成に失敗した場合、または表示されたパスが空の場合は中止してください。新しいパスと元のホームディレクトリのモードを記録します。新しいアカウントで `.ssh` や `authorized_keys` が存在せず「No such file」と表示されるのは正常です。どちらが存在しなかったか記録してください。存在する場合は、`stat -c '%a %U %n'` で数値モードを記録し、所有者を確認します。いずれかがシンボリックリンクである、別の所有者が設定されている、予期しないACLがある、または別のシステムが管理している場合は中止し、再帰的に変更するのではなく、所有権の問題を解決してください。

`authorized_keys` がすでに存在する場合は、**サーバーの通常ユーザー**として `cp -p -- "$HOME/.ssh/authorized_keys" "$SERVER_NOTE/authorized_keys.before"` を実行し、新しいディレクトリにバックアップを作成します。`.ssh` のモードを変更前に記録してください。`.ssh` が存在しない場合に限り `mkdir -m 700 -- "$HOME/.ssh"` で作成します。このアカウントでは `chmod go-w "$HOME"` と `chmod 700 "$HOME/.ssh"` を使い、元のモードを記録して復元できるようにします。OpenSSHの厳格なチェックでは、所有権が安全でないパスや、グループ／その他ユーザーが書き込めるパスは拒否されます。再帰的な `chmod` を使ったり、他人の鍵を移動したりしないでください。

## 4. 公開鍵をインストールし、鍵だけでアクセスできることを確認する

**クライアント、通常ユーザー:**

```bash
ssh-copy-id -i "$SSH_LAB_DIR/id_ed25519.pub" \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes \
  "$SERVER_USER@192.0.2.20"
```

`ssh-copy-id` は既存の認証方法を使い、選択した公開鍵をサーバーアカウントの `~/.ssh/authorized_keys` に追記します。秘密鍵はコピーしません。追加された鍵の数を確認します。自分の鍵が1つ追加されるか、すでにインストール済みであることが表示されるはずです。強制モードを使って重複した鍵を追加してはいけません。

**パスワード／ブートストラップSSHが使えない場合のコンソールによる代替手順:** クライアントで `cat "$SSH_LAB_DIR/id_ed25519.pub"` を実行し、公開鍵だけを表示します。対象ユーザーとしてサーバーコンソールにログインし、`nano "$HOME/.ssh/authorized_keys"` を開いて、公開鍵の1行全体を**既存の行を残したまま末尾に追加**します。保存後、`ssh-keygen -lf "$HOME/.ssh/authorized_keys"` の結果をクライアントのユーザー鍵フィンガープリントと照合します。これは手順2で確認したホスト鍵のフィンガープリントではありません。

**サーバーコンソール、対象の通常ユーザー:**

```bash
chmod 600 "$HOME/.ssh/authorized_keys"
ls -ld "$HOME" "$HOME/.ssh"
ls -l "$HOME/.ssh/authorized_keys"
ssh-keygen -lf "$HOME/.ssh/authorized_keys"
```

対象アカウントが所有者であること、`.ssh` の権限が非公開に設定されていること、既存のエントリがある場合はその中に新しい公開鍵のフィンガープリントが含まれていることを確認します。SELinuxをEnforcingにしているRockyでは、標準的なホームパスのラベルが正しくない場合に `sudo restorecon -v "$HOME/.ssh" "$HOME/.ssh/authorized_keys"` も実行します。Unix権限だけがポリシーのすべてではない理由についてはレッスン6で説明します。

**クライアントコンソールA、通常ユーザー。このセッションを開いたままにします:**

```bash
ssh -i "$SSH_LAB_DIR/id_ed25519" -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
  -o ControlMaster=no -o ControlPath=none \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes "$SERVER_USER@192.0.2.20"
```

秘密鍵のパスフレーズ入力が求められるのは正常です。この鍵のみのテストでは、リモートアカウントのパスワード入力を求められてはいけません。`IdentitiesOnly` によって提示する鍵を限定し、接続共有を無効にすることで、多重化されたセッションを再利用せず、新しい認証をテストします。

この**サーバー上のリモートセッション**で `whoami` と `printf '%s\n' "$SSH_CONNECTION"` を実行し、セッションを開いたままにします。次に**クライアントコンソールB**を開き、記録したクライアントの正確なディレクトリを `SSH_LAB_DIR` に、同じアカウントを `SERVER_USER` に設定して、上記の**鍵のみのコマンド全体**を繰り返します。アカウントと `.10`→`.20` の接続が再び確認できることを確かめてください。独立した2回目のログインに成功して初めて、この確認を完了したことになります。

**管理NIC**経由のSSHも使っている場合は、サーバー全体のパスワード認証を無効にする前に、維持する必要のある管理用アカウント／経路すべてについて、鍵のみのテストを繰り返してください。既存のセッションがあるだけでは不十分です。必要な経路を確認できない場合は、現在の認証ポリシーを維持したまま準備だけを完了してください。NICのIPアドレスが変わらなくても、ログインアクセスが維持されるとは限りません。

## 5. 強化する前に設定の優先順位を確認する

**サーバーコンソール、通常ユーザー。sudoを使います:**

```bash
sudo cat /etc/ssh/sshd_config
sudo ls -la /etc/ssh/sshd_config.d
sudo grep -RnsE '^[[:space:]]*(Include|Match|PasswordAuthentication|KbdInteractiveAuthentication|PermitRootLogin|PubkeyAuthentication|AuthenticationMethods|AuthorizedKeysFile)' \
  /etc/ssh/sshd_config /etc/ssh/sshd_config.d
```

`Include` で指定された他のパスも含め、実際に読み込まれるファイルを確認します。`grep` は補助であり、完全なパーサーではありません。OpenSSHは通常、キーワードについて**最初に取得した値**を使用します。Includeは記述箇所で処理され、ワイルドカードに一致するファイル名は辞書順で処理されます。一致する `Match` ブロックは、その接続に対してグローバル値を上書きできます。適用されるMatch設定同士でも、順序が再び重要になります。後ろの方にある `99-...conf` ファイルが確実に設定を上書きするとは限りません。

この演習では、メインファイルのグローバル部分に `/etc/ssh/sshd_config.d/*.conf` を有効にする `Include` が存在することを前提に、**新しいグローバル設定専用のドロップインファイル**を使います。それより前の設定がこれを無効にしないことを確認してください。このコース用ドロップインファイルに `Match` ブロックを入れたり、優先順位を無理に変えるために無関係なIncludeファイルを編集したりしないでください。インストール済みの構成では新しいファイルを意図どおりに使えない場合は、強化手順を中止し、動作中のアクセスを維持したまま、構成の所有者や配置を調査してください。

**サーバーコンソール。このシェルで対象アカウントを設定し直します:**

```bash
read -r -p 'Normal SSH account on this server: ' SERVER_USER
SSH_CASE="user=$SERVER_USER,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22"
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
```

`-T` は有効な設定を表示し、`-C` はMatchルールを評価するための仮想的な接続条件を指定します。`host` は接続元ホストとのホスト名照合に使われる値であり、サーバーのホスト名ではありません。このコースではホスト名に基づくMatchルールを前提としません。設定でそのようなルールを使っている場合は、sshdが評価する実際の名前を指定してください。`pubkeyauthentication`、`passwordauthentication`、`kbdinteractiveauthentication`、`permitrootlogin`、`authenticationmethods`、`authorizedkeysfile` を確認します。設定が有効でも、`AllowUsers`、`DenyUsers`、グループ制限、PAM、アカウントの状態などが原因でアカウントが拒否される場合があります。

何かを追加する前に、有効設定のベースラインを保存します:

```bash
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.before"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.before"
```

既存の管理用SSH経路についても、実際の接続元／ローカルアドレスとアカウントを使って、同等のベースラインを記録します。実際の管理エンドポイントの代わりに例のアドレスを使ってはいけません。

## 6. 管理対象のポリシーファイルを1つ追加し、検証、再読み込み、再テストする

2回目の鍵のみのログインと、必要な管理用経路のテストが成功した場合にのみ続行してください。この設定は有効なMatchルールに従って**サーバー全体の認証**を変更します。NICの設定は変更しません。

**サーバーコンソール、通常ユーザー。sudoを使い、排他的にファイルを作成します:**

```bash
sudo sh -c 'umask 077; set -C; : > /etc/ssh/sshd_config.d/00-network-beginner.conf'
sudoedit /etc/ssh/sshd_config.d/00-network-beginner.conf
```

`set -C` は既存ファイルの上書きを拒否します。失敗した場合は中止してください。復旧記録なしに以前の試行を編集または削除してはいけません。新しく作成したファイルには、次の**設定テキストだけ**を記述します:

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

`PasswordAuthentication no` だけでは、パスワードに似たキーボードインタラクティブ認証／PAM認証は無効になりません。通常ユーザーの鍵ログインとsudoを使うことで、rootによる直接SSHログインを避けます。PAMを全体的に無効にしてはいけません。

**サーバーコンソール、通常ユーザー。sudoを使います:**

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22'
```

構文検証に成功し、対象の接続で `pubkeyauthentication yes`、パスワード認証とキーボードインタラクティブ認証の両方が `no`、`permitrootlogin no` と表示された場合にのみ続行します。必要な管理用経路についても有効設定を確認します。先行する設定またはMatchルールが優先される場合は、**再読み込みしないでください**。新しいファイルだけを削除し、設定が元に戻ったことを検証してから、優先順位を調査します。ファイル名を無作為に変更しても解決にはなりません。

**サーバーコンソール、通常ユーザー。sudoを使います:**

```bash
sudo systemctl reload "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo journalctl -u "$SSH_UNIT" -b -n 30 --no-pager
```

再読み込みを行うと、実行中のデーモンに設定を読み直させます。ファイアウォールの再読み込みでも、ソケットのバインド設定の変更でもありません。コンソールと元のセッションを開いたままにし、レッスン4の手順で**新たに確立したクライアントの鍵のみのログイン**を作成して、管理用SSH経路も再確認します。古い認証済みセッションが引き続き存在していても、新しいログインが機能する証明にはなりません。

## 完了と確実な復旧

ホストフィンガープリントが検証済みであること、パスフレーズで保護された専用ユーザー鍵があること、所有権と権限が正しいこと、強化前に新しいログインを2回目まで確認したこと、関連するアカウント／経路で期待どおりの `-T -C` 結果が得られること、そして再読み込み後にも新しいログインが成功することが完了条件です。認証失敗とTCP接続拒否の違いを説明してください。

**サーバーコンソール**から、ポリシーをロールバックする練習をします:

```bash
sudo rm -i -- /etc/ssh/sshd_config.d/00-network-beginner.conf
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.restored"
diff -u "$SERVER_NOTE/effective.before" "$SERVER_NOTE/effective.restored"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.restored"
diff -u "$SERVER_NOTE/root-effective.before" "$SERVER_NOTE/root-effective.restored"
```

自分が作成したファイルだけを削除することを確認してください。差分が表示されなければ、通常アカウントの有効設定はベースラインと一致しています。rootの場合と、記録した管理用ケースも確認してください。その間に他の管理者や設定管理システムが状態を変更していた場合は、ディレクトリ全体を以前の状態に戻すのではなく、差分を調査してください。構文と意図した復元後の値を確認できてから `$SSH_UNIT` を再読み込みし、新しいログインを検証します。強化後に新しいログインが失敗した場合も、このコンソール手順が復旧方法になります。

強化したコース環境を維持する場合は、同じ検証手順を通して管理対象のドロップインを再適用してもかまいません。それ以外の場合は、次の順序で後片付けを行います:

1. **サーバーの対象アカウント:** `~/.ssh/authorized_keys` をnanoで開き、コースのコメントと記録したユーザー鍵のフィンガープリントで特定できる鍵の1行だけを削除します。無関係な鍵はすべて残してください。ファイルが存在した場合は `"$SERVER_NOTE/authorized_keys.before"` と照合します。記録した数値モードに戻します。元々存在せず、現在空である場合に限り、この空ファイルだけを削除します。`.ssh` を作成した場合に限り、空であれば `rmdir` で削除します。元々存在したパスについて、記録したホームディレクトリ／`.ssh` のモードを復元します。共有アカウントでは、バックアップで上書きせず、並行して行われた変更との整合性を確認してください。
2. **クライアント:** コースのセッションを終了し、公開鍵を失効させてから、記録した `SSH_LAB_DIR` 内の `id_ed25519`、`id_ed25519.pub`、`known_hosts` だけを `rm -i` で削除し、続けて `rmdir "$SSH_LAB_DIR"` を実行します。余分なファイルがある場合は、正確なファイル名を確認してください。再帰的な削除は使わないでください。既存のクライアント側SSHファイルは一度も置き換えていません。
3. **サーバー:** レッスンで作成した正確なベースライン／バックアップファイルを確認後、`SERVER_NOTE` から削除し、空になったディレクトリを削除します。管理用のベースラインファイルを作成した場合は、後片付けの対象が明確になるよう、ファイル名を記録してください。
4. 記録したサービス／ソケットの実行時状態は、自分が変更しており、後続のレッスンでSSHを必要としない場合にのみ復元してください。Ubuntuでソケットアクティベーションが元々有効だった場合は、そのソケットを維持してください。サービスが当初停止していたという理由だけで無効化してはいけません。パッケージを新たにインストールした場合、後続のレッスンのために残しておいてもかまいません。パッケージを完全に元に戻すにはスナップショットを使います。スナップショットを使うと、それ以降にゲストで行った作業も破棄されます。

## 主な参考資料

2026年9月15日確認:

- [Ubuntu Server OpenSSH](https://documentation.ubuntu.com/server/how-to/security/openssh-server/): インストール、`ssh.service`、Includeの優先順位。
- [Ubuntu 24.04のリリースノート](https://discourse.ubuntu.com/t/noble-numbat-release-notes/39890): OpenSSHのソケットアクティベーションとソケット設定ジェネレーター。
- [Rocky LinuxでのOpenSSH鍵の設定](https://docs.rockylinux.org/9/guides/security/ssh_public_private_keys/): RockyのOpenSSH手順。
- [OpenSSH `ssh`](https://man.openbsd.org/ssh)、[`ssh-keygen`](https://man.openbsd.org/ssh-keygen)、[`sshd`](https://man.openbsd.org/sshd)、[`sshd_config`](https://man.openbsd.org/sshd_config): 身元確認、鍵、検証、Include/Match、有効設定。
- [Ubuntu 24.04の `ssh-copy-id`](https://manpages.ubuntu.com/manpages/noble/man1/ssh-copy-id.1.html): 選択した鍵のインストールと既存鍵の処理。

[小テスト](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [ホストのセキュリティへ進む](06-firewalls-host-security.md)
