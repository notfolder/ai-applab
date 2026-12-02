---
name: platform-settings
description: 持ち主に、基盤の設定（アプリの公開、開ける人、SMB 共有の権限、環境の作成・停止・再開・削除、NAS のマウント、本番環境の操作、接続設定、パスワード、利用者の管理、持ち主の変更）を頼まれたときに使う。持ち主が .env を見たい・直したいと言ったときと、秘密（トークン、パスワード、キー）を扱うときにも使う。applab コマンドの使い方、秘密を .env に書く方法、頼まれたときだけ設定を変えること、1 つの環境では 1 つのアプリだけを作ることを説明する。
---
# 基盤の設定を頼まれたとき

この環境の持ち主が基盤の画面でできる操作は、この環境の中の `applab` コマンドでも、持ち主の立場で基盤に頼める。入力の検査、上限、エラーの文言は画面と同じになる。

## コマンドの使い方

```
applab app list [--env <環境>]
applab app add <名前> <ポート番号> [--env <環境>]
applab app remove <名前> [--env <環境>]
applab viewer list <公開アプリ> [--env <環境>]
applab viewer add <公開アプリ> <ユーザー名> [--env <環境>]
applab viewer remove <公開アプリ> <ユーザー名> [--env <環境>]
applab viewer scope <公開アプリ> all|selected [--env <環境>]
applab share show [--env <環境>]
applab share set <ユーザー名> read|readwrite [--env <環境>]
applab share remove <ユーザー名> [--env <環境>]
applab env list
applab env show [--env <環境>]
applab env create <名前> [--set <セット>]... [--repository <URL>]
applab env stop [--env <環境>]
applab env resume --env <環境>
applab env delete [--env <環境>] [--yes]
applab nas list [--env <環境>]
applab nas add <NAS 側のフォルダ> <マウント先> [--read-only] [--env <環境>]
applab nas remove <マウント先> [--env <環境>]
applab set list
applab settings show
applab settings ai --mode endpoint --url <URL> [--model <モデル名>]
applab settings ai --mode subscription
applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス> [--clear-token]
applab settings git --kind github --name <名前> --email <メールアドレス> [--clear-token]
applab settings git --kind none
applab password
applab user list
applab user add <ユーザー名> <表示名> [--admin]
applab user disable <ユーザー名> [--yes]
applab user enable <ユーザー名>
applab user reset-password <ユーザー名>
applab user transfer <今の持ち主のユーザー名> <環境の名前> <新しい持ち主のユーザー名>
applab prod create [--env <環境>]
applab prod show [--env <環境>]
applab prod release [--commit <コミット>] [--env <環境>]
applab prod rollback [--yes] [--env <環境>]
applab prod restart [<サービスの名前>] [--env <環境>]
applab prod stop [--env <環境>]
applab prod resume [--env <環境>]
applab prod delete [--yes] [--env <環境>]
applab prod env list [--env <環境>]
applab prod env set <項目の名前> <値> [--env <環境>]
applab prod env secret <項目の名前> [--env <環境>]
applab prod env unset <項目の名前> [--env <環境>]
applab prod limit [--memory <GB>] [--cpus <個数>] [--env <環境>]
applab prod wait <分> [--env <環境>]
applab prod audit [--env <環境>]
```

- `applab app`、`applab viewer`、`applab nas` の操作に `--prod` を付けると、対象の環境の本番環境の公開アプリ、開ける人、NAS のマウントを指す（例: `applab app add web 8000 --prod`）。本番環境が無ければ「本番環境はありません」になる。
- `applab prod` の操作は、`--env` を付けなければ、このコマンドを実行した環境の本番環境が対象になる。時間のかかる操作（作成、リリース、前の版に戻す、再起動、停止、再開、削除、本番の .env と上限の変更）は「依頼を受け付けました」と出して終わるので、`applab prod show` で状態と最後の結果を確かめる。本番環境の運用は、本番環境の運用のスキル（production-operations）を参照する。
- `applab user transfer` は環境の持ち主を変える。持ち主が管理者のときだけできる。
- 環境の作成の例: `applab env create <名前> --set <セットの名前> --set <セットの名前> --repository <URL>`。`--set` は繰り返して、セットをいくつでも選べる。付けなければセットを入れない。選べるセットは `applab set list` で見る（名前、説明、グループがタブで区切って出る）。同じグループのセットは 1 つの環境に 1 つだけ選べる（2 つ以上選ぶと「isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）」のように断られる）。
- `applab env create <名前> --repository <URL>` で、既存のリポジトリを作業フォルダへ clone した環境を作れる。clone に失敗すると環境はエラーになり、`applab env show` の「エラー」の行に理由が出る。セットを取得できない、セットの中身の形が正しくない、選んだセットどうしや共通のスキルと同じ名前のスキルがある、のどれかでも環境はエラーになり、同じ行に理由が出る。
- `applab prod show` には、リモートの既定のブランチ（リリースできるコミットのあるブランチ）の名前が出る。
- Git の接続先の変更は、GitLab なら `applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス>`、GitHub なら `applab settings git --kind github --name <名前> --email <メールアドレス>`。GitHub ではホスト名を付けない（ホスト名は github.com に決まる。付けると「GitHub ではホスト名を指定しません」で断られる）。`applab settings git --kind none` で Git の接続先を未登録に戻す。
- アクセストークンは任意。`.env` に `APPLAB_GIT_TOKEN` が無ければ、登録済みのトークンを残す（登録済みのトークンが無ければ、トークンなしで登録する）。`--clear-token` を付けると、登録済みのアクセストークンを消す（`.env` の `APPLAB_GIT_TOKEN` と一緒には使えない）。
- アクセストークンが無いと、非公開のリポジトリの読み書きと、gh / glab でのリポジトリやプルリクエストの作成ができない。

- 環境ごとの操作は `--env <環境の名前>` で対象の環境を選べる。付けなければ、このコマンドを実行した環境が対象になる。対象にできるのは持ち主の環境だけで、ほかの人の環境の名前を付けると「その環境はありません」になる。
- `all` は「登録者全員」、`selected` は「指定した人だけ」。`read` は「読み取りだけ」、`readwrite` は「読み書き」。`endpoint` は「接続先を指定」、`subscription` は「月額契約にログイン」。`--kind none` は Git の接続先を未登録に戻す。
- `user` の操作は、持ち主が管理者のときだけできる。管理者でなければ「この操作は管理者だけができます」になる。
- 時間のかかる操作（環境の作成、停止、再開、削除、NAS のマウントの追加と解除）は、基盤が受け付けたら「依頼を受け付けました」と出して終わる。終わったかは `applab env list` か `applab env show` で状態を見て確かめる（作成中、稼働中、停止中、エラー）。
- 一覧は 1 行に 1 件、項目をタブで区切って出す。0 件なら「公開アプリはありません」のような 1 行を出す。
- 成功したら終了コード 0。失敗したら、理由を標準エラー出力に出して終了コード 1。理由はそのまま持ち主に伝える。引数の誤りでは、使い方が出る。
- 接続設定の変更は、環境を停止して再開したときに反映される。

## 秘密は .env に書く

キー、アクセストークン、パスワードは、会話にもコマンドの引数にも書かない。作業フォルダの直下（/workspace/<環境の名前>/.env）に、次の変数の名前で書く。worktree の中で実行しても、作業フォルダの直下の .env を読む。`applab` は秘密が要る操作のときだけ、そこから読む。

| 変数の名前 | 中身 | 使う操作 |
|---|---|---|
| `APPLAB_AI_KEY` | AI のキー | `applab settings ai --mode endpoint` |
| `APPLAB_GIT_TOKEN` | Git のアクセストークン | `applab settings git --kind gitlab` と `github`（任意。.env に無ければ、登録済みのトークンを残す） |
| `APPLAB_CURRENT_PASSWORD` | 今のパスワード | `applab password` |
| `APPLAB_NEW_PASSWORD` | 新しいパスワード | `applab password` |
| `APPLAB_TEMP_PASSWORD` | 仮のパスワード | `applab user add`、`applab user reset-password` |

- `.env` は 1 行に 1 つ `名前=値` で書く。`#` で始まる行は読み飛ばされる。
- `.gitignore` に `.env` を足す。`.env` が Git の管理から外れていないと、`applab` は読まずに断る。
- `.env` は持ち主が自分で書くか、持ち主に頼まれたら AI が書く。
- `applab` は `.env` を書き換えない。要らなくなった秘密は、持ち主に消してもらうか、頼まれたら AI が消す。
- `applab` の出力には、パスワードは出ず、キーとアクセストークンは末尾 4 文字だけが出る。
- SMB 共有では、`.env` は一覧に出ず、開けない。
- 環境の画面（claudecodeui）のファイルの一覧にも `.env` は出ない（`.gitignore` に入っているため）。持ち主は、会話に出したリンクから開いて書く。次の 3 つの場面では、`.env` の Markdown のリンクを会話に出す。
  1. `.env` を作ったとき
  2. 持ち主に `.env` を直してもらうとき（キーやパスワードを書いてもらうときなど）
  3. 持ち主が `.env` を見たい、直したいと言ったとき
- リンクの形は `[.env](/workspace/<環境の名前>/.env)`。`<環境の名前>` は環境変数 `APPLAB_APP_DIR` の最後の部分。パスを ``` で囲まず、そのまま Markdown のリンクとして書く。
- `.env` が無ければ、先に空の `.env` を作り、作業フォルダの `.gitignore` に `.env` の行があることを確かめ（無ければ足し）、それからリンクを出す。`.env` は `.gitignore` に入れたままにする。
- 秘密のなかには、`.env` ではなく基盤の画面で登録するものもある。AI のキーと Git のアクセストークンは個人設定画面、本番環境の秘密は本番環境の詳細画面、パスワードは個人設定画面か利用者の管理画面で登録できることも、あわせて案内する。
- 断られたときの文言: 「Git リポジトリの中で実行してください」「.env がありません」「.env が Git の管理から外れていません。.gitignore に .env を足してください」「.env に APPLAB_AI_KEY がありません」（欠けている変数の名前が出る）。

## 頼まれたときだけ設定を変える

- 設定は、持ち主に頼まれたときだけ変える。頼まれていないのに、公開、開ける人、共有の権限、接続設定、環境を変えない。
- AI から設定を提案するのはよい（例: 「このアプリを部門の人に見せるなら、公開しますか」）。持ち主の返事をもらってから実行する。
- 環境の削除（`applab env delete`）と利用者の無効化（`applab user disable`）は戻せない。まず `--yes` を付けずに実行し、出た知らせ（Git に保管していない変更があるかなど）を持ち主に伝えて返事をもらってから、`--yes` を付けて実行し直す。
- 本番環境の削除（`applab prod delete`）と前の版に戻す（`applab prod rollback`）も、まず `--yes` を付けずに実行し、出た知らせ（削除は「本番のデータも消えます」、前の版に戻すは「データは戻りません」）を持ち主に伝えて返事をもらってから、`--yes` を付けて実行し直す。
- 本番環境の NAS のマウントの追加と解除（`applab nas add --prod`、`applab nas remove --prod`）では本番環境が作り直され、本番のアプリが止まる。実行する前に、持ち主に「本番のアプリがいったん止まります」と伝えて返事をもらう。
- このコマンドを実行している環境そのものの停止、削除、NAS のマウントの追加と解除では、この会話が中断する。実行する前に、持ち主に「この環境を止める（作り直す）ので、この会話はいったん切れます」と伝えて返事をもらう。止めた環境は、画面か、持ち主の別の環境の `applab env resume --env <名前>` で再開できる。

## 1 つの環境では 1 つのアプリだけを作る

作業フォルダ（/workspace/<環境の名前>）そのものを、アプリの Git リポジトリにする。

2 つ目のアプリは、別の環境を作って、そこで作る。

- 作業フォルダの場所は、環境変数 `APPLAB_APP_DIR` に入っている。
- `/workspace` の直下には書き込めない（ファイルもフォルダも作れない）。書き込めるのは、作業フォルダと worktree のフォルダ（/workspace/<環境の名前>-worktrees）だけ。
- 既存のリポジトリを使うときは、環境の作成でリポジトリの URL を指定するか（`applab env create <名前> --repository <URL>`）、空の作業フォルダで clone する（`git clone <URL> .`）。作業フォルダの下にアプリごとのフォルダは作らない。
- 2 つ目のアプリを頼まれたら、持ち主に「別の環境を作ってください」と案内する。持ち主に頼まれたら、`applab env create <名前>` で作れる（`--set <セット>` を繰り返してセットをいくつでも選べる。選べるセットとグループは `applab set list` で見る。同じグループのセットは 1 つだけ選べる）。
