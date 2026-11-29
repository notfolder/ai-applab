# 変更設計書: AI に基盤の設定を頼めるようにする

作成日: 2026-11-29
対象の変更要件定義書: `.history/20261129-platform-settings-command/change_requirements.md`
既存設計書: `docs/detail_design.md`
設計の判断: `.history/20261129-platform-settings-command/design_decisions.md`（承認が要る判断は無く、既存設計の技術を引き継ぐ）

この変更では、環境の中で使うコマンド `applab` を足し、今の `nas-mount` を無くす。`applab` は、環境ごとの合言葉で基盤の「環境の中のコマンド専用の API」を呼び、基盤は合言葉から環境の持ち主を割り出して、画面の API と同じ業務の処理を持ち主の立場で実行する。あわせて、セットの `workspace/` を読まなくし、環境の画面（claudecodeui）の言語を、環境を作った人のブラウザの言語で始め、SMB 共有で `.env` を見えなくする。claudecodeui には手を加えず、公開されている API（利用者の設定の読み書き）だけを使う。

設計要素の区分は、[追加]（この変更で足す）、[削除]（この変更で無くす。中身が変わる要素は、旧い要素を [削除]、新しい要素を [追加] にする）、変更なし（既存。変更要件の要件を受けるので対応表に載せる）の 3 つで書く。ファイルの役割が変わらず、そのファイルで実現する設計 ID だけが増える `DS-MD-*` は、同じ ID のまま旧い行を [削除]、新しい行を [追加] にする。

## 1. 言語・フレームワーク・アーキテクチャの選定

変更なし。既存設計 `docs/detail_design.md` セクション 1 を参照。`applab` コマンドは、今の `nas-mount` と同じく Python 3 の標準ライブラリだけで書く（`design_decisions.md` の技術選定）。

## 2. システム構成

### 2-1. コンポーネント一覧

| 区分 | コンポーネント | 実体 | 役割 |
|---|---|---|---|
| [削除] | 環境 | 利用者ごとのコンテナ（claudecodeui、Claude Code、Git の道具、入れ子の Docker、`nas-mount` コマンド） | AI 開発環境 |
| [追加] | 環境 | 利用者ごとのコンテナ（claudecodeui、Claude Code、Git の道具、入れ子の Docker、`applab` コマンド） | AI 開発環境。1 つの環境で 1 つのアプリを作る。作業フォルダ（`/workspace`）そのものがアプリの Git リポジトリになる |

ほかのコンポーネントは変更なし。既存設計 `docs/detail_design.md` 2-1 を参照。

### 2-2. システム全体構成図

変更なし。既存設計 `docs/detail_design.md` 2-2 を参照（環境から基盤への通信の経路は今の `nas-mount` と同じ）。

### 2-3. コンポーネント間のインターフェースとデータフロー

| 区分 | 送り元 | 送り先 | 手段 | 内容 |
|---|---|---|---|---|
| [削除] | 環境の中の `nas-mount` | 基盤 | HTTP（環境専用のネットワークの中） | NAS のマウントの追加、解除、一覧の依頼 |
| [追加] | 環境の中の `applab` | 基盤 | HTTP（環境専用のネットワークの中） | 持ち主が画面でできる操作の依頼（公開アプリ、開ける人、SMB 共有の権限、環境、セットの一覧、NAS のマウント、接続設定、パスワード、利用者の管理）。秘密は依頼の本文で送る |
| [追加] | 基盤 | 環境の中の claudecodeui | HTTP | 利用者の設定（画面の言語）の読み取りと書き込み |

ほかのインターフェースは変更なし。既存設計 `docs/detail_design.md` 2-3 を参照。

### 2-4. ネットワーク構成図

変更なし。既存設計 `docs/detail_design.md` 2-4 を参照。環境の中のコマンド専用の API（パス `/internal`）は、今と同じく、基盤の画面用のポートでは Caddy が 404 を返し、利用者のブラウザからは届かない。

## 3. データ設計

### 3-1. データモデル

DB のテーブルは変えない（業務エンティティもデータ項目も増えない）。環境の画面の言語は DB に持たず、環境の作成の受け付けから環境の用意の実行へ、処理の引数で渡す（基盤が作成の途中で起動し直すと、作成中の環境はエラーになり、言語を覚えておく必要が無いため）。

| 区分 | DS-ID | データモデル | 内容 |
|---|---|---|---|
| [削除] | `DS-SC-SKILL-SET-REPOSITORY-LAYOUT` | セットのリポジトリの中のファイルの置き方 | 基盤が読む 3 つの場所（`claude/`、`workspace/`、`first-prompt.md`）。削除理由: `workspace/` を読まなくなるため |
| [追加] | `DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT` | セットのリポジトリの中のファイルの置き方（作業フォルダには置かない） | 基盤が読む 2 つの場所（下の表） |
| [追加] | `DS-SC-DOTENV-SECRETS` | 秘密を書く `.env` | `applab` が秘密を読むファイルの場所、形式、変数の名前（下の表） |

**セットのリポジトリの中のファイルの置き方**（[追加]）

| リポジトリの中の場所 | 配置先 | 無いとき |
|---|---|---|
| `claude/` の中身 | 環境の `/home/node/.claude/` | 飛ばす |
| `first-prompt.md` | 配置しない。中身を最初の指示文として使う | 最初の会話を始めない |

リポジトリにほかのファイルやフォルダ（`workspace/` を含む）があっても読まない。環境を作った直後の作業フォルダは空になる（既存のリポジトリを作業フォルダに clone できるようにするため）。

**秘密を書く `.env`**（[追加]）

| 項目 | 内容 |
|---|---|
| 場所 | `applab` を実行したフォルダが入っている Git リポジトリの最上位のフォルダの `.env`。作業フォルダそのものをアプリの Git リポジトリにするので、通常は `/workspace/.env` |
| 形式 | 1 行に 1 つ、`名前=値`。空の行と `#` で始まる行は読み飛ばす。名前と値の前後の空白は取り除く。値の全体が `"` か `'` で囲まれていれば、囲みを取り除く。最初の `=` より後ろをすべて値とする |
| 変数の名前 | `APPLAB_AI_KEY`（AI のキー）、`APPLAB_GIT_TOKEN`（Git のアクセストークン）、`APPLAB_CURRENT_PASSWORD`（今のパスワード）、`APPLAB_NEW_PASSWORD`（新しいパスワード）、`APPLAB_TEMP_PASSWORD`（仮のパスワード） |
| 書き換え | `applab` は `.env` を書き換えない。秘密は持ち主が消すまで残る |
| 見え方 | SMB 共有では、どのフォルダの `.env` も一覧に出ず、開けない（第 9 章の SMB サーバーのイメージ）。環境の中の claudecodeui、AI、アプリからは読み書きできる |

エンティティごとの操作の経路（全エンティティ）:

| エンティティ | 画面からの操作（既存の API） | コマンドからの操作（環境の中のコマンド専用の API） | 業務の処理 |
|---|---|---|---|
| 利用者 | 利用者の管理 API、認証 API（パスワードの変更） | 一覧、登録、無効化、有効化、パスワードの再設定（持ち主が管理者のときだけ）、自分のパスワードの変更 | UserService |
| 接続設定 | 接続設定 API | 表示、AI の接続方式の変更、Git の接続先の変更 | ConnectionSettingsService |
| 環境 | 環境 API | 一覧、詳細、作成、停止、再開、削除の前の確認、削除 | EnvironmentService |
| 公開アプリ | 公開アプリ API | 一覧、登録、取り下げ、開ける人の範囲の切り替え | PublishedAppService |
| 開ける人の指定 | 公開アプリ API | 一覧、追加、削除 | PublishedAppService |
| 共有の権限 | 共有の権限 API | 一覧（接続先を含む）、追加と変更、削除 | ShareService |
| NAS のマウント | 環境 API（詳細の一覧） | 一覧、追加、解除 | NasMountService |
| セット | 環境 API（セットの一覧） | 一覧 | SkillSetService |

### 3-2. トランザクションと排他制御

変更なし。既存設計 `docs/detail_design.md` 3-2 を参照。コマンドからの操作は画面と同じ業務の処理を呼ぶので、トランザクションの範囲と排他制御（環境への操作の重なりの拒否、公開用のポートの割り当てのやり直し）は、画面とコマンドのどちらから来ても同じになる。

### 3-3. 状態遷移

状態の持ち方、状態遷移図、許されない遷移の扱いは変更なし（既存設計 `docs/detail_design.md` 3-3）。コマンドからの停止、再開、削除も同じ遷移になる。遷移を行う処理のうち、次を差し替える。

| 区分 | DS-ID | 遷移を行う処理 | 遷移 |
|---|---|---|---|
| [削除] | `DS-FN-CREATE-ENVIRONMENT` | 環境の作成の受け付け | 無い状態から `creating`。削除理由: 環境の画面の言語を受け取るため |
| [追加] | `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE` | 環境の作成の受け付け（環境の画面の言語を受け取り、環境の用意の実行に渡す） | 無い状態から `creating` |
| [削除] | `DS-FN-RUN-PROVISIONING` | 環境の用意の実行（作成、再開、作り直しに共通） | `creating` から `running`。失敗したら `error`。削除理由: セットを作業フォルダに置かなくなり、初回の作成で環境の画面の言語を書き込むため |
| [追加] | `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE` | 環境の用意の実行（作成、再開、作り直しに共通。初回の作成で環境の画面の言語を書き込む） | `creating` から `running`。失敗したら `error` |
| [削除] | `DS-FN-STOP-ENVIRONMENT` | 環境の停止 | `running` から `stopped`。削除理由: コマンドを実行した環境そのものを止めるとき、応答を返してから止めるため |
| [追加] | `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の停止（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから止める） | `running` から `stopped` |
| [削除] | `DS-FN-DELETE-ENVIRONMENT` | 環境の削除 | `running`・`stopped`・`error` から無くなる。削除理由: 停止と同じ |
| [追加] | `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の削除（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから消す） | `running`・`stopped`・`error` から無くなる |

## 4. アーキテクチャ設計

### 4-1. 外部設計

#### 画面（GUI）

変更なし。既存設計 `docs/detail_design.md` 4-1 の「画面（GUI）」を参照。環境の作成画面からの作成の依頼には、ブラウザが希望する言語（HTTP の `Accept-Language`）がブラウザによって自動で付く。画面のファイルは変えない。

#### コマンド（CUI）

| 区分 | DS-ID | コマンド | 使う人と場所 | 内容 |
|---|---|---|---|---|
| [削除] | `DS-IF-NAS-MOUNT-COMMAND` | `nas-mount add`、`nas-mount remove`、`nas-mount list` | 環境の中の AI と利用者 | NAS のマウントの追加、解除、一覧を基盤に頼む。削除理由: `applab nas` にまとめるため |
| [追加] | `DS-IF-SETTINGS-COMMAND` | `applab <まとまり> <操作> [引数] [オプション]`（下の表） | 環境の中の AI と利用者 | 持ち主が基盤の画面でできる操作を、持ち主の立場で基盤に頼む |

管理用のコマンドは変更なし（既存設計 `docs/detail_design.md` 4-1）。

`applab` の操作の一覧（引数、標準出力の形）。出力の文言は変更要件定義書 3 章の「コマンドの仕様」の表のとおり。

| コマンド | 呼ぶ API（下の「環境の中のコマンド専用の API」） | 標準出力 | `.env` から読む変数 |
|---|---|---|---|
| `applab app list [--env <名前>]` | 公開アプリの一覧 | 1 行に 1 件、名前、環境の中のポート番号、URL、開ける人の範囲（`all` は「登録者全員」、`specified` は「指定した人だけ」）。0 件なら「公開アプリはありません」 | なし |
| `applab app add <名前> <ポート番号> [--env <名前>]` | 公開アプリの登録 | 「公開アプリを登録しました」、タブ、URL を 1 行 | なし |
| `applab app remove <名前> [--env <名前>]` | 公開アプリの取り下げ | 「公開アプリを取り下げました」 | なし |
| `applab viewer list <公開アプリの名前> [--env <名前>]` | 公開アプリの一覧 | 1 行目に開ける人の範囲。2 行目から 1 行に 1 件、ユーザー名（持ち主を含む） | なし |
| `applab viewer add <公開アプリの名前> <ユーザー名> [--env <名前>]` | 開ける人の追加 | 「開ける人に足しました」 | なし |
| `applab viewer remove <公開アプリの名前> <ユーザー名> [--env <名前>]` | 開ける人の削除 | 「開ける人から外しました」 | なし |
| `applab viewer scope <公開アプリの名前> all\|selected [--env <名前>]` | 開ける人の範囲の切り替え（`selected` は `specified` にして送る） | 「開ける人の範囲を変えました」 | なし |
| `applab share show [--env <名前>]` | SMB 共有の表示 | 1 行目に接続先。2 行目から 1 行に 1 件、ユーザー名と権限（`read` は「読み取りだけ」、`write` は「読み書き」） | なし |
| `applab share set <ユーザー名> read\|readwrite [--env <名前>]` | SMB 共有の権限の追加と変更（`readwrite` は `write` にして送る） | 「共有の権限を変えました」 | なし |
| `applab share remove <ユーザー名> [--env <名前>]` | SMB 共有の権限の削除 | 「共有の権限を外しました」 | なし |
| `applab env list` | 環境の一覧 | 1 行に 1 件、名前、セットの名前（無ければ `-`）、状態（作成中、稼働中、停止中、エラー）、公開アプリの数、新しい版があれば「セットに新しい版があります」 | なし |
| `applab env show [--env <名前>]` | 環境の詳細 | 1 行に 1 項目。「状態」「セット」「環境の画面」（URL）、公開アプリごとに「公開アプリ」と名前と URL、「SMB 共有」（接続先）、マウントごとに「NAS のマウント」と NAS 側のフォルダとマウント先と読み書きの別、警告ごとに「警告」と文言。項目名と値はタブで区切る | なし |
| `applab env create <名前> [--set <セットの名前>]` | 環境の作成 | 「依頼を受け付けました」 | なし |
| `applab env stop [--env <名前>]` | 環境の停止 | 対象がコマンドを実行した環境なら、先に「環境を停止します。会話が中断します」。受け付けたら「依頼を受け付けました」 | なし |
| `applab env resume --env <名前>` | 環境の再開 | 「依頼を受け付けました」 | なし |
| `applab env delete [--env <名前>] [--yes]` | `--yes` が無ければ削除の前の確認、あれば環境の削除 | `--yes` が無いときは標準エラー出力に、削除の前の確認の結果に応じた画面と同じ知らせ（`unsaved` は「Git に保管していない変更があります。削除すると戻せません」、`unknown` は「Git に保管していない変更があるかを確認できません」、`clean` は出さない）と「削除すると戻せません。削除するときは --yes を付けて実行し直してください」を出し、終了コード 1。`--yes` があれば、対象がコマンドを実行した環境なら先に「環境を削除します。会話が中断します」、受け付けたら「依頼を受け付けました」 | なし |
| `applab nas list [--env <名前>]` | NAS のマウントの一覧 | 1 行に 1 件、NAS 側のフォルダ、マウント先、「読み取りだけ」か「読み書き」。0 件なら「マウントはありません」 | なし |
| `applab nas add <NAS 側のフォルダ> <マウント先> [--read-only] [--env <名前>]` | NAS のマウントの追加 | 対象がコマンドを実行した環境なら、先に「環境を作り直します。会話が中断します」。受け付けたら「依頼を受け付けました」 | なし |
| `applab nas remove <マウント先> [--env <名前>]` | NAS のマウントの解除 | `applab nas add` と同じ | なし |
| `applab set list` | セットの一覧 | 1 行に 1 件、セットの名前と説明。0 件なら「セットはありません」 | なし |
| `applab settings show` | 接続設定の表示 | 1 行に 1 項目、項目名とタブと値。AI の接続方式（「接続先を指定」「月額契約にログイン」）、AI の接続先の URL、AI のキー（伏せ字と末尾 4 文字）、AI のモデル名、Git の種類（「GitLab」「GitHub」）、Git のホスト名、Git のアクセストークン（伏せ字と末尾 4 文字）、コミットに載せる名前、メールアドレス。登録が無い項目は「未登録」 | なし |
| `applab settings ai --mode endpoint --url <URL> [--model <モデル名>]`、`applab settings ai --mode subscription` | AI の接続方式の変更 | 「接続設定を変えました。環境を停止して再開すると反映されます」 | `endpoint` のとき `APPLAB_AI_KEY` |
| `applab settings git --kind gitlab\|github --host <ホスト名> --name <名前> --email <メールアドレス>`、`applab settings git --kind none` | Git の接続先の変更 | `settings ai` と同じ | `gitlab` と `github` のとき `APPLAB_GIT_TOKEN` |
| `applab password` | 自分のパスワードの変更 | 「パスワードを変えました」 | `APPLAB_CURRENT_PASSWORD`、`APPLAB_NEW_PASSWORD` |
| `applab user list` | 利用者の一覧 | 1 行に 1 件、ユーザー名、表示名、役割（「管理者」「利用者」）、「有効」か「無効」 | なし |
| `applab user add <ユーザー名> <表示名> [--admin]` | 利用者の登録 | 「利用者を登録しました」 | `APPLAB_TEMP_PASSWORD` |
| `applab user disable <ユーザー名> [--yes]` | `--yes` があれば利用者の無効化 | `--yes` が無ければ標準エラー出力に「無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください」を出し、何もせず終了コード 1。あれば「利用者を無効化しました」 | なし |
| `applab user enable <ユーザー名>` | 利用者の有効化 | 「利用者を有効化しました」 | なし |
| `applab user reset-password <ユーザー名>` | 利用者のパスワードの再設定 | 「パスワードを再設定しました」 | `APPLAB_TEMP_PASSWORD` |

「対象がコマンドを実行した環境」は、`--env` を付けないとき、または `--env` の名前が、環境の中のコマンド専用の API で調べた自分の環境の名前と同じときを指す。

#### Web API

| 区分 | DS-ID | API | パスとメソッド | 用途 |
|---|---|---|---|---|
| [削除] | `DS-IF-ENVIRONMENT-API` | 環境 | 既存設計 `docs/detail_design.md` 4-1 と同じ | 削除理由: 作成で、ブラウザが希望する言語を受け取るため |
| [追加] | `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` | 環境 | `GET /api/announcements`、`GET /api/skill-sets`、`GET /api/environments`、`POST /api/environments`、`GET /api/environments/{id}`、`POST /api/environments/{id}/stop`、`POST /api/environments/{id}/resume`、`GET /api/environments/{id}/unsaved-changes`、`DELETE /api/environments/{id}` | 連絡の一覧、セットの一覧と作れる残りの数、環境の一覧・作成（ブラウザが希望する言語を受け取る）・詳細・停止・再開、削除の前の確認、削除 |
| [削除] | `DS-IF-NAS-MOUNT-INTERNAL-API` | NAS のマウントの依頼（環境の中のコマンド専用） | `GET /internal/nas-mounts`、`POST /internal/nas-mounts`、`DELETE /internal/nas-mounts` | 一覧、追加、解除。削除理由: 環境の中のコマンド専用の API にまとめるため |
| [追加] | `DS-IF-SETTINGS-COMMAND-INTERNAL-API` | 環境の中のコマンド専用の API | 下の表 | `applab` からの依頼を、持ち主の立場で受け付ける |

環境の中のコマンド専用の API の一覧（[追加]）。どれも、ヘッダー `X-Applab-Env-Token` に環境の合言葉を付ける。対象の環境を選ぶ操作は、クエリの `env` に環境の名前を付ける（空なら、合言葉の環境が対象）。入出力は JSON。

| パスとメソッド | 用途 | 呼ぶ業務の処理 |
|---|---|---|
| `GET /internal/self` | 合言葉の環境の名前と、持ち主のユーザー名と役割 | SettingsCommandService |
| `GET /internal/skill-sets` | セットの一覧（名前と説明） | SkillSetService |
| `GET /internal/environments` | 持ち主の環境の一覧（環境 API の一覧と同じ項目） | EnvironmentService |
| `POST /internal/environments` | 環境の作成（名前、セットの名前） | EnvironmentService |
| `GET /internal/environment?env=` | 環境の詳細（環境 API の詳細と同じ項目） | EnvironmentService |
| `POST /internal/environment/stop?env=` | 環境の停止 | EnvironmentService |
| `POST /internal/environment/resume?env=` | 環境の再開 | EnvironmentService |
| `GET /internal/environment/unsaved-changes?env=` | 削除の前の確認 | EnvironmentService |
| `DELETE /internal/environment?env=` | 環境の削除 | EnvironmentService |
| `GET /internal/apps?env=` | 公開アプリの一覧（開ける人の範囲と開ける人を含む） | EnvironmentService（詳細の公開アプリ） |
| `POST /internal/apps?env=` | 公開アプリの登録（名前、ポート番号） | PublishedAppService |
| `DELETE /internal/apps/{名前}?env=` | 公開アプリの取り下げ | PublishedAppService |
| `PUT /internal/apps/{名前}/visibility?env=` | 開ける人の範囲の切り替え（`all` か `specified`） | PublishedAppService |
| `POST /internal/apps/{名前}/viewers?env=` | 開ける人の追加（ユーザー名） | PublishedAppService |
| `DELETE /internal/apps/{名前}/viewers/{ユーザー名}?env=` | 開ける人の削除 | PublishedAppService |
| `GET /internal/share?env=` | SMB 共有の接続先と権限の一覧 | EnvironmentService（詳細の SMB 共有） |
| `PUT /internal/share/{ユーザー名}?env=` | 権限の追加と変更（`read` か `write`） | ShareService |
| `DELETE /internal/share/{ユーザー名}?env=` | 権限の削除 | ShareService |
| `GET /internal/nas-mounts?env=`、`POST /internal/nas-mounts?env=`、`DELETE /internal/nas-mounts?env=` | NAS のマウントの一覧、追加、解除（本文とクエリは今の NAS のマウントの依頼 API と同じ） | NasMountService |
| `GET /internal/connection-settings` | 接続設定（キーとトークンは伏せ字） | ConnectionSettingsService |
| `PUT /internal/connection-settings/ai` | AI の接続方式の変更（方式、URL、キー、モデル名） | SettingsCommandService（接続設定の一部の変更） |
| `PUT /internal/connection-settings/git` | Git の接続先の変更（種類、ホスト名、アクセストークン、名前、メールアドレス） | SettingsCommandService（接続設定の一部の変更） |
| `PUT /internal/password` | 自分のパスワードの変更（今のパスワード、新しいパスワード） | UserService |
| `GET /internal/users` | 利用者の一覧 | UserService |
| `POST /internal/users` | 利用者の登録（ユーザー名、表示名、仮のパスワード、管理者かどうか） | UserService |
| `POST /internal/users/{ユーザー名}/disable`、`POST /internal/users/{ユーザー名}/enable`、`POST /internal/users/{ユーザー名}/reset-password` | 利用者の無効化、有効化、パスワードの再設定（仮のパスワード） | UserService |

#### インターフェース仕様

共通のエラーの形は変更なし（`{"code", "message", "field"}`）。

| 区分 | インターフェース | 入力とバリデーション | 出力 | エラー仕様 |
|---|---|---|---|---|
| [削除] | NAS のマウントの依頼 API | 既存設計 `docs/detail_design.md` 4-1 のとおり | 同左 | 同左。削除理由: 環境の中のコマンド専用の API にまとめるため |
| [削除] | `nas-mount` コマンド | 既存設計 `docs/detail_design.md` 4-1 のとおり | 同左 | 同左。削除理由: `applab nas` にまとめるため |
| [追加] | 環境 API（作成） | 既存の入力に加えて、ブラウザが希望する言語（`Accept-Language` ヘッダー）。無くてもよい。環境の画面の言語は 4-2 の「環境の画面の言語の決め方」で決める | 既存と同じ | 既存と同じ（言語の値は誤りとして扱わない） |
| [追加] | 環境の中のコマンド専用の API（共通） | 環境の合言葉（ヘッダー）。合言葉の環境の持ち主が有効な利用者であること。`env` があれば、持ち主の環境の名前であること | 各操作の出力は、対応する画面の API と同じ項目 | 合言葉が違うか、持ち主が無効なら 401「環境の合言葉が違います」。`env` が持ち主の環境に無ければ 404「その環境はありません」。公開アプリの名前が対象の環境に無ければ 400「その公開アプリはありません」。利用者の管理の操作で、持ち主が管理者でなければ 403「この操作は管理者だけができます」。操作の対象のユーザー名が登録されていなければ 404「その利用者は登録されていません」。ほかは、呼んだ業務の処理のエラー（画面の API と同じ種類と文言）をそのまま返す |
| [追加] | 環境の中のコマンド専用の API（AI の接続方式の変更） | 方式（`endpoint` か `subscription`）。`endpoint` のときは URL、キー（必須）、モデル名（空なら Claude Code の既定） | 変更後の接続設定（伏せ字） | 接続設定 API と同じ（URL の形式違い、キーの長さ） |
| [追加] | 環境の中のコマンド専用の API（Git の接続先の変更） | 種類（`gitlab`、`github`、`none`）。`gitlab` と `github` のときは、ホスト名、アクセストークン（必須）、名前、メールアドレス | 変更後の接続設定（伏せ字） | 接続設定 API と同じ（ホスト名、メールアドレスの形式違いなど）。AI の接続方式が未登録なら、接続設定 API と同じ「AI の接続方式を選んでください」 |
| [追加] | 環境の中のコマンド専用の API（環境の停止と削除） | 対象 | 受け付けた環境 | 環境 API と同じ（409「ほかの操作を実行中です」）。対象が合言葉の環境なら、応答を返してから始める（4-2） |
| [追加] | `applab` コマンド（共通） | 引数の数と形が 4-1 の一覧に合わなければ、使い方（操作の一覧）を標準エラー出力に出して終了コード 1。秘密が要る操作は、基盤に依頼する前に 4-2 の「秘密の読み取り」を行う | 4-1 の一覧のとおり。一覧の項目はタブで区切る。パスワードと仮のパスワードはどの出力にも出さない。キーとアクセストークンは基盤が伏せ字にした値だけを出す | 成功は終了コード 0。API がエラーを返したら、その文言を標準エラー出力に出して終了コード 1。基盤に届かなければ（30 秒で打ち切る）「基盤に接続できません」を標準エラー出力に出して終了コード 1。秘密の読み取りのエラーは 4-2 の文言を標準エラー出力に出して終了コード 1 |

業務ルールとバリデーションの対応（[追加] の行。ほかの行は既存設計 `docs/detail_design.md` 4-1 のとおり）:

| 区分 | 業務ルール | 現れる場所 |
|---|---|---|
| [追加] | コマンドの立場と規則 | 環境の中のコマンド専用の API（合言葉から持ち主を割り出し、持ち主の環境だけを名前で選ぶ。中は画面の API と同じ業務の処理） |
| [追加] | 戻せない操作の確認 | `applab` コマンド（`env delete` と `user disable` の `--yes`） |
| [追加] | 秘密の読み取り | `applab` コマンド（4-2 の「秘密の読み取り」） |
| [追加] | 1 つの環境に 1 つのアプリ | 共通のスキルの文書（基盤は検査しない） |

#### 外部システム連携

連携ライブラリの採否は変更なし（claudecodeui は httpx の上の独自の薄い包み。`design_decisions.md` の連携ライブラリの採否で、既存の包みにメソッドを足すことを確認済み）。claudecodeui の操作を次のとおり足す。

| 区分 | DS-ID | 連携先 | 操作 | 対応する相手の操作 | 内容 |
|---|---|---|---|---|---|
| [追加] | `DS-IF-CCUI-GET-USER-PREFERENCES` | claudecodeui | 利用者の設定の取得 | `GET /api/user/preferences` | 画面のトークンを付けて呼び、応答の `preferences` を返す |
| [追加] | `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | claudecodeui | 利用者の設定の一部の書き換え | `PATCH /api/user/preferences` | 画面のトークンを付けて、書き換える項目だけ（`{"userLanguage": 言語}`）を送る。応答の `success` が真でなければ失敗とする |

外部 DB 連携は無い。

### 4-2. 内部設計

#### 環境の用意の実行（作成、再開、作り直しに共通）

[削除] 既存設計 `docs/detail_design.md` 4-2 の流れ図と「セットの取得と配置」の役割。削除理由: セットを作業フォルダに置かなくなり、環境の画面の言語を書き込むため。

[追加] 次の流れにする。

```mermaid
flowchart TD
    S[開始 状態は作成中] --> F{初回の作成か}
    F -->|はい| D1[保存領域にその環境のフォルダを作る]
    D1 --> G{セットを選んだか}
    G -->|はい| G1[セットを取得して利用者の設定フォルダに配置し 版を記録する]
    G1 -->|取得に失敗| ERR[状態をエラーにして理由を記録する]
    G -->|いいえ| N1
    G1 --> N1[環境専用のネットワークを作り Caddy と基盤をつなぐ]
    N1 --> SH[SMB サーバーに共有を足す]
    F -->|いいえ| RM[古いコンテナを消す]
    SH --> CS
    RM --> CS[共通のスキルを配置し 権限の扱いの既定を書く]
    CS --> NP[NAS のマウントごとに保存領域を作り 接続できるかを確かめる]
    NP --> CC[コンテナを作って起動する 接続できない NAS のマウント先は書き込みできない空のフォルダにする]
    CC -->|起動に失敗| ERR
    CC --> W[claudecodeui の起動を待つ 最長 120 秒]
    W -->|時間切れ| ERR
    W --> DC[入れ子の Docker の起動の結果を読む]
    DC --> U{初回の作成か}
    U -->|はい| U1[claudecodeui に利用者を登録し 初回の案内を完了にする]
    U1 --> LG[claudecodeui の利用者の設定に画面の言語を書き込む 失敗しても続ける]
    LG --> FC{最初の指示文があるか}
    FC -->|はい| FC1[API キーを作り 計画だけの扱いで最初の会話を始める 最長 120 秒]
    FC -->|いいえ| OK
    FC1 --> OK
    U -->|いいえ| OK[警告を更新し 状態を稼働中にする]
```

| 区分 | 処理 | 役割 |
|---|---|---|
| [追加] | セットの取得と配置 | 基盤のコンテナの一時フォルダに取得し、リポジトリの中の置き方（3-1）に従って、`claude/` の中身だけを環境の `/home/node/.claude/` へ複製する。所有者を環境の利用者にする。作業フォルダには何も置かない。取得に失敗したら、エラーの理由を「セットを取得できませんでした」にする |
| [追加] | 画面の言語の書き込み | 初回の作成で、claudecodeui に利用者を登録したあと、その画面のトークンで、claudecodeui の利用者の設定の言語を、作成の受け付けで決めた言語に書き換える。失敗したら動作ログに出すだけで、警告は立てず、作成は成功として続ける（環境の画面は英語で始まり、claudecodeui の設定画面で変えられる）。再開と作り直しでは書き込まない（持ち主が claudecodeui で変えた言語を残すため） |

ほかの処理の役割は変更なし（既存設計 `docs/detail_design.md` 4-2）。

#### 環境の画面の言語の決め方（[追加]）

claudecodeui が持つ言語は `en`、`fr`、`es`、`ko`、`zh-CN`、`zh-TW`、`ja`、`ru`、`de`、`tr`、`it`、`id`、`cs`、`he`、`pt-BR` の 15 個（claudecodeui 1.37.11。`design_decisions.md`）。

画面から作るとき（ブラウザが希望する言語から決める）:

1. `Accept-Language` の値をカンマで区切り、書かれた順に 1 つずつ見る。`;` より後ろ（`q=` など）は取り除く。ただし `q=0` の言語は飛ばす。`*` と空の項目は飛ばす。
2. 項目をハイフンで区切り、最初の部分（言語）を小文字にして比べる。地域の違いは無視する。
   - `zh` は、続く部分に `TW`、`HK`、`Hant` のどれか（大文字と小文字は区別しない）があれば `zh-TW`、無ければ `zh-CN`。
   - `pt` は `pt-BR`。
   - それ以外は、言語が上の一覧（`zh-CN`、`zh-TW`、`pt-BR` を除く）にあれば、その言語。
3. 最初に当てはまった言語を使う。当てはまるものが無いか、ヘッダーが無ければ `en`。

コマンドで作るとき（コマンドを実行した環境の画面と同じ言語にする）:

1. 基盤が、コマンドを実行した環境の claudecodeui に、記録してあるパスワードでログインし、利用者の設定を取得する。
2. 設定の言語が上の一覧にあれば、その言語を使う。設定に言語が無い（claudecodeui は英語で表示している）、一覧に無い、ログインか取得に失敗したときは `en`。

#### 環境の中のコマンドからの依頼（[追加]）

```mermaid
sequenceDiagram
    participant A as 環境の中の applab
    participant P as 基盤の環境の中のコマンド専用の API
    participant C as SettingsCommandService
    participant S as 画面の API と同じ業務の処理
    A->>A: 秘密が要る操作なら .env を読む
    A->>P: 依頼 合言葉と対象の環境の名前
    P->>C: 合言葉から持ち主と呼び出した環境を割り出す
    C-->>P: 持ち主 有効でなければ断る
    P->>C: 名前から対象の環境を選ぶ
    C-->>P: 対象の環境 呼び出した環境かどうか
    P->>S: 持ち主の立場で操作する
    S-->>P: 結果 またはエラーの文言
    P-->>A: 結果 またはエラー
    A->>A: 結果を 1 行ずつ出す 失敗なら文言を出して終了コード 1
```

| 処理 | 内容 |
|---|---|
| 持ち主の割り出し | 合言葉と一致する環境を探し、その持ち主を読む。環境が無いか、持ち主が無効なら断る。以後の操作は、この持ち主が画面の API を呼んだときと同じ扱いにする（持ち主の確認、管理者の確認、入力の検査、上限、同時の操作） |
| 対象の環境の選び方 | `env` が空なら呼び出した環境。あれば、持ち主の環境の中から名前で探す。無ければ「その環境はありません」 |
| 公開アプリと利用者の選び方 | 公開アプリは、対象の環境の中から名前で探す。利用者の管理の操作の相手は、ユーザー名から探す。見つかった番号で、画面の API と同じ業務の処理を呼ぶ |
| 接続設定の一部の変更 | 登録済みの接続設定を読み、AI の部分（方式、URL、キー、モデル名）か、Git の部分（種類、ホスト名、アクセストークン、名前、メールアドレス）だけを依頼の値に置き換え、ほかの部分は登録済みの値のまま、接続設定の保存の処理に渡す。登録済みのキーとアクセストークンは、空で渡して「登録済みの値を変えない」扱いにする。Git の種類が `none` なら、Git の部分を空にして渡す（Git の接続先を未登録に戻す）。反映は、画面と同じく環境を停止して再開したとき |
| 環境の作成 | 名前とセットの名前に加えて、上の「環境の画面の言語の決め方」のコマンドの場合で決めた言語を、環境の作成の受け付けに渡す |
| 呼び出した環境そのものへの停止と削除 | 対象が呼び出した環境なら、停止と削除を受け付けたあと、2 秒待ってから、コンテナを止める、または消す（依頼したコマンドに応答が届く前に、コマンドを実行しているコンテナを止めないため。NAS のマウントの追加と解除による作り直しと同じ扱い）。別の環境なら待たない |

#### 秘密の読み取り（[追加]）

秘密が要る操作（`settings ai --mode endpoint`、`settings git --kind gitlab` と `github`、`password`、`user add`、`user reset-password`）で、`applab` が基盤に依頼する前に、次の順に確かめて読む。どこかで断ったら、基盤には何も依頼しない。

| 順 | 確かめること | 断るときの文言（標準エラー出力、終了コード 1） |
|---|---|---|
| 1 | コマンドを実行したフォルダが Git リポジトリの中にある（`git rev-parse --show-toplevel` で最上位のフォルダを求める） | 「Git リポジトリの中で実行してください」 |
| 2 | 最上位のフォルダに `.env` のファイルがある | 「.env がありません」 |
| 3 | `.env` が Git の管理から外れている（最上位のフォルダで `git check-ignore -q .env` が成功する。すでに Git で管理しているファイルは外れていない扱いになる） | 「.env が Git の管理から外れていません。.gitignore に .env を足してください」 |
| 4 | 操作に要る変数が、3-1 の形式で読んだ `.env` にあり、値が空でない（要る変数を 3-1 の表の順に見て、最初に欠けたものを知らせる） | 「.env に <変数の名前> がありません」 |

`.env` は読むだけで書き換えない。読んだ秘密は、依頼の本文（JSON）で基盤に送り、コマンドの引数、環境変数、ファイル、出力には書かない。

#### そのほかの処理

変更なし。既存設計 `docs/detail_design.md` 4-2 の「そのほかの処理」を参照。

バッチは無い。

## 5. クラス設計

### 5-1. クラス一覧

| 区分 | DS-ID | クラス | 責務 | 主要属性 | 主要メソッド |
|---|---|---|---|---|---|
| [追加] | `DS-CL-SETTINGS-COMMAND-SERVICE` | SettingsCommandService | 環境の中のコマンドからの依頼を、合言葉から割り出した持ち主の立場で、画面の API と同じ業務の処理に渡す | 業務の処理の一式（環境、公開アプリ、共有、NAS のマウント、利用者、接続設定、セット、環境の資源の用意と片付け） | 持ち主の割り出し、対象の環境の選択、公開アプリと利用者の選択、管理者の確認、接続設定の一部の変更、各操作の受け付け |

ほかのクラスの責務は変更なし（既存設計 `docs/detail_design.md` 5-1）。

設計 ID を付けた主要な関数（状態遷移の差し替えは 3-3）:

| 区分 | DS-ID | 関数 | 置くクラス | 内容 |
|---|---|---|---|---|
| [削除] | `DS-FN-APPLY-SKILL-SET` | セットの取得と配置 | SkillSetService | 既存設計 4-2 の「セットの取得と配置」（`workspace/` を作業フォルダへ配置する）。削除理由: 作業フォルダには置かなくなるため |
| [追加] | `DS-FN-APPLY-SKILL-SET-TO-HOME` | セットの取得と配置 | SkillSetService | 4-2 の「セットの取得と配置」。受け取るのは利用者のホームのフォルダだけで、作業フォルダは受け取らない |
| [追加] | `DS-FN-CHOOSE-UI-LANGUAGE` | ブラウザの言語から画面の言語を決める | 環境の画面の言語のモジュール（クラスなし） | 4-2 の「環境の画面の言語の決め方」の画面から作るとき |
| [追加] | `DS-FN-WRITE-UI-LANGUAGE` | 画面の言語の書き込み | EnvironmentProvisioner | 4-2 の「画面の言語の書き込み」 |
| [追加] | `DS-FN-READ-UI-LANGUAGE` | 環境の画面の言語の読み取り | EnvironmentProvisioner | 4-2 の「環境の画面の言語の決め方」のコマンドで作るとき |
| [追加] | `DS-FN-RESOLVE-COMMAND-CALLER` | 持ち主の割り出し | SettingsCommandService | 4-2 の「持ち主の割り出し」 |
| [追加] | `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | 対象の環境の選択 | SettingsCommandService | 4-2 の「対象の環境の選び方」。対象が呼び出した環境かどうかも返す |
| [追加] | `DS-FN-REQUIRE-ADMIN-OWNER` | 管理者の確認（コマンド） | SettingsCommandService | 持ち主が管理者でなければ「この操作は管理者だけができます」のエラー（403）にする |
| [追加] | `DS-FN-MERGE-CONNECTION-SETTINGS` | 接続設定の一部の変更 | SettingsCommandService | 4-2 の「接続設定の一部の変更」 |
| [追加] | `DS-FN-READ-DOTENV-SECRETS` | 秘密の読み取り | 環境の中のコマンドの秘密の読み取りのモジュール（クラスなし） | 4-2 の「秘密の読み取り」 |

### 5-2. クラス図

[削除] 既存設計 `docs/detail_design.md` 5-2 のクラス図。削除理由: SettingsCommandService を足すため。

[追加] 次のクラス図にする。

```mermaid
classDiagram
    class SettingsCommandService
    class EnvironmentService
    class EnvironmentProvisioner
    class SkillSetService
    class PublishedAppService
    class ShareService
    class NasMountService
    class GateService
    class UserService
    class ConnectionSettingsService
    class IdentitySigner
    class SessionManager
    class PasswordHasher
    class DockerClient
    class ClaudecodeuiClient
    class GitRepositoryClient
    class NasVolumeClient
    SettingsCommandService --> EnvironmentService
    SettingsCommandService --> EnvironmentProvisioner
    SettingsCommandService --> SkillSetService
    SettingsCommandService --> PublishedAppService
    SettingsCommandService --> ShareService
    SettingsCommandService --> NasMountService
    SettingsCommandService --> UserService
    SettingsCommandService --> ConnectionSettingsService
    EnvironmentService --> EnvironmentProvisioner
    EnvironmentProvisioner --> SkillSetService
    EnvironmentProvisioner --> ShareService
    EnvironmentProvisioner --> DockerClient
    EnvironmentProvisioner --> ClaudecodeuiClient
    EnvironmentProvisioner --> NasVolumeClient
    SkillSetService --> GitRepositoryClient
    ShareService --> DockerClient
    NasMountService --> EnvironmentService
    UserService --> PasswordHasher
    UserService --> ShareService
    UserService --> EnvironmentService
    GateService --> SessionManager
    GateService --> IdentitySigner
    GateService --> ClaudecodeuiClient
```

API の入口が業務の処理のクラスだけを呼ぶ決まりは変わらない。環境の中のコマンド専用の API の入口は、SettingsCommandService で持ち主と対象を割り出してから、各業務の処理を呼ぶ。

### 5-3. システム内メッセージ

変更なし。既存設計 `docs/detail_design.md` 5-3 を参照（コマンドからの時間のかかる操作も、受け付けたあと別スレッドで実行する）。

## 6. エラーハンドリングとセキュリティ設計

### 6-1. エラーハンドリング

[追加] の行。ほかの行は既存設計 `docs/detail_design.md` 6-1 のとおり。

| 区分 | 想定エラー | 利用者への見え方 | ログ | 処理 |
|---|---|---|---|---|
| [追加] | コマンドの引数の誤り | 使い方（標準エラー出力、終了コード 1） | 出さない | 中止。基盤に依頼しない |
| [追加] | 秘密の読み取りの失敗（Git リポジトリの外、`.env` が無い、Git の管理から外れていない、変数が無いか空） | 4-2 の「秘密の読み取り」の文言（標準エラー出力、終了コード 1） | 出さない | 中止。基盤に依頼しない |
| [追加] | 基盤に届かない | 「基盤に接続できません」（標準エラー出力、終了コード 1） | 出さない | 中止 |
| [追加] | 合言葉が違う、持ち主が無効 | 「環境の合言葉が違います」 | 動作ログ | 中止 |
| [追加] | 対象の環境、公開アプリ、利用者が無い | 「その環境はありません」「その公開アプリはありません」「その利用者は登録されていません」 | 出さない | 中止 |
| [追加] | 管理者でない持ち主の環境からの利用者の管理 | 「この操作は管理者だけができます」 | 動作ログ | 中止 |
| [追加] | 環境の画面の言語を読めない、書き込めない | 何も表示しない（環境の画面は英語で始まる） | 動作ログ | 続行 |

### 6-2. 認証

[追加] 環境の中の `applab` コマンドは、今の `nas-mount` と同じく環境ごとの合言葉で確かめる。合言葉の環境の持ち主が有効な利用者であることも、依頼のたびに DB で確かめる（無効化された利用者の環境は停止されるが、停止までの間の依頼を断るため）。

[削除] 「環境の中の `nas-mount` コマンドは、環境ごとの合言葉で確かめる」の行。削除理由: `applab` に置き換えるため。

ほかは変更なし（既存設計 `docs/detail_design.md` 6-2）。

### 6-3. 認可

[追加] 環境の中のコマンドからの操作は、その環境の持ち主の権限で行う（既存設計 `docs/detail_design.md` 6-3 の表の、持ち主の列と同じ）。利用者の管理は、持ち主が管理者のときだけできる。対象にできる環境は持ち主の環境だけで、ほかの利用者の環境は名前で指定しても「その環境はありません」になる。表は変更なし。

### 6-4. 監査ログ

変更なし。監査ログは無い（コマンドからの操作を区別するログも足さない）。

### 6-5. その他のセキュリティ対策

| 区分 | 対策 | 内容 |
|---|---|---|
| [追加] | 秘密を引数で受け取らない | `applab` は秘密を `.env` から読み、依頼の本文で基盤に送る。環境の中のほかのプロセスから見える引数に秘密を出さない。出力には、パスワードを出さず、キーとアクセストークンは伏せ字と末尾 4 文字だけを出す |
| [追加] | `.env` を Git に載せない | `applab` は、`.env` が Git の管理から外れていることを確かめてから読む |
| [追加] | `.env` を SMB 共有で見せない | SMB サーバーの全体の設定で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（第 9 章）。共有の権限を与えた人が、`.env` に書いた持ち主のパスワードとキーを読めないようにするため |
| [追加] | 環境の中のコマンド専用の API をブラウザから届かせない | 今と同じく、Caddy が基盤の画面用のポートで `/internal` に 404 を返す。合言葉は環境のコンテナの環境変数にだけあり、環境の中のプロセスは持ち主の立場で基盤を操作できる（依頼者が「基盤で依頼者ができる全ての操作を AI にさせる」と決めている） |

ほかの対策は変更なし（既存設計 `docs/detail_design.md` 6-5）。

## 7. コード設計

### 7-1. ディレクトリ構成

変更なし。既存設計 `docs/detail_design.md` 7-1 を参照（新しいファイルは `src/applab/services/` と `environment/tools/` に置く）。

### 7-2. ファイル一覧

| 区分 | DS-ID | ファイル | 役割 | 含まれるクラス | 実現する設計 ID |
|---|---|---|---|---|---|
| [削除] | `DS-MD-INTERNAL-API` | `src/applab/api/internal.py` | NAS のマウントの依頼 API。削除理由: 同じファイルの役割を、環境の中のコマンド専用の API に変えるため | なし | 削除する ID の一覧は第 11 章 |
| [追加] | `DS-MD-COMMAND-INTERNAL-API` | `src/applab/api/internal.py` | 環境の中のコマンド専用の API | なし | `DS-IF-SETTINGS-COMMAND-INTERNAL-API` |
| [削除] | `DS-MD-NAS-MOUNT-TOOL` | `environment/tools/nas_mount.py` | 環境の中の `nas-mount` コマンド。削除理由: `applab` に置き換えるため | なし | 削除する ID の一覧は第 11 章 |
| [追加] | `DS-MD-APPLAB-TOOL` | `environment/tools/applab.py` | 環境の中の `applab` コマンドの入口。引数の読み取り、基盤への依頼、結果の出力。標準ライブラリだけで書く | なし | `DS-IF-SETTINGS-COMMAND` |
| [追加] | `DS-MD-APPLAB-SECRETS-TOOL` | `environment/tools/applab_secrets.py` | `applab` の秘密の読み取り（Git リポジトリの最上位の `.env`）。標準ライブラリだけで書く | なし | `DS-FN-READ-DOTENV-SECRETS`, `DS-SC-DOTENV-SECRETS` |
| [追加] | `DS-MD-SETTINGS-COMMAND-SERVICE` | `src/applab/services/settings_command.py` | 環境の中のコマンドからの依頼の処理 | SettingsCommandService | `DS-CL-SETTINGS-COMMAND-SERVICE`, `DS-FN-RESOLVE-COMMAND-CALLER`, `DS-FN-RESOLVE-TARGET-ENVIRONMENT`, `DS-FN-REQUIRE-ADMIN-OWNER`, `DS-FN-MERGE-CONNECTION-SETTINGS` |
| [追加] | `DS-MD-UI-LANGUAGE` | `src/applab/services/ui_language.py` | 環境の画面の言語の決め方（claudecodeui が持つ言語の一覧と、ブラウザの言語からの当てはめ） | なし | `DS-FN-CHOOSE-UI-LANGUAGE` |
| [削除] | `DS-MD-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py` | 環境の状態と操作（旧い実現する設計 ID の一覧）。削除理由: 実現する設計 ID が差し替わるため。ファイルの役割は変わらないので ID は変えない | EnvironmentService | 旧い一覧 |
| [追加] | `DS-MD-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py` | 環境の状態と操作 | EnvironmentService | `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE`, `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-RESUME-ENVIRONMENT`, `DS-FN-RECREATE-ENVIRONMENT`, `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-BEGIN-OPERATION`, `DS-FN-LOAD-OWNED-ENVIRONMENT`, `DS-FN-RECONCILE-ON-STARTUP`, `DS-FN-STOP-ENVIRONMENTS-OF-USER` |
| [削除] | `DS-MD-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py` | 環境の資源の用意と片付け（旧い実現する設計 ID の一覧）。削除理由: 実現する設計 ID が差し替わるため。ファイルの役割は変わらないので ID は変えない | EnvironmentProvisioner | 旧い一覧 |
| [追加] | `DS-MD-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py` | 環境の資源の用意と片付け | EnvironmentProvisioner | `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE`, `DS-FN-BUILD-CONTAINER-SPEC`, `DS-FN-START-FIRST-CONVERSATION`, `DS-FN-CHECK-UNSAVED-CHANGES`, `DS-FN-WRITE-UI-LANGUAGE`, `DS-FN-READ-UI-LANGUAGE` |
| [削除] | `DS-MD-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py` | セットの処理（旧い実現する設計 ID の一覧）。削除理由: 実現する設計 ID が差し替わるため。ファイルの役割は変わらないので ID は変えない | SkillSetService | 旧い一覧 |
| [追加] | `DS-MD-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py` | セットの処理 | SkillSetService | `DS-CL-SKILL-SET-SERVICE`, `DS-FN-APPLY-SKILL-SET-TO-HOME`, `DS-FN-CHECK-SET-UPDATE` |
| [削除] | `DS-MD-ENVIRONMENT-API` | `src/applab/api/environments.py` | 環境 API（旧い実現する設計 ID の一覧）。削除理由: 実現する設計 ID が差し替わるため。ファイルの役割は変わらないので ID は変えない | なし | 旧い一覧 |
| [追加] | `DS-MD-ENVIRONMENT-API` | `src/applab/api/environments.py` | 環境 API | なし | `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` |
| [削除] | `DS-MD-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py` | claudecodeui の連携ライブラリ（旧い実現する設計 ID の一覧）。削除理由: 実現する設計 ID が増えるため。ファイルの役割は変わらないので ID は変えない | ClaudecodeuiClient | 旧い一覧 |
| [追加] | `DS-MD-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py` | claudecodeui の連携ライブラリ | ClaudecodeuiClient | `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-GET-AUTH-STATUS`, `DS-IF-CCUI-REGISTER-USER`, `DS-IF-CCUI-LOGIN`, `DS-IF-CCUI-CREATE-API-KEY`, `DS-IF-CCUI-COMPLETE-ONBOARDING`, `DS-IF-CCUI-START-CONVERSATION`, `DS-IF-CCUI-GET-USER-PREFERENCES`, `DS-IF-CCUI-UPDATE-USER-PREFERENCES` |

ほかのファイルは変更なし（既存設計 `docs/detail_design.md` 7-2）。基盤の入口（`src/applab/main.py`）は、業務の処理の一式に SettingsCommandService を足して組み立てる（役割は変わらない）。

対応表の対象外のファイル（[追加]）: 環境の中の `applab` の起動用のスクリプト（`environment/scripts/applab`）、共通のスキルの文書（`environment/common-skills/platform-settings/SKILL.md` ほか）、SMB サーバーの設定（`samba/smb.conf`）。[削除]: `nas-mount` の起動用のスクリプト（`environment/scripts/nas-mount`）。どれも第 9 章の運用設計で扱う。

### 7-3. 対応表の粒度

変更なし。`class` のまま（既存設計 `docs/detail_design.md` 7-3）。対応表チェックが走査する範囲も変わらない（`environment/tools` を含む）。

### 7-4. 依存の規則

変更なし。既存設計 `docs/detail_design.md` 7-4 を参照。`environment/tools` の 2 つのファイルは、`src` と `external` を import せず、互いだけを import する（環境のイメージに 2 つのファイルを並べて入れる）。`src/applab/services/settings_command.py` は `src/applab/api` を import しない。

### 7-5. コーディング規約

変更なし。既存設計 `docs/detail_design.md` 7-5 を参照（利用者に見せる文言は業務の処理の `DomainError` に持たせ、コマンドは基盤が返した文言をそのまま出す）。

## 8. テスト設計

### 8-1. テストの種類と方針

変更なし。既存設計 `docs/detail_design.md` 8-1 を参照（実行コマンドも同じ）。`applab` は、今の `nas-mount` と同じく、基盤への通信を差し替えて単体テストで確かめ、秘密の読み取りは一時フォルダに作った Git リポジトリで確かめる。環境の中のコマンド専用の API は、結合テストで、4-1 のエラー仕様の全行を確かめる。

### 8-2. E2E テストのシナリオ

モードの扱いは変更なし（NAS を使うシナリオは `real` モードだけ、ほかは両方のモード）。

| 区分 | DS-ID | 目的 | 前提条件 | 手順 | 期待結果 |
|---|---|---|---|---|---|
| [削除] | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-E2E` | セットを選んで環境を作ると、セットが配置され、AI が先に話し始めていること | 既存設計 8-2 のとおり | 既存設計 8-2 のとおり | 4 でセットの中身（作業フォルダの `CLAUDE.md` を含む）と共通のスキル 4 つがある。削除理由: 作業フォルダが空であることと、共通のスキル 5 つを確かめるため |
| [追加] | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | セットを選んで環境を作ると、セットが利用者の設定フォルダにだけ配置され、AI が先に話し始めていること | A の接続設定が「接続先を指定」で登録済み。最初の指示文と `workspace/` フォルダを持つセットがある | 要件のシナリオ「セットを選んだ環境の作成」の手順 1〜5。3 は、環境の一覧画面の「開く」から入る | 2 は 3 分以内に稼働中になる。3 は claudecodeui のログイン画面も初回の案内も出ず、会話の一覧に最初の会話がある。4 でセットのスキルと `CLAUDE.md` が `/home/node/.claude/` にあり、共通のスキル 5 つがあり、作業フォルダの中身が空である。5 は、`real` モードでは確認の表示なしでファイルが作られる。`mock` モードでは、環境の利用者の設定の権限の扱いの既定が自動モードであることを確かめる |
| [削除] | `DS-TS-NAS-MOUNT-BY-COMMAND-E2E` | 環境の中から NAS のマウントを頼め、範囲の外は断られること（`real` モードだけ） | 既存設計 8-2 のとおり | `nas-mount` で行う要件のシナリオの手順 1〜12 | 既存設計 8-2 のとおり。削除理由: コマンドを `applab nas` に変えるため |
| [追加] | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | 環境の中から `applab nas` で NAS のマウントを頼め、範囲の外は断られること（`real` モードだけ） | A の稼働中の環境がある。`.env` に NAS の接続先があり、アプリ用フォルダは検証用フォルダにする | 要件のシナリオ「コマンドによる NAS のマウント」の手順 1〜12（コマンドは `applab nas list`、`applab nas add`、`applab nas remove`） | 要件の期待される結果のとおり。テストが NAS に作ったファイルは、終わりに消す |
| [追加] | `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E` | 環境の中から、コマンドで公開アプリ、開ける人、SMB 共有の権限を設定でき、画面と同じ規則が効くこと | 一般の利用者 A の稼働中の環境で、受け取った通信の内容を表示するアプリがポート 8000 で動いている。利用者 B と C がいる | 要件のシナリオ「コマンドによるアプリの公開」の手順 1〜8。コマンドは環境のコンテナの中で、作業フォルダで実行する。4 と 5 と 8 は、B と C でブラウザにログインして URL を開く。7 は A のブラウザで環境の詳細画面を開く | 要件の期待される結果のとおり。3 の文言は、画面の API と同じ「その名前の公開アプリがあります」と「ポート番号は 1024〜65535 にしてください」。8 は「このアプリは公開されていません」 |
| [追加] | `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E` | 環境の中から、コマンドで自分の環境を作成、停止、再開、削除でき、戻せない操作は確認を求め、ほかの人の環境は操作できないこと | 一般の利用者 A の稼働中の環境 X の作業フォルダに、Git で管理していないファイルがある。テスト用のセットがある。利用者 B の環境 Y がある | 要件のシナリオ「コマンドによる環境の操作」の手順 1〜10。コマンドは X のコンテナの中で実行する。3 と 5 は、`applab env list` を繰り返して状態を見る（最長 3 分） | 要件の期待される結果のとおり。10 は、コマンドの出力に「環境を停止します。会話が中断します」と「依頼を受け付けました」があり、そのあと A の環境の一覧で X が停止中になる |
| [追加] | `DS-TS-SECRETS-FROM-DOTENV-E2E` | 秘密を `.env` から読み、規則に合わないときは断り、SMB 共有では `.env` が見えないこと | 一般の利用者 A の稼働中の環境の作業フォルダは Git リポジトリでない。B に A の環境の SMB 共有の「読み取りだけ」を与えてある | 要件のシナリオ「秘密の読み取り」の手順 1〜8。1〜5 の URL は `mock` モードでは模擬の AI サーバーの URL にする。8 の SMB の接続は、テスト用のコンテナから SMB サーバーへ行い、作業フォルダの一覧を取り、`.env` を開こうとする | 要件の期待される結果のとおり。6 で `.env` の中身がテストが書いたものと一致する。7 は基盤の API へのログインで確かめる |
| [追加] | `DS-TS-MISSING-DOTENV-VARIABLE-E2E` | `.env` に要る変数が無いときと値が空のときに断ること | 一般の利用者 A の稼働中の環境で、作業フォルダが Git リポジトリで、`.gitignore` に `.env` があり、`.env` がある | 要件のシナリオ「.env の変数の欠け」の手順 1〜2 | 要件の期待される結果のとおり。接続設定が変わっていないことを、基盤の接続設定 API で確かめる |
| [追加] | `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | 管理者の環境からコマンドで利用者を管理でき、一般の利用者の環境からはできないこと | 管理者 M と一般の利用者 A のそれぞれに稼働中の環境がある。どちらも作業フォルダが Git リポジトリで、`.gitignore` に `.env` がある | 要件のシナリオ「コマンドによる利用者の管理」の手順 1〜7。3、5、6 のログインは基盤の API で行う | 要件の期待される結果のとおり。コマンドの出力に仮のパスワードが無い |
| [追加] | `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | 共通のスキルに、基盤の設定のコマンドの案内と、1 つの環境に 1 つのアプリの決まりがあること | 稼働中の環境がある | 環境のコンテナの中で、`/home/node/.claude/skills/` の共通のスキルの文書を読む | 基盤の設定のスキルに、第 9 章の共通のスキルで決めた 4 つの見出し（コマンドの使い方、秘密は .env に書く、頼まれたときだけ設定を変える、1 つの環境では 1 つのアプリだけを作る）があり、その中に「作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする」と「2 つ目のアプリは、別の環境を作って、そこで作る」の文がある。NAS のマウントのスキルに `applab nas` の使い方がある |
| [追加] | `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | 環境の画面が、環境を作った人のブラウザの言語で始まること | 利用者 A の接続設定が登録済み | 要件のシナリオ「環境の画面の言語」の手順 1〜4。ブラウザの言語は、Playwright のブラウザの文脈の言語（`ja-JP`、`en-US`、`th`）で変える。Q と R を確かめたら削除してから 4 を行う（環境の数の上限に収めるため）。4 は P のコンテナの中で `applab env create` を実行する | 1 と 4 は日本語、2 と 3 は英語。判定は、環境の画面に出る文言と、環境のコンテナの中から読んだ claudecodeui の利用者の設定の言語（`ja`、設定なし）の両方で行う |

ほかのシナリオは変更なし（既存設計 `docs/detail_design.md` 8-2）。入れ子の Docker の作り直しのシナリオは、テストのコードの中の NAS のマウントの追加を `applab nas add` に変える（設計の中身は変わらない）。

### 8-3. E2E の実行手段

[削除] 「コマンドと Web API のシナリオ（`nas-mount`、管理用のコマンド、公開鍵の配布）は、実際に実行して、標準出力、終了コード、応答を確かめる」の行。削除理由: `nas-mount` を `applab` に置き換えるため。

[追加] コマンドと Web API のシナリオ（`applab`、管理用のコマンド、公開鍵の配布）は、実際に実行して、標準出力、標準エラー出力、終了コード、応答を確かめる。`applab` は環境のコンテナの中で、環境の利用者（`node`）として、作業フォルダで実行する。ブラウザの言語は、Playwright のブラウザの文脈ごとの言語の指定で変える（`design_decisions.md` の E2E の実行手段）。

ほかは変更なし（既存設計 `docs/detail_design.md` 8-3）。

### 8-4. E2E の実行コマンドと運用

変更なし。既存設計 `docs/detail_design.md` 8-4 を参照（実行コマンド、`real_only` の印、模擬のサーバーの方式も同じ。模擬の Git サーバーのテスト用のセットは `workspace/` を持ったままにし、基盤が読まないことを確かめるのに使う）。

### 8-5. テスト以外で確かめる要件

変更なし。既存設計 `docs/detail_design.md` 8-5 を参照（この変更の要件は、すべて E2E で確かめる）。

## 9. 運用設計

### 9-1. 起動と構成

| 区分 | DS-ID | 設計要素 | 内容 |
|---|---|---|---|
| [削除] | `DS-OP-ENVIRONMENT-IMAGE` | 環境のイメージ（`environment/Dockerfile`） | 既存設計 9-1 のとおり（`nas-mount` コマンドを入れる）。削除理由: `applab` コマンドに置き換えるため |
| [追加] | `DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND` | 環境のイメージ（`environment/Dockerfile`） | `node:22-bookworm` に、公開されている配布物の claudecodeui（npm パッケージ、版は 1.37.11 に固定）、Claude Code、`git`、`gh`、`glab`、Docker Engine と compose のプラグイン、Python 3、`applab` コマンド（`environment/tools/` の 2 つのファイルを `/usr/local/lib/applab/` に置き、起動用のスクリプトを `/usr/local/bin/applab` に置く）、起動スクリプト、確認用のスクリプトを入れる。`nas-mount` は入れない。claudecodeui のファイルは書き換えない。環境の利用者（番号 1000）を Docker を使えるグループに入れる |
| [削除] | `DS-OP-COMMON-SKILLS` | 共通のスキル（`environment/common-skills/`） | 既存設計 9-1 のとおり（4 つのスキル）。削除理由: 基盤の設定のコマンドの案内と、1 つの環境に 1 つのアプリの決まりを足すため |
| [追加] | `DS-OP-COMMON-SKILLS-WITH-SETTINGS-GUIDE` | 共通のスキル（`environment/common-skills/`） | 5 つのスキルの文書を基盤のイメージに入れる。どれも、AI が選択肢を示して質問する機能に頼らず、文章で質問するように書く。下の表 |
| [削除] | `DS-OP-SAMBA-IMAGE` | SMB サーバーのイメージ（`samba/`） | 既存設計 9-1 のとおり。削除理由: `.env` を見えなくする設定を足すため |
| [追加] | `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | SMB サーバーのイメージ（`samba/`） | Debian 13 に samba パッケージを入れる。共有の定義は Samba の登録簿（実行中に足せる方式）で持つ。匿名の接続を許さない。環境の利用者と同じ番号の利用者を入れておく。全体の設定（`smb.conf` の `[global]`）に `veto files = /.env/` を書き、すべての共有で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（共有ごとの設定の既定になるので、作成済みの環境の共有にも、SMB サーバーを起動し直した時点で効く。出典: https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html の `veto files`、確認日 2026-11-29）。共有ごとの設定では `veto files` を書かない（全体の設定が上書きされるため） |

共通のスキルの中身（[追加]）:

| スキル（フォルダの名前） | 中身 |
|---|---|
| `platform-settings`（新しく足す） | 見出し「コマンドの使い方」: `applab` の操作の一覧（4-1）と、`--env` で対象の環境を選べること、時間のかかる操作は受け付けだけで終わること、出力と終了コードの読み方。見出し「秘密は .env に書く」: キー、アクセストークン、パスワードを会話やコマンドの引数に書かず、アプリの Git リポジトリの直下の `.env` に変数の名前（3-1）で書くこと、`.gitignore` に `.env` を足すこと、持ち主が自分で書くか AI に書かせること、要らなくなったら消すこと。見出し「頼まれたときだけ設定を変える」: 持ち主に頼まれたときだけ設定を変え、AI から設定を提案するのはよいこと、環境の削除と利用者の無効化は `--yes` の前に知らせを持ち主に伝えて返事をもらうこと、自分の環境の停止、削除、NAS のマウントの変更では会話が中断することを先に伝えること。見出し「1 つの環境では 1 つのアプリだけを作る」: 「作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする」「2 つ目のアプリは、別の環境を作って、そこで作る」の 2 つの文と、2 つ目のアプリを頼まれたら「別の環境を作ってください」と案内すること（`applab env create` で作れること） |
| `nas-mount` | 今の内容のコマンドを `applab nas list`、`applab nas add`、`applab nas remove` に変える（`--env` を足す）。フォルダの名前は変えない（作成済みの環境で、再開のときに上書きされるようにするため） |
| `app-publishing` | 公開の頼み方を、持ち主に頼まれたら AI が `applab app add` で登録し、発行された URL を伝える手順に変える。開ける人の指定を `applab viewer` で行えることを足す。画面で登録してもらう手順は、持ち主が画面で行いたいときの方法として残す |
| `git-merge-request` | 「アプリごとに作業フォルダの直下に 1 つフォルダを作る」を、「作業フォルダ（/workspace）そのものを 1 つのリポジトリにする。既存のリポジトリは作業フォルダに clone する」に変える。Git の接続先を `applab settings git` で変えられることを足す |
| `docker-compose-app` | NAS のフォルダを使うときのコマンドを `applab nas add` に変える |

ほかの運用設計の要素は変更なし（既存設計 `docs/detail_design.md` 9-1）。README には、利用者の使い方の NAS のマウントの頼み方を `applab nas add` に、セットの取り込みの説明から `workspace/` を外す（README を書く運用設計の要素の中身は変わらない）。

### 9-2. 設定値と環境変数

基盤の設定ファイルと `.env` の項目は変更なし（既存設計 `docs/detail_design.md` 9-2）。`applab` が読む環境変数は、今の `nas-mount` と同じ `APPLAB_INTERNAL_URL` と `APPLAB_ENV_TOKEN`（基盤がコンテナに渡す）。秘密を書く作業フォルダの `.env` は、基盤の設定ではなく 3-1 のデータモデルで扱う。

[削除] 「NAS の接続先が空のとき、`nas-mount add` は「NAS は設定されていません」で断る」の行。削除理由: `applab nas add` に置き換えるため。

[追加] NAS の接続先が空のとき、`applab nas add` は「NAS は設定されていません」で断る。

### 9-3. バックアップ、移行、可用性

変更なし。既存設計 `docs/detail_design.md` 9-3 を参照。基盤を更新したあと、作成済みの環境は、持ち主が停止して再開したときに新しい環境のイメージ（`applab` コマンド）と共通のスキルになる。SMB サーバーの `.env` の設定は、基盤の更新で SMB サーバーが入れ替わった時点で効く。

## 10. ログ・監視・アラート・障害対応設計

変更なし。既存設計 `docs/detail_design.md` 第 10 章を参照（コマンドからの操作は、画面からの操作と同じ動作ログに出る。秘密はログに出さない）。

## 11. 要件と設計の対応表

| 区分 | DS-ID | 対応要件ID |
|---|---|---|
| [削除] | `DS-SC-SKILL-SET-REPOSITORY-LAYOUT` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| [追加] | `DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| [追加] | `DS-SC-DOTENV-SECRETS` | `RQ-DT-SECRET-IN-DOTENV`, `RQ-FT-READ-SECRETS-FROM-DOTENV` |
| [削除] | `DS-FN-CREATE-ENVIRONMENT` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-LIMIT-ENVIRONMENT-COUNT` |
| [追加] | `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-LIMIT-ENVIRONMENT-COUNT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| [削除] | `DS-FN-RUN-PROVISIONING` | `RQ-DT-ENVIRONMENT-CREATION-COMPLETED`, `RQ-DT-ENVIRONMENT-CREATION-FAILED`, `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-DEFAULT-AUTO-PERMISSION`, `RQ-NF-ENVIRONMENT-CREATION-3MIN` |
| [追加] | `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE` | `RQ-DT-ENVIRONMENT-CREATION-COMPLETED`, `RQ-DT-ENVIRONMENT-CREATION-FAILED`, `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-DEFAULT-AUTO-PERMISSION`, `RQ-NF-ENVIRONMENT-CREATION-3MIN`, `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-FN-STOP-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-STOPPED`, `RQ-FT-OPERATE-ENVIRONMENT` |
| [追加] | `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-STOPPED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| [削除] | `DS-FN-DELETE-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-DELETED`, `RQ-FT-OPERATE-ENVIRONMENT` |
| [追加] | `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-DELETED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| 変更なし（既存） | `DS-FN-RECREATE-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RECREATED`, `RQ-FT-REQUEST-NAS-MOUNT` |
| [削除] | `DS-IF-NAS-MOUNT-COMMAND` | `RQ-UI-NAS-MOUNT-COMMAND`, `RQ-FT-REQUEST-NAS-MOUNT` |
| [追加] | `DS-IF-SETTINGS-COMMAND` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-DT-SECRET-IN-DOTENV` |
| [削除] | `DS-IF-ENVIRONMENT-API` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-UI-ENVIRONMENT-CREATE-SCREEN` |
| [追加] | `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-UI-ENVIRONMENT-CREATE-SCREEN`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-IF-NAS-MOUNT-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-UI-NAS-MOUNT-COMMAND` |
| [追加] | `DS-IF-SETTINGS-COMMAND-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| 変更なし（既存） | `DS-IF-ENVIRONMENT-LIST-SCREEN` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| 変更なし（既存） | `DS-IF-ENVIRONMENT-CREATE-SCREEN` | `RQ-UI-ENVIRONMENT-CREATE-SCREEN` |
| 変更なし（既存） | `DS-IF-ENVIRONMENT-DETAIL-SCREEN` | `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| [追加] | `DS-IF-CCUI-GET-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| [追加] | `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| 変更なし（既存） | `DS-IF-CCUI-GET-AUTH-STATUS` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-CCUI-REGISTER-USER` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-CCUI-LOGIN` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-CCUI-CREATE-API-KEY` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-CCUI-COMPLETE-ONBOARDING` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-CCUI-START-CONVERSATION` | `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-IF-GIT-CLONE-SHALLOW` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| 変更なし（既存） | `DS-IF-GIT-LS-REMOTE` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| 変更なし（既存） | `DS-CL-DOCKER-CLIENT` | `RQ-EX-CONTROL-CONTAINERS` |
| 変更なし（既存） | `DS-CL-NAS-VOLUME-CLIENT` | `RQ-EX-MOUNT-NAS-SHARE` |
| 変更なし（既存） | `DS-CL-NAS-MOUNT-SERVICE` | `RQ-FT-REQUEST-NAS-MOUNT` |
| 変更なし（既存） | `DS-CL-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT` |
| 変更なし（既存） | `DS-CL-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-PROVIDE-GIT-TOOLS` |
| 変更なし（既存） | `DS-CL-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE` |
| [削除] | `DS-CL-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API` |
| [追加] | `DS-CL-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [追加] | `DS-CL-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| 変更なし（既存） | `DS-FN-RESUME-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-OPERATE-ENVIRONMENT` |
| 変更なし（既存） | `DS-FN-BEGIN-OPERATION` | `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| 変更なし（既存） | `DS-FN-LOAD-OWNED-ENVIRONMENT` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP` |
| 変更なし（既存） | `DS-FN-RECONCILE-ON-STARTUP` | `RQ-OP-COMPOSE-STARTUP` |
| 変更なし（既存） | `DS-FN-STOP-ENVIRONMENTS-OF-USER` | `RQ-FT-STOP-DISABLED-USER-ENVIRONMENTS`, `RQ-DT-ENVIRONMENT-STOPPED` |
| 変更なし（既存） | `DS-FN-BUILD-CONTAINER-SPEC` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-DT-SECRET-PROTECTION` |
| 変更なし（既存） | `DS-FN-START-FIRST-CONVERSATION` | `RQ-FT-START-FIRST-CONVERSATION`, `RQ-EX-START-CONVERSATION-BY-API` |
| 変更なし（既存） | `DS-FN-CHECK-UNSAVED-CHANGES` | `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` |
| 変更なし（既存） | `DS-FN-CHECK-SET-UPDATE` | `RQ-FT-MARK-SET-UPDATE` |
| 変更なし（既存） | `DS-FN-VALIDATE-NAS-MOUNT` | `RQ-FT-RESTRICT-NAS-MOUNT-RANGE` |
| [削除] | `DS-FN-MASK-SECRET` | `RQ-DT-SECRET-PROTECTION` |
| [追加] | `DS-FN-MASK-SECRET` | `RQ-DT-SECRET-PROTECTION`, `RQ-DT-SECRET-IN-DOTENV` |
| [削除] | `DS-FN-APPLY-SKILL-SET` | `RQ-FT-APPLY-SKILL-SET` |
| [追加] | `DS-FN-APPLY-SKILL-SET-TO-HOME` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| [追加] | `DS-FN-CHOOSE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [追加] | `DS-FN-WRITE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [追加] | `DS-FN-READ-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [追加] | `DS-FN-RESOLVE-COMMAND-CALLER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| [追加] | `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| [追加] | `DS-FN-REQUIRE-ADMIN-OWNER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP` |
| [追加] | `DS-FN-MERGE-CONNECTION-SETTINGS` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV` |
| [追加] | `DS-FN-READ-DOTENV-SECRETS` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-DT-SECRET-IN-DOTENV` |
| 変更なし（既存） | `DS-SC-ENVIRONMENT-STORAGE` | `RQ-DT-ENVIRONMENT-DATA-RETENTION` |
| [削除] | `DS-MD-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT` |
| [追加] | `DS-MD-COMMAND-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| [削除] | `DS-MD-NAS-MOUNT-TOOL` | `RQ-UI-NAS-MOUNT-COMMAND` |
| [追加] | `DS-MD-APPLAB-TOOL` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND` |
| [追加] | `DS-MD-APPLAB-SECRETS-TOOL` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ` |
| [追加] | `DS-MD-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| [追加] | `DS-MD-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-MD-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT` |
| [追加] | `DS-MD-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-MD-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER` |
| [追加] | `DS-MD-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| 変更なし（既存） | `DS-MD-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE` |
| [削除] | `DS-MD-ENVIRONMENT-API` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT` |
| [追加] | `DS-MD-ENVIRONMENT-API` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-MD-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API` |
| [追加] | `DS-MD-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-DT-SKILL-SET`, `RQ-DT-ENVIRONMENT` |
| [追加] | `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-DT-SKILL-SET`, `RQ-DT-ENVIRONMENT` |
| [削除] | `DS-TS-NAS-MOUNT-BY-COMMAND-E2E` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-DT-NAS-MOUNT` |
| [追加] | `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-DT-NAS-MOUNT` |
| [追加] | `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E` | `RQ-TS-VERIFY-APP-PUBLISHING-BY-COMMAND` |
| [追加] | `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND` |
| [追加] | `DS-TS-SECRETS-FROM-DOTENV-E2E` | `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` |
| [追加] | `DS-TS-MISSING-DOTENV-VARIABLE-E2E` | `RQ-TS-VERIFY-MISSING-DOTENV-VARIABLE` |
| [追加] | `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` |
| [追加] | `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-SETTINGS` |
| [追加] | `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER` |
| [削除] | `DS-OP-ENVIRONMENT-IMAGE` | `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER` |
| [追加] | `DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND` | `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-UI-SETTINGS-COMMAND` |
| [削除] | `DS-OP-COMMON-SKILLS` | `RQ-FT-PROVIDE-COMMON-SKILLS` |
| [追加] | `DS-OP-COMMON-SKILLS-WITH-SETTINGS-GUIDE` | `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-GUIDE-SETTINGS-COMMAND`, `RQ-FT-ONE-APP-PER-ENVIRONMENT` |
| [削除] | `DS-OP-SAMBA-IMAGE` | `RQ-FT-SHARE-WORKSPACE-SMB` |
| [追加] | `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-HIDE-DOTENV-FROM-SMB` |

### 11-1. 除外要件

除外要件は無い。
