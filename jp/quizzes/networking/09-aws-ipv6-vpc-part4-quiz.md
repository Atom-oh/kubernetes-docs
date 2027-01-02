# AWS IPv6とVPC接続 パート4クイズ: EKS IPv6クラスター

> **最終更新日**: 2026年12月30日

[章](../../networking/09-aws-ipv6-vpc-part4.md)に戻る。各設問につき1つ選んでください。

1. 既存のIPv4 EKSクラスターをIPv6に移行するには、どうすればよいですか？
   - A) VPC CNIの設定を変更する
   - B) アドオンをアップグレードする
   - C) IPv6ファミリーで新しいクラスターを作成して移行する
   - D) Servicesに`ipFamilyPolicy`を追加する

<details>
<summary>回答を表示</summary>

**回答: C) IPv6ファミリーで新しいクラスターを作成して移行する**

**解説:** IPファミリーはクラスターの作成時に固定されます。

</details>

2. IPv6クラスターのClusterIPアドレスは、どこから割り当てられますか？
   - A) EKSが`fc00::/7`から範囲を選ぶ
   - B) サブネットの`/64`から範囲を選ぶ
   - C) `serviceIpv4Cidr`から割り当てられる
   - D) `2001:db8::/32`を指定する

<details>
<summary>回答を表示</summary>

**回答: A) EKSが`fc00::/7`から範囲を選ぶ**

**解説:** Servicesは、指定できないULA範囲を使用します。

</details>

3. IPv6クラスター内のPodがIPv4専用のインターネットAPIを呼び出す場合、どの経路を通りますか？
   - A) DNS64とNAT64が必須
   - B) Egress-onlyインターネットゲートウェイ
   - C) Pod上のパブリックIPv4アドレス
   - D) ホストローカルIPv4、ノードのプライマリENIのIPv4へのSNAT、その後サブネットのIPv4ルート

<details>
<summary>回答を表示</summary>

**回答: D) ホストローカルIPv4、ノードのプライマリENIのIPv4へのSNAT、その後サブネットのIPv4ルート**

**解説:** ノードのSNATによりDNS64とNAT64は不要になりますが、ノードのサブネットには引き続きIPv4ルートが必要です。

</details>

4. IPv6クラスターのNetworkPolicyについて、正しい記述はどれですか？
   - A) IPv4セカンダリインターフェイスにも適用される
   - B) IPv4セカンダリインターフェイス上のトラフィックには適用されない
   - C) IPv6クラスターではポリシーを使用できない
   - D) ノードのSNAT後のアドレスに適用される

<details>
<summary>回答を表示</summary>

**回答: B) IPv4セカンダリインターフェイス上のトラフィックには適用されない**

**解説:** 必要ない場合は、`ENABLE_V4_EGRESS`、またはAuto Modeでは`enableV4Egress`を`false`に設定してください。

</details>

5. AWS Load Balancer Controllerは、IPv6 Podをどのように登録しますか？
   - A) Instanceターゲットモード
   - B) 固定のNodePort
   - C) IPターゲットモード
   - D) Classic Load Balancer

<details>
<summary>回答を表示</summary>

**回答: C) IPターゲットモード**

**解説:** IPv6 Podで動作するのはIPモードのみです。コントローラーのバージョン2.3.1以降が必要です。

</details>

6. IPv6クラスターで、VPC CNIはどのサイズのPodプレフィックスをENIにアタッチしますか？
   - A) `/80`
   - B) `/64`
   - C) `/108`
   - D) `/28`

<details>
<summary>回答を表示</summary>

**回答: A) `/80`**

**解説:** IPv6では`/80`を使用します。IPv4のプレフィックス委任では`/28`を使用します。

</details>

7. IPv6クラスターでサポートされていないものはどれですか？
   - A) Fargate
   - B) Pod用セキュリティグループ
   - C) NitroベースのLinuxノード
   - D) カスタムネットワーキング

<details>
<summary>回答を表示</summary>

**回答: D) カスタムネットワーキング**

**解説:** カスタムネットワーキングやWindowsなどは、IPv6ではサポートされていません。

</details>

8. IPv6クラスターへのデプロイ後、Readinessプローブが失敗します。最初に何を確認しますか？
   - A) Serviceの`externalName`
   - B) アプリケーションが`::`でリッスンしているかどうか
   - C) ノード上のDNS64
   - D) Pod上のパブリックIPv4

<details>
<summary>回答を表示</summary>

**回答: B) アプリケーションが`::`でリッスンしているかどうか**

**解説:** `0.0.0.0`のみにバインドされたアプリケーションは、IPv6アドレス宛てのプローブに応答できません。

</details>
