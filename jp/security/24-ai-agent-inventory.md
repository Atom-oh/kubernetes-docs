# AIエージェントのインベントリと所有者管理

> **re:Invent 2026シリーズ · 第9回**\
> **テスト環境**: 東京リージョン（ソウルはサポート対象のAgent Registryリージョンではありません）、Amazon Nova 2 Liteおよびgpt-oss-20b、AWS CLI 2.44.8、boto3 1.45.8\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

「組織内で稼働しているAIエージェントの数と、それぞれの所有者は誰か」という問いに答えるには、**自動検出されたレジストリ**と**呼び出し記録**を比較する必要があります。このページでは、両方のリストについて、既知の対象のうち何が含まれ、何が漏れているかに加え、所有者の管理と隔離について説明します。

## 1. エージェントの定義

モデルを1回呼び出して結果を返すだけの関数は、エージェントではありません。**モデルが次のアクション（ツール）を選択するループ**が必要です（re:Invent 2026のSEC398でも同じ基準を使用しています）。

```python
for turn in range(4):
    r = c.converse(modelId=MODEL, messages=msgs, toolConfig=tools, inferenceConfig={"maxTokens": 300})
    m = r["output"]["message"]; msgs.append(m)
    calls = [b["toolUse"] for b in m["content"] if "toolUse" in b]
    if not calls:
        return {"model_calls": turn + 1, "tool_calls": used}
    used += len(calls)
    msgs.append(...)   # append tool results and call again
```

CloudTrailでは、エージェントも単発の関数も`Converse`として記録されるため、**記録だけでは両者を区別できません**。

## 2. 2つのリストの網羅範囲

| | AWS Agent Registry | CloudTrail |
|---|---|---|
| 内容 | 登録済みおよび[自動検出](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)されたリソース（2026年8月31日GA） | モデルを呼び出したロール（Lambdaの場合は関数も含む） |
| 範囲 | サポート対象のリソースタイプのみ | `bedrock-runtime`上の`Converse`、`ConverseStream`、`InvokeModel`、`InvokeModelWithResponseStream`。セットアップなしで[90日間](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) |
| 漏れるもの | サポート対象外のLambda、サーバーのcronジョブなど | [双方向ストリーミングと非同期呼び出し](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html)、[`bedrock-mantle`](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-cloudtrail-mantle.html)（データイベント）、外部モデル |

```mermaid
flowchart LR
    R[Agent Registry] --> J{compare}
    T[CloudTrail records] --> J
    J --> A[calls only: unregistered]
    J --> B[both: registered]
    J --> C[registry only: never called or other path]
    J --> D[neither: ask people]
```

## 3. 結果

[判定基準を先に定めて](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-agent-inventory/plan.md)、エージェント10個と非エージェント3個（翻訳関数、MCPツールサーバー、Gateway）を構築しました。

- Registryにはエージェント10個のうち3個が表示され、CloudTrailには6個が表示され、両方を合わせると7個でした。CloudTrailだけで見つかった4個は未登録で、どちらにも表示されなかったものが3個ありました。
- Registryに表示されたのはAgentCore RuntimeとGatewayだけで、Runtimeには一度も呼び出されていないものも含まれていました。
- **自動作成されたすべてのレコードで、ownerフィールドは空でした**。タグや説明に記載した所有者情報は引き継がれませんでした。
- MCPツールサーバーは`recordType: AGENT`、`serverProtocol: MCP`として表示されました（仕様に記載。人が`MCP`に変更できます）。
- CloudTrailをロールだけでグループ化すると、エージェント6個が5行になります（2つの関数が同じロールを共有）。セッションと関数でもグループ化してください。

| 指標（中央値、最小～最大） | 時間 |
|---|---|
| Runtime作成からRegistryに表示されるまで（5回実施） | 77秒（35～145） |
| Runtime削除から表示が消えるまで（5回実施） | 93秒（23～134） |
| モデル呼び出しからCloudTrailに表示されるまで（対象7件、3ラウンド） | 85秒（30～110） |

自動検出を有効にする前から存在していた3つのリソースがすべて表示されるまで、**22分かかりました**（1回のみ観測）。有効化直後にリストが空でも、「存在しない」ことを意味しません。

## 4. 作成者の特定

`Converse`イベントから`userIdentity.sessionContext.sessionIssuer.userName`（ロール）と`userIdentity.inScopeOf.credentialsIssuedTo`（関数ARN）を読み取ります。

```bash
aws cloudtrail lookup-events --region ap-northeast-1 --no-paginate --max-results 1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=Converse \
  --query 'Events[0].CloudTrailEvent' --output text |
jq '{eventTime, eventName,
     role: .userIdentity.sessionContext.sessionIssuer.userName,
     function: .userIdentity.inScopeOf.credentialsIssuedTo,
     model: .requestParameters.modelId}'
```

AgentCore Runtimeのセッション名が`AgentCore-`で始まるというだけで信用しないでください（偽装できます）。`invokedBy == "bedrock-agentcore.amazonaws.com"`である`AssumeRole`レコードのロール、セッション名、発行時刻がすべて一致した場合にのみ、Runtimeの呼び出しとして数えてください。作成者は、90日間保持される`CreateFunction*`イベントから確認でき、デプロイツールにはツール名が表示されます。**作成者は最初に問い合わせる相手であり、必ずしも所有者とは限りません。**

## 5. 所有者の管理

Registryの`customMetadataSchemaConfiguration`の`defaultSchema`でownerを必須フィールドにすると、ownerが設定されていないレコードだけを一覧表示できます。

```json
{"type": "object",
 "properties": {"owner": {"type": "string"}, "source_arn": {"type": "string"}},
 "required": ["owner"]}
```

```bash
aws agent-registry-control update-registry-record --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID \
  --custom-metadata '{"optionalValue": {"owner": "audit-team"}}'

aws agent-registry-control list-registry-records --region ap-northeast-1 --registry-id $REGISTRY_ID \
  --query "registryRecords[?customMetadataSchemaComplianceStatus=='NON_COMPLIANT']"
```

自動検出されないLambda関数は、`create_registry_record`（`recordType="CUSTOM"`）、`submit_registry_record_for_approval`、`update_registry_record_status(status="APPROVED")`を使って登録します。登録者と承認者の権限は分離できます（未検証）。`provenance`を書き込むのはAWSだけです。`find-agents.py`は、人が入力した`source_arn`よりもAWSが書き込んだ値を優先します（Registry自体はこれを強制しません）。Lambdaにはこのような保護がないため、承認者はARNと所有者を確認してください。

## 6. 自分のアカウントで実行する

[find-agents.py](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)は読み取り専用で、Registryなしでも動作します。

```bash
python3 find-agents.py --region ap-northeast-1 --hours 24 --role-prefix re-09- \
  --registry-id $REGISTRY_ID --leavers leavers.txt
```

`--role-prefix`は実験用リソースに対象を限定します。実際に使う場合は、このオプションを外してください。`LookupEvents`は1ページあたり50件で[毎秒2回の呼び出し](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html)が可能です。そのため、イベントが100,000件あると、待ち時間だけで約18分かかります（計算値）。

推奨手順：(1) まずRegistryなしでリージョンごとに実行する（四半期ごとのジョブでは`--hours 2160`を指定）。(2) 各行について「モデルが次のアクションを選択するか」を確認する。(3) Registryを作成し、[自動検出](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection.html)を有効にする（Config recorderとサービスリンクロールが作成されます）。(4) 未登録の行に所有者を割り当てて承認する。(5) 毎月もう一度比較する。

### どちらのリストにも表示されないもの

| ケース | 見つけ方（ドキュメントまたは助言。未検証） |
|---|---|
| まだ呼び出されていない四半期ごとのジョブ | 対象期間を広げる。モデルの呼び出しを許可されたロールを確認する |
| `bedrock-mantle`の呼び出し | CloudTrailのデータイベントを有効にする（課金対象） |
| AWS外のモデル | 外部APIキーの台帳、請求書、アウトバウンドトラフィック |

他のアカウント、リージョン、クラウド、またはノートPC上のエージェントも対象外です。EKSは、Deployment自体にラベルが付いたDeploymentのみ[自動検出](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)されます（仕様に記載。未検証）。

```yaml
metadata:
  labels:
    agent-registry.amazonaws.com/workload-type: AGENT
```

## 7. 所有者不明のエージェントを隔離する

すぐに削除するのではなく、元に戻せる方法で停止してください。AgentCore Runtimeは[隔離](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-quarantining-records.html)をサポートしています。

```bash
aws agent-registry-control quarantine-registered-workload --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID --reason "owner lookup" \
  --query quarantineStatus --output text
```

| コマンドが応答した後（3回実施） | 観測結果 |
|---|---|
| 直後 | `QUARANTINING`。呼び出しは引き続き成功 |
| 6.8～7.2秒 | 新しい呼び出しが拒否される（`ValidationException: The agent runtime endpoint is not available for invocation.`） |
| 82～84秒 | ストリーミングの最後のチャンクとワーカースレッドの最後の書き込み |
| 263～266秒 | 状態が`QUARANTINED`になる |

- **進行中の処理は80秒以上続きました**。ドキュメントには、完全に有効になるまで5分以上かかる場合があると記載されています。状態と出力を確認してください。
- boto3では、切断されたストリームは**エラーなしで正常に完了したかのように終了**し、拒否理由にも隔離とは表示されません。呼び出し元に知らせてください。
- `StopRuntimeSession`では9.6～9.8秒でストリームが切断されましたが、同じセッションを再度呼び出すとすぐに応答しました（終了させるだけで、ブロックはしません）。
- **IAMロールの権限はそのまま残ります**。侵害が疑われる場合は、権限を取り消してください。隔離が機能するのは自動検出されたAgentCore Runtimeだけです。Lambdaについてドキュメントに記載された方法は[予約済み同時実行数を0にすること](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)です（未検証）。

## 測定範囲と制約

これは小規模なセットアップです。組織全体での自動検出、数百件のリソース、データイベント、その他のクラウドは検証していません。外部モデルはコード内の偽モデルで、cronジョブはワークステーションからロールを借りて模倣しました。`find-agents.py`はこの実験用に作成されたもので、他の環境で網羅性を保証するものではありません。[エージェント向けAWS Continuum](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)（限定プレビュー。ソウルと東京では利用不可）は検証していません。

## 参考資料

- [原文記事（韓国語）](https://blog.atomai.click/ai-agent-inventory/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)
- [Agent RegistryのGA](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-agent-registry-generally-available/) · [カスタムメタデータ](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-agent-registry-custom-metadata-registry-records/) · [サポート対象リージョン](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- [IAMポリシーの自動承認](./23-iam-policy-auto-approval.md) · [クイズ](../quizzes/security/24-ai-agent-inventory-quiz.md)
