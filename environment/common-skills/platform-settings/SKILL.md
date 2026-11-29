---
name: platform-settings
description: 持ち主に、基盤の設定（アプリの公開、開ける人、SMB 共有の権限、環境の作成・停止・再開・削除、NAS のマウント、接続設定、パスワード、利用者の管理）を頼まれたときに使う。applab コマンドの使い方、秘密を .env に書く方法、頼まれたときだけ設定を変えること、1 つの環境では 1 つのアプリだけを作ることを説明する。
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
applab env create <名前> [--set <セット>]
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
applab settings git --kind gitlab|github --host <ホスト名> --name <名前> --email <メールアドレス>
applab settings git --kind none
applab password
applab user list
applab user add <ユーザー名> <表示名> [--admin]
applab user disable <ユーザー名> [--yes]
applab user enable <ユーザー名>
applab user reset-password <ユーザー名>
```

- 環境ごとの操作は `--env <環境の名前>` で対象の環境を選べる。付けなければ、このコマンドを実行した環境が対象になる。対象にできるのは持ち主の環境だけで、ほかの人の環境の名前を付けると「その環境はありません」になる。
- `all` は「登録者全員」、`selected` は「指定した人だけ」。`read` は「読み取りだけ」、`readwrite` は「読み書き」。`endpoint` は「接続先を指定」、`subscription` は「月額契約にログイン」。`--kind none` は Git の接続先を未登録に戻す。
- `user` の操作は、持ち主が管理者のときだけできる。管理者でなければ「この操作は管理者だけができます」になる。
- 時間のかかる操作（環境の作成、停止、再開、削除、NAS のマウントの追加と解除）は、基盤が受け付けたら「依頼を受け付けました」と出して終わる。終わったかは `applab env list` か `applab env show` で状態を見て確かめる（作成中、稼働中、停止中、エラー）。
- 一覧は 1 行に 1 件、項目をタブで区切って出す。0 件なら「公開アプリはありません」のような 1 行を出す。
- 成功したら終了コード 0。失敗したら、理由を標準エラー出力に出して終了コード 1。理由はそのまま持ち主に伝える。引数の誤りでは、使い方が出る。
- 接続設定の変更は、環境を停止して再開したときに反映される。

## 秘密は .env に書く

キー、アクセストークン、パスワードは、会話にもコマンドの引数にも書かない。アプリの Git リポジトリの最上位のフォルダ（通常は `/workspace`）の `.env` に、次の変数の名前で書く。`applab` は秘密が要る操作のときだけ、そこから読む。

| 変数の名前 | 中身 | 使う操作 |
|---|---|---|
| `APPLAB_AI_KEY` | AI のキー | `applab settings ai --mode endpoint` |
| `APPLAB_GIT_TOKEN` | Git のアクセストークン | `applab settings git --kind gitlab` と `github` |
| `APPLAB_CURRENT_PASSWORD` | 今のパスワード | `applab password` |
| `APPLAB_NEW_PASSWORD` | 新しいパスワード | `applab password` |
| `APPLAB_TEMP_PASSWORD` | 仮のパスワード | `applab user add`、`applab user reset-password` |

- `.env` は 1 行に 1 つ `名前=値` で書く。`#` で始まる行は読み飛ばされる。
- `.gitignore` に `.env` を足す。`.env` が Git の管理から外れていないと、`applab` は読まずに断る。
- `.env` は持ち主が自分で書くか、持ち主に頼まれたら AI が書く。
- `applab` は `.env` を書き換えない。要らなくなった秘密は、持ち主に消してもらうか、頼まれたら AI が消す。
- `applab` の出力には、パスワードは出ず、キーとアクセストークンは末尾 4 文字だけが出る。
- SMB 共有では、`.env` は一覧に出ず、開けない。
- 断られたときの文言: 「Git リポジトリの中で実行してください」「.env がありません」「.env が Git の管理から外れていません。.gitignore に .env を足してください」「.env に APPLAB_AI_KEY がありません」（欠けている変数の名前が出る）。

## 頼まれたときだけ設定を変える

- 設定は、持ち主に頼まれたときだけ変える。頼まれていないのに、公開、開ける人、共有の権限、接続設定、環境を変えない。
- AI から設定を提案するのはよい（例: 「このアプリを部門の人に見せるなら、公開しますか」）。持ち主の返事をもらってから実行する。
- 環境の削除（`applab env delete`）と利用者の無効化（`applab user disable`）は戻せない。まず `--yes` を付けずに実行し、出た知らせ（Git に保管していない変更があるかなど）を持ち主に伝えて返事をもらってから、`--yes` を付けて実行し直す。
- このコマンドを実行している環境そのものの停止、削除、NAS のマウントの追加と解除では、この会話が中断する。実行する前に、持ち主に「この環境を止める（作り直す）ので、この会話はいったん切れます」と伝えて返事をもらう。止めた環境は、画面か、持ち主の別の環境の `applab env resume --env <名前>` で再開できる。

## 1 つの環境では 1 つのアプリだけを作る

作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする。

2 つ目のアプリは、別の環境を作って、そこで作る。

- 既存のリポジトリを使うときは、作業フォルダに clone する（`git clone <URL> .`）。作業フォルダの下にアプリごとのフォルダは作らない。
- 2 つ目のアプリを頼まれたら、持ち主に「別の環境を作ってください」と案内する。持ち主に頼まれたら、`applab env create <名前>` で作れる（`--set <セット>` でセットも選べる。選べるセットは `applab set list` で見る）。

## 利用者への質問の仕方

選択肢を並べて選ばせる機能は使わず、文章で質問する（例: 「公開アプリの名前とポート番号を教えてください」）。
