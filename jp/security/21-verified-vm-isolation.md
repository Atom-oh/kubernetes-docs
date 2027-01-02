# 形式検証済みVM分離の保証範囲

> **re:Invent 2026シリーズ · 第5回**\
> **テスト環境**: Verus 0.2026.12.20、Rust 1.100.1、arm64 Linux上のUbuntu 24.04コンテナ\
> **最終更新日**: 2026年12月28日

AWS Nitro Isolation Engineは、VM分離について機械検査済みの証明を持つコンポーネントとして発表されています。このページでは、その証明が**どの仕様を、どのモデル上で、どの前提のもとに**保証するのかを説明します。Verusで証明した小さなRustモデルを使い、形式検証が不十分になり得る3つのケースを示します。

このページではエンジンをテストしていません。以下の実験結果は、Nitro Isolation Engineが安全であることも、安全でないことも示す証拠ではありません。

## 1. Nitro Isolation Engineの位置づけ

Nitro Isolation Engineは、ハイパーバイザーのVM分離部分を担うRustプログラムです。ハイパーバイザーの残りの部分はゲストメモリに直接アクセスせず、定義されたハイパーコールを介してエンジンに要求します。AWSによると、同エンジンはre:Invent 2025で初めて発表され、[2026年6月11日以降、すべてのGraviton5インスタンスで利用可能](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/)になっています。

```mermaid
flowchart TB
    VMA[Guest VM A] --> HV
    VMB[Guest VM B] --> HV
    HV[Hypervisor<br/>scheduling, devices] -->|hypercall| NIE[Nitro Isolation Engine<br/>Rust: VM creation, vCPU, memory]
    NIE --> HW[Graviton5 hardware]
    PROOF[Isabelle/HOL proof<br/>over a µRust model] -. verifies .-> NIE
```

証明の規模は情報源の日付によって異なります。2025年12月の[TYPES発表](https://lists.seas.upenn.edu/pipermail/types-announce/2025/012222.html)では約26万行、2026年6月の[ホワイトペーパー](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)では約33万行です。これらは**モデルと証明**の行数であり、エンジンのコード量でも、保証の範囲でもありません。

## 2. 証明とテストの比較

| 観点 | ランダムテスト | 形式検証 |
|---|---|---|
| 対象範囲 | 実際に実行された入力 | モデル内のすべての入力 |
| 前提条件 | テスト設定が不具合の発生条件に到達する必要がある | モデルと前提が現実に合致している必要がある |
| 失敗の意味 | 反例が実行された | その性質が成り立つことを**示せなかった** |

ホワイトペーパーの例では、64ビット引数が3つある命令には2^192通りの入力があります。網羅的なテストは不可能ですが、証明では「任意の値」を一度に扱います。

## 3. 再現可能な小規模モデル

約90行のRustコードで、ハイパーバイザーがページをVMに割り当てて回収する様子をモデル化し、約110行の仕様と証明ヒントを加えています。`owner[p] == 0` のページは空きで、`vm + 1` はそのページが該当VMに属することを意味します。2つの性質は、ホワイトペーパーの**単一所有権**と**再利用前の消去**に対応しています。

```mermaid
sequenceDiagram
    participant A as VM A
    participant E as page allocator
    participant B as VM B
    A->>E: alloc(slot)
    E-->>A: zero-filled page p, owner[p]=A+1
    A->>E: write(p, secret)
    A->>E: release(slot)
    E->>E: scrub(p): zero every word
    E->>E: owner[p]=0
    B->>E: alloc(slot)
    E-->>B: page p (contents are 0)
```

割り当てが成功した場合の事後条件では、新しいページがゼロであることに加えて、**ほかのすべてのVMから見える内容が変わらないこと**も示します。

```rust
if ok {
    &&& valid(w, vm, slot)
    &&& !mapped(w, vm, slot)
    &&& w2 =~~= put(w, vm, slot, Some(zeros(words)))
}
```

単一所有権は、テーブル全体について全称量化された命題です。`forall`があるため、VMが4台でも256台でも、同じ証明が適用されます。

Verusは[関数を1つずつ検証します](https://verus-lang.github.io/verus/guide/requires_ensures.html)。`release`を検証するとき、`scrub`について参照するのはその本体ではなく`ensures`だけです。

```rust
pub fn release(&mut self, vm: usize, slot: usize) -> (ok: bool)
    requires old(self).inv(),
    ensures final(self).inv(), final(self).words == old(self).words, final(self).slots == old(self).slots,
        release_ok(old(self).world(), final(self).world(), vm, slot, ok),
{
    match self.lookup(vm, slot) {
        None => false,
        Some(p) => {
            self.scrub(p);
            self.table[vm][slot] = None;
            self.owner[p] = 0;
            true
        }
    }
}
```

ループも[個別に検証される](https://verus-lang.github.io/verus/guide/while.html)ため、`invariant`と、終了を示す`decreases`節が必要です。

### 実行方法

必要なのはgitとDockerだけです（イメージは約1 GB、AWSアカウントは不要です。x86では実行していません）。

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/verified-vm-isolation
cd assets/data/verified-vm-isolation/scripts
docker build -t page-proof .
docker run --rm -it page-proof
```

```text
$ verus --no-cheating src/main.rs
verification results:: 13 verified, 0 errors
$ patch -p1 < variants/01-bug.patch      # removes the scrub call in release()
$ verus src/main.rs
error: postcondition not satisfied
verification results:: 12 verified, 1 errors
```

`--no-cheating`は、検証せずに信頼するよう検証器に指示する`external_body`などのマーカーを拒否します。

## 4. 10種類の不具合を比較

不具合とテスト回数は[実行前に固定しました](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/verified-vm-isolation/plan.md)。テストには、値を均等に抽出する`uniform`と、0、最大値、255～257台のVMなど境界値を混ぜる`edge`を使いました。各操作の後、すべてのVMの状態を、別途作成した参照モデルと比較します。

- **7種類の不具合**は`uniform`でも検出され、検出までの操作数の中央値は19～2,102回でした（最も遅いケースは5,967回）。
- **不具合7**（下位32ビットだけを確認した後、消去をスキップする）: `edge`は即座に検出しましたが、`uniform`では検出できませんでした。
- **不具合8**（所有者番号を`u8`に格納するため、256番目のVMが未所有に見える）: 4台のVMに固定された`uniform`では到達できません（`edge`は255～257台のVMを含むラウンドを混ぜます）。
- **不具合9**（書き込み回数を`u8`に格納するため、256回後に0に戻る）: 200操作のラウンドでは到達できず、`uniform`を1ラウンドあたり5,000操作に延ばしても検出できませんでした。
- **証明は10種類すべてを拒否しました。** それぞれ10億回操作した場合、`uniform`は3種類、`edge`は1種類の不具合を検出できませんでした。

証明は、問題を引き起こす値を見つけるわけではありません。**成り立つことを示せない行**を報告します。

```text
error: invariant not satisfied before loop
  --> src/pages.rs:76:23
76 |             invariant me == vm + 1, *self == *old(self), self.inv(), p <= self.owner@.len(),
   |                       ^^^^^^^^^^^^
note: recommendation not met: value may be out of range of the target type …
73 |         let me = (vm + 1) as u8;
```

逆に、**証明の失敗が必ずしも不具合を意味するわけではありません。** ページを末尾から消去しても結果は同じですが、「先頭からi個のワードは0」という不変条件が当てはまらなくなるため、検証は失敗します。`invariant`と`decreases`の行を変更すれば通ります。コードを変更する際には、証明を最新の状態に保つコストがかかります。

## 5. 証明を通過しても情報が漏れる3つのケース

3つのバリアントはいずれも`13 verified, 0 errors`と報告します。

| 種類 | バリアント | `--no-cheating` | ランダムテスト、10億回の操作 |
|---|---|---|---|
| A. 仕様の欠落 | 割り当ての事後条件と不変条件から「ゼロで初期化済み」を削除し、その後スクラブも削除する | 通過 | 5つすべてのシードで両モードが検出（操作数16～88回） |
| B. 誤った信頼前提 | 16ワードが消去されると`external_body`で宣言し、実際には8ワードを消去する | **拒否** | 両方とも通過（その経路は実行されない） |
| C. モデル外のチャネル | 一度も書き込まれていないページのスクラブをスキップする | 通過 | 通過 |

**A. 仕様の欠落。** ツールが検査するのは、正確に記述された内容だけです。「ゼロで初期化済み」がなければ、新しいVMが前のVMのデータを読み取れるコードでも通過します。

```text
$ /tmp/A-spec-gap peek
VM 1이 새 페이지를 받음: true
VM 1이 읽은 내용: VM0-secret-key-0123456789-abcdef
```

プログラムは韓国語で「VM 1が新しいページを受け取った」と「VM 1が読み取った内容」を出力します。

**B. 信頼前提。** [`external_body`](https://verus-lang.github.io/verus/guide/reference-attributes.html)は本体を確認せずに契約を前提とし、デフォルトでは不一致があっても報告されません。テスト用ページは最大8ワードだったため、この経路は一度も呼び出されませんでした。`uniform`テストでページサイズだけを32ワードに増やすと、5つすべてのシードで141操作以内に検出できました。証明が前提とする内容をテストで補えるのは、**その設定で実際に該当コードが呼び出される場合に限られます**。

**C. タイミングチャネル。** モデルには時間がないため、時間に関する性質を表現できません。次の表は、256ページ（1 MiB）をクリーンアップする`destroy`呼び出しの所要時間から、VMがメモリに書き込んだかどうかを推測した結果です。各バリアントで25個のシードを使い、25,000回推測しました。

| コード | 正解数 |
|---|---|
| 書き込まれたページだけをスクラブする（C） | 24,999 / 25,000 |
| 常にスクラブする（正しい実装） | 12,824 / 25,000（51.3%） |

Cでは、何も書き込まれていない場合の呼び出し時間は約0.7µs、書き込まれている場合は通常約52µs（ときには90µs超）です。マシンではほかの処理も実行されていたため、意味があるのは2つの分布の分離だけで、絶対値ではありません。シードごとに再計算すると、正しいコードの正解率51.3%はt≈2.1です。実際に偏りがある可能性は高そうですが、強い証拠ではなく、原因も特定されていません。この測定は1つのプログラム内で行ったもので、VM間ではありません。

両方の性質を満たしていても、**それ以外の性質は個別に記述する必要があります**。ページが1つだけのとき、VM 0がVM 1に値を知らせるには「空きページなし」という応答だけで十分でした。また、解放時に`owner`をリセットしないコードは`13 verified`となりましたが、3回目の割り当て以降に失敗しました。

## 6. エンジンの文書に記載された前提と範囲

以下はAWSの文書を要約したものであり、独自に検証したものではありません（2026年12月27日確認）。

| 領域 | 文書に記載されていること | 緩和策（文書） |
|---|---|---|
| 仕様 | 意図と一致することを前提とする。許容される情報フローを広く記述しすぎると、証明は成り立っても保証は弱くなる | 開発チームと検証チームが仕様を共有し、非機密化項目を明示的に列挙する |
| 信頼前提 | Rustコンパイラー、Graviton5ハードウェア、ブートローダーとファームウェア、Isabelleカーネルとランタイム、手作業によるRust→µRust変換、簡略化されたページテーブルのビット配置 | コンパイラー、変換、ページテーブルについては、実際のバイナリのトレースをモデルと照合して再生する（ハードウェアについては一部のみ）。ブートローダーとファームウェアは正しいと仮定する |
| モデル外 | キャッシュ、分岐予測、投機的実行 | VMの実行中を除き、シークレットをエンジンのアドレス空間に置かない。L1キャッシュを共有しない |
| 範囲 | VMの作成と構成、vCPUとメモリの管理。一部のアボート処理。デバイス管理、仮想割り込み、ライブアップデート、移行は対象外。複数CPUでの並行実行はモデルに含まれない | 従来のテストとロック規則を用いる。ロックはIrisとVerusで別途証明される。モデル外のコードに誤りがあれば、証明が無効になる可能性は残る |

挙げられている性質は、機密性と完全性、機能的正しさ、実行時エラーの不在、メモリー安全性です。**可用性はその中に含まれていません。** 対象となる操作が終了し、ロックがデッドロックしないことは、「サーバーが決して停止しない」こととは異なります。ゲスト内の脆弱性やセキュリティグループの設定は、この証明とは無関係です。

ホワイトペーパーには、再利用前のスクラブが必ず行われ、新しい所有者はスクラブの完了前にページを参照できないと記載されています。この記述を文字どおりに解釈すると、すでにゼロのページもスキップされません。この文だけでは、証明された性質が「スクラブ処理が実行されること」なのか、「新しい所有者に見える内容がゼロであること」なのかは判断できません。後者の場合、Cのようなスキップ処理も通過する可能性があります（これは解釈です）。処理時間そのものを通じて情報が漏れるチャネルへの対処は、ホワイトペーパーでは見つかりませんでした。

## 7. 「形式検証済み」を確認するためのチェックリスト

1. どの性質が証明されたのか（機密性、メモリー安全性、機能的正しさなど）。
2. 範囲はどこまでか。残りはどのように検査されるのか。
3. 何を前提としているのか（コンパイラー、ハードウェア、証明ツール、手書きのモデル）。
4. モデルに含まれないチャネル（時間、キャッシュ、並行処理、リソース枯渇）を防ぐ仕組みは何か。
5. 実行中のコードは、証明されたコードなのか。ホワイトペーパーによれば、証明済みバージョンは起動時にリモートで確認され、ライブアップデートでは署名済みの記録が追加されます（アップデート機能自体は証明の範囲外です）。すべてのデプロイで再証明されるかどうかは、文書から確認できませんでした。
6. 第三者が検証できるのか。AWSは2026年6月、ソースコードと証明をレビュー可能にする**計画**を発表しましたが、実現したかどうかは確認できませんでした。証明に使われた[AutoCorrode](https://github.com/awslabs/AutoCorrode)ツールは公開されています。

## 測定範囲と限界

- 直接実行したもの: 24種類のコードバリアントの証明、不具合ごとに2種類のランダムテスト（5シード、シードごとに最大2億回の操作）、タイミング実験（バリアントごとに25,000回推測）。
- 後から追加したもの: 32ワードのページテスト、1ラウンド5,000操作のテスト、25シードを使ったタイミング測定の再実行（最初の5シードで得られた正しいコードの52.3%という値は使用していません）。
- モデルが対象とするのは、1台のCPUでの逐次実行のみです。複数CPU、デバイス、キャッシュは含みません。
- 未確認のもの: エンジンの実際の挙動と証明ファイル、x86での実行。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/verified-vm-isolation/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/verified-vm-isolation)
- [Nitro Isolation Engineの紹介](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/) · [ホワイトペーパー](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)
- [Amazon Science: 証明の構造](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) · [ITP 2026の概要](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2026.1)
- [Verusガイド](https://verus-lang.github.io/verus/guide/) · [Kani](https://model-checking.github.io/kani/)
- [カーネル共有コンテナ](../kernel/04-containers-share-kernel.md) · [クイズ](../quizzes/security/21-verified-vm-isolation-quiz.md)
