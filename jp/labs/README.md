# ラボガイド


> **最終更新日**: 2026年12月26日

このセクションでは、Kubernetesや関連技術を実践的に学ぶためのラボガイドを紹介します。各ラボには、手順に沿った説明と検証方法が含まれているため、理論で学んだ内容を実際の環境で確認できます。

## ラボ一覧

| # | ラボ | 難易度 | 前提条件 |
|---|-----|------------|---------------|
| 1 | [Linux基礎ラボ](basics/01-linux-basics-lab.md) | 初級 | Linuxターミナルへのアクセス |
| 2 | [Linux応用スキルラボ](basics/02-linux-advanced-lab.md) | 初級 | Linux基礎を完了していること |
| 3 | [コンテナ技術ラボ](basics/03-container-technology-lab.md) | 初級 | Dockerがインストールされていること |
| 4 | [Podとワークロードのラボ](core/02-pods-and-workloads-lab.md) | 初級 | kubectl、K8sクラスター |
| 5 | [Serviceとネットワーキングのラボ](core/03-services-networking-lab.md) | 中級 | kubectl、K8sクラスター |
| 6 | [ストレージラボ](core/04-storage-lab.md) | 中級 | kubectl、K8sクラスター |
| 7 | [ConfigMapとSecretのラボ](core/05-configuration-secrets-lab.md) | 初級 | kubectl、K8sクラスター |
| 8 | [EKSクラスター作成ラボ](eks/01-eks-cluster-creation-lab.md) | 中級 | AWS CLI、eksctl |
| 9 | [可観測性E2E：シリーズの概要](observability/README.md) | 上級 | 承認済みのAWS環境、Helm、Python |
| 10 | [可観測性E2E：インフラストラクチャのセットアップ](observability/01-infrastructure-setup-lab.md) | 中級 | シリーズの概要を確認済みで、ネットワーキングの準備が完了していること |
| 11 | [可観測性E2E：可観測性スタック](observability/02-observability-stack-lab.md) | 上級 | パート1を完了していること |
| 12 | [可観測性E2E：MSAのデプロイとカナリア](observability/03-msa-deployment-lab.md) | 上級 | パート2を完了していること |
| 13 | [可観測性E2E：負荷テストとオートスケーリング](observability/04-load-testing-scaling-lab.md) | 中級 | パート3を完了していること |
| 14 | [可観測性E2E：アラートとAIOps](observability/05-alerting-aiops-lab.md) | 上級 | パート4を完了していること |
| 15 | [可観測性E2E：分散トレーシング分析](observability/06-distributed-tracing-lab.md) | 上級 | パート5を完了していること |
| 16 | [EKSワークロードIAM移行ラボ](security/17-eks-workload-identity-migration-lab.md) | 上級 | 既存のEKSクラスター、AWS CLI、kubectl、jq |
| 17 | [ConfigMapボリューム更新とファイル参照のラボ](kernel/05-configmap-volume-file-reference-lab.md) | 中級 | Docker、kind、kubectl |
| 18 | [SSH鍵交換、ホスト鍵、ユーザー鍵のラボ](networking/beginner/05-ssh-access-key-principles-lab.md) | 初級 | Docker |
| 19 | [インストール済みカーネルと実行中カーネルのラボ](kernel/06-installed-vs-running-kernel-lab.md) | 初級 | Docker、kind、kubectl |
| 20 | [イメージのパッケージ一覧とPodのラボ](security/19-image-package-records-lab.md) | 中級 | Docker、kind、kubectl、jq |
| 21 | [systemd自動起動とファイルの出所のラボ](basics/07-systemd-autostart-file-origin-lab.md) | 初級 | Docker、kind、kubectl |

## 推奨学習順序

1. **基礎ラボ** (1→2→3→18→21): Linuxとコンテナ技術を学びます。ラボ18では2つのコンテナ間のSSH接続を観察し、ラボ21ではkindノード内で自動起動するサービスと、それらのファイルの出所をたどります
2. **コアラボ** (4→19→7→17→5→6): Kubernetesのコアリソースを扱います。ラボ19ではPodとノードが共有するカーネルを確認し、ラボ17ではラボ7で行ったボリューム更新をinodeとファイルディスクリプターを通じて調べます
3. **EKSラボ** (8): 実際のクラウド環境でクラスターを運用します
4. **可観測性ラボ** (9→10→11→12→13→14→15): エンドツーエンドの可観測性スタックを構築して運用します
5. **セキュリティラボ** (20→16): ラボ20では、パッケージを含むイメージと、ローカルのkindクラスターで実行中のPodを関連付けます。ラボ16では、EKSワークロードのIAMをノードロールからIRSAおよびPod Identityに移行します

## ラボ環境のセットアップ

### ローカル環境（基礎／コンテナラボ向け）
- Linuxターミナル（WSL2、macOS Terminal、またはLinux）
- Docker DesktopまたはDocker Engine

### Kubernetes環境（コアラボ向け）
お使いのOS／CPUアーキテクチャに対応したツールをインストールし、各ラボのクラスター要件とバージョン要件に従ってください。Linux AMD64向けバイナリをmacOSやARMにそのままインストールしないでください。

```bash
kubectl version --client
kubectl config current-context
```

### AWS環境（EKSラボ向け）
- AWSアカウントと設定済みのAWS CLI
- eksctlがインストールされていること

## ラボのヒント

- まず各ラボの**前提条件**を確認してください
- コマンドを実行したら、**期待される出力**と比較して正しく動作しているか確認してください
- 行き詰まったら**ヒント**を使ってください
- ラボを完了したら、必ず**クリーンアップ**セクションのコマンドを実行してリソースを削除してください
