# 多層防御と実際のインシデントから学ぶインシデント対応

> **レビューの根拠**: AWS、Kubernetes、Palo Alto Networks、Fortinetの公式ドキュメント、CISAのアラート、NIST SP 800-61r3。公開日は調査日とは異なります。
> **最終更新日**: 2026年12月15日

セキュリティ設計では、侵入、ラテラルムーブメント、データ流出、復旧を網羅する必要があります。本章では、境界の制御とインシデント対応を、既存の[EKSセキュリティ](./06-eks-security-best-practices.md)、[NetworkPolicy](./04-network-policies.md)、[ランタイムセキュリティ](./08-runtime-security.md)のガイドと結び付けます。以下の運用基準と順序は、このガイドの**設計案**であり、製品を導入すれば保証されるものではありません。

## 1. 検証済みのインシデントと設計上の教訓

| 事例と公開日／サポート終了日 | 一次情報で確認された範囲 | 設計上の示唆 |
|---|---|---|
| ingress-nginx CVE-2025-1974、2025-03-24 | Podネットワークから到達可能な検証用アドミッションコントローラーを介した攻撃。過去の修正バージョンは1.11.5および1.12.1 | 外部WAFによる保護に加え、Webhookへの到達性とコントローラーのSecret権限を見直す |
| ingress-nginxのサポート終了、2026-03 | Kubernetes Steering/SRCは2026-01-29、サポート終了後にセキュリティ更新が停止すると警告した | 保守が継続される実装へ移行する。過去のCVE修正は、2026年の新たなバージョン推奨を意味しない |
| PAN-OS CVE-2025-0108、2025-02-12 | 観測された攻撃連鎖の試みを伴う、管理Web認証のバイパス | 管理アクセスを公開アプリケーションの経路から分離する |
| PAN-OS CVE-2026-0322、2026-10-14 | 管理インターフェースで認証済みユーザーがroot権限でRCEを実行できる脆弱性。限定的な悪用を確認。PA-Series、VM-Series、Panoramaが影響を受ける | 管理者の認証情報、セッション、管理インターフェースへの到達性を保護し、製品ファミリーを区別する |
| FortiCloud SSO CVE-2026-24858、CISA KEVへの追加日2026-01-27 | FortiCloud SSOが有効な場合のアカウント間アクセス、アカウント／VPNの変更、および以前のSSO CVEのパッチ適用済みデバイスにも影響する新たな経路 | 管理上の変更を監査する。SSOの導入だけでは不十分 |
| FortiGateの永続的アクセス、2025-04-10 | SSL-VPN関連のシンボリックリンクにより、以前の脆弱性にパッチを適用した後もファイル読み取りアクセスが維持される可能性があった | パッチ適用と侵害の除去を別々の完了条件として追跡する |

根拠：[KubernetesのCVEアラート][S01]、[サポート終了の声明][S02]、[PAN-OS 2025年のアドバイザリ][S04]、[2026年のアドバイザリ][S03]、[CISA KEVデータ][S06]、[Fortinetの永続化に関する分析][S07]。Fortinetは2026年1月28日にSSO分析を訂正しました。**サードパーティのSAML IdPおよびFortiAuthenticatorは、この問題の影響を受けません。** 当初の「すべてのSAML」という、より広範な表現を繰り返さないでください。[S05]

CISAはCVE-2026-0322を2026-10-14に、CVE-2026-24858を2026-01-27にKEVへ追加しました。優先順位を決める際は、KEVへの掲載とベンダーが示す影響範囲を照合してください。米国連邦政府の是正期限を、普遍的な法的義務として一般化しないでください。[S06]

脆弱性の公表は、すべてのインストール環境が侵害されたことを示すものではありません。製品、ブランチ、ホットフィックス、有効化された機能、公開状況、証拠を確認してください。PAN-OSの2026年アドバイザリの対象外となるのはCloud NGFWとPrisma Accessです。この除外は、すべてのCVEに当てはまるわけではありません。パッチ適用の推定日は、リリースが実際に利用可能であることの確認とは異なります。[S03]

## 2. 制御の責任範囲と残るカバレッジ

| 制御 | 主な対象範囲 | 補完する制御 |
|---|---|---|
| WAF | 関連付けられたリソースへのHTTP(S)リクエストと、設定された一致条件 | アプリケーションの認証／認可、検証、アップロード検査、オリジン制限 |
| NGFW/IPS | 通過するネットワークセッションと、設定されたセキュリティプロファイル | TLSの可視化、管理インターフェースの保護、パッチ適用、双方向のルーティング |
| GWLB/GWLBE | GENEVE互換アプライアンスの挿入とフローの分散 | アプライアンスの検査ポリシー、セッション処理、容量、復旧 |
| Kubernetes NetworkPolicy | 対応するCNIによって強制されるPod間接続 | hostNetwork／ノード／ローカル経路の確認、サービス認証 |
| mTLS/SPIFFE | ピアIDと転送時の保護 | サービス認可、リクエスト検証、アクセス記録 |
| イメージ／アドミッションポリシー | デプロイされたイメージとワークロード設定 | ランタイム検知、パッチ適用、Secret管理 |

[WAFのリソース一覧][S09]と[GWLBのドキュメント][S24]に、それぞれの対象範囲が示されています。NetworkPolicyを強制するにはプラグインが必要です。NetworkPolicy APIはTLSを提供せず、すべての接続を共通ゲートウェイ経由にするものでもありません。[S34]

**アプライアンスがインストールされていることと、リクエストが検査されたことには、それぞれ異なる証拠が必要です。** 以下の受け入れ基準案を設定してください。

1. **経路**: このリクエストは、指定されたWAFまたはファイアウォールを実際に通過したか。
2. **ポリシー**: どのルール、シグネチャ、復号ポリシー、例外が適用されたか。
3. **結果**: 許可／拒否の判断とアプリケーションの挙動は、期待どおりか。

## 3. まずトラフィックを棚卸しする {#traffic-inventory}

この脅威モデリング用テンプレートに実際のプリンシパル、CIDR、リソースIDを記入し、観測されていない経路は未検証として記録してください。

| フロー | 調査する侵入／退出経路 | 制御と証拠 |
|---|---|---|
| ユーザー → Web/API | CloudFront、ALB、追加のロードバランサー／ドメイン／NodePort | Web ACLの関連付け、正当なリクエスト、無害なブロック用カナリア、オリジンへの直接アクセスの結果 |
| オペレーター → 管理インターフェース | PAN-OS/FortiGate、Panorama/FortiManager、EKS API、GitOps | 信頼された管理経路、認証、管理者／ポリシー変更の記録 |
| APIサーバー → Webhook | コントロールプレーンとアドミッションService | APIサーバーのアクセス、通常のワークロード制限、証明書、RBAC |
| Pod → 外部 | ノードSNAT、NAT Gateway、TGW、IPv4/IPv6、プロキシ | 許可／拒否された宛先、変換前後のアドレス、ファイアウォールセッション |
| Pod → Pod／データベース | 同一ノード、同一VPC、異なるVPC | CNIポリシー、データベースのSG、サービス認可、双方向テスト |
| Pod → AWSサービス | PrivateLink、S3/DynamoDBゲートウェイエンドポイント、パブリックエンドポイント | IAM／リソース／エンドポイントポリシー、観測された接続経路 |
| CI/CD → クラスター | OIDCロール、レジストリ、GitOpsコントローラー | 署名／ダイジェスト、最小権限、監査済みの変更 |

TGWによる集中検査が対象とするのは、**TGWを経由するトラフィック**です。同一ノード上のPodトラフィック、VPC内の経路、ピアリング、別のエンドポイント経路も対象になると想定しないでください。ルーティングとCNIを併せて確認してください。[S29] [S30] [S34]

### 2026年12月の更新: Security Hub Network Scanningで実際のインターネット到達性を検査

Security Hub Network Scanningは、[2026年7月8日に導入されました](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-security-hub-network-scanning/)。アカウント外にあるAWS所有のIPアドレスからリソースをプローブし、到達可能なポートごとに、TCPバナー、HTTPメタデータ、TLS証明書、検出されたサービスなどの証拠を含むOCSF findingを報告します。[ユーザーガイド](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-network-scanning.html)に記載されている対象は、パブリックIPを持つEC2インスタンス、Elastic IP、NLB、ALB、CLBです。また、[2026年11月16日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-rds/)以降は、パブリックアクセスが有効なRDS DBインスタンスも対象です。[2026年11月5日](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-govcloud/)にAWS GovCloud (US)で利用可能になりました。発表では、新規のSecurity Hub顧客にはデフォルトで有効であり、Security Hub Essentialsに追加料金なしで含まれるとされています。一方、ユーザーガイドではオプトイン機能と説明されており、既存アカウントでは個別に、または構成ポリシーを通じて有効にします。構成ポリシーで有効化された場合、メンバーアカウント側では無効にできません。

前掲の表を裏付ける証拠として利用してください。

- このガイドの前提（パブリックな入口はCloudFrontのみ、ロードバランサーは内部向け、コンピューティングリソースにパブリックIPはない）では、自分のアカウント内に**到達可能なポートのfindingがない**ことが期待されます。EC2インスタンス、EIP、ロードバランサー、RDSインスタンスのポートに到達できる場合、棚卸しから漏れている経路があります。
- オリジンへの直接アクセスのテストに代わるものではありません。CloudFrontディストリビューションはサポート対象のリソースタイプではなく、スキャン対象はIPv4アドレスのみなので、IPv6の露出は別途確認が必要です。
- 既存リソースは有効化から約24時間以内にスキャンされ、その後は約12時間ごとに再スキャンされます。短命なリソースは見逃される可能性があります。サポート対象リソースのfindingがない場合、まだスキャンされていない可能性があり、ポートが閉じているとは限りません。
- `SecurityHubNetworkScanExclusion`タグを付けると、そのリソースのスキャンが停止し、アクティブなfindingはクローズされます。このタグを追加する場合は、第4節に従い、責任者と有効期限を定めた検査例外として扱ってください。

## 4. アーキテクチャの責任分担

公開アプリケーションについては[WAFとオリジンの保護](./14-waf-edge-api-security.md)を参照してください。アウトバウンドとVPC間の検査については[NGFW設計](./15-ngfw-paloalto-fortinet.md)と[GWLB/GENEVE](./16-gwlb-geneve-inspection.md)を参照してください。VPC内では、これらの制御をNetworkPolicy、セキュリティグループ、mTLSと連携させます。

責任分担の例:

| 担当 | 責任案 | 変更レビュー |
|---|---|---|
| アプリケーションチーム | 認証、認可、Schema、アップロード | WAF例外の背後にあるアプリケーション保護 |
| プラットフォームチーム | EKS、コントローラー、CNI、アドミッション、GitOps | Webhook、Pod、AWS権限の境界 |
| ネットワークチーム | TGW、VPCルート、GWLBE、NAT、アプライアンス容量 | リクエスト／戻り経路、AZ障害、バイパス |
| セキュリティチーム | 検査ポリシー、シグネチャ、調査、例外の有効期限 | ブロックの有効性、検知の証拠、復旧 |
| インシデントコマンダー | 封じ込め、証拠、復旧に関する判断 | ビジネスへの影響、認証情報の置換、再テスト |

デフォルト経路を変更する権限と、検査例外を許可する権限を分離してください。緊急時のバイパス範囲、理由、有効期限、復旧責任者を記録してください。これは組織上の提案であり、検査済みのAWSアカウントに関する調査結果ではありません。

## 5. 検知の証拠 {#detection-evidence}

| 挙動 | 相関させる情報 | 単一情報源の限界 |
|---|---|---|
| 管理者ログイン後のアカウント／ポリシー作成 | アプライアンスの認証／構成監査、集中管理システム、管理経路の記録 | アプライアンスが侵害された場合、ローカル記録の信頼性が低下する可能性がある |
| WAFの削除／例外、または検査のバイパス | AWSの変更、Web ACLの関連付け、ルート／SGの変更、アプリケーションアクセス | ブロックがゼロでも、適切に保護されている証拠にはならない |
| コントローラーの侵害に続くSecretへのアクセス | Kubernetes監査、コントローラーのRBAC、ランタイムの挙動 | WebアクセスログはすべてのWebhook攻撃を記録するわけではない |
| データ流出の疑い | CNIの観測情報、ファイアウォールセッション、NAT前アドレス、アプリケーション／AWS APIの監査 | VPC Flow Logsにはアプリケーションのペイロードや認可結果は含まれない |
| パッチ適用後の再侵入 | 管理者／VPNアカウント、構成の差分、認証情報の使用状況 | バージョン番号だけでは永続的アクセスが除去された証拠にならない |

Fortinetは、管理者アカウントの作成や構成変更について説明しています。EKSのドキュメントでは、Flow Logsがメタデータであること、およびPodアドレスの変更時に発生するアトリビューションの難しさが説明されています。[S05] [S33]

GuardDutyの脅威検知、Inspectorの脆弱性管理、Security Hubの露出／相関分析、CSPMの構成チェックは、それぞれ目的が異なります。すでに利用しているサービスのカバレッジを確認し、ネットワーク、アプライアンス、アプリケーションの記録を時刻とリソースIDで相関させてください。サービスの詳細は[EKSのセキュリティ対策](./06-eks-security-best-practices.md)を参照してください。

### 2026年12月の更新: findingの優先順位付けに使うランタイムのコンテキスト

Security Hub、Inspector、GuardDutyの以下の変更は、どの検知や脆弱性に先に対処するかの判断に役立ちます。これらは優先順位付けのシグナルであり、侵害や安全性を証明するものではありません。

| 変更 | 追加される内容 | 本章での用途 | 制限事項 |
|---|---|---|---|
| [Runtime Monitoring向けGuardDutyオプション検知ルール](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-runtime-optional-detection-rules/)（2026-10-19） | ある環境では日常的でも別の環境では不審となるプロセス、ファイル、ネットワークアクティビティに関する50を超えるルール。例として、sudoersファイルの変更や監査ログの無効化がある。EC2インスタンス、Amazon EKS、Amazon ECS（EC2とFargateの両方）を対象とし、新たな`CredentialAccess:Runtime/SensitiveFileRead`および`Exfiltration:Runtime/SuspiciousCommand`を含む13種類のfindingがMITRE ATT&CKに対応付けられている | 「コントローラーの侵害に続くSecretへのアクセス」の行に関連し、ingressコントローラーとアドミッションコントローラーを実行するノードで、機密ファイルの読み取りと不審なコマンドに関するルールを評価する | [ドライラン](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html)ではCloudWatchメトリクスが出力されますが、findingは生成されず、14日後に期限切れとなります。ノードにはRuntime Monitoringのカバレッジが必要です（[ランタイムセキュリティ](./08-runtime-security.md)） |
| [Security HubがEC2上で実行中の脆弱なソフトウェアを検出](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-detects-vulnerable-software/)（2026-11-16） | 「既知の脆弱性があるソフトウェアをEC2インスタンスが実行している」という露出特性。同じ脆弱性でも、実行されていないソフトウェアの場合より高く評価される。GuardDuty Runtime MonitoringとInspector VM Scannerを相関させる | EC2上のEKSワーカーノードにパッチを適用する順序 | 対象はEC2インスタンスのみ。また、両方のデータソースが存在する場合に限る |
| [ECRおよびEC2を対象としたInspectorのランタイム到達可能性](https://aws.amazon.com/about-aws/whats-new/2026/11/inspector-runtime-reachability/)（2026-11-23） | コンテナイメージ: 脆弱なパッケージが`WORKDIR`、`ENTRYPOINT`、`CMD`で定義されたパス内にあるかどうか。EC2: 最新のスキャンで、そのパッケージが実行中のプロセスとして観測されたかどうか（エージェントベースのInspector VM Scanner） | EKSワークロードのイメージ修正の順序を決める。[イメージセキュリティ](./07-image-security.md)を参照 | イメージの「到達可能性の可能性あり」は、配置に基づくヒューリスティックです。新しいfindingに先に適用され、既存のfindingにも時間をかけて反映されます |
| [Security Hubがインストール済みソフトウェアと使用状況からリソースの重要度を推定](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-resource-criticality/)（2026-11-17） | 露出の優先順位付けに使う重要度のシグナルとして、タグや名前に加えて、インストール済みソフトウェアとリソースの使用状況を利用する | 露出リストで重要度がUnknownのままのリソースを減らす | 重要度は推定値です。ビジネスが依存するリソースについては確認してください |
| [Security HubのSBOMインベントリ](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-sbom-inventory/)（2026-11-06） | EC2インスタンス、ECRイメージ、Lambda関数についてInspectorが生成するSBOMから構築される組織全体のパッケージインベントリ。アカウントとリージョンで絞り込め、APIから照会できる | 第6節の分類ステップで「影響を受けるパッケージはどこにインストールされているか」を確認する | Inspectorが有効な場合にのみ情報が登録される。Inspectorがスキャンしないリソースは含まれない |

## 6. 侵害が疑われる場合の対応

NIST SP 800-61r3は、検知、対応、復旧をより広範なリスク管理に結び付けています。以下のアプライアンス／EKS対応手順は、このガイドで提案する運用手順です。[S08]

1. **分類する**: 影響を受けた製品、ブランチ、機能、公開状況、調査範囲を特定します。脆弱性のある資産と、侵害の証拠がある資産を区別します。特定のパッケージを含むPodを探すには、[imageIDのダイジェストで検索](./19-image-package-records.md)してください。
2. **証拠を保全する**: UTC時刻、構成のリビジョン、管理者／VPNアカウント、認証／システム／脅威ログ、クラウド上の変更を記録します。封じ込めを遅らせると被害が拡大する場合は、証拠保全と並行して封じ込めを実施し、その判断を記録します。
3. **封じ込める**: コントロールプレーン、DNS、ログ記録、承認済みの復旧依存関係を特定しながら、影響を受けた管理経路とワークロードを制限します。
4. **アクセスを除去する**: 不正なアカウント、設定、ファイルシステムの変更について、ベンダーの手順に従います。必要に応じて、検証済みのイメージと正常な構成から再構築します。不審な設定を確認せずに復元しないでください。
5. **Secretを置き換える**: 露出状況に応じて、管理者／VPN／LDAP/AD/API／クラウドの認証情報、証明書、セッションを確認します。ファイアウォールのパスワードを1つ変更するだけでは不十分です。
6. **復旧を実証する**: 管理アクセスの拒否、正当な業務機能、無害なブロック用カナリア、エグレス、AZ障害、ログ収集を再テストします。
7. **改善する**: 原因、露出期間、例外、検知の遅延、変更権限を分析し、制御とプレイブックを更新します。

Fortinetは、侵害の兆候が確認された場合、システム／構成が侵害されたものとして扱い、構成を復元または監査し、接続された認証情報をローテーションすることを推奨しています。永続化の分析でも構成の確認が必要とされています。[S05] [S07]

### 2026年12月の更新: 修復計画とAWS Continuum

Security Hubの[修復計画](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-security-hub-remediation-plans/)（2026-10-01）は、過度に許容的なポリシーなど、共通の根本原因を持つ露出findingをまとめます。そのため、基礎となるリソースを1つ修正するだけで、複数の露出が解消または軽減されます。各計画にはCritical、High、Medium、Lowの優先度、影響評価、AWS CLI、Terraform、CloudFormation、Python、CDKの例を含む手順が記載されており、AIエージェントはAPIを通じて計画を読み取ることができます。修正をまとめる際は、ステップ7で活用してください。生成された変更を適用する前に、このガイドの前提と照合してください。インターネット向けロードバランサーを使用しない、コンピューティングリソースにパブリックIPを割り当てない、インバウンドに`0.0.0.0/0`または`::/0`を指定しない、という前提です。

AWS Continuumは、どのfindingが悪用可能かを検証し、レビュー手順を通じてパッチを提案します。脅威対応向けContinuumは、米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト）でゲート付きプレビュー中です（アジア太平洋（ソウル）は掲載されていません）。GuardDuty、CloudTrail、AWS Configのシグナルを調査します。[2026年12月1日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)によると、侵害されたIAM認証情報を隔離し、EC2インスタンスを分離できます。各対応タイプは、すべてのアクションを人が承認する学習モードから開始します。自動封じ込めを行っても、証拠の保全（ステップ2）やSecretの置き換え（ステップ5）が不要になるわけではありません。[AWS Continuum](./18-aws-continuum.md)を参照してください。

## 7. 導入の順序と完了基準

以下は調整可能な実施計画であり、ベンダーのSLAやインシデント修復期限ではありません。

| 段階 | 作業 | 完了の証拠 |
|---|---|---|
| 最初に実施 | パブリックな管理インターフェース、サポート終了したingress、積極的に悪用されているCVE、オリジンのバイパスを棚卸しする | 資産／露出／影響を受けるブランチ／責任者の記録と是正措置 |
| ステージ1 | WAFのログ記録／ルール、管理者変更の検知、Webhook／Podの境界を検証する | 許可／拒否の結果と有効なポリシーID |
| ステージ2 | アウトバウンド／VPC間の検査、Palo Alto／FortinetのPoC、対称なGWLB経路を検証する | リクエスト／レスポンスのキャプチャ、NATの配置、障害時のテスト |
| ステージ3 | 容量、アップグレード、復旧、例外のライフサイクルを確認する | SLOの測定値、復旧演習、レビュー済みの変更手順 |

ブロック率だけを使わないでください。**検査経路のカバレッジ、オリジンのバイパステスト、不正な管理者変更、ログの欠落、復旧時間、正当なトラフィックのエラー**を合わせて追跡してください。測定するまでは、パフォーマンスや可用性の数値を実績として示さないでください。

## 続けて学ぶ

- [WAF、エッジ、APIセキュリティ](./14-waf-edge-api-security.md)
- [Palo AltoとFortinetのNGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLBとGENEVEによる検査](./16-gwlb-geneve-inspection.md)
- [AWS Continuum](./18-aws-continuum.md)
- [章のクイズ](../quizzes/security/13-defense-in-depth-incident-response-quiz.md)

## 参考資料と調査の根拠

一次資料S01からS34は2026-10-15にアクセスしました。2026年12月の更新では、各項目に記載した参照先を引用しており、アクセス日は2026-12-15です。変更を行う前に、選択した製品／ブランチに関するアドバイザリと制約を再確認してください。

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S02: Kubernetes: ingress-nginxのサポート終了に関する声明][S02]
- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: FortiOSにおけるSSO悪用の分析][S05]
- [S06: CISA: 既知の悪用済み脆弱性カタログ][S06]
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
