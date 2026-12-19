# 実際のインシデントから学ぶ多層防御とインシデント対応

> **レビューの根拠**: AWS、Kubernetes、Palo Alto Networks、Fortinetの公式ドキュメント、CISAのアラート、NIST SP 800-61r3。公開日は調査日とは異なります。
> **最終更新日**: 2026年12月15日

セキュリティ設計では、侵入、ラテラルムーブメント、情報流出、復旧を網羅する必要があります。この章では、境界制御とインシデント対応を、既存の[EKSセキュリティ](./06-eks-security-best-practices.md)、[NetworkPolicy](./04-network-policies.md)、[ランタイムセキュリティ](./08-runtime-security.md)のガイドと関連付けます。以下に示す運用基準と実施順序は、このガイドにおける**設計案**であり、製品を導入すれば保証されるものではありません。

## 1. 確認済みのインシデントと設計上の教訓

| 事例と公開日／サポート終了日 | 一次情報で確認された範囲 | 設計への影響 |
|---|---|---|
| ingress-nginx CVE-2025-1974、2025-03-24 | Podネットワークから到達可能なValidating Admission Controllerを介した攻撃。過去に公開された修正バージョンは1.11.5と1.12.1 | 外部WAFによる保護と併せて、Webhookへの到達性とControllerのSecret権限を見直す |
| ingress-nginxのサポート終了、2026-03 | Kubernetes Steering/SRCは2026-01-29、サポート終了後にセキュリティ更新を停止すると警告 | 保守されている実装に移行する。過去のCVE修正バージョンを、2026年の新たなバージョン推奨として扱わない |
| PAN-OS CVE-2025-0108、2025-02-12 | 管理用Webインターフェースの認証バイパス。攻撃の連鎖を試みた事例を確認 | 管理アクセスを公開アプリケーションの経路から分離する |
| PAN-OS CVE-2026-0322、2026-10-14 | 認証済みユーザーによる管理インターフェース経由のroot権限RCE。限定的な悪用を確認。PA-Series、VM-Series、Panoramaが影響を受ける | 管理者の認証情報、セッション、管理インターフェースへの到達性を保護し、製品ファミリーごとの違いを明確にする |
| FortiCloud SSO CVE-2026-24858、CISA KEVへの追加日2026-01-27 | FortiCloud SSOが有効な場合のアカウント間アクセス、アカウント／VPNの変更、および以前のSSO CVEの修正が適用されたデバイスにも影響する新たな経路 | 管理上の変更を監査する。SSOを導入するだけでは不十分 |
| FortiGateの永続アクセス、2025-04-10 | SSL-VPNに関連するシンボリックリンクにより、以前の脆弱性を修正した後もファイル読み取りアクセスが残る可能性があった | パッチ適用と侵害の除去を、別個の完了条件として管理する |

根拠: [KubernetesのCVEアラート][S01]、[サポート終了の声明][S02]、[PAN-OS 2025年のアドバイザリ][S04]、[2026年のアドバイザリ][S03]、[CISA KEVデータ][S06]、[Fortinetの永続化に関する分析][S07]。Fortinetは2026年1月28日にSSOに関する分析を訂正しました。**サードパーティのSAML IdPとFortiAuthenticatorは、この問題の影響を受けません**。最初に示された、より広範な「すべてのSAML」という表現を繰り返さないでください。[S05]

CISAは、2026-10-14にCVE-2026-0322を、2026-01-27にCVE-2026-24858を追加しました。優先順位を決める際には、KEVへの掲載と、ベンダーが示す影響範囲を併せて確認してください。米国連邦機関向けの是正期限を、すべての組織に適用される法的義務として一般化しないでください。[S06]

脆弱性の開示だけでは、すべてのインストール環境が侵害されたとは言えません。製品、ブランチ、ホットフィックス、有効な機能、露出状況、証拠を確認してください。Cloud NGFWとPrisma Accessは、PAN-OS 2026年のアドバイザリの対象外です。ただし、この除外はすべてのCVEに当てはまるわけではありません。パッチ適用予定日の見積もりと、リリースが実際に利用可能になったことの確認は別のものです。[S03]

## 2. 制御の責任範囲と残るカバレッジ

| 制御 | 主な対象範囲 | 補完する制御 |
|---|---|---|
| WAF | 関連付けられたリソースへのHTTP(S)リクエストと、設定された照合条件 | アプリケーションの認証／認可、入力検証、アップロード検査、オリジン制限 |
| NGFW/IPS | 通過するネットワークセッションと、設定されたセキュリティプロファイル | TLSの可視性、管理インターフェースの保護、パッチ適用、双方向ルーティング |
| GWLB/GWLBE | GENEVE互換アプライアンスの挿入とフロー分配 | アプライアンスの検査ポリシー、セッション処理、容量、復旧 |
| Kubernetes NetworkPolicy | 対応するCNIによって強制されるPod接続 | hostNetwork／ノード／ローカル経路の確認とサービス認証 |
| mTLS/SPIFFE | ピアの識別とトランスポート保護 | サービス認可、リクエスト検証、アクセス記録 |
| イメージ／Admissionポリシー | デプロイされたイメージとワークロード設定 | ランタイム検知、パッチ適用、Secret管理 |

[WAFのリソース一覧][S09]と[GWLBのドキュメント][S24]で、それぞれの対象範囲を確認できます。NetworkPolicyを強制するには、対応するプラグインが必要です。NetworkPolicyのAPIはTLSを提供せず、すべての接続を共通のゲートウェイ経由にするものでもありません。[S34]

**アプライアンスがインストールされていることと、リクエストが検査されたことには、それぞれ別の証拠が必要です。** 次の受け入れ基準を提案します。

1. **経路**: このリクエストは、指定されたWAFまたはファイアウォールを実際に通過したか。
2. **ポリシー**: どのルール、シグネチャ、復号ポリシー、例外が適用されたか。
3. **結果**: 許可／拒否の判断とアプリケーションの挙動は、想定どおりか。

## 3. まずトラフィックを棚卸しする {#traffic-inventory}

この脅威モデルのテンプレートに、実際のプリンシパル、CIDR、リソースIDを記入し、観測されていない経路には未検証の印を付けてください。

| フロー | 調査する入口または出口の経路 | 制御と証拠 |
|---|---|---|
| ユーザー → Web/API | CloudFront、ALB、追加のロードバランサー／ドメイン／NodePort | Web ACLの関連付け、正規のリクエスト、無害なブロック用カナリア、オリジンへの直接アクセスの結果 |
| オペレーター → 管理インターフェース | PAN-OS/FortiGate、Panorama/FortiManager、EKS API、GitOps | 信頼できる管理経路、認証、管理者／ポリシー変更の記録 |
| API server → Webhook | コントロールプレーンとAdmission Service | API serverへのアクセス、通常のワークロード制限、証明書、RBAC |
| Pod → 外部 | ノードSNAT、NAT Gateway、TGW、IPv4/IPv6、プロキシ | 許可／拒否された宛先、変換前後のアドレス、ファイアウォールのセッション |
| Pod → Pod／データベース | 同一ノード、同一VPC、異なるVPC | CNIポリシー、データベースのSG、サービス認可、双方向テスト |
| Pod → AWSサービス | PrivateLink、S3/DynamoDBのゲートウェイエンドポイント、パブリックエンドポイント | IAM／リソース／エンドポイントポリシーと、観測された接続経路 |
| CI/CD → クラスター | OIDCロール、レジストリ、GitOps Controller | 署名／ダイジェスト、最小権限、監査済みの変更 |

TGWによる集中検査の対象は、**TGW経由でルーティングされるトラフィック**です。同一ノード内のPodトラフィック、VPC内のローカルルート、ピアリング、または別のエンドポイント経路も含まれると想定しないでください。ルーティングとCNIを併せて確認してください。[S29] [S30] [S34]

### 2026年12月の更新: Security Hub Network Scanningが実際のインターネット到達性を検査

[2026年7月8日に導入された](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-security-hub-network-scanning/)Security Hub Network Scanningは、お客様のアカウント外にあるAWS所有のIPアドレスからリソースをプローブし、到達可能なポートごとに、証拠（TCPバナー、HTTPメタデータ、TLS証明書、検出されたサービス）を含むOCSF findingを報告します。[ユーザーガイド](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-network-scanning.html)に記載されている対象は、パブリックIPを持つEC2インスタンス、Elastic IP、NLB、ALB、CLBです。また、[2026年11月16日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-rds/)以降、パブリックアクセスが有効なRDS DBインスタンスも対象です。[2026年11月5日](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-govcloud/)にはAWS GovCloud (US)でも利用可能になりました。発表によると、新規のSecurity Hub利用者ではデフォルトで有効になり、追加料金なしでSecurity Hub Essentialsに含まれます。一方、ユーザーガイドではオプトイン機能とされており、既存のアカウントでは個別に、または設定ポリシーを通じて有効にします。設定ポリシーによって有効化された場合、メンバーアカウントから無効にすることはできません。

上の表の証拠として利用してください。

- このガイドの前提（パブリックな入口はCloudFrontのみ、ロードバランサーは内部向け、コンピューティングにパブリックIPはない）では、アカウント内で**到達可能なポートのfindingはない**はずです。EC2インスタンス、EIP、ロードバランサー、RDSインスタンスで到達可能なポートが見つかった場合、それは棚卸しに含まれていない経路です。
- オリジンへの直接アクセスのテストを代替するものではありません。CloudFrontディストリビューションはサポート対象のリソース種別ではなく、IPv4アドレスのみがスキャンされるため、IPv6の露出は別途確認が必要です。
- 既存リソースは有効化から約24時間以内にスキャンされ、その後は約12時間ごとに再スキャンされます。短時間だけ存在するリソースは見逃される可能性があります。サポート対象リソースにfindingがない場合は、まだスキャンされていないことを意味し、ポートが閉じていることを示すものではありません。
- タグ`SecurityHubNetworkScanExclusion`を付けると、そのリソースのスキャンが停止し、アクティブなfindingがクローズされます。このタグの追加は、担当者と有効期限を定めた検査例外として扱ってください（セクション4）。

## 4. アーキテクチャの責任分担

公開アプリケーションには[WAFとオリジン保護](./14-waf-edge-api-security.md)を使用してください。アウトバウンドおよびVPC間の検査には[NGFWの設計](./15-ngfw-paloalto-fortinet.md)と[GWLB/GENEVE](./16-gwlb-geneve-inspection.md)を使用してください。VPC内では、これらの制御をNetworkPolicy、セキュリティグループ、mTLSと連携させます。

責任分担の例:

| 担当者 | 提案する責任 | 変更レビュー |
|---|---|---|
| アプリケーションチーム | 認証、認可、Schema、アップロード | WAF例外の背後にあるアプリケーション保護 |
| プラットフォームチーム | EKS、Controller、CNI、Admission、GitOps | Webhook、Pod、AWS権限の境界 |
| ネットワークチーム | TGW、VPCルート、GWLBE、NAT、アプライアンス容量 | リクエスト／戻りの経路、AZ障害、バイパス |
| セキュリティチーム | 検査ポリシー、シグネチャ、調査、例外の有効期限 | ブロックの有効性、検知の証拠、復旧 |
| インシデントコマンダー | 封じ込め、証拠、復旧に関する判断 | ビジネスへの影響、認証情報の交換、再テスト |

デフォルト経路を変更する権限と、検査例外を許可する権限は分離してください。緊急時のバイパスについては、対象範囲、理由、有効期限、復旧担当者を記録してください。これは組織上の提案であり、調査済みのAWSアカウントに関する所見ではありません。

## 5. 検知の証拠 {#detection-evidence}

| 挙動 | 相関させる情報 | 単一の情報源だけを使う場合の制約 |
|---|---|---|
| 管理者ログイン後のアカウント／ポリシー作成 | アプライアンスの認証／設定監査、中央管理ツール、管理経路の記録 | アプライアンスが侵害されている場合、ローカルの記録は信頼性が低い可能性がある |
| WAFの削除／例外、または検査のバイパス | AWSの変更、Web ACLの関連付け、ルート／SGの変更、アプリケーションのアクセス | ブロックがゼロでも、適切に強制されているとは証明できない |
| Controllerの侵害後にSecretへアクセス | Kubernetesの監査ログ、ControllerのRBAC、ランタイムの挙動 | Webアクセスログでは、あらゆるWebhook攻撃を網羅できない |
| 情報流出の疑い | CNIの観測情報、ファイアウォールのセッション、NAT前のアドレス、アプリケーション／AWS APIの監査 | VPC Flow Logsにはアプリケーションの有効ペイロードや認可結果が含まれない |
| パッチ適用後の再侵入 | 管理者／VPNアカウント、設定差分、認証情報の使用状況 | バージョン番号だけでは、永続アクセスが除去されたとは証明できない |

Fortinetは、管理者の作成や設定変更に関する記録について説明しています。EKSのドキュメントでは、Flow Logsがメタデータであることと、Podアドレスの変更時に帰属を特定する難しさが説明されています。[S05] [S33]

GuardDutyの脅威検知、Inspectorの脆弱性管理、Security Hubの露出／相関分析、CSPMの設定チェックは、それぞれ目的が異なります。まず、すでに利用しているサービスのカバレッジを確認し、その後、ネットワーク、アプライアンス、アプリケーションの記録を時刻とリソースIDで相関させてください。サービスの詳細は[EKSセキュリティの実践](./06-eks-security-best-practices.md)を参照してください。

### 2026年12月の更新: findingの優先順位付けに使うランタイム情報

Security Hub、Inspector、GuardDutyの以下の変更は、どの検知や脆弱性に優先して対応するかを判断するのに役立ちます。これらは優先順位付けの手掛かりであり、侵害や安全性を証明するものではありません。

| 変更 | 追加される内容 | この章での用途 | 制約 |
|---|---|---|---|
| [Runtime Monitoring向けGuardDutyオプション検知ルール](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-runtime-optional-detection-rules/)（2026-10-19） | ある環境では日常的でも、別の環境では疑わしいプロセス、ファイル、ネットワークの活動に対応する50を超えるルール。例として、sudoersファイルの変更や監査ログの無効化がある。EC2インスタンス、Amazon EKS、Amazon ECS（EC2とFargateの両方）を対象とし、新たな`CredentialAccess:Runtime/SensitiveFileRead`と`Exfiltration:Runtime/SuspiciousCommand`を含む、MITRE ATT&CKにマッピングされた13種類のfindingがある | 「Controllerの侵害後にSecretへアクセス」の行に対応するものとして、ingressおよびAdmission Controllerを実行するノードで、機密ファイル読み取りルールと疑わしいコマンドルールを評価する | [ドライラン](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html)ではCloudWatchメトリクスが出力されるが、findingは生成されず、14日後に期限切れとなる。ノードはRuntime Monitoringの対象である必要がある（[ランタイムセキュリティ](./08-runtime-security.md)） |
| [Security HubがEC2上で実行中の脆弱なソフトウェアを検出](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-detects-vulnerable-software/)（2026-11-16） | 「EC2インスタンスで既知の脆弱性があるソフトウェアが実行されている」という露出特性。同じ脆弱性でも、実行されていないソフトウェアにある場合より高く評価する。GuardDuty Runtime MonitoringとInspector VM Scannerを相関させる | EC2上のEKSワーカーノードのパッチ適用順序 | EC2インスタンスのみが対象で、両方のデータソースが存在する場合に限る |
| [ECRとEC2向けInspectorのランタイム到達可能性](https://aws.amazon.com/about-aws/whats-new/2026/11/inspector-runtime-reachability/)（2026-11-23） | コンテナイメージ: 脆弱なパッケージが`WORKDIR`、`ENTRYPOINT`、`CMD`で定義されたパス内にあるかどうか。EC2: 直近のスキャンでそのパッケージが実行中のプロセスとして観測されたかどうか（エージェントベースのInspector VM Scanner） | EKSワークロードのイメージ修正の優先順位付け。[イメージセキュリティ](./07-image-security.md)を参照 | イメージに対する「到達可能性の可能性あり」という判定は、レイアウトに基づくヒューリスティックである。新規findingに先に適用され、既存findingには時間をかけて反映される |
| [Security Hubがインストール済みソフトウェアと使用状況からリソースの重要度を推定](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-resource-criticality/)（2026-11-17） | タグや名前に加えて、インストール済みソフトウェアとリソースの使用状況も、露出の順位付けに使われる重要度の手掛かりとなる | 露出一覧のうち、重要度がUnknownのリソースを減らす | 重要度は推定値であるため、ビジネス上依存しているリソースについて確認する |
| [Security HubのSBOMインベントリ](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-sbom-inventory/)（2026-11-06） | InspectorがEC2インスタンス、ECRイメージ、Lambda関数向けに生成するSBOMをもとに構築した、組織全体のパッケージインベントリ。アカウントとリージョンで絞り込みでき、APIから照会可能 | セクション6の分類ステップで、「影響を受けるパッケージはどこにインストールされているか」に答える | Inspectorが有効な場合にのみ情報が登録される。Inspectorがスキャンしないリソースは含まれない |

## 6. 侵害が疑われる場合の対応

NIST SP 800-61r3は、検知、対応、復旧を、より広範なリスク管理に結び付けています。以下のアプライアンス／EKS対応手順は、このガイドにおける運用上の提案です。[S08]

1. **分類する**: 影響を受けた製品、ブランチ、機能、露出状況、調査範囲を特定します。脆弱な資産と、侵害の証拠がある資産を区別します。
2. **証拠を保全する**: UTC時刻、設定のリビジョン、管理者／VPNアカウント、認証／システム／脅威ログ、クラウド上の変更を記録します。封じ込めを遅らせると被害が増える場合は、証拠保全と並行して封じ込めを行い、その判断を記録します。
3. **封じ込める**: コントロールプレーン、DNS、ログ記録、承認済みの復旧に必要な依存関係を特定しながら、影響を受けた管理経路とワークロードを制限します。
4. **アクセスを除去する**: 不正なアカウント、設定、ファイルシステムの変更について、ベンダーの手順に従って対処します。必要に応じて、検証済みのイメージと安全性が確認された設定から再構築します。疑わしい設定をそのまま復元しないでください。
5. **Secretを交換する**: 露出状況に応じて、管理者／VPN／LDAP／AD/API／クラウドの認証情報、証明書、セッションを見直します。ファイアウォールのパスワードを1つ変更するだけでは不十分です。
6. **復旧を実証する**: 管理アクセスの拒否、正規の業務機能、無害なブロック用カナリア、エグレス、AZ障害、ログ収集を再テストします。
7. **改善する**: 原因、露出期間、例外、検知の遅れ、変更権限を分析し、制御とプレイブックを更新します。

Fortinetは、侵害の兆候が確認された場合、システム／設定が侵害されたものとして扱い、設定を復元または監査し、関連する認証情報をローテーションすることを推奨しています。また、同社の永続化分析でも、設定のレビューが必要とされています。[S05] [S07]

### 2026年12月の更新: 是正計画とAWS Continuum

Security Hubの[是正計画](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-security-hub-remediation-plans/)（2026-10-01）は、過度に許可的なポリシーなど、同じ根本原因を持つ露出findingをまとめます。そのため、根本原因となっているリソースを1つ修正すると、複数の露出を解消または低減できます。各計画にはCritical、High、Medium、Lowのいずれかの優先度、影響評価、AWS CLI、Terraform、CloudFormation、Python、CDKの例を含む手順が示されます。また、AIエージェントはAPI経由で計画を読み取ることができます。ステップ7で修正をまとめる際に活用してください。生成された変更を適用する前に、このガイドの前提に照らしてレビューしてください。インターネット向けロードバランサーを設けない、コンピューティングにパブリックIPを割り当てない、インバウンドに`0.0.0.0/0`または`::/0`を設定しない、という前提です。

AWS Continuumは、どのfindingが悪用可能かを検証し、レビューを経てパッチを提案します。米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト）でゲート付きプレビュー中のContinuum for threatsは、アジアパシフィック（ソウル）では提供地域に含まれていません。GuardDuty、CloudTrail、AWS Configのシグナルを調査し、[2026年12月1日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)によると、侵害されたIAM認証情報の隔離とEC2インスタンスの分離を実行できます。各対応の種類は、すべてのアクションを人が承認する学習モードから開始します。自動的な封じ込めは、証拠の保全（ステップ2）やSecretの交換（ステップ5）の代わりにはなりません。[AWS Continuum](./18-aws-continuum.md)を参照してください。

## 7. 導入手順と完了基準

以下は調整可能な実行計画であり、ベンダーのSLAやインシデント是正の期限ではありません。

| 段階 | 作業 | 完了を示す証拠 |
|---|---|---|
| 最初に | 公開されている管理インターフェース、サポート終了したIngress、現在悪用されているCVE、オリジンへのバイパスを棚卸しする | 資産／露出／影響を受けるブランチ／担当者の記録と是正措置 |
| ステージ1 | WAFのログ記録／ルール、管理者変更の検知、Webhook／Podの境界を検証する | 許可／拒否の結果と有効なポリシーID |
| ステージ2 | アウトバウンド／VPC間の検査、Palo Alto/FortinetのPoC、対称的なGWLB経路 | リクエスト／レスポンスのキャプチャ、NATの配置、障害実験 |
| ステージ3 | 容量、アップグレード、復旧、例外のライフサイクル | SLOの測定値、復旧演習、レビュー済みの変更手順 |

ブロック率だけを使わないでください。**検査経路のカバレッジ、オリジンへのバイパステスト、未承認の管理者変更、欠落したログ、復旧時間、正規トラフィックのエラー**を併せて追跡します。実測するまでは、性能や可用性の数値を確定値として示さないでください。

## 学習を続ける

- [WAF、エッジ、APIセキュリティ](./14-waf-edge-api-security.md)
- [Palo AltoとFortinetのNGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLBとGENEVEによる検査](./16-gwlb-geneve-inspection.md)
- [AWS Continuum](./18-aws-continuum.md)
- [この章のクイズ](../quizzes/security/13-defense-in-depth-incident-response-quiz.md)

## 参考資料と調査の根拠

一次資料S01～S34は2026-10-15に参照しました。2026年12月の更新では、各項目内で出典を示しており、2026-12-15に参照しました。変更を加える前に、選択した製品／ブランチに関するアドバイザリと制約を再確認してください。

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S02: Kubernetes: ingress-nginxのサポート終了声明][S02]
- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: FortiOSでのSSO悪用に関する分析][S05]
- [S06: CISA: 既知の悪用された脆弱性のカタログ][S06]
- [S07: Fortinet: 脅威アクターの活動に関する分析][S07]
- [S08: NIST SP 800-61r3][S08]
- [S09: AWS WAF: Web ACLの関連付け][S09]
- [S24: AWS: Gateway Load Balancer][S24]
- [S29: AWS: GWLBとTGWによる集中検査][S29]
- [S30: AWS: NAT Gatewayのシナリオ][S30]
- [S33: EKS: ネットワークセキュリティ][S33]
- [S34: Kubernetes: Network Policies][S34]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S02]: https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S08]: https://csrc.nist.gov/pubs/sp/800/61/r3/final
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
