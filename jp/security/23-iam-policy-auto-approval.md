# IAMポリシー変更を自動承認するための基準

> **re:Invent 2026シリーズ · 第8回**\
> **テスト環境**: ソウルリージョン、boto3 1.42.97、AWS CLI 2.35.11、Python 3.9\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

IAMポリシーの変更申請をすべて人がレビューすると遅延が生じ、レビューを一切しなければリスクになります。このページでは、IAM Access Analyzerによるポリシー適用前のチェックを組み合わせ、**事前承認済みの範囲内の変更だけを自動承認**し、それ以外は人に回す方法を紹介します。

## 1. 背景：Netflixの事例

re:Invent 2026の[IND379セッション](https://youtu.be/VZPGkBVRnzA)では、AWSアカウント1,400個、IAMロール40,000個、クラウドセキュリティ管理者10人について説明されています（自動字幕で確認）。開発者はJSONではなく**意図**を記述し、ツールがそれをポリシーに変換して、管理者が定義した低リスクポリシーと`CheckNoNewAccess`で比較します。講演によると、新しいロールの70%は追加の申請が不要で、残りの30%のうち24%は自動承認、76%はレビューとなります。この比率は大きく変動します。以下のサンプルはその手法を再現したものではありません。講演で紹介されたチェックは1つだけで、残りはここで追加したものです。

## 2. ポリシー適用前のチェックAPI

| 質問 | API | 料金 |
|---|---|---|
| 文法とベストプラクティス | `ValidatePolicy` | 無料 |
| 参照ポリシーにないアクセスがあるか？ | `CheckNoNewAccess` | 1回あたり$0.002 |
| 禁止アクションまたは重要リソースへのアクセスが許可されているか？ | `CheckAccessNotGranted` | 1回あたり$0.002 |
| パブリックアクセスが許可されているか？ | `CheckNoPublicAccess` | 1回あたり$0.002 |

カスタムチェックは文字列を比較するのではなく、[ポリシーを論理式に変換](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)します。ステートメントの並び替えは同じポリシーとして扱われ、スコープを広げるワイルドカード1つは新たなアクセスと見なされます。また、まれに発生する難しいケースでは、合格ではなく不合格と判定されます。

API呼び出しで確認した制約：`CheckAccessNotGranted`の`access`には項目を1つしか指定できないため、禁止アクションと重要リソースは別々に呼び出す必要があります。`CheckNoNewAccess`の参照ポリシーは空にできません。`policyType`は、アイデンティティポリシーでは`IDENTITY_POLICY`、バケットポリシーと信頼ポリシーでは`RESOURCE_POLICY`です。

```python
allowed = document((listed(current) if current else []) + listed(low_risk))   # current policy + low-risk list
c.check_no_new_access(existingPolicyDocument=allowed, newPolicyDocument=proposed, policyType=policy_type(kind))
c.check_access_not_granted(policyDocument=proposed, policyType=policy_type(kind), access=[access])
c.check_no_public_access(policyDocument=proposed, resourceType=RESOURCE_TYPE[kind])
```

## 3. 判定結果の組み合わせ

```mermaid
flowchart TD
    C[current + proposed policy] --> V{ValidatePolicy<br/>fail?}
    V -- yes --> REJ[reject 20]
    V -- no --> B{forbidden/critical/public fail<br/>AND new access fail?}
    B -- yes --> REJ
    B -- no --> A{all required checks pass?}
    A -- yes --> OK[auto-approve 0]
    A -- no --> REV[human review 10]
```

```python
def decide(results):
    states = {n: r["state"] for n, r in results.items()}
    if states.get("validate") == "fail":
        return REJECT, ...
    blocked = [n for n in ("forbidden action", "critical resource", "public access") if states.get(n) == "fail"]
    if blocked and states.get("new access") == "fail":
        return REJECT, ...
    if "validate" in states and "new access" in states and all(s == "pass" for s in states.values()):
        return APPROVE, ...
    return REVIEW, ...
```

（ここでは状態名を翻訳しています。サンプルスクリプトでは韓国語のキーを使用しています。）承認にはすべての条件を満たす必要があり、**デフォルトでは人がレビューします**。禁止チェックに該当しても、新たなアクセスがなければ却下されません。そのため、すでに存在する権限だけを理由に却下されることはありません。`warn`も承認を妨げます。

### 削除されたDenyステートメントの個別チェック

ロールには複数のポリシーが付与される場合があるため、変更したドキュメントだけを比較すると、Denyを削除しても`PASS`になります。両方のドキュメントから`Deny`ステートメントだけを残し、同じ「すべてを許可する」ステートメントを先頭に付けて比較します。

```python
def denies_kept(c, kind, current, proposed):
    everything = {"Effect": "Allow", "Action": "sts:*" if kind == "trust" else "*"}
    if kind != "identity":
        everything["Principal"] = "*"
    if kind != "trust":
        everything["Resource"] = "*"
    def only_denies(doc):
        return document([everything] + [s for s in listed(doc) if s.get("Effect") == "Deny"])
    return no_new_access(c, kind, only_denies(current), only_denies(proposed))
```

同じDenyの削除は、通常の形式では`PASS`となり、この形式では`FAIL`となりました。これには有料呼び出しが1回追加で必要ですが、現在のポリシーにDenyがある場合に限って実行します。

## 4. 実験結果

架空の注文アプリに対する36件の変更（自動承認13件、レビュー12件、却下11件）について、期待される判定は、[測定前に確定した](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/iam-policy-auto-approval/plan.md)チームのルールに基づいています。また、37件の権限に関する事実をIAMポリシーシミュレーターで個別に確認しました。各変更を5回ずつ判定し、結果はすべて一致しました。

- 低リスクリスト自体がIAMポリシーです（条件も含みます）。禁止リストには16個のアクションと3個のリソースが記載されています。
- `ValidatePolicy`だけで承認すると、停止すべき23件のうち19件が自動承認されます。すべてに対する`s3:*`やパブリックなバケットポリシーに対して、セキュリティ上の警告は出ませんでした。「警告なし」は「安全」を意味しません。
- 低リスクの参照ポリシーに対する`CheckNoNewAccess`では、4件を見逃しました（Denyの削除が2件、ドキュメントだけでは判定不能なものが2件）。
- 5つのチェックを組み合わせると、36件中31件が正しく判定されました。誤って承認された2件は、ドキュメントだけでは判断できないケース（制限事項を参照）でした。2件は過剰にブロックされ、1件は却下ではなくレビューに回されました。ドキュメントだけで判定できる34件では、誤った承認はありませんでした。
- 禁止リストにない権限は**合格**します。低リスクリストにない権限は**人によるレビュー**に回されます。たとえば、本番環境のLambdaコードを変更する権限が該当します。
- 組み合わせたチェックの所要時間は中央値0.24秒（0.10～0.55秒）、変更1件あたりの平均費用は$0.0063でした。

過剰にブロックされた2件は、`s3:ListAllMyBuckets`（`Resource: *`に重要リソースが含まれると判定されたようです）と、ポリシーに残っていたKMSキー削除権限（`CheckAccessNotGranted`は変更箇所だけでなくドキュメント全体を確認します）です。どちらも却下ではなくレビューに回されました。リポジトリ条件のないGitHub OIDC信頼ポリシー（期待値：却下）は、`CheckNoPublicAccess`が`InvalidParameterException`を返したため、レビューに回されました。

### どのチェックでも判断できないこと

同じドキュメントでも、たとえばレポート用バケットに顧客の連絡先情報が保存され始めた場合など、正しい判定が異なることがあります。

- その権限が業務上必要か、またバケットに現在何が保存されているか
- ほかに付与されているポリシー（APIが確認できるのは、渡されたものだけです）
- 組織やアカウントの条件：[ドキュメント](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)によると、`aws:PrincipalOrgID`や`aws:PrincipalAccount`の値は比較できないため、サンプルではそのような変更をレビューに回します
- `PassRole`の対象に付与されている権限の範囲

## 5. 失敗が合格扱いにならないようにする

`PASS`または`FAIL`だけを受け入れ、例外や期限（全体で15秒）までに回答が得られなかったチェックはすべて`error`として記録します。**22種類の失敗状況（不正な認証情報、接続不能なエンドポイント、403、429、500、応答なし、不明な回答）が発生しましたが、自動承認は0件でした。**

| 失敗 | 判定までの時間 |
|---|---|
| 403、不明または空の回答 | 0.3秒 |
| 429 | 7.9秒、8.7秒 |
| 500 | 5.6秒、9.6秒 |
| 接続拒否 | 11.7秒、12.1秒 |

SDKの再試行設定には`retries={"total_max_attempts": 5, "mode": "standard"}`を使用します。重複したJSONキーを含むポリシーは、提案されたものなら却下され、現在のものならレビューに回されます。`Version`が`2012-10-17`以外の場合もレビューに回されます。

**スロットリング。** 最初の実行（2回試行）では、4件の変更を並行して確認した際、180件の判定のうち98件で、2回の試行とも`TooManyRequestsException`が発生しました（比較呼び出し900回分が混在しているため、これはサンプル単独の発生率ではありません）。有料の2つのチェックは毎秒最大5回まで成功し、毎秒8回では40回中5回が失敗しました（このアカウントで、それぞれ5秒間の実行を1回ずつ行った結果）。[クォータ表](https://docs.aws.amazon.com/general/latest/gr/access-analyzer.html)には、毎秒あたりの上限は記載されていません。変更が集中して到着する場合は、リクエストをキューに入れてください。

## 6. 実行方法

必要な権限：`access-analyzer:ValidatePolicy`、`CheckNoNewAccess`、`CheckAccessNotGranted`、`CheckNoPublicAccess`（適用例では、これらに加えて`iam:GetRolePolicy`と`iam:PutRolePolicy`も必要です）。

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/iam-policy-auto-approval
cd assets/data/iam-policy-auto-approval && export AWS_DEFAULT_REGION=ap-northeast-2
jq .current cases/A01.json > current.json
python3 scripts/make_policy.py intents/A01.json --current current.json > proposed.json
python3 scripts/check_policy.py --type identity --current current.json --proposed proposed.json
```

終了コード：承認は0、レビューは10、却下は20です。適用するのは、**承認されたものと完全に同一のファイルだけ**にしてください。

```bash
# ROLE: role name, W: temporary folder
ROLE=<role-name>; W=$(mktemp -d)
aws iam get-role-policy --role-name $ROLE --policy-name app --query PolicyDocument --output json > "$W/current.json"
python3 scripts/make_policy.py intents/A01.json --current "$W/current.json" > "$W/proposed.json"
if python3 scripts/check_policy.py --type identity --current "$W/current.json" --proposed "$W/proposed.json"; then
  aws iam put-role-policy --role-name $ROLE --policy-name app --policy-document "file://$W/proposed.json"
fi
```

CLIの`check-no-new-access`が`PASS`を返しただけで承認しないでください。Denyの削除もこのコマンドでは合格します。

## 7. 導入の順序と管理策

この順序は推奨であり、測定結果ではありません。

1. 短い低リスクリストから始めます（内容を安全に変更できるバケットの読み取り、アプリ独自のメトリクスなど）。
2. 最初は記録だけを行い、人の判定と比較します。
3. 常に合格するレビュー申請を収集し、リストに追加する候補にします。
4. Denyの削除と信頼ポリシーの自動承認は、最後に追加します。

低リスクリストとチェック用スクリプトは、申請者が編集できない**保護されたブランチ**から取得し、現在のポリシーはIAMから読み取ってください。チェック後にファイルまたはポリシーが変更された場合は、再度チェックしてください。

## 測定の範囲と制限事項

36件の変更、ルール、ツールをすべて1人で作成したため、この結果が示すのは、**各チェックがどの種類の変更を見逃すかであり、実環境での精度ではありません**。8件のバケットポリシーおよび信頼ポリシーの動作、失敗またはスロットリングされた呼び出しの課金、ほかのリージョンやアカウントにおける制限は検証していません。測定中に再試行回数を増やし、`Version`の処理を追加しました。また、測定後に組織・アカウント条件のルールを追加しました（36件の判定結果に変化はありません）。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/iam-policy-auto-approval/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/iam-policy-auto-approval)
- [CheckNoNewAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoNewAccess.html) · [CheckAccessNotGranted](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckAccessNotGranted.html) · [CheckNoPublicAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoPublicAccess.html) · [ValidatePolicy](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_ValidatePolicy.html) · [料金](https://aws.amazon.com/iam/access-analyzer/pricing/)
- [Kubernetesの認証と認可](./02-kubernetes-auth-authz.md) · [クイズ](../quizzes/security/23-iam-policy-auto-approval-quiz.md)
