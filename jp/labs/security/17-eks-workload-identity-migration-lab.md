# EKS ワークロード IAM 移行ラボ: ノードロールから IRSA と Pod Identity へ

> **難易度**: 上級
> **所要時間の目安**: 40～60 分（`harden` を実行する場合は約 30 分追加）
> **対応バージョン**: Amazon EKS 1.36、AWS CLI 2.35.11（Pod 内）で検証済み
> **最終更新日**: 2026年11月21日

## 学習目標

- 同じ orders アプリのコピーを3つ用意し、すべてがノード IAM ロールを使う状態から始めて、1つを IRSA に、もう1つを EKS Pod Identity に移行します。
- 2つの方法で、注入される環境変数、トークン、ロールの信頼ポリシーがどのように異なるかを実際に確認します。
- ノードロールから S3 権限を取り消し、移行していない Pod だけが拒否されることを確かめ、IAM と関連付けの結果整合性を観察します。
- （任意）IMDS のホップ制限を 1 に下げ、通常の Pod がノードの認証情報を取得する経路を閉じます。
- サーバーサイドのドライランを使い、1つの ServiceAccount に IRSA アノテーションと Pod Identity の関連付けの両方がある場合、新しい Pod に何が渡されるかを確認します。

このラボでは、[EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](../../security/17-eks-workload-identity-migration.md)の[ライブデモ](../../security/17-eks-workload-identity-migration.md#live-demo)を段階的に進めます。最初にワークブックの[IRSA のフロー](../../security/17-eks-workload-identity-migration.md#irsa-flow)と[Pod Identity のフロー](../../security/17-eks-workload-identity-migration.md#pod-identity-flow)を読んでください。

## 所要時間と費用

| 手順 | 実測時間 | 備考 |
| --- | --- | --- |
| `up` | 174 秒（実行 `t1121`） | 主にノードグループの作成。環境によって3～5分 |
| `migrate-irsa` | 6 秒 | |
| `migrate-podid` | 11 秒 | 関連付けが Pod の受付に反映されるまでの5秒を含む |
| `diff` | 8 秒 | 読み取り専用 |
| `revoke` | 最初の `denied` まで13秒 | コマンドは17～18秒後に戻る |
| `harden`（任意） | 878 秒 | ノードグループのローリング置換 |
| `restore` | 15秒。`harden` の後は578秒 | 繰り返し練習する場合に使用 |
| `down` | 323 秒（実行 `t1121`） | 主にノードグループの削除 |

費用の大半は t3.medium のオンデマンドインスタンス（ソウルリージョンで1時間あたり0.052米ドル）と20 GiBの gp3 ボリュームです。ラボを1時間実施した場合の費用は約0.06米ドルで、S3 リクエストと API 呼び出しの費用はごくわずかです。任意の公開デモページを使うと、ALB の費用が1日あたり約0.55米ドル加わります。終了したら、必ず `down` でリソースをクリーンアップしてください。

## 前提条件

- [ ] **既存の EKS クラスター**（1.36で検証済み）。このデモの中核部分では、クラスター、VPC、サブネット、セキュリティグループは作成しません（任意の `page-up` のみ、内部 ALB 用のセキュリティグループを1つ作成し、`PAGE_DOMAIN` の DNS レコードを作成します）。クラスターの vpc-cni がノードロールで実行されている一般的な構成を前提とします。
- [ ] `eks-pod-identity-agent` アドオンがインストールされていること。このスクリプトはインストールの有無を確認するだけで、インストールはしません。
- [ ] クラスターの issuer が **IAM OIDC プロバイダー**として登録されていること。このスクリプトはこれも作成しません。
- [ ] クラスターの VPC 内にある**プライベートサブネット**と、それらの Name タグ。`MapPublicIpOnLaunch=false` のサブネットだけが受け入れられます。ノードは、VPC に既存の NAT 経路を通じて `public.ecr.aws/aws-cli/aws-cli` を取得します。
- [ ] ツール: AWS CLI v2、kubectl、jq、bash、git。
- [ ] 権限: EKS、EC2（起動テンプレート）、IAM、S3 の権限と、クラスターへの cluster-admin アクセスを持つ認証情報。一時的な認証情報を使い、長期間有効なアクセスキーは使わないでください。

### 事前確認コマンド

```bash
export AWS_REGION=ap-northeast-2
export CLUSTER=<CLUSTER> VPC_NAME=<Name tag of the cluster VPC> \
  SUBNET_NAMES=<private subnet Name tag 1>,<private subnet Name tag 2>

aws sts get-caller-identity --query Arn --output text
aws eks describe-addon --cluster-name "$CLUSTER" --addon-name eks-pod-identity-agent \
  --query addon.status --output text                       # ACTIVE
ISSUER=$(aws eks describe-cluster --name "$CLUSTER" \
  --query cluster.identity.oidc.issuer --output text | sed 's#^https://##')
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
aws iam get-open-id-connect-provider --open-id-connect-provider-arn \
  "arn:aws:iam::${ACCOUNT_ID}:oidc-provider/${ISSUER}" --query ClientIDList   # ["sts.amazonaws.com"]
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=tag:Name,Values=$VPC_NAME" \
  --query 'Vpcs[0].VpcId' --output text)
aws eks describe-cluster --name "$CLUSTER" --query cluster.resourcesVpcConfig.vpcId --output text  # must equal $VPC_ID
aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" "Name=tag:Name,Values=$SUBNET_NAMES" \
  --query 'Subnets[].[Tags[?Key==`Name`]|[0].Value,SubnetId,MapPublicIpOnLaunch]' --output table
```

アドオンが `ACTIVE` であること、OIDC プロバイダーの検索に成功すること、クラスターの VPC ID が `VPC_NAME` で見つかった VPC と一致すること、すべてのサブネットで `MapPublicIpOnLaunch` が `False` であることを確認します。いずれかを満たさない場合、`up` は何も作成する前に停止します。

### コードと環境ファイル

```bash
git clone https://github.com/Atom-oh/kubernetes-docs.git
cd kubernetes-docs/examples/security/eks-workload-identity

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/eks-workload-identity-demo"
mkdir -p "$STATE_DIR"
cat > "$STATE_DIR/env" <<'EOF'
export AWS_REGION=ap-northeast-2
export CLUSTER=<CLUSTER>
export VPC_NAME=<Name tag of the cluster VPC>
export SUBNET_NAMES=<private subnet Name tag 1>,<private subnet Name tag 2>
EOF

export RUN_ID=lab01     # 4–12 lowercase letters or digits; goes into resource names wid-<RUN_ID>-*
export NS="wid-$RUN_ID"
export KUBECONFIG="$STATE_DIR/kubeconfig-$RUN_ID"   # the dedicated kubeconfig demo.sh writes
```

`demo.sh` は実行のたびにこの env ファイルを読み込むため、2つ目のターミナルで実行する `watch` でも同じ値が使われます。このファイルはシェル変数の後に読み込まれるため、同じ名前のシェル変数があればファイル内の値が優先されます。以下で `kubectl` を直接実行するときは、上記の `KUBECONFIG` を使って、別のクラスターコンテキストに接続できないようにしてください。このファイルは最初に `up` を実行したときに作成されます。

スクリプトが表示するコマンドと結果では、アカウント ID、OIDC issuer ID、クラスター名、起動テンプレート ID がそれぞれ `<ACCOUNT_ID>`、`<OIDC_ID>`、`<CLUSTER>`、`<LAUNCH_TEMPLATE_ID>` に置き換えられます。以下の想定出力でも同じように置き換えています。これらは2026年11月21日にソウルリージョンで実施したリハーサルの結果で、各ブロックには実行 ID（`t1121`、または ID を伏せた `<RUN_ID>`）が記載されています。画面には自分の `RUN_ID` とタイムスタンプが表示されます。

## ステップ0: ラボ環境をデプロイする（`up`）

**コマンド**（ターミナル A）

```bash
./demo.sh up "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`、174秒）

```text
==> bucket and test object
==> node role (with the app's S3 permission, the legacy pattern)
==> IRSA and Pod Identity roles
==> creating node group wid-t1121 (3–5 min)
==> namespace, ServiceAccounts and three copies of the orders app
Waiting for deployment "orders-legacy" rollout to finish: 0 of 1 updated replicas are available...
deployment "orders-legacy" successfully rolled out
deployment "orders-irsa" successfully rolled out
deployment "orders-podid" successfully rolled out
==> ready. In a second terminal run: ./demo.sh watch t1121
```

**確認する項目**

```bash
./demo.sh status "$RUN_ID"
aws ec2 describe-launch-template-versions --launch-template-name "wid-$RUN_ID-node" --versions '$Latest' \
  --query 'LaunchTemplateVersions[0].LaunchTemplateData.MetadataOptions'
```

- `status` には、ノードグループが `ACTIVE t3.medium lt-version=1`、3つすべてのロール（`wid-<RUN_ID>-node`、`-irsa`、`-podid`）にインラインポリシー `OrdersReadInvoices` があること、バケットが `present`、`pod-id 0 association(s)`、`irsa SA (not annotated)`、3つの Pod が `Running` と表示されます。
- 起動テンプレートの `MetadataOptions` は `HttpTokens: required`、`HttpPutResponseHopLimit: 2`、`HttpEndpoint: enabled` です。

**理由。** `up` は、本番環境のノードグループと同じ出発点を構築します。IMDSv2 は必須ですが、ホップ制限が2の場合、ホストネットワークを使わない通常の Pod でも IMDS トークンとノードロールの認証情報を取得でき、そのノードロールにはアプリ用の `s3:GetObject` 権限があります。IRSA と Pod Identity のロールはあらかじめ作成されますが、まだどの ServiceAccount にも関連付けられていません。

## ステップ1: 開始時の状態を確認する（`watch`）

**コマンド**（ターミナル B、同じディレクトリ）

```bash
export RUN_ID=lab01
./demo.sh watch "$RUN_ID"     # refreshes every 2 s; Ctrl-C to stop
```

**想定画面**（実測、実行 `<RUN_ID>`）

```text
04:11:37 EKS workload identity — <CLUSTER>/wid-<RUN_ID>  (Ctrl-C to stop)

COPY            CREDENTIALS    ROLE                           S3        AT
orders-legacy   node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:11:36
orders-irsa     node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:11:35
orders-podid    node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:11:36

node role: wid-<RUN_ID>-node   bucket object: invoices/2026-11.txt
```

**確認する項目。** 3行すべてに `node (IMDS)`、`wid-<RUN_ID>-node ← node`、`allowed` と表示され、`AT` の時刻が3秒ごとに変わることを確認します。この画面は、各コピーの最新 Pod から取得した最新ログ行をもとに描画されます。ターミナル A では、未加工の JSON を確認できます。

```bash
kubectl -n "$NS" logs deploy/orders-legacy --tail=3
# format: {"t":"HH:MM:SS","src":"imds","role":"wid-<RUN_ID>-node","s3":"allowed"}
```

**理由。** 3つの Pod にはいずれも認証情報の環境変数が注入されていないため、AWS CLI のデフォルトプロバイダーチェーンは最後の手段である IMDS に進み、ノードロールを取得します。`app.sh` は、`AWS_WEB_IDENTITY_TOKEN_FILE` または `AWS_CONTAINER_CREDENTIALS_FULL_URI` の有無に基づいて `src` を設定し、`sts get-caller-identity` の ARN からロール名を取得します。トークンやキーは出力しません。

## ステップ2: IRSA に移行する（`migrate-irsa`）

**コマンド**（ターミナル A）

```bash
./demo.sh migrate-irsa "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`、6秒）

```text
==> IRSA: point the ServiceAccount at its own role, then restart the copy
$ kubectl -n wid-t1121 annotate serviceaccount orders-irsa --overwrite eks.amazonaws.com/role-arn=arn:aws:iam::<ACCOUNT_ID>:role/wid-t1121-irsa
$ kubectl -n wid-t1121 rollout restart deployment/orders-irsa
$ kubectl -n wid-t1121 rollout status deployment/orders-irsa --timeout=180s
Waiting for deployment "orders-irsa" rollout to finish: 1 old replicas are pending termination...
deployment "orders-irsa" successfully rolled out
```

ターミナル B では、`orders-irsa` の行が `IRSA (STS)`、`wid-<RUN_ID>-irsa`、`allowed` に変わり、他の2行は変わりません（実測、実行 `<RUN_ID>`）。

```text
orders-legacy   node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:11:59
orders-irsa     IRSA (STS)     wid-<RUN_ID>-irsa              allowed   04:12:01
orders-podid    node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:12:00
```

**自分で確認する。** Kubernetes オブジェクトのどこが変わったかを確認します。

```bash
# 1) The ServiceAccount annotation
kubectl -n "$NS" get sa orders-irsa \
  -o jsonpath='{.metadata.annotations.eks\.amazonaws\.com/role-arn}{"\n"}'

# 2) Names of the environment variables the webhook added to the new Pod (no values)
POD=$(kubectl -n "$NS" get pod -l app=orders,track=irsa \
  --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1:].metadata.name}')
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .spec.containers[0].env[*]}{.name}{"\n"}{end}'

# 3) The projected token mount path
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .spec.containers[0].volumeMounts[*]}{.mountPath}{"\n"}{end}'
```

**確認する項目**

- アノテーションが `arn:aws:iam::<ACCOUNT_ID>:role/wid-<RUN_ID>-irsa` であること。
- マニフェストに元からある `BUCKET`、`KEY`、`AWS_REGION` などに加えて、Webhook が追加した `AWS_STS_REGIONAL_ENDPOINTS`、`AWS_ROLE_ARN`、`AWS_WEB_IDENTITY_TOKEN_FILE` が変数一覧に表示されること。
- マウントパスに `/var/run/secrets/eks.amazonaws.com/serviceaccount` が含まれること。
- `orders-legacy` と `orders-podid` の Pod には、これらの変数がないこと。

**理由。** EKS のミューテーティング Webhook は、Pod の**作成時**に ServiceAccount の `eks.amazonaws.com/role-arn` アノテーションを読み取り、変数とトークンボリュームを追加します。実行中の Pod は変化しないため、スクリプトはアノテーションを付けた直後に `rollout restart` を実行します。新しい Pod では、AWS CLI が IMDS より前にある Web Identity トークンプロバイダーを見つけ、STS の `AssumeRoleWithWebIdentity` を通じて IRSA ロールを取得します。

## ステップ3: Pod Identity に移行する（`migrate-podid`）

**コマンド**（ターミナル A）

```bash
./demo.sh migrate-podid "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`、11秒）

```text
==> Pod Identity: associate the ServiceAccount with its role in the EKS API, then restart
$ aws eks create-pod-identity-association --cluster-name <CLUSTER> --namespace wid-t1121 --service-account orders-podid --role-arn arn:aws:iam::<ACCOUNT_ID>:role/wid-t1121-podid --tags Lab=eks-workload-identity-demo\,LabRun=t1121 --query association.associationId --output text
==> waiting for the association change to reach Pod admission (eventually consistent)
    2s  not yet   injected after 5s
$ kubectl -n wid-t1121 rollout restart deployment/orders-podid
$ kubectl -n wid-t1121 rollout status deployment/orders-podid --timeout=180s
Waiting for deployment "orders-podid" rollout to finish: 1 old replicas are pending termination...
deployment "orders-podid" successfully rolled out
```

ターミナル B では、`orders-podid` の行が `Pod Identity`、`wid-<RUN_ID>-podid`、`allowed` に変わります（実測、実行 `<RUN_ID>`）。

```text
orders-legacy   node (IMDS)    wid-<RUN_ID>-node  ← node    allowed   04:12:27
orders-irsa     IRSA (STS)     wid-<RUN_ID>-irsa              allowed   04:12:29
orders-podid    Pod Identity   wid-<RUN_ID>-podid             allowed   04:12:27
```

**自分で確認する**

```bash
# The association lives in the EKS API; the ServiceAccount has no annotation
aws eks list-pod-identity-associations --cluster-name "$CLUSTER" --namespace "$NS" \
  --query 'associations[].[serviceAccount,associationId]' --output text
kubectl -n "$NS" get sa orders-podid -o jsonpath='{.metadata.annotations}{"\n"}'

POD=$(kubectl -n "$NS" get pod -l app=orders,track=podid \
  --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1:].metadata.name}')
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .spec.containers[0].env[*]}{.name}{"\n"}{end}'
```

**確認する項目**

- `orders-podid` に対する関連付けが1つあり、ServiceAccount のアノテーションは空であること。
- 新しい Pod に `AWS_STS_REGIONAL_ENDPOINTS`、`AWS_CONTAINER_CREDENTIALS_FULL_URI`、`AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` があること。
- 出力の `injected after Ns` は、関連付けを作成してから Pod の受付時に注入されるまでの時間です。両方のリハーサルでは5秒でした。

**注入を待つ理由。** 関連付けは結果整合性を持ちます。最初のリハーサルでは、関連付けを作成してすぐにローリング更新したところ、Pod Identity の変数がない Pod が作られ、その Pod はノードロールを使い続けました。そのため、スクリプトは Deployment の Pod テンプレートを `kubectl create --dry-run=server` に通し、ミューテーティング Webhook が実際に変数を注入した後でのみローリング更新します。サーバーサイドのドライランは何も保存しませんが、実際の Pod と同じ受付処理を通るため、この確認に適しています。

## ステップ4: 2つの方法を比較する（`diff`）

**コマンド**

```bash
./demo.sh diff "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`）

```text
1. What EKS injected into each new Pod (env var names)
  irsa   AWS_STS_REGIONAL_ENDPOINTS, AWS_ROLE_ARN, AWS_WEB_IDENTITY_TOKEN_FILE
  podid  AWS_STS_REGIONAL_ENDPOINTS, AWS_CONTAINER_CREDENTIALS_FULL_URI, AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE

2. The projected ServiceAccount token (claims only)
  irsa   {"iss":"https://oidc.eks.ap-northeast-2.amazonaws.com/id/<OIDC_ID>","aud":["sts.amazonaws.com"],"sub":"system:serviceaccount:wid-t1121:orders-irsa","lifetime_s":86400}
  podid  {"iss":"https://oidc.eks.ap-northeast-2.amazonaws.com/id/<OIDC_ID>","aud":["pods.eks.amazonaws.com"],"sub":"system:serviceaccount:wid-t1121:orders-podid","lifetime_s":79636}

3. Who each role trusts
  irsa             {"principal":{"Federated":"arn:aws:iam::<ACCOUNT_ID>:oidc-provider/oidc.eks.ap-northeast-2.amazonaws.com/id/<OIDC_ID>"},"action":"sts:AssumeRoleWithWebIdentity","conditions":["<issuer>:aud","<issuer>:sub"]}
  podid            {"principal":{"Service":"pods.eks.amazonaws.com"},"action":["sts:AssumeRole","sts:TagSession"],"conditions":["aws:RequestTag/eks-cluster-arn","aws:RequestTag/kubernetes-namespace","aws:RequestTag/kubernetes-service-account"]}

4. Where the SDK goes for credentials
  irsa   Pod → STS AssumeRoleWithWebIdentity (regional endpoint) → temporary credentials
  podid  Pod → Pod Identity Agent 169.254.170.23 on the node → EKS Auth AssumeRoleForPodIdentity → credentials
  legacy Pod → IMDSv2 169.254.169.254 → node role credentials

5. Wiring lives in
  irsa   ServiceAccount annotation + IAM OIDC provider + per-role trust on issuer/sub
  podid  EKS association (1 found) + one service principal trust, reusable across clusters
```

**出力の読み方**

- **1**: どちらの方法も新しい Pod に変数を追加しますが、変数名は異なります。IRSA はロール ARN とトークンファイルを渡し、SDK は自ら STS を呼び出します。Pod Identity はロール ARN を渡さず、認証情報 URI と認証トークンファイルだけを渡します。Pod に割り当てるロールは関連付けによって決まります。
- **2**: どちらのトークンも、同じクラスター issuer が署名した ServiceAccount トークンで、`sub` の形式も同じです。違いは `aud` です。`sts.amazonaws.com` のトークンは STS だけが受け入れ、`pods.eks.amazonaws.com` のトークンは EKS Auth だけが受け入れます。Pod Identity トークンの有効期間は実行ごとに異なります。これは Webhook がランダムな揺らぎを加えるためです（実測では79,636秒と86,171秒）。
- **3**: IRSA ロールは `aud` と `sub` の条件を持つクラスターごとの OIDC プロバイダーを信頼するため、クラスターが増えるたびに信頼ポリシーも増えます。Pod Identity ロールはセッションタグ条件付きで1つのサービスプリンシパルを信頼するため、別のクラスターで信頼ポリシーを変更する必要はありません。
- **4～5** は、スクリプトが表示する固定の要約です。項目5の `1 found` だけが実際の関連付け数です。

**理由。** 2つの方法の違いは、誰がトークンを受け取り、ロールに変換するかです。IRSA では Pod が直接 STS にアクセスし、STS が OIDC プロバイダーを通じて署名を検証します。Pod Identity では、同じノード上の Agent が EKS Auth に問い合わせ、EKS Auth が関連付けを見つけてセッションタグ付きの認証情報を返します。

## ステップ5: ノードロールの権限を取り消す（`revoke`）

**コマンド**

```bash
./demo.sh revoke "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`、最初の `denied` まで13秒）

```text
==> remove the app's S3 permission from the node role
$ aws iam delete-role-policy --role-name wid-t1121-node --policy-name OrdersReadInvoices
==> waiting for IAM to propagate: legacy copy should flip to denied
    1s  legacy still: allowed     5s  legacy still: allowed     9s  legacy still: allowed   legacy denied after 13s
  orders-irsa   allowed via wid-t1121-irsa
  orders-podid  allowed via wid-t1121-podid
```

ターミナル B（実測、実行 `<RUN_ID>`。`revoke` の直後と60秒後で同じ結果）:

```text
orders-legacy   node (IMDS)    wid-<RUN_ID>-node  ← node    denied    04:12:56
orders-irsa     IRSA (STS)     wid-<RUN_ID>-irsa              allowed   04:12:58
orders-podid    Pod Identity   wid-<RUN_ID>-podid             allowed   04:12:58
```

**確認する項目**

- `denied` になるのは `orders-legacy` だけで、そのロールは引き続きノードロールです。認証情報は取得できていますが、そのロールには権限がなくなっています。
- IRSA と Pod Identity のコピーは `allowed` のままです。これは、アプリケーション権限に関して、これらのコピーがノードロールに依存しなくなったことを示します。
- 今後数分間、遅れて `allowed` になる読み取りがないかログを確認します。

```bash
kubectl -n "$NS" logs deploy/orders-legacy --since=10m | jq -r 'select(.s3=="allowed") | .t' | tail -n 3
```

**理由。** IAM ポリシーの変更は結果整合性を伴って反映されます。どちらのリハーサルでも最初の拒否は13秒後でしたが、最初のリハーサルでは約4.5分後にさらに2回 `allowed` の読み取りが発生しました。`revoke` は最初の `denied` が出た時点で戻るため、本番環境ではノードポリシーを削除した後も数分間監視を続けてから判断してください。

## ステップ6（任意）: IMDS 経路を閉じる（`harden`）

所要時間は約15分（実測878秒）なので、`revoke` の直後に開始し、ステップ7を続けてもかまいません。

**コマンド**

```bash
./demo.sh harden "$RUN_ID"
./demo.sh status "$RUN_ID"      # in another terminal: nodegroup UPDATING → ACTIVE
```

**想定出力**（実測、実行 `<RUN_ID>`、878秒）。スクリプトはノードグループを新しい起動テンプレートバージョンに更新し、完了するまで15秒ごとにドットを表示します。

```text
==> block Pod access to IMDS on the demo node group (hop limit 1)
$ aws eks update-nodegroup-version --cluster-name <CLUSTER> --nodegroup-name wid-<RUN_ID> --launch-template id=<LAUNCH_TEMPLATE_ID>\,version=2 --query update.id --output text
...
deployment "orders-legacy" successfully rolled out
==> legacy copy now has no credentials at all; IRSA and Pod Identity are unaffected
```

置換後の各コピーの最新ログ行（実測、実行 `<RUN_ID>`）:

```text
legacy: {"t":"04:00:27","src":"imds","role":"no-credentials","s3":"no-creds"}
irsa: {"t":"04:00:26","src":"irsa","role":"wid-<RUN_ID>-irsa","s3":"allowed"}
podid: {"t":"04:00:27","src":"pod-identity","role":"wid-<RUN_ID>-podid","s3":"allowed"}
```

**確認する項目**

```bash
aws ec2 describe-launch-template-versions --launch-template-name "wid-$RUN_ID-node" --versions '$Latest' \
  --query 'LaunchTemplateVersions[0].LaunchTemplateData.MetadataOptions'
```

- `HttpPutResponseHopLimit` が `1` で、`HttpEndpoint` は引き続き `enabled` であること。
- `orders-legacy` は認証情報をまったく取得できず（`no-credentials` / `no-creds`）、ほかの2つのコピーは新しいノード上でも `allowed` のままであること。

**理由。** ホップ制限が1の場合、IMDSv2 トークンの応答はノードのネットワーク名前空間から Pod へ渡れないため、通常の Pod はノードロールの認証情報を取得できません。**IMDS を無効にしないでください（`HttpEndpoint=disabled`）。** Pod Identity Agent はホストネットワーク上で動作し、EKS Auth を呼び出すために IMDS からノードロールの認証情報を取得します。IMDS を無効にすると、`orders-podid` も認証情報を失います。`hostNetwork` を使う Pod はホップ制限にかかわらず IMDS に到達できるため、別途管理してください。

`harden` の後に `restore` または `down` を実行する前に、ノードグループが再び `ACTIVE` になるまで待ってください。`harden` の後に `restore` を実行すると、ホップ制限が2に戻り、約10分かかります（実測578秒）。

## ステップ7: 実験 — IRSA アノテーションと関連付けの併用

ワークブックには、1つの ServiceAccount に IRSA アノテーションと関連付けの両方がある場合、EKS Webhook は新しい Pod に Pod Identity の変数だけを注入すると記載されています。ステップ3の後に自分で確認してください。`orders-irsa` には関連付けを作成しないでください。スクリプトの `restore` と `down` が削除するのは `orders-podid` の関連付けだけなので、`orders-irsa` の関連付けは残ってしまいます。代わりに、すでに関連付けがある `orders-podid` に一時的に IRSA アノテーションを追加します。

**7.1 注入結果を表示する関数** — `demo.sh` の `podid_injected()` と同じ方法で、Deployment の Pod テンプレートをサーバーサイドのドライランに通します。

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

injected() { # deployment name
  kubectl -n "$NS" get deployment "$1" -o json |
    jq --arg n "probe-$RUN_ID" '{apiVersion:"v1",kind:"Pod",metadata:{name:$n},spec:.spec.template.spec}' |
    kubectl -n "$NS" create --dry-run=server -o json -f - |
    jq -r '[.spec.containers[0].env[]?.name
            | select(test("^AWS_(ROLE_ARN|WEB_IDENTITY_TOKEN_FILE|CONTAINER_)"))] | join(", ")'
}
```

**7.2 基準状態: アノテーションだけがある ServiceAccount と、関連付けだけがある ServiceAccount**

```bash
injected orders-irsa     # expected (from diff output and coexistence.log): AWS_ROLE_ARN, AWS_WEB_IDENTITY_TOKEN_FILE
injected orders-podid    # expected (from diff output and coexistence.log): AWS_CONTAINER_CREDENTIALS_FULL_URI, AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE
```

**7.3 関連付けがある `orders-podid` に IRSA アノテーションを追加し、再度ドライランする**

```bash
kubectl -n "$NS" annotate sa orders-podid \
  "eks.amazonaws.com/role-arn=arn:aws:iam::${ACCOUNT_ID}:role/wid-${RUN_ID}-irsa"
injected orders-podid    # expected (from diff output and coexistence.log): AWS_CONTAINER_CREDENTIALS_FULL_URI, AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE
```

**7.4 後片付け: アノテーションを削除し、ローリング更新は行わない**

```bash
kubectl -n "$NS" annotate sa orders-podid eks.amazonaws.com/role-arn-
kubectl -n "$NS" get sa orders-podid -o jsonpath='{.metadata.annotations}{"\n"}'   # should be empty
```

**確認する項目。** 7.3 で `AWS_ROLE_ARN` がなく、Pod Identity の変数だけが表示されれば、ワークブックの記述と一致しています。2026年11月21日の実行 `<RUN_ID>` での実測結果は次のとおりです。アノテーションだけがある場合は `AWS_ROLE_ARN` と `AWS_WEB_IDENTITY_TOKEN_FILE`。関連付けの追加から5秒後は `AWS_CONTAINER_CREDENTIALS_FULL_URI` と `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` だけ。両方を削除してから2秒後は何も表示されません。ドライランでは Pod は作成されないため、実行中の `orders-podid` には影響しません。

**理由。** 関連付けがある ServiceAccount では、IRSA アノテーションがあっても EKS Webhook は Pod Identity の変数を優先し、IRSA の変数は注入しません。逆に、後から関連付けを追加しても、**すでに実行中の** Pod は再作成されるまで IRSA の変数を保持します。そのため、方法を切り替えるときはローリング更新で Pod を再作成し、使わないアノテーションを削除して、2つの設定が混在しないようにしてください。

## 公開デモページ（任意）

これを実行すると、参加者が各自のブラウザーで開ける読み取り専用のライブページが表示されます。3つのカードには、各コピーの認証情報の取得元、ロール、S3 の結果、EKS が注入した `AWS_*` 変数名、最近の読み取りが表示されます。ページ上で何かを変更することはできません。**URL を知っている人は誰でも閲覧できます**。そのため、表示されるのはロール名、Pod 名、注入された変数名、読み取り結果だけで、認証情報、トークン、アカウント ID、ARN は表示されません。

経路は CloudFront（HTTPS、GET/HEAD のみ、HTTP は HTTPS にリダイレクト）→ CloudFront VPC オリジン → **内部** ALB（HTTP 80）→ ダッシュボード Pod です。ALB のセキュリティグループでは、VPC の `CloudFront-VPCOrigins-Service-SG` からの通信のみを許可します。そのグループがまだ存在しない場合は、CloudFront のマネージドプレフィックスリスト（`com.amazonaws.global.cloudfront.origin-facing`）からの通信のみを許可します。インターネット向けロードバランサー、パブリック IP、パブリック CIDR ルールは作成されません。ダッシュボード Pod に IAM ロールはなく、Role にはこの namespace 内の Pod の一覧取得とログの読み取りだけが許可されています。デモノードのホップ制限は2なので、NetworkPolicy で Pod の送信先を DNS と TCP 443（Kubernetes API）に限定し、IMDS や Pod Identity Agent に到達できないようにしています。

**追加の前提条件**: AWS Load Balancer Controller、VPC CNI のネットワークポリシーが有効であること（`enableNetworkPolicy`）、CloudFront VPC オリジンに対応した最新の AWS CLI v2、CloudFront VPC オリジンとディストリビューション、ELB、EC2 セキュリティグループ、Route 53 レコードを作成および削除する権限、ACM 証明書の読み取り権限。env ファイルに次の3つの値を追加します。

```bash
export PAGE_DOMAIN=<page host name>
export PAGE_CERT_ARN=<ACM certificate ARN in us-east-1 covering PAGE_DOMAIN>
export PAGE_ZONE_ID=<public hosted zone ID for PAGE_DOMAIN>
```

**コマンド**

```bash
./demo.sh page-up "$RUN_ID"     # measured 446 s (mostly the VPC origin and distribution deployments)
./demo.sh status "$RUN_ID"      # page https://<PAGE_DOMAIN>/ (Deployed)
```

`PAGE_DOMAIN` に、この実行のディストリビューションを指していないレコードがすでにある場合、スクリプトは DNS に触れずに停止します。`page-down` の後に `page-up` を実行すると、その間に名前を検索したリゾルバーは最大15分間、「そのような名前はない」という応答をキャッシュすることがあります（ホストゾーンの SOA のネガティブ TTL）。再作成直後には、作業用ホストの VPC リゾルバーだけが NXDOMAIN を返し、権威 DNS サーバーとパブリックリゾルバーは正しく応答しました。約10分後には通常どおり名前解決されました。発表の直前にページを再作成しないでください。

**想定画面**（実測、実行 `<RUN_ID>`。各ステップでスクリーンショットを確認）: タイトル行のステップ表示はデモに合わせて変わります。開始時は「0 · 시작: 세 벌 모두 노드 역할」と表示され、3つのカードはいずれも node (IMDS) です。`migrate-irsa` の後は orders-irsa カードが IRSA に切り替わり、`migrate-podid` の後は orders-podid カードが Pod Identity に切り替わって、注入された変数名が表示されます。`revoke` の後は orders-legacy カードだけが赤くなり、`denied` と表示されます。

**確認する項目。** カードがターミナルの `watch` と一致し、上部の UTC 時刻が2秒ごとに変わることを確認します。ダッシュボード Pod から IMDS に接続できないことは、次のように確認できます。

```bash
P=$(kubectl -n "wid-$RUN_ID" get pod -l app=wid-dashboard -o name | head -1)
kubectl -n "wid-$RUN_ID" exec "$P" -- python3 -c "import urllib.request as u; u.urlopen(u.Request('http://169.254.169.254/latest/api/token', method='PUT', headers={'X-aws-ec2-metadata-token-ttl-seconds':'60'}), timeout=3)"
# measured: urllib.error.URLError (timed out) — blocked
```

**理由。** ダッシュボードは Kubernetes API から2秒ごとに状態を収集してメモリに保存し、`Cache-Control: max-age=1` を付けて応答します。CloudFront はこのヘッダーに従ってキャッシュするため、閲覧者が多くてもクラスターへの API 呼び出しは増えません。

**費用とクリーンアップ。** ページの稼働中は、ALB の費用が1日あたり約0.55米ドル加わります。`./demo.sh page-down "$RUN_ID"` で削除できます（実測546秒）。`down` を実行すると、最初にページが削除されます。何も残っていないことを確認するには、次のコマンドを実行します。

```bash
aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='wid-$RUN_ID-page'].Id" --output text   # empty
aws cloudfront list-vpc-origins --query "VpcOriginList.Items[?Name=='wid-$RUN_ID-page'].Id" --output text         # empty
aws elbv2 describe-load-balancers --names "wid-$RUN_ID-page" 2>&1 | grep -c LoadBalancerNotFound                   # 1
aws route53 list-resource-record-sets --hosted-zone-id "$PAGE_ZONE_ID" \
  --query "ResourceRecordSets[?Name=='$PAGE_DOMAIN.'].Type" --output text                                          # empty
```

## クリーンアップ（`down`）

`harden` を実行した場合は、先にノードグループが `ACTIVE` であることを確認してください。同じ RUN_ID で再度練習するには、`down` の代わりに `./demo.sh restore "$RUN_ID"` を実行し、開始時の状態に戻せます。

**コマンド**

```bash
./demo.sh down "$RUN_ID"
```

**想定出力**（実測、実行 `t1121`、323秒）

```text
==> deleted namespace
==> deleting node group (3–5 min)
==> deleted launch template
==> deleted role wid-t1121-node
==> deleted role wid-t1121-irsa
==> deleted role wid-t1121-podid
==> deleted bucket
==> done
```

**残存リソースの確認。** `down` は専用 kubeconfig を削除するため、AWS CLI を使って確認します。

```bash
aws eks describe-nodegroup --cluster-name "$CLUSTER" --nodegroup-name "wid-$RUN_ID" 2>&1 | grep -c ResourceNotFound   # 1
aws eks list-pod-identity-associations --cluster-name "$CLUSTER" --namespace "wid-$RUN_ID" \
  --query 'length(associations)'                                                             # 0
for r in node irsa podid; do
  aws iam get-role --role-name "wid-$RUN_ID-$r" >/dev/null 2>&1 && echo "left: wid-$RUN_ID-$r"
done                                                                                          # no output
aws ec2 describe-launch-templates --filters "Name=tag:LabRun,Values=$RUN_ID" \
  --query 'LaunchTemplates[].LaunchTemplateName' --output text                               # empty
aws ec2 describe-instances --filters "Name=tag:LabRun,Values=$RUN_ID" \
  "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[].Instances[].InstanceId' --output text                              # empty
aws s3api head-bucket --bucket "wid-$RUN_ID-$(aws sts get-caller-identity --query Account --output text)-$AWS_REGION" \
  2>&1 | grep -c 404                                                                         # 1
```

通常使っている kubeconfig でも、`kubectl get namespace wid-$RUN_ID` が `NotFound` を返すことを確認します。公開デモページを起動した場合は、CloudFront ディストリビューションや内部 ALB が残っていないことも確認してください。次のラボで使うなら env ファイルは残しておいてかまいません。不要になった場合は `$STATE_DIR` を削除してください。

## トラブルシューティング

| 症状 | 原因と対処 |
| --- | --- |
| 使用方法の説明（`Usage: ./demo.sh <command> RUN_ID`）だけが表示される | RUN_ID は小文字または数字の4～12文字にする必要があります。ハイフンや大文字は使えません。 |
| `set CLUSTER to an existing EKS cluster name` などのメッセージが表示される | `CLUSTER`、`VPC_NAME`、`SUBNET_NAMES` のいずれかが空です。env ファイルのパスと内容を確認してください。env ファイルの値がシェル変数より優先されます。 |
| `cluster VPC is not <VPC_NAME>` | `VPC_NAME` で見つかった VPC がクラスターの VPC ではありません。クラスターの VPC の Name タグを再確認してください。 |
| `private subnet '<name>' not found in <VPC_NAME>` | サブネットがクラスターの VPC 内にないか、`MapPublicIpOnLaunch=true` のパブリックサブネットです。プライベートサブネットの Name タグを使ってください。 |
| `eks-pod-identity-agent add-on is required` | `aws eks create-addon --cluster-name "$CLUSTER" --addon-name eks-pod-identity-agent` でインストールし、`ACTIVE` になるまで待ちます。クラスター管理者と調整してください。 |
| `IAM OIDC provider for the cluster is required` | クラスター issuer を IAM OIDC プロバイダーとして登録します（例: `eksctl utils associate-iam-oidc-provider --cluster "$CLUSTER" --approve`）。 |
| `role ... is not tagged for run ...; refusing to modify it` | 同じ名前のロールがすでに存在しますが、このラボのタグは付いていません。別の RUN_ID を使ってください。 |
| `up` がノードグループの作成時に止まる | `aws eks describe-nodegroup --cluster-name "$CLUSTER" --nodegroup-name "wid-$RUN_ID" --query nodegroup.health` を確認してください。プライベートサブネットから NAT 経路がないと、ノードはクラスターに参加できず、イメージも取得できません。 |
| `watch` に `starting` が表示され続ける | Pod がまだ `Running` になっていないか、ログがありません。`kubectl -n "$NS" get pods` と `kubectl -n "$NS" describe pod` で確認してください。 |
| `association change not visible to admission within 120s` | `aws eks list-pod-identity-associations` で関連付けが存在することを確認し、`migrate-podid` を再実行してください。関連付けがあれば作成をスキップし、注入確認に進みます。 |
| `migrate-podid` の後も `orders-podid` がノードロールを使っている | 注入前に Pod が作成されました。ステップ3のコマンドで変数を確認してください。なければ、`kubectl -n "$NS" rollout restart deploy/orders-podid` を再実行します。 |
| `legacy copy did not flip within 180s` | IAM の反映が遅れています。`watch` で監視を続けてください。`revoke` を再実行すると、ポリシーはすでに削除済みであると報告され、再び待機します。 |
| S3 の結果が `error` | `AccessDenied` や認証情報不足以外のエラーです。Pod から STS エンドポイントと S3 エンドポイントへの経路（NAT、VPC エンドポイント、DNS）を確認してください。 |
| 想定したロールなのに `denied` になる | ロールの ID とリソースへのアクセス許可は別です。バケットポリシー、SCP、権限境界、VPC エンドポイントポリシーを確認してください。 |

## 参考資料

- [EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](../../security/17-eks-workload-identity-migration.md) — このラボのワークブック
- [デモコードと発表者向け手順書](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/eks-workload-identity)
- [サービスアカウントの IAM ロール](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [EKS Pod Identity の仕組み](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [マネージドノードグループの起動テンプレート](https://docs.aws.amazon.com/eks/latest/userguide/launch-templates.html)

## 次のステップ

- [EKS ワークロード IAM 移行クイズ](../../quizzes/security/17-eks-workload-identity-migration-quiz.md)で理解度を確認します。
- 実際のワークロードで依存関係を調べ、カナリア方式で切り替える計画を立てるには、ワークブックの[本番移行の順序](../../security/17-eks-workload-identity-migration.md)を活用してください。
