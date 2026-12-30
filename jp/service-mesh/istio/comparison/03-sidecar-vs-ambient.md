# Sidecar と Ambient モードの選択ガイド（EKS 1.36 テスト結果）

> **報告されたテストバージョン**: Istio 1.30.2 / EKS 1.36.2 / Fortio 1.69.4
> **元の報告日**: 2026年8月21日 · **内容レビュー**: 2026年9月11日

この文書では、報告された mTLS、NetworkPolicy、レイテンシ、ロールアウトの測定値をそのまま保持しています。完全な生データアーカイブと正確な実行スクリプトは添付されておらず、このレビューでは AWS クラスターを再作成していません。構成と計算の確認は、これらの結果を独立に再現したものではありません。

付録は、具体的なスクリプト／構成上の欠陥を修正した**改訂版のラボ例**になりました。過去の数値の正確な出典として説明してはいけません。新たな測定値を報告する際は、実際のソフトウェア、イメージダイジェスト、ポリシー、成果物を保持してください。また、これらの結果を Istio 1.31 や別のバージョンの結果として表記し直してはいけません。

AWS 上で実際にテストしたもの: [Istio sidecar vs. ambient on EKS: latency, proxy CPU, rollout failures and L7 policy pitfalls](https://blog.atomai.click/istio-on-eks/)（韓国語）は、この報告とは別に、EKS 1.36、Istio 1.31.2 で測定されています。

## 意思決定の要約

| 要件 | Sidecar | Ambient（L4、waypoint なし） | Ambient（L7、waypoint あり） | Cilium |
|---|---|---|---|---|
| mTLS | 報告された STRICT チェックに合格 | 報告された STRICT チェックに合格 | 報告された STRICT チェックに合格 | 未測定。ID の相互認証と、別途有効にする WireGuard/IPsec は、STRICT と同等の単一スイッチではない |
| NetworkPolicy | テストしたアプリポートのルールが機能 | テストした通信経路では TCP 15008 も必要 | テストした通信経路では TCP 15008 も必要 | 未測定。Cilium は標準 Kubernetes NetworkPolicy と CiliumNetworkPolicy／クラスター全体向け拡張を適用する |
| ベースラインからの報告済み P50 増加 |+1.29 ms|+0.04 ms|+1.86 ms|未測定|
| 調整前のロールアウト |324 HTTP 503 + 非 HTTP エラー 2 件 /60,000|HTTP 503 0 件 + 非 HTTP エラー 195 件 /60,000|HTTP 503 1,528 件 + 非 HTTP エラー 84 件 /59,913|未測定|
| 強化後のロールアウト |観測エラー 0 件 /60,000|観測エラー 0 件 /60,000|HTTP 503 648 件 /60,000|未測定|

この報告では、Ambient L4 は観測された P50 の差が小さく、調整前の sidecar より成功しなかった応答が少なかった。sidecar と Ambient L4 のどちらも、強化後のサンプルではエラーが 0 件だった。HTTP 503 が 0 件というだけではダウンタイムが 0 だったことにはならず、waypoint で観測されたエラー率も、固有の障害率を示すものでも、IP の再利用が原因だったことを証明するものでもありません。

まず必要な機能を選び、そのうえでワークロードの予算に照らして、合計エラー数、レイテンシ、ID、運用面を検証してください。Cilium の列は文書化された機能のみを示しており、このテストサイクルでは Cilium をデプロイしていません。

## 1. mTLS: テスト結果（EKS 1.36.2、Istio 1.30.2）

元の報告では、専用の `mesh-isolated-test` クラスター、専用 VPC、Amazon Linux 2023 arm 64 m 7g.xlarge ノード、3 つのメッシュ namespace に適用した namespace スコープの STRICT PeerAuthentication が挙げられています。コントロールプレーンとワーカーノードの Kubernetes バージョンは 1.36.2 と報告されました。

記録された平文の Pod-IP 接続試行は失敗しました。

```text
plaintext-client -> sidecar echo pod:8080  => connection reset
plaintext-client -> ambient-L4 echo:8080  => EOF
plaintext-client -> ambient-L7 echo:8080  => EOF
```

記録されたメッシュ内の Service 呼び出しは、3 つのモードすべてで HTTP 200 を返しました。Envoy 関連のレスポンスヘッダーには違いがありましたが、ヘッダーの有無は暗号化の証拠でも、プロキシを通る経路全体の証拠でもありません。

証明書コマンドでは、証明書を保持または要求しているプロキシを調べていました。プロキシは証明書の発行元ではありません。

| ワークロード | 調査したプロキシ | SPIFFE ID | ルート CA |
|---|---|---|---|
| ambient-L4 echo | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l4/sa/default` | 共有 |
| ambient-L7 echo | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l7/sa/default` | 共有 |
| sidecar echo | istio-proxy | `spiffe://cluster.local/ns/mesh-test-sidecar/sa/default` | 共有 |


ここに示した ID は**namespace／ServiceAccount の ID**です。同じ default ServiceAccount を使う Echo Pod とクライアント Pod は同じ ID を共有します。これらは Pod ごとに固有の SPIFFE ID ではありません。ワークロード証明書は Istiod または構成された CA から提供されます。

報告された失敗／成功のケースは、対象の通信経路に対する STRICT 適用と整合しています。ただし、クラスター内のあらゆる経路、プロトコル、送信元、バイパス経路を網羅していることを示すものではありません。Ambient は Istio CNI のネットワーク名前空間キャプチャ経路と TCP 15008 上の HBONE を使用し、sidecar モードはワークロードプロキシを使用します。適用範囲については、[mTLS ガイド](../security/01-mtls.md)を参照してください。

## 2. NetworkPolicy: テスト結果

この報告では VPC CNI の NetworkPolicy 適用を使い、エージェントのバージョンを `v1.3.5-eksbuild.3` と特定しています。アドオンの完全な構成／バージョン、ポリシーエンドポイント、ノード状態の証拠はアーカイブされていません。過去の結果を記録する際は、報告されたバージョンを保持してください。

**適用が有効であることを確認したと著者が報告した後に実施された、記録済みの ingress ポートテスト:**

| モード | 結果 |
|---|---|
| sidecar | ✅ 200 OK（影響なし） |
| ambient-L4 | ❌ ブロック（`i/o timeout`） |
| ambient-L7 | ❌ ブロック（`i/o timeout`） |


**8080 と HBONE15008 を許可した後の記録済みの結果:**

| モード | 結果 |
|---|---|
| ambient-L4 | ✅ 200 OK（復旧） |
| ambient-L7 | ✅ 200 OK（復旧） |


これらの結果は、テストした通信経路で HBONE が重要であることを示しています。既存のすべてのポリシーが sidecar で変更なしに機能するという意味でも、15008 を許可すれば最小権限の Ambient ポリシーが完成するという意味でもありません。送信元セレクター、waypoint の経路、DNS／コントロールプレーンへの egress、CNI の実装が重要です。NetworkPolicy からはトンネルポートが見えるため、その内側の通信には適切な ID／ポートポリシーを使用してください。

著者によると、適用を有効にした後に Pod を再作成したところ、ネガティブコントロールが有効になりました。これは報告されたセットアップでの観測であり、現在のあらゆるエージェントで CNI ADD 時にしかアタッチできないことや、ポリシーが普遍的に既存 Pod へ遡及適用されないことを証明するものではありません。測定前に、調整処理と実際の適用を検証してください。現在の AWS ドキュメントでは、ポリシー構成前は通信を許可する標準起動モードと、必要な依存先への明示的な許可が必要な strict 起動モードが区別されています。

現在の AWS ドキュメントでは、Deployment、StatefulSet、DaemonSet、Job など、コントローラーが管理する Pod がサポートされています。単独の Pod には追加の制約があります。Cilium は、標準 NetworkPolicy と独自のポリシー CRD を別途サポートしています。異なる実装での結果から、どちらかの挙動を推測してはいけません。

## 3. レイテンシ: テスト結果（T5）

報告では、同じ Graviton クラスター上で、要求 QPS 200、60 秒間、接続数 16 の定常状態 Fortio テストを行い、各ケースで成功した要求が 12,000 件だったと説明しています。

| ケース | P50 | P75 | P90 | P99 | P99.9 |
|---|---|---|---|---|---|
| no-mesh（ベースライン） | 0.82ms | 1.33ms | 1.73ms | 1.97ms | 2.00ms |
| sidecar | 2.11ms | 2.60ms | 2.89ms | 3.91ms | 8.00ms |
| ambient-L4（waypoint なし） | 0.86ms | 1.34ms | 1.74ms | 1.98ms | 2.93ms |
| ambient-L7（waypoint あり） | 2.68ms | 3.06ms | 3.63ms | 3.98ms | 7.67ms |


報告された P50 の差は、sidecar が 1.29 ms、Ambient L4 が 0.04 ms、Ambient L7 が 1.86 ms です。これらの差し引き計算は正しいものです。小さな差を無視できると判断したり、取引／SLO の予算に適用したりする前に、複数回実行時のばらつき、リソース／配置の詳細、実際の結果 JSON が必要です。

付録では、実行時間を指定する Fortio コマンドを使用しています。要求 QPS × 実行時間は名目上の負荷であり、呼び出し回数を正確に保証するものではありません。各実行の DurationHistogram.Count／RetCodes を使ってください。再実行して実験結果を保持することなく、過去のバージョン表記を更新してはいけません。


## 4. ゼロダウンタイムロールアウト: 503 テスト結果（主要な所見）

### 背景

Pod の終了、エンドポイントの伝播、アプリケーション／プロキシのドレイン、接続プール、タイムアウトは、いずれもロールアウト時の失敗に影響し得ます。宛先 IP の再利用競合と ztunnel の通知欠如が原因だという元の説明は**仮説**であり、示された件数によって原因が立証されたわけではありません。結果を単一の仕組みに帰属させる前に、プロキシのレスポンスフラグ、実際のアップストリームホスト、エンドポイント／Pod UID の時系列、接続の証拠で確認してください。

この報告では、Echo のレプリカ 6 個と各メッシュ namespace 内の Fortio クライアントを使い、要求 100 QPS、600 秒の設定で、対象 Deployment を繰り返し再起動しました。アプリケーションマニフェストは一致させる意図でしたが、注入された／共有されたプロキシのリソースと、実際のロールアウト時の負荷はモードごとに異なっていました。

### 結果

| モード | ロールアウトサイクル | リクエスト数 | 503 件数 | 503 率 | 非 HTTP 結果（-1） | 使用ソケット数 |
|---|---|---|---|---|---|---|
| sidecar | 42 | 60,000 | 324 | **0.5%** | 2（0.0%） | 350 |
| ambient-L4（waypoint なし） | 64 | 60,000 | **0** | **0%** | 195（0.3%） | 1,652 |
| ambient-L7（waypoint あり） | 65 | 59,913 | 1,528 | **2.6%** | 84（0.1%） | 2,486 |


元の記事では、次の注釈付き要約も提示されました。これは注釈を修正したもので、機械可読な完全な成果物ではありません。

<details>
<summary>記録された件数（解釈上の注釈を修正済み）</summary>

```text
[sidecar]      42 rollouts, Sockets used: 350 (client concurrency: 16)
  Code 200 : 59674 (99.5 %)
  Code 503 : 324 (0.5 %)
  Code  -1 : 2   (0.0 %)

[ambient-L4]   64 rollouts, Sockets used: 1652
  Code 200 : 59805 (99.7 %)
  Code  -1 : 195 (0.3 %)   <- no HTTP response recorded; not a 503

[ambient-L7]   65 rollouts, Sockets used: 2486
  Code 200 : 58301 (97.3 %)
  Code 503 : 1528 (2.6 %)
  Code  -1 : 84  (0.1 %)
  (59,913 counted calls; nominal offered calls: 60,000; avg latency 50.4ms vs. ~2-3ms for the other two modes)

```

</details>

以下の制約を踏まえて値を解釈してください。

1. 計数された呼び出しに対する HTTP 503 の割合は 324/60,000 =0.54%、および 1,528/59,913 ≈2.55% で、比率は約 4.72 です。元の丸め表示である 0.5%／2.6% と「約 5 倍」はこのサンプルを表すものであり、製品固有の倍率ではありません。
2. Ambient L4 では非 HTTP 失敗が 195 件あったため、HTTP 503 が 0 件でも失敗が 0 件という意味にはなりません。Fortio の -1 は非 HTTP の結果を示します。具体的な reset／EOF／timeout の原因を知るには、基礎となるエラーが必要です。
3. 名目上の 60,000 件との差が 87 件あるからといって、開始された要求 87 件が未完了だったとは言えません。時間指定モードの実行では、呼び出し件数が少なくなることがあります。不足した要求の状態を作り上げず、報告された 59,913 件と平均 50.4 ms を保持してください。
4. Fortio の SocketCount はクライアントソケットを表します。waypoint のアップストリームプールを直接測定した値ではありません。持続的な再利用のもとでソケット数 16 なら、構成されたクライアント並列度と一致しますが、すべてのアップストリーム接続が健全だったことの証明にはなりません。
5. 完了したロールアウトのベースライン件数は 42／64／65 でした。件数が最も多かったのは L4 ではなく Ambient L7 です。ロールアウト時の負荷が均等でないことと、リソース／時系列の成果物がないことにより、因果関係の比較には限界があります。

### 追試: グレースフルシャットダウンの強化後

元の報告では、すべてのモードに preStop の 10 秒スリープと、Pod の 40 秒終了猶予期間を適用しました。sidecar にはさらに EXIT_ON_ZERO_ACTIVE_CONNECTIONS=true と terminationDrainDuration 30s を設定しました。

| モード | ロールアウトサイクル | Code 200 | Code 503 | Code -1 | 使用ソケット数 | 平均レイテンシ |
|---|---|---|---|---|---|---|
| sidecar（強化後） | 42 | 60,000（100%） | **0** | **0** | 16 | 2.630ms |
| ambient-L4（強化後） | 38 | 60,000（100%） | **0** | **0** | 395 | 1.189ms |
| ambient-L7（強化後） | 45 | 59,352（98.9%） | 648（1.1%） | **0** | 678 | 3.843ms |


| モード | ベースラインのエラー率 | 強化後のエラー率 | 変化 |
|---|---|---|---|
| sidecar | 503 0.5% + TCP 0% | 503 0% + TCP 0% | **このサンプルでは観測された 503 が 0 件** |
| ambient-L4 | 503 0% + TCP 0.3% | 503 0% + TCP 0% | **このサンプルでは観測された非 HTTP エラーが 0 件** |
| ambient-L7 | 503 2.6% + TCP 0.1% | 503 1.1% + TCP 0% | 503 率は半分以上減少 |


これらは、記載されたサンプルでの観測値です。sidecar では**2 つの要因**を変更したため、結果を preStop だけに帰属させることはできません。強化後のロールアウト件数 42／38／45 も異なります。ワークロードのシャットダウン調整によって報告された結果は改善しましたが、残った waypoint エラーの原因が共通であることや、他のどちらかのモードで常にエラーが 0 件になることを証明するものではありません。

猶予期間には preStop とコンテナの終了が含まれます。10 秒のスリープは時間を確保するものであり、すべてのエンドポイント更新が伝播したと確認するものではありません。リリース済みの 1.30.2 のコードでは、EXIT_ON_ZERO_ACTIVE_CONNECTIONS は設定された最小ドレイン期間をまず待ち、その後、ダウンストリームリスナーの接続統計を 1 秒ごとにポーリングします。この分岐では通常の terminationDrainDuration タイマーは使われません。Kubernetes の終了制限と観測エラーは依然として重要です。即時終了、または無条件の 30 秒以内の終了として説明してはいけません。

### 緩和策としての再試行のリスク: テスト結果（T2）

元の報告では、レプリカ 6 個の注文サービス、collector、クライアントを使い、20 リクエスト／秒の設定、300 秒の実行、1 回の試行あたり 2 秒のタイムアウトを 3 回再試行する VirtualService ポリシーを記載していました。以下の値は**報告値として保持しており、独立に再現したものではありません**。

| モード | ロールアウトサイクル | 送信リクエスト数 | 報告されたクライアント可視の失敗 | 報告された重複レコード |
|---|---|---|---|---|
| sidecar（VirtualService 再試行） | 11 | 9,135 | 15（0.16%） | **0** |
| ambient-L7（waypoint 再試行） | 12 | 7,229 | 21（0.29%） | **0** |


元の付録では、以下の解釈を裏付けられません。

- 単一の逐次クライアントは無期限に動作し、統計を一度も出力せず、成功した場合だけ sent を増やしていました。反復回数の上限が毎秒 20 回なら、300 秒間の実行で 9,135 回または 7,229 回の反復が行われたとは説明できません。さらにサーバー側の 0.1 秒の遅延により、達成可能なレートは一段と制限されます。
- クライアントの 3 秒タイムアウトは、元の試行とそれに続く 2 秒の再試行 3 回が完了する前に切れる可能性があります。最終的な失敗は、すべての再試行を使い切ったことを示すものではありません。
- 注文サーバーが 201 を返す一方で、collector のレコードエラーは無視されていました。カウンターのリセットは実行中のクライアントと重複しており、コピーされた Ambient マニフェストは sidecar namespace のサービスを参照したままでした。
- X-Request-Id はプロキシ／トレース用 ID であり、変更されない業務コマンド ID とは限りません。不完全な観測で重複レコードが 0 件でも、業務処理が繰り返し実行されなかった証拠にはなりません。
- 最終的な失敗率が低くても、再試行が行われたことの証明にはなりません。有効なルート、再試行カウンター、実際の配送数は報告に含まれていません。

改訂版の付録では、ドライバーに上限を設けて観測可能にし、別個の業務 ID を使用し、observer の失敗を不明／エラーの結果として扱います。過去の数値の出所に関する問題を解消するものではありません。インメモリ collector は、永続的なトランザクション台帳でも冪等性の実装でもありません。

### 再試行によって隠れる失敗と、再試行前の失敗を分ける

mTLS のデータプレーン選択と HTTP 再試行ポリシーは、独立した判断事項です。sidecar Envoy と waypoint Envoy は L7 で HTTP リクエストを再試行できます。ztunnel は [L4 プロキシ](https://istio.io/latest/docs/ambient/architecture/data-plane/)であり、HTTP 503 を解釈したり HTTP リクエストを再送したりすることはできません。

公平なベースラインを得るため、POST／PUT／PATCH／DELETE などの書き込みルートでは attempts:0 を明示し、以下を個別に測定してください。

- 再試行前の HTTP エラーと非 HTTP 失敗。
- 実際に関係するプロキシ／クラスターの Envoy upstream_rq_retry と upstream_rq_retry_success カウンター。
- 最初のリクエストも含む、アップストリームへの配送数／observer の記録数。
- 最終的なクライアントの成功／失敗と、クライアント側の完全な計数。
- 繰り返し使われる安定した業務コマンド ID、observer の失敗、observer の再起動。

| データプレーン | mTLS／暗号化の意味 | L7 再試行の場所 | 推奨用途 |
|---|---|---|---|
| Istio sidecar | ワークロード SPIFFE 証明書による mTLS | Pod ごとの Envoy | 非冪等な重要経路の保守的なベースライン |
| Istio ambient L4 | ztunnel 間の HBONE ワークロード mTLS | なし | Istio mTLS と L4 ポリシーのみ必要な場合の第一候補 |
| Istio ambient L7 | HBONE と waypoint Envoy | 共有 waypoint | HTTP ルーティングまたは L7 ポリシーを必要とするサービスにのみ追加 |
| Cilium out-of-band + WireGuard/IPsec | ID の相互認証と、WireGuard/IPsec などの転送暗号化を別々に選択 | L3／L4 暗号化層にはなし | ID ポリシーとネットワーク暗号化が必要な、既存の Cilium データプレーン |


Cilium の項目は、同製品の L3／L4 認証／暗号化層に関するものです。Cilium にオプションの L7 プロキシ機能がないという意味ではありません。ここではそのパフォーマンスやロールアウト時の挙動を測定していません。

Cilium 1.20.1 には、別個の [ztunnel 透過暗号化ベータ版](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst)もあり、`encryption.type: ztunnel` で選択します。namespace の登録を使う TCP ワークロード mTLS を提供し、両端のエンドポイントを登録する必要があります。ClusterMesh とホストネットワークを使用する Pod は対象外です。また、リリース済みのガイドでは、HBONE ポート 15008 を対象とする場合を除き、通常の L4 ポリシーはこの経路で機能しないと警告しています。これは独自の CA／ブートストラップ要件を持つ、別個のデプロイ選択肢です。

ztunnel ベータ版は、この章で報告された測定には含まれていません。

> **運用上のルール:** 要件が mTLS だけなら、まず Ambient L4 を検証し、L7 ポリシーまたは東西 HTTP ルーティングが必要なサービスにのみ waypoint を追加します。書き込みの再試行を無効にして測定した Ambient の合計エラー数がワークロードのエラー予算を超える場合は、重要な非冪等経路のベースラインとして sidecar を維持してください。アプリケーションの再試行と冪等性も、引き続き独立して制御する必要があります。

### テストの分離に関する注記

元の著者は、共有クラスター上で干渉／リソース消失があったことと、専用クラスターを最初に試した際、別のワークステーションで current-context が変わったことを報告しています。フォレンジック用アーカイブは添付されていないため、これらの報告から削除の原因を特定したり、Istio の欠陥を立証したりすることはできません。

重要なのは、分離を明示することです。管理されたテストクラスター、専用 kubeconfig／context／server の確認、リソース全体の一覧、成果物の保持が必要です。以前の付録では、説明文に記載された context ガードが省略されていました。改訂後の手順では、それらを明示しています。namespace だけでは、CPU／ネットワークやコントロールプレーン条件が独立している保証にはなりません。

## 5. 推奨: 階層化したアプローチ

ワークロード階層は計画上のラベルであり、安全性の保証ではありません。

| ワークロードの要件 | 候補 | 必要な検証 |
|---|---|---|
| mTLS と L4 ポリシーのみ | まず Ambient L4。適切な場合は実績のある sidecar ベースラインも維持 | 実際の ID、NetworkPolicy／内部ポートの適用、合計失敗数、レイテンシ |
| HTTP ルーティングまたは L7 認可 | 適切な waypoint、呼び出し元側 sidecar、またはゲートウェイ | ポリシーの正しいアタッチ、有効な構成、ワークロードのエラー予算 |
| 重要な非冪等コマンド | 明示的な書き込み再試行ポリシーとサーバー側の正確性制御を備えた、選択済みの任意のデータプレーン | 安定した業務 ID、永続的な冪等性／トランザクション、応答消失と復旧のテスト |
| 読み取り API、通知、バッチ | 実際のセマンティクスと必要な機能に基づいて選択 | 通知／バッチにも副作用があり得る。再試行に安全な読み取りであっても負荷を増幅する可能性がある |

3 つのメッシュ namespace を共存させたという報告は参考になりますが、あらゆる混在デプロイ、ワークロード、ポリシーの組み合わせが安全であることを証明するものではありません。

### L4 のみの場合の制約: カナリアデプロイは引き続き可能か

ztunnel は、HTTP リクエストごとのヘッダー／パスルーティング、ミラーリング、HTTP 再試行を提供しません。**Istio が管理する** ingress gateway なら、Ambient バックエンドへ転送する前に L7 ルーティングを決定できます。Gateway API 自体は API であり、Envoy Deployment とは限りません。挙動は GatewayClass／コントローラーによって異なります。

Istio VirtualService は DestinationRule のサブセットを選択できます。標準の HTTPRoute backendRefs は通常 Service を選択します。これらを同一のサブセット API として説明してはいけません。

東西間の HTTP リクエストルーティングでは、実際の呼び出し元／ゲートウェイ／waypoint 経路上で L7 の判断を行う必要があります。宛先 B に sidecar を 1 つだけ追加しても、Ambient L4 の呼び出し元が outbound HTTP ポリシーによって B-v 1／B-v 2 を選択するようにはなりません。B の waypoint、適切な呼び出し元側プロキシ、または別途設計した L7 ホップを使用してください。L4 の接続単位の分散やレプリカベースのロールアウト戦略は、リクエスト単位の HTTP 分割とは異なります。

実際に必要な機能、CNI／ポリシーの挙動、書き込みの再試行、ワークロード固有の測定結果を確認してください。以下のラボ例では新しい証拠を収集しますが、元の報告に欠けていた事実を遡って立証することはできません。


## 付録: これらのテストを再現する

これは、管理された追試のための改訂手順であり、元の結果をコピー＆ペーストで保証するものではありません。ローカルでの確認では、構文、構成生成、Python observer／クライアントの挙動を扱います。クラスターでのスケジューリング、メッシュポリシーのアタッチ、CNI の適用、測定の完全性については、実際のラボで引き続き検証が必要です。

### A. クラスターのプロビジョニング（eksctl）

以下は、元の報告に記載された**アーカイブ済み入力**です。ノード／ネットワークの選択を説明するものであり、この監査では実行していません。

<details>
<summary>記録済み eksctl-cluster.yaml</summary>

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: mesh-isolated-test
  region: ap-northeast-2
  version: '1.36'
  tags:
    purpose: istio-sidecar-vs-ambient-retest
    ephemeral: 'true'
availabilityZones:
- ap-northeast-2a
- ap-northeast-2c
vpc:
  nat:
    gateway: Disable
managedNodeGroups:
- name: mesh-test-ng-arm64
  instanceType: m7g.xlarge
  amiFamily: AmazonLinux2023
  desiredCapacity: 3
  minSize: 3
  maxSize: 3
  volumeSize: 40
  privateNetworking: false
  labels:
    role: istio-mesh-test
  tags:
    ephemeral: 'true'
addons:
- name: vpc-cni
- name: coredns
- name: kube-proxy
- name: eks-pod-identity-agent
```

</details>

Kubernetes のマイナーバージョン、固定されていないアドオン、現在の AMI の選択では、元のコントロールプレーンの正確なパッチ、ノードイメージ、エージェントのバージョンは再現できません。パブリックサブネット／NAT なしのテスト構成は、本番環境向けの推奨ではありません。プライベートエンドポイント、IPv 6、NAT ベースの egress のどれを使うかは、実際のネットワーク要件によります。

新しい作業には承認済みの分離されたテストクラスターを使用し、その ARN／API エンドポイント、ノード／AMI／カーネルのバージョン、CNI／エージェントの構成、リソース一覧を記録してください。別のクラスターで、以前休止状態だったポリシーを有効にしたり、共有 CRD を置き換えたりしないでください。

### B. Istio のインストール（Gateway API CRD + ambient プロファイル）

使用するクラスターの記録に基づいて、以下の入力を設定してください。ヘルパーは kubeconfig／context を明示的に選択し、API サーバーとの対応関係を再確認します。

```bash
set -euo pipefail
: "${TEST_KUBECONFIG:?Set the dedicated kubeconfig file}"
: "${TEST_CONTEXT:?Set its explicit test context}"
: "${ISTIOCTL_BIN:?Set the path to the intended Istio 1.30.2 CLI}"
: "${EXPECTED_API_SERVER:?Set the approved API-server URL}"
: "${NS:?Select the test namespace}"
: "${RUN_DIR:?Set a new artifact directory for this run}"
case "$NS" in
  mesh-test-base|mesh-test-sidecar|mesh-test-ambient-l4|mesh-test-ambient-l7) ;;
  *) echo "Unexpected test namespace" >&2; exit 1 ;;
esac
check_mesh_context() {
  local actual
  actual=$(kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
    config view --minify -o jsonpath='{.clusters[0].cluster.server}') || return 1
  if [ "$actual" != "$EXPECTED_API_SERVER" ]; then
    echo "API-server mismatch; stopping" >&2
    return 1
  fi
}
kmesh() {
  check_mesh_context &&
    kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
imesh() {
  check_mesh_context &&
    "$ISTIOCTL_BIN" --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
check_mesh_context
mkdir -p "$RUN_DIR"
```

これにより、共有された current-context の値に依存することは避けられますが、並行するすべてのクラスター変更や認証情報の変更を防げるわけではありません。専用ファイルを適切に管理し、確認済みのクラスター ID を保持してください。

報告されたバージョンは Istio 1.30.2 でした。元の付録にあった Gateway API 1.1.0 との互換性に関する記述は、インストール済みバンドルのアーカイブによる裏付けがありません。リリース済みの 1.30.2 の依存関係／適合性確認では 1.5.1 を使用しています。改訂版の Gateway／HTTPRoute のケースでは、他のインストール済みコントローラーを確認したうえで、対応する標準バンドルを使用してください。最新のカタログ項目を互換性の証拠として扱ってはいけません。

```bash
# Only for a new dedicated lab needing this compatible bundle.
kmesh apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
imesh manifest generate -f ambient-overlay.yaml > "$RUN_DIR/istio-rendered.yaml"
# Review the render, existing ownership and installed version before installation.
imesh install -f ambient-overlay.yaml
```

L4 Ambient のみなら waypoint リソースは必要ありません。この実験には L7 ケースが含まれるため、waypoint を作成する前に互換性のある Gateway API リソースが必要です。想定された Istio CLI／バージョンと、サポートされるアップグレード経路を使用してください。過去のテストを、説明なく新しいリリースに更新してはいけません。

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  profile: ambient
  values:
    cni:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
    ztunnel:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
  components:
    pilot:
      k8s:
        affinity:
          nodeAffinity:
            requiredDuringSchedulingIgnoredDuringExecution:
              nodeSelectorTerms:
              - matchExpressions:
                - key: kubernetes.io/arch
                  operator: In
                  values:
                  - arm64
```

このオーバーレイの CNI、ztunnel、Istiod の arm 64 アフィニティは、ネイティブの 1.30.2 オフラインレンダリングで確認しました。レンダリングはデプロイテストではありません。

### C. namespace とワークロードのマニフェスト

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-base
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-sidecar
  labels:
    istio-injection: enabled
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l4
  labels:
    istio.io/dataplane-mode: ambient
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l7
  labels:
    istio.io/dataplane-mode: ambient
```

以下のアプリケーションテンプレートは、1 つのケース向けです。すべての metadata.namespace を選択したケースに合わせて変更し、明示的に `-n "$NS"` を指定して適用し、不一致があれば失敗するようにしてください。アプリケーション設定は同等に保ちますが、異なる注入／共有プロキシの構成も記録してください。

<details>
<summary>改訂版 Echo／Fortio ワークロードテンプレート</summary>

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
  labels:
    app: echo
spec:
  replicas: 6
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: echo
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        args:
        - server
        - -http-port
        - '8080'
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /fortio/
            port: 8080
          initialDelaySeconds: 2
          periodSeconds: 3
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  selector:
    app: echo
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fortio-client
  namespace: mesh-test-sidecar
  labels:
    app: fortio-client
spec:
  replicas: 1
  selector:
    matchLabels:
      app: fortio-client
  template:
    metadata:
      labels:
        app: fortio-client
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: fortio-client
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        command:
        - /usr/bin/fortio
        args:
        - server
        - -http-port
        - '8081'
        - -redirect-port
        - disabled
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
```

</details>

新しい例では、報告された Fortio バージョンをこのレビューで確認したレジストリダイジェストに固定し、HTTP ポートを明示しています。元の報告では、イメージダイジェストも、プロトコル設定のすべてもアーカイブされていませんでした。これらの改訂は、過去の実行で同一のバイト列が使われた証拠ではありません。Fortio イメージは scratch ベースです。内部に sh／curl／cat などのユーティリティがあると仮定せず、同梱のバイナリを使ってください。

### D. mTLS: PeerAuthentication（§1）

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-sidecar
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l4
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l7
spec:
  mtls:
    mode: STRICT
```

L7 namespace では以下を実行します。

```bash
imesh waypoint apply -n mesh-test-ambient-l7 --enroll-namespace --wait
kmesh -n mesh-test-ambient-l7 get gateways.gateway.networking.k8s.io -o yaml
```

負荷をかける前に、実際の Pod 注入／登録、証明書、Service 通信経路を確認してください。Pod-IP への平文接続拒否を直接テストすることで確認できるのは L4 の適用です。あらゆる呼び出しが waypoint や L7 ポリシーを通ることの証明にはなりません。

### E. NetworkPolicy（§2）

NetworkPolicy のオプトイン設定を、**レビュー済みの既存の**アドオン構成に、その所有元を通じてマージしてください。

```json
{"enableNetworkPolicy":"true"}
```

実際の CNI／エージェントのバージョンと、standard／strict の起動モードを記録してください。1 項目だけの更新で、他のアドオン設定を OVERWRITE を使ってむやみに置き換えてはいけません。生成されたポリシーエンドポイントと、調整後のネガティブコントロール通信を確認してください。インストール済み環境で必要なら、対象のテスト Pod を再作成してください。過去に観測された挙動は、遡及適用が普遍的に行われないという規則ではありません。

```bash
kmesh -n "$NS" get policyendpoints.networking.k8s.aws
```

テスト 1 とテスト 2 は、同じ選択済みワークロード／ポリシー名に対する連続した代替案です。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
```

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 15008
```

選択したケースの namespace で、それぞれを適用してください。これらは送信元を制限しないポートルールであり、到達性の実験であって、テナント分離を完全に実現するものではありません。他の選択済みポリシーも組み合わせて適用されます。許可したトンネルポートを 1 つ設定すれば、元のポリシー境界がすべて保たれると仮定せず、DNS、コントロールプレーン、送信元、内部ポート／ID の実際の要件をテストしてください。


### F. ロールアウト + 503 テスト（T1、§4）

ケースごとに、ワークロードが準備完了した状態から開始し、新しい成果物ディレクトリを使用してください。以下の上限付きループは、Fortio の実際の結果と合わせてロールアウト区間を記録します。その開始時刻は負荷生成側とのアトミックな同期点ではありません。負荷が止まった後に完了するロールアウトも含め、時刻情報で重複していた負荷区間を特定してください。

```bash
# Run after loading the context helpers above. Requires GNU timeout.
DUR=600
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
kmesh -n "$NS" rollout status deployment/fortio-client --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
STOP_FILE="$RUN_DIR/stop-rollouts"
test ! -e "$STOP_FILE"
trap 'touch "$STOP_FILE"' EXIT INT TERM
(
  begin=$(date +%s)
  while [ $(( $(date +%s) - begin )) -lt "$DUR" ] && [ ! -e "$STOP_FILE" ]; do
    cycle_start=$(date +%s)
    kmesh --request-timeout=15s -n "$NS" rollout restart deployment/echo || exit 1
    kmesh --request-timeout=75s -n "$NS" rollout status deployment/echo \
      --timeout=60s || exit 1
    printf '%s,%s\n' "$cycle_start" "$(date +%s)" >> "$RUN_DIR/rollout-times.csv"
  done
) >"$RUN_DIR/rollouts.log" 2>&1 &
ROLLOUT_PID=$!

check_mesh_context
load_status=0
timeout --signal=TERM --kill-after=5s "$((DUR+30))s" \
  kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
  -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 100 -t "${DUR}s" -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio.json" 2>"$RUN_DIR/load.log" || load_status=$?
touch "$STOP_FILE"
rollout_status=0
wait "$ROLLOUT_PID" || rollout_status=$?
trap - EXIT INT TERM
if [ "$load_status" -ne 0 ] || [ "$rollout_status" -ne 0 ]; then
  echo "Invalid run: inspect load/rollout logs" >&2
  exit 1
fi
jq -e '.DurationHistogram.Count > 0 and (.RetCodes | type == "object")' \
  "$RUN_DIR/fortio.json" >/dev/null
```

結果 JSON、両方の標準エラー出力ログ、ロールアウト区間、Pod／エンドポイントの時系列、プロキシ構成を保持してください。タイムアウトやロールアウト失敗があれば、実行は不完全です。部分出力を正常なサンプルとして黙って扱ってはいけません。`SocketCount` が測るのは Fortio のクライアント側ソケットです。

追試では、以下の該当する断片を既存の Echo Deployment にマージしてください。これらは**strategic-merge 用の断片**であり、単独で使える Deployment マニフェストではありません。1 つ目は共通のアプリケーション変更、2 つ目は sidecar プロキシのシャットダウン設定も変更します。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  template:
    metadata:
      annotations:
        proxy.istio.io/config: |
          terminationDrainDuration: 30s
          proxyMetadata:
            EXIT_ON_ZERO_ACTIVE_CONNECTIONS: "true"
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
```

新しい実行ディレクトリで実験を繰り返し、変更した要因を明記してください。報告された Kubernetes バージョンでは kubelet の sleep ライフサイクルフックを利用できます。古いクラスターでは別途、機能サポートを確認してください。Pod の猶予期間には preStop が含まれます。スリープによってエンドポイント収束が確認されるわけではなく、プロキシの exit-on-zero 経路も、固定された 30 秒以内の最大ドレイン時間を保証するものではありません。

### G. レイテンシテスト（T5、§3）

ロールアウトループを実行せず、安定したワークロードを使用してください。

```bash
# No rollout loop for this steady-state case.
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
kmesh -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 200 -t 60s -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio-latency.json" 2>"$RUN_DIR/latency.log"
jq '{Version, RequestedQPS, ActualQPS, ActualDuration,
     count: .DurationHistogram.Count, RetCodes, SocketCount}' \
  "$RUN_DIR/fortio-latency.json"
```

実際の件数、達成 QPS、エラーコード、必要なすべてのパーセンタイル、実行ごとのばらつきを報告してください。60 秒間で要求 QPS 200 は負荷設定であり、成功した呼び出しが正確に 12,000 件だった証明ではありません。

### H. 重複実行の観測（T2、§4）

以下の改訂版の簡易ハーネスでは、元の無制限クライアントと、記録しない observer の失敗を置き換えています。各論理クライアントコマンドについて、安定した `Idempotency-Key` を記録します。業務 ID に Envoy のトレースヘッダーは使いません。コマンドの重複排除や、永続的な業務トランザクションの実装は**意図的に行いません**。

ConfigMap を t 2-configmap.yaml として保存してください。

<details>
<summary>上限付きクライアント、注文サーバー、インメモリ observer</summary>

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: t2-scripts
  namespace: mesh-test-sidecar
data:
  order_server.py: |
    import http.server
    import os
    import time
    import urllib.error
    import urllib.request

    COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "http://collector:9090/record")


    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/order":
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            command_id = self.headers.get("Idempotency-Key", "").strip()
            if not command_id:
                self.send_response(400)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            time.sleep(0.1)  # Processing delay before the observer record, not a post-commit delay.
            try:
                request = urllib.request.Request(
                    COLLECTOR_URL, data=command_id.encode(), method="POST"
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    response.read()
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                # The record may have committed before an ambiguous transport failure.
                print(f"observer outcome unknown for {command_id}: {error}", flush=True)
                self.send_response(503)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(201)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, fmt, *args):
            pass


    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 8080), Handler).serve_forever()
  collector.py: |
    import http.server, json, threading

    lock = threading.Lock()
    counts = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/record":
                self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
            length = int(self.headers.get("Content-Length", 0))
            rid = self.rfile.read(length).decode().strip()
            with lock:
                counts[rid] = counts.get(rid, 0) + 1
            self.send_response(200); self.send_header("Content-Length","0"); self.end_headers()

        def do_GET(self):
            with lock:
                total = len(counts)
                deliveries = sum(counts.values())
                dupes = {k: v for k, v in counts.items() if v > 1}
            if self.path == "/dupes":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes), "dupes": dupes}).encode()
            elif self.path == "/stats":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes)}).encode()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 9090), Handler).serve_forever()
  client.py: |
    import json
    import math
    import os
    import time
    import urllib.error
    import urllib.request
    import uuid


    def run():
        target = os.environ.get("TARGET_URL", "http://order:8080/order")
        rps = float(os.environ.get("RPS", "20"))
        duration = float(os.environ.get("DURATION_SECONDS", "300"))
        timeout = float(os.environ.get("TIMEOUT_SECONDS", "12"))
        if not all(math.isfinite(value) and value > 0 for value in (rps, duration, timeout)):
            raise ValueError("RPS, DURATION_SECONDS and TIMEOUT_SECONDS must be finite and positive")
        interval = 1.0 / rps
        attempted = succeeded = failed = 0
        start = time.monotonic()
        deadline = start + duration
        while time.monotonic() < deadline:
            tick = time.monotonic()
            command_id = str(uuid.uuid4())
            attempted += 1
            request = urllib.request.Request(
                target, data=b"{}", method="POST", headers={"Idempotency-Key": command_id}
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    response.read()
                    if 200 <= response.status < 300:
                        succeeded += 1
                    else:
                        failed += 1
            except urllib.error.HTTPError as error:
                error.close()
                failed += 1
            except (urllib.error.URLError, TimeoutError, OSError):
                failed += 1
            pause = min(interval - (time.monotonic() - tick), deadline - time.monotonic())
            if pause > 0:
                time.sleep(pause)
        elapsed = time.monotonic() - start
        return {
            "attempted": attempted,
            "succeeded": succeeded,
            "failed": failed,
            "requested_rps_cap": rps,
            "elapsed_seconds": elapsed,
            "achieved_rps": attempted / elapsed if elapsed else 0,
        }


    if __name__ == "__main__":
        print(json.dumps(run()), flush=True)
```

</details>

注文サーバーの 0.1 秒の遅延は、記録前に発生するため、コミット後の応答消失をテストするものではありません。collector の timeout／エラーでは 503 を返し、結果は不明のままです。応答が失われる前に observer が記録している可能性があります。この簡易モデルにおけるクライアントの成功は、observer の応答確認を意味するだけで、実際の業務処理が exactly-once で実行された証拠ではありません。

最初の 4 つのリソースを t 2-servers.yaml として、最後の Job を order-client-job.yaml として保存してください。ケースごとに、それ以前のクライアントを実行していない新しい collector を使い、すべての metadata.namespace を統一して変更してください。短縮 Service 名を使うことで、選択された namespace 内の呼び出しを維持します。

<details>
<summary>Collector／注文の Deployment、Service、上限付きクライアント Job</summary>

```yaml
apiVersion: v1
kind: Service
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  selector:
    app: collector
  ports:
  - port: 9090
    targetPort: 9090
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  replicas: 1
  selector:
    matchLabels:
      app: collector
  template:
    metadata:
      labels:
        app: collector
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: collector
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/collector.py
        ports:
        - containerPort: 9090
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 9090
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: v1
kind: Service
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  selector:
    app: order
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order
  template:
    metadata:
      labels:
        app: order
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: order
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/order_server.py
        env:
        - name: COLLECTOR_URL
          value: http://collector:9090/record
        ports:
        - containerPort: 8080
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 8080
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: batch/v1
kind: Job
metadata:
  generateName: order-client-
  namespace: mesh-test-sidecar
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 360
  template:
    metadata:
      labels:
        app: order-client
      annotations:
        sidecar.istio.io/nativeSidecar: 'true'
    spec:
      restartPolicy: Never
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
      containers:
      - name: order-client
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/client.py
        env:
        - name: TARGET_URL
          value: http://order:8080/order
        - name: RPS
          value: '20'
        - name: DURATION_SECONDS
          value: '300'
        - name: TIMEOUT_SECONDS
          value: '12'
        volumeMounts:
        - name: scripts
          mountPath: /scripts
          readOnly: true
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
```

</details>

Job には自動再試行がなく、選択した sidecar 注入によって Job の完了が妨げられないよう、native-sidecar アノテーションを使っています。このアノテーションは Ambient Pod を登録するものではなく、それ自体で sidecar 注入を有効にするものでもありません。実際の Job Pod と namespace 登録を確認してください。改訂版テンプレートには TCP readiness チェックが追加され、Python イメージはレビュー中に確認したレジストリダイジェストに固定されています。元の報告ではそのダイジェストはアーカイブされていません。このレビューでは、ホストの Python 3.9 標準ライブラリを使ってローカルの Python の挙動をテストしましたが、Python 3.12 コンテナを実行したり、これらのリソースをデプロイしたりしていません。

クライアントは**逐次実行**です。RPS 20 は新規試行の上限であり、一定のオープンループ 20 QPS を保証するものではありません。サービス側の 0.1 秒の遅延と失敗により、達成スループットは低下します。DURATION_SECONDS は新しいリクエストの開始を制限します。最後のリクエストによって、実際の経過時間がそのタイムアウト分だけ延びる可能性があります。最終 JSON には attempted／succeeded／failed と achieved_rps が含まれ、attempted = succeeded + failed となります。

まず、注文コマンド**と observer の書き込み**の両方に対し、明示的に再試行しないルートを order-no-retry.yaml に保存して使います。

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 0
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: collector-observer-no-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - collector
  http:
  - name: observer-record
    match:
    - method:
        exact: POST
      uri:
        exact: /record
    route:
    - destination:
        host: collector
        port:
          number: 9090
    timeout: 10s
    retries:
      attempts: 0
```

意図的に危険な**分離された再試行実験のみ**を行う場合は、注文ポリシーを以下の order-retry-experiment.yaml に置き換えてください。collector の再試行なしポリシーは維持してください。この実験は、繰り返し配送される可能性を明らかにするためのものであり、本番の書き込みを再試行する推奨ではありません。

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 3
      perTryTimeout: 2s
      retryOn: 503,reset,connect-failure
```

再試行 3 回では、最大 4 回試行できます。1 回の試行あたり 2 秒という設定と、ルートの 10 秒タイムアウトは接続／セットアップ時間と相互に影響します。クライアントの 12 秒タイムアウトは観測時間をより長く確保しますが、すべての試行が実行された証拠にはなりません。実際のプロキシ構成と再試行カウンターを記録してください。

報告対象の Istio 1.30 系列では、Ambient と VirtualService の併用は Alpha であり、Gateway API のトラフィック構成との混在はサポートされていません。この実験に競合する HTTPRoute をインストールしないでください。実際のクライアント sidecar または宛先 waypoint 上で有効なルートを確認してください。Ambient L4 のみでは、この HTTP 再試行ポリシーを適用できません。

```bash
# A fresh collector and no earlier client must be running for this case.
# Replace metadata.namespace in every input with NS; explicit -n catches mismatches.
kmesh -n "$NS" apply -f t2-configmap.yaml -f t2-servers.yaml -f order-no-retry.yaml
kmesh -n "$NS" rollout status deployment/collector --timeout=120s
kmesh -n "$NS" rollout status deployment/order --timeout=120s
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-before.json"

# For the deliberate retry experiment only, replace the no-retry policy with
# order-retry-experiment.yaml and verify the effective proxy configuration first.
JOB_RESOURCE=$(kmesh -n "$NS" create -f order-client-job.yaml -o name)
JOB_NAME=${JOB_RESOURCE#*/}
if ! kmesh -n "$NS" wait --for=condition=complete "$JOB_RESOURCE" --timeout=370s; then
  kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client-failed.log" || true
  echo "Invalid/incomplete client run" >&2
  exit 1
fi
kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client.json"
jq -e '.attempted > 0 and .attempted == (.succeeded + .failed)' \
  "$RUN_DIR/client.json" >/dev/null
kmesh -n "$NS" get pods -l "batch.kubernetes.io/job-name=$JOB_NAME" \
  -o json >"$RUN_DIR/client-pods.json"
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-after.json"
kmesh -n "$NS" logs -l app=order -c order --prefix --tail=-1 \
  --max-log-requests=10 >"$RUN_DIR/available-order.log"
kmesh -n "$NS" exec deployment/collector -c collector -- python3 -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9090/dupes', timeout=5).read().decode())" \
  >"$RUN_DIR/observer.json"
```

このドライバーはセットアップと計数を行いますが、注文のロールアウトループは**起動しません**。負荷変動を伴う実験では、§F を別途上限付きで実行し、300 秒間のクライアント実行中に deployment/order を対象にして、両方の時系列を保持してください。その連携を行わなければ、出力は定常状態の observer テストです。

クライアントの実行中に observer をリセットしてはいけません。前後の collector Pod UID と再起動回数を比較し、注文／observer のエラーをすべて保持し、削除済み Pod にも残るログ保持方式を使ってください。上記のコマンドで取得できるのは、現在の Pod に残っているログだけです。observer の再起動、ログの欠落、observer のエラーがあれば、重複検出が完全であるという主張は無効です。実際のトランザクション安全性を調べるには、コマンド単位の永続台帳と、コミット後の応答消失を制御したテストが必要です。

## 参考資料と検証範囲

- [Istio 1.30.2 リリース](https://github.com/istio/istio/releases/tag/1.30.2)、[リリース済み依存関係](https://github.com/istio/istio/blob/1.30.2/go.mod)、[プロキシのシャットダウン実装](https://github.com/istio/istio/blob/1.30.2/pkg/envoy/agent.go)
- [Istio 1.30 の Ambient L7 機能状況](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/l7-features/index.md) と[トラフィック管理](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/traffic-distribution/index.md)
- [Kubernetes コンテナのライフサイクルフック](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) と[ネイティブサイドカーコンテナ](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [Amazon EKS NetworkPolicy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) と[構成／起動モード](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Cilium のポリシーサポート](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/policy/index.rst)
- [Fortio 1.69.4 のソースと使い方](https://github.com/fortio/fortio/tree/v1.69.4) と[コンテナのビルド](https://github.com/fortio/fortio/blob/v1.69.4/Dockerfile)

構成生成、スキーマ確認、計算、ローカル HTTP テストは、上記の具体的な修正を裏付けています。しかし、過去の EKS 測定を再現したり、本番環境のパフォーマンス、未テストのアドオン構成との互換性、業務処理の exactly-once 実行を立証したりするものではありません。
