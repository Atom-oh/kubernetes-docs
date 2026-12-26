# ConfigMap ボリューム更新とファイル参照のラボ

> **難易度**: 中級
> **所要時間の目安**: 25 分（ボリュームの更新待ち時間として最大 3 分を含む）
> **検証環境**: kind v0.33.0 (Kubernetes v1.37.0)、kubectl v1.36.2、Linux arm64 (kernel 6.18.35)
> **最終更新日**: 2026年12月22日

## 学習目標

- ConfigMap ボリュームの `..data` リンクと inode を、変更前後で比較する。
- 同一プロセス内で、保持した fd、新たに開いたファイル、メモリに保持した値がどのように異なるかを確認する。
- `subPath` マウントが保持するファイルを `mountinfo` で見つけ、コンテナを再起動すると何が変わるかを確認する。
- リロードで新しい値が取り込まれるタイミングと、ファイル監視が2回目の変更を検知できないことを確認する。

[ConfigMap ボリュームの更新とファイル参照の原則](../../kernel/05-configmap-volume-file-reference.md)では、それぞれの結果が生じる理由を説明しています。ConfigMap の作成と注入の基本については、[ConfigMap と Secret のラボ](../core/05-configuration-secrets-lab.md)から始めてください。

## 前提条件

- [ ] Docker が実行中であること、[kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0、および kubectl v1.36 以降
- [ ] bash。**新しく開いた1つのターミナル**で、コマンドを順番に実行してください。コマンド間でシェル変数と関数を共有するため、途中でターミナルを切り替えないでください。新しいターミナルには専用の `KUBECONFIG` が設定されていないため、`kubectl` のコマンドは普段使っているクラスターに送られます。
- [ ] インターネット接続（kind のノードイメージと Python イメージを取得するため）
- [ ] Linux ホスト。この手順は arm64 でのみ実行しており、macOS や Windows では確認していません。

2つ目のターミナルは任意です。ステップ1でログをリアルタイムに追いたい場合にのみ必要です。

ディレクトリ名のタイムスタンプ、inode 番号、待ち時間は実行のたびに異なります。値そのものではなく、**値が同じままか変化するかを比較してください**。

## ステップ0: 専用クラスター

このラボでは一時ディレクトリと専用の kubeconfig を使用します。普段使っている `~/.kube/config` と現在のコンテキストは変更されません。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/cm-ref-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
kind create cluster --name cm-ref-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl create namespace cm-ref-lab
kubectl config set-context --current --namespace=cm-ref-lab
kubectl get nodes
```

最後のコマンドで期待される出力です。`Ready` と表示されたら次に進んでください。

```text
NAME                       STATUS   ROLES           AGE   VERSION
cm-ref-lab-control-plane   Ready    control-plane   22s   v1.37.0
```

<details>
<summary>ノードが Ready にならない場合</summary>

kind ノードのログに `too many open files` と表示される場合、ホストの inotify の上限に達しています。[kind の既知の問題](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files)を参照してください。共有サーバーでは、上限を変更する前に管理者に相談してください。

</details>

## ステップ1: ConfigMap とボリュームマウント

まず、3通りの方法で値を読み取る小さなプログラムを作成します。0.2秒ごとに3つの値をすべて取得し、いずれかが変わると行を出力します。

```bash
cat > "$LAB_DIR/reader.py" <<'EOF'
import os, signal, sys, time

PATH = "/config/log_level"

def read_path():                      # path: open the path again every time
    with open(PATH) as f:
        return f.read().strip()

fd = os.open(PATH, os.O_RDONLY)       # fd: open once and never close
memory = read_path()                  # memory: keep the value read at startup

def reload(signum, frame):            # SIGHUP: open the path again, update memory
    global memory
    memory = read_path()

signal.signal(signal.SIGHUP, reload)
signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))

last = None
while True:
    held = os.pread(fd, 100, 0).decode().strip()   # read the held fd from offset 0
    now = f"path={read_path()} fd={held} memory={memory}"
    if now != last:
        print(time.strftime("%H:%M:%S"), now, flush=True)
        last = now
    time.sleep(0.2)
EOF
kubectl create configmap app-config --from-literal=log_level=INFO
kubectl create configmap lab-code --from-file="$LAB_DIR/reader.py"
```

次に、1つの Pod 内で3つのコンテナを起動します。

| コンテナ | コード | ConfigMap のマウント方法 |
|---|---|---|
| `dir` | `reader.py` | ボリュームディレクトリを `/config` にマウント |
| `subpath` | `reader.py`（同じコード） | 1つのファイルを `subPath` で `/config/log_level` にマウント |
| `watch` | BusyBox `inotifyd` | 独自のボリュームディレクトリを `/config` にマウント |

```bash
cat > "$LAB_DIR/pod.yaml" <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: reader
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: dir
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: subpath
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config/log_level
      subPath: log_level
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: watch
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["inotifyd", "-", "/config/log_level:cweDMx", "/config:y"]
    volumeMounts:
    - name: config-watch
      mountPath: /config
      readOnly: true
  volumes:
  - name: config
    configMap:
      name: app-config
  - name: config-watch
    configMap:
      name: app-config
  - name: code
    configMap:
      name: lab-code
EOF
kubectl apply -f "$LAB_DIR/pod.yaml"
kubectl wait --for=condition=Ready pod/reader --timeout=180s
```

あとで使う4つの関数を定義します。

```bash
in_dir() { kubectl exec reader -c dir -- "$@"; }
in_sub() { kubectl exec reader -c subpath -- "$@"; }

# Print the inode of the link itself, then the inode of the file it leads to.
show_inode() {
  in_dir stat -c 'link   inode=%i  %N' /config/log_level
  in_dir stat -L -c 'target inode=%i  links=%h' /config/log_level
}

# Open the path once a second until it shows the wanted value.
wait_level() {
  local start=$SECONDS
  while [ $((SECONDS - start)) -lt 180 ]; do
    if [ "$(in_dir cat /config/log_level)" = "$1" ]; then
      echo "$1 visible after $((SECONDS - start))s"
      return 0
    fi
    sleep 1
  done
  echo "still not $1 after 180s: run 'kubectl describe pod reader'" >&2
  return 1
}
```

起動時のログを確認します。

```bash
kubectl logs reader -c dir
kubectl logs reader -c subpath
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:33:50 path=INFO fd=INFO memory=INFO
```

どちらのコンテナでも、3つの値はまだすべて一致しています。

<details>
<summary>任意: 2つ目のターミナルでログをリアルタイムに追う</summary>

最初のターミナルで `echo "$KUBECONFIG"` を実行してパスを表示し、2つ目のターミナルでは `<path>` の代わりにそのパスを使います。

```sh
export KUBECONFIG=<path>
kubectl logs -f reader -c dir
```

</details>

## ステップ2: `..data` リンクを確認する

```bash
in_dir ls -la /config
in_dir readlink -f /config/log_level
```

```text
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:33 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:33 ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            32 Dec 22 13:33 ..data -> ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level
```

ファイルに見える `log_level` はリンクであり、`..data` もリンクです。タイムスタンプ付きディレクトリ内の実ファイルにたどり着くには、2つのリンクをたどります。

## ステップ3: 変更前後の inode を比較する

変更前の状態を記録します。`stat` はリンク自体を表示します。`stat -L` はリンクを最後までたどった先のファイルを表示します。

```bash
show_inode
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=127562822  links=1
```

値を `DEBUG` に変更し、すぐにファイルを読み取ります。

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"DEBUG"}}'
kubectl get configmap app-config -o jsonpath='{.data.log_level}{"\n"}'
in_dir cat /config/log_level; echo
```

```text
configmap/app-config patched
DEBUG
INFO
```

API 上の値はすでに `DEBUG` ですが、ファイルにはまだ `INFO` と表示されています。この Pod を kubelet が次に同期すると、値が変わります。変更がたまたま同期の直前に行われた場合は、両方の行に `DEBUG` と表示されることがあります。

**更新を待ちます。** 固定時間だけ待つのではなく、値が現れるまで1秒ごとにパスを開きます。デフォルト設定では、通常90秒以内に完了します。

```bash
wait_level DEBUG
```

```text
DEBUG visible after 59s
```

もう一度比較します。

```bash
show_inode
in_dir ls -la /config
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=631049549  links=1
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:35 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:35 ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            32 Dec 22 13:35 ..data -> ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
```

- `log_level` リンクの inode は**同じ**です。リンクに格納されているテキスト `..data/log_level` も変わっていません。
- リンク先のファイルの inode は**異なります**。ファイルが編集されたのではなく、別のファイルになっています。
- `..data` は新しいディレクトリを指しており、古いディレクトリは一覧に表示されなくなっています。

## ステップ4: 保持した fd と新たに開いたファイルを比較する

コンテナ内では `reader.py` が PID 1 であり、起動時に開いた fd 3 を閉じていません。

```bash
in_dir cat /config/log_level; echo
in_dir cat /proc/1/fd/3; echo
in_dir readlink /proc/1/fd/3
in_dir stat -L -c 'fd 3 inode=%i  links=%h' /proc/1/fd/3
```

```text
DEBUG
INFO
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
fd 3 inode=127562822  links=0
```

パスを開くと `DEBUG` が得られます。プロセスが保持している fd を通じて読み取ると `INFO` が得られます。fd 3 の inode をステップ3で変更前に記録した値と比較してください。同じ番号です。名前はすべて削除され、リンク数は 0 ですが、ファイル自体はまだ存在しています。

プロセスから見ても同じです。

```bash
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
```

`memory` も `INFO` です。fd の場合と同じように見えますが、この値はファイルではなく変数に格納されています。この2つはステップ6で異なる値になります。

## ステップ5: `subPath` とコンテナの再起動を比較する

`subpath` コンテナは `dir` と同じコードを実行します。ここでも毎回パスを新たに開きます。

```bash
in_sub cat /config/log_level; echo
in_sub stat -c 'inode=%i  links=%h  %F' /config/log_level
```

```text
INFO
inode=127562822  links=0  regular file
```

ファイルをたった今開いたにもかかわらず `INFO` と表示され、inode はステップ4の fd 3 と一致します。また、シンボリックリンクではなく通常のファイルです。2つのコンテナのマウント元を比較しましょう。`/proc/1/mountinfo` には PID 1 から見えるマウントが列挙されています。4番目のフィールドはマウント元のパス、5番目のフィールドはマウントポイントです。`show_mount` は `/config` 以下の行からこの2つのフィールドだけを取り出し、長い kubelet のプレフィックスを切り取ります。このラボの Pod ではボリューム名が `config` で始まるため、この関数を使えます。他の Pod では、`grep ' /config' /proc/1/mountinfo` で行全体を確認してください。

```bash
show_mount() { sed -nE 's#^.*kubernetes.io~configmap/(config[^ ]*) (/config[^ ]*) .*#\1  ->  \2#p'; }
in_dir cat /proc/1/mountinfo | show_mount
in_sub cat /proc/1/mountinfo | show_mount
```

```text
config  ->  /config
config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
```

`dir` にはボリュームディレクトリがマウントされています。`subpath` には古いディレクトリの単一ファイルがマウントされています。`//deleted` は、そのファイルの名前が削除されたことを意味します。

ここで `subpath` コンテナだけを再起動します。プログラムは `SIGTERM` で終了し、kubelet は同じ Pod 内でコンテナを再び起動します。このブロックは一度だけ実行してください。再起動回数が1になるまで待つため、2回目を実行するとタイムアウトします。

```bash
in_sub kill -TERM 1
kubectl wait pod/reader --timeout=60s \
  --for=jsonpath='{.status.containerStatuses[?(@.name=="subpath")].restartCount}'=1
kubectl wait --for=condition=Ready pod/reader --timeout=60s
sleep 1
kubectl logs reader -c subpath
in_sub cat /proc/1/mountinfo | show_mount
in_dir readlink /proc/1/fd/3
```

```text
pod/reader condition met
pod/reader condition met
13:35:52 path=DEBUG fd=DEBUG memory=DEBUG
config/..2026_12_22_13_35_20.3270150209/log_level  ->  /config/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
```

再起動したコンテナには新しいファイルがマウントされたため、3つの値はすべて `DEBUG` です。再起動していない `dir` では、fd 3 は削除済みファイルを指したままです。古いファイルを保持していたのは Pod ではなく、**実行中のコンテナとそのプロセス**でした。

## ステップ6: リロードを確認する

`SIGHUP` を受け取ると、`dir` 内のプログラムはパスを再び開き、`memory` を更新します。

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
13:36:00 path=DEBUG fd=INFO memory=DEBUG
```

`memory` は `DEBUG` になりましたが、`fd` は引き続き `INFO` です。このリロードでは、変数を更新するためにパスを再び開きます。保持している fd を閉じて開き直すわけではありません。

次に、順序を間違えて実行してみましょう。値を `WARN` に変更し、**ファイルが更新される前に**リロードします。

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"WARN"}}'
in_dir kill -HUP 1
wait_level WARN
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
configmap/app-config patched
WARN visible after 50s
13:36:56 path=WARN fd=INFO memory=DEBUG
```

ファイルには `WARN` と表示されますが、`memory` は `DEBUG` です。リロードに失敗したわけではありません。その時点では、パスはまだ古いファイルを指していました。たまたまシグナルより前に同期が行われた場合は、代わりに `memory=WARN` と表示されることがあります。ファイルが変更されたので、もう一度シグナルを送ります。

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
13:36:00 path=DEBUG fd=INFO memory=DEBUG
13:36:56 path=WARN fd=INFO memory=DEBUG
13:37:02 path=WARN fd=INFO memory=WARN
```

最後の行でも、`fd` は2回の変更を経たあとも、最初に開いたときの `INFO` のままです。

次に、ファイル監視がどうなったかを確認します。`watch` コンテナは、同じボリューム上のファイル `/config/log_level` とディレクトリ `/config` の両方を監視していました。

```bash
kubectl logs reader -c watch
```

```text
y	/config	..data
e	/config/log_level
D	/config/log_level
x	/config/log_level
y	/config	..data
```

| 文字 | 意味（BusyBox `inotifyd`） |
|---|---|
| `y` | ディレクトリに名前が移動されてきた（`IN_MOVED_TO`） |
| `e` | メタデータが変更された（`IN_ATTRIB`）。ここではリンク数が減少した |
| `D` | 監視対象のファイルが削除された（`IN_DELETE_SELF`） |
| `x` | ファイルを監視できなくなった（`IN_IGNORED`） |

ConfigMap は2回変更されましたが、ファイル監視（`/config/log_level`）が検知できたのは最初の変更まででした。ディレクトリ監視（`/config`）は2回とも `..data` の変更を検知しました。どこにも `c`（内容が変更された）も `w`（書き込み可能なファイルが閉じられた）もありません。

## ステップ7: クリーンアップ

```bash
kind delete cluster --name cm-ref-lab
rm -f -- "$LAB_DIR/reader.py" "$LAB_DIR/pod.yaml" "$LAB_DIR/kubeconfig"
rmdir -- "$LAB_DIR"
unset KUBECONFIG LAB_DIR
kind get clusters
```

最後の行に `cm-ref-lab` が表示されなければ完了です。他に kind クラスターがない場合は、`No kind clusters found.` と表示されます。このターミナルは閉じてかまいません。

ホストが混み合っている場合は `failed to delete cluster` と表示され、クラスターが残ることがあります。このドキュメントの検証中に一度発生しました。Docker がノードコンテナの終了を時間内に検知できなかったためです。もう一度 `kind delete cluster --name cm-ref-lab` を実行すると削除できました。

## 結果をまとめる

自分の結果を使って空欄を埋めてください。

| 観察項目 | 最初の変更前 | 最初の変更後 |
|---|---|---|
| `log_level` リンクの inode | | 同じ / 異なる |
| リンク先ファイルの inode | | 同じ / 異なる |
| `dir` の fd 3 が指す先の inode とリンク数 | | |
| `subpath` が開くファイルの inode とリンク数 | | |

<details>
<summary>解答例を表示（検証時の値）</summary>

| 観察項目 | 最初の変更前 | 最初の変更後 |
|---|---|---|
| `log_level` リンクの inode | 104664341 | 104664341（同じ） |
| リンク先ファイルの inode | 127562822 | 631049549（異なる） |
| `dir` の fd 3 が指す先の inode とリンク数 | 127562822, 1 | 127562822, 0 |
| `subpath` が開くファイルの inode とリンク数 | 127562822, 1 | 127562822, 0 |

このラボでは、変更前の fd 3 と `subpath` の値は出力されません。その時点では3つの参照すべてが同じファイルを指しているため、ステップ3の値を使います。

</details>

## 検証範囲

2026年12月22日、上記の環境でこのドキュメントの `bash` ブロックを変更せずに最初から最後まで実行し、ブロック間に5秒の間隔を置いて出力をコピーしました。これらの出力は1回の実行によるものなので、待ち時間は代表値ではありません。[原則の解説](../../kernel/05-configmap-volume-file-reference.md#when-the-swap-happens)には、遅延を繰り返し測定した結果があります。

## 次のステップ

- [ConfigMap ボリュームの更新とファイル参照の原則に関するクイズ](../../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)
- 本番環境で再起動、リロード、待機のどれを選ぶべきかについては、ブログの[再起動の判断表](https://blog.atomai.click/configmap-stale-value/#decision)（韓国語）を参照してください。
