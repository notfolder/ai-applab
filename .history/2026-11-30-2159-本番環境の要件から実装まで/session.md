# セッションログ 6e1b0d1a

- セッション: `6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0`
- cwd: `/Users/notfolder/Documents/ai-applab`（branch: main）
- 期間: 2026-11-30 08:02 〜 2026-11-30 21:59
- Claude Code: 2.1.332
- 発言: ユーザー 56 / Claude 53 / ツール呼び出し 215
- 書き出し: 2026-11-30 21:59 JST

> ユーザー発言と Claude の本文は逐語。ツール呼び出しは `🔧` の 1 行に要約し、ツール結果・思考ブロックは含まない。

---
## 1. ユーザー（2026-11-30 08:02）

・運用もできる仕組みを基盤に入れる
　→ステージング、本番環境
これを検討し直したい

## 2. Claude

> 🔧 `Bash` Read backlog, ideas, and history list

> 🔧 `Bash` Check doc sizes and requirements headings

> 🔧 `Bash` Read first part of requirements

> 🔧 `Bash` Read rest of requirements

## 3. ユーザー（2026-11-30 08:02）

[Request interrupted by user]

## 4. ユーザー（2026-11-30 08:03）

isddの版をローカルと合わせてから検討したい

## 5. Claude

> 🔧 `Bash` Compare project and skill isdd versions

> 🔧 `Bash` Check skill version and GitHub extension rules

> 🔧 `Bash` Check git remote and read isdd-setup skill

> 🔧 `Bash` Show effective isdd settings for this project

> 🔧 `Bash` Show settings schema, issues, existing hooks

> 🔧 `Bash` Find how workflow can be disabled

> 🔧 `Bash` Read workflow resolution logic

> 🔧 `Bash` Check validation of workflow value

> 🔧 `Bash` Test disabling workflow in a scratch copy

## 6. ユーザー（2026-11-30 08:03）

github作業の決まり事を入れたい

## 7. Claude

> 🔧 `Skill`

> 🔧 `Bash` Read current isdd setup state

> 🔧 `Bash` Check design chapter 7 granularity and rules

Rules match (7 件). 既存の設定と同じ引数で v2.6.0 の導入スクリプトを実行します。

> 🔧 `Bash` Run isdd v2.6.0 setup script

> 🔧 `Bash` Run checker and review resulting changes

> 🔧 `Bash` Summarize checker warnings and completeness result

> 🔧 `Bash` Check backlog archive format

> 🔧 `Bash` Move the isdd upgrade item to the backlog archive

このプロジェクトの isdd をローカルと同じ v2.6.0 に上げ、GitHub の作業の決まりも入れました。チェックはすべて通っています。まだコミットはしていません。

## 変わったファイル

| ファイル | 変更 | 影響 |
|---|---|---|
| `scripts/isdd/VERSION` | v2.5.0 → v2.6.0 | 各 isdd スキルが「版が違う」と言わなくなる |
| `scripts/isdd/commit-msg` と `.git/hooks/commit-msg` | 新しく追加 | **以後、`#番号`（GitHub の issue 番号）の無いコミットは断られる**。マージと取り消しのコミットは通る |
| チェッカー 5 本、`check.sh`、`pre-commit`、`completeness.json` | v2.6.0 のものに置き換え | git の差分は無い。中身は前と同じ |
| `AGENTS.md`、`CLAUDE.md` の isdd の規則の部分 | 置き換え | git の差分は無い |
| `dependencies.json` | そのまま | 詳細設計書 7-4 の依存の規則 7 件と一致していることを確かめた |
| `.history/BACKLOG.md` | 「v2.6.0 に上げるかを決める」の項目を `BACKLOG-archive.md` へ移した | ― |

- 導入スクリプトには前回と同じ設定を渡しました。実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度はクラス単位、ソースのフォルダーは 7 つです。設定の出どころは、いまの `check.sh` と詳細設計書の 7-3・7-4 です。
- 応答が終わるたびに `check.sh` を実行するフックは、前から `.claude/settings.json` にあります。手で 1 回実行しても動きました。
- `check.sh` の結果:
  - 対応表: エラー 0 件、警告 0 件
  - 依存の規則: 合格
  - 受け入れ判定: E2E テスト 23 本がすべて合格し、要件 77 件が実装済み。残る 4 件は本番サーバーでの手動確認で、まだしていません
  - 実装完了チェック: 4 項目すべて通過
- 作業の決まりの設定は既定値のままです。新しい作業を始めると issue を自動で作り、`issue-{番号}-{短い名前}` のブランチで進め、最後にプルリクエストを作ります。マージは人がします。GitHub CLI にはログイン済みです。

## これから変わること

- **引き継ぎの保存も含めて、`main` への番号なしのコミットはすべて断られます。** 引き継ぎのコミットにも issue 番号が要ります。
- このリポジトリは公開なので、自動で作る issue も公開されます。issue に書くのは題、依頼の要約、確認の記録（日時、文書のパス、コミットの番号）だけです。要件定義書の中身は写しません。

## 確認事項

1 と 2 はどちらの答えにも左右されないので、「1A, 2A」のようにまとめて答えられます。

**1. 今回の版上げ（`VERSION` と `commit-msg` の追加、バックログの更新）をどうコミットしますか。** 新しいフックがあるので、番号なしではコミットできません。

| 案 | 内容 | 影響 |
|---|---|---|
| A | issue「isdd を v2.6.0 に上げ、GitHub の作業の決まりを入れる」を作り、そのブランチでコミットしてプルリクエストを出す | 決まりどおりに進む。マージは人がする |
| B | issue だけ作り、`main` に `#番号` 付きで直接コミットする | 早い。ただしブランチとプルリクエストの決まりは外れる |
| C | コミットせず残し、ステージングと本番の変更の issue のブランチでまとめてコミットする | issue が 1 つで済む。ただし別の話がそのコミットに混ざる |

おすすめ: A。ここで決まりどおりに一度回しておけば、次の大きな変更の前に issue、ブランチ、プルリクエストの流れを小さな差分で試せます。

**2. ステージングと本番の検討をどう始めますか。** 検討を isdd-spec の変更フローで始めると、その時点で issue を自動で作ります（設定値 `issue.create` が `auto`）。

| 案 | 内容 | 影響 |
|---|---|---|
| A | 自動のまま | 検討を始めた時点で、公開リポジトリに issue とブランチができる |
| B | 先に考え方の説明だけを受け、変更フローは後で始める | 要件の聞き取りに入るまで、issue もブランチも作らない |
| C | `issue.create` を `manual` にして、自分で作った issue の番号を伝える | issue の題と本文を自分で決められる |

おすすめ: B。最初の依頼は「検討し直したい」なので、まず説明に留めるのが決まりに合っています。前回は、開発兼検証環境と本番環境をそれぞれ同じ持ち主の別の環境にすると答えました。この前提から見直すなら、聞き取りより先に考え方を整理するほうが早いです。進めると決めた時点で、変更フローと issue を始めます。

## 8. ユーザー（2026-11-30 08:05）

1 A
2 B

## 9. Claude

> 🔧 `Bash` Create GitHub issue for the isdd upgrade

> 🔧 `Bash` Create branch, review staged diff, and commit

> 🔧 `Bash` Confirm commit result

> 🔧 `Bash` Push branch and open pull request

1A は終わりました（issue #1、プルリクエスト #2）。続けて 2B のステージングと本番の考え方を整理するため、要件定義書と前回の経緯を読みます。

> 🔧 `Bash` Read requirements first half

> 🔧 `Read` /Users/notfolder/Documents/ai-applab/docs/requirements.md

> 🔧 `Bash` Find earlier staging/production discussion

> 🔧 `Bash` Find staging/production discussion in session logs

> 🔧 `Bash` Read prior staging/production Q&A

> 🔧 `Bash` Check design facts relevant to prod environments

ステージングと本番について、前回決めた内容を読み直し、問題点と別の案を比べました。今回は説明だけで、文書は変えていません。

## 前回（2026-11-29）決めたこと

- **開発兼検証環境:** いまの「環境」。AI がアプリを作って直し、持ち主が確かめる場所です。
- **本番環境:** 同じ持ち主が持つ別の環境で、部門の人が使うアプリが動きます。イメージは今の環境と同じで、claudecodeui が入り、AI に運用を頼めます。
- **リリース:** 開発兼検証環境で確かめた版を、本番環境へ移して動かすことです。
- **監視:** 本番環境が止まったら、アプリの持ち主にメールで知らせます。
- **まだ決めていないこと:** 業務課題、見込み経営効果、メールサーバーの接続テストです。

## 前回の案の問題点

1. **本番環境の中で、AI がそのままコードを直せてしまいます。** 本番環境も自動モードで、特権付きの入れ子の Docker を持つためです。Claude Code の権限の設定でファイルの編集を禁じても、シェルのコマンドで書き換えられるので、完全には止められません。あるべき姿の「確かめた版だけを部門の人に出せる」が仕組みでは守られず、AI の振る舞い次第になります。
2. **常に動くコンテナの数がおよそ 2 倍になります。** 本番環境は止められないので、アプリ 1 つにつき claudecodeui、Claude Code、Docker のデーモンが常に動きます。環境 1 つの上限はメモリ 4GB です。いまの性能の前提は「同時に使うのは 4〜5 人」なので、20 人がそれぞれ本番を持つとこの前提が崩れます（claudecodeui が実際に使うメモリはまだ測っていません）。
3. **「1 つの環境 = 1 つのアプリ」との関係を決め直す必要があります。** 1 つのアプリに環境が 2 つになります。どの開発兼検証環境とどの本番環境が組なのかを基盤が知らないと、リリースの移し元と移し先も、通知を送る相手も決まりません。基盤のデータに「アプリ」を足すか、環境に組の相手を持たせることになります。
4. **リリースで移すものと、移してはいけないものが決まっていません。** 作業フォルダが Git リポジトリなので、コードは Git のコミットで移せます。次の 3 つは移してはいけません。
   - 本番のデータ（作業フォルダの中で Git の管理外にあるデータベースのファイルなど）
   - 本番用の `.env` の秘密
   - 入れ子の Docker のボリューム

   データベースの形を変える版のリリースも、別に考える必要があります。
5. **起動の仕方を 1 つに決めないと、リリースを自動にできません。** 本番環境で確かめた版を同じように動かすには、アプリの起動方法を決めておく必要があります。いまの共通のスキルにある docker compose に揃えるのが自然です。
6. **部門の人に伝える URL が変わらないようにする必要があります。** 伝える URL は本番環境の公開アプリのものになります。本番環境を作り直したときも URL が変わらないことを、要件に書く必要があります。
7. **監視は基盤の中で小さく作れます。** 関門は「環境が稼働中でない」ことと「アプリが待ち受けていない」ことを、いまも見分けています。基盤が一定の間隔で本番の公開アプリに接続を試し、状態が変わったときだけメールを送る形で足ります。ただし、使える社内のメールサーバー（SMTP）があるかはまだ確かめていません。外部連携なので接続テストが要ります。

なお、ここで話しているのは「アプリ」の開発兼検証環境と本番環境です。「基盤そのもの」の本番（社内の Linux サーバー、まだ決まっていません）とは別の話です。

## 本番環境の形の案

| 案 | 本番環境の中身 | 確かめた版だけを出せるか | 常に動くもの | 作る量 |
|---|---|---|---|---|
| A（前回の案） | 今と同じイメージの別の環境。claudecodeui が入り、AI は何でもできる | AI の振る舞い次第 | アプリごとに claudecodeui、Claude Code、Docker のデーモン | 環境の役割の区別、組の管理、リリース |
| B | A と同じ中身。ただし本番のコードを変えるのは基盤のリリースだけにし、本番の AI はログを見る、再起動する、リリースを実行する・取り消す、に限る | 権限の設定とスキルの決まりで守る。特権があるので抜け道は残る | A と同じ | A に、本番の AI の権限の設定を足す |
| C | アプリだけが動く軽いコンテナ（入れ子の Docker だけで、claudecodeui は入れない）。運用は開発兼検証環境の AI が `applab` コマンドで基盤に頼む（例: 本番のログを見る、再起動する、リリースする、前の版に戻す） | 仕組みで守れる。本番の中には AI が書き込む手段が無い | アプリのコンテナだけ | 新しい種類のコンテナ、`applab` の本番の操作、リリース |
| D | 分けない。1 つの環境の中で、入れ子の Docker で本番用と検証用の compose を別々に動かす | AI の振る舞い次第 | 今と同じ | いちばん少ない |

**D の弱点:** 環境を止めたときや、NAS のマウントの変更で環境を作り直したときに、本番のアプリも止まります。直している間の重い処理の影響も本番が受けます。

**おすすめ: C です。** あるべき姿の「確かめた版だけを出せる」を仕組みで守れ、常に動くものも最も少なくなります。「AI で運用管理できる」は、前回の変更で入れた `applab` コマンドを本番の操作に広げることで満たせます。

**C の弱点:**

- 依頼にあった「本番環境にも claudecodeui を入れて」とは違う形です。
- 開発兼検証環境を止めている間は、AI に運用を頼めません。基盤の画面からの操作はできます。
- アプリを docker compose で動かすことが前提になります。

## 確認事項

この答えで、次に伺うこと（リリースで移すものとデータの扱い、監視の間隔とメールサーバー）の中身が変わるため、まずこの 1 問だけ伺います。

**1. アプリの本番環境は、どの形にしますか。**

- **背景:** 前回は案 A に決めましたが、上の問題点のうち 1 と 2 は、A のままでは解けません。
- **選ぶと変わること:** C か B を選ぶと、前回の「本番環境にも claudecodeui を入れて AI に運用を頼む」という答えを変えることになります。C は、AI が本番を直接操作せず、開発兼検証環境から基盤経由で操作する形です。

| 案 | 内容 | 影響 |
|---|---|---|
| C（おすすめ） | 本番はアプリだけが動く軽いコンテナ。運用は開発兼検証環境の AI が `applab` で基盤に頼む | 本番は AI が直せず、常に動くものが最も少ない。アプリは docker compose で動かすことが前提になる |
| B | 本番も同じイメージで claudecodeui を入れ、AI は運用の操作だけに限る | 依頼の形に近い。守りは権限の設定とスキルの決まり頼みで、常に動くものは A と同じ |
| A | 前回どおり | 問題点の 1 と 2 が残る |
| D | 分けずに、1 つの環境の中で本番用と検証用の compose を動かす | 作る量は最も少ない。環境を止めたり作り直したりすると本番も止まる |

おすすめ: C。依頼のあるべき姿のうち、いちばん大事な「確かめた版だけを部門の人に出せる」を仕組みで守れ、サーバーの資源の前提（同時 4〜5 人）も崩さずに済むためです。

「基盤そのもののステージングと本番の話だった」のであれば、その旨を書いてください。考え方を整理し直します。

isdd 側の作業は済んでいます。issue #1 とそのブランチで v2.6.0 への版上げをコミットして push し、プルリクエスト #2（https://github.com/notfolder/ai-applab/pull/2 ）を出しました。

**お願い:** プルリクエスト #2 をマージしてください。

## 10. ユーザー（2026-11-30 08:13）

pr#2をマージしました。
1 Cでも良いですが、本番運用の質問を開発環境にして、本番の調査をできるでしょうか？例えば、ユーザーから一部機能が不調との連絡を開発のAIに直接入れて、本番環境の状況を調査して、メモリが足りないとか、DBの接続数を増やすとかができるか。applabに頼むだけでは調査しきれないのでは。本番コンテナだけ開発環境のAIに見せることはできる？

## 11. Claude

> 🔧 `Bash` Sync main after merge and check issue state

> 🔧 `ToolSearch` select:WebSearch

> 🔧 `WebSearch` Tecnativa docker-socket-proxy POST=0 CONTAINERS EXEC environment variables read-only

プルリクエスト #2 のマージを受けて、手元の `main` を最新にしました。issue #1 は閉じられ、作業用のブランチは消しました。

## 結論: 本番の調査はできます

ご指摘のとおり、`applab` に決まった操作（再起動、ログ、リリース）を足すだけでは、不調の原因を調べきれません。

代わりに、**本番のコンテナの中で動く Docker の API を、基盤を通して開発兼検証環境の AI に見せます。** AI は普段の `docker` コマンドで本番を調べられます（例: `docker --context prod logs`、`docker --context prod stats`）。

いまの要件に「環境から、ほかの環境へ直接は通信できない」があります。そのため、開発兼検証環境と本番を直接つなぐのではなく、基盤が間に入ります。基盤は許可した操作だけを本番に渡し、実行した操作を記録します。

```mermaid
flowchart LR
    U[部門の人] -->|不調の連絡| O[持ち主]
    O -->|会話で依頼| AI[開発兼検証環境の AI]
    AI -->|docker コマンド| P[基盤の中継<br>許可した操作だけ通す・記録する]
    P --> D[本番のコンテナの Docker]
    D --> APP[本番のアプリと DB のコンテナ]
    AI -->|直したら| R[開発兼検証環境で確かめてリリース]
    R --> D
```

## 例ごとに、何が要るか

| 調べたいこと | 使う Docker の操作 | 読み取りだけで足りるか |
|---|---|---|
| 一部の機能が不調 → エラーを探す | `docker logs` | 足りる |
| メモリが足りないか | `docker stats`（使用量）、`docker inspect`（上限、メモリ不足で強制終了されたかの記録） | 足りる |
| 設定ファイルの中身 | `docker cp` で本番から取り出す | 足りる |
| DB の今の接続数 | `docker exec` で DB に SQL を発行する | **足りない**。コマンドの実行の許可が要る |

ただし、直すこと（メモリの上限を上げる、DB の接続数の設定を増やす）は、本番を直接変えずに次の流れにするのが筋です。

1. compose ファイルやアプリの設定を、開発兼検証環境で直す。
2. 開発兼検証環境で確かめる。
3. 本番へリリースする。

急ぐとき（再起動、前の版に戻す）だけ、`applab` から頼みます。

## 注意すること

- **コマンドの実行を許すと、AI が本番を直接書き換えることも防げなくなります。** 前回、案 C をおすすめした理由の「本番は AI が直せない」が、「実行したコマンドは記録に残り、後から分かる」に弱まります。対策は 2 つです。
  - 基盤が実行のたびに中身を記録し、持ち主の画面に出す。
  - 共通のスキルに「本番は調べるだけ。直すのはリリースで」と書く。

  どちらも、AI が書き換えるのを止める仕組みではありません。
- **読み取りだけでも、見えるものは多いです。**
  - `docker inspect` には、本番の `.env` の秘密（環境変数）が出ます。
  - ログには、部門の人の入力が含まれることがあります。

  これらは AI の接続先に送られます。ただ、いまも公開アプリは AI が作業する環境の中で動いているので、今より広がるわけではありません。
- **出来合いの中継の道具は、読み取りの制限が粗いです。**
  - API の種類ごとに許可する道具（Tecnativa の docker-socket-proxy）でも、書き込みを禁じた状態でコンテナの中のファイルとログを読めた、という報告があります（GitHub の issue そのものは確かめられていません）。
  - 基盤（FastAPI）は関門の判定をすでに持っています。ここに、許可する API の一覧で中継する処理を自分で作るほうが、許可する範囲をはっきり決められます。

## 確認事項

この答えで、次に伺うこと（リリースで移すものとデータの扱い、監視とメール）の前提が変わるため、この 1 問だけ伺います。前提は、本番を案 C（アプリだけが動く軽いコンテナ。claudecodeui は入れない）にすることです。

**1. 開発兼検証環境の AI に、本番のどこまでを許しますか。**

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 読み取りとコマンドの実行（`docker exec`）を許す。実行したコマンドは基盤が記録し、持ち主の画面に出す。止める、消す、作るは許さない（`applab` から頼む） | DB の接続数のような、中に入らないと分からない調査までできる。本番を直接書き換えることは防げず、記録で後から分かる形になる |
| B | 読み取りだけ（ログ、使用量、設定、ファイルの取り出し）を許す | 本番は AI が書き換えられない。DB の中を調べるには、アプリが状態を出す口を自分で用意するか、開発兼検証環境で再現して調べることになる |
| C | 本番の Docker をすべて見せる | 調査も直しもその場でできる。「確かめた版だけを出す」が守られなくなり、本番を分ける意味が薄れる |

おすすめ: A。お挙げの例のうち、DB の接続数を調べるには、コマンドの実行が要るためです。直すのはリリースで行うという決まりを置き、実行の記録を残せば、「何が本番で行われたか」を持ち主が追えます。

Sources:
- [tecnativa/docker-socket-proxy（Docker Hub）](https://hub.docker.com/r/tecnativa/docker-socket-proxy)
- [How to limit container access to the Docker socket with a socket proxy](https://www.vincentschmalbach.com/how-to-limit-container-access-to-the-docker-socket-with-a-socket-proxy/)

## 12. ユーザー（2026-11-30 08:17）

メモリの上限を上げる、DB の接続数の設定を増やす は、検証環境で検証する意味がない。アクセス数などが検証とは違うので、無駄に検証のリソースを食うだけでは。
.envでリソースの調整をする様にしたとして、リリースに.envも含める様にしなければ
1 A
もう一度整理して

## 13. Claude

> 🔧 `Bash` Record the revised decisions in the backlog

ご指摘のとおりだと考えます。メモリの上限や DB の接続数は、アクセス数に合わせて決める値です。アクセスの少ない検証環境で試しても、本番で足りるかは分かりません。そのため、こうした値は検証を通さずに本番で直接変える流れに分けます。

ただ、値を変えた結果アプリが起動しなくなることはあります（書き間違い、合計が本番のコンテナの上限を超える、など）。これは検証環境ではなく、「本番で変えたあとに動いているかを確かめ、だめなら元の値に戻す」仕組みで防ぎます。

`.env` は、リリースで開発兼検証環境の値を本番へ写すと、本番で決めた値と秘密を上書きしてしまいます。そのため、「値は環境ごとに持ち、リリースでは項目の過不足だけを確かめる」形を考えました。この形をおすすめにして、確認事項の 1 で伺います。一般的なやり方もこの形です。たとえば Heroku のパイプラインは、リリース（promote）でアプリの本体だけを移し、設定の値（config vars）は環境ごとに持ちます。

ここまでの答えを、`.history/BACKLOG.md` の該当の項目に書き足しました（まだコミットしていません）。

## 整理し直した全体像

```mermaid
flowchart TB
    O[持ち主] -->|会話で依頼| AI
    subgraph DEV[開発兼検証環境 いまの環境]
        AI[claudecodeui と AI]
        WS[作業フォルダ = アプリの Git リポジトリ]
        DENV[開発用の .env]
    end
    subgraph PRD[本番環境 アプリだけが動く軽いコンテナ]
        APP[アプリと DB のコンテナ]
        PENV[本番の .env<br>秘密と本番の調整値]
        VOL[本番のデータ]
    end
    AI -->|docker コマンド| GW[基盤の中継<br>読み取りとコマンドの実行だけ通す<br>実行を記録して持ち主の画面に出す]
    GW --> APP
    AI -->|applab でリリース| REL[基盤のリリース]
    WS -->|確かめたコミットの中身| REL
    REL --> APP
    AI -->|applab で本番の調整値を変える| PENV
    MON[基盤の監視] -->|止まったらメール| O
    MON --> APP
```

### 何を、どの流れで変えるか

| 種類 | 例 | 置き場所 | 変える流れ |
|---|---|---|---|
| アプリの本体 | 画面、API、DB の形、compose ファイル | Git（作業フォルダ） | 開発兼検証環境で直して確かめ、リリースする |
| 本番の調整値 | アプリのコンテナのメモリの上限、DB の接続数、処理を受け持つプロセスの数 | 本番の `.env` | **検証を通さずに本番で直接変え**、そのサービスを再起動する |
| 本番の秘密 | DB のパスワード、外部の API キー | 本番の `.env` | 本番で直接変える。開発兼検証環境とは別の値にする |
| 本番のコンテナそのものの上限 | 本番のコンテナ全体のメモリ（いまの環境の既定は 4GB） | 基盤 | 確認事項の 3 で決める |

- **compose ファイルの書き方:** 本番の調整値は、compose ファイルに `${DB_MAX_CONNECTIONS}` のように変数で書き、値を `.env` に置きます。この書き方は共通のスキルの docker compose の案内に足します。
- **開発兼検証環境は小さいままで済みます。** 本番と同じ大きさを用意する必要が無く、検証のための資源を使いません。

### リリースの流れ

1. 持ち主が AI に「リリースして」と頼み、AI が `applab` で基盤に依頼します。
2. 基盤が、開発兼検証環境の作業フォルダから指定のコミットの中身を取り出し、本番へ置きます。
3. 基盤が、本番の `.env` の項目に過不足が無いかを確かめます。確かめ方は確認事項の 1 で決めます。
4. 本番で `docker compose up -d --build` を実行します。本番のデータ（ボリューム）はそのまま残ります。
5. 公開アプリに接続できるかを確かめます。だめなら前の版に戻し、持ち主に知らせます。

### 本番の調査（前の問いの答え A）

- **できること:** 開発兼検証環境の AI は、基盤の中継を通して本番の Docker を `docker` コマンドで操作できます。ログ、使用量、設定、ファイルの取り出しを読めて、`docker exec` も実行できます。
- **記録:** 実行したコマンドは基盤が記録し、持ち主の画面に出します。
- **できないこと:** 止める、消す、作るは中継では許しません。`applab` から頼みます。
- **例:** 不調の連絡を受けた AI は、ログとメモリの使用量を見て、DB の接続数を `docker exec` で調べます。そのうえで本番の `.env` の調整値を変えます。コードの直しが要る場合だけ、開発兼検証環境で直してリリースします。

### 監視とメール

- 基盤が一定の間隔で本番の公開アプリに接続を試し、状態が変わったときだけ持ち主にメールを送ります。
- 社内のメールサーバーの有無と接続テストはまだです。後で伺います。

## 確認事項

3 つの問いは互いに左右しないので、「1A 2A 3A」のようにまとめて答えられます。

**1. リリースのとき、`.env` をどう扱いますか。** 開発中に `.env` に新しい項目（例: 新しく使う外部サービスのキー）が増えたとき、本番の `.env` にその項目が無いとアプリが起動しないことがあります。

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 値は写さない。Git にある `.env.example`（項目の名前の一覧）と本番の `.env` を比べ、本番に無い項目があればリリースを止めて項目の名前を伝える。AI が持ち主に値を聞き、`applab` で本番の `.env` に書いてからリリースし直す | 本番の値と秘密が上書きされない。新しい項目のあるリリースでは、本番の値を 1 回決める手間がある |
| B | 開発兼検証環境の `.env` を、そのまま本番へ写す | 手間はいちばん少ない。本番で変えた調整値がリリースのたびに消え、開発用の秘密が本番で使われる |
| C | 本番に無い項目だけを、開発兼検証環境の値で足す。本番にある項目は変えない | 止まらずに済む。開発用の秘密やテスト用の値が、気づかないうちに本番に入ることがある |

おすすめ: A。本番で決めた調整値と秘密を守れます。足りない項目は、AI が持ち主に聞いて埋められるので、手間も小さく済みます。

**2. 本番の調整値を変えたあと、アプリに接続できなくなったらどうしますか。**

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 基盤が前の `.env` に自動で戻して再起動し、持ち主に「元に戻しました」と知らせる | 書き間違いで本番が止まり続けない |
| B | 戻さずに持ち主に知らせ、AI に直してもらう | 原因を調べやすい。直すまで本番は止まったまま |

おすすめ: A。部門の人が使っている間の停止を最も短くできます。戻したあとでも、ログと前の値で原因を調べられます。

**3. 本番のコンテナそのものの上限（コンテナ全体のメモリと CPU）は、誰が変えますか。** 本番の `.env` でアプリと DB のメモリを上げても、合計が本番のコンテナの上限を超えると、メモリ不足で強制終了されます。上限は、サーバー全体の資源の取り合いに関わります。

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 管理者が設定ファイルで上限の最大値を決め、持ち主はその範囲の中で `applab` から変えられる | 持ち主と AI が調査から変更まで自分で済ませられる。サーバーが資源不足になるのも防げる |
| B | 管理者だけが変える。持ち主は管理者に依頼する | サーバーの資源を管理者が把握できる。変えるたびに管理者の手間と待ち時間がかかる |
| C | 本番のコンテナには上限を設けない | 調整が要らない。1 つのアプリがサーバーのメモリを使い切ると、ほかのアプリも止まる |

おすすめ: A。「AI に調べて直してもらう」流れを持ち主の中で完結させつつ、20 人が同じサーバーを使う前提を崩さずに済むためです。

Sources:
- [Heroku Dev Center: Pipelines](https://devcenter.heroku.com/articles/pipelines)

## 14. ユーザー（2026-11-30 08:24）

今回の運用ルールの整理をドキュメントにまとめて、今後の議論で修正して正本として維持し続けて
1 A
2 A
3 A
運用全体を整理して、mermaid図も使って説明ドキュメントを出して

## 15. Claude

> 🔧 `Read` /Users/notfolder/Documents/ai-applab/docs/detail_design.md

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/docs/operations.md

> 🔧 `Edit` /Users/notfolder/Documents/ai-applab/docs/operations.md

> 🔧 `Edit` /Users/notfolder/Documents/ai-applab/CLAUDE.md

> 🔧 `Bash` Point backlog to the new doc and check mermaid CLI

Mermaid の図 8 枚が描けるかを、mermaid-cli で確かめます。

> 🔧 `Bash` Render all Mermaid diagrams to check syntax

運用の方針をまとめた文書 `docs/operations.md` を作りました。決め事ごとに「決まったもの」「提案だけのもの」「まだ決めていないもの」を分けて書き、Mermaid の図を 8 枚入れています。ただし、図がきちんと描けるかはまだ確かめていません。コミットもまだです。

## 文書の中身

| 章 | 内容 |
|---|---|
| 1. この文書の役割 | まだ作っていない運用のことは、この文書を正本にします。作ってある部分は、要件定義書と詳細設計書を正本にします。各項目に「現行 / 決定 / 案 / 未決 / 要件に反映済み」の印を付けます |
| 2. 用語 | 開発兼検証環境、本番環境、リリース、本番の調整値、本番の調査の中継 |
| 3. 全体像 | 人、基盤、開発兼検証環境、本番環境のつながり（図） |
| 4. 役割 | 持ち主、部門の人、管理者、AI、基盤がそれぞれすること |
| 5. アプリの一生 | 作る → 確かめる → リリース → 使われる → 不調 → 調査 → 直す、の流れ（図） |
| 6. 変更の種類ごとの流れ | 何を、どの流れで変えるかの表と図。リリース、本番の調整値の変更、本番の調査の手順（各図）。資源の上限の 2 段の構造（図）。監視 |
| 7. 基盤そのものの運用 | 詳細設計書の 9 章と 10 章の要約 |
| 8. 未決の事項 | 12 件 |
| 9. 決定の記録 | 日付、決めたこと、理由 |

今回の答え（1A、2A、3A）は、6 章と 9 章に「決定（2026-11-30）」として入れました。

- **1A:** リリースでは `.env` の値を写さず、項目の過不足を比べ、足りなければ止めます。
- **2A:** 本番の調整値を変えて接続できなくなったら、基盤が前の `.env` に自動で戻します。
- **3A:** 本番環境のコンテナ全体の上限は、管理者が最大値を決め、持ち主はその範囲で変えられます。

次の 2 つは、私が出しただけでまだ確かめていただいていないので、「案」の印を付けています。

- 基盤が開発兼検証環境からコミットの中身を取り出して、本番環境へ置く
- リリースのあと接続できなければ、前の版に自動で戻す

**文書の中で気づいて足した未決の事項:** 基盤を更新している間は、本番の公開アプリも開けなくなります。いまの設計で、基盤の更新中は公開アプリが止まるためです。

## 一緒に変えたもの

- **プロジェクトの `CLAUDE.md`:** 「運用の方針は `docs/operations.md` が正本。議論で決めたら、その場で該当の節と決定の記録を直す」という決まりを 1 行足しました。次のセッション以降も、この決まりで文書を直し続けます。
- **`.history/BACKLOG.md`:** 本番環境の変更の項目に長く書いていた決め事を、この文書を見るよう書き換えました。決め事の置き場所はこの文書だけになります。

## 確かめていないこと

- **Mermaid の図 8 枚が描けるか。** mermaid-cli をダウンロードして描かせようとしましたが、権限の判定で断られたため、実行していません。GitHub で開くと描かれるので、崩れていたら教えてください。

## 確認事項

**1. この文書をどのようにコミットしますか。** いまは GitHub の作業の決まりが入っているので、issue の番号の無いコミットは断られます。コミットするのは `docs/operations.md`、`CLAUDE.md`、`.history/BACKLOG.md` の 3 つです。

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 文書だけの issue（例:「運用の方針の文書を作る」）を作り、そのブランチでコミットしてプルリクエストを出す | マージすれば、正本がすぐ `main` に入る。本番環境の変更の issue は、isdd-spec の変更フローを始めるときに別に作る |
| B | 本番環境の変更の issue を今作り、そのブランチに積む | issue が 1 つで済む。変更全体がマージされるまで、正本が `main` に入らない |
| C | 今はコミットしない | 議論を続けて、まとまってからコミットする。その間、正本はこの Mac の中にしか無い |

おすすめ: A。正本と決めた文書を、早く `main` に置いておけるためです。この文書は今後の議論で何度も直すので、本番環境の変更そのものとは分けておくほうが扱いやすくなります。

## 16. ユーザー（2026-11-30 08:31）

1 B
検討時点で決めた方が良いことが残っていなければ、要件に入った方が良いと思います。検討で決めることは残っていませんか？報告だけして

## 17. Claude

> 🔧 `Bash` Check how isdd-spec uses active_issue

> 🔧 `Bash` Create GitHub issue for the production environment change

## 1B のコミットは止まっています

1B の手順として、本番環境の変更の issue を作ろうとしました（その後ブランチを作り、3 つのファイルをコミットして push する予定でした）。ところが、最初の `gh issue create` が自動モードの権限の判定で断られました。迂回はしていません。文書の 3 つのファイル（`docs/operations.md`、`CLAUDE.md`、`.history/BACKLOG.md`）は、`main` の上でコミットしていないままです。

## 検討の段階で決めることは残っているか

**結論:** 残っているのは「変更をいくつに分けるか」の 1 つだけです。ほかはすべて、isdd-spec の変更フローの要件の聞き取りか、詳細設計で決められます。この 1 つを決めれば要件に入れます。

`docs/operations.md` の未決の事項 12 件と「案」の 2 件を、決める場所で分けました。

| 事項 | 決める場所 | 要件に入る前に決める必要があるか |
|---|---|---|
| 業務課題と見込み経営効果 | 要件の聞き取り（段階 1） | 無い。変更フローの最初に聞く手順になっている |
| 開発兼検証環境と本番環境の組の持ち方（基盤のデータに「アプリ」を足すか） | 詳細設計 | 無い。ただし「利用者 1 人が持てる環境の数（いまは 3）に本番環境を数えるか」は要件の聞き取りで決める |
| 本番の公開アプリの URL を変えないか | 要件の聞き取り | 無い |
| DB の形を変える版のリリース（データの移行） | 要件の聞き取り | 無い |
| 前の版に戻す範囲（何世代か） | 要件の聞き取り | 無い |
| 本番のデータのバックアップ | 要件の聞き取り（非機能要件） | 無い |
| 監視の中身（間隔、止まったとする基準、復旧の通知） | 要件の聞き取り | 無い |
| メールサーバー | 要件の聞き取りの中の外部連携の確認と接続テスト | 決めるものは無い。ただし用意できないと分かると、通知の手段が変わる（下の依頼） |
| 本番の調査の中継の作り方 | 詳細設計（技術の選定） | 無い |
| 本番の秘密と部門の人の入力が AI の接続先に送られること | 要件の聞き取り（非機能要件） | 無い |
| 基盤の更新の間、本番の公開アプリが止まること | 要件の聞き取り（可用性） | 無い。ただし「更新中も止めない」と決まると構成が大きく変わる。いまの「可用性の要求は無い」を変えるかを聞く |
| 開発兼検証環境を止めている間の運用（画面から本番を操作できるか） | 要件の聞き取り（画面の範囲） | 無い |
| 本番環境の資源の上限の既定値 | 要件の聞き取り、または「自分で決めた項目」 | 無い |
| 案: 基盤がコミットの中身を取り出して本番へ置く | 詳細設計 | 無い |
| 案: リリースのあと接続できなければ前の版に自動で戻す | 要件の聞き取り | 無い |

聞き取りの中で、新しく 1 つ決める必要があることにも気づきました。いまは公開アプリを開発兼検証環境からも出せます。本番環境ができたあとも、部門の人に開発兼検証環境の公開アプリを開かせてよいかを決めます。要件の聞き取りで扱います。

### 残っている 1 つ: 変更をいくつに分けるか

今回の内容は、本番環境、リリース、本番の調整値、資源の上限、本番の調査の中継、監視とメールの 6 つです。前回の「AI に基盤の設定を頼めるようにする」変更より大きくなります。このうち監視とメールだけは、社内のメールサーバーの接続テストが済むまで要件を確定できません。まとめて 1 つの変更にすると、メールサーバーの準備を待つ間、ほかの部分の実装に入れません。

## 依頼

- 社内で使えるメールサーバー（SMTP）があるか、基盤から接続してよいかを確かめておいてください。接続先と認証情報は、会話には書かず、`.env` に書いてください。分け方を 2 つにする場合は、2 つ目の変更を始めるときまでで間に合います。

## 確認事項

1 と 2 はまとめて答えられます。issue の題は 2 の答えに合わせます。

**1. 本番環境の変更の issue を、どう作りますか。** 私が作ろうとした `gh issue create` が、権限の判定で断られました。issue ができると、ブランチを作って 3 つのファイルをコミットし、push します。プルリクエストは、変更の実装後レビューのあとに出します（作業の決まりの手順）。

| 案 | 内容 | 影響 |
|---|---|---|
| A（おすすめ） | 「issue を作ってよい」と書いて、私に実行させる | 続きをすべて私が進める。また断られたら、`! gh issue create ...` の形で実行していただく |
| B | ご自身で GitHub に issue を作り、番号を伝える | issue の題と本文をご自身で決められる |
| C | 今はコミットしない | 文書は、この Mac の中にだけある状態が続く |

おすすめ: A。題と本文は、前回の issue #1 と同じく、依頼の要約だけにします。

**2. 本番環境の変更を、いくつの変更に分けますか。**

| 案 | 内容 | 影響 |
|---|---|---|
| A | 1 つの変更にする | 要件の確認は 1 回で済む。メールサーバーの接続テストが済むまで、要件を確定できない |
| B（おすすめ） | 2 つに分ける。1 つ目は本番環境、リリース、本番の調整値、資源の上限、本番の調査の中継。2 つ目は監視とメール | 1 つ目はメールサーバーを待たずに進められる。1 つ目のあいだは、本番が止まっても自動では知らせない。issue も 2 つになる |
| C | 3 つに分ける。B の 1 つ目から本番の調査の中継をさらに分ける | 1 回の変更は小さくなる。リリースしても AI が本番を調べられない期間ができる |

おすすめ: B。待つ必要があるのはメールサーバーだけなので、そこだけを後に回せば、ほかの部分を止めずに進められます。本番の調査の中継は、リリースした本番を AI が調べるのに要るので、リリースと同じ変更に入れるほうが、使える状態になるのが早くなります。

## 18. ユーザー（2026-11-30 08:41）

許可するので、gitへissuを作って、pushして
アプリの一生に、ユーザーからのバグ報告のラインや機能追加の分も入れて。また、リソース不足に対して、アプリを修正などもあると思う。運用で考えられるパターンを整理して追加して報告して
1 A issueを作って良い、pushもして
2 A 運用でメール送信は必須です。
operations.mdを修正して、現在までの議論を整理して報告だけして

## 19. Claude

まず `docs/operations.md` を直し、そのあと issue を作ってコミットし、push します。

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/docs/operations.md

Now create the issue, branch, commit, and push.

> 🔧 `Bash` Create GitHub issue for the production environment change

> 🔧 `Bash` Commit the operations doc on the issue branch and push

`docs/operations.md` を書き直し、issue #3 を作りました。`issue-3-production-environment` ブランチにコミットして push 済みです（コミット `59fca48`）。プルリクエストは、作業の決まりに沿って、変更の実装後レビューのあとに出します。

## 今回足したこと

**アプリの一生の図:** 部門の人からの「機能を足したい・変えたい」「バグの報告」「遅い・重い・落ちる」と、監視のメールを、それぞれどの流れに入るかが分かる形で入れました。原因ごとの対処は 5 つに分けています。

| 原因 | 対処 |
|---|---|
| 急いで止血したい | 再起動するか、前の版に戻す |
| 本番の調整値が足りない | 本番の `.env` の調整値を上げる |
| 本番環境のコンテナ全体の上限が足りない | 全体の上限を、管理者が決めた最大値まで上げる |
| 最大値でも足りない | 管理者に相談する |
| コードの不具合、作りの無駄 | 開発兼検証環境で直してリリースする |

**資源が足りないとき:** 3 つの対処に分け、どれに当たるかを判断する図を新しく入れました。

1. 本番の調整値を上げる
2. 本番環境のコンテナ全体の上限を上げる
3. アプリを直す（メモリの漏れ、重い SQL、索引が無い、DB の接続を返していない、など）

アプリを直したとき、動きは開発兼検証環境で確かめます。ただ、直した効果は、アクセス数の違う開発兼検証環境では確かめられません。そのため、リリースのあと本番の使用量で効果を確かめ、悪くなったら前の版に戻す流れにしました。

**運用のパターン（新しい 7 章、19 件）:** パターンごとに、きっかけ、流れ、変えるもの、確かめる場所、状態を表にしました。

| 状態 | パターン |
|---|---|
| 決まっている | 初めてのリリース、機能の追加・変更、バグの報告、遅い・メモリ不足（調整値・全体の上限・アプリの直しの 3 つ）、本番が止まった、リリースのあとで不具合が見つかる、新しい `.env` の項目があるリリース、秘密の更新、ライブラリやイメージの更新 |
| 案（まだ確かめていただいていない） | リリースしたら起動しない |
| 未決 | DB の形を変えるリリース、本番のデータを直す依頼、基盤の更新、持ち主が対応できない、アプリをやめる、IT 部門への引き継ぎのあとの本番、NAS の不調 |

## 今回の答えを入れたところ

- **2A（1 つの変更にする、メールは必須）:** 1 章、6-6、決定の記録に入れました。メールサーバーの接続テストが済むまで要件を確定できないことも、未決の事項に書いています。
- **パターンを洗い出して新しく見つかった未決の事項:**
  - 本番環境をだれがどこから作るか
  - 利用者 1 人が持てる環境の数（いまは 3）に本番環境を数えるか
  - 本番環境で NAS と SMB 共有を使うか
  - 本番のデータをバグの再現に使ってよいか
  - 本番のデータを直す依頼をどう受けるか
  - 持ち主が対応できないとき（異動、休暇、退職）どうするか
  - アプリをやめるとき、本番環境と開発兼検証環境を一緒に消すか
  - IT 部門に引き継いだあと、本番を基盤で動かし続けるか
  - ライブラリやイメージの更新に、だれが気づくか
- **未決の事項（9 章、25 件）:** それぞれに「決める場所」（要件の聞き取りか、詳細設計か）を付けました。検討の段階で決めることは残っていないことも書きました。

## ここまでの議論のまとめ

| 日付 | 決めたこと |
|---|---|
| 2026-11-29 | 開発と検証は分けない。いまの環境を開発兼検証環境にする。本番環境にリリースし、止まったら持ち主にメールで知らせる |
| 2026-11-30 | 本番環境は、claudecodeui と AI を入れない、アプリだけが動く軽いコンテナにする。アプリは docker compose で動かす |
| 2026-11-30 | 開発兼検証環境の AI は、基盤の中継を通して、本番の読み取りとコマンドの実行（`docker exec`）ができる。実行は記録して持ち主の画面に出す。止める・消す・作るは `applab` から頼む |
| 2026-11-30 | 本番の調整値（メモリの上限、DB の接続数など）は本番の `.env` に置き、検証を通さずに本番で直接変える。接続できなくなったら、基盤が前の `.env` に自動で戻す |
| 2026-11-30 | リリースでは `.env` の値を写さない。項目の過不足を比べ、足りなければ止める |
| 2026-11-30 | 本番環境のコンテナ全体の上限は、管理者が最大値を決め、持ち主はその範囲で変えられる |
| 2026-11-30 | すべてを 1 つの変更にする。メールは外さない |

## ほかに変えたもの

- **`.history/BACKLOG.md`:** 本番環境の変更の項目に、issue #3 とそのブランチを使うことを書きました。変更フローを始めるときに、新しい issue を作らないためです。
- **`docs/qiita/` の `.qiita-post.json`:** 限定共有の URL が入っているので、コミットに含めていません。

## まだ確かめていないこと

- **Mermaid の図 9 枚が崩れずに描けるか。** 前回、確かめるための道具のダウンロードが断られたため、描いて確かめていません。GitHub のブランチで `docs/operations.md` を開くと描かれます。崩れていたら教えてください。

次は、isdd-spec の変更フローで要件の聞き取りに入れます。最初は、未決の事項にある業務課題と見込み経営効果、メールサーバーの順に伺います。

## 20. ユーザー（2026-11-30 09:38）

This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.


Summary:
1. Primary Request and Intent:
   - The original topic: reconsider "運用もできる仕組みを基盤に入れる → ステージング、本番環境" for the claudecodeui internal deployment platform (project /Users/notfolder/Documents/ai-applab).
   - Done along the way:
     - Align the project's isdd version with the local skill version (v2.6.0) and adopt the GitHub workflow rules.
     - Work out the prod environment design for apps.
     - Create a canonical ops-policy document (docs/operations.md) with Mermaid diagrams, to be maintained as the 正本 through future discussions.
   - Latest request, verbatim: "許可するので、gitへissuを作って、pushして / アプリの一生に、ユーザーからのバグ報告のラインや機能追加の分も入れて。また、リソース不足に対して、アプリを修正などもあると思う。運用で考えられるパターンを整理して追加して報告して / 1 A issueを作って良い、pushもして / 2 A 運用でメール送信は必須です。 / operations.mdを修正して、現在までの議論を整理して報告だけして"
     - "1 A" = I may create the issue and push.
     - "2 A" = one single change including monitoring and mail, because mail is mandatory.

2. Key Technical Concepts:
   - Methodology and tooling:
     - isdd (isdd-spec / isdd-build / isdd-setup / isdd-settings / isdd-ext-github).
     - scripts/isdd/check.sh, which runs trace_map_checker, dependency_checker and acceptance_checker.
   - GitHub workflow (isdd-ext-github):
     - settings: workflow=github (auto, the only workflow extension installed), issue.create=auto, branch.pattern `issue-{番号}-{短い名前}`, commit.ref `#{番号}`, pr.create=yes.
     - commit-msg hook rejects commits without `#番号`; Merge and Revert commits pass.
     - The PR is created after the isdd-build implementation review; the human merges.
     - `docs/active_issue` is created together with `docs/active_change` when the change flow starts.
   - Platform: FastAPI base, Caddy gate, samba, per-user environment containers (claudecodeui + Claude Code + privileged nested Docker), `applab` CLI inside environments.
   - Strong requirement: "1 環境 = 1 アプリ"; /workspace is the app's Git repo.
   - Decided prod design (案 C):
     - The prod env is a lightweight container (nested Docker only, no claudecodeui/AI), one per app, same owner.
     - Apps run via docker compose.
   - Investigation: a base relay exposes the prod Docker API to the dev env AI.
     - Allowed: read operations (logs, stats, inspect, cp) and exec.
     - Every relayed operation is recorded and shown to the owner.
     - stop/delete/create go through applab only.
     - No direct network between environments.
   - Prod tuning values (memory limits, DB connections, worker counts) live in the prod .env.
     - They are changed directly in prod without staging verification.
     - The base keeps the previous .env, restarts and checks the connection, and auto-reverts on failure.
   - Release does not copy .env values. It compares `.env.example` keys with the prod .env and stops if keys are missing; the AI asks the owner and sets them via applab. Heroku pipelines are cited as precedent.
   - Two-tier resource limits: the admin sets the max for the prod container total, and the owner changes it within that range via applab.
   - Monitoring: the base polls the prod public app and emails the owner. Mail is mandatory, and the SMTP connection test is needed before the requirements are finalized.
   - The Tecnativa docker-socket-proxy filters by API category; there is a reported bypass where GET still reads files and logs.

3. Files and Code Sections:
   - `scripts/isdd/VERSION`: v2.5.0 → v2.6.0 (commit 56e463b, merged via PR #2).
   - `scripts/isdd/commit-msg` and `.git/hooks/commit-msg`: new hook.
     ```bash
     msg="$(grep -v -e '^# ' -e '^#$' "$1")"
     case "$msg" in Merge*|Revert*) exit 0 ;; esac
     if printf '%s\n' "$msg" | grep -Eq -- '#[0-9]+'; then exit 0; fi
     echo "isdd: コミットメッセージに issue の番号（#{番号} の形）を入れてください。" >&2
     exit 1
     ```
   - isdd-setup was run with:
     ```bash
     python3 ~/.claude/skills/isdd-setup/scripts/isdd_setup.py --src src --src frontend/src --src environment/tools --src external/docker/src --src external/claudecodeui/src --src external/nas/src --src external/skill-set-repository/src --runtime container --auth --external --granularity class
     ```
     - `dependencies.json` was kept; its 7 rules match design 7-4.
     - The `.claude/settings.json` Stop hook already exists: `bash "$CLAUDE_PROJECT_DIR"/scripts/isdd/check.sh || true`.
   - `docs/operations.md` (new, canonical ops-policy doc, commit 59fca48 on branch issue-3-production-environment, pushed). Chapters:
     1. Role of the doc, with the status labels 現行 / 決定 / 案 / 未決 / 要件に反映済み. It states this whole content becomes one isdd-spec change.
     2. Terms: 開発兼検証環境, 本番環境, リリース, 本番の調整値, 本番の調査の中継, 前の版に戻す.
     3. Overall Mermaid flowchart.
     4. Roles.
     5. App lifecycle Mermaid. Triggers covered: feature request, bug report, slow/OOM, monitoring mail. Outcomes covered: tuning, outer limit, admin consult, code fix, rollback, IT handover, retire.
     6. Flows by change type:
        - 6-1: table and Mermaid.
        - 6-2: release, with a sequence diagram.
        - 6-3: tuning change with auto-revert, with a sequence diagram.
        - 6-4: investigation, with a permitted-ops table and a sequence diagram.
        - 6-5: two-tier resource limits, with a Mermaid diagram.
        - 6-6: monitoring and mail; mail mandatory.
     7. Ops patterns table (19 patterns, listed under section 5 below), plus a resource-shortage decision Mermaid.
     8. Summary of current platform ops (from design sections 9 and 10).
     9. Unresolved items with a "決める場所" column (要件の聞き取り / 詳細設計). It states no 検討-stage decisions remain.
     10. Decision log dated 2026-11-29 and 2026-11-30.
     - Mermaid labels use full-width parentheses. Rendering was not verified.
   - `CLAUDE.md` (project): added the line
     "- **アプリの運用の方針（開発兼検証環境、本番環境、リリース、本番の調査、監視）は `docs/operations.md` が正本。** 運用について議論して決めたこと、変えたことは、その場でこの文書の該当の節と「決定の記録」を直す。変更フローで要件定義書と詳細設計書に書いたら、その項目の状態を「要件に反映済み」に変える。"
   - `.history/BACKLOG.md`:
     - The isdd v2.6.0 item was moved to `.history/BACKLOG-archive.md` as done (2026-11-30).
     - The next-change item now says:
       - One change including monitoring and mail; mail is mandatory (2026-11-30).
       - Use GitHub issue #3 and branch `issue-3-production-environment`; do not create a new issue when the change flow starts.
       - Decisions and unresolved items are in docs/operations.md; no 検討-stage decisions remain.
       - Next: in the requirements hearing, decide chapter 9 items, ask about business issues and expected effects, and run the SMTP connection test as an external integration.
   - Read only: docs/requirements.md (sections 1–2), docs/detail_design.md sections 9–10, and .history session logs with the prior Q&A (2026-11-29: prod = same owner's other env with the same image; that was later changed).

4. Errors and fixes:
   - The user rejected reading requirements.md mid-way and asked to align the isdd version first; I switched to that.
   - `isdd_settings.py --set workflow=none` failed with "選べる値は github". There is no way to disable the workflow; the user chose to adopt the GitHub rules.
   - The mermaid-cli npx render was denied by the auto-mode classifier ("Undermining Oversight"). I did not retry; the diagrams remain unverified.
   - The first `gh issue create` was denied, probably because the user had said "報告だけして". I reported it, the user explicitly permitted it, and the retry succeeded (issue #3).
   - Commit outputs were large because the pre-commit hook prints the check.sh output; this is harmless.

5. Problem Solving:
   - isdd upgraded: check.sh shows 0 errors and 0 warnings; dependencies passed; acceptance passed (DS-TS 23/23 passed; 77 of 84 requirements implemented). Four manual checks remain unchecked and need the prod Linux server: RQ-NF-CONCURRENT-USERS-5, HTTPS-IN-PRODUCTION, INTERNAL-NETWORK-ONLY, MAC-AND-LINUX.
   - Design concerns resolved by choosing C:
     - The AI inside prod could edit code.
     - Resource doubling.
     - Pairing.
     - Release contents.
     - URL stability.
   - Resource shortage splits into three remedies: tuning values, outer limit, and an app fix. For an app fix, behaviour is verified in dev and the effect is confirmed in prod by usage after release, rolling back if worse.
   - The 19 ops patterns in chapter 7 of operations.md:
     - 初めてのリリース
     - 機能の追加・変更
     - バグの報告
     - 遅い, in 3 variants (調整値 / 全体上限 / アプリ修正)
     - 本番停止
     - リリースで起動しない
     - リリース後の不具合
     - 新しい.env項目
     - DB形変更
     - 秘密の更新
     - 本番データ修正依頼
     - ライブラリ更新
     - 基盤の更新
     - 持ち主不在
     - アプリをやめる
     - IT引き継ぎ
     - NAS不調
   - New unresolved items added:
     - 本番環境の作り方 and whether prod counts toward max_environments_per_user (3)
     - 開発兼検証環境の公開アプリを部門の人に開かせるか
     - 本番データを再現に使うか
     - 本番データ修正の方法
     - 本番で NAS/SMB を使うか
     - 持ち主不在時
     - アプリをやめるとき
     - IT 引き継ぎ後の本番
     - ライブラリ更新の気づき方
     - リリース失敗時の自動戻し (案)

6. All user messages:
   - "・運用もできる仕組みを基盤に入れる　→ステージング、本番環境 これを検討し直したい"
   - (interrupted the tool use) "isddの版をローカルと合わせてから検討したい"
   - "github作業の決まり事を入れたい"
   - "1 A / 2 B"
   - "pr#2をマージしました。1 Cでも良いですが、本番運用の質問を開発環境にして、本番の調査をできるでしょうか？例えば、ユーザーから一部機能が不調との連絡を開発のAIに直接入れて、本番環境の状況を調査して、メモリが足りないとか、DBの接続数を増やすとかができるか。applabに頼むだけでは調査しきれないのでは。本番コンテナだけ開発環境のAIに見せることはできる？"
   - "メモリの上限を上げる、DB の接続数の設定を増やす は、検証環境で検証する意味がない。アクセス数などが検証とは違うので、無駄に検証のリソースを食うだけでは。.envでリソースの調整をする様にしたとして、リリースに.envも含める様にしなければ / 1 A / もう一度整理して"
   - "今回の運用ルールの整理をドキュメントにまとめて、今後の議論で修正して正本として維持し続けて / 1 A / 2 A / 3 A / 運用全体を整理して、mermaid図も使って説明ドキュメントを出して"
   - "1 B / 検討時点で決めた方が良いことが残っていなければ、要件に入った方が良いと思います。検討で決めることは残っていませんか？報告だけして"
   - "許可するので、gitへissuを作って、pushして / アプリの一生に、ユーザーからのバグ報告のラインや機能追加の分も入れて。また、リソース不足に対して、アプリを修正などもあると思う。運用で考えられるパターンを整理して追加して報告して / 1 A issueを作って良い、pushもして / 2 A 運用でメール送信は必須です。 / operations.mdを修正して、現在までの議論を整理して報告だけして"
   - Project constraints from CLAUDE.md to keep, verbatim in substance:
     - "接続先と認証情報は `.env` だけに書く。IP アドレス、ホスト名、共有名、キーを、文書・コード・会話・コミットに書かない。"
     - "リポジトリは公開。`.history/` を含めてコミットの前に、`.env` の値、限定共有の URL、個人情報が無いかを確かめる。"
     - "claudecodeui には手を加えない。"
     - "評価用コンテナ（`claudecodeui-eval`）には、個人の月額契約のログイン情報が入っている。テストで触る前に内容を示して承認を得て、作ったものは消す。"
     - "E2E の real モードは NAS の検証用フォルダに書き込む。実行の前に内容を示して承認を得る。"
     - Do not commit `docs/qiita/.../.qiita-post.json`; it holds a limited-share URL and stays untracked.
   - Global user rules:
     - Respond in Japanese; diagrams in Mermaid.
     - "検討して" means explain only; "報告だけ" means no extra changes.
     - Commit or push only when asked.
     - Questions go at the end under 確認事項, with numbered independent questions, options tables, おすすめ and reasons; dependent questions are asked one at a time.
     - Requests to the user are written separately from questions.
     - When evaluating, check opposing evidence and answer critically.

7. Pending Tasks:
   - Write the final report (text only) for the latest request:
     - issue #3 created; branch issue-3-production-environment committed (59fca48) and pushed.
     - What changed in operations.md: the lifecycle now includes bug reports, feature requests and resource shortage, with app fixes; chapter 7 has 19 ops patterns and a resource-shortage diagram; the 未決 table has "決める場所"; decisions added (one change with mandatory mail; resource remedies split into three).
     - No 検討-stage decisions remain.
     - Mermaid rendering is unverified, because the mermaid-cli run was denied.
     - No PR yet; it comes after the isdd-build implementation review per the workflow.
     - Request to the user: confirm whether a company SMTP server exists and may be used, with values only in .env.
   - Later, only when the user asks: start the isdd-spec change flow using existing issue #3 and branch issue-3-production-environment. Create `docs/active_issue` ("github #3") together with `docs/active_change` at the start.

8. Current Work:
   Immediately before the summary request I finished the latest instruction's actions:
   - Rewrote docs/operations.md.
   - Created issue #3 at https://github.com/notfolder/ai-applab/issues/3, titled "開発兼検証環境と本番環境を分け、リリース、本番の調査、監視とメールでの通知を作る".
   - Updated .history/BACKLOG.md to reference issue #3 and the branch.
   - Created branch `issue-3-production-environment` and committed `59fca48 運用の方針の文書を追加: 開発兼検証環境と本番環境 #3`. The commit covers docs/operations.md, CLAUDE.md and .history/BACKLOG.md. The pre-commit check passed: 0 errors, trace and dependency checks passed, acceptance passed.
   - Pushed to origin; the branch tracks origin/issue-3-production-environment.
   - Only `.qiita-post.json` remains untracked, intentionally.
   The report to the user has not been written yet.

9. Optional Next Step:
   Deliver the report the user asked for ("operations.mdを修正して、現在までの議論を整理して報告だけして" and "運用で考えられるパターンを整理して追加して報告して"). It should summarize:
   - issue #3, the branch, and the push
   - the doc changes (lifecycle, 19 patterns, resource-shortage remedies, 未決 with 決める場所, decision log)
   - mail as mandatory and the one-change scope
   - that no 検討-stage decisions remain, so the next step is entering requirements via the isdd-spec change flow with issue #3
   - the unverified Mermaid rendering
   - the request to the user to check the SMTP server, with values only in .env
   It ends with a 確認事項 asking whether to start the isdd-spec change flow now. Make no further file changes, since the user said "報告だけして".

If you need specific details from before compaction (like exact code snippets, error messages, or content you generated), read the full transcript at: /Users/notfolder/.claude/projects/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0.jsonl
Continue the conversation from where it left off without asking the user any further questions. Resume directly — do not acknowledge the summary, do not recap what was happening, do not preface with "I'll continue" or similar. Pick up the last task as if the break never happened.

The messages after this summary are the most recent messages from before compaction, kept verbatim. The summary was written without seeing them, so something it says has not happened yet may already have happened in them.

## 21. ユーザー（2026-11-30 09:50）

isdd-spec の変更フローで要件の聞き取りを始めて

## 22. Claude

> 🔧 `Skill`

> 🔧 `Bash` Check extensions, settings, and change state

> 🔧 `Bash` Read requirements and hearing rules

> 🔧 `Bash` Read GitHub start rules and existing business IDs

> 🔧 `Bash` Read operations.md outline and unresolved items

> 🔧 `Bash` Read decision log and availability requirements

聞き取りの準備ができたので、業務課題の問いをお出しします。

## 開始の判定

- **追加スキル:** isdd-ext-github v0.2.0（作業の決まり: GitHub）が 1 件あります。組織の設定スキルはありません。
- **設定値:** エラーは 0 件です。

| 設定名 | 値 | 出どころ |
|---|---|---|
| reader | IT技術者 | 既定値（isdd 本体） |
| workflow | github | 作業の決まりが 1 つだけ入っている |
| issue.create | auto | 既定値（isdd 本体） |
| branch.pattern | issue-{番号}-{短い名前} | 既定値（isdd 本体） |
| commit.unit | task | 既定値（isdd 本体） |
| commit.ref | #{番号} | 既定値（作業の決まり github） |
| pr.create | yes | 既定値（isdd 本体） |

- **フロー:** 変更フローで進めます。`docs/requirements.md` と `docs/detail_design.md` が両方あり、`docs/active_change` は無いので、ほかの変更とは重なりません。
- **作業の決まり:** 新しい issue は作らず、既にある issue #3 とブランチ `issue-3-production-environment`（いまここにいます）を使います。`docs/active_issue`（`github #3`）は、`docs/active_change` を作るときに一緒に作ります。
- **未コミットのファイル:** `.qiita-post.json` だけです。限定共有の URL が入っているので、わざとコミットしていません。
- **外部連携:** 運用でメールが必須なので、社内のメールサーバー（SMTP）との連携があるものとして扱います。メールサーバーの詳細は、業務課題が決まったあとに伺います。

## 段階 1: 業務の問題

対象業務、あるべき姿、現状は、2026-11-29 にいただいた回答があるので聞き直しません。

- **対象業務:** 既にある `RQ-BZ-DEPARTMENT-APP-CREATION`（自部門向けアプリの作成と共有）です。
- **あるべき姿:** 部門の人が使っているアプリを止めずに、持ち主が別の場所で直して確かめ、確かめた版だけを出せる。止まったら持ち主がすぐ気づける。
- **現状:** 部門の人が使うアプリを、AI が直すのと同じ環境で動かしている。直している途中の不具合や停止がそのまま見え、止まっても言われるまで気づかない。

この差を、次の 3 つの問題として整理しました。3 つ目は、2026-11-30 の議論（「applab に頼むだけでは調査しきれないのでは」）から足したものです。

| 問題 | 業務への影響 |
|---|---|
| 直している途中の版が、部門の人に見える | AI が直している途中の不具合や停止に、部門の人が当たる |
| 本番が止まっても、持ち主が気づかない | 部門の人から言われるまで、アプリが止まったままになる |
| 本番の不調を、持ち主と AI が調べきれない | 本番だけで起きる遅さやメモリの不足を、本番のアクセス数のもとで調べて調整できない |

## 確認事項

**1. どの業務課題に取り組みますか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 業務課題を 3 つにする。<br>1. 確かめた版だけを本番に出す（`RQ-BK-RELEASE-VERIFIED-VERSION`）<br>2. 本番が止まったら持ち主にすぐ知らせる（`RQ-BK-NOTIFY-PRODUCTION-DOWN`）<br>3. 本番の不調を持ち主と AI が調べ、直せるようにする（`RQ-BK-INVESTIGATE-AND-TUNE-PRODUCTION`） | 要件ごとに、どの課題のためにあるかが分かる。中継、本番の調整値、全体の上限は 3 つ目の課題に結びつく |
| B | 業務課題を 2 つにする。案 A の 1 と 2 だけにし、調査と調整は 1 の中に入れる | 課題は少なくなる。中継や調整値が要る理由が「確かめた版を出す」からは読み取りにくくなる |
| C | 業務課題を 1 つにする（本番を分けて運用できるようにする） | いちばん簡単。要件を外すときに、どの課題のためにあるかで判断できなくなる |
| D | その他（自由に書く） | — |

おすすめ: A。2026-11-30 に決めた 3 つ（中継、本番の調整値、全体の上限）は、どれも「本番の不調を調べて直す」ためのものです。課題を分けておくと、要件ごとに根拠が分かります。

各課題の目標値（KPI）も、分かれば添えてください。たとえば「本番が止まってから持ち主が知るまで 10 分以内」です。無ければ、いまの要件と同じく「目標値は未回答」と書きます。

**2. 見込み経営効果をどう書きますか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 既にある効果 `RQ-EF-TRIAL-MEASURED-IMPROVEMENT`（算定しない。トライアルで測る）に、新しい課題を結びつける | 効果の数字は書かない。トライアルの部門で実際に測る |
| B | 新しい効果を足し、数字を書く（例: 本番の停止時間を月に何時間減らすか、停止の問い合わせへの対応を何時間減らすか） | 数字と算定根拠をいただく必要がある |
| C | その他（自由に書く） | — |

おすすめ: A。対象はまだ 1 部門で、本番の停止がどれだけ起きるかの実績もないため、いまは数字を出せません。

推奨以外を選ぶときは、理由を一言添えてください（例: 「1B、課題は少ない方がよい」）。

## 23. ユーザー（2026-11-30 09:53）

1 A
2 A

## 24. Claude

> 🔧 `Bash` Read external integration procedure

> 🔧 `Bash` Check external layout, gitignore, tech stack

> 🔧 `ToolSearch` select:WebSearch

> 🔧 `WebSearch` Exchange Online SMTP AUTH basic authentication retirement date 2026

業務課題は 3 つにし、見込み経営効果は既にある `RQ-EF-TRIAL-MEASURED-IMPROVEMENT`（算定せず、トライアルで測る）に結びつけます。

| RQ-BK-ID | 業務課題 | 解決する問題 |
|---|---|---|
| `RQ-BK-RELEASE-VERIFIED-VERSION` | 確かめた版だけを本番に出す | 直している途中の版が、部門の人に見える |
| `RQ-BK-NOTIFY-PRODUCTION-DOWN` | 本番が止まったら、持ち主にすぐ知らせる | 本番が止まっても、持ち主が気づかない |
| `RQ-BK-INVESTIGATE-AND-TUNE-PRODUCTION` | 本番の不調を、持ち主と AI が調べて直せるようにする | 本番の不調を、持ち主と AI が調べきれない |

KPI の目標値は書き添えがなかったので、ほかの課題と同じく「目標値は未回答」と書きます。

## 段階 2: メールサーバーとの連携の聞き取り

新しい外部連携は、社内のメールサーバー（SMTP）だけです。本番環境も Docker で動かしますが、これは既にある Docker との連携（`RQ-EX-CONTROL-CONTAINERS`）の範囲です。

次の 3 つは、分かっているので伺いません。

| 項目 | 内容 |
|---|---|
| やること | 送信だけ（本番が止まった、戻った、などの知らせを持ち主に送る） |
| データの構造 | 持たない（受信も、データベースもない） |
| 言語とテスト | Python 3.14 と pytest。設計書の技術選定のまま |

メールサーバーの種類によっては、認証のやり方に期限があります。Microsoft 365（Exchange Online）では、SMTP AUTH のユーザー名とパスワードによる認証が、既にある組織でも 2026 年 12 月末から既定で切られます。管理者が有効に戻すことはできますが、最終的に廃止する日は 2027 年の後半に知らされる予定です（[Exchange Team の 2026-01-27 の発表](https://techcommunity.microsoft.com/blog/exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835)、[MC786329](https://mc.merill.net/message/MC786329)）。

## 確認事項

**1. 使うメールサーバーの種類**

文書は `external/mail/` に置きます。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 社内のメール中継サーバー（Postfix や Exchange Server など、社内のシステムの通知に使っているもの） | 社内の LAN の中で送れる。認証が要らないこともある |
| B | Microsoft 365（Exchange Online） | 認証のやり方が 2 の案 D（OAuth2）か、IT 部門が作る中継用のコネクタに限られる |
| C | Google Workspace | アプリパスワードか、OAuth2 か、SMTP リレーの設定が要る |
| D | 分からない（IT 部門に確かめる） | 確かめていただくまで、接続テストを始められない |
| E | その他（自由に書く） | — |

おすすめ: A。社内のシステムの通知には、社内の中継サーバーを使うことが多く、接続の経路も社内で閉じます。

**2. 接続のしかたと認証**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | ポート 587 で STARTTLS を使い、送信専用のアカウントのユーザー名とパスワードで認証する | よく使われるやり方。ユーザー名とパスワードを `.env` に書く |
| B | ポート 25 で認証しない（メールサーバーが、基盤のサーバーの IP アドレスからの送信を許可している） | `.env` に秘密は要らない。IT 部門に、基盤のサーバーからの送信を許可してもらう |
| C | ポート 465 で SMTPS（最初から TLS）を使い、ユーザー名とパスワードで認証する | A と同じく、ユーザー名とパスワードを `.env` に書く |
| D | OAuth2（Microsoft 365 か Google Workspace） | アプリの登録とトークンの更新を作る分、作るものが増える |
| E | 分からない、またはその他（自由に書く） | — |

おすすめ: A。どのメールサーバーにも使え、作るものもいちばん少ないやり方です。ただし 1 が B（Microsoft 365）なら、D か、IT 部門の中継用のコネクタを使う B にしてください。

**3. 接続テストをどこから行うか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | この Mac から、社内のメールサーバーにテストのメールを 1 通送る（宛先は、ご自分のアドレスなど） | 要件を書く前に、本当に送れることを確かめられる |
| B | 本番のサーバー（Linux）から送る | サーバーが用意できるまで、要件を確定できない |
| C | この Mac からは社内のメールサーバーに届かない。この Mac の中のテスト用のメールサーバーで確かめ、社内のメールサーバーでは、本番のサーバーで後から確かめる | 社内のメールサーバーの制限を、後から知ることになる |
| D | その他（自由に書く） | — |

おすすめ: A。メールは必須なので、接続を先に確かめておくと、要件を書いたあとで送れないと分かることを防げます。

**4. 送信元のアドレス**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤からの通知用に、送信専用のアドレスを使う（例: noreply の形のアドレス） | 持ち主が、迷惑メールの振り分けやメールのルールを作りやすい。アドレスは `.env` に書く |
| B | 管理者のアドレスを使う | 持ち主が返信すると、管理者に届く |
| C | その他（自由に書く） | — |

おすすめ: A。管理者の個人のアドレスを使うと、通知と人からのメールが混ざります。

**5. メールサーバーの送信の制限**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 制限は知らない。送るのは 1 日に数十通までなので気にしない | 基盤では、同じ知らせを続けて送らないようにするだけにする |
| B | 制限がある（1 分あたり、1 日あたりの数を書く） | 基盤が、その数を超えないように送る数を抑える |
| C | その他（自由に書く） | — |

おすすめ: A。通知を受けるのはアプリの持ち主だけで、送る数は少ないためです。

**6. メールの送信に使うライブラリ**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 候補も禁止のものも無い。設計の段階で調べて決める | 標準ライブラリの smtplib などを、設計の段階で比べる |
| B | 使いたいもの、または使ってはいけないものがある（名前を書く） | 設計の段階で、それを前提に比べる |
| C | その他（自由に書く） | — |

おすすめ: A。基盤は既に Python で動いているので、標準ライブラリで足りる見込みです。

推奨以外を選ぶときは、理由を一言添えてください。

**お願い:** 答えをいただいたら、要る環境変数の名前を `external/mail/.env.example` に書いてお見せします。そのあと、値を入れた `.env` を作っていただくことになります。接続先と認証情報は会話に書かず、`.env` にだけ書いてください。

## 25. ユーザー（2026-11-30 09:57）

1 A
2 A
3 C
4 A
5 A
6 A

## 26. Claude

> 🔧 `Bash` Check env example layout and credential rules

> 🔧 `Bash` View NAS env example and running containers

> 🔧 `Bash` Check whether test ports are free

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/external/mail/.env.example

社内のメールサーバーを使い、ポート 587 の STARTTLS と送信専用のアカウントで認証します。送信元は送信専用のアドレスにし、送る数の制限は設けず、ライブラリは設計の段階で決めます。

**3C を選んだので、この Mac では社内のメールサーバーに送れることを確かめられません。** この Mac の中にテスト用のメールサーバー（Mailpit）を立て、STARTTLS と認証まで含めて送れるかを確かめます。社内のメールサーバーで送れるかと、その制限は、本番のサーバーができたときに確かめます。これは調査レポートの「残っていること」に書きます。

環境変数の名前を `external/mail/.env.example` に書きました（値はダミーです）。

| 変数 | 用途 |
|---|---|
| `SMTP_HOST` | メールサーバーのホスト名 |
| `SMTP_PORT` | ポート番号（社内のメールサーバーは 587） |
| `SMTP_USERNAME` | 送信専用のアカウントのユーザー名 |
| `SMTP_PASSWORD` | 送信専用のアカウントのパスワード |
| `MAIL_FROM` | 送信元のアドレス（通知用の送信専用のアドレス） |
| `MAIL_TEST_TO` | 接続テストのメールの宛先（テストでだけ使う） |

## お願い

プロジェクト直下の `.env` に、上の 6 つの変数を足してください。`.env` は `.gitignore` に入っていることを確かめてあります。

この Mac での接続テストでは、値を次のように入れてください。秘密は含まれません。

| 変数 | この Mac での値 |
|---|---|
| `SMTP_HOST` | `localhost` |
| `SMTP_PORT` | `1587`（テスト用のメールサーバーを、空いているこのポートで起動します） |
| `SMTP_USERNAME`、`SMTP_PASSWORD` | 何でもかまいません（テスト用のメールサーバーは、どの値でも受け付ける設定で起動します） |
| `MAIL_FROM`、`MAIL_TEST_TO` | `example.local` の形のダミーのアドレスでかまいません（メールは外に出ず、テスト用のメールサーバーに溜まるだけです） |

足し終えたら「足した」とお知らせください。そのあと、私が次の順で接続テストを行います。

1. この Mac で、テスト用のメールサーバー（`axllent/mailpit`）のコンテナを 1 つ起動する。
2. Python の標準ライブラリで、STARTTLS と認証を使ってメールを 1 通送る。
3. テスト用のメールサーバーにメールが届いたかを確かめる。
4. コンテナと一時ファイルを消す。

ほかのコンテナ（`claudecodeui-eval` を含む）と NAS には触りません。

## 27. ユーザー（2026-11-30 10:00）

おすすめの値で良いので、.envに自分で追記してください。許可します

## 28. Claude

> 🔧 `Bash` Append mail test settings to .env

Now start Mailpit with STARTTLS required and auth accepting any credentials, then send a test mail.

> 🔧 `Bash` Start disposable Mailpit test SMTP server

> 🔧 `Bash` Send test mail via STARTTLS and verify delivery

> 🔧 `Bash` Clean up test server and read hearing steps

> 🔧 `Bash` Read hearing rules sections

> 🔧 `Bash` Read question format and form-factor items

> 🔧 `Bash` View existing research report format

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/external/mail/docs/research.md

> 🔧 `Bash` Read operations flows sections 6-1 to 6-6

> 🔧 `Bash` Check email field and limits in requirements

> 🔧 `Bash` Check published app URL format and non-functional reqs

> 🔧 `Bash` Find published app URL scheme

> 🔧 `Bash` Find app URL scheme in design

メールの接続テストは通りました。テスト用のメールサーバーで、STARTTLS と認証を使って日本語のメールを 1 通送り、届いたことを確かめています。

## 決まったこと

前回の答え（1 から 6 まで、すべて A）を言葉にすると、次のとおりです。

1. **メールサーバー:** 社内のメール中継サーバーを使う。
2. **接続と認証:** ポート 587 で STARTTLS を使い、送信専用のアカウントのユーザー名とパスワードで認証する。
3. **接続テスト:** 3 だけ C を選んでいただいたので、この Mac の中のテスト用のメールサーバー（Mailpit）で確かめました。社内のメールサーバーでは、本番のサーバーで後から確かめます。
4. **送信元:** 通知用の送信専用のアドレスを使う。
5. **送信の制限:** 気にしない（1 日に数十通まで）。
6. **ライブラリ:** 設計の段階で調べて決める。

## メールの接続テストの結果

`.env` に、テスト用のメールサーバーに向けた 6 つの変数を足しました。値は会話に書いていません。

| 確かめたこと | 結果 |
|---|---|
| STARTTLS で暗号化し、認証して送れるか | 送れた（約 2 秒） |
| STARTTLS をしないで送ると断られるか | `530 Must issue a STARTTLS command first` で断られた |
| 日本語の件名が崩れないか | 崩れずに届いた |

テストのあと、テスト用のメールサーバーのコンテナと一時ファイルを消しました。ほかのコンテナには触っていません。ダウンロードした `axllent/mailpit` のイメージ（52MB）は、E2E で使う見込みがあるので残しています。

結果は `external/mail/docs/research.md` に書きました。社内のメールサーバーで送れるかは、**本番のサーバーで確かめるまで分かりません**。このことは「残っていること」に書いてあります。

## 段階 3: 要件の聞き取り

`docs/operations.md` の 9 章にある「要件の聞き取りで決めること」と、依頼に無い決め事を合わせた 25 問です。どの問いも、ほかの問いの答えで選択肢が変わらないので、まとめてお出しします。`applab` のコマンドの引数や終了コード、画面の項目は、ここでの答えで変わるので、次の応答で伺います。

前提は次のとおりです。

- 本番環境は、基盤の「環境」の 1 種類として持つ。開発兼検証環境 1 つにつき、本番環境は 1 つまでにする。
- 持ち主は、開発兼検証環境と同じ人にする。

## 確認事項

推奨以外を選ぶときは、理由を一言添えてください。

### 本番環境の作り方と持ち方

**1. 本番環境の作り方と、基盤の画面でできること**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 作る、リリース、前の版に戻す、再起動、調整値の変更、上限の変更、削除は、すべて `applab` で行う。基盤の画面には、本番環境の状態、リリースした版、中継の記録を表示するだけにする | 新しく作る画面の操作がいちばん少ない。開発兼検証環境を止めている間は、まず開発兼検証環境を再開してから AI に頼む |
| B | A に加えて、画面からも再起動、前の版に戻す、停止、再開、削除ができる | 開発兼検証環境を止めていても、画面で止血できる。画面の操作が 5 つ増える |
| C | A に加えて、画面から作る、リリース、調整値の変更もできる | 画面で全部できる。画面の操作と入力欄が大きく増える |
| D | その他（自由に書く） | — |

推奨: A。いまの決め事では、リリースも調査も AI に頼む流れなので、画面の操作を足さなくても運用が回ります。

**2. 利用者 1 人が持てる環境の数（いまは 3）に、本番環境を数えるか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 数えない。本番環境は開発兼検証環境 1 つにつき 1 つまでなので、多くても 3 つに収まる | 設定と画面の文言を変えずに済む。サーバーの資源は、本番環境の分だけ増える |
| B | 数える（開発兼検証環境と本番環境を合わせて 3 つまで） | 本番環境を持つと、作れる開発兼検証環境が減る。上限の文言を変える |
| C | 本番環境の数の上限を、設定ファイルで別に決める | 設定が 1 つ増える |
| D | その他（自由に書く） | — |

推奨: A。上限がもともと 1 対 1 の関係で決まるので、新しい設定が要りません。

**3. 本番の公開アプリの登録と URL**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 本番環境の公開アプリは、いまの公開アプリと同じ仕組みで、本番環境に別に登録する（`applab` で、名前とポートを指定する）。URL のポートは、本番環境があるかぎり変わらない。本番環境を消して作り直したときだけ変わる | いまの仕組みをそのまま使える。部門の人には、本番の URL を新しく伝え直す |
| B | 本番環境を作るときに、開発兼検証環境の公開アプリを、同じ名前とポートで自動で登録する | 登録の手間が減る。開発兼検証環境で登録し直すたびに、本番とのずれの扱いが要る |
| C | 本番環境を消して作り直しても、同じ URL を使い続ける | ポートを予約して持ち続ける仕組みが要る |
| D | その他（自由に書く） | — |

推奨: A。本番環境を作り直すことは少ないので、いまの仕組みで足ります。

**4. 本番の公開アプリを開ける人**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | いまと同じく、公開アプリごとに「登録者全員」か「指定した人だけ」を持ち主が決める。本番と開発兼検証環境は別々に決める | 仕組みを変えない |
| B | 本番の公開アプリは、開発兼検証環境の同じ名前の公開アプリの設定をそのまま使う | 設定のずれは起きない。両者をつなぐ仕組みが要る |
| C | その他（自由に書く） | — |

推奨: A。いまの仕組みのままで、本番だけを部門の人に開かせることができます。

**5. 本番環境ができたあとの、開発兼検証環境の公開アプリ**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 制限しない。開ける人は、いまと同じく持ち主が決める | 仕組みを変えない。持ち主が部門の人を外し忘れると、直している途中の版が見える |
| B | 本番環境があるあいだは、開発兼検証環境の公開アプリを持ち主だけが開ける | 直している途中の版は、仕組みのうえで部門の人に見えなくなる。開ける人の設定に例外ができる。部門の人に検証してもらうことはできなくなる |
| C | その他（自由に書く） | — |

推奨: A。部門の人に検証を手伝ってもらう使い方を残せます。外し忘れは、共通のスキルで AI に注意させます。

**6. 本番環境で NAS と SMB 共有を使うか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | NAS のマウントは本番環境でも使える（`applab` で本番環境を指定して頼む。開発兼検証環境とは別のフォルダにできる）。SMB 共有は本番環境には作らない | NAS のデータを使うアプリを、本番でも動かせる。本番の作業フォルダを部門の人と受け渡すことはできない |
| B | どちらも本番環境では使わない | 作るものは最も少ない。NAS を使うアプリは本番に出せない |
| C | どちらも本番環境で使える | 本番のデータを SMB 共有で受け渡せる。本番の SMB 共有の権限の設定が増える |
| D | その他（自由に書く） | — |

推奨: A。業務課題「NAS とデータを受け渡す」を満たすアプリを、本番に出せなくなるのを防ぎます。

### リリースと前の版に戻す

**7. リリースする中身**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 開発兼検証環境の作業フォルダの、指定したコミット（既定は最新のコミット）を出す。コミットしていない変更は出さず、あれば「コミットしていない変更は含めていません」と出力に書く。push していなくても出せる | 持ち主は、コミットすれば出せる |
| B | コミットしていない変更があればリリースを断る | 「直したのに出ていない」は起きない。リリースの前にコミットを済ませる必要がある |
| C | push 済みのコミットだけを出す | IT 部門への引き継ぎに、出した版が必ず残る。Git のホストが無い環境では出せない |
| D | その他（自由に書く） | — |

推奨: A。いまの決め事（指定したコミットを取り出して置く）のまま、条件を足さずに済みます。

**8. リリースのあと起動しなかったら、自動で前の版に戻すか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 自動で前の版に戻し、持ち主にメールで知らせる。`applab` の出力でも、戻したことを伝える | 部門の人が使えない時間が短い。前の版に戻す仕組み（急ぎの止血と同じもの）を使い回す |
| B | 戻さずに止まったままにし、持ち主に知らせる。戻すかどうかは持ち主が決める | 自動の戻しを作らずに済む。持ち主が対応するまで、本番は止まったままになる |
| C | その他（自由に書く） | — |

推奨: A。「部門の人が使っているアプリを止めない」というあるべき姿に合い、使い回す仕組みなので作る量もあまり増えません。

**9. 前の版に戻せる範囲**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 1 つ前にリリースした版だけ | 本番環境に残す版が 1 つで済む |
| B | これまでにリリースした版のどれでも（コミットを指定する） | リリースの履歴と、版を取り出し直す仕組みが要る |
| C | 直近の N 個の版（N は設定ファイルで決める） | 残す版の数だけ、保存領域を使う |
| D | その他（自由に書く） | — |

推奨: A。急ぎの止血には、1 つ前の版に戻せれば足ります。もっと前の版は、開発兼検証環境で戻してリリースし直せます。

**10. リリースと調整値の変更のあと、起動したとみなすまで待つ時間**

いったん失敗しても、この時間のあいだに応答すれば起動したとみなします。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 2 分以内に、本番の公開アプリのすべてが応答すれば起動したとみなす。応答しなければ前の版、または前の `.env` に戻す | 起動に時間がかかるアプリ（DB の移行を含むものなど）では、まだ起動の途中でも戻してしまうことがある |
| B | 5 分以内 | 戻すまでの停止が長くなる |
| C | 待つ時間を、本番環境ごとに `applab` で決める | 設定が 1 つ増える |
| D | その他（自由に書く） | — |

推奨: A。多くの Web アプリは 1 分以内に起動します。2 分より長くかかるアプリは C を選ぶ理由になります。

「応答した」の意味は、問い 13 の答えと同じものにします。

**11. DB の形を変える版のリリース（データの移行）**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤はかかわらない。アプリが起動するときに、自分で移行する（AI にそう作らせることを共通のスキルに書く）。前の版に戻すとき、データは戻らない。そのため、戻す前に `applab` が「データは戻りません」と知らせる | 基盤に作るものは無い。戻した古い版が、新しい形のデータで動かないことがある |
| B | 基盤が、リリースの前に本番のデータ（ボリューム）の写しを取り、前の版に戻すときにデータも戻す | 戻すと、リリースのあとに部門の人が入れたデータが消える。写しの仕組みと保存領域が要る |
| C | その他（自由に書く） | — |

推奨: A。B では、戻すときに部門の人が入れたデータが消えます。データを捨ててよいかは持ち主が判断することになり、自動の戻しとも合いません。

**12. 本番のデータのバックアップ**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | いまと同じく、基盤は機能を持たない。本番環境のデータ（ボリューム）も、サーバーの運用でバックアップする | 基盤に作るものは無い。サーバーの運用担当に、本番環境の保存領域の場所を伝える必要がある |
| B | 基盤が毎日、本番環境のデータの写しを取り、決まった数だけ残す | 写しの仕組み、戻し方、保存領域が要る |
| C | その他（自由に書く） | — |

推奨: A。いまのバックアップの決め事（基盤の機能は設けず、サーバーの運用で行う）と同じ扱いにできます。

### 監視と通知

**13. 監視の間隔と、止まったとみなす基準**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤が 1 分ごとに、本番の公開アプリのそれぞれへ HTTP で接続を試す。応答が無いか 5xx なら失敗とし、3 回続けて失敗したら止まったとみなす。関門を通らないので、401 や 403 を返すアプリも動いているとみなす | 止まってから知らせるまで、3〜4 分かかる。一度だけの失敗では知らせない |
| B | 5 分ごとに試し、2 回続けて失敗したら止まったとみなす | 知らせるまで 10 分ほどかかる。基盤の負担は少ない |
| C | 間隔と回数を、設定ファイルで管理者が決める（既定は A の値） | 設定が 2 つ増える |
| D | その他（自由に書く） | — |

推奨: A。部門の人に言われる前に持ち主が気づけて、一度だけの失敗による誤報も避けられます。

**14. メールで知らせること**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 止まったとき、戻ったとき、リリースのあと自動で前の版に戻したとき、調整値の変更を自動で前の `.env` に戻したとき | 自動で戻したことに、持ち主が気づける |
| B | 止まったときだけ | メールが最も少ない。戻ったことは画面で確かめる |
| C | A に加えて、リリースが終わったときも | メールが増え、通知に慣れて読まなくなるおそれがある |
| D | その他（自由に書く） | — |

推奨: A。持ち主がその場にいなくても、基盤が自動でしたことに気づけます。

**15. 通知の宛先**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 持ち主の接続設定にある、コミットに載せるメールアドレスに送る。登録していなければ、本番環境を作れない（「接続設定にメールアドレスを登録してください」と出す） | 入力欄を足さずに済む。Git のメールアドレスを、会社で受け取れるものにしておく必要がある |
| B | 個人設定に、通知用のメールアドレスの入力欄を足す | Git とは別のアドレスにできる。画面、`applab settings` の入力欄と、データが 1 つずつ増える |
| C | 管理者が、利用者の登録時にメールアドレスを入れる | 利用者の管理画面の入力欄が増える |
| D | その他（自由に書く） | — |

推奨: A。社内の Git に載せるメールアドレスは、会社のアドレスであることが多く、新しい入力欄が要りません。

**16. メールを送れなかったとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 1 分おきに 3 回まで送り直す。それでも送れなければ基盤のログに残し、基盤の画面（本番環境の状態の表示）に「通知のメールを送れませんでした」と出す | メールサーバーの短い不調なら、通知を落とさない。送り直しの仕組みが要る |
| B | 送り直さず、基盤のログに残すだけ | 作るものは最も少ない。メールサーバーの一時の不調で、通知が落ちる |
| C | その他（自由に書く） | — |

推奨: A。メールは運用に必須なので、一時の不調で通知が落ちるのを防ぎます。

**17. 基盤を更新する間、本番の公開アプリが止まること**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 「可用性の要求は無い」のままにする。事前の連絡は、いまの「基盤からの連絡」（環境の一覧画面の上の表示）で行う。基盤が止まっている間は監視も止まるので、通知は出ない | 構成を変えない。部門の人は、更新の間アプリを使えない |
| B | 基盤を更新しても、本番の公開アプリを止めない | 関門と中継を基盤から切り離すなど、構成が大きく変わる |
| C | その他（自由に書く） | — |

推奨: A。トライアルの 1 部門で使う間は、止める時間を事前に知らせれば足ります。

### 本番の調査と調整

**18. 本番の秘密と部門の人の入力が、AI の接続先に送られること**

調査の中継で読む設定やログに、こうした情報が含まれることがあります。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 許す。AI の接続先は会社が認めたものを使い、AI の操作は持ち主の責任とする（いまの自動モードの考え方と同じ） | 仕組みを足さずに済む |
| B | 中継が `docker inspect` の環境変数の値を伏せる | 一部は隠せる。ただし `docker exec` で `env` を実行すれば読めるので、完全には隠せない |
| C | その他（自由に書く） | — |

推奨: A。コマンドの実行を許す以上、B でも秘密は守り切れず、作る量に見合いません。

**19. 中継の記録の残し方**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 中継を通した操作（日時、操作の種類、`docker exec` で実行したコマンド）を、本番環境ごとに直近 90 日分残し、基盤の画面に新しい順で出す | 持ち主が後から確かめられる。基盤のデータが 1 つ増える |
| B | 直近 1000 件だけを残す | 保存の量の上限がはっきりする |
| C | 期限を設けずに残す | 基盤のデータが増え続ける |
| D | その他（自由に書く） | — |

推奨: A。問題が起きてから振り返るのに足りる長さで、データも増え続けません。

**20. 本番の `.env` の値の渡し方**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 秘密でない調整値（メモリの上限、接続数など）は、`applab` の引数で渡す。秘密（DB のパスワードなど）は、いまの秘密の読み取りと同じく、開発兼検証環境のリポジトリの直下の `.env` に `APPLAB_PROD_` で始まる名前で書いてもらい、コマンドはそこから読む | いまの秘密の扱いに合う。秘密がコマンドの引数と記録に残らない |
| B | どの値も `applab` の引数で渡す | 作るものは少ない。秘密がコマンドの履歴と AI の会話に残る |
| C | その他（自由に書く） | — |

推奨: A。いまの決め事（秘密は `.env` から読み、引数に書かない）と同じ扱いにできます。

**21. 本番環境の資源の上限の既定値と、管理者が決める最大値の既定値**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 既定はメモリ 2GB、CPU 1 個。最大値はメモリ 4GB、CPU 2 個（開発兼検証環境と同じ大きさ） | 本番環境には claudecodeui と AI が入らないので、開発兼検証環境より小さくても動くと見込む |
| B | 既定も最大値も、メモリ 4GB、CPU 2 個 | 既定のままで大きなアプリが動く。サーバーの資源を多く使う |
| C | 既定はメモリ 2GB、CPU 1 個。最大値はメモリ 8GB、CPU 4 個 | アクセスの多いアプリにも対応できる。サーバーの資源の取り合いが起きやすくなる |
| D | その他（自由に書く） | — |

推奨: A。登録 20 人の部門向けのアプリなら、既定の大きさで足りると見込めます。

**22. 同じ本番環境への操作が重なったとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | いまの同時の操作の規則を、本番環境にも当てはめる。リリース、前の版に戻す、調整値の変更、上限の変更、再起動、削除が重なったら、後の操作を「ほかの操作を実行中です」で断る | いまの仕組みを使い回せる |
| B | 後の操作を待たせて、順に実行する | 待ち行列の仕組みが要る |
| C | その他（自由に書く） | — |

推奨: A。いまの規則と同じ扱いで、作るものが増えません。

**23. 本番のデータを直す依頼と、バグの再現に本番のデータを使うこと**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | データを直すのは、持ち主が頼んだときだけ、中継の `docker exec` で AI が行ってよい（記録に残る）。本番のデータを開発兼検証環境に写すことは、共通のスキルで禁じる。ただし、中継で読み取りを許すので、仕組みでは止められない | 作るものは無い（共通のスキルの決まりだけ）。部門の人の個人情報が開発兼検証環境に広がるのを、決まりで抑える |
| B | 直すのは A と同じ。写すことも、持ち主が頼んだときだけ許す | バグを再現しやすい。開発兼検証環境は SMB 共有で他人にも見せられるので、個人情報が広がるおそれがある |
| C | 直すのは、直すための版をリリースして行う。`docker exec` での直しは禁じる | 記録が Git に残る。小さな直しでもリリースの手間がかかる |
| D | その他（自由に書く） | — |

推奨: A。いまの中継の仕組みのままで、個人情報が広がるのを決まりで抑えられます。

### アプリの一生の終わりと例外

**24. 持ち主が対応できないとき（異動、休暇、退職）と、IT 部門に引き継いだあとの本番**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤には機能を足さない。管理者が対応を運用で決める（たとえば、無効化された利用者の本番環境は、いまの規則のとおり止まる）。IT 部門に引き継いだあとの本番をどこで動かすかは、IT 部門が決める（Git に履歴が残っているので移せる） | 作るものは無い。持ち主を無効化すると、本番の公開アプリも止まる |
| B | 管理者が、環境（開発兼検証環境と本番環境の組）の持ち主をほかの人に変えられる | 引き継ぎができる。持ち主の変更の画面と、権限と接続設定の付け替えが要る |
| C | 持ち主が、通知のメールを代わりに受け取る人を決められる | 休暇の間も気づける。宛先を決める入力欄が増える |
| D | その他（自由に書く） | — |

推奨: A。トライアルの段階では例外が少なく、まず運用で対応できます。

**25. アプリをやめるときの削除と、ライブラリやイメージの更新に気づく方法**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 本番環境と開発兼検証環境は別々に消す。本番環境があるあいだは、開発兼検証環境を消すのを「先に本番環境を消してください」で断る。更新に気づくのは持ち主と AI に任せる（共通のスキルに、直すついでに確かめるよう書く） | 本番だけが取り残されることが無い。基盤が更新を知らせる仕組みは作らない |
| B | 開発兼検証環境を消すと、本番環境も一緒に消す。更新は A と同じ | 1 回で片付く。誤って消すと本番も消える |
| C | 削除は A と同じ。基盤が、本番のイメージの更新を定期的に調べて知らせる | 更新を見落とさない。調べる仕組みと通知が増える |
| D | その他（自由に書く） | — |

推奨: A。誤って本番を消すことを防げて、作るものも少なくて済みます。

## 29. ユーザー（2026-11-30 10:20）

本番運用も考えると、ポート番号で環境を切り替える方法は限度が出そうです。URLパスで振り分けできませんか？https://（基盤のホスト名）/app-name-dev/など
1 A AIができることは人間もできる様にします。強い要件です
2 A
3 A 上記、ポートではなくURLパスでの振り分けにしたい。可能か？
4 A
5 A
6 A
7 A
8 A
9 A
10 C
11 A
12 A
13 A
14 A
15 A
16 A
17 A
18 A
19 A
20 A
21 A
22 A
23 A
24 B 複数人で同じ環境を開発することを検討したい
25 A

## 30. Claude

> 🔧 `Bash` Check how gate cookies are scoped today

> 🔧 `WebSearch` MDN Set-Cookie Domain attribute omitted host-only cookie not sent to subdomains

> 🔧 `WebSearch` reverse proxy app under subpath problems absolute links base path vs subdomain same origin security

> 🔧 `Bash` Locate rows to update in operations.md

Answers recorded. Now updating `docs/operations.md` with today's decisions, as the project rule requires.

> 🔧 `Bash` Record today's decisions in operations.md

## 前回の答え

| 問い | 選ばれた案 |
|---|---|
| 1 | A。本番環境の操作は `applab` で行う。添えていただいた強い要件「AI ができることは人間もできるようにする」は、確認事項の 2 で範囲を確かめます |
| 2 | A。本番環境は環境の数の上限に数えない |
| 3 | A。本番の公開アプリは本番環境に別に登録する。URL のポートかパスかは、確認事項の 1 で伺います |
| 4 | A。開ける人は、本番と開発兼検証環境で別々に決める |
| 5 | A。開発兼検証環境の公開アプリは制限しない |
| 6 | A。本番環境でも NAS をマウントできる。SMB 共有は作らない |
| 7 | A。指定のコミット（既定は最新）を出す。push していなくてもよい |
| 8 | A。起動しなければ自動で前の版に戻し、メールで知らせる |
| 9 | A。戻せるのは 1 つ前の版だけ |
| 10 | C。起動を待つ時間は、本番環境ごとに `applab` で決める |
| 11 | A。DB の移行はアプリが起動時に行う。前の版に戻してもデータは戻らない |
| 12 | A。バックアップはサーバーの運用で行う |
| 13 | A。1 分ごとに試し、応答が無いか 5xx が 3 回続いたら止まったとみなす |
| 14 | A。止まった、戻った、自動で戻した（リリース、調整値）を知らせる |
| 15 | A。宛先は、接続設定のコミットに載せるメールアドレス |
| 16 | A。3 回まで送り直し、送れなければ画面に出す |
| 17 | A。基盤を更新する間の停止は許す |
| 18 | A。中継で読んだ秘密が AI の接続先に送られることは許す |
| 19 | A。中継の記録は 90 日残して画面に出す |
| 20 | A。秘密は `APPLAB_PROD_` で始まる名前で `.env` から読み、調整値は引数で渡す |
| 21 | A。本番環境の上限の既定はメモリ 2GB・CPU 1 個、最大値の既定は 4GB・2 個 |
| 22 | A。操作が重なったら後の操作を断る |
| 23 | A。データの直しは、頼まれたときだけ `docker exec` で行う。開発兼検証環境へ写すことは禁じる |
| 24 | B。管理者が、開発兼検証環境と本番環境の組の持ち主を変えられる |
| 25 | A。本番環境と開発兼検証環境は別々に消す。ライブラリの更新に気づくのは持ち主と AI |

**10 で C を選ばれたので、本番環境ごとに起動を待つ時間を決める設定と、それを変える `applab` の操作が 1 つずつ増えます。**

**24 で B を選ばれたので、管理者が持ち主を変える画面の操作と、権限と接続設定の付け替えが増えます。** 添えていただいた「複数人で同じ環境を開発することを検討したい」は、確認事項の 3 で範囲を伺います。

決まったことは、`docs/operations.md` の該当する節と、10 章の決定の記録に書きました。9 章の未決の事項は、残る 8 件に絞りました。

## URL のパスで振り分けられるか

**パスでの振り分けはできます。ただし、この基盤ではサブドメインで振り分ける方が合っています。** Caddy はパスでもホスト名でも振り分けられます。問題は次の 2 つです。

**1. アプリが、自分の置かれたパスを知っている必要がある。**

- 画面が `/static/app.js` や `/api/...` のような、先頭が `/` のパスを使うと、ブラウザーはそれを基盤のホストの直下から取りに行き、アプリに届きません。転送先の URL や WebSocket の URL も同じです。
- AI が作るアプリなら、共通のスキルに書けば、パスの設定（FastAPI の `root_path`、Vite の `base` など）をしたうえで作らせられます。
- 出来合いのイメージでパスの設定を持たないものは、パスの下では動きません。Caddy のコミュニティも、そういうアプリにはサブドメインを使うよう勧めています（[The "subfolder problem"](https://caddy.community/t/the-subfolder-problem-or-why-cant-i-reverse-proxy-my-app-into-a-subfolder/8575)）。
- 環境の画面（claudecodeui）は改変できないので、パスの下で動くかは確かめないと分かりません。そのため、下の案では、環境の画面の振り分けは今のままにしています。

**2. すべてのアプリと基盤が、同じオリジン（同じスキーム、ホスト、ポート）になる。**

- ブラウザーは、同じオリジンの中ではスクリプトからの通信を止めません。基盤のログインのクッキーは、スクリプトからは読めない設定（HttpOnly）にしてあります。それでも、アプリの画面のスクリプトが `/api/...` へ通信すれば、ブラウザーはそのクッキーを付けて送ります。
- その結果、だれかが作ったアプリを開いただけで、そのアプリのスクリプトが、開いた人として基盤を操作できてしまいます（環境の削除や、開ける人の変更など）。
- いまのポートでの振り分けでは、オリジンが違うので、基盤は通信の `Origin` ヘッダーでこれを見分けて断れます。パスにすると `Origin` が同じになり、見分けられません。
- アプリどうしでも、同じ問題が起きます。あるアプリのスクリプトが、別のアプリの API を、開いた人として呼べてしまいます。

**サブドメインなら、両方の問題が起きません。**

- アプリはホストの直下で動くので、パスの設定が要りません。
- アプリごとにオリジンが別になります。
- クッキーは、Domain を付けずに発行すれば、そのホストにだけ送られ、サブドメインには送られません（[MDN の Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)、[web.dev](https://web.dev/articles/first-party-cookie-recipes)）。
- ポートの範囲（いまは 100 個）の限度も、本番環境を作り直すと URL が変わる問題も無くなります。
- その代わり、管理者の作業が 2 つ増えます。
  - DNS に、ホスト名の下のすべての名前を指すレコード（ワイルドカードの DNS レコード）を 1 つ足す。
  - ワイルドカードの証明書を用意する。

## 確認事項

推奨以外を選ぶときは、理由を一言添えてください。

**1. 公開アプリの URL の形**

例に挙げていただいた `アプリ名-dev` の形を使っています。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | サブドメインで振り分ける。開発兼検証環境は `アプリ名-dev.基盤のホスト名`、本番は `アプリ名.基盤のホスト名`。この変更に入れ、いまのポートでの公開アプリも移す | アプリにパスの設定が要らない。アプリごとにオリジンが別になる。管理者の作業として、ワイルドカードの DNS レコードと証明書が要る。この Mac での確かめにも同じ DNS の設定が要る。公開済みの URL は変わる |
| B | URL のパスで振り分ける（`基盤のホスト名/アプリ名-dev/`）。基盤の操作を守るため、アプリは基盤とは別のホスト名に置く | 証明書は、追加のホスト名 1 つで済む。アプリはパスの設定が必要になり、パスの設定を持たない出来合いのイメージは動かない。アプリどうしは同じオリジンになるので、互いの API を呼べてしまう |
| C | この変更ではポートのままにし、URL の形は別の変更で決める | この変更の作業は増えない。本番環境を消して作り直すと URL が変わる。ポートの数の限度（100 個）が残る |
| D | その他（自由に書く） | — |

推奨: A。パスでは、アプリごとの書き換えと、アプリどうしが互いに操作できてしまう問題が残ります。ポートの限度を外す目的は、サブドメインでも同じように果たせます。

**2. 「AI ができることは人間もできるようにする」の範囲**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | `applab` でできる本番環境の操作は、すべて基盤の画面からもできるようにする。対象は、作る、リリース、前の版に戻す、再起動、調整値と秘密の変更、上限と待つ時間の変更、公開アプリ、削除。いまの「画面でできる操作をコマンドでもできる」の逆の向きも守る。調査の中継（`docker logs` や `docker exec`）は、人も開発兼検証環境の端末から同じコマンドで使えるので、画面には足さない | 開発兼検証環境を止めていても、画面で止血できる。本番環境の詳細画面と入力欄が増える |
| B | 人は、開発兼検証環境の端末で `applab` を実行すればできる。画面は状態と記録の表示だけにする（前回の 1A のまま） | 画面の操作は増えない。開発兼検証環境を止めていると、何もできない |
| C | A に加えて、調査の中継も画面から使える（ログの表示、コマンドの実行） | 画面に端末に当たるものが増え、作るものが大きく増える |
| D | その他（自由に書く） | — |

推奨: A。「強い要件」とうかがったことと、いまの基盤が持つ「画面とコマンドで同じことができる」関係に合わせました。中継は、端末を使えば人も同じことができます。

**3. 複数人で同じ環境を開発すること**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | この変更には入れない。この変更では、前回の 24B の「管理者が持ち主を変える」までにする。複数人での開発は、バックログに書いて別の変更で検討する | この変更の範囲が広がらない。複数人で開発するには、それまで持ち主を交代させて対応する |
| B | この変更に入れる。環境に、持ち主のほかに開発に加わる人を登録できるようにする | 権限の決め事（いまは「自分の環境だけを操作できる」）、環境の画面のログイン、通知の宛先が変わる。聞き取りの問いと作る量が大きく増える |
| C | その他（自由に書く） | — |

推奨: A。複数人での開発は、権限の基本の決め事を変える話です。本番環境の変更と一緒に進めると、確かめる範囲が広がりすぎます。

## 31. ユーザー（2026-11-30 10:33）

1 Bアプリ毎にサブドメインを設定するのはコストがかかりすぎます。ポートとURLパスでの振り分けで何が変わりますか？アプリが自分のportを知っている必要があるのは変わらないのでは？
2 A
3 B 複数人で開発するにあたって他にも検討すべきことがあったら今回検討したい。

## 32. Claude

> 🔧 `Bash` Check if claudecodeui supports a base path

> 🔧 `Bash` Record URL path, screen scope, co-dev decisions

## ポートと URL のパスで何が変わるか

**ポートで振り分けるとき、アプリは自分の公開用のポート（20005 など）を知らなくてかまいません。** 知っている必要があるのは、パスで振り分けるときだけです。

ブラウザーは、先頭が `/` のパス（`/static/app.js`、`/api/items` など）を、いま開いているページのスキーム、ホスト、ポートの直下として読みます。

| 振り分け方 | 部門の人が開く URL | ブラウザーが `/static/app.js` を取りに行く先 | アプリがすること |
|---|---|---|---|
| ポート（いま） | `https://基盤のホスト名:20005/` | `https://基盤のホスト名:20005/static/app.js`。Caddy がポート 20005 で受けて、アプリのポート 8000 へ渡すので、アプリに届く | 何もしなくてよい。アプリは、環境の中のポート 8000 の直下で動いているつもりのまま動く |
| URL のパス | `https://アプリ用のホスト名/アプリ名-dev/` | `https://アプリ用のホスト名/static/app.js`。`/アプリ名-dev/` が付いていないので、アプリに届かない | `/アプリ名-dev/` の下に置かれていることを知り、すべてのリンク、画面のファイル、API、転送先、WebSocket の URL にそれを付ける |

ほかに変わることは次のとおりです。

| 項目 | ポート | URL のパス |
|---|---|---|
| ポートの数の限度 | 公開用のポートの範囲（いまは 100 個）まで | 無い。443 番の 1 つで受ける |
| URL | 番号なので覚えにくい。本番環境を作り直すと変わる | 名前なので覚えやすい。作り直しても変わらない |
| アプリどうしの分け隔て | アプリごとにオリジン（スキーム、ホスト、ポート）が別。ブラウザーが、アプリどうしのスクリプトの読み書きを止める | すべてのアプリが同じオリジンになる。あるアプリのスクリプトが、開いた人として別のアプリの API を呼べる |
| 出来合いのイメージ | そのまま動く | パスの設定を持たないものは動かない |

1 つ補足します。サブドメインは、アプリごとに DNS の設定が要るわけではありません。すべてのアプリに効く DNS のレコード 1 つ（`*.ホスト名`）と、証明書 1 枚で足ります。

**ご指示どおり、URL のパスで振り分けます。** 選ばれた案のとおり、アプリは基盤とは別のホスト名（アプリ用のホスト名 1 つ）に置きます。基盤と同じホスト名に置くと、アプリのスクリプトが、開いた人のログインで基盤の API を呼べてしまうためです。そのため、DNS のレコード 1 つと、そのホスト名を含む証明書は必要です。

環境の画面（claudecodeui）は、ポートのままにします。claudecodeui は画面のファイルを `/assets/...` のように URL の先頭からのパスで読み込むので、パスの下では動きません（`external/claudecodeui/docs/research.md` の 3）。claudecodeui には手を加えられないため、ほかの選択肢がありません。

## 2 と 3 の答え

- **2（A）:** `applab` でできる本番環境の操作は、すべて基盤の画面からもできるようにします。調査の中継は、人も開発兼検証環境の端末から同じコマンドで使えるので、画面には足しません。
- **3（B）:** **複数人で同じアプリを開発することを、この変更に入れます。業務課題の聞き取り、権限、接続設定、リリース、通知の決め事が増え、作るものも大きく増えます。**

決まったことは、`docs/operations.md` の 9 章と 10 章に書きました。

## 複数人で開発するときに検討すべきこと

いまの基盤は、1 つの環境に持ち主が 1 人である前提で作られています。複数人にすると、次のことを決め直す必要があります。

| 項目 | いまの決め事 | 複数人にすると起きること |
|---|---|---|
| 開発の形 | 1 つの環境 = 1 つのアプリ、持ち主は 1 人 | 1 つの環境をみんなで共有するか、1 人 1 つの開発兼検証環境を持ち、Git でまとめるかを決める。前者は下の 2 行が難しい |
| 環境の画面と AI の会話 | claudecodeui は 1 つの環境に利用者 1 人 | 共有すると、同じ作業フォルダと同じ会話の一覧を複数人で使う。2 人の AI が同時に同じファイルを書き換えることがある |
| AI と Git の接続設定 | 環境は、持ち主の AI のキー、Git のアクセストークン、コミットの名前を使う | 共有すると、ほかの人の操作も持ち主のキーで動き、コミットはすべて持ち主の名前になる。だれが変えたかを Git で追えない |
| 権限 | 「自分の環境だけを操作できる」（`RQ-NF-TWO-ROLES-AND-OWNERSHIP`） | 開発に加わる人ができること（開く、リリース、前の版に戻す、調整値、削除、加わる人の変更）を決める |
| 本番環境の数 | 開発兼検証環境 1 つにつき本番環境 1 つ | 1 人 1 つの開発兼検証環境にすると、1 つの本番環境に、開発兼検証環境が複数つながる |
| リリースする版 | 開発兼検証環境の作業フォルダのコミット。push していなくてよい（前回の 7A） | 1 人 1 つにすると、ある人がリリースすると、まだまとめていないほかの人の変更を消してしまう。共有の Git のブランチから出すことに変える必要がある |
| 通知の宛先 | 持ち主のメールアドレス | 加わる人の全員か、決めた人だけか |
| 中継の記録 | 持ち主の画面に出す | だれの操作かを記録に残す |
| 環境の数の上限 | 1 人 3 つまで | 加わっている他人の環境を数えるか |
| 持ち主の変更（前回の 24B） | 管理者が持ち主を変える | 加わる人がいれば、持ち主が抜けてもアプリが残る形にできる |
| SMB 共有と NAS | 環境ごとに持ち主が権限を決める | 加わる人に、作業フォルダの共有の権限を自動で与えるか |
| 人が抜けるとき | 無効化された利用者の環境は止まる | 抜けた人の開発兼検証環境の扱いと、残る人へのアプリの引き継ぎ |

一般には、**1 人 1 つの開発兼検証環境を持ち、Git のブランチとマージリクエストでまとめる形**が使われます。共有の形の問題（同時の書き換え、だれのキーとコミットか）が起きず、業務課題 `RQ-BK-IT-HANDOVER-READINESS`（レビュー済みのマージリクエストの履歴を残す）にも合います。

ただし、isdd の決まりで、機能を聞く前に業務の問題を決めます。開発の形とこの表の各項目は、次の応答で伺います。

## 確認事項

**1. URL のパスで振り分けるときに残る、アプリどうしの危険の扱い**

アプリ用のホスト名の下では、すべての公開アプリが同じオリジンになります。そのため、あるアプリのページのスクリプトが、開いた人のログインのまま、別のアプリの API を呼べてしまいます。開発兼検証環境の直している途中のアプリから、本番のアプリを呼ぶこともできます。

関門（Caddy）では防ぎきれません。ブラウザーから見ると、どちらも同じオリジンからの通信なので、見分けがつかないためです。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 危険を受け入れる。アプリを作れるのは登録された社員だけで、だれが作ったアプリかは分かる。そのことを要件定義書に書き、共通のスキルで AI に、ほかのアプリを呼ぶコードを書かないよう指示する | 作るものは増えない。悪意のある社員か、AI の誤りがあれば起きうる |
| B | 開発兼検証環境用と本番用で、アプリ用のホスト名を分ける（ホスト名が 2 つになる） | 直している途中のアプリから本番のアプリは呼べなくなる。本番のアプリどうしの危険は残る。DNS のレコードと証明書の名前が 1 つ増える |
| C | その他（自由に書く） | — |

推奨: A。トライアルの部門の社員だけが使う環境で、作った人が分かるため、ホスト名を増やさずに済みます。

推奨以外を選ぶときは、理由を一言添えてください。

**2. 複数人で同じアプリを開発したい場面の、あるべき姿と現状**

| 案 | あるべき姿 | 現状 | 影響 |
|---|---|---|---|
| A（推奨） | 部門の複数の人が分担して、同じアプリを並行して作り進められる。持ち主が休んだり異動したりしても、ほかの人が引き続き直せる | アプリを直せるのは持ち主 1 人だけ。持ち主が対応できないと直せず、大きなアプリは 1 人で作るので時間がかかる | 分担と引き継ぎの両方を業務課題の候補にする |
| B | 持ち主が休んだり異動したりしても、ほかの人が引き続き直せる（分担は求めない） | 持ち主 1 人だけが直せるので、持ち主が対応できないと直せない | 引き継ぎだけを業務課題にする。同時に開発する仕組みは要らないかもしれない |
| C | 部門の複数の人が分担して、同じアプリを並行して作り進められる（引き継ぎは持ち主の変更で足りる） | 大きなアプリを 1 人で作るので時間がかかる | 分担だけを業務課題にする |
| D | その他（自由に書く） | — | — |

推奨: A。いただいた「複数人で同じ環境を開発する」と、前回 24 で選ばれた「持ち主を変える」の両方の場面に当たるためです。数値（たとえば、持ち主の不在でアプリを直せなかった日数）が分かれば添えてください。

参考:

- [Caddy コミュニティ: The "subfolder problem"](https://caddy.community/t/the-subfolder-problem-or-why-cant-i-reverse-proxy-my-app-into-a-subfolder/8575)
- [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

## 33. ユーザー（2026-11-30 10:44）

1 ポート番号に戻します
2 複数人で開発できる様にするのはやめます。持ち主を変えられる様にだけします
もう一度要件を整理し直して全体的に問題がないか、全てチェックして報告して

## 34. Claude

> 🔧 `Bash` Record port and no co-dev decisions

> 🔧 `Bash` List existing UI, data, external requirement IDs

> 🔧 `Bash` Read data retention and isolation requirements

`docs/operations.md` に、今回の 2 つの答えを書きました。

- **公開アプリの振り分け:** ポートのままにします。URL のパスで振り分ける案はやめました。
- **複数人での開発:** この変更には入れません。管理者が持ち主を変えられるようにすることだけを入れます。

そのうえで、決めたことを全部並べ直し、決めたことどうしの食い違いと、既にある要件との食い違いを確かめました。

## 1. 今回の変更の要件（決まったこと）

| 区分 | 決まったこと |
|---|---|
| 業務課題 | 3 つ。確かめた版だけを本番に出す。本番が止まったら持ち主にすぐ知らせる。本番の不調を持ち主と AI が調べて直せるようにする。見込み経営効果は、既にある「算定せず、トライアルで測る」に結びつける |
| 本番環境 | claudecodeui と AI を入れず、入れ子の Docker だけで動く軽いコンテナ。アプリは docker compose で動かす。開発兼検証環境 1 つにつき 1 つまで。持ち主は同じ人。環境の数の上限（3）には数えない |
| 人ができること | `applab` でできる本番環境の操作は、すべて基盤の画面からもできる（強い要件）。調査の中継は、人も開発兼検証環境の端末から使う |
| リリース | 作業フォルダの指定のコミット（既定は最新）を出す。push していなくてよい。`.env` の値は写さず、`.env.example` と項目を比べて、足りなければ止める。起動しなければ自動で前の版に戻す。戻せるのは 1 つ前の版だけ。起動を待つ時間は本番環境ごとに決める |
| データ | DB の移行はアプリが起動時に行う。前の版に戻してもデータは戻らないので、戻す前に知らせる。バックアップはサーバーの運用で行う。データを直すのは、持ち主が頼んだときだけ `docker exec` で行う。開発兼検証環境へ写すことは共通のスキルで禁じる |
| 調整値と秘密 | 本番の `.env` に置き、検証を通さずに本番で変える。接続できなくなったら、前の `.env` に自動で戻す。調整値は引数で、秘密は `APPLAB_PROD_` で始まる名前で開発兼検証環境の `.env` から渡す |
| 資源の上限 | 本番環境の上限の既定はメモリ 2GB・CPU 1 個。管理者が決める最大値の既定はメモリ 4GB・CPU 2 個。持ち主はその範囲で変える |
| 調査の中継 | 読み取りと `docker exec` を許す。止める、消す、作るは許さない。記録を 90 日残して画面に出す。中継で読んだ秘密が AI の接続先に送られることは許す |
| 監視と通知 | 1 分ごとに試し、応答が無いか 5xx が 3 回続いたら止まったとみなす。止まった、戻った、自動で戻した（リリース、調整値）をメールで知らせる。宛先は接続設定のメールアドレス。送れなければ 3 回まで送り直し、画面に出す |
| メール | 社内のメール中継サーバーに、ポート 587 の STARTTLS と送信専用のアカウントで送る。送信元は送信専用のアドレス |
| 公開アプリ | 本番環境に別に登録する。ポートで振り分ける。開ける人は本番と開発兼検証環境で別々に決める。開発兼検証環境の公開アプリは制限しない |
| NAS と SMB 共有 | 本番環境でも NAS をマウントできる。SMB 共有は本番環境には作らない |
| 一生の終わり | 管理者が、開発兼検証環境と本番環境の組の持ち主を変えられる。本番環境と開発兼検証環境は別々に消し、本番環境があるあいだは開発兼検証環境を消せない。IT 部門に引き継いだあとの本番の扱いは IT 部門が決める |
| そのほか | 同じ本番環境への操作が重なったら、後の操作を断る。基盤を更新する間、本番が止まることは許す。ライブラリの更新に気づくのは持ち主と AI |

## 2. チェックの結果

### 決まっていないこと（14 件）

確認事項の 1 から 14 で伺います。

| 問い | 何が決まっていないか | 決めないと起きること |
|---|---|---|
| 1 | 本番環境の名前 | 開発兼検証環境の名前は 30 文字まで使えるので、「名前-prod」のように付けると 30 文字を超えることがある |
| 2 | 公開アプリが 0 件のときの、起動の確認と監視 | 初めてのリリースは公開アプリを登録する前に行うので、何を確かめれば「起動した」とするかが決まらない |
| 3 | 初めてのリリースで起動しなかったとき | 戻す前の版が無い |
| 4 | 起動を待つ時間の既定値と範囲 | 本番環境ごとに決める（前回の 10C）としたが、既定の値が無い |
| 5 | 監視を止める間 | リリース、再起動、調整値の変更、NAS のマウントによる作り直しの間にも監視が失敗を数え、止まったという誤報のメールが出る |
| 6 | 本番環境の停止と再開 | 1A と 2A の操作の一覧に、停止と再開が入っていない。いまは、無効化された利用者の環境を基盤が止めている |
| 7 | 本番環境があるあいだに、通知のメールアドレスが消されたとき | Git の種類を「なし」にするとメールアドレスも消え、メールを送れなくなる |
| 8 | 持ち主を変えるときの細かい扱い | 環境の数の上限、名前の重複、接続設定、SMB 共有の名前と権限の扱いが決まっていない。作業フォルダの `.env` に元の持ち主のパスワードとキーが残り、新しい持ち主が読める |
| 9 | 本番環境を持つ利用者を無効化するとき | いまの規則のままでは、部門の人が使っている本番も黙って止まる |
| 10 | 本番環境を削除するときの確認 | いまの確認の文言は「Git に保管していない変更」で、本番のデータが消えることを知らせない |
| 11 | アプリに `.env.example` が無いリリース | `.env` の項目を比べる相手が無い |
| 12 | 公開用のポートの範囲 | 本番の分だけ使う数が増える。いまの範囲は 100 個 |
| 13 | サーバー全体の資源 | 本番環境は常に動くので、合計がサーバーの資源を超えることがある |
| 14 | 前の版に戻したあと、もう一度戻すとき | 「1 つ前」が何を指すかが決まっていない |

### 決めたことどうしの食い違い

食い違いはありませんでした。見直したのは次の組です。

- 「AI ができることは人間もできる」と、秘密を `.env` から渡すこと: 画面では入力欄から渡せばよく、食い違いません。
- 自動で前の版に戻すことと、前の版に戻してもデータは戻らないこと: 自動で戻すときも、データは戻らないことをメールに書けば食い違いません。
- 本番環境での NAS のマウントと、監視: マウントを変えると環境の作り直しで本番が止まります。これは監視を止める間（問い 5）で扱います。

### 既にある要件で、変更要件定義書で直すもの

| 既にある要件 | 直すこと |
|---|---|
| `RQ-NF-ENVIRONMENT-ISOLATION` | 「環境から、ほかの環境へ直接は通信できない」の例外として、調査の中継を通して自分の本番環境の入れ子の Docker を操作できることを書く。サーバー本体の Docker のソケットを渡さないことは変えない |
| `RQ-NF-TWO-ROLES-AND-OWNERSHIP` | 「例外の運用は無い」に、管理者による持ち主の変更を足す |
| `RQ-FT-OPERATE-ENVIRONMENT`、`RQ-DT-ENVIRONMENT`、環境の一覧画面と詳細画面 | 環境に、開発兼検証環境と本番環境の種類を足す。本番環境の操作と表示を足す |
| 本番環境には当てはめない既にある要件 | 環境の画面を開く、セットの取り込み、最初の会話、SMB 共有、画面の言語、セットの新しい版の印、権限の既定の自動モード、Git の道具、共通のスキルの配置。この 9 つは本番環境では行わないと書く |
| `RQ-FT-LIMIT-ENVIRONMENT-COUNT` | 本番環境は数えないと書く |
| `RQ-FT-STOP-DISABLED-USER-ENVIRONMENTS` | 本番環境の扱い（問い 9）を書く |
| `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` と環境の削除の 1-2 の行 | 本番環境があれば開発兼検証環境を消せないことと、本番環境の削除の確認（問い 10）を書く |
| `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`、`RQ-UI-SETTINGS-COMMAND` | 本番環境の操作のコマンドを足す |
| `RQ-FT-READ-SECRETS-FROM-DOTENV`、`RQ-FT-CHECK-DOTENV-BEFORE-READ` | `APPLAB_PROD_` で始まる変数を足す |
| `RQ-FT-REGISTER-CONNECTION-SETTINGS` | 本番環境を作るにはメールアドレスが要ることと、問い 7 の扱いを書く |
| `RQ-FT-PROVIDE-COMMON-SKILLS`、`RQ-FT-GUIDE-SETTINGS-COMMAND` | 共通のスキルに案内を足す。足すのは、リリースの頼み方、調整値を compose の変数で書くこと、DB の移行は起動時に行うこと、本番は調べるだけにすること、本番のデータを写さないこと、ライブラリの更新を確かめること |
| `RQ-DT-ENVIRONMENT-DATA-RETENTION` | 本番のデータはリリースでも前の版に戻しても変えないことを書く |
| `RQ-EX-CONTROL-CONTAINERS` | 本番環境のコンテナの作成と操作を足す |
| 新しく足す外部連携 | 社内のメール中継サーバー（SMTP）での通知の送信 |
| `RQ-NF-AVAILABILITY-NOT-REQUIRED` | 変えない。業務課題の「止めずに直す」は、リリースと前の版に戻す範囲の話で、可用性の要求は無いままにする |

### 残る危険（要件定義書に書いて受け入れるもの）

| 危険 | 扱い |
|---|---|
| 社内のメールサーバーで送れるかを確かめていない | 本番のサーバーで確かめるまで、メールの要件は「手で確かめる項目」として残す。いまも、本番の Linux サーバーが要る手で確かめる項目が 4 件残っている |
| 中継で `docker exec` を許すので、AI が本番を直接書き換えることは仕組みでは止められない | 記録を画面に出すことと、共通のスキルの決まりで抑える |
| 本番のデータを開発兼検証環境へ写すことも、仕組みでは止められない | 共通のスキルの決まりで抑える |

## 確認事項

どれも互いの答えで選択肢が変わらないので、まとめてお出しします。推奨以外を選ぶときは、理由を一言添えてください。

**1. 本番環境の名前**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 本番環境には名前を付けない。画面では「開発兼検証環境の名前（本番）」と表示し、`applab` では `--env 名前 --prod` で指す | 名前の長さと重複の問題が起きない |
| B | 「開発兼検証環境の名前-prod」と自動で付け、開発兼検証環境の名前を 25 文字までにする | 既にある名前の決め事が変わる |
| C | その他（自由に書く） | — |

推奨: A。名前の規則を変えずに済みます。

**2. 公開アプリが 0 件のときの、起動の確認と監視**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 本番の公開アプリを 1 つ以上登録するまで、リリースを断る（「先に本番の公開アプリを登録してください」）。公開アプリは、アプリが動く前でも登録できる | 起動の確認と監視は、いつも公開アプリへの接続でできる。URL を持たないアプリ（定期の処理だけのもの）は本番に出せない |
| B | 公開アプリが 0 件なら、compose のコンテナがすべて動いているかで確かめる | URL を持たないアプリも出せる。確かめ方が 2 通りになる |
| C | その他（自由に書く） | — |

推奨: A。基盤の業務課題は、アプリを URL で部門の人に使ってもらうことなので、URL を持つアプリだけで足ります。

**3. 初めてのリリースで起動しなかったとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 戻す前の版が無いので、そのままにする。`applab` の出力とメールで「起動しませんでした。戻す版がありません」と知らせる | まだ部門の人が使っていないので、困る人がいない |
| B | 本番のコンテナを止める | 止める処理が増える |
| C | その他（自由に書く） | — |

推奨: A。初めてのリリースでは、止まって困る利用者がまだいません。

**4. 起動を待つ時間の既定値と範囲**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 既定 2 分。1 分から 30 分まで、1 分刻みで変えられる | 多くのアプリは既定のままで足り、時間のかかるアプリにも合わせられる |
| B | 既定 5 分、1 分から 60 分まで | 戻すまでの停止が長くなる |
| C | その他（自由に書く） | — |

推奨: A。前回の推奨の 2 分を既定にし、範囲で個々のアプリに合わせます。

**5. 監視を止める間**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤が本番環境を操作している間は、監視を止める。対象の操作は、リリース、前の版に戻す、再起動、調整値と上限の変更、NAS のマウントによる作り直し。本番環境が停止中の間も止める。操作が終わったら、起動の確認の結果から監視を始め直す | 誤報が出ない。操作の結果は、起動の確認と自動の戻しのメールで知らせる |
| B | 止めない | 操作のたびに、止まった、戻ったのメールが出ることがある |
| C | その他（自由に書く） | — |

推奨: A。持ち主の操作による停止で「止まりました」と知らせても、役に立たないためです。

**6. 本番環境の停止と再開**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | いまの環境と同じく、画面と `applab` で停止と再開ができる | 無効化された利用者の本番環境を、持ち主を変えたあとに再開できる。既にある操作を使い回せる |
| B | できない（再起動と削除だけ） | 止めたいときは削除するしかない。無効化で止まった本番環境を再開できない |
| C | その他（自由に書く） | — |

推奨: A。既にある操作を本番環境にも当てはめるだけで済みます。

**7. 本番環境があるあいだに、通知のメールアドレスが消されたとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 断る。「本番環境があるあいだは、メールアドレスを消せません」と出す。Git の種類を「なし」にする変更も同じく断る | 通知が届かなくなることが無い |
| B | 許し、通知を送れないことを画面に出す | 止まっても気づけない |
| C | その他（自由に書く） | — |

推奨: A。メールは運用に必須なので、届かなくなる変更を止めます。

**8. 持ち主を変えるときの扱い**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 次の 7 つの規則にする（下の表） | 新しい持ち主が、すぐにアプリを直し続けられる。元の持ち主の秘密は残らない |
| B | 持ち主の記録だけを変え、環境は作り直さない | 環境の中の AI と Git は、元の持ち主のキーとトークンで動き続ける |
| C | その他（自由に書く） | — |

案 A の規則:

| 規則 | 内容 |
|---|---|
| 誰が行うか | 管理者が、利用者の管理画面と `applab` で、開発兼検証環境と本番環境の組ごとに、新しい持ち主を選ぶ |
| 断る場合 | 新しい持ち主が、環境の数の上限に達しているとき。同じ名前の環境を持っているとき。メールアドレスを登録していないとき |
| 開発兼検証環境 | 新しい持ち主の接続設定で作り直す。作業フォルダ、会話の記録、本番のデータは残す |
| 元の持ち主の秘密 | 作業フォルダの直下の `.env` から、基盤が決めた名前の変数（`APPLAB_` で始まるもの）を消す。元の持ち主のパスワードとキーを、新しい持ち主が読めないようにするため |
| SMB 共有 | 名前は新しい持ち主の名前に変わる。元の持ち主を権限から外し、新しい持ち主を読み書きにする |
| そのまま残すもの | 開ける人の指定と、中継の記録 |
| 通知 | 新しい持ち主にメールで知らせる |

推奨: A。B では、新しい持ち主の操作が、元の持ち主の AI のキーと Git のトークンで行われます。

**9. 本番環境を持つ利用者を無効化するとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 無効化の確認に「この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください」と知らせる。`applab` では、`--yes` を付けないと、この知らせを出して何もしない | 管理者が気づかずに本番を止めることを防げる |
| B | 本番環境は止めずに動かし続ける | 持ち主のいない本番が動き続け、止まっても知らせを受ける人がいない |
| C | その他（自由に書く） | — |

推奨: A。いまの「戻せない操作の確認」の仕組みを使い回せます。

**10. 本番環境を削除するときの確認**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | いまと同じく名前の入力で確かめ、「本番のデータも消えます。戻せません」と表示する。`applab` は `--yes` が要る | 部門の人のデータが消えることを、削除の前に知らせられる |
| B | いまの環境の削除と同じ確認のままにする | 本番のデータが消えることを知らせない |
| C | その他（自由に書く） | — |

推奨: A。本番の削除で消えるのは、部門の人のデータです。

**11. アプリに `.env.example` が無いリリース**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 項目を比べずにリリースする（要る項目は無いものとして扱う） | 環境変数を使わないアプリはそのまま出せる。項目を書き忘れると、本番で起動せずに自動で戻る |
| B | 断る（「.env.example がありません」） | 書き忘れを防げる。環境変数を使わないアプリにも空のファイルが要る |
| C | その他（自由に書く） | — |

推奨: A。書き忘れても、起動の確認と自動の戻しで本番は守られます。

**12. 公開用のポートの範囲**

いまの範囲は 20000〜20099 の 100 個です。登録 20 人がそれぞれ本番環境を持つと、足りなくなる見込みがあります。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 既定の範囲は変えない。足りなくなったら、管理者が設定ファイルで広げる。ポートの空きが無いときの理由の表示は、いまと同じ | 作るものは増えない。広げるときに、サーバーのファイアウォールで開けるポートも増やす |
| B | 既定の範囲を 20000〜20999 の 1000 個に広げる | 足りなくなりにくい。ファイアウォールで開けるポートが最初から多い |
| C | その他（自由に書く） | — |

推奨: A。トライアルの 1 部門では足りる見込みで、範囲は設定で変えられます。

**13. サーバー全体の資源**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤はサーバー全体の合計を見ない。管理者がサーバーの使用量を見て、本番環境の最大値を決める | 作るものは増えない。本番環境が増えると、サーバーの資源が足りなくなることがある |
| B | 本番環境の上限の合計が、設定ファイルで決めた量を超えたら、本番環境を作れないようにし、上限も上げられないようにする | 資源の取り合いを防げる。合計の計算と設定が増える |
| C | その他（自由に書く） | — |

推奨: A。トライアルの規模では、管理者がサーバーを見て決めれば足ります。

**14. 前の版に戻したあと、もう一度戻すとき**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 戻したあとは、それ以上戻せない（前の版は無い状態になる）。もっと前の版は、開発兼検証環境で戻してリリースし直す | 「前の版」が何を指すかが一通りに決まる |
| B | もう一度戻すと、戻す前の版に戻る（戻すのを取り消す） | 起動しなかった版に戻ることがある |
| C | その他（自由に書く） | — |

推奨: A。自動の戻しのあとに起動しなかった版へ戻ることを防げます。

この 14 問に答えをいただいたら、`applab` のコマンド（引数、出力、終了コード、エラー時の表示）と画面の項目を伺います。そのあと、変更要件定義書を書きます。

## 35. ユーザー（2026-11-30 10:52）

1 A
2 A
3 A
4 A
5 A
6 A
7 A
8 A
9 A
10 A
11 B
12 B
13 A
14 A

## 36. Claude

> 🔧 `Bash` Read existing screen and command specs

> 🔧 `Bash` Record the 14 answers in operations.md

14 問の答えを、`docs/operations.md` の 10 章（決定の記録）に書きました。

## 前回の答え

| 問い | 選ばれた案 |
|---|---|
| 1 | A。本番環境には名前を付けず、「開発兼検証環境の名前（本番）」と表示する |
| 2 | A。本番の公開アプリを 1 つ以上登録するまで、リリースを断る |
| 3 | A。初めてのリリースで起動しなければ、そのままにして知らせる |
| 4 | A。起動を待つ時間は既定 2 分、1〜30 分 |
| 5 | A。基盤が本番環境を操作している間と、停止中は、監視を止める |
| 6 | A。本番環境も、画面と `applab` で停止と再開ができる |
| 7 | A。本番環境があるあいだは、メールアドレスを消す変更を断る |
| 8 | A。持ち主の変更は 7 つの規則で行う（環境を作り直す、`APPLAB_` で始まる変数を消す、SMB 共有を付け替える、など） |
| 9 | A。本番環境を持つ利用者を無効化するときは、本番が止まることを知らせる |
| 10 | A。本番環境を削除するときは、「本番のデータも消えます。戻せません」と知らせる |
| 11 | **B。`.env.example` が無ければ、リリースを断る（「.env.example がありません」）** |
| 12 | **B。公開用のポートの範囲の既定を、20000〜20999 の 1000 個に広げる** |
| 13 | A。基盤は、サーバー全体の資源の合計を見ない |
| 14 | A。前の版に戻したあとは、それ以上戻せない |

11 と 12 は推奨と違う案です。要件定義書には「ユーザーの選択（理由は特に無い）」と書きます。12 を選んだので、サーバーのファイアウォールで開けるポートも 1000 個になります。

## コマンドと画面の案

ここまでの答えから、`applab` のコマンドと画面の案を作りました。書き方は、今のコマンドの仕様と同じです。成功は終了コード 0、失敗は理由を標準エラー出力に出して終了コード 1 にします。文言と入力の検査は画面と同じにし、秘密は引数で受け取らず `.env` から読みます。

### 本番環境のコマンド（新しく足すもの）

対象の指し方は次のとおりです。

- `--env <開発兼検証環境の名前>` で、その開発兼検証環境の本番環境を指す。付けなければ、コマンドを実行した開発兼検証環境の本番環境が対象になる。
- 本番環境がまだ無ければ、作成以外のコマンドは「本番環境はありません」で失敗する。

| コマンド | 目的 | 引数とオプション | 出力 | エラー時の表示 |
|---|---|---|---|---|
| `applab prod create` | 本番環境を作る | `--env` | 「依頼を受け付けました」 | 「本番環境は既にあります」「接続設定にメールアドレスを登録してください」「ほかの操作を実行中です」 |
| `applab prod show` | 本番環境の詳細を見る | `--env` | 1 行に 1 項目。<br>・状態（作成中、稼働中、リリース中、前の版に戻し中、停止中、起動しませんでした）<br>・監視（動いている、止まっている、監視していない）<br>・リリースした版（コミットと日時）、前の版（無ければ「無し」）<br>・最後のリリースと調整値の変更の結果（「起動しなかったので前の版に戻しました」など）<br>・公開アプリ（名前と URL）、上限（メモリと CPU。最大値も添える）、起動を待つ時間、NAS のマウント<br>・通知のメールを送れなかったことの知らせ | 共通の扱いのとおり |
| `applab prod release` | 本番にリリースする | `--commit <コミット>`（付けなければ最新のコミット）、`--env` | コミットしていない変更があれば、先に「コミットしていない変更は含めていません」。そのあと「依頼を受け付けました」 | 「先に本番の公開アプリを登録してください」「.env.example がありません」「本番の .env に次の項目がありません: 名前, 名前」「そのコミットはありません」「ほかの操作を実行中です」 |
| `applab prod rollback` | 前の版に戻す | `--yes`、`--env` | `--yes` が無ければ、「前の版（コミット）に戻します。データは戻りません。戻すときは --yes を付けて実行し直してください」を出し、何もしない。`--yes` があれば「依頼を受け付けました」 | 「戻せる前の版がありません」「ほかの操作を実行中です」 |
| `applab prod restart` | 本番のアプリを再起動する | サービスの名前（付けなければすべて）、`--env` | 「依頼を受け付けました」 | 「そのサービスはありません」「ほかの操作を実行中です」 |
| `applab prod stop` と `applab prod resume` | 本番環境を停止する、再開する | `--env` | 「依頼を受け付けました」 | 「ほかの操作を実行中です」 |
| `applab prod delete` | 本番環境を削除する | `--yes`、`--env` | `--yes` が無ければ、「本番のデータも消えます。戻せません。削除するときは --yes を付けて実行し直してください」を出し、何もしない。`--yes` があれば「依頼を受け付けました」 | 「ほかの操作を実行中です」 |
| `applab prod env list` | 本番の `.env` の項目を見る | `--env` | 1 行に 1 件、項目の名前と値。秘密は末尾 4 文字だけ出す。0 件なら「項目はありません」 | 共通の扱いのとおり |
| `applab prod env set` | 本番の調整値を変える、足す | 項目の名前、値、`--env` | 「依頼を受け付けました」。結果（反映した、または前の `.env` に戻した）は `applab prod show` で見る | 「項目の名前は半角の英大文字、数字、下線にしてください」「ほかの操作を実行中です」 |
| `applab prod env secret` | 本番の秘密を変える、足す | 項目の名前、`--env`。値は `.env` の `APPLAB_PROD_<項目の名前>` から読む | `env set` と同じ | `env set` と同じものと、秘密の読み取りの規則のエラー |
| `applab prod env unset` | 本番の `.env` から項目を消す | 項目の名前、`--env` | `env set` と同じ | 「その項目はありません」 |
| `applab prod limit` | 本番環境のコンテナ全体の上限を変える | `--memory <GB>`、`--cpus <個数>`（片方だけでもよい）、`--env` | 「依頼を受け付けました」 | 「上限は最大でメモリ 4GB、CPU 2 個です」（管理者が決めた値を出す） |
| `applab prod wait` | 起動を待つ時間を変える | 分（1〜30）、`--env` | 「起動を待つ時間を変えました」 | 「1 から 30 までの分で指定してください」 |
| `applab prod audit` | 中継の記録を見る（直近 90 日） | `--env` | 1 行に 1 件、新しい順に、日時、操作の種類、`docker exec` で実行したコマンド。0 件なら「記録はありません」 | 共通の扱いのとおり |

### 今のコマンドに足すもの

| コマンド | 足すこと |
|---|---|
| `applab app`、`applab viewer`、`applab nas` | `--prod` を付けると、本番環境が対象になる |
| `applab env list`、`applab env show` | 本番環境の有無と状態を出す |
| `applab env delete` | 本番環境があれば「先に本番環境を削除してください」で断る |
| `applab settings git` | 本番環境があるあいだに、`--kind none` にするかメールアドレスを消そうとしたら、「本番環境があるあいだは、メールアドレスを消せません」で断る |
| `applab user disable` | 本番環境を持つ利用者なら、`--yes` が無いときの知らせに「この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください」を足す |
| `applab user transfer`（新しく足す。管理者だけ） | 引数は、今の持ち主のユーザー名、開発兼検証環境の名前、新しい持ち主のユーザー名。出力は「依頼を受け付けました」。断るときは、上限、名前の重複、メールアドレスの未登録、「この操作は管理者だけができます」の文言を出す |

### 画面

| 画面 | 変えること |
|---|---|
| 環境の一覧画面 | 開発兼検証環境ごとに、本番環境の状態（無し、稼働中、停止中、止まっている など）を出し、本番環境の詳細画面への入口を置く |
| 環境の詳細画面（開発兼検証環境） | 「本番環境を作る」のボタンを足す |
| 本番環境の詳細画面（新しく足す） | `applab prod show` と同じ項目を表示する。リリース（コミットの入力欄。空なら最新）、前の版に戻す、再起動、停止、再開、削除のボタンを置く。本番の `.env` の項目の一覧と変更（秘密は入力欄で受け取る）、上限、起動を待つ時間、公開アプリと開ける人、NAS のマウント、中継の記録も扱う。確認の文言は、コマンドの `--yes` が無いときの文言と同じにする |
| 利用者の管理画面 | 利用者ごとの環境の一覧と、「持ち主を変える」の操作を足す。無効化の確認に、本番が止まることの知らせを足す |
| 個人設定画面 | 本番環境があるあいだは、メールアドレスを消す変更を断る |

## 確認事項

推奨以外を選ぶときは、理由を一言添えてください。

**1. 本番環境のコマンドの一覧と文言**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 上の表のとおりにする | 今のコマンドと同じ書き方で、前回までの答えをすべて満たす |
| B | 直すところがある（コマンドと直し方を書く） | 直したものを要件にする |
| C | その他（自由に書く） | — |

推奨: A。前回までの答えを、今のコマンドの書き方に当てはめた形です。

**2. 画面の変更**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 上の表のとおりにする。本番環境の操作は、新しい「本番環境の詳細画面」にまとめる | 画面が 1 つ増える。今の画面は、入口と表示を足すだけ |
| B | 本番環境の操作を、今の環境の詳細画面の中に入れる（画面を増やさない） | 1 つの画面に開発兼検証環境と本番環境の操作が並び、取り違えやすい |
| C | その他（自由に書く） | — |

推奨: A。本番環境への操作を、開発兼検証環境への操作と取り違えにくくなります。

**3. 時間のかかる本番の操作の終わり方**

対象は、リリース、前の版に戻す、調整値の変更、上限の変更などです。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 今の環境の操作と同じく、受け付けたら「依頼を受け付けました」で終わる。結果は `applab prod show` と画面で見る。自動で戻したときはメールでも知らせる | 今の決め事と同じ。AI は、`applab prod show` で結果を確かめてから持ち主に伝える（共通のスキルに書く） |
| B | 終わるまで待ち、結果を出してから終わる（最大で、イメージを作る時間と起動を待つ時間の合計） | AI はすぐ結果を伝えられる。コマンドが数分から 30 分以上待つことがあり、AI のコマンドの実行時間の上限に当たることがある |
| C | その他（自由に書く） | — |

推奨: A。起動を待つ時間を 30 分まで延ばせるので、終わるまで待つと AI のコマンドの実行時間の上限を超えることがあります。

**4. 開発兼検証環境から本番の Docker を使う方法**

調査の中継を使う方法です。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 開発兼検証環境に、本番の中継を指す Docker のコンテキスト `prod` を用意しておく。`docker --context prod logs web` のように、普段の `docker` のコマンドで使う。本番環境が無いときは、中継が「本番環境はありません」で断る | 決めていたとおり、普段の `docker` のコマンドで調べられる。人も端末から同じように使える |
| B | `applab prod docker logs web` のように、`applab` から中継に渡す | 使い方が `applab` にまとまる。`docker` の引数を `applab` が受け渡すので、作るものが増える |
| C | その他（自由に書く） | — |

推奨: A。2026-11-30 に決めた「普段の `docker` のコマンドで操作できる」をそのまま満たします。

**5. NAS のマウントを画面から頼めるようにするか**

今は、NAS のマウントの追加と解除は `applab nas` だけでできます。画面は一覧を表示するだけです。「AI ができることは人間もできる」に合わせるかを伺います。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 開発兼検証環境と本番環境の両方の詳細画面で、NAS のマウントの追加と解除を頼めるようにする | 強い要件に合う。今の画面に入力欄と確認（「環境を作り直します」）が増える |
| B | 今と同じく、画面は表示だけにする。人は端末で `applab nas` を実行する | 作るものは増えない。画面でできないことが残る |
| C | その他（自由に書く） | — |

推奨: A。「AI ができることは人間もできる」は強い要件とうかがったので、今の唯一の例外を埋めます。

この 5 問の答えをいただいたら、変更要件定義書（`.history/20261130-production-environment/change_requirements.md`）を書き、検査の道具での確認とレビューを済ませてから、読んでいただくようお願いします。

## 37. ユーザー（2026-11-30 10:58）

1 A
2 A
3 A
4 A
5 A

## 38. Claude

Answers recorded. Now writing the change requirements document; first reading the format rules and the previous change as a template.

> 🔧 `Bash` Read requirement writing rules and prior change

> 🔧 `Bash` Read prior change requirements template

> 🔧 `Bash` List headings of prior change and canonical requirements

> 🔧 `Bash` Read canonical requirements chapters 1-3 headers

> 🔧 `Bash` Read existing 1-2 self-decided items

> 🔧 `Bash` Read requirements chapters 3-3 to 7

> 🔧 `Read` /Users/notfolder/.claude/projects/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tool-results/bcfnsz3ki.txt

> 🔧 `Bash` Read prior change doc format sections

> 🔧 `Bash` Read prior change doc sections 3-7

> 🔧 `Bash` Read prior change doc chapters 4-7 and confirmation

> 🔧 `Bash` Check confirmation format, TS IDs, ID rules

> 🔧 `Bash` Check 1-2 format in change docs

Writing the change requirements document now (it's long). Then I'll run the checker and review it.

> 🔧 `Bash` Confirm IDs of existing requirements to revise

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/.history/20261130-production-environment/change_requirements.md

> 🔧 `Bash` Run requirement integrity checker on change doc

> 🔧 `Bash` Fix prose IDs and rerun checker

Checker passes. Now adding a few self-decided items I spotted in review to the 1-2 table.

> 🔧 `Bash` Add missing self-decided items to 1-2

> 🔧 `Bash` Write alignment report and check for leaked hosts

> 🔧 `Bash` Read back 1-2 table and backlog entry

> 🔧 `Bash` Update backlog and show working tree status

変更要件定義書を書き、検査の道具での確認とレビューを済ませました。ここで止まり、読んで確認していただくのを待ちます。

## 前回の答え

| 問い | 選ばれた案 |
|---|---|
| 1 | A。本番環境のコマンドは、前回の表のとおり |
| 2 | A。本番環境の操作は、新しい「本番環境の詳細画面」にまとめる |
| 3 | A。時間のかかる本番の操作は、受け付けたら「依頼を受け付けました」で終わる。結果は `applab prod show` で確かめる |
| 4 | A。本番の Docker は、環境の中の Docker のコンテキスト `prod` で使う |
| 5 | A。NAS のマウントは、環境と本番環境の両方の詳細画面からも頼める |

## 作った文書

| 文書 | 中身 |
|---|---|
| `.history/20261130-production-environment/change_requirements.md` | 変更要件定義書 |
| `external/mail/docs/research.md` | メールサーバーの調査レポート（操作の一覧を書き足した） |
| `external/mail/docs/alignment_report.md` | メールサーバーと要件の整合確認レポート。不整合は無い |
| `external/mail/.env.example` | メールサーバーの環境変数の名前の一覧 |

正本の `docs/requirements.md` は書き換えていません。正本には、実装のあとの実装後レビューで反映します。

まだコミットしていません。作業の決まりでは、確認をいただいたあとに、変更要件定義書をコミットして issue #3 に記録します。

`.history/BACKLOG.md` の次の変更の項目は、いまの状態に書き換えました。

## 要件の要約

**業務課題（3 件、新しく足した）:**

- `RQ-BK-RELEASE-VERIFIED-VERSION`: 確かめた版だけを本番に出す
- `RQ-BK-NOTIFY-PRODUCTION-DOWN`: 本番が止まったら、持ち主にすぐ知らせる
- `RQ-BK-INVESTIGATE-AND-TUNE-PRODUCTION`: 本番の不調を、持ち主と AI が調べて直せるようにする

**要件の件数:** 96 件です。既にある要件を直すものは、同じ ID で [削除] と [追加] の 2 行に分けて書きました。

| 種類 | 件数 | 主なもの |
|---|---|---|
| 機能と業務ルール（`RQ-FT`） | 41 | 本番環境の作成、リリース、前の版に戻す、本番の `.env` の変更と自動の戻し、上限、本番の調査の中継と記録、監視、通知のメール、持ち主の変更 |
| 画面とコマンド（`RQ-UI`） | 7 | 本番環境の詳細画面、本番の調査の中継（コンテキスト `prod`）、既にある 4 画面とコマンドの直し |
| データ（`RQ-DT`） | 20 | 本番環境、リリースした版、本番の `.env` の項目、中継の記録、本番環境と監視の状態遷移 |
| 外部連携（`RQ-EX`） | 2 | 社内のメール中継サーバーへの送信、Docker への指示の直し |
| 非機能（`RQ-NF`） | 5 | 環境の分け隔ての例外（中継）、管理者による持ち主の変更、AI の接続先に本番のデータが送られることを許す、本番の直接の書き換えは仕組みでは止めない |
| 運用（`RQ-OP`） | 2 | 本番のサーバーでのメールの確認、本番のデータのバックアップ |
| テスト用利用シナリオ（`RQ-TS`） | 12 | リリース、自動の戻し、中継、監視とメール、画面、持ち主の変更など |

既にある要件で直したものは次のとおりです。

- 用語の「環境」「持ち主」「公開アプリ」
- 業務フローと画面遷移図
- 公開アプリの登録（本番環境）
- NAS のマウントの依頼（画面からも、本番環境にも）
- コマンドの立場と、戻せない操作の確認
- 持ち主だけの操作と、同時の操作の扱い
- 公開アプリの上限（ポートの範囲の既定を 20000〜20999 に広げた）
- データベース、データの保持、設定ファイル
- 環境の分け隔て、役割と権限
- 運用の監視とバックアップの文

## 検査の道具の実行ログ

```
$ python3 ~/.claude/skills/isdd-spec/scripts/rq_integrity_checker.py .history/20261130-production-environment/change_requirements.md --base docs/requirements.md
文書種別: 変更要件定義書（[追加] / [削除] を検出）。RQ-BZ の存在確認は省く
確認の記録: 未チェック
✓ 全てのチェックに合格しました
  - RQ-* 総数: 96
  - RQ-BK-*: 7件
  - 非BK/BZ要件: 88件
  - BKマッピング欠落: 0件
  - 孤立BK: 0件
  - フォーマット違反: 0件
  - 受け入れテスト欠落: 0件（シナリオ 12 本）
```

最初の実行では、本文の説明に書いた 2 つの ID（無効化された利用者の扱い、可用性）に業務課題が無いという指摘が 2 件出ました。ID を名前に書き換えて直し、上のとおり合格しています。

## 依頼に無く自分で決めた項目（1-2 の表）

| 項目 | 決めた内容 | 根拠（最小案か、依頼のどこから推測したか） | 承認（承認済 / 未確認） |
|---|---|---|---|
| 監視の接続の仕方 | 本番の公開アプリごとに、本番環境の中でアプリが待ち受けるポートの `/` へ HTTP の GET を送る。応答を待つのは 10 秒まで。転送の応答（3xx）は動いているとみなし、転送先は追わない。応答が無いか 5xx なら失敗 | 最小案。回答「応答が無いか 5xx なら失敗とし、関門を通らないので 401 や 403 を返すアプリも動いているとみなす」から組み立てた | 未確認 |
| 戻ったとみなす基準 | 止まったとみなしたあと、接続が 1 回でも成功したら戻ったとみなす | 最小案 | 未確認 |
| 起動の確認の仕方 | 起動を待つ時間のあいだ、5 秒ごとに本番の公開アプリのすべてへ監視と同じ接続を試し、すべてが 1 回ずつ成功したら起動したとみなす | 最小案。回答「待つ時間の中で、本番の公開アプリのすべてが応答すれば起動したとみなす」から組み立てた | 未確認 |
| 監視を始める時機 | 最初のリリースで起動の確認が済んでから監視を始める。本番の公開アプリが 0 件になったら「監視していない」にする | 最小案。リリースの前はアプリが無く、止まったと誤って知らせるため | 未確認 |
| compose のファイル | リリースでは、作業フォルダの直下にある docker compose の既定の名前のファイル（`compose.yaml` など）を使う。無ければ「compose のファイルがありません」で断る | 最小案。本番環境のアプリは docker compose で動かすと決めたため | 未確認 |
| `.env.example` と本番の `.env` の比べ方 | 作業フォルダの直下の `.env.example` の `名前=` の行の名前が、すべて本番の `.env` にあるかを比べる。本番の `.env` にだけある項目は、そのまま残す | 最小案。回答「`.env.example` と本番の `.env` の項目を比べ、足りなければ止める」から組み立てた | 未確認 |
| リリースのときの環境の状態 | 環境が稼働中のときだけリリースできる。停止中なら「環境を再開してからリリースしてください」で断る。作業フォルダが Git リポジトリでなければ「作業フォルダが Git リポジトリではありません」で断る。前の版に戻す、再起動、本番の `.env` と上限の変更は、環境が停止中でもできる | 最小案。コミットの中身は作業フォルダの Git から取り出すため | 未確認 |
| コミットしていない変更の判定 | 作業フォルダに、コミットしていない変更か、Git で管理していないファイル（`.gitignore` で無視されるものを除く）があれば、「コミットしていない変更は含めていません」を出す | 最小案。既存の「Git に保管していない変更」の調べ方に合わせた | 未確認 |
| 本番環境の状態 | 作成中、稼働中、リリース中、前の版に戻し中、変更中、停止中、起動しませんでした、エラーの 8 つ。変更中は、本番の `.env` の変更、上限の変更、再起動、NAS のマウントによる作り直しの間。エラーは、本番環境の作成に失敗したとき | 回答で決めた 6 つ（作成中、稼働中、リリース中、前の版に戻し中、停止中、起動しませんでした）に、同時の操作を断るための「変更中」と、既存の環境と同じ「エラー」を足した | 未確認 |
| 前の版でも起動しなかったとき | 自動で戻した前の版も起動の確認に通らなければ、「起動しませんでした」の状態にして、メールで知らせる。本番の `.env` を自動で前に戻しても起動しないときも同じ | 最小案。戻す先がそれ以上無いため | 未確認 |
| 通知のメールの件名 | 「[applab] 環境の名前（本番）: 」に続けて、「止まりました」「戻りました」「起動しなかったので前の版に戻しました」「起動しなかったので本番の .env を前に戻しました」「起動しませんでした」「持ち主になりました」のどれか | 最小案 | 未確認 |
| 通知のメールの本文 | 日時、本番環境、知らせの内容、公開アプリの名前と URL、基盤の本番環境の詳細画面の URL。前の版に戻したときは「本番のデータは戻っていません」を添える。持ち主の変更の知らせは、環境の名前と、変えた管理者のユーザー名 | 最小案。回答「戻す前に『データは戻りません』と知らせる」に合わせた | 未確認 |
| 通知のメールを送れなかった知らせを消す時機 | 次にその本番環境の通知のメールを送れたら消す | 最小案 | 未確認 |
| 本番の `.env` の項目の名前と値 | 名前は半角の英大文字、数字、下線で 1〜100 文字、先頭は英大文字。値は 0〜4000 文字で、改行を含まない。違反は「項目の名前は半角の英大文字、数字、下線にしてください」「値に改行は使えません」「値は 4000 文字までです」 | 最小案。名前の規則は、回答で承認したコマンドの文言に合わせた | 未確認 |
| 本番の秘密の見分け方 | `applab prod env secret` と画面の秘密の入力欄で足した項目を秘密として記録し、一覧と画面には末尾 4 文字だけ出す | 最小案。既存の「キーとトークンの表示」と同じ扱い | 未確認 |
| 本番の `.env` の変更の反映 | 変えたあと、基盤が本番環境で `docker compose up -d` を実行し、変わった項目を使うサービスだけを作り直す | 最小案。docker compose は、設定が変わったサービスだけを作り直す | 未確認 |
| 本番環境の上限の指定の仕方 | メモリは GB の整数、CPU は個数の整数。1 以上、管理者が決めた最大値以下 | 最小案 | 未確認 |
| 中継で許す操作 | 読み取り（コンテナ、イメージ、ボリューム、ネットワークの一覧と詳細、ログ、使用量、プロセスの一覧、コンテナの変更点の一覧、コンテナからのファイルの取り出し、Docker の情報と版）と、コマンドの実行（`docker exec`）。それ以外（作成、起動、停止、再起動、削除、コンテナへのファイルの書き込み、イメージの取得と作成、ネットワークとボリュームの操作）は「この操作は本番の調査の中継では使えません。applab で頼んでください」で断る | 2026-11-30 の決定「読み取り（ログ、使用量、設定、ファイルの取り出し）とコマンドの実行を許す。止める、消す、作るは許さない」から組み立てた。断るときの文言は最小案 | 未確認 |
| 本番環境が停止中のときの中継 | 「本番環境は停止中です」で断る | 最小案 | 未確認 |
| Docker のコンテキストを用意する時機 | 環境の起動のときに、環境の中に Docker のコンテキスト `prod` を用意する。本番環境が無いときは、中継が「本番環境はありません」で断る | 最小案。回答「開発兼検証環境に、本番の中継を指す Docker のコンテキスト `prod` を用意しておく」から組み立てた | 未確認 |
| 本番環境の公開アプリの上限と既定 | 既存の公開アプリの規則（1 つあたりの上限は既定 5、名前とポートの規則、登録した直後に開ける人は持ち主だけ）を、本番環境にも当てはめる | 最小案。回答「いまの公開アプリと同じ仕組みで、本番環境に別に登録する」から推測 | 未確認 |
| 本番環境の NAS のマウントの規則 | 既存の規則（アプリ用フォルダの中だけ、`/mnt/nas/` の下だけ、5 件まで、接続できないときは書き込みできない空のフォルダと警告）を、本番環境にも当てはめる | 最小案。回答「NAS のマウントは本番環境でも使える（開発兼検証環境と同じ依頼の仕方）」から推測 | 未確認 |
| NAS のマウントの依頼の知らせ | 画面とコマンドで本番環境の NAS のマウントを頼むときは、先に「本番環境を作り直します。本番のアプリが止まります」と出す。画面から環境の NAS のマウントを頼むときは「環境を作り直します。会話が中断します」と出す | 最小案。既存のコマンドの知らせに合わせた | 未確認 |
| 本番環境で入れ子の Docker を起動できないとき | 既存の環境と同じく、本番環境は稼働中にし、本番環境の詳細画面に「Docker を起動できませんでした」と表示する。アプリは動かないので、監視が止まったと知らせる | 最小案。既存の「入れ子の Docker を起動できないとき」と同じ扱い | 未確認 |
| 持ち主を変えるときの、停止中の環境 | 停止中なら作り直さず、次に再開するときに新しい持ち主の接続設定で起動する。作業フォルダの `.env` から `APPLAB_` で始まる変数を消すのは、停止中でも持ち主を変えたときに行う | 最小案 | 未確認 |
| 持ち主を変えるときの本番環境 | 本番環境は作り直さない。本番の `.env`、本番のデータ、中継の記録はそのまま残る | 最小案。本番環境は AI と Git の接続設定を使わないため | 未確認 |
| 持ち主を変える画面 | 利用者の管理画面で利用者を選ぶと、その人の環境の一覧が出る。環境ごとに、新しい持ち主のユーザー名を入力して変える | 最小案。既存の「開ける人の指定の仕方」（ユーザー名を入力する）に合わせた | 未確認 |
| 持ち主を変えたときのメール | 新しい持ち主にだけ、件名「持ち主になりました」のメールを送る。元の持ち主には送らない | 回答「新しい持ち主にメールで知らせる」のとおり。元の持ち主に送らないのは最小案 | 未確認 |
| 中継の記録を消す時機 | 基盤の監視の処理が、90 日を過ぎた記録を 1 日 1 回消す | 最小案 | 未確認 |
| リリースした版の記録 | 本番環境ごとに、今の版と前の版のコミットとリリースした日時だけを残す | 最小案。前の版は 1 つだけに決めたため | 未確認 |
| メールサーバーの接続情報の置き場所 | メールサーバーのホスト名、ポート、送信専用のアカウント、送信元のアドレスは、基盤のサーバーの `.env` に書く。環境と本番環境の中からは読めない | 既存の決め事「接続先と認証情報は `.env` だけに書く」に合わせた | 未確認 |
| 本番環境の上限の置き場所 | 本番環境の上限の既定値（メモリ 2GB、CPU 1 個）と最大値（メモリ 4GB、CPU 2 個）は、設定ファイルに書く | 既存の「環境の資源の上限」を設定ファイルで決めるのと同じ扱い | 未確認 |
| 中継の記録に残す操作 | 中継が通した操作に加えて、断った操作も記録する | 最小案。許さない操作を AI が試したことも、持ち主が確かめられるようにするため | 未確認 |
| 本番環境を消したときの記録 | 本番環境を削除すると、リリースした版、本番の `.env` の項目、中継の記録も消す | 最小案。既存の「環境の削除」で関連するデータを一体で消すのと同じ扱い | 未確認 |
| 本番環境の件数の見込み | 1 年後の想定は本番環境 300 件未満（環境と同じ） | 最小案。本番環境は環境 1 つにつき 1 つまでのため | 未確認 |
| 公開用のポートの範囲（既存の行を置き換える） | 公開アプリに割り当てるサーバーのポート番号の範囲を設定ファイルで決める。既定は 20000〜20999。空きが無ければ「公開用のポートに空きがありません」と表示して登録を止める | ユーザーの選択（理由は特に無い）。既存の行の既定 20000〜20099 を変えた | 未確認 |
| ログと監視（既存の行を置き換える） | 一般的な動作ログとエラーログだけを出す。監査ログは設けない。監視は本番環境のアプリだけを対象にする（`RQ-FT-MONITOR-PRODUCTION-APPS`）。基盤そのものの監視は設けない | 回答で本番環境の監視を足したため、既存の行の「監視、アラートは設けない」を直した | 未確認 |

## お願い

1. `.history/20261130-production-environment/change_requirements.md` を開いて読んでください。
2. 直してほしい所があれば、項目と直し方をお知らせください。上の 1-2 の表は、1 行ずつ直せます。
3. 直す所が無ければ、末尾の「確認の記録」にチェックを入れてから、確認したとお答えください。開くのが難しければ「全文を出して」とお答えください。全文をこの会話に出します。

画面を持つ変更ですが、画面イメージ（4-5）は文書に入れていません。画面の項目は、3 章の「画面ごとの仕様」の表を見てください。設計書は読んでいただかなくてかまいません。

確認をいただいたら、技術の選定などの設計の判断の案をお出しします。

## 39. ユーザー（2026-11-30 11:36）

要件に画面イメージがないのですが、正しいですか？

## 40. Claude

> 🔧 `Bash` Check rules on screen images in requirements

> 🔧 `Bash` Read 4-5 screen image rule and design mockups

> 🔧 `Bash` Read existing screen mockups in design

> 🔧 `Bash` Add Mermaid screen images to change doc 4-5

正しくありません。isdd の要件定義書の決まりでは、画面ごとに画面イメージを「4-5. 画面一覧」に書くことになっています。ユーザーが要件定義書を読むだけで画面を確かめられるようにするためです。私がこの決まりを落としていました。前回「画面イメージは文書に入れていません」と書いたのも、決まりどおりではありませんでした。

## 直したこと

変更要件定義書の「4-5. 画面一覧」に、変える画面と新しく足す画面の 5 つについて、画面イメージを足しました。

| 画面 | 画面イメージで示した変更 |
|---|---|
| 環境の一覧画面 | 各環境の行に「本番」の列（無し、または状態と監視の状態）と「本番」のボタンを足す |
| 環境の詳細画面 | NAS のマウントの追加と解除、本番環境の欄（作るボタン、または状態と詳細への入口）を足す |
| 本番環境の詳細画面（新しい） | 状態と監視、版、操作のボタン、本番の `.env`、上限と起動を待つ時間、本番の公開アプリ、NAS のマウント、中継の記録、確認の画面、理由の欄 |
| 利用者の管理画面 | 利用者ごとの環境の一覧と、持ち主を変える入力欄、無効化の確認の知らせを足す |
| 個人設定画面 | メールアドレスの「通知のメールの宛先にもなります」の説明と、消せないときの理由の欄を足す |

ログイン画面と環境の作成画面は変えないので、描いていません。

画面イメージは、Mermaid の図で描きました。上から下に画面の並びの順に区画を置き、区画の中にボタン、入力欄、一覧、理由の出る場所を書いています。isdd の決まりは「文字で描いた配置図」ですが、「Markdown の図は Mermaid にし、アスキーアートで描かない」というご指示を優先しました。今の詳細設計書の画面のモックアップは罫線の文字で描かれていますが、それには合わせていません。

検査の道具は、直したあとも合格しています。

```
確認の記録: 未チェック
✓ 全てのチェックに合格しました
```

## まだ確かめていないこと

- **図が崩れずに描けるか、確かめていません。** 前回、図を描いて確かめる道具の実行が断られたためです。GitHub か、Mermaid を表示できるエディターで開いて、崩れていたらお知らせください。
- **正本の要件定義書（`docs/requirements.md`）にも、画面イメージがありません。** 既存の画面のモックアップは、詳細設計書にしか無い状態です。この変更で直す 4 画面の画面イメージは、実装後に正本へ反映するときに入ります。ログイン画面と環境の作成画面には、画面イメージが無いまま残ります。

## お願い

1. `.history/20261130-production-environment/change_requirements.md` を開いて読んでください。今回は、「4-5. 画面一覧」の画面イメージも見てください。
2. 直してほしい所があれば、項目と直し方をお知らせください。
3. 直す所が無ければ、末尾の「確認の記録」にチェックを入れてから、確認したとお答えください。開くのが難しければ「全文を出して」とお答えください。

## 41. ユーザー（2026-11-30 11:38）

isddの仕組みで検知できなかったのですか？

## 42. Claude

> 🔧 `Bash` Check whether the checker looks for screen images

> 🔧 `Bash` Search checker and review rules for screen image checks

> 🔧 `Bash` List what the isdd checkers verify

はい、isdd の仕組みでは検知できませんでした。画面イメージがあるかを確かめる処理が、どこにも無いためです。

## isdd の仕組みが確かめること

| 仕組み | 確かめること | 画面イメージ |
|---|---|---|
| 要件の検査の道具（`rq_integrity_checker.py`） | ID の書き方、要件と業務課題の結びつき、受け入れテスト（7 章）の漏れ、確認の記録のチェック | 確かめない。道具の中に「画面」を扱う処理が無い |
| 要件と設計の対応の検査の道具（`rq_ds_link_checker.py`） | 要件 ID と設計 ID の対応 | 確かめない |
| 網羅性チェックとレビューの手順（`spec-requirements.md` の 4 と 6） | エンティティ、CRUD、状態遷移、業務ルール、1-2 の表などを、エージェントが読み直して確かめる | 項目に無い |
| 要件定義書の章立て（`requirements-chapters.md` の 4-5） | 画面ごとに画面イメージを書く、という決まり | 決まりとして書いてあるだけ |

画面イメージは、章立ての文書に決まりとして書いてあるだけです。検査の道具にも、確かめる手順の一覧にも入っていません。そのため、エージェントが章立ての文書を読み落とすと、そのまま通ります。

## 今回すり抜けた理由

- **前の変更の文書を手本にしたため。** 前の変更（AI に基盤の設定を頼めるようにする）は画面を変えない変更で、4-5 は「画面は変更なし」でした。その形を写し、章立ての 4-5 の決まりを読み直しませんでした。
- **正本にも画面イメージが無かったため。** `docs/requirements.md` の 4-5 は表だけで、画面のモックアップは詳細設計書にしかありません。手本にした文書のどちらにも無かったので、無いことに気づけませんでした。正本を作ったときの isdd の版にこの決まりがあったかは、確かめていません。
- **確認の依頼の決まりも読み落としたため。** isdd-spec の手順には、確認を頼むときに「画面イメージも見てほしいと添える」とあります。私はそれを読まずに、「画面イメージは入れていません」と書いていました。

## 再発を防ぐ案

isdd のスキルは `~/.claude/skills/` にあり、このプロジェクトの外にあります。直すとほかのプロジェクトにも効くので、このセッションでは直さず、ここで報告だけします。どちらのバックログにも書いていません。

| 案 | 内容 | 安全に変えられるか | 効果 |
|---|---|---|---|
| 検査の道具に確かめる処理を足す | システムの形態が GUI で、4-5 に画面の行（`RQ-UI-*-SCREEN` など）があるとき、4-5 に図（コードのブロック）が無ければ問題にする。変更要件定義書では、[追加] の画面があるときだけ確かめる | 安全。新しい検査が増えるだけで、既にある検査は変わらない。ただし、画面イメージの無い文書（このプロジェクトの正本など）は、新しく問題として出るようになる | 大きい。エージェントが読み落としても、確認を頼む前の検査で止まる |
| 網羅性チェックの項目に足す | `spec-requirements.md` の 4 に「GUI の画面ごとに、4-5 に画面イメージがあるか」を足す | 安全。文書の 1 行を足すだけ | 中くらい。エージェントが一覧を読めば気づくが、道具のようには強制されない |

## 確認事項

**isdd のスキルの直しをどうするか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 2 つの案を両方とも、ホームのセッション（`~/.claude` で作業するセッション）で直す。そのための依頼の文を、私がここで用意する | 全プロジェクトで、画面イメージの書き漏れが確認を頼む前に止まる。直すのは、ホームのセッションを開いたとき |
| B | 網羅性チェックの項目に足すだけにする | 直すものは少ない。読み落としは防ぎきれない |
| C | 直さない | 同じすり抜けが、ほかのプロジェクトでも起きうる |
| D | その他（自由に書く） | — |

推奨: A。今回のように手本の文書にも無いと、人もエージェントも気づきにくいので、道具で止めるのがいちばん確かです。

変更要件定義書の確認は、引き続きお待ちしています。

## 43. ユーザー（2026-11-30 11:42）

isddは別途直します。画面イメージはどこに追加されていますか？ascii artなどで書く決まりになっていると思っていましたが

## 44. Claude

> 🔧 `Bash` Locate screen images in change doc

## 画面イメージの場所

変更要件定義書 `.history/20261130-production-environment/change_requirements.md` の「4-5. 画面一覧」（503 行目から）にあります。画面の一覧の表のすぐ後ろ、「画面以外の入出力」の前です。

| 画面 | 行 |
|---|---|
| 画面イメージの説明 | 517 |
| 環境の一覧画面 | 519 |
| 環境の詳細画面 | 545 |
| 本番環境の詳細画面（新しい） | 572 |
| 利用者の管理画面 | 613 |
| 個人設定画面 | 636 |

## 書き方の決まり

おっしゃるとおりです。isdd の決まり（`requirements-chapters.md` の 4-5）は、画面イメージを「文字で描いた配置図」で書くことです。詳細設計書の 4-1 にある既存のモックアップも、罫線の文字で描かれています。

それでも Mermaid で描いたのは、ユーザーの全体の指示（`~/.claude/CLAUDE.md`）に「Markdown で図を書くときは Mermaid にする。罫線文字などのアスキーアートで描かない」とあるためです。isdd の決まりと食い違うので、全体の指示を優先しました。お断りせずに選んだので、決まりと違う形になったように見えたと思います。

Mermaid で描いた画面イメージには、次の弱みがあります。

- 区画を上から下に並べた図なので、ボタンや入力欄が画面のどこにあるかは、アスキーアートほど正確に表せない。
- 描けるかを確かめていない。
- 設計の段階では、要件定義書の画面イメージをそのまま写して使う。そのため、詳細設計書の既存のモックアップ（アスキーアート）と書き方が混ざる。

## 確認事項

**画面イメージをどちらの書き方にするか**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | アスキーアートで描き直す。画面イメージは「図」ではなく画面の配置の見本として、全体の指示の例外にする。例外であることを、このプロジェクトの `CLAUDE.md` に 1 行書く | isdd の決まりと、既存の詳細設計書のモックアップにそろう。配置を正確に表せる。以後のセッションでも迷わない |
| B | Mermaid のままにする | 全体の指示どおり。配置は大まかにしか分からず、設計書の既存のモックアップと書き方が混ざる |
| C | その他（自由に書く） | — |

おすすめ: A。画面イメージは、ボタンや入力欄の位置を読み手が確かめるためのものです。アスキーアートの方が、その目的に合います。

A を選んだ場合、全体の指示（`~/.claude/CLAUDE.md`）は直しません。直すなら、ホームのセッションで行うことになります。

## 45. ユーザー（2026-11-30 11:43）

A

## 46. Claude

> 🔧 `Bash` Replace Mermaid screen images with ASCII mockups

> 🔧 `Bash` Fix paren and add exception to project CLAUDE.md

> 🔧 `Bash` Get new line numbers of screen images

> 🔧 `Bash` Fix legend of screen mockups and recheck

画面イメージを、Mermaid の図からアスキーアートに描き直しました。

## 描き直した画面イメージ

場所は、変更要件定義書 `.history/20261130-production-environment/change_requirements.md` の「4-5. 画面一覧」です。

| 画面 | 行 | 描いたもの |
|---|---|---|
| 画面イメージの説明と記号の読み方 | 517 | ボタン、入力欄、チェック欄、選択、選択肢の一覧の記号 |
| 環境の一覧画面 | 519 | 各環境の行に「本番」の列と `[本番]` のボタン。断られたときの理由の欄 |
| 環境の詳細画面 | 539 | NAS のマウントの追加と解除、本番環境の欄、作り直しの確認の画面 |
| 本番環境の詳細画面（新しい） | 575 | 状態と監視の状態、版、操作、本番の `.env`、上限と起動を待つ時間、公開アプリ、NAS のマウント、中継の記録。前の版に戻す、削除、作り直しの 3 つの確認の画面 |
| 利用者の管理画面 | 641 | `[環境]` のボタン、利用者ごとの環境の一覧と持ち主の変更、本番環境を持つ利用者の無効化の確認の画面 |
| 個人設定画面 | 669 | メールアドレスの説明と、消せないときの理由 |

- **既存の画面と同じ部分:** 詳細設計書 4-1 のモックアップと同じ描き方と並びにしました。
- **ログイン画面と環境の作成画面:** 変えないので描いていません。

### 描くときに決めた細かい点

描いてみて、要件の本文より細かく決める必要がありました。次の 3 点は私が決めたので、読むときに確かめてください。

- **本番の秘密の入れ方:** 本番の `.env` の欄で、「秘密」のチェック欄を付けて足す形にしました。チェックを付けると、値の入力欄が伏せ字になります。要件の本文の「秘密の入力欄」を、この形で描いています。
- **戻る入口:** 本番環境の詳細画面、利用者の管理画面、個人設定画面の右上に、`[環境の一覧]` を置きました。
- **確認の画面:** どの確認の画面にも `[やめる]` のボタンを置きました。

## このプロジェクトの `CLAUDE.md` に足した 1 行

> 要件定義書と詳細設計書の画面イメージ（画面のモックアップ）は、アスキーアートで描く。「Markdown の図は Mermaid にする」という全体の指示の例外にする（依頼者 2026-11-30）。

全体の指示（`~/.claude/CLAUDE.md`）は直していません。

## 検査の道具の結果

描き直したあとも合格しています。

```
確認の記録: 未チェック
✓ 全てのチェックに合格しました
```

## お願い

1. 変更要件定義書を開いて読んでください。今回は、「4-5. 画面一覧」の画面イメージ（517 行目から）も見てください。
2. 直してほしい所があれば、項目と直し方をお知らせください。
3. 直す所が無ければ、末尾の「確認の記録」にチェックを入れてから、確認したとお答えください。開くのが難しければ「全文を出して」とお答えください。

## 47. ユーザー（2026-11-30 11:47）

全体の指示も同じように直してください。
要件定義書を確認しました

## 48. Claude

> 🔧 `Bash` Check global rule line, confirmation record, and GitHub steps

> 🔧 `Bash` Edit global rule and fill confirmation record

Now committing the confirmed requirements and recording on issue #3, per the GitHub workflow. First a check for secrets in the files to be committed.

> 🔧 `Bash` Scan files to commit for .env values

> 🔧 `Bash` Identify which env variable names match

The two matches are the dummy test values I put in `.env` for the local Mailpit (`notify`, an `example.local` address), not real credentials. Safe to commit.

> 🔧 `Bash` Commit confirmed requirements and push branch

> 🔧 `Bash` Record requirements confirmation on issue #3

Recorded on issue #3. Next, the design decisions for approval; reading the design-stage rules first.

> 🔧 `Bash` Read design decision rules

> 🔧 `Bash` Inspect env image, E2E setup, background tasks

> 🔧 `WebSearch` aiosmtplib latest release PyPI 2026

> 🔧 `WebSearch` axllent mailpit latest release version 2026

> 🔧 `WebSearch` Docker Engine API exec start hijack Upgrade tcp proxy docker-socket-proxy alternative regex allowlist wollomatic socket-proxy

> 🔧 `Bash` Check uvicorn worker count and lifespan usage

> 🔧 `Bash` Find how the base server is started

> 🔧 `Bash` Check base start command and background tasks

要件定義書の確認を記録し、設計の判断の案ができました。

## 確認を受けてしたこと

- **確認の記録:** 末尾の確認日と確認の方法が空欄だったので、私が書き足しました。確認日は 2026-11-30、方法は「ユーザーが文書を開いてチェックを入れた」です。検査の道具を `--require-confirmed` を付けて実行し、「確認の記録: チェック済み」で合格しています。
- **コミットと push:** 確認した変更要件定義書を、`fb6b6f4 変更要件定義書を追加: 開発兼検証環境と本番環境、リリース、本番の調査、監視とメール #3` としてコミットし、issue のブランチに push しました。
  - 一緒にコミットしたもの: メールサーバーの調査レポートと整合確認レポート、`docs/operations.md`、`CLAUDE.md`、バックログ。
  - コミットの前に、`.env` の値が入っていないか調べました。合ったのはテスト用のダミーの値 2 つ（送信専用のアカウント名と、`example.local` の送信元）だけで、本物の接続情報は入っていません。
- **issue #3 への記録:** 確認の記録を書きました（[コメント](https://github.com/notfolder/ai-applab/issues/3#issuecomment-7267339828)）。中身は、確認日、文書のパス、確認の方法、コミットの番号だけです。
- **全体の指示（`~/.claude/CLAUDE.md`）:** 「Markdown の図は Mermaid にする」の行のすぐ下に、例外を足しました。
  > ただし、要件定義書や設計書の画面イメージ（画面のモックアップ）は例外で、アスキーアートで描く。ボタンや入力欄の位置を確かめる見本で、Mermaid では配置を正確に表せないため。

  **この変更はまだコミットしていません。** 全体の指示のコミットは、ホームのセッションで行う決まりだからです。ほかのマシンにも届けるには、ホームのセッションでコミットと push をしてください。

## 設計の判断の案

言語、フレームワーク、DB、画面の技術は、今の設計（Python 3.14 + FastAPI、Vue + Vuetify、SQLite、docker-py）をそのまま引き継ぎます。承認が要るのは、この変更で新しく足す部品の 5 つです。

調べた結果（2026-11-30）は次のとおりです。

- **基盤の起動の仕方:** 基盤は uvicorn の 1 つのプロセスで動いています（`Dockerfile` の起動のコマンドに、ワーカーの数の指定が無い）。`src/applab/main.py` には、起動のときに処理を始める仕組み（FastAPI の lifespan）が既にあります。
- **中継に使える出来合いの道具:** 正規表現で、メソッドとパスごとに許す操作を決められます（[wollomatic/socket-proxy](https://github.com/wollomatic/socket-proxy)）。中身を見て判定できる道具もありますが、見られるのはコンテナの作成の通信だけです（[sockguard](https://github.com/CodesWhat/sockguard)）。`docker exec` で実行したコマンドを記録できる道具は、見つかりませんでした。
- **aiosmtplib:** 最新は 5.1.3 です。5.1.2 より前の版には、STARTTLS の接続にかかわる脆弱性がありました（[Debian の記録](https://tracker.debian.org/pkg/aiosmtplib)、[5.1.3 の公開の記録](https://newreleases.io/project/pypi/aiosmtplib/release/5.1.3)）。
- **Mailpit:** 調べた中で最も新しい版は v1.34.0 でした。SMTP のサーバーが落ちる脆弱性を直した版です（[v1.34.0 の公開の記録](https://newreleases.io/project/github/axllent/mailpit/release/v1.34.0)）。ただし、これが今の最新かは確かめきれていません。
- **環境のコンテナのイメージ:** `node:22-bookworm` に、Docker 社の apt の取得元から `docker-ce` と compose のプラグインを入れて作っています（`environment/Dockerfile`）。

## 確認事項

推奨以外を選ぶときは、理由を一言添えてください。

**1. 本番の調査の中継の作り方**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤に中継を自作する。Python の asyncio で HTTP の中継を作り、許す操作の表で判定し、記録する。`docker exec` は送られてくる中身を読んで、実行するコマンドを記録する。通信の切り替え（Upgrade）のあとは、両方向にそのまま流す | 要件（実行したコマンドを記録する）を満たせる。通信の切り替えの扱いを作って確かめる分、作る量とテストが増える |
| B | 出来合いの道具（wollomatic/socket-proxy）を使い、正規表現で許す操作を決める | 作る量は少ない。`docker exec` で実行したコマンドを記録できず、要件 `RQ-FT-RECORD-RELAY-OPERATIONS` を満たさない |
| C | その他（自由に書く） | — |

推奨: A。調べた出来合いの道具は、どれも実行したコマンドを記録できず、要件を満たせません。

**2. 本番環境のコンテナのイメージ**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 環境と同じ取得元（Docker 社の apt）から、`docker-ce` と compose のプラグインだけを入れたイメージを作る（もとは `debian:bookworm-slim`） | 開発兼検証環境と本番環境で、Docker と compose の版がそろう。「確かめた版が本番で動かない」原因を 1 つ減らせる |
| B | Docker 公式の `docker:dind` のイメージ（Alpine）を使う | 作るものはさらに少ない。環境と Docker の版と OS がずれることがある |
| C | その他（自由に書く） | — |

推奨: A。確かめた版をそのまま動かすには、Docker の版をそろえておくのが確かです。

**3. メールの送信に使うライブラリ**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | Python の標準ライブラリ `smtplib` を、別のスレッドで動かす（`asyncio.to_thread`） | 依存が増えない。接続テストで使ったものと同じ。送るのは 1 日に数十通なので、遅さは問題にならない |
| B | aiosmtplib 5.1.3 を使う（非同期で送る） | 依存が 1 つ増える。脆弱性が直った版（5.1.2 以降）を使い続ける必要がある |
| C | その他（自由に書く） | — |

推奨: A。送る数が少なく、新しい依存を増やす理由がありません。

**4. 監視の動かし方**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 基盤の起動のとき（FastAPI の lifespan）に、1 分ごとに回る asyncio の処理を 1 つ始める。90 日を過ぎた中継の記録を消す処理も、同じところで動かす | 部品が増えない。基盤は 1 つのプロセスで動くので、監視が二重に動くことはない。基盤が止まっている間は監視も止まる（要件のとおり） |
| B | 定期の処理のライブラリ（APScheduler）を使う | 依存が増える。1 分ごとの処理 1 つに対して大がかり |
| C | 監視を別のコンテナにする | 基盤が止まっても監視を続けられる。ただし要件は、基盤の停止中の監視を求めていない。コンテナと設定が増える |
| D | その他（自由に書く） | — |

推奨: A。要件が求めるのは基盤が動いている間の監視だけで、既にある起動の仕組みで足ります。

**5. E2E テストとモックの方式（メール）**

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | E2E テストでは、mock と real のどちらのモードでも、E2E の compose に Mailpit のコンテナを足す。届いたメールは Mailpit の API で確かめる。単体テストでは `smtplib` を差し替えて、送った中身と送り直しの回数を確かめる | 社内のメールサーバーはこの Mac から届かないので、どちらのモードも Mailpit にする。社内のメールサーバーでの確認は、要件の `RQ-OP-CONFIRM-MAIL-ON-SERVER`（本番のサーバーで手で確かめる）で行う |
| B | A に加えて、単体テストでもテスト用の SMTP のサーバー（aiosmtpd）を動かす | 単体テストでも本物の SMTP のやり取りを確かめられる。テスト用の依存が増える |
| C | その他（自由に書く） | — |

推奨: A。SMTP の本物のやり取りは E2E の Mailpit で確かめられるので、単体テストでは差し替えで足ります。

承認をいただくと、そのあとは止まらずに次の順で進めます。

1. 承認された判断を `design_decisions.md` に書いてコミットする
2. 変更設計書と `tasks.md` を書く
3. 実装する
4. 実装後レビューを行う

途中で止まるのは、要件の不足が見つかったときなど、判断が要るときだけです。

## 49. ユーザー（2026-11-30 11:51）

1 A
2 A
3 A
4 A
5 A

## 50. Claude

Approved. Writing `design_decisions.md` and committing it, then I'll move into the design stage.

> 🔧 `Write` /Users/notfolder/Documents/ai-applab/.history/20261130-production-environment/design_decisions.md

> 🔧 `Bash` Read estimate log rules

> 🔧 `Bash` Find comparable past estimates

> 🔧 `Bash` Read stage delegation rules and current time

> 🔧 `Bash` Commit design decisions, push, record on issue

Committed and recorded. Now handing the design stage (stages 4–5) to a subagent, as the isdd-spec procedure prescribes.

> 🔧 `Agent` isdd-spec design stages 4-5

> 🔧 `Bash` Wait 25 minutes as a progress-check wakeup

設計の判断 5 件の承認を受け、設計（段階 4 と 5）を始めました。いまは、別のエージェントが変更設計書と作業の一覧（`tasks.md`）を書いています。設計が戻ったら、私が検査の道具で確かめてから実装に進みます。

## 済ませたこと

- 承認された判断を `.history/20261130-production-environment/design_decisions.md` に書き、`138a97d` としてコミットし、issue のブランチに push しました。
- issue #3 に承認の記録を書きました（[コメント](https://github.com/notfolder/ai-applab/issues/3#issuecomment-7267384798)）。

## 終わりの見込み

| 段階 | 終わる見込みの時刻 | 根拠 |
|---|---|---|
| 設計と作業の一覧 | 12:30 ごろ | 前回の設計書の作り直しは 20 分。今回は難しい部品（調査の中継）があるので、長めに置いた |
| 実装と mock モードの E2E | 15:00 ごろ | 前回の新規の実装（約 110 ファイル）は 2.5 時間。E2E は 12 本増え、全件の実行は 1 回 25〜35 分で、2〜3 回は回す |
| 実装後レビューとプルリクエスト | 15:30 ごろ | 前回の実装後レビューは約 20 分 |

開始は 11:51 です。作業全体の見積もりは約 7 時間で、過去の記録の実績（見積もりの約 0.55 倍）で直すと約 4 時間になります。

25 分ごとに進み具合を確かめ、見込みが変わったらお知らせします。

## 途中で止まって伺うこと

- 設計や実装の途中で、要件の不足や設計に無い部品が見つかったときは、止まって伺います。
- **E2E の real モードは、実行の前に止まって伺います。** real モードは NAS の検証用フォルダに書き込むので、実行する内容をお見せして承認を得る決まりだからです。
- 評価用のコンテナ（`claudecodeui-eval`）には触りません。

## 51. ユーザー（2026-11-30 11:54）

nasへのアクセス、書き込み含めて許可しますので、realテストも流して下さい

## 52. Claude

real モードの E2E も流します。NAS の検証用フォルダへのアクセスと書き込みも含めて、許可をいただきました（2026-11-30）。

- **いつ流すか:** 実装のあとです。mock モードの E2E が通ってから流します。
- **書き込む先:** 今の E2E と同じく、`.env` に書いてある NAS の検証用フォルダだけです。
- **使うもの:** セットのリポジトリは、この Mac の中の Git サーバー（`applab-set-repo`）を使います。AI は Ollama を使います。
- **触らないもの:** 評価用のコンテナ（`claudecodeui-eval`）には触りません。

いまは、別のエージェントが変更設計書と作業の一覧（`tasks.md`）を書いています。設計が終わる見込みは 12:30 ごろです。終わったら、実装と実装後レビューの見込み時刻を出し直します。

## 53. ユーザー（2026-11-30 12:17）

<task-notification>
<task-id>b39l8em73</task-id>
<tool-use-id>toolu_019cV8Xs6tAs8Ljb1j74TqUq</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/b39l8em73.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as a progress-check wakeup" completed (exit code 0)</summary>
</task-notification>

## 54. Claude

> 🔧 `Bash` Check design progress via written files

> 🔧 `Bash` Wait 20 minutes as next progress check

12:17 時点の進み具合です。設計は進んでいて、止まってはいません。

| 項目 | 状態 |
|---|---|
| 変更設計書（`change_detail_design.md`） | 1,625 行まで書かれていて、12:15 にも書き足されている |
| 作業の一覧（`tasks.md`） | まだ無い |
| `docs/active_change` と `docs/active_issue` | まだ無い |
| コミット | まだ無い |

設計の終わりの見込みは、12:30 ごろから **12:45 ごろ** に延ばします。設計書が、前回の変更設計書（700 行）の倍を超える長さになっているためです。このあと作業の一覧を書き、検査の道具で確かめる分が残っています。

次は 20 分後（12:37 ごろ）に確かめます。

> 🔧 `Bash` Verify checkers and bracket escaping claim

> 🔧 `Bash` Inspect escaped characters in change doc

> 🔧 `Bash` Inspect other escapes

> 🔧 `Bash` Unescape markdown escapes and recheck

> 🔧 `Bash` Commit unescape fix, push, view tasks head

Design is done and verified; starting the implementation stage now via a build subagent.

> 🔧 `Agent` isdd-build implementation stage 1

> 🔧 `Bash` Wait 30 minutes as next progress check

設計（段階 4 と 5）が終わり、12:28 に実装を始めました。実装も、別のエージェントが作業の一覧（`tasks.md`）の上から順に進めています。

## 設計の結果

設計で、要件の除外や要件の不足は見つかりませんでした。

| 文書 | 行数 | 中身 |
|---|---|---|
| 変更設計書（`change_detail_design.md`） | 1,902 | 新しい設計 ID 203 件。新しいファイル 16、直すファイル 27 |
| 作業の一覧（`tasks.md`） | 301 | 36 件。固定の作業 9 件と、実装の作業 27 件 |

- **進行中の変更の登録:** `docs/active_change` と `docs/active_issue`（`github #3`）を作りました。
- **コミット:** 上の文書を `145f092` としてコミットし、push しました。
- **画面イメージ:** 要件定義書の 5 つの画面イメージを、そのまま写しています。一字ずつ同じであることも確かめました。

私のほうでも、検査の道具を 2 つ実行して確かめました。

- 要件と設計の対応の検査: 欠落 0 件、不整合 0 件で合格
- 要件の検査（確認の記録を含む）: 合格

### 仕組みの要点

- **本番の調査の中継**
  - 基盤の中に、中継のための入口（ポート 2375）を作ります。このポートは、サーバーの外には開けません。
  - 環境は、起動のたびに用意される Docker のコンテキスト `prod` を使って中継につなぎます。つなぐときは、環境ごとの合言葉をヘッダーに付けます。
  - 中継は、許す操作の表に合う操作だけを本番環境へ渡します。`docker exec` は、実行するコマンドを取り出して記録します。
  - 本番環境は、本番環境ごとの専用のネットワークに置きます。環境からは中継を通してしか届きません。
- **リリース**
  - 環境の中で `git archive` を実行して、指定のコミットの中身を取り出し、本番環境の保存領域に置きます。置き場所は、今の版の場所と前の版の場所の 2 つで、入れ替えて使います。
  - compose のプロジェクトの名前を、版によらず同じにします。そのため、本番のデータ（名前付きのボリューム）は、版をまたいで残ります。
- **監視:** 基盤の起動のときに始まり、60 秒ごとに回ります。

### 要件の表に無く、設計で決めたこと

実装のあとの最終報告でも改めて並べますが、気になるものがあればお知らせください。

1. 本番環境の再開に失敗したときは、「起動しませんでした」の状態にする。要件の状態遷移図には無い矢印です。「エラー」にすると削除しかできず、本番のデータを消すことになるためです。
2. 基盤の再起動で操作が途中で切れたときは、作成と削除ならエラー、それ以外なら「起動しませんでした」にする。
3. 設定を 3 つ足す。本番環境のネットワークの範囲、メールサーバーの証明書のファイル、証明書を確かめるかどうか（確かめないのは E2E のときだけ）です。
4. 本番のサーバーで送信を確かめるための管理用のコマンド（`send-test-mail`）を足す。
5. 中継で許す操作に、`docker stats` が内部で使う取得と、ディスクの使用量の取得を足す。

### 私が直したこと

変更要件定義書の中で、区分の `[追加]` `[削除]` などが、記号を逃がした形（`\[追加\]`）に書き換わっていました。表のすき間も詰め直されていました。確認のときに文書を開いて保存したエディターが、整形したものと思われます。

このままだと、実装後レビューで正本に反映するときに読み違えるおそれがあるので、逃がしの記号 524 か所を元に戻しました（`d3256bb`）。中身は変えていません。戻したあとも、検査の道具は合格しています。

## 実装の見込み

**終わるのは 18:30 ごろの見込みです。**

| 段階 | かかる時間の見込み | 根拠 |
|---|---|---|
| 実装と単体・結合テスト（作業 27 件） | 約 2 時間 | 前回の新規の実装の実績は、約 110 ファイルで 2.5 時間。今回は新しいファイル 16、直すファイル 27 |
| mock モードの E2E | 約 2.5 時間 | 設計によると、監視と自動の戻しのシナリオが要件どおりの時間を待つので、全件が 1 回 60〜85 分に延びる。これを 2 回 |
| real モードの E2E | 約 1.5 時間 | いただいた許可に従い、mock モードの全件が通ってから 1 回流す |

30 分ごとに進み具合を確かめ、見込みが変わったらお知らせします。そのあと、実装後レビューとプルリクエストの作成が残ります。

## 55. ユーザー（2026-11-30 12:37）

<task-notification>
<task-id>bk70brw8t</task-id>
<tool-use-id>toolu_01EKRd9XDSm3wLW7jhNaNcSa</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bk70brw8t.output</output-file>
<status>completed</status>
<summary>Background command "Wait 20 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 56. Claude

> 🔧 `Bash` Check implementation progress via commits

12:37 時点の進み具合です。実装は予定どおり進んでいます。作業の一覧のうち、作業 0、1、2 の 3 件がコミット済みで、push もされています。

| 済んだ作業 | 内容 |
|---|---|
| 作業 0 | isdd-setup を実行し直した。対応表の検査の範囲に、メールの連携ライブラリ（`external/mail/src`）を足した |
| 作業 1 | 設定に、本番環境の上限、本番環境のネットワークの範囲、メールの送信の項目を足した |
| 作業 2 | DB に、本番環境、リリースした版、本番の `.env` の項目、中継の記録の 4 つの表を足した。既にある DB を新しい形に移し替える処理も作った |

いまは作業 3（メールの連携ライブラリ）を進めています。

終わりの見込みは、18:30 ごろのまま変えません。次は 13:00 ごろに確かめます。

## 57. ユーザー（2026-11-30 12:56）

<task-notification>
<task-id>b043iv7p3</task-id>
<tool-use-id>toolu_016cXYGEokXeX61QTAKvTkWo</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/b043iv7p3.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 58. Claude

> 🔧 `Bash` Check implementation progress via commits

> 🔧 `Bash` Wait 30 minutes as next progress check

12:56 時点の進み具合です。予定どおり進んでいます。

**コミット済み（5 件）:** 作業 0〜4 です。12:37 からあとに、次の 2 件が増えました。

- 作業 3: メールの連携ライブラリを作り、ライブラリの採否を調査レポートに書き写した
- 作業 4: Docker の連携ライブラリに、コンテナの上限の変更と、出力をファイルに書き出す操作を足した。中継のための生の接続の部品も作った

**作業中（まだコミットしていない）:** 作業 5〜9 のファイルに手が入っています。

- 本番環境のイメージ（`production/`）
- 環境の起動スクリプト（コンテキスト `prod` の用意）
- NAS のマウントの指定の共通化
- 公開アプリへの接続の試し
- 通知のメール

作業の一覧は全 36 件です。実装の作業 27 件のうち、5 件目まで済みました。

終わりの見込みは 18:30 ごろのまま変えません。次は 13:30 ごろに確かめます。

## 59. ユーザー（2026-11-30 13:26）

<task-notification>
<task-id>bvrmwwu5s</task-id>
<tool-use-id>toolu_01DfY18RJy1uM1jVXrvZAN4S</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bvrmwwu5s.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 60. Claude

> 🔧 `Bash` Check implementation progress via commits

> 🔧 `Bash` Wait 30 minutes as next progress check

13:26 時点で、実装の作業 27 件のうち 18 件（作業 1〜18）が済み、コミットと push も終わっています。12:56 のあとに 13 件進み、見込みより早いペースです。

12:56 のあとに済んだ作業は次のとおりです。

| 作業 | 内容 |
|---|---|
| 5 | 本番環境のイメージと起動スクリプト |
| 6 | NAS のマウントの指定の用意を共通にし、環境に中継の URL を渡す |
| 7 | 環境の起動スクリプトで、Docker のコンテキスト `prod` と合言葉を用意する |
| 8 | 公開アプリへの接続の試しと、起動の確認 |
| 9 | 通知のメール（送り直しと警告を含む） |
| 10 | 本番の `.env` の項目（検証、伏せ字、写しの保存と戻し） |
| 11 | リリースの中身と docker compose（`git archive` の展開、版のフォルダの入れ替え） |
| 12 | 本番環境の資源の用意と片付け |
| 13 | 本番環境の状態と操作（作成、リリース、前の版に戻す、停止、再開、削除、起動の確認） |
| 14 | 本番の調査の中継と、中継の記録 |
| 15 | 監視（60 秒ごと、3 回続けて失敗で「止まっている」） |
| 16 | 公開アプリ、NAS のマウント、関門を本番環境にも広げる |
| 17 | 環境の削除の断り、通知の宛先を消させない、無効化を本番環境に広げる |
| 18 | 持ち主の変更 |

いまは作業 19（環境の中のコマンドからの依頼と API）と作業 21（基盤の入口で中継と監視を始める）に手が入っています。残りは、コマンド、画面、compose の定義、共通のスキル、E2E、README です。

**終わりの見込みは、18:30 ごろから 17:30 ごろに早めます。** 実装は 14:30 ごろに終わる見込みです。そのあとに mock モードの E2E（1 回 60〜85 分 × 2 回）と、real モードの E2E（約 1.5 時間）が続きます。E2E の時間はまだ測っていないので、1 回目の全件が終わった時点で見込みを出し直します。

次は 14:00 ごろに確かめます。

## 61. ユーザー（2026-11-30 13:56）

<task-notification>
<task-id>b5u5n4zek</task-id>
<tool-use-id>toolu_01EUUDepaZnwTmeHQK3vg4Ac</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/b5u5n4zek.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 62. Claude

> 🔧 `Bash` Check implementation progress and E2E containers

> 🔧 `Bash` Wait 30 minutes as next progress check

13:56 時点で、実装の作業 27 件のうち 25 件（作業 1〜25）が済み、コミットと push も終わっています。

13:26 のあとに済んだ作業は次のとおりです。

| 作業 | 内容 |
|---|---|
| 19 | 環境の中のコマンドからの依頼に、本番環境の操作、持ち主の変更、中継の記録を足した |
| 20 | 本番環境の API と NAS のマウントの API を作り、公開アプリと利用者の管理の API を広げた |
| 21 | 基盤の起動のときに中継と監視を始めるようにし、管理用のコマンドに `send-test-mail` を足した |
| 22 | `applab` コマンドに、本番環境の操作、`--prod`、`user transfer` を足した |
| 23 | 本番環境の詳細画面を作り、一覧、環境の詳細、利用者の管理、個人設定の画面を直した |
| 24 | docker-compose の定義に、本番環境のイメージと保存領域、メールの設定、テスト用の Mailpit を足した |
| 25 | 共通のスキルを 6 つにした（本番環境の運用のスキルを足した） |

いまは作業 26（E2E）を書いています。新しいテストのファイル 5 本、テスト用のアプリ、テスト用のメールサーバーの用意に手が入っています。README の手順（作業 27）も書きかけです。

E2E の全件の実行は、まだ始まっていません。動いている E2E のコンテナ 3 つ（`applab-e2e-*`）は、7 時間前からあるもので、今回の実行のものではありません。

終わりの見込みは 17:30 ごろのまま変えません。E2E の 1 回目の全件が終わった時点で、見込みを出し直します。次は 14:30 ごろに確かめます。

## 63. ユーザー（2026-11-30 14:26）

<task-notification>
<task-id>bnjccmtit</task-id>
<tool-use-id>toolu_011GkPsBPRJGAUb23pRVq2Gy</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bnjccmtit.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 64. Claude

> 🔧 `Bash` Check progress and running E2E containers

> 🔧 `Bash` Wait 30 minutes as next progress check

14:26 時点の進み具合です。

- **作業 26（E2E）:** E2E を書き終え、mock モードで動かして確かめているところです。新しい E2E のファイルはまだコミットされていません。
- **作業 28（対応表 `docs/trace_map.md`）:** 書き始めています。
- **新しいコミット:** 13:56 のあとにはありません。

E2E のために動いているコンテナは、次のとおりです。

| コンテナ | 役割 | 動いている時間 |
|---|---|---|
| `applab-e2e-applab` | 基盤 | 3 分前から |
| `applab-e2e-env-1` | テスト用の環境 | 3 分前から |
| `applab-e2e-prod-1` | テスト用の本番環境 | 2 分前から |
| `applab-e2e-mailpit` | テスト用のメールサーバー（v1.34.0。準備ができた状態） | 29 分前から |
| `applab-e2e-mock-git`、`applab-e2e-mock-ai` | セットのリポジトリと AI の模擬サーバー | 29 分前から |
| `applab-e2e-caddy`、`applab-e2e-samba` | E2E 用の中継と SMB のサーバー | 29 分前から（samba は 3 分前に起動し直した） |
| `applab-e2e-e2e-run-…` | テストを動かす側 | 3 分前から |

テスト用の本番環境のコンテナ（`applab-e2e-prod-1`）が起動しているので、本番環境の作成までは E2E の中で動いています。

E2E の結果はまだ出ていないので、終わりの見込みは 17:30 ごろのまま変えません。次は 15:00 ごろに確かめます。

## 65. ユーザー（2026-11-30 14:56）

<task-notification>
<task-id>boj7h4c74</task-id>
<tool-use-id>toolu_018dhE9oaa499zUMNevRqWnY</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/boj7h4c74.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 66. Claude

> 🔧 `Bash` Check progress and E2E results

> 🔧 `Bash` Wait 30 minutes as next progress check

14:56 時点で、E2E のテストを mock モードで動かしています。止まってはいません。

テスト用の環境と本番環境のコンテナが、数分おきに新しく作られています。いまは 7 組目（`applab-e2e-env-9` と `applab-e2e-prod-7`）が、1 分前に作られたところです。テストが 1 本ずつ進み、そのたびに環境と本番環境を作っていると見ています。

- 新しい E2E のファイルと対応表は、まだコミットされていません。
- 今回の全件の結果のファイルも、まだ出ていません。`e2e/results/` にあるのは、今朝の実行の結果です。

1 回目の全件の結果がまだ出ていないので、時間を測れていません。そのため、終わりの見込みは 17:30 ごろのまま変えません。全件の結果が出たら出し直します。次は 15:30 ごろに確かめます。

## 67. ユーザー（2026-11-30 15:26）

<task-notification>
<task-id>bo3js5i8g</task-id>
<tool-use-id>toolu_0178K8sULpR8bKSYYB2vt8YT</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bo3js5i8g.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 68. Claude

> 🔧 `Bash` Check progress and E2E results

> 🔧 `Bash` List E2E results and working tree changes

> 🔧 `Bash` Wait 30 minutes as next progress check

15:27 時点の進み具合です。E2E のテストを書いて確かめる作業（作業 26）が、14:00 ごろから 1 時間半ほど続いています。

- **E2E の実行:** 2 分前に新しく始まっています。そのときに、基盤とテスト用の環境、本番環境のコンテナも作り直されました。テストを直しては、1 本ずつ流して確かめている途中だと見ています。
- **全件の実行:** まだ始まっていません。今回の全件の結果のファイルも、まだありません。
- **コミット:** 新しい E2E のファイル、対応表、README は、まだコミットされていません。13:56 のあとに新しいコミットはありません。

**終わりの見込みを、17:30 ごろから 20:00 ごろに延ばします。** E2E のテストを仕上げるのに、見込みより時間がかかっているためです。

延ばした見込みの内訳は次のとおりです。

| 段階 | 見込み | 根拠 |
|---|---|---|
| E2E のテストを仕上げる | 16:00 ごろまで | 今のペースから見込んだ |
| mock モードの全件 | 約 2.5 時間 | 設計の見込みでは 1 回 60〜85 分。これを 2 回 |
| real モードの全件 | 約 1.5 時間 | — |
| 実装後レビュー | 約 30 分 | — |

mock モードの全件の 1 回目が終わったら、測った時間で見込みを出し直します。次は 16:00 ごろに確かめます。

## 69. ユーザー（2026-11-30 15:57）

<task-notification>
<task-id>bzhvod00f</task-id>
<tool-use-id>toolu_01A9yuYb8eW7dm58WPV8s92C</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bzhvod00f.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 70. Claude

> 🔧 `Bash` Check progress and E2E results

> 🔧 `Bash` Wait 30 minutes as next progress check

15:57 時点で、E2E のテスト（作業 26）はまだ仕上がっていません。14:00 ごろから約 2 時間、テストを直しては流して確かめる作業が続いています。

- **E2E の実行:** 6 分前に新しい実行が始まり、基盤とテスト用の環境も作り直されています。テスト用の本番環境のコンテナは、いまは動いていません。
- **全件の結果:** まだありません。今回の全件の結果のファイルは、まだ出ていません。
- **コミット:** 13:56 のあとに新しいコミットはありません。E2E のファイル、対応表、README は、まだコミットされていません。変更中のファイルは 15 件です。

**終わりの見込みは 20:00 ごろのままですが、延びるおそれがあります。** 30 分前には「E2E のテストは 16:00 ごろに仕上がる」と見込んでいましたが、まだ仕上がっていないためです。

実装しているエージェントは、問いを返して止まってはいません。そのため、何かが止まっているわけではないと見ています。ただし、どのテストで手間取っているかは、エージェントが戻るまで分かりません。

次は 16:30 ごろに確かめます。そのときも全件の実行が始まっていなければ、どこで手間取っているかを、作業中のファイルの中身から調べてお知らせします。

## 71. ユーザー（2026-11-30 16:22）

<task-notification>
<task-id>a7fe26f6394d10146</task-id>
<tool-use-id>toolu_01JCW6BfD3rduMLC9pSB5qFK</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/a7fe26f6394d10146.output</output-file>
<status>killed</status>
<summary>Agent "isdd-build implementation stage 1" was stopped by user</summary>
<note>A task-notification fires each time this agent stops with no live background children of its own. The user can send it another message and resume it, so the same task-id may notify more than once.</note>
<result>SECURITY WARNING: This subagent's work is UNREVIEWED: the subagent ended before the safety check could review it. Before acting on it, check it for signs of prompt injection and for requests to do anything suspicious.

Now task 27 (README) and task 28 (trace map).</result>
</task-notification>

## 72. Claude

> 🔧 `Bash` Check state after implementation agent was stopped

16:22 時点の状態です。実装しているエージェントは途中でいったん止められ、そのあと再開されています。いまは作業を続けています。止まっていた間に作業が消えたり、取り消されたりはしていません。

## 15:57 のあとに済んだこと（コミットと push 済み）

| コミット | 作業 | 内容 |
|---|---|---|
| `b21a2c0` | 作業 26 | E2E を足した。本番環境、中継、監視とメール、持ち主の変更、画面からの NAS のマウント。テスト用のアプリと Mailpit の設定も足した |
| `8a2d18f` | 作業 27 | README に、本番環境の使い方、通知のメールの設定と確かめ方、保存領域のバックアップ、障害のときの対応を書いた |
| `4da8de0` | 作業 28 | 対応表を、新しい設計 ID に合わせて書き換えた |
| `40d90e0` | — | 結合テストの期待値に、本番環境の状態の列を足した |

作業中のファイルは残っていません。コミットしていないのは、もともとコミットしない `.qiita-post.json` だけです。

## いま動いているもの

10 分前から E2E が動いています。テスト用の環境が 1〜2 分おきに作られていて、いまは 9 つ目です。全件の実行が始まったように見えます。ただし、全件かどうかは結果のファイルが出るまで確かめられません。

## 終わりの見込み

20:00 ごろのまま変えません。

mock モードの全件が 1 回目で通れば、残りの時間はおおよそ次のとおりです。

| 残りの作業 | 時間の見込み |
|---|---|
| mock モードの全件が終わるまで | 約 1 時間 |
| real モードの全件 | 約 1.5 時間 |
| 実装後レビュー | 約 30 分 |

次は 16:30 ごろに確かめます。

## 73. ユーザー（2026-11-30 16:23）

サブエージェントのモデルは？

## 74. Claude

> 🔧 `Bash` Check subagent model configuration

> 🔧 `Bash` Read subagent hooks and model settings

どちらのエージェントも、このセッションと同じ Opus 5.5（`claude-opus-5-5`）で動いているはずです。

| エージェント | 種類 | モデルの指定 |
|---|---|---|
| 設計（段階 4 と 5） | general-purpose | 指定していない |
| 実装（いま動いているもの） | general-purpose | 指定していない |

そう判断した根拠は次のとおりです。

- **私が指定していない:** エージェントを起動するときに、モデルを指定しませんでした。
- **既定の扱い:** モデルを指定しないと、エージェントの種類の定義にあるモデルを使います。定義にも無ければ、起動したセッションのモデルを引き継ぎます。
- **既定を変える設定が無い:**
  - サブエージェントの既定のモデルを決める環境変数は、設定されていませんでした。
  - `~/.claude/settings.json` とプロジェクトの `.claude/settings.json` にも、そうした設定はありませんでした。
  - 独自のエージェントの定義（`~/.claude/agents/`、`.claude/agents/`）もありませんでした。

ただし、general-purpose の定義の中身は、私からは読めません。エージェントが実際にどのモデルで動いたかも、確かめる手段がありません。実際のモデルは、エージェントの画面（トランスクリプトの表示）で確かめられます。

ほかのモデル（Sonnet など）で動かしたいときは、次に起動するエージェントから指定できます。残っているのは実装後レビューのエージェントです。

## 75. ユーザー（2026-11-30 16:24）

確かめる方法は？

## 76. Claude

> 🔧 `Bash` Count model names recorded in subagent transcripts

確かめました。どちらのエージェントも Opus 5.5（`claude-opus-5-5`）で動いています。

エージェントの会話の記録（トランスクリプト）には、AI の応答ごとに、使ったモデルの名前が `"model"` の欄に書かれています。その欄だけを取り出して、名前ごとに数えました。

| エージェント | 記録にあったモデルの名前 | 応答の数 |
|---|---|---|
| 設計（段階 4 と 5） | `claude-opus-5-5` だけ | 163 |
| 実装（いま動いているもの） | `claude-opus-5-5` だけ | 941 |

どちらも、ほかのモデルの名前は 1 つもありませんでした。

ご自分で確かめる方法は 2 つあります。

1. **エージェントの画面で見る:** エージェントのトランスクリプトの表示を開くと、どのモデルで動いているかが分かります。
2. **記録の中の欄を数える:** 次のコマンドで、上と同じ数え方ができます。記録は大きいので、中身全体は開かずに、この欄だけを取り出してください。

   ```bash
   grep -o '"model":"[^"]*"' <トランスクリプトのファイル> | sort | uniq -c
   ```

   トランスクリプトのファイルは、このセッションの作業フォルダの `tasks/` の下に、エージェントごとに 1 つずつあります。

## 77. ユーザー（2026-11-30 16:24）

トランスクリプトの表示のどこを見れば良い？

## 78. Claude

> 🔧 `Agent` Find where subagent model is shown

前の答えで「エージェントの画面で、どのモデルで動いているかが分かる」と書きましたが、確かめずに書いたものです。画面のどこにモデルが出るのかは、私は知りません。

そのため、Claude Code の公式の文書で、画面のどこにモデルの名前が出るのかを、調べるエージェントに調べてもらっています。結果が戻ったら、見る場所をお知らせします。文書に書いていなければ、そのままお伝えします。

確実に確かめられる方法は、前の答えのコマンドで記録の `"model"` の欄を数えるやり方です。いまのところ、それで確かめた結果（どちらも `claude-opus-5-5` だけ）を正しいものとしてください。

Claude Code の公式の文書では、`/tasks` の一覧で見るのが確実です。

## 見る場所

**`/tasks` の一覧**

1. 入力欄に `/tasks` と入力します。
2. 実行中のサブエージェントの一覧が出ます。各エージェントの行に、モデルの名前が表示されます。エフォートの設定があれば、それも並べて出ます。

文書にははっきりこう書いてあります。

> To check which model a subagent is running on, run `/tasks`. Claude Code names the model on the subagent's row, and adds the effort level set for that subagent, if any.

これは Claude Code の v2.1.242 以降の機能です。出典は [Subagents の文書の「Check a subagent's model」の節](https://code.claude.com/docs/en/sub-agents.md) です。

いまの実装のエージェントは動いているので、一覧に出るはずです。設計のエージェントは終わってから時間が経っているので、もう一覧には出ません。文書によると、終わったエージェントが一覧に残るのは 30 秒だけです。

## ほかの画面

| 画面 | モデルが出るか |
|---|---|
| `/tasks` で行を選んで `Enter` で開くトランスクリプト | 文書に書いていない |
| `Ctrl+O` の会話の記録の表示 | 応答ごとにモデルが出る、と文書にある。ただし、これはメインの会話の説明で、サブエージェントの記録でも同じかは書いていない |
| `/agents` の画面 | 文書に書いていない |
| ステータスライン | 出ない。渡される情報はメインの会話のモデルだけ |

`Ctrl+O` については [Interactive mode の文書](https://code.claude.com/docs/en/interactive-mode.md)、ステータスラインについては [Status line の文書](https://code.claude.com/docs/en/statusline.md) に書いてあります。

前の答えで、私は確かめずに「トランスクリプトの表示でモデルが分かる」と書きました。文書で確かめられたのは `/tasks` の一覧だけです。お詫びして訂正します。

## モデルが決まる順番

文書には、サブエージェントのモデルは次の順で決まると書いてあります。

1. エージェントを起動するときの `model` の指定
2. エージェントの種類の定義にある `model` の欄
3. 環境変数 `CLAUDE_CODE_SUBAGENT_MODEL`
4. 起動したセッションのモデル

今回は 1〜3 のどれも無かったので、4 によりこのセッションと同じモデルになります。トランスクリプトの記録を数えた結果（どちらも `claude-opus-5-5` だけ）とも合っています。

## 79. ユーザー（2026-11-30 16:25）

<task-notification>
<task-id>a6b564c713290702f</task-id>
<tool-use-id>toolu_017qQYHMGLrWLX6CU2gFXB5s</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/a6b564c713290702f.output</output-file>
<status>completed</status>
<summary>Agent "Find where subagent model is shown" finished</summary>
<note>A task-notification fires each time this agent stops with no live background children of its own. The user can send it another message and resume it, so the same task-id may notify more than once.</note>
<result>This agent's report was delivered to you as a message from "a6b564c713290702f" (its SubagentHandback call). Read it there; it is not repeated here.
</result>
<usage><subagent_tokens>55731</subagent_tokens><tool_uses>8</tool_uses><duration_ms>39108</duration_ms></usage>
</task-notification>

## 80. ユーザー（2026-11-30 16:25）

進捗報告を続けてください

## 81. Claude

> 🔧 `Bash` Check implementation and E2E progress

16:25 時点で、実装しているエージェントは作業を続けています。止まってはいません。

| 項目 | 状態 |
|---|---|
| 新しいコミット | 16:22 のあとには無い。最後は `40d90e0`（結合テストの期待値を直したもの） |
| 作業中のファイル | 無い（コミットしない `.qiita-post.json` だけ） |
| 動いているもの | 13 分ほど前から E2E が動いている。テスト用の環境のコンテナがいま 7 つあり、数分おきに新しく作られている（いちばん新しいのは 1 分前） |
| 全件の結果のファイル | まだ出ていない |

作業の一覧で残っているのは、次の作業です。

- 作業 29〜34: 起動の確認、単体・結合テストの全件、E2E の全件、README の確認、実装の完了のチェック
- mock モードの全件が通ったあとの real モードの全件
- 実装後レビュー

終わりの見込みは 20:00 ごろのまま変えません。mock モードの全件の結果が出たら、測った時間で見込みを出し直します。

次は 16:55 ごろに確かめます。

## 82. ユーザー（2026-11-30 16:27）

<task-notification>
<task-id>bntod77oo</task-id>
<tool-use-id>toolu_014bxNRfnERG2UCGBXhNWHXm</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bntod77oo.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 83. Claude

> 🔧 `Bash` Wait 30 minutes as next progress check

今回は、待つための合図が先に鳴っただけです。16:25 に確かめたときから新しい動きは無く、お知らせすることもありません。

次は、30 分後の 16:57 ごろに確かめます。

## 84. ユーザー（2026-11-30 16:57）

<task-notification>
<task-id>bv2sljj2c</task-id>
<tool-use-id>toolu_01NrLUFwSzMCvPVAhyKD9Npi</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bv2sljj2c.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 85. Claude

> 🔧 `Bash` Check implementation and E2E progress

> 🔧 `Bash` Wait 30 minutes as next progress check

16:57 時点で、E2E の実行が進んでいます。

- テスト用の環境は 18 組目まで作られています（16:25 には 8 組目でした）。テストの後半では、本番環境も 8 組目まで作られています。
- テストを動かしている側は止まっていません。E2E の全件を流していると見ています。
- 新しいコミットはまだありません。全件の結果のファイルもまだ出ていません。

16:12 ごろから約 45 分流れていて、全件の見込みの 60〜85 分の後半に入っています。**mock モードの全件が終わるのは、17:15〜17:40 ごろの見込みです。** 結果が出たら、そこから先の見込みを出し直します。いまのところ、全体の終わりは 20:00 ごろのまま変えません。

次は 17:27 ごろに確かめます。

## 86. ユーザー（2026-11-30 17:27）

<task-notification>
<task-id>bxmh8wx6v</task-id>
<tool-use-id>toolu_01DWL5JjE32WaxzmUSZzVxcD</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bxmh8wx6v.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 87. Claude

> 🔧 `Bash` Check implementation and E2E progress

> 🔧 `Bash` Summarize the first mock E2E full run result

> 🔧 `Bash` Wait 30 minutes as next progress check

17:28 時点で、mock モードの E2E の全件の 1 回目が終わりました。30 本のうち、通ったのは 17 本で、落ちたのは 13 本でした。かかった時間は 63 分です。

## 落ちた 13 本の原因

**12 本は同じ原因で、E2E の設定の不足です。基盤のコードの不具合ではありません。**

| 原因 | 本数 |
|---|---|
| 環境を作るときに「環境の画面用のポートに空きがありません」（400）で断られた | 12 本 |
| 画面の環境の行が 15 秒以内に出なかった（`test_ui_language_from_browser`） | 1 本 |

- **12 本の原因:** 本番環境のシナリオが増えて、全件の中で作る環境の数が増えました。その結果、E2E の設定にある環境の画面用のポートが途中で足りなくなりました。足りなくなってからあとのテストが、環境を作れずに落ちています。
- **12 本の直し:** 実装しているエージェントが、E2E のポートの範囲を 100 個に広げました（`f0fbdd9`、push 済み）。
- **残りの 1 本:** 画面の行が待ち時間のうちに出なかったものです。同じ時期のポート不足で、環境を作れなかったためかもしれません。ただし、まだ確かめていません。2 回目の結果で分かります。

## いま

17:16 ごろから、直したあとの 2 回目の全件が動いています。

## 終わりの見込み

**全体の終わりを、20:00 ごろから 20:30 ごろに延ばします。**

| 段階 | 終わる見込み | 根拠 |
|---|---|---|
| mock モードの全件（2 回目） | 18:20 ごろ | 1 回目の実測が 63 分 |
| real モードの全件 | 19:50 ごろ | 約 1.5 時間 |
| 実装後レビュー | 20:30 ごろ | 約 30 分。設計と同じく別のエージェントに頼むので、少し余裕を見た |

2 回目でまた落ちるものがあれば、直す分だけさらに延びます。

次は 17:58 ごろに確かめます。

## 88. ユーザー（2026-11-30 17:58）

<task-notification>
<task-id>bgj4gfy4e</task-id>
<tool-use-id>toolu_01MmxHUgE6rEhZLxoYRonUo8</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bgj4gfy4e.output</output-file>
<status>completed</status>
<summary>Background command "Wait 30 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 89. Claude

> 🔧 `Bash` Check implementation and E2E progress

> 🔧 `Bash` Wait 25 minutes as next progress check

17:58 時点で、mock モードの E2E の全件の 2 回目が予定どおり動いています。

- テスト用の環境は 18 組目、本番環境は 8 組目まで進みました。1 回目の 16:57 と同じ段階で、1 回目と同じペースです。
- 1 回目は、このあたりから環境の画面用のポートが足りなくなり始めていました。今回は、ポートの範囲を広げたあとの実行です。
- 新しいコミットはありません。2 回目の結果のファイルも、まだ出ていません。`e2e/results/e2e.xml` は 17:15 の 1 回目のものです。

mock モードの全件は 18:20 ごろ、全体は 20:30 ごろに終わる見込みのままです。

次は 18:23 ごろに確かめます。2 回目の結果が出ていれば、通った本数と落ちた本数をお知らせします。

## 90. ユーザー（2026-11-30 18:23）

<task-notification>
<task-id>bdoh1amvu</task-id>
<tool-use-id>toolu_014a8BVfKXv4uUhvZEk9rdfz</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bdoh1amvu.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 91. Claude

> 🔧 `Bash` Check progress and latest E2E result

> 🔧 `Bash` Wait 25 minutes as next progress check

18:24 時点で、mock モードの E2E の全件の 2 回目は、まだ終わっていません。

- **進み具合:** テスト用の環境は 29 組目、本番環境は 11 組目まで進みました。
- **ポートの直し:** 1 回目は 18 組目のあたりで「環境の画面用のポートに空きがありません」が出始めていました。今回はそれを越えて環境を作れているので、ポートの範囲を広げた直しは効いています。
- **結果のファイル:** 2 回目の結果はまだ出ていません。`e2e/results/e2e.xml` は、17:15 に出た 1 回目のままです。
- **新しいコミット:** ありません。

**全件の 2 回目の終わりを 18:45 ごろ、全体の終わりを 20:45 ごろに延ばします。** 2 回目は始まってから約 68 分たち、1 回目（63 分）より長くかかっています。1 回目は、ポートが足りずに落ちたテストがすぐ終わっていました。2 回目は、それらのテストが最後まで動いているので、そのぶん長くかかっていると見ています。

次は 18:50 ごろに確かめます。

## 92. ユーザー（2026-11-30 18:49）

<task-notification>
<task-id>brwlfl2xt</task-id>
<tool-use-id>toolu_01TvK84kUY6cekYxxEBFvYG6</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/brwlfl2xt.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 93. Claude

> 🔧 `Bash` Check progress and latest E2E result

> 🔧 `Bash` Wait 25 minutes as next progress check

18:49 時点で、mock モードの E2E の全件の 2 回目は、まだ終わっていません。始まってから約 93 分たっています。

- 止まってはいません。テスト用の環境は 33 組目まで進み、いちばん新しい環境は数秒前に作られました。
- 2 回目の結果はまだ出ていません。`e2e/results/e2e.xml` は、17:15 に出た 1 回目のままです。
- 新しいコミットはありません。

**終わりの見込みを、また延ばします。**

| 段階 | 終わる見込み | 根拠 |
|---|---|---|
| mock モードの全件（2 回目） | 19:10 ごろ | 1 回目は 30 組目より前でポート不足が起き、そこからのテストがすぐ落ちて終わっていた。2 回目は、全部のテストが最後まで動くので、1 回目の 63 分より長くかかっている |
| real モードの全件 | 20:40 ごろ | 約 1.5 時間 |
| 実装後レビュー | 21:15 ごろ | 約 30 分 |

**全体の終わりは 21:15 ごろの見込みです。** 2 回目で落ちるテストがあれば、直す分だけさらに延びます。

次は 19:15 ごろに確かめます。

## 94. ユーザー（2026-11-30 19:14）

<task-notification>
<task-id>bxphndv2b</task-id>
<tool-use-id>toolu_01TP4DGtdYm1aWeGr51R6efd</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bxphndv2b.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 95. Claude

> 🔧 `Bash` Check progress and latest E2E result

> 🔧 `Bash` Check which E2E mode is now running

> 🔧 `Bash` Wait 25 minutes as next progress check

mock モードの E2E の全件が、2 回目で通りました。

## mock モードの全件の 2 回目

**30 本すべて通りました。落ちたテストも、エラーも 0 本です。**

| 項目 | 結果 |
|---|---|
| テストの数 | 30 本（既存のテスト 18 本と、今回足したテスト 12 本） |
| 通った本数 | 30 本 |
| かかった時間 | 103 分（17:16〜18:59） |

1 回目で落ちた 13 本は、2 回目ではすべて通りました。

- ポートが足りずに落ちた 12 本は、E2E のポートの範囲を広げた直しで通るようになりました。
- 画面の行が出ずに落ちた 1 本（`test_ui_language_from_browser`）も通りました。ポートが足りずに環境を作れなかったことが原因だった、と見てよさそうです。

## いま

19:08 から、**real モードの全件**が動いています。実行しているコンテナの設定が `E2E_MODE=real` になっているのを確かめました。AI は Ollama の `llama3.2:3b` を使っていて、NAS の検証用フォルダにも書き込みます（いただいた許可のとおりです）。

## 終わりの見込み

**全体の終わりは、21:30 ごろの見込みです。** mock モードの全件が、見込みの 60〜85 分より長い 103 分かかりました。real モードも、それに合わせて長めに見込みました。

| 段階 | 終わる見込み | 根拠 |
|---|---|---|
| real モードの全件 | 20:50 ごろ | mock モードの実測は 103 分。real モードは、本物の AI と NAS を使うので少し長くなる |
| 実装後レビュー | 21:30 ごろ | 約 30 分。別のエージェントに頼む |

次は 19:40 ごろに確かめます。

## 96. ユーザー（2026-11-30 19:40）

<task-notification>
<task-id>bmgzx2dxc</task-id>
<tool-use-id>toolu_01TdrbzqVT3R9MghmWfZ3rzo</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bmgzx2dxc.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 97. Claude

> 🔧 `Bash` Check real-mode E2E progress

> 🔧 `Bash` Wait 25 minutes as next progress check

19:41 時点で、real モードの E2E の全件が順調に進んでいます。

- テスト用の環境は 17 組目、本番環境は 4 組目まで進みました（始まってから約 33 分）。
- 新しいコミットはありません。
- real モードの結果のファイルは、まだ出ていません。`e2e/results/e2e.xml` は、18:59 に出た mock モードのもので、30 本すべて通っています。

**終わりの見込みは変えません。** real モードの全件は 20:50 ごろ、全体は 21:30 ごろに終わる見込みです。mock モードの 2 回目は、同じ 17 組目に約 40 分で着いていました。今回はそれより少し速いペースです。

次は 20:06 ごろに確かめます。

## 98. ユーザー（2026-11-30 20:06）

<task-notification>
<task-id>bg4swkr4u</task-id>
<tool-use-id>toolu_01KyvB2ChDs6kF2MQBKoMhpD</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bg4swkr4u.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 99. Claude

> 🔧 `Bash` Check real-mode E2E progress

> 🔧 `Bash` Wait 25 minutes as next progress check

20:06 時点で、real モードの E2E の全件は 1 時間ほど流れ、まだ終わっていません。

- **進み具合:** テスト用の環境は 22 組目、本番環境は 8 組目まで進みました。19:41 の 17 組目から 25 分で 5 組です。
- **止まってはいない:** いちばん新しい環境は 15 秒前に作られました。
- **新しいコミット:** ありません。
- **結果のファイル:** real モードの結果は、まだ出ていません。

この 25 分で、進むペースが落ちています。いまは本番環境を使うシナリオ（監視とメール、自動の戻しなど）のところです。1 本ごとに本番の起動を待ったり、監視の時間を待ったりするので、時間がかかっていると見ています。

**real モードの全件の終わりを 21:10 ごろ、全体の終わりを 21:45 ごろに延ばします。** mock モードの 2 回目は、環境が 33 組ほど作られて終わりました。real モードも同じくらい作られるとすると、残りは 11 組ほどです。

次は 20:31 ごろに確かめます。

## 100. ユーザー（2026-11-30 20:31）

<task-notification>
<task-id>b0mo2p31y</task-id>
<tool-use-id>toolu_014wFgGJzfx6dBWoq3fnfeXs</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/b0mo2p31y.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 101. Claude

> 🔧 `Bash` Check real-mode E2E progress

> 🔧 `Bash` Wait 25 minutes as next progress check

20:32 時点で、real モードの E2E の全件は 84 分流れ、まだ終わっていません。終わり近くまで来ています。

- テスト用の環境は 32 組目、本番環境は 12 組目まで進みました。20:06 の 22 組目から、26 分で 10 組です。
- mock モードの 2 回目は、環境が 33 組ほど作られたところで終わりました。今回もそれに近いところまで来ています。
- 新しいコミットはありません。
- real モードの結果のファイルは、まだ出ていません。

**終わりの見込みは変えません。** real モードの全件は 21:10 ごろ、実装後レビューを含めた全体は 21:45 ごろの見込みです。

次は 20:57 ごろに確かめます。

## 102. ユーザー（2026-11-30 20:57）

<task-notification>
<task-id>bv2e4wki7</task-id>
<tool-use-id>toolu_01GtGca6JouamVnsnmqW1qTW</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bv2e4wki7.output</output-file>
<status>completed</status>
<summary>Background command "Wait 25 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 103. Claude

> 🔧 `Bash` Check real-mode E2E progress and result

> 🔧 `Bash` Check whether the E2E runner is still active

> 🔧 `Bash` Wait 20 minutes as next progress check

20:57 時点で、real モードの E2E の全件は約 1 時間 50 分流れ、まだ終わっていません。

- 18 分ほど前から、新しい環境は作られていません。そのかわり、テスト用のメールサーバー（Mailpit）が 10 分前に起動し直されています。
- これは、監視とメールのテストの手順どおりの動きと見ています。このテストでは、メールサーバーを止めて本番のアプリを止め、8 分待って「通知のメールを送れませんでした」が出るのを確かめます。そのあとメールサーバーを動かし直し、2 分待って「戻りました」を確かめます。
- テストを動かしている側と基盤は、2 時間前から動き続けています。止まってはいません。
- 新しいコミットは無く、real モードの結果のファイルもまだ出ていません。

監視とメールのテストは待ち時間の長いテストです。終わりの見込みは少し延ばし、**real モードの全件を 21:20 ごろ、全体を 22:00 ごろ**とします。

次は 21:17 ごろに確かめます。

## 104. ユーザー（2026-11-30 21:17）

<task-notification>
<task-id>b0z7s62lt</task-id>
<tool-use-id>toolu_018fMiZSYsYSboRKkHcREDsG</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/b0z7s62lt.output</output-file>
<status>completed</status>
<summary>Background command "Wait 20 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 105. Claude

> 🔧 `Bash` Check real-mode E2E progress and result

> 🔧 `Bash` Check mode and command of the new E2E run

> 🔧 `Bash` Wait 20 minutes as next progress check

21:17 時点で、real モードの全件の実行は 21:03 ごろに終わりました。いまは 21:11 から、real モードだけで流すテスト（`real_only` の印の付いたテスト）が動いています。NAS の検証用フォルダを使うテストで、画面から NAS のマウントを頼むテストなどです。

**real モードの全件の結果は、まだ私には分かりません。**

- 結果のファイル `e2e/results/e2e.xml` は 21:10 に書き換えられていますが、中身は mock モードの結果（30 本すべて通過、17:16 に始まった実行）と同じです。
- real モードの全件の結果がどのファイルに残ったかは、確かめられていません。実装しているエージェントが結果を扱った可能性があります。
- 実装しているエージェントが戻ったら、その報告で確かめてお知らせします。

いま流れているテストの結果は、`e2e/results/e2e-real-only.xml` に出る設定になっています。

新しいコミットはありません。

**終わりの見込み**

- real モードだけのテスト: 21:40 ごろ
- 全体（実装後レビューを含む）: 22:15 ごろ

次は 21:37 ごろに確かめます。

The implementation agent reports all 36 tasks done. Verifying its key claims myself before moving to the post-implementation review.

> 🔧 `Bash` Verify checkers, git state, and existing containers

> 🔧 `Bash` Confirm HEAD matches remote and acceptance summary

Verified: all checks pass and the branch matches the remote. Starting the post-implementation review (isdd-build stage 2) in a fresh subagent.

> 🔧 `Agent` isdd-build post-implementation review

> 🔧 `Bash` Wait 25 minutes as next progress check

実装（isdd-build の段階 1）が終わりました。21:27 から、実装後レビュー（段階 2）を別のエージェントで始めています。

## 実装の結果

| 項目 | 結果 |
|---|---|
| 作業の一覧 | 36 件すべて済み |
| コミット | 31 件。すべて push 済みで、手元とリモートのブランチが同じ `f0fbdd9` であることを私も確かめた |
| 単体テストと結合テスト | 2227 件すべて通過（3 分 20 秒） |
| E2E の mock モードの全件 | 30 件すべて通過（2 回目。1 時間 43 分） |
| E2E の real モードの全件 | 34 件のうち 32 件通過、2 件不合格（1 時間 56 分） |
| real モードだけで流すテスト（NAS を使う 4 件） | 4 件すべて通過 |
| `check.sh --strict` | 私も実行し、合格を確かめた。対応表と依存の規則はエラー 0 件・警告 0 件。受け入れ判定の DS-TS は 36 件すべて合格で、要件は 136 件のうち 127 件が実装済み |
| `docs/proposals.md`（設計に無い部品の提案） | 無し |

既存のコンテナ（`applab-applab`、`applab-caddy`、`applab-samba`、`applab-set-repo`、`claudecodeui-eval`）は動いたままです。

**開発用の基盤は、新しいコードで作り直されています。** 起動の確認のために作り直しました。作り直す前に、DB を基盤のコンテナの中の `/data/applab-backup-20261130.db` に写してあります。

## real モードで落ちた 2 件

| テスト | 原因 | 今回の変更の不具合か |
|---|---|---|
| `test_nested_docker_compose_app` | メモリの上限を超えたコンテナの終了コードが、137 ではなく 125 だった（コンテナを待つ間に接続が切れた）。単独で流し直すと通った | 違うと見ている。全件を流している間の負荷で、結果が揺れたもの |
| `test_environment_creation_with_set` | この Mac の中のセットのリポジトリ（`applab-set-repo`）で、CLAUDE.md が `workspace/` の下にあり、`claude/` の下に無い。単独でも同じように落ちる | 違う。前の変更で、基盤はセットの `workspace/` を読まないことにした。テスト用のセットのリポジトリの中身が、その決まりに合っていない |

2 件目のテスト用のリポジトリは、この変更の外のものなので、まだ直していません。直すかどうかは、最後の報告でお伺いします。

## 実装で、設計と違えたところ（7 件）

実装後レビューで、正本の設計書に反映するかを決めます。

1. 本番環境のイメージに `docker-buildx-plugin` を足した。無いと、compose がイメージを作るときに古い作り方になるため。
2. 中継の記録の「実行したコマンド」の欄に、空の値を許した。設計書の中で、欄の決まり（1〜4000 文字）と手順（コマンドが無ければ空で記録する）が食い違っていたため。
3. リリースの中身を展開する前に、絶対パスが無いかを自分で確かめて断るようにした。Python の標準の扱いでは、絶対パスを断らずに先頭の `/` を取るだけだったため。
4. E2E の設定の値を変えた。本番環境のネットワークの範囲を、E2E の環境の範囲と重ならないようにし、ポートの範囲を広げた。
5. E2E のテスト用のアプリは、止めたら止まったままになるようにした。監視のテストで、止まったことを確かめるため。
6. 利用者の管理画面の無効化の確認は、本番環境を持つ利用者のときだけ出すようにした。
7. テストのために、部品を差し替えられる口を足した。

## 本番のサーバーで手で確かめる要件（6 件、未確認）

- 5 人が同時に環境を使えること
- HTTPS で開けること
- 社内ネットワーク側のアドレスだけで公開していること
- Linux のサーバーでも E2E が通ること
- 社内のメールサーバーにテストのメールが届くこと（`send-test-mail` を使う）
- バックアップの対象に本番環境の保存領域を入れたこと

## 終わりの見込み

実装後レビューは **22:00 ごろ**に終わる見込みです。そのあと、運用の文書（`docs/operations.md`）の状態を「要件に反映済み」に直し、プルリクエストを作って、最終報告を出します。全体の終わりは **22:15 ごろ**の見込みです。

次は 21:52 ごろに確かめます。

## 106. ユーザー（2026-11-30 21:38）

<task-notification>
<task-id>bh25govfu</task-id>
<tool-use-id>toolu_01445LBwRXtpQBc9dgBvGMqW</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/6e1b0d1a-6d8f-4b75-b1dd-7a9d9b59e5f0/tasks/bh25govfu.output</output-file>
<status>completed</status>
<summary>Background command "Wait 20 minutes as next progress check" completed (exit code 0)</summary>
</task-notification>

## 107. Claude

今回は、前に仕掛けておいた待ちの合図が鳴っただけです。新しく知らせることはありません。

実装後レビューのエージェントは 21:27 から動いていて、22:00 ごろに終わる見込みです。次は 21:52 ごろに確かめます。

The post-implementation review finished with zero mismatches. Verifying the canonical-document checks myself, then I'll update `docs/operations.md` and open the PR.

> 🔧 `Bash` Verify canonical docs checks and git state

> 🔧 `Bash` Confirm push state and list decision rows in operations.md

> 🔧 `Bash` Mark reflected items in operations.md and refresh section 9

> 🔧 `Bash` Read project backlog

> 🔧 `Bash` Update backlog/archive, commit ops doc status, push

Now creating the pull request (the human merges; I won't).

> 🔧 `Bash` Create pull request for issue #3

> 🔧 `Bash` Append estimate-vs-actual row to estimate log

> 🔧 `Bash` Extract this change's 1-2 rows from canonical doc

本番環境の変更（issue #3）の要件定義から、設計、実装、実装後レビューまでが終わりました。プルリクエストは https://github.com/notfolder/ai-applab/pull/4 です。マージはしていないので、レビューしてマージしてください。

検査の道具はすべて合格し、残っている未整合はありません。ただし、E2E の real モードの全件では 34 本のうち 2 本が落ちています。どちらも今回の変更の不具合ではないと見ています（下の「real モードで落ちた 2 本」）。

## 作った文書と変えた正本

| 文書 | 中身 |
|---|---|
| `.history/20261130-production-environment/change_requirements.md` | 変更要件定義書（ご確認済み） |
| `.history/20261130-production-environment/design_decisions.md` | 設計の判断 5 件（ご承認済み） |
| `.history/20261130-production-environment/change_detail_design.md`、`tasks.md` | 変更設計書と、作業の一覧 36 件 |
| `docs/requirements.md` | 正本の要件定義書。要件が 176 件になった（新しく 66 件、中身を変えた 24 件） |
| `docs/detail_design.md` | 正本の詳細設計書。設計 ID が 288 件になった |
| `docs/trace_map.md` | 設計 ID とコードの対応表 |
| `external/mail/` | メールサーバーの調査レポート、要件との整合確認レポート、環境変数の名前の一覧 |
| `docs/operations.md` | 運用の方針。反映した 60 項目を「要件に反映済み」にした。「開発兼検証環境は本番と同じ大きさにしない」と「本番をどこで動かすかは IT 部門が決める」は、運用の決め事で要件にしていないので「決定」のまま |

`docs/active_change` と `docs/active_issue` は消しました。コミットはすべて issue のブランチに push してあり、最後のコミットは `aaf08e0` です。

## 承認していただいた判断

- **要件:** 業務課題は次の 3 つです。
  - 確かめた版だけを本番に出す
  - 本番が止まったら持ち主にすぐ知らせる
  - 本番の不調を持ち主と AI が調べて直せるようにする
- **設計の判断:**
  - 本番の調査の中継は自作する
  - 本番環境のイメージは、環境と同じ取得元の Docker で作る
  - メールの送信には、Python の標準の `smtplib` を使う
  - 監視は、基盤の起動のときに始める
  - E2E のメールの受け手は Mailpit にする
- **除外した要件:** 無し

## 聞き取りで伺ったことと答え

- **業務課題:** 3 つに分ける（1A）。見込み経営効果は、既にある「算定せず、トライアルで測る」に結びつける（2A）。
- **メールサーバー:**
  - 社内のメール中継サーバーを使い、ポート 587 の STARTTLS と、送信専用のアカウントで送る。
  - 接続テストは、この Mac の中のテスト用のメールサーバーで行った（3C）。
- **公開アプリの振り分け:** URL のパスで振り分ける案を検討しましたが、ポートのままにしました。
- **複数人での開発:** やめました。管理者が持ち主を変えられるようにすることだけを入れました。
- **25 問と 14 問の聞き取り:** 推奨と違う案を選んでいただいたのは、次の 4 つです。
  - 起動を待つ時間を、本番環境ごとに決める
  - 持ち主を変えられるようにする
  - `.env.example` が無ければ、リリースを断る
  - 公開用のポートの範囲を、1000 個に広げる
- **強い要件:** 「AI ができることは人間もできるようにする」。本番環境の操作は、すべて画面からもできます。NAS のマウントも、画面から頼めます。
- **画面イメージ:** アスキーアートで描きました。このプロジェクトの `CLAUDE.md` と、全体の指示に、その決まりを足しました。
- **E2E の real モード:** NAS への書き込みを含めて流すことを許可していただきました。

## 検査の道具の結果（私が実行して確かめたもの）

```
rq_integrity_checker.py docs/requirements.md        ✓ 全てのチェックに合格（RQ-* 176 件）
rq_ds_link_checker.py docs/requirements.md docs/detail_design.md   ✓ 合格（欠落 0 件、不整合 0 件）
bash scripts/isdd/check.sh --strict
  対応表: エラー 0 件 / 警告 0 件、依存チェック: 合格
  DS-TS: 合格 36 / 不合格 0 / 未実行 0 / 要再実行 0（全 36）
  要件: 実装済み 127 / 不合格 0 / 未検証 0（全 136）
  ✓ 受け入れ判定に合格しました
```

| テスト | 件数 | 結果 |
|---|---|---|
| 単体テストと結合テスト | 2227 | すべて通過 |
| E2E の mock モードの全件 | 30 | すべて通過（103 分） |
| E2E の real モードの全件 | 34 | 32 本通過、2 本不合格（116 分） |
| real モードだけで流すテスト（NAS を使う） | 4 | すべて通過 |

### real モードで落ちた 2 本

| テスト | 原因 | 今回の変更の不具合か |
|---|---|---|
| `test_nested_docker_compose_app` | メモリの上限を超えたコンテナの終了コードが、137 ではなく 125 だった。単独で流し直すと通った | 違うと見ている。全件を流している間の負荷で、結果が揺れたもの |
| `test_environment_creation_with_set` | この Mac の中の Git サーバーにあるテスト用のセットが、CLAUDE.md を `workspace/` の下に置いていて、`claude/` の下に無い。単独でも落ちる | 違う。前の変更で、基盤はセットの `workspace/` を読まないことにした。テスト用のセットが、その決まりに合っていない |

## 実装後レビューの報告

### 未マッピング一覧

| 実装要素（修飾名） | 対応表の DS-ID | 設計書に DS-ID があるか | 対応する RQ-ID | 要件定義書に RQ-ID があるか | 状態 |
|---|---|---|---|---|---|
| 該当なし | ― | ― | ― | ― | ― |

要件の無い作りすぎは 0 件です（公開関数、クラス、ファイル。対応表の検査の警告 0 件）。

### 要件ごとの実装済み判定

| RQ-ID | RQ-TS | DS-TS | テスト | 結果 |
|---|---|---|---|---|
| `RQ-DT-APP-VIEWER` | ― | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-DT-CONNECTION-SETTINGS` | ― | `DS-TS-CONNECTION-SETTINGS-E2E` | `e2e/test_users_and_settings.py::test_connection_settings` | 実装済み |
| `RQ-DT-ENVIRONMENT` | ― | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-DT-ENVIRONMENT-CREATION-COMPLETED` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-DT-ENVIRONMENT-CREATION-FAILED` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS` | `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E` | `e2e/test_environments.py::test_environment_creation_errors` | 実装済み |
| `RQ-DT-ENVIRONMENT-DATA-RETENTION` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS`, `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP`, `RQ-TS-VERIFY-RELEASE` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-RELEASE-E2E` | `e2e/test_environments.py::test_environment_operations`, `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app`, `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-ENVIRONMENT-DELETED` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS`, `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS` | `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_creation_errors`, `e2e/test_environments.py::test_environment_operations` | 実装済み |
| `RQ-DT-ENVIRONMENT-RECREATED` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-OWNER-TRANSFER` | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-OWNER-TRANSFER-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_owner_transfer.py::test_owner_transfer` | 実装済み |
| `RQ-DT-ENVIRONMENT-RESUMED` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations` | 実装済み |
| `RQ-DT-ENVIRONMENT-STOPPED` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS`, `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_environments.py::test_environment_operations`, `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-DT-MONITORING-DOWN` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-DT-MONITORING-PAUSED` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-DT-MONITORING-RECOVERED` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-DT-NAS-MOUNT` | ― | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command` | 実装済み |
| `RQ-DT-PLATFORM-DATABASE` | ― | `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-RELEASE-E2E` | `e2e/test_environments.py::test_environment_operations`, `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-PRODUCTION-CHANGED` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-DT-PRODUCTION-CREATED` | `RQ-TS-VERIFY-PRODUCTION-CREATION` | `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-DT-PRODUCTION-DELETED` | `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-PRODUCTION-DELETE-RULES-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_production.py::test_production_delete_rules`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-DT-PRODUCTION-DOTENV-ITEM` | ― | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-PRODUCTION-ENVIRONMENT` | ― | `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-DT-PRODUCTION-RELEASED` | `RQ-TS-VERIFY-RELEASE` | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-PRODUCTION-RESUMED` | `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-DT-PRODUCTION-ROLLED-BACK` | `RQ-TS-VERIFY-AUTO-ROLLBACK` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback` | 実装済み |
| `RQ-DT-PRODUCTION-SECRET-PROTECTION` | `RQ-TS-VERIFY-RELEASE` | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-PRODUCTION-STOPPED` | `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-DT-PUBLISHED-APP` | ― | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-DT-RELAY-RECORD` | ― | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-DT-RELAY-RECORD-RETENTION` | `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-DT-RELEASED-VERSION` | ― | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-DT-SECRET-IN-DOTENV` | `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` | `DS-TS-SECRETS-FROM-DOTENV-E2E` | `e2e/test_settings_command.py::test_secrets_from_dotenv` | 実装済み |
| `RQ-DT-SECRET-PROTECTION` | `RQ-TS-VERIFY-CONNECTION-SETTINGS`, `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND` | `DS-TS-CONNECTION-SETTINGS-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `e2e/test_users_and_settings.py::test_connection_settings`, `e2e/test_apps_and_storage.py::test_nas_mount_by_command` | 実装済み |
| `RQ-DT-SETTINGS-FILE` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE` | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_environments.py::test_announcements_and_set_update`, `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-DT-SHARE-PERMISSION` | ― | `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `e2e/test_apps_and_storage.py::test_workspace_smb_share` | 実装済み |
| `RQ-DT-SKILL-SET` | ― | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-DT-USER` | ― | `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-EX-CONTROL-CONTAINERS` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-NAS-MOUNT-FROM-SCREEN`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP`, `RQ-TS-VERIFY-PRODUCTION-CREATION`, `RQ-TS-VERIFY-PRODUCTION-RELAY`, `RQ-TS-VERIFY-RELEASE` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-PRODUCTION-CREATION-E2E`, `DS-TS-PRODUCTION-RELAY-E2E`, `DS-TS-RELEASE-E2E` | `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_nas_mount_from_screen.py::test_nas_mount_from_screen`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app`, `e2e/test_production.py::test_production_creation`, `e2e/test_production_relay.py::test_production_relay`, `e2e/test_production.py::test_release` | 実装済み |
| `RQ-EX-FETCH-SKILL-SET-REPOSITORY` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E`, `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-MOCK-GIT-SERVER` | `e2e/test_environments.py::test_announcements_and_set_update`, `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_environments.py::test_announcements_and_set_update` | 実装済み |
| `RQ-EX-MOUNT-NAS-SHARE` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND` | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command` | 実装済み |
| `RQ-EX-SEND-NOTIFICATION-EMAIL` | `RQ-TS-VERIFY-AUTO-ROLLBACK`, `RQ-TS-VERIFY-MONITORING-AND-EMAIL`, `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email`, `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-EX-START-CONVERSATION-BY-API` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-MOCK-AI-SERVER` | `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-FT-ACT-AS-OWNER-BY-COMMAND` | `RQ-TS-VERIFY-APP-PUBLISHING-BY-COMMAND`, `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND`, `RQ-TS-VERIFY-RELEASE`, `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` | `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E`, `DS-TS-RELEASE-E2E`, `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_app_publishing_by_command`, `e2e/test_settings_command.py::test_environment_operations_by_command`, `e2e/test_production.py::test_release`, `e2e/test_settings_command.py::test_user_administration_by_command` | 実装済み |
| `RQ-FT-APPLY-SKILL-SET` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-FT-AUTHENTICATE-USER` | `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-FT-AUTO-REVERT-PRODUCTION-DOTENV` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE` | `RQ-TS-VERIFY-AUTO-ROLLBACK` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback` | 実装済み |
| `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-FT-CHANGE-PRODUCTION-DOTENV` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS`, `RQ-TS-VERIFY-RELEASE` | `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E`, `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits`, `e2e/test_production.py::test_release` | 実装済み |
| `RQ-FT-CHANGE-PRODUCTION-LIMITS` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-FT-CHECK-BEFORE-RELEASE` | `RQ-TS-VERIFY-RELEASE` | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-FT-CHECK-DOTENV-BEFORE-READ` | `RQ-TS-VERIFY-MISSING-DOTENV-VARIABLE`, `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` | `DS-TS-MISSING-DOTENV-VARIABLE-E2E`, `DS-TS-SECRETS-FROM-DOTENV-E2E` | `e2e/test_settings_command.py::test_missing_dotenv_variable`, `e2e/test_settings_command.py::test_secrets_from_dotenv` | 実装済み |
| `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND`, `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES`, `RQ-TS-VERIFY-PRODUCTION-OPERATIONS`, `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` | `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E`, `DS-TS-PRODUCTION-DELETE-RULES-E2E`, `DS-TS-PRODUCTION-OPERATIONS-E2E`, `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_environment_operations_by_command`, `e2e/test_production.py::test_production_delete_rules`, `e2e/test_production.py::test_production_operations`, `e2e/test_settings_command.py::test_user_administration_by_command` | 実装済み |
| `RQ-FT-CONFIRM-PRODUCTION-DELETE` | `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-PRODUCTION-DELETE-RULES-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_production.py::test_production_delete_rules`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-FT-CREATE-ENVIRONMENT` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E`, `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_errors`, `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT` | `RQ-TS-VERIFY-PRODUCTION-CREATION` | `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-FT-DEFAULT-AUTO-PERMISSION` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-FT-GATE-APP-ACCESS` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-FT-GUIDE-PRODUCTION-OPERATIONS` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-PRODUCTION` | `DS-TS-COMMON-SKILLS-GUIDE-PRODUCTION-E2E` | `e2e/test_production.py::test_common_skills_guide_production` | 実装済み |
| `RQ-FT-GUIDE-SETTINGS-COMMAND` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-SETTINGS` | `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | `e2e/test_settings_command.py::test_common_skills_guide_settings` | 実装済み |
| `RQ-FT-HIDE-DOTENV-FROM-SMB` | `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` | `DS-TS-SECRETS-FROM-DOTENV-E2E` | `e2e/test_settings_command.py::test_secrets_from_dotenv` | 実装済み |
| `RQ-FT-KEEP-NOTIFICATION-ADDRESS` | `RQ-TS-VERIFY-PRODUCTION-CREATION` | `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-FT-KEEP-ONE-PREVIOUS-VERSION` | `RQ-TS-VERIFY-AUTO-ROLLBACK` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback` | 実装済み |
| `RQ-FT-KEEP-PRODUCTION-DATA` | `RQ-TS-VERIFY-RELEASE` | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-FT-LIMIT-ENVIRONMENT-COUNT` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS` | `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E` | `e2e/test_environments.py::test_environment_creation_errors` | 実装済み |
| `RQ-FT-LIMIT-PRODUCTION-RESOURCES` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-FT-LIMIT-PUBLISHED-APPS` | `RQ-TS-VERIFY-APP-PUBLISHING-LIMITS`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-APP-PUBLISHING-LIMITS-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_limits`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-FT-MANAGE-USERS` | `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-FT-MARK-SET-UPDATE` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE` | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` | `e2e/test_environments.py::test_announcements_and_set_update` | 実装済み |
| `RQ-FT-MONITOR-PRODUCTION-APPS` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-FT-NOTIFICATION-EMAIL-CONTENT` | `RQ-TS-VERIFY-AUTO-ROLLBACK`, `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-FT-NOTIFY-BY-EMAIL` | `RQ-TS-VERIFY-AUTO-ROLLBACK`, `RQ-TS-VERIFY-MONITORING-AND-EMAIL`, `RQ-TS-VERIFY-OWNER-TRANSFER`, `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E`, `DS-TS-OWNER-TRANSFER-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email`, `e2e/test_owner_transfer.py::test_owner_transfer`, `e2e/test_production.py::test_production_dotenv_and_limits` | 実装済み |
| `RQ-FT-ONE-APP-PER-ENVIRONMENT` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-SETTINGS` | `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | `e2e/test_settings_command.py::test_common_skills_guide_settings` | 実装済み |
| `RQ-FT-ONE-PRODUCTION-PER-ENVIRONMENT` | `RQ-TS-VERIFY-PRODUCTION-CREATION` | `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-FT-OPERATE-ENVIRONMENT` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations` | 実装済み |
| `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT` | `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-FT-PASS-SIGNED-IDENTITY` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-FT-PAUSE-MONITORING-DURING-OPERATIONS` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-FT-PROVIDE-COMMON-SKILLS` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app` | 実装済み |
| `RQ-FT-PROVIDE-GIT-TOOLS` | `RQ-TS-VERIFY-CONNECTION-SETTINGS` | `DS-TS-CONNECTION-SETTINGS-E2E` | `e2e/test_users_and_settings.py::test_connection_settings` | 実装済み |
| `RQ-FT-PUBLISH-APP` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP`, `RQ-TS-VERIFY-RELEASE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-RELEASE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app`, `e2e/test_production.py::test_release` | 実装済み |
| `RQ-FT-READ-SECRETS-FROM-DOTENV` | `RQ-TS-VERIFY-RELEASE`, `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` | `DS-TS-RELEASE-E2E`, `DS-TS-SECRETS-FROM-DOTENV-E2E` | `e2e/test_production.py::test_release`, `e2e/test_settings_command.py::test_secrets_from_dotenv` | 実装済み |
| `RQ-FT-RECORD-RELAY-OPERATIONS` | `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION` | `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES` | `DS-TS-PRODUCTION-DELETE-RULES-E2E` | `e2e/test_production.py::test_production_delete_rules` | 実装済み |
| `RQ-FT-REGISTER-CONNECTION-SETTINGS` | `RQ-TS-VERIFY-CONNECTION-SETTINGS` | `DS-TS-CONNECTION-SETTINGS-E2E` | `e2e/test_users_and_settings.py::test_connection_settings` | 実装済み |
| `RQ-FT-REJECT-CONCURRENT-OPERATION` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS`, `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations`, `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-FT-RELAY-PRODUCTION-DOCKER` | `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-FT-RELEASE-TO-PRODUCTION` | `RQ-TS-VERIFY-RELEASE` | `DS-TS-RELEASE-E2E` | `e2e/test_production.py::test_release` | 実装済み |
| `RQ-FT-REQUEST-NAS-MOUNT` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-NAS-MOUNT-FROM-SCREEN`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_nas_mount_from_screen.py::test_nas_mount_from_screen`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` | `RQ-TS-VERIFY-APP-PUBLISHING-BY-COMMAND`, `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND`, `RQ-TS-VERIFY-PRODUCTION-SCREEN`, `RQ-TS-VERIFY-RELEASE`, `RQ-TS-VERIFY-SECRETS-FROM-DOTENV`, `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` | `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E`, `DS-TS-RELEASE-E2E`, `DS-TS-SECRETS-FROM-DOTENV-E2E`, `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_app_publishing_by_command`, `e2e/test_settings_command.py::test_environment_operations_by_command`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount`, `e2e/test_production.py::test_release`, `e2e/test_settings_command.py::test_secrets_from_dotenv`, `e2e/test_settings_command.py::test_user_administration_by_command` | 実装済み |
| `RQ-FT-RESTRICT-NAS-MOUNT-RANGE` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND` | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command` | 実装済み |
| `RQ-FT-RESTRICT-RELAY-OPERATIONS` | `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-FT-RESTRICT-TO-OWNER` | `RQ-TS-VERIFY-OWNER-ONLY-ACCESS`, `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-OWNER-ONLY-ACCESS-E2E`, `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_environments.py::test_owner_only_access`, `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-FT-RETRY-NOTIFICATION-EMAIL` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | 実装済み |
| `RQ-FT-ROLLBACK-PRODUCTION` | `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-FT-RUN-NESTED-DOCKER` | `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP` | `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app` | 実装済み |
| `RQ-FT-SET-APP-VIEWERS` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-FT-SET-SHARE-PERMISSIONS` | `RQ-TS-VERIFY-WORKSPACE-SMB-SHARE` | `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `e2e/test_apps_and_storage.py::test_workspace_smb_share` | 実装済み |
| `RQ-FT-SET-STARTUP-WAIT-TIME` | `RQ-TS-VERIFY-AUTO-ROLLBACK`, `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` | `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_auto_rollback`, `e2e/test_production.py::test_production_operations` | 実装済み |
| `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` | `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER` | `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `e2e/test_settings_command.py::test_ui_language_from_browser` | 実装済み |
| `RQ-FT-SHARE-WORKSPACE-SMB` | `RQ-TS-VERIFY-WORKSPACE-SMB-SHARE` | `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `e2e/test_apps_and_storage.py::test_workspace_smb_share` | 実装済み |
| `RQ-FT-SHOW-ANNOUNCEMENTS` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE` | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` | `e2e/test_environments.py::test_announcements_and_set_update` | 実装済み |
| `RQ-FT-START-FIRST-CONVERSATION` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-FT-STOP-DISABLED-USER-ENVIRONMENTS` | `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-FT-TRANSFER-ENVIRONMENT-OWNER` | `RQ-TS-VERIFY-OWNER-TRANSFER` | `DS-TS-OWNER-TRANSFER-E2E` | `e2e/test_owner_transfer.py::test_owner_transfer` | 実装済み |
| `RQ-FT-TRANSFER-OWNER-RULES` | `RQ-TS-VERIFY-OWNER-TRANSFER` | `DS-TS-OWNER-TRANSFER-E2E` | `e2e/test_owner_transfer.py::test_owner_transfer` | 実装済み |
| `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER` | `RQ-TS-VERIFY-OWNER-TRANSFER` | `DS-TS-OWNER-TRANSFER-E2E` | `e2e/test_owner_transfer.py::test_owner_transfer` | 実装済み |
| `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP` | `DS-TS-MOCK-MAIL-SERVER`, `DS-TS-MONITORING-AND-EMAIL-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | `e2e/test_production.py::test_auto_rollback`, `e2e/test_monitoring_and_email.py::test_monitoring_and_email`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app` | 実装済み |
| `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations` | 実装済み |
| `RQ-NF-AI-RECEIVES-PRODUCTION-DATA` | ― | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-NF-AUDIT-TRAIL-NOT-REQUIRED` | ― | ― | 手動: 設計書に監査ログが無く、出すのが動作ログとエラーログだけであることを読んで確かめる | 確認済み（手動） |
| `RQ-NF-AVAILABILITY-NOT-REQUIRED` | ― | ― | 手動: 設計書に、冗長化などの可用性のための構成が無いことを読んで確かめる | 確認済み（手動） |
| `RQ-NF-CONCURRENT-USERS-5` | ― | ― | 手動: 本番のサーバーで、5 人が同時に環境を 1 つずつ稼働させ、どの環境の画面も開けて操作できることを見る。サーバーのメモリが「環境 1 つの上限 × 同時に稼働する数」より大きいことを確かめる | 未確認（手動） |
| `RQ-NF-ENVIRONMENT-CREATION-3MIN` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-NF-ENVIRONMENT-ISOLATION` | `RQ-TS-VERIFY-APP-PUBLISHING-LIMITS`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP`, `RQ-TS-VERIFY-OWNER-ONLY-ACCESS`, `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-APP-PUBLISHING-LIMITS-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-OWNER-ONLY-ACCESS-E2E`, `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_limits`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app`, `e2e/test_environments.py::test_owner_only_access`, `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-NF-HTTPS-IN-PRODUCTION` | ― | ― | 手動: 本番のサーバーで証明書を設定し、基盤の画面、公開アプリ、環境の画面の URL が HTTPS で開け、HTTP では開けないことを見る | 未確認（手動） |
| `RQ-NF-INTERNAL-NETWORK-ONLY` | ― | ― | 手動: 本番のサーバーで、ポートを公開するアドレスが社内ネットワーク側のアドレスになっていること（`BIND_ADDRESS`）を、コンテナの一覧のポートの表示で見る | 未確認（手動） |
| `RQ-NF-MAC-AND-LINUX` | ― | ― | 手動: 開発用の Mac（OrbStack）と本番の Linux サーバーの両方で、E2E の `mock` モードが全件通ることを見る | 未確認（手動） |
| `RQ-NF-MIGRATION-NOT-REQUIRED` | ― | ― | 手動: 設計書に、ほかのシステムからのデータの移行の手順が無く、基盤を初めて動かすときは空の DB から始まることを読んで確かめる（基盤の版を上げるときに、基盤自身の DB の形を移し替える処理は、ほかのシステムからの移行にあたらない） | 確認済み（手動） |
| `RQ-NF-NO-TECHNICAL-GUARD-FOR-PRODUCTION-EDIT` | ― | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-NF-PASSWORD-AUTHENTICATION` | ― | `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-NF-TWO-ROLES-AND-OWNERSHIP` | `RQ-TS-VERIFY-OWNER-ONLY-ACCESS`, `RQ-TS-VERIFY-OWNER-TRANSFER`, `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-OWNER-ONLY-ACCESS-E2E`, `DS-TS-OWNER-TRANSFER-E2E`, `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_environments.py::test_owner_only_access`, `e2e/test_owner_transfer.py::test_owner_transfer`, `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-NF-UNMODIFIED-CLAUDECODEUI` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET` | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | 実装済み |
| `RQ-OP-COMPOSE-STARTUP` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS` | `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations` | 実装済み |
| `RQ-OP-CONFIRM-MAIL-ON-SERVER` | ― | ― | 手動: 本番の Linux サーバーで基盤を動かし始めるときに、サーバーを管理する人が `.env` に社内のメール中継サーバーの設定を書き、`docker compose exec applab python -m applab.cli send-test-mail <自分のメールアドレス>` を実行して、「送りました」と出て、メールが届くことを見る。証明書を確かめられないと出たら、社内の証明書の発行元のファイルを `SMTP_CA_FILE` に設定して実行し直す | 未確認（手動） |
| `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` | ― | `DS-TS-ADMIN-CLEANUP-CLI-E2E` | `e2e/test_users_and_settings.py::test_admin_cleanup_cli` | 実装済み |
| `RQ-OP-PRODUCTION-DATA-BACKUP` | ― | ― | 手動: サーバーを管理する人が、サーバーのバックアップの対象に本番環境の保存領域（`applab-prod-state`）を入れたことを、バックアップの設定で見る。README に対象の保存領域が 5 つと書いてあることを読む | 未確認（手動） |
| `RQ-OP-SETTINGS-BY-FILE` | ― | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` | `e2e/test_environments.py::test_announcements_and_set_update` | 実装済み |
| `RQ-UI-ENVIRONMENT-CREATE-SCREEN` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER` | `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E`, `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `e2e/test_environments.py::test_environment_creation_errors`, `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_settings_command.py::test_ui_language_from_browser` | 実装済み |
| `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE`, `RQ-TS-VERIFY-APP-PUBLISHING-LIMITS`, `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-NAS-MOUNT-FROM-SCREEN`, `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP`, `RQ-TS-VERIFY-PRODUCTION-CREATION`, `RQ-TS-VERIFY-WORKSPACE-SMB-SHARE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E`, `DS-TS-APP-PUBLISHING-LIMITS-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-PRODUCTION-CREATION-E2E`, `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate`, `e2e/test_apps_and_storage.py::test_app_publishing_limits`, `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_nas_mount_from_screen.py::test_nas_mount_from_screen`, `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation`, `e2e/test_apps_and_storage.py::test_nested_docker_compose_app`, `e2e/test_production.py::test_production_creation`, `e2e/test_apps_and_storage.py::test_workspace_smb_share` | 実装済み |
| `RQ-UI-ENVIRONMENT-LIST-SCREEN` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS`, `RQ-TS-VERIFY-PRODUCTION-CREATION`, `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES` | `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E`, `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-PRODUCTION-CREATION-E2E`, `DS-TS-PRODUCTION-DELETE-RULES-E2E` | `e2e/test_environments.py::test_announcements_and_set_update`, `e2e/test_environments.py::test_environment_creation_with_set`, `e2e/test_environments.py::test_environment_operations`, `e2e/test_production.py::test_production_creation`, `e2e/test_production.py::test_production_delete_rules` | 実装済み |
| `RQ-UI-LOGIN-SCREEN` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE`, `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E`, `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate`, `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |
| `RQ-UI-PERSONAL-SETTINGS-SCREEN` | `RQ-TS-VERIFY-CONNECTION-SETTINGS`, `RQ-TS-VERIFY-PRODUCTION-CREATION` | `DS-TS-CONNECTION-SETTINGS-E2E`, `DS-TS-PRODUCTION-CREATION-E2E` | `e2e/test_users_and_settings.py::test_connection_settings`, `e2e/test_production.py::test_production_creation` | 実装済み |
| `RQ-UI-PRODUCTION-DETAIL-SCREEN` | `RQ-TS-VERIFY-PRODUCTION-RELAY`, `RQ-TS-VERIFY-PRODUCTION-SCREEN` | `DS-TS-PRODUCTION-RELAY-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_production_relay.py::test_production_relay`, `e2e/test_production.py::test_production_screen`, `e2e/test_production.py::test_production_screen_nas_mount` | 実装済み |
| `RQ-UI-PRODUCTION-DOCKER-RELAY` | `RQ-TS-VERIFY-PRODUCTION-RELAY` | `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | 実装済み |
| `RQ-UI-SETTINGS-COMMAND` | `RQ-TS-VERIFY-APP-PUBLISHING-BY-COMMAND`, `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND`, `RQ-TS-VERIFY-MISSING-DOTENV-VARIABLE`, `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-TS-VERIFY-OWNER-TRANSFER`, `RQ-TS-VERIFY-PRODUCTION-CREATION`, `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES`, `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS`, `RQ-TS-VERIFY-PRODUCTION-OPERATIONS`, `RQ-TS-VERIFY-RELEASE`, `RQ-TS-VERIFY-SECRETS-FROM-DOTENV`, `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER`, `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` | `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E`, `DS-TS-MISSING-DOTENV-VARIABLE-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-OWNER-TRANSFER-E2E`, `DS-TS-PRODUCTION-CREATION-E2E`, `DS-TS-PRODUCTION-DELETE-RULES-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E`, `DS-TS-PRODUCTION-OPERATIONS-E2E`, `DS-TS-RELEASE-E2E`, `DS-TS-SECRETS-FROM-DOTENV-E2E`, `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E`, `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_app_publishing_by_command`, `e2e/test_settings_command.py::test_environment_operations_by_command`, `e2e/test_settings_command.py::test_missing_dotenv_variable`, `e2e/test_apps_and_storage.py::test_nas_mount_by_command`, `e2e/test_owner_transfer.py::test_owner_transfer`, `e2e/test_production.py::test_production_creation`, `e2e/test_production.py::test_production_delete_rules`, `e2e/test_production.py::test_production_dotenv_and_limits`, `e2e/test_production.py::test_production_operations`, `e2e/test_production.py::test_release`, `e2e/test_settings_command.py::test_secrets_from_dotenv`, `e2e/test_settings_command.py::test_ui_language_from_browser`, `e2e/test_settings_command.py::test_user_administration_by_command` | 実装済み |
| `RQ-UI-SIGNING-KEY-API` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE` | `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | 実装済み |
| `RQ-UI-USER-ADMIN-SCREEN` | `RQ-TS-VERIFY-OWNER-TRANSFER`, `RQ-TS-VERIFY-USER-ADMINISTRATION` | `DS-TS-OWNER-TRANSFER-E2E`, `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_owner_transfer.py::test_owner_transfer`, `e2e/test_users_and_settings.py::test_user_administration` | 実装済み |

## 依頼に無く自分で決めた項目（1-2 の表。今回の変更の分）

正本に反映したときに、承認の列が「承認済」になっています。変更要件定義書を確認していただいたことを、承認とみなした扱いです。直したい行があればお知らせください。

| 項目 | 決めた内容 | 根拠（最小案か、依頼のどこから推測したか） | 承認（承認済 / 未確認） |
|---|---|---|---|
| 監視の接続の仕方 | 本番の公開アプリごとに、本番環境の中でアプリが待ち受けるポートの `/` へ HTTP の GET を送る。応答を待つのは 10 秒まで。転送の応答（3xx）は動いているとみなし、転送先は追わない。応答が無いか 5xx なら失敗 | 最小案。回答「応答が無いか 5xx なら失敗とし、関門を通らないので 401 や 403 を返すアプリも動いているとみなす」から組み立てた | 承認済 |
| 戻ったとみなす基準 | 止まったとみなしたあと、接続が 1 回でも成功したら戻ったとみなす | 最小案 | 承認済 |
| 起動の確認の仕方 | 起動を待つ時間のあいだ、5 秒ごとに本番の公開アプリのすべてへ監視と同じ接続を試し、すべてが 1 回ずつ成功したら起動したとみなす | 最小案。回答「待つ時間の中で、本番の公開アプリのすべてが応答すれば起動したとみなす」から組み立てた | 承認済 |
| 監視を始める時機 | 最初のリリースで起動の確認が済んでから監視を始める。本番の公開アプリが 0 件になったら「監視していない」にする | 最小案。リリースの前はアプリが無く、止まったと誤って知らせるため | 承認済 |
| compose のファイル | リリースでは、作業フォルダの直下にある docker compose の既定の名前のファイル（`compose.yaml` など）を使う。無ければ「compose のファイルがありません」で断る | 最小案。本番環境のアプリは docker compose で動かすと決めたため | 承認済 |
| `.env.example` と本番の `.env` の比べ方 | 作業フォルダの直下の `.env.example` の `名前=` の行の名前が、すべて本番の `.env` にあるかを比べる。本番の `.env` にだけある項目は、そのまま残す | 最小案。回答「`.env.example` と本番の `.env` の項目を比べ、足りなければ止める」から組み立てた | 承認済 |
| リリースのときの環境の状態 | 環境が稼働中のときだけリリースできる。停止中なら「環境を再開してからリリースしてください」で断る。作業フォルダが Git リポジトリでなければ「作業フォルダが Git リポジトリではありません」で断る。前の版に戻す、再起動、本番の `.env` と上限の変更は、環境が停止中でもできる | 最小案。コミットの中身は作業フォルダの Git から取り出すため | 承認済 |
| コミットしていない変更の判定 | 作業フォルダに、コミットしていない変更か、Git で管理していないファイル（`.gitignore` で無視されるものを除く）があれば、「コミットしていない変更は含めていません」を出す | 最小案。既存の「Git に保管していない変更」の調べ方に合わせた | 承認済 |
| 本番環境の状態 | 作成中、稼働中、リリース中、前の版に戻し中、変更中、停止中、起動しませんでした、エラーの 8 つ。変更中は、本番の `.env` の変更、上限の変更、再起動、NAS のマウントによる作り直しの間。エラーは、本番環境の作成に失敗したとき | 回答で決めた 6 つ（作成中、稼働中、リリース中、前の版に戻し中、停止中、起動しませんでした）に、同時の操作を断るための「変更中」と、既存の環境と同じ「エラー」を足した | 承認済 |
| 前の版でも起動しなかったとき | 自動で戻した前の版も起動の確認に通らなければ、「起動しませんでした」の状態にして、メールで知らせる。本番の `.env` を自動で前に戻しても起動しないときも同じ | 最小案。戻す先がそれ以上無いため | 承認済 |
| 通知のメールの件名 | 「[applab] 環境の名前（本番）: 」に続けて、「止まりました」「戻りました」「起動しなかったので前の版に戻しました」「起動しなかったので本番の .env を前に戻しました」「起動しませんでした」「持ち主になりました」のどれか | 最小案 | 承認済 |
| 通知のメールの本文 | 日時、本番環境、知らせの内容、公開アプリの名前と URL、基盤の本番環境の詳細画面の URL。前の版に戻したときは「本番のデータは戻っていません」を添える。持ち主の変更の知らせは、環境の名前と、変えた管理者のユーザー名 | 最小案。回答「戻す前に『データは戻りません』と知らせる」に合わせた | 承認済 |
| 通知のメールを送れなかった知らせを消す時機 | 次にその本番環境の通知のメールを送れたら消す | 最小案 | 承認済 |
| 本番の `.env` の項目の名前と値 | 名前は半角の英大文字、数字、下線で 1〜100 文字、先頭は英大文字。値は 0〜4000 文字で、改行を含まない。違反は「項目の名前は半角の英大文字、数字、下線にしてください」「値に改行は使えません」「値は 4000 文字までです」 | 最小案。名前の規則は、回答で承認したコマンドの文言に合わせた | 承認済 |
| 本番の秘密の見分け方 | `applab prod env secret` と画面の秘密の入力欄で足した項目を秘密として記録し、一覧と画面には末尾 4 文字だけ出す | 最小案。既存の「キーとトークンの表示」と同じ扱い | 承認済 |
| 本番の `.env` の変更の反映 | 変えたあと、基盤が本番環境で `docker compose up -d` を実行し、変わった項目を使うサービスだけを作り直す | 最小案。docker compose は、設定が変わったサービスだけを作り直す | 承認済 |
| 本番環境の上限の指定の仕方 | メモリは GB の整数、CPU は個数の整数。1 以上、管理者が決めた最大値以下 | 最小案 | 承認済 |
| 中継で許す操作 | 読み取り（コンテナ、イメージ、ボリューム、ネットワークの一覧と詳細、ログ、使用量、プロセスの一覧、コンテナの変更点の一覧、コンテナからのファイルの取り出し、Docker の情報と版）と、コマンドの実行（`docker exec`）。それ以外（作成、起動、停止、再起動、削除、コンテナへのファイルの書き込み、イメージの取得と作成、ネットワークとボリュームの操作）は「この操作は本番の調査の中継では使えません。applab で頼んでください」で断る | 2026-11-30 の決定「読み取り（ログ、使用量、設定、ファイルの取り出し）とコマンドの実行を許す。止める、消す、作るは許さない」から組み立てた。断るときの文言は最小案 | 承認済 |
| 本番環境が停止中のときの中継 | 「本番環境は停止中です」で断る | 最小案 | 承認済 |
| Docker のコンテキストを用意する時機 | 環境の起動のときに、環境の中に Docker のコンテキスト `prod` を用意する。本番環境が無いときは、中継が「本番環境はありません」で断る | 最小案。回答「開発兼検証環境に、本番の中継を指す Docker のコンテキスト `prod` を用意しておく」から組み立てた | 承認済 |
| 本番環境の公開アプリの上限と既定 | 既存の公開アプリの規則（1 つあたりの上限は既定 5、名前とポートの規則、登録した直後に開ける人は持ち主だけ）を、本番環境にも当てはめる | 最小案。回答「いまの公開アプリと同じ仕組みで、本番環境に別に登録する」から推測 | 承認済 |
| 本番環境の NAS のマウントの規則 | 既存の規則（アプリ用フォルダの中だけ、`/mnt/nas/` の下だけ、5 件まで、接続できないときは書き込みできない空のフォルダと警告）を、本番環境にも当てはめる | 最小案。回答「NAS のマウントは本番環境でも使える（開発兼検証環境と同じ依頼の仕方）」から推測 | 承認済 |
| NAS のマウントの依頼の知らせ | 画面とコマンドで本番環境の NAS のマウントを頼むときは、先に「本番環境を作り直します。本番のアプリが止まります」と出す。画面から環境の NAS のマウントを頼むときは「環境を作り直します。会話が中断します」と出す | 最小案。既存のコマンドの知らせに合わせた | 承認済 |
| 本番環境で入れ子の Docker を起動できないとき | 既存の環境と同じく、本番環境は稼働中にし、本番環境の詳細画面に「Docker を起動できませんでした」と表示する。アプリは動かないので、監視が止まったと知らせる | 最小案。既存の「入れ子の Docker を起動できないとき」と同じ扱い | 承認済 |
| 持ち主を変えるときの、停止中の環境 | 停止中なら作り直さず、次に再開するときに新しい持ち主の接続設定で起動する。作業フォルダの `.env` から `APPLAB_` で始まる変数を消すのは、停止中でも持ち主を変えたときに行う | 最小案 | 承認済 |
| 持ち主を変えるときの本番環境 | 本番環境は作り直さない。本番の `.env`、本番のデータ、中継の記録はそのまま残る | 最小案。本番環境は AI と Git の接続設定を使わないため | 承認済 |
| 持ち主を変える画面 | 利用者の管理画面で利用者を選ぶと、その人の環境の一覧が出る。環境ごとに、新しい持ち主のユーザー名を入力して変える | 最小案。既存の「開ける人の指定の仕方」（ユーザー名を入力する）に合わせた | 承認済 |
| 持ち主を変えたときのメール | 新しい持ち主にだけ、件名「持ち主になりました」のメールを送る。元の持ち主には送らない | 回答「新しい持ち主にメールで知らせる」のとおり。元の持ち主に送らないのは最小案 | 承認済 |
| 中継の記録を消す時機 | 基盤の監視の処理が、90 日を過ぎた記録を 1 日 1 回消す | 最小案 | 承認済 |
| リリースした版の記録 | 本番環境ごとに、今の版と前の版のコミットとリリースした日時だけを残す | 最小案。前の版は 1 つだけに決めたため | 承認済 |
| メールサーバーの接続情報の置き場所 | メールサーバーのホスト名、ポート、送信専用のアカウント、送信元のアドレスは、基盤のサーバーの `.env` に書く。環境と本番環境の中からは読めない | 既存の決め事「接続先と認証情報は `.env` だけに書く」に合わせた | 承認済 |
| 本番環境の上限の置き場所 | 本番環境の上限の既定値（メモリ 2GB、CPU 1 個）と最大値（メモリ 4GB、CPU 2 個）は、設定ファイルに書く | 既存の「環境の資源の上限」を設定ファイルで決めるのと同じ扱い | 承認済 |
| 中継の記録に残す操作 | 中継が通した操作に加えて、断った操作も記録する | 最小案。許さない操作を AI が試したことも、持ち主が確かめられるようにするため | 承認済 |
| 本番環境を消したときの記録 | 本番環境を削除すると、リリースした版、本番の `.env` の項目、中継の記録も消す | 最小案。既存の「環境の削除」で関連するデータを一体で消すのと同じ扱い | 承認済 |
| 本番環境の件数の見込み | 1 年後の想定は本番環境 300 件未満（環境と同じ） | 最小案。本番環境は環境 1 つにつき 1 つまでのため | 承認済 |
| 公開用のポートの範囲 | 公開アプリに割り当てるサーバーのポート番号の範囲を設定ファイルで決める。既定は 20000〜20999。空きが無ければ「公開用のポートに空きがありません」と表示して登録を止める | ユーザーの選択（理由は特に無い）。既存の行の既定 20000〜20099 を変えた | 承認済 |
| ログと監視 | 一般的な動作ログとエラーログだけを出す。監査ログは設けない。監視は本番環境のアプリだけを対象にする（`RQ-FT-MONITOR-PRODUCTION-APPS`）。基盤そのものの監視は設けない | 回答で本番環境の監視を足したため、既存の行の「監視、アラートは設けない」を直した | 承認済 |

## 設計と実装で決めたこと（ご確認いただいていない点）

**設計で決めたこと**

- 本番環境の再開に失敗したときは「起動しませんでした」にする。「エラー」にすると削除しかできず、本番のデータを消すことになるため。
- 基盤の再起動で操作が途中で切れたときの扱いを決めた。
- 設定を 3 つ足した（本番環境のネットワークの範囲、メールサーバーの証明書のファイル、証明書を確かめるかどうか）。
- 管理用のコマンド `send-test-mail` を足した。
- 中継で許す操作に、`docker stats` が使う取得と、ディスクの使用量の取得を足した。

**実装で設計と違えたこと（7 件）**

実装後レビューで、すべて設計書に反映しました。

1. 本番環境のイメージに `docker-buildx-plugin` を足した。
2. 中継の記録の「実行したコマンド」に、空の値を許した。
3. リリースの中身を展開する前に、絶対パスを断るようにした。
4. E2E の設定の値を変えた。
5. E2E のテスト用のアプリは、止めたら止まったままにした。
6. 無効化の確認は、本番環境を持つ利用者のときだけ出す。
7. テストのために、部品を差し替える口を足した。

**実装後レビューのエージェントが自分の判断で直したこと（2 件）**

- **要件の文言 1 か所:** 中継の記録の「実行したコマンド」の長さを、「1〜4000 文字」から「0〜4000 文字」に変えた。上の 2 に合わせたもので、ご確認いただいた要件の文言を変えたのはここだけです（確認事項の 2）。
- **設計書の確かめ方 1 か所:** 「移行は無い」の確かめ方を書き直した。今回、基盤自身の DB の形を移し替える処理が入ったので、「ほかのシステムからの移行は無い」の意味だと明確にした。

## 残っていること

- **プルリクエストのレビューとマージ:** https://github.com/notfolder/ai-applab/pull/4
- **本番のサーバーで手で確かめる 6 件:**
  - 5 人が同時に使えること
  - HTTPS で開けること
  - 社内ネットワーク側のアドレスだけで公開していること
  - Linux のサーバーでも E2E が通ること
  - 社内のメールサーバーにテストのメールが届くこと（`send-test-mail`）
  - 本番環境の保存領域をバックアップの対象に入れたこと
- **開発用の基盤:** 新しいコードで作り直されています。作り直す前の DB は、基盤のコンテナの中の `/data/applab-backup-20261130.db` に写してあります。
- **全体の指示（`~/.claude/CLAUDE.md`）の画面イメージの例外の行:** 直しましたが、まだコミットしていません。ホームのセッションでコミットと push をしてください。
- **isdd の検査の道具に画面イメージの検査を足すこと:** 別途直すとうかがったので、私は手を付けていません。

上の残りの作業のうち、プロジェクトの中のものは `.history/BACKLOG.md` に書きました。完了したこの変更は `.history/BACKLOG-archive.md` に移しました。見積もりと実績の差は、`~/.claude/estimate-log.md` に 1 行足しました。見積もりの約 7.2 時間に対して、実績は約 10.2 時間でした。E2E の全件の実行が、1 回 103〜116 分と見込みより長くかかったためです。

## 確認事項

**1. real モードで落ちる `test_environment_creation_with_set` をどうするか**

この Mac の中の Git サーバーにあるテスト用のセット（`applab-test-set.git`）が、CLAUDE.md を `workspace/` の下に置いています。2026-11-29 に、基盤はセットの `workspace/` を読まないことにしたので、決まりに合わないテスト用のデータが残っている状態です。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | テスト用のセットの CLAUDE.md を、`claude/` の下に移す。テストの前提を作る手順も、同じ置き方に直す | real モードの全件が通るようになる。直すのは、テスト用のデータと、それを作る手順だけ。基盤のコードは変えない |
| B | 直さず、バックログに残す | real モードの全件で、この 1 本が落ち続ける |
| C | その他（自由に書く） | — |

推奨: A。基盤の決まりは正しく、合っていないのはテスト用のデータのほうだからです。

**2. 要件の文言の変更（中継の記録の「実行したコマンド」の長さ）を認めるか**

ご確認いただいたあとに、実装後レビューのエージェントが、正本の要件の文言を 1 か所変えました。

| 案 | 内容 | 影響 |
|---|---|---|
| A（推奨） | 認める（0〜4000 文字。実行するコマンドが書かれていない要求は、空で記録する） | 今のコードと文書のままでよい |
| B | 認めない（1〜4000 文字に戻す） | コマンドが書かれていない `docker exec` の要求を、記録しないか、断るように直すことになる。直すなら isdd-spec の変更フローから始める |
| C | その他（自由に書く） | — |

推奨: A。`docker exec` の要求に実行するコマンドが無いことは、普通の使い方では起きません。それでも記録が残る方が、持ち主が後から確かめられるからです。

推奨以外を選ぶときは、理由を一言添えてください。

## 108. ユーザー（2026-11-30 21:58）

１A
２A

## 109. Claude

> 🔧 `Bash` Find where the test set repository is built

> 🔧 `Bash` Find references to the test set repo

> 🔧 `Bash` Read test set repository entrypoint

> 🔧 `Bash` Add claude/CLAUDE.md to the test set builder

Now updating the existing test set repository inside the running container (its volume keeps the old contents, so the entrypoint change alone won't apply):

> 🔧 `Bash` Add claude/CLAUDE.md to the live test set repo

> 🔧 `Bash` Run the fixed real-mode E2E test alone

Meanwhile, starting the session handover.

> 🔧 `Skill`
