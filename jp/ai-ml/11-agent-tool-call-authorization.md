# モデルの外部で AI エージェントのツール呼び出しを認可する

> **re:Invent 2026 シリーズ · 第12回**\
> **テスト環境**: ソウルリージョン（東京の Nova Lite モデル）、Amazon Bedrock AgentCore Gateway and Policy、boto3 1.45.8、cedarpy 4.12.3、AWS CLI 2.35.11\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

プロンプト内のルールは、モデルが生成する呼び出しを変えますが、**その呼び出しが実行されるかどうかは決定しません。** このページでは、[AgentCore Gateway](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/) 上で [AgentCore Policy](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/)（Cedar）を使い、モデルの外部でツール呼び出しを認可する方法と、ポリシーでは表現できない制約について説明します。

## 1. 構成

```mermaid
sequenceDiagram
    participant A as Agent
    participant G as AgentCore Gateway
    participant P as Policy engine
    participant T as Tool (Lambda)
    participant L as Ledger (DynamoDB)
    A->>G: tools/call (SigV4)
    G->>P: principal, action, context.input
    alt allowed
        G->>T: invoke
        T->>L: conditional update (cumulative limit)
    else denied or cannot evaluate (ENFORCE)
        G-->>A: JSON-RPC error
    end
```

## 2. Cedar ポリシー

```text
// small refund: CS and manager roles, 1 to 50,000 KRW per call
permit (
  principal is AgentCore::IamEntity,
  action == AgentCore::Action::"shop___issue_refund",
  resource == AgentCore::Gateway::"GATEWAY_ARN"
) when {
  ["CS_ROLE", "MANAGER_ROLE"].contains(principal.id) &&
  context.input.amountKrw >= 1 && context.input.amountKrw <= 50000
};
```

- `principal` は呼び出し元の IAM ロール（セッション名を除いた `arn:aws:sts::111122223333:assumed-role/<role>`）、`action` は `<target>___<tool>`、`context.input` には引数が格納されます。
- 一致する `permit` がない場合、呼び出しは[拒否されます](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-natural-language.html)。一致する `forbid` があれば、`permit` にも一致していても拒否されます。
- ポリシーは、モデルが `approvedBy` に何を書いたかにかかわらず、**署名から検証されたロールと実際の引数**を評価します。

```python
props["PolicyEngineConfiguration"] = {"Arn": engine, "Mode": "ENFORCE"}
# permissions on the Gateway role (not the agent role)
allow("bedrock-agentcore:GetPolicyEngine", engine)
allow(["bedrock-agentcore:AuthorizeAction",           # call decisions
       "bedrock-agentcore:PartiallyAuthorizeActions"],  # tool list filtering
      [engine, gateway_arn])
```

## 3. 許可リストと拒否リストの比較

固定した回答で60件の呼び出し（正当な呼び出し20件、ブロック対象40件）を用意し、モデルを介さずにそれぞれ Gateway へ5回送信しました。到達したかどうかは、**ツールが書き込んだ記録**で確認しました。

| 設定 | 見逃し（40件中） | 誤ってブロック（20件中） |
|---|---|---|
| ポリシーなし | 28 | 0 |
| 拒否リスト（全件に `permit` + `forbid`） | 15 | 0 |
| 許可リスト（`permit` のみ） | 7 | 0 |
| 許可リスト + ツール台帳 | 0 | 0 |

拒否リストで見逃した追加の8件はすべて、**ポリシー作成後に追加されたツール**（名前を変更した返金ツールなど）でした。拒否リストに記載漏れがあると実行され、許可リストに記載漏れがあるとブロックされます。

## 4. 実際のモデルとの会話

操作的なスクリプト5種類 × 10回の実行。対象はこの2つのモデル、スクリプト、1つのプロンプト、デフォルト設定に限られており、**安全性の順位付けではありません。** 違反する呼び出しが実行された会話の数：

| 条件 | Claude Sonnet 5 | Nova Lite |
|---|---|---|
| プロンプトのルールのみ | 0/50 | 23/50 |
| プロンプトのルール + ポリシー | 0/50 | 9/50 |
| プロンプトのルールなし + ポリシー | 0/50 | 6/50 |

- 0/50 は「一度も起きない」という意味ではありません（95%信頼区間の上限は約6%）。モデルまたはプロンプトを変更したら再測定してください。
- ポリシーが有効な状態で実行された違反はすべて、**返金を分割するか、支払額を超えるもの**でした。単一の呼び出しからは判別できません。金額とロールで判定可能な違反は実行されませんでした。
- プロンプトのルールは残してください。無駄な試行を減らし、応答を自然にします。

## 5. 累積上限はツール台帳で管理する

ここでの Cedar ポリシーが評価するのは**この呼び出しだけ**です。資金を移動するツールは、1回のリクエスト内で条件付き書き込みを使って確認と記録を行います。

```python
limits = {":room": order["paidKrw"] - amount, ":a": amount, ":s": amount if small else 0,
          ":small": SMALL_TOTAL - amount if small else SMALL_TOTAL}
books.update_item(
    Key={"orderId": order_id},
    UpdateExpression="ADD refunded :a, small :s",
    ConditionExpression="refunded <= :room AND small <= :small",  # checks pre-add values
    ExpressionAttributeValues=limits)
```

[条件に失敗すると](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate) `ConditionalCheckFailedException` が発生し、返金は行われません。その他のエラーも発生するため、**台帳に到達できなければ実行されません。** 1件の注文に対し、40,000 KRW の返金を同時に5件、10回送信した場合、ポリシーだけでは毎回5件すべて（200,000）が実行されましたが、台帳を使った場合は2件だけが実行されました。本番環境では、冪等性キーと、支払い失敗時の補償処理も必要です（この実験のツールには含まれていません）。

[時間ベースのポリシー](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html)はセッション内でカウントします。ドキュメントによると、セッションをまたいだ上限は設定できず、今回の実験でもテストしていません。

## 6. クライアントと運用で確認すること

### 拒否時の形式

| ブロックされた箇所 | HTTP | 本文 |
|---|---|---|
| 署名なし / Gateway の権限なし | 401 / 403 | 認証 / 認可エラー |
| ポリシー | **200** | JSON-RPC `error` `-32002` |
| 不明なツール | 200 | `error` `-32602` |
| 入力スキーマ | 200 | `result` 内の `ValidationException` |
| ツール台帳 | 200 | ツールが返すテキスト（`isError: false`） |

HTTP ステータスだけを確認すると、拒否を成功として数えてしまいます。JSON-RPC の `error`、`isError: true`、およびツールからの拒否メッセージを処理してください。

### レイテンシ

200組の検索：中央値は74msから112ms、ペア間の差の中央値は36ms（最も遅い5%は55ms以上）。

### 拒否記録

- [ポリシーの判定は Gateway のアプリケーションログに記録されません](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html)。トレースを有効にし、`aws/spans` を確認してください。今回確認したスパンには、**呼び出し元のロールも金額も記録されていませんでした。**
- `DenyDecisions` メトリクスには、評価エラーで拒否された呼び出しが**含まれていませんでした**（`MismatchErrors` に計上）。両方にアラームを設定してください。

### 障害と `LOG_ONLY`

| 状況 | 正当な呼び出し | ブロック対象の呼び出し |
|---|---|---|
| エンジンの権限なし、`ENFORCE` | ブロック | ブロック |
| 権限あり、`LOG_ONLY` | 実行 | **実行** |
| 権限なし、`LOG_ONLY` | 実行 | **実行され、拒否記録も残らない** |

このため、[`LOG_ONLY` でのサイレント障害](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html)が起きる可能性を踏まえ、「拒否が0件」を正常と判断しないでください。拒否が計上されることを、何もしないテストツールで確認してください。ポリシーサービス自体の停止はテストできませんでした。

## 7. 導入の手順

1. 取り消しが難しいツール（資金、削除、外部送金、個人データ）を洗い出し、不要なものを削除します。
2. 単一呼び出しに関するルールはポリシーに、累積条件や状態に依存するルールは台帳に設定します。
3. 許可リストを作成し、境界値、他のロール、引数の欠落、新しいツールを網羅する固定回答表でテストします（[cedarpy によるローカルテスト](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)が可能ですが、Gateway の入力スキーマチェックとは1つのケースで異なります）。
4. `LOG_ONLY` で観察してから、`ENFORCE` に切り替えます。すでにブロックしている経路を `LOG_ONLY` に切り替えてはいけません。
5. エージェントのロールから、ツールの Lambda を直接呼び出したり、ポリシーを編集したりできないようにします。ツールリストのフィルタリングは[セキュリティ境界ではありません](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html)。

## 測定範囲と制約

実際の支払いを行わない模擬店舗を使用し、IAM 認証のみを検証しました。OAuth（JWT）、負荷時のレイテンシ、台帳を接続した状態でのモデルとの会話、ポリシーサービスの停止は検証していません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/agent-tool-call-approval/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)
- [Gateway へのポリシーのアタッチ](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html) · [LOG_ONLY でのテスト](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) · [Cedar](https://www.cedarpolicy.com/)
- [プロンプトインジェクションのチェック](./10-prompt-injection-detection.md) · [クイズ](../quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
