# systemdの自動起動とファイルの出所に関する原則クイズ

このクイズでは、コマンド出力を読み、自動的に起動するものとファイルの出所を見分ける練習をします。関連する行のみを示しており、`app`や`report`などの名前は架空のものです。

1. 再起動後にサーバーを確認したところ、`report.service`が毎日実行されています。最も可能性の高い理由は何ですか？

   ```text
   $ systemctl is-enabled report.service
   static
   $ systemctl list-timers
   NEXT                        LEFT  UNIT          ACTIVATES
   Sun 2026-12-27 03:00:00 UTC 9h    report.timer  report.service
   ```

   - A) `static`は常に有効という意味なので、起動のたびに実行される。
   - B) 起動時に開始され、それ以来ずっと停止せずに実行されている。
   - C) 時刻が来ると`report.timer`が`report.service`を開始する。
   - D) 出力が互いに矛盾しているので、systemdの設定が壊れている。

<details>
<summary>答えを見る</summary>

**答え: C) 時刻が来ると`report.timer`が`report.service`を開始する。**

**解説:**
`static`は、そのユニットに`[Install]`セクションがなく、有効化できないことを意味します。そのユニットが実行されないという意味ではありません。タイマー、ソケット、または別のユニットが起動することがあります。自動起動エントリーを探すときに`enabled`のサービスだけを見ると、このようなものを見落とします。

</details>

2. パッケージの更新で`/usr/lib/systemd/system/app.service`に新しい設定が追加されました。再起動後も、サービスは古い設定で動作しています。なぜでしょうか？

   ```text
   $ systemctl show app.service -p FragmentPath -p DropInPaths
   FragmentPath=/etc/systemd/system/app.service
   DropInPaths=
   $ rpm -V app
   $ rpm -qf /etc/systemd/system/app.service
   file /etc/systemd/system/app.service is not owned by any package
   ```

   - A) `/etc`にある同名のユニットだけが読み込まれる。
   - B) `rpm -V`が何も出力しなかったので、パッケージは正しくインストールされていない。
   - C) systemdは2つのファイルをマージし、重複する箇所では`/usr/lib`の値を使う。
   - D) ユニットファイルを変更したら、必ずサーバーを再起動する必要がある。

<details>
<summary>答えを見る</summary>

**答え: A) `/etc`にある同名のユニットだけが読み込まれる。**

**解説:**
`FragmentPath`は実際に読み込まれたファイルです。同じ名前の場合は`/etc`が優先され、`/usr/lib`にあるファイルは読み込まれません。マージされるのはドロップインです。`rpm -V`が何も出力しないのは、パッケージのファイルに変更がないという意味にすぎず、それらが使用されているという意味ではありません。

</details>

3. Debian 13サーバーで、サービスが呼び出すシェルの出所を確認しました。正しい解釈はどれですか？

   ```text
   $ dpkg -S /bin/bash
   dpkg-query: no path found matching pattern /bin/bash
   $ realpath /bin/bash
   /usr/bin/bash
   ```

   - A) `bash`はパッケージ以外から入手されたので、誰かが差し替えたということだ。
   - B) dpkgの記録が破損しているため、再構築しなければならない。
   - C) `bash`はインストールされていない。
   - D) まだ判断できない。解決後のパスを指定して、もう一度確認する。

<details>
<summary>答えを見る</summary>

**答え: D) まだ判断できない。解決後のパスを指定して、もう一度確認する。**

**解説:**
dpkgは、記録されているとおりのパスを検索します。このディストリビューションでは、`bash`パッケージがファイルを`/usr/bin/bash`として記録しているため、`/bin/bash`は見つかりません。「該当なし」となった場合は、まずパスを解決してから検索したかを確認してください。

</details>

4. サーバーの自動起動エントリーを確認しています。同僚が「サービスに関する行が`rpm -Va`にないので、新しいサービスは追加されていない」と言っています。どう答えるのが正しいでしょうか？
   - A) そのとおり。`rpm -Va`はディスク上のすべてのファイルを記録と比較する。
   - B) 違います。新たに追加されたファイルは`rpm -Va`には表示されません。
   - C) そのとおりだが、さらに`dpkg -V`も実行すれば、より確実になる。
   - D) 違います。`rpm -Va`はユニットなどの設定ファイルを確認しない。

<details>
<summary>答えを見る</summary>

**答え: B) 違います。新たに追加されたファイルは`rpm -Va`には表示されません。**

**解説:**
内容の確認では、パッケージがインストールしたファイルに変更がないかを調べます。どのパッケージもインストールしていないファイルは確認の対象ではないため、何も表示されません。`dpkg -V`にも同じ制限があります。パッケージがインストールしたユニットファイルも確認されます。`c`マークが付くのは、パッケージが設定ファイルとして登録したファイル（主に`/etc`内）のみで、通常ユニットには付きません。そのため、`c`の付いた行だけを確認しないでください。

</details>

5. 両方のファイルの出所を確認しました。次に何をすべきですか？

   ```text
   $ systemctl show app.service -p FragmentPath
   FragmentPath=/usr/lib/systemd/system/app.service
   $ rpm -qf /usr/lib/systemd/system/app.service /usr/sbin/appd
   app-1.4-2.x86_64
   app-1.4-2.x86_64
   $ rpm -V app
   S.5....T.    /usr/sbin/appd
   ```

   - A) どちらも`app`パッケージに属しているので、次に進む。
   - B) ユニットファイルが変更されているので、パッケージのバージョンに戻して再起動する。
   - C) 実行ファイルの内容が変更されているので、誰が変更したのかを調べる。
   - D) `T`があるので、時刻だけが変更されており、内容は同じだ。

<details>
<summary>答えを見る</summary>

**答え: C) 実行ファイルの内容が変更されているので、誰が変更したのかを調べる。**

**解説:**
`5`は内容のフィンガープリントが異なることを示し、`S`はサイズが異なることを示します。所有者だけを調べると問題はないように見え、ユニットだけを確認しても同じです。それぞれについて両方の確認を行った場合にのみ、この状態が明らかになります。正当な手動置換の可能性もあるため、まずは原因を調べてください。

</details>

6. 同僚が見慣れないサービスの実行ファイルを調べ、「`bash`パッケージに含まれる通常のファイルなので、問題ない」と結論づけました。何を見落としていたのでしょうか？

   ```text
   $ systemctl cat helper.service
   # /etc/systemd/system/helper.service
   [Service]
   ExecStart=/usr/bin/bash /opt/helper/run.sh
   $ rpm -qf /usr/bin/bash
   bash-5.2.15-1.amzn2023.0.2.x86_64
   ```

   - A) `bash`が最新バージョンかどうか。
   - B) ユニットファイルと`/opt/helper/run.sh`を確認していない。
   - C) 何も見落としていない。実行されるプログラムは`bash`だけだ。
   - D) `bash`を呼び出すサービスはすべて悪意のあるものなので、すぐに削除すべきだった。

<details>
<summary>答えを見る</summary>

**答え: B) ユニットファイルと`/opt/helper/run.sh`を確認していない。**

**解説:**
`ExecStart`の最初の語は、スクリプトを読み込むプログラムにすぎません。渡されるファイルについても確認する必要があります。多くの正常なサービスがシェル経由でスクリプトを呼び出します（kindノード上のkubeletも同様です）。その事実だけでは、悪意がある証拠にはなりません。

</details>

7. ノードを確認する自動化ツールが次の結果を報告し、「パッケージに含まれていないサービスを削除しますか？」と尋ねています。どうすべきですか？

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) パッケージ外の実行ファイルは侵害の証拠なので、削除する。
   - B) 削除しない。ノードイメージに由来するものか確認する。
   - C) 削除して、`rpm`でkubeletを再インストールする。そうすれば同じ状態になる。
   - D) 警告を消すため、2つのファイルを`rpm`の記録に追加する。

<details>
<summary>答えを見る</summary>

**答え: B) 削除しない。ノードイメージに由来するものか確認する。**

**解説:**
「パッケージに含まれていない」とは、そのファイルを誰が配置したのか、パッケージの記録からは分からないという意味です。同じイメージを使った新しいノードと比較し、イメージのビルド方法に関する記録も確認してください。EKS用のAmazon Linux 2023イメージやkindノードでは、kubeletは実際にパッケージ外にあります。kubeletがなければ、ノードはPodを実行できません。一方で、名前が`kubelet`であることだけでは正常だと証明できないため、出所を確認してください。

</details>

8. あるノードに見慣れないプログラムが2つありました。同じAMIとユーザーデータを使う新しいノードに置き換えたところ、次のようになりました。最も適切な説明はどれですか？

   | | 旧ノード | 新ノード |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | 存在、実行中 | なし |
   | `agent-y`コンテナ | 実行中 | 実行中 |

   - A) `agent-y`を起動する設定が、旧ノードのディスク外のどこかに存在する。
   - B) 置き換えがまだ完了していないため、旧ノードのコンテナが新ノードに移動した。
   - C) `agent-y`もsystemdユニットなので、新ノードの`/etc/systemd/system`を確認する。
   - D) どちらも解決済みだ。`agent-y`はまもなく消える。

<details>
<summary>答えを見る</summary>

**答え: A) `agent-y`を起動する設定が、旧ノードのディスク外のどこかに存在する。**

**解説:**
ノードを置き換えると、`sync-x`のように、そのノードのディスク上にしかなかったものは失われます。クラスターのAPIサーバーにあるDaemonSetは、新しいノードにもPodを作成します。`kubectl get daemonsets -A`で確認してください。クラスター内に見つからなければ、ユーザーデータやAMIがコンテナを起動している可能性もあるため、そちらを確認します。`sync-x`が消えたからといって、問題が終わったわけではありません。どのように入り込んだのか分からなければ、また現れる可能性があります。

</details>

9. ユーザー`dev`のホームディレクトリに`~/.config/systemd/user/notify.service`があり、そのユーザーのユニットとして有効化されています。サーバーは再起動されましたが、まだ誰もログインしていません。この状態について正しい記述はどれですか？

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `systemctl`の一覧にないため、`notify.service`は実行されない。
   - B) 他のユーザーユニットと同様に、`dev`がログインしてから実行される。
   - C) rootで実行した`systemctl`にも表示されないので、ファイルの配置先が間違っている。
   - D) `dev`がログインしていなくても、起動時に実行された。

<details>
<summary>答えを見る</summary>

**答え: D) `dev`がログインしていなくても、起動時に実行された。**

**解説:**
`/var/lib/systemd/linger`には、lingerが有効なユーザーの名前が記録されています。そのようなユーザーのsystemdインスタンスは起動時に開始され、ユーザーユニットも開始します。デフォルトでは、`systemctl`が応答するのはシステムユニットについてのみなので、rootで実行してもユーザーユニットは表示されません。ホームディレクトリ内のユニットファイルは、別途確認してください。

</details>

10. サーバー上で、`backup-x`という見慣れないプログラムが5分ごとに実行されています。実行中にPIDを指定して確認しました。次にどこを調べますか？

    ```text
    $ systemctl status 2417
    ● cron.service - Regular background program processing daemon
         CGroup: /system.slice/cron.service
                 ├─ 611 /usr/sbin/cron -f
                 ├─2415 /usr/sbin/CRON -f
                 └─2417 /opt/backup-x/run
    $ dpkg -S /usr/lib/systemd/system/cron.service /usr/sbin/cron
    cron: /usr/lib/systemd/system/cron.service
    cron: /usr/sbin/cron
    ```

    - A) `systemctl list-timers`。5分ごとに実行されているので、タイマーがあるはずだ。
    - B) どこも調べる必要はない。ユニットも実行ファイルもパッケージに含まれているので、これは正常だ。
    - C) `/etc/crontab`、`/etc/cron.d/`、およびユーザーごとのcrontab。
    - D) `systemctl cat cron.service`の`ExecStart`。そこに`backup-x`が書かれている。

<details>
<summary>答えを見る</summary>

**答え: C) `/etc/crontab`、`/etc/cron.d/`、およびユーザーごとのcrontab。**

**解説:**
systemdが把握しているのは、cronというサービスだけです。`backup-x`を5分ごとに実行するよう指示する行は、cronが読み込むファイルにあります。cron自体がパッケージ由来の通常のプログラムであっても、それらのファイルに誰かが何を書いたかを確認する必要があります。その後、その行を含むファイルと`/opt/backup-x/run`それぞれの出所を調べてください。

</details>

## 関連ドキュメント

- [systemdの自動起動とファイルの出所に関する原則](../../basics/07-systemd-autostart-file-origin.md)
- [systemdの自動起動とファイルの出所に関するラボ](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
