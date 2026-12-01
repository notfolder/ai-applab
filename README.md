# AI アプリ開発環境の払い出し基盤

非 IT 部門の社員が、ブラウザだけで自分用の AI 開発環境（claudecodeui と Claude Code）を作り、作ったアプリを、確かめた版だけ本番環境に出して部門の人に URL で使ってもらうための基盤です。要件は `docs/requirements.md`、設計は `docs/detail_design.md` にあります。

```mermaid
flowchart LR
    BR[利用者のブラウザ] --> CD[Caddy]
    PC[利用者の PC] --> SM[SMB サーバー]
    CD --> PF[基盤]
    CD --> EN[利用者ごとの環境]
    CD --> PR[環境ごとの本番環境]
    PF --> DK[サーバーの Docker]
    DK --> EN
    DK --> PR
    EN -->|docker --context prod| PF
    PF -->|通知のメール| ML[社内のメール中継サーバー]
```

## 必要なもの

- Docker と docker compose（本番は Linux サーバー、開発は Mac の OrbStack）
- サーバーの空きポート: 基盤の画面用（既定 8080）、公開アプリ用（既定 20000〜20999。環境と本番環境で共通）、環境の画面用（既定 21000〜21299）、SMB 用（既定 445）。本番の調査の中継のポート 2375 はサーバーに公開しない
- 社内のメール中継サーバー（ポート 587、STARTTLS、送信専用のアカウント）。本番環境の監視の知らせを持ち主に送る

## 起動方法

1. 接続先と認証情報を書く。`.env.example` を `.env` に複製し、少なくとも次の 3 つを書く。

   | 名前 | 内容 |
   |---|---|
   | `PUBLIC_HOST` | 利用者がブラウザで開くサーバーのホスト名（URL と SMB 共有の接続先の表示に使う） |
   | `INITIAL_ADMIN_USERNAME` | 最初の管理者のユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字） |
   | `INITIAL_ADMIN_PASSWORD` | 最初の管理者のパスワード（8 文字以上） |

   本番では、`BIND_ADDRESS` に社内ネットワーク側のアドレス、`TLS_CERT_FILE` と `TLS_KEY_FILE` に HTTPS の証明書と秘密鍵のファイルを書く（書くと、すべてのポートが HTTPS になる）。NAS を使うときは `NAS_HOST`、`NAS_SHARE`、`NAS_USERNAME`、`NAS_PASSWORD`、`NAS_APP_FOLDER` を書く。

   本番では、通知のメールのために、社内のメール中継サーバーの設定も書く（下の「通知のメールの設定と確認」）。開発用の Mac では空のままでよい（通知は送れず、本番環境の詳細画面に「通知のメールを送れませんでした」が出る）。

2. 設定ファイルを書く。`config/settings.example.yaml` を `config/settings.yaml` に複製し、セットの一覧や上限を書く（書かなければ既定値で動く）。

3. 起動する。

   ```
   docker compose up -d
   ```

   初回は、環境のイメージ（claudecodeui、Claude Code、Docker、Git の道具）と本番環境のイメージ（Docker と docker compose だけ）を作るので 5〜15 分かかる。`caddy`、`applab`（基盤）、`samba` の 3 つが動き続け、`environment-image` と `production-image` はイメージを作るとすぐ終わる。サーバーを再起動すると、Docker が 3 つのサービスと、稼働中だった環境と本番環境を自動で起動する。

4. ブラウザで `http://<PUBLIC_HOST>:8080/`（証明書を設定したら `https://`）を開く。

## 初期ユーザー（最初の管理者）

- 基盤を初めて起動したとき、利用者が 1 人も居なければ、`.env` の `INITIAL_ADMIN_USERNAME` と `INITIAL_ADMIN_PASSWORD` で管理者が 1 人作られる。
- ログイン画面で、そのユーザー名とパスワードを入れてログインする。
- 上部の「利用者の管理」で、ほかの利用者を登録する（ユーザー名、表示名、仮のパスワード、管理者かどうか）。利用者は「個人設定」で自分のパスワードを変えられる。
- 最初の管理者のパスワードも、ログインのあと「個人設定」で変える。2 回目以降の起動では `.env` の値は使われない。

## 利用者の使い方

1. 「個人設定」で、AI の接続方式（接続先の URL とキーを指定するか、月額契約にログインするか）と、Git の接続先を登録する。
2. 「環境を作る」で、名前とセットを決めて環境を作る。既存のアプリの続きなら、「clone するリポジトリの URL」にリポジトリの URL を入れる（空なら空の環境を作る。`applab env create <名前> --repository <URL>` でも作れる）。接続設定の Git のホストと同じホストの HTTP か HTTPS の URL なら、接続設定のアクセストークンで clone する。稼働中になったら「開く」で環境の画面（claudecodeui）が開き、作業フォルダがプロジェクトとして登録されている。
   - 作業フォルダは環境の中の `/workspace/<環境の名前>`、worktree のフォルダは `/workspace/<環境の名前>-worktrees`。どちらも作業フォルダの保存領域の中の、環境の番号のフォルダの下の別々のフォルダ（`app`、`worktrees`）。`/workspace` の直下には書き込めないので、claudecodeui の画面からの clone と新しいプロジェクトの作成は使えない。claudecodeui の worktree は使える。SMB 共有で見えるのは作業フォルダだけ。
3. 環境の「詳細」で、公開アプリの登録（名前とポート番号）、開ける人の指定、SMB 共有の権限の指定を行う。
4. NAS のフォルダは、環境の中で `applab nas add <NAS 側のフォルダ> /mnt/nas/<名前>` を実行して頼む（環境が作り直される）。
5. 環境の中の AI に頼めば、AI が `applab` コマンドで、持ち主が画面でできる操作（公開アプリの登録と取り下げ、開ける人と SMB 共有の権限の指定、環境の作成・停止・再開・削除、NAS のマウント、接続設定とパスワードの変更、管理者なら利用者の管理）を、持ち主の立場で基盤に頼む。使い方は環境の中の共通のスキル `platform-settings` にあり、`applab` を引数なしで実行しても表示される。
   - キー、アクセストークン、パスワードは、会話やコマンドの引数に書かず、作業フォルダの直下の `.env`（`/workspace/<環境の名前>/.env`。worktree の中で実行しても、この `.env` を読む）に書き、`.gitignore` に `.env` を足す。変数の名前は `APPLAB_AI_KEY`、`APPLAB_GIT_TOKEN`、`APPLAB_CURRENT_PASSWORD`、`APPLAB_NEW_PASSWORD`、`APPLAB_TEMP_PASSWORD`。`.env` は SMB 共有には出ない。
   - 1 つの環境では 1 つのアプリだけを作り、作業フォルダ（`/workspace/<環境の名前>`）そのものをアプリの Git リポジトリにする。2 つ目のアプリは別の環境で作る。
6. NAS のマウントは、環境の詳細画面からも頼める（環境が作り直される）。

## 本番環境の使い方

環境（開発兼検証環境）で直して確かめた版だけを、部門の人が使う本番環境に出す。本番環境は環境 1 つにつき 1 つまでで、入れ子の Docker と docker compose だけを持つ（claudecodeui、AI、Git の道具、作業フォルダは無い）。

1. 作る: 作業フォルダのリポジトリのリモート `origin`（接続設定の Git のホストのリポジトリ）の既定のブランチに push してから、環境の詳細画面の「本番環境を作る」か、環境の中で `applab prod create`。持ち主の接続設定に Git の接続先とメールアドレス（通知のメールの宛先）が要る。基盤は環境の中で `origin` の最新を取り込み、リモートの既定のブランチにコミットがあるかを確かめる。
2. 準備: アプリの compose のファイルを作業フォルダの直下に既定の名前（`compose.yaml` など）で置き、本番で要る項目の名前を `.env.example` に書く。本番の公開アプリを登録する（本番環境の詳細画面か `applab app add <名前> <ポート番号> --prod`）。本番の調整値は `applab prod env set <名前> <値>`、本番の秘密は作業フォルダの直下の `.env` に `APPLAB_PROD_<名前>` を書いて `applab prod env secret <名前>` で置く。
3. リリース: コミットしてリモートの既定のブランチに push（マージリクエストでマージ）してから、本番環境の詳細画面の「リリース」か `applab prod release [--commit <コミット>]`。リリースできるのはリモートの既定のブランチにあるコミットだけで、コミットを指定しなければ既定のブランチの最新になる（既定のブランチの名前は詳細画面と `applab prod show` に出る）。前の版に戻すときは push 済みかを確かめない。基盤が指定のコミットの中身を本番環境に置いて `docker compose up -d --build` で起動し、起動を待つ時間（既定 2 分）のあいだに本番の公開アプリが応答するかを確かめる。応答しなければ自動で前の版に戻す。本番のデータ（名前付きのボリューム）はリリースでも前の版に戻すでも残る。
4. 調べる: 環境の中の AI が `docker --context prod ps`、`logs`、`stats`、`exec` などで本番環境の Docker を調べる（基盤の本番の調査の中継を通る）。止める、消す、作るは断られ、`applab prod restart`、`stop`、`rollback` で頼む。中継を通した操作は記録され、`applab prod audit` と本番環境の詳細画面で見られる。
5. 監視: 基盤が 1 分ごとに本番の公開アプリへ接続を試し、3 回続けて失敗したら「止まりました」、戻ったら「戻りました」のメールを持ち主に送る。起動しなかったリリースと本番の .env の変更の知らせもメールで届く。
6. 持ち主の変更: 管理者が、利用者の管理画面の「環境」から、環境（と本番環境）の持ち主を別の利用者に変えられる。新しい持ち主の接続設定に Git の接続先とメールアドレスが要る。作業フォルダの直下の `.env` の `APPLAB_` で始まる行は消える。

## 設定の変更

| 変えるもの | 書き換えるファイル | 反映のコマンド |
|---|---|---|
| セットの一覧、基盤からの連絡、環境の数の上限、環境 1 つのメモリと CPU の上限、公開アプリの数の上限、権限の扱いの既定 | `config/settings.yaml` | `docker compose restart applab` |
| 本番環境のメモリと CPU の上限の既定値と最大値 | `config/settings.yaml` | `docker compose restart applab` |
| ホスト名、ポートの範囲、公開するアドレス、HTTPS の証明書、NAS の接続先、セットのリポジトリのアクセストークン、本番環境用のアドレスの範囲、社内のメール中継サーバーの設定 | `.env` | `docker compose up -d` |

- セットは、Git リポジトリの `claude/`（環境の利用者の `~/.claude/` へ）と `first-prompt.md`（最初の指示文）を、環境を作るときに 1 度だけ取り込む。作業フォルダには何も置かず、環境を作った直後の作業フォルダは空になる。
- isdd のセットは `sets/isdd/publish.sh` で組み立てる（`sets/isdd/README.md`）。

## 通知のメールの設定と確認

本番の Linux サーバーで基盤を動かし始めるときに、サーバーを管理する人が行う。

1. `.env` に社内のメール中継サーバーの設定を書く。

   | 名前 | 内容 |
   |---|---|
   | `SMTP_HOST` | メールサーバーのホスト名 |
   | `SMTP_PORT` | ポート番号（既定 587） |
   | `SMTP_USERNAME`、`SMTP_PASSWORD` | 送信専用のアカウント |
   | `MAIL_FROM` | 送信元のアドレス |
   | `SMTP_CA_FILE` | STARTTLS の証明書を確かめる発行元のファイル（サーバーの中のパス。空ならシステムの既定の証明書） |

   この設定は基盤のコンテナにだけ渡り、環境と本番環境には渡らない。`SMTP_TLS_VERIFY` は E2E のテストだけで `false` にする（本番では書かない）。

2. `docker compose up -d` で反映し、自分のメールアドレスに確認のメールを送る。

   ```
   docker compose exec applab python -m applab.cli send-test-mail <自分のメールアドレス>
   ```

   「送りました」と出て、件名「[applab] 通知のメールの確認」のメールが届けばよい。送れなければ、メールサーバーの応答か例外の内容が出る。証明書を確かめられないと出たら、社内の証明書の発行元のファイルを `SMTP_CA_FILE` に設定して、もう一度 `docker compose up -d` と確認を行う。

### AI でセットを作る

セットの作り方は、Claude Code のプロジェクトのスキル `.claude/skills/create-skill-set/SKILL.md` にまとめてある。人が読む手順書も同じファイルを使う。

1. このリポジトリのフォルダで Claude Code を起動する。
2. 「ai-dlc のセットを作って」のように、入れたいスキルの取得元と版を添えて頼む。スキルを名前で呼ぶときは `/create-skill-set` と入力する。
3. AI は、`sets/<セットの名前>/` に組み立てのスクリプトと元のファイルを作り、セットのリポジトリへ push して、`config/settings.yaml` に登録し、基盤と同じ処理で取り込めるかを確かめる。セットのリポジトリの置き場所は AI が確かめてくる。
4. 最後に、作成画面でセットを選んで環境を作り、最初の会話と配置されたファイルを人が確かめる。

既存のセットを新しい版にするときも、「isdd のセットを v2.6.0 にして」のように頼む。
- アクセストークンが要るセットは、`config/settings.yaml` の `token_env` に環境変数の名前を書き、値を `.env` に書く。
- 接続設定の変更と、基盤の更新で変わった共通のスキルは、利用者が環境を停止して再開したときに反映される。
- 基盤を更新するときは `docker compose up -d --build` を実行する。その間、基盤の画面と公開アプリは使えないが、環境のコンテナは動き続ける。

## 片付け

使われなくなった環境は、サーバーを管理する人が、基盤のコンテナの中のコマンドで停止し削除する。

```
docker compose exec applab python -m applab.cli list
docker compose exec applab python -m applab.cli stop <持ち主のユーザー名> <環境の名前>
docker compose exec applab python -m applab.cli delete <持ち主のユーザー名> <環境の名前>
```

- `list` は 1 行に 1 件、持ち主、名前、状態（`creating`・`running`・`stopped`・`error`）を出す。
- `delete` は、その環境の作業フォルダ、設定、会話の記録、公開アプリ、SMB 共有、入れ子の Docker のデータをすべて消す。
- 環境の中の Docker のイメージを片付けるときは、環境のコンテナの中で実行する。

  ```
  docker exec <プロジェクト名>-env-<環境の番号> docker system prune
  ```

- ログは `docker compose logs applab` で見る。

### 作業フォルダの置き方の変更のための作り直し

作業フォルダを `/workspace` から `/workspace/<環境の名前>` に変えた版を入れるときに 1 回だけ、サーバーを管理する人が行う。既存の環境を新しい置き方へ移す機能は無いので、基盤のデータと環境を消して作り直す。

1. 作業フォルダに残したいものがあれば、持ち主が先にリモートへ push する。
2. 基盤、Caddy、SMB サーバーを止める。

   ```
   docker compose down
   ```

3. 環境と本番環境のコンテナ（`<プロジェクト名>-env-*`、`<プロジェクト名>-prod-*`）、そのネットワーク（`<プロジェクト名>-envnet-*`、`<プロジェクト名>-prod-*-net`）、NAS のマウントの保存領域（`<プロジェクト名>-nas-*`）を消す。消す前に `docker ps -a`、`docker network ls`、`docker volume ls` で中身を確かめる。

   ```
   docker ps -a --filter name=<プロジェクト名>-env- --filter name=<プロジェクト名>-prod- -q | xargs -r docker rm -f
   docker network ls --filter name=<プロジェクト名>-envnet- --filter name=<プロジェクト名>-prod- -q | xargs -r docker network rm
   docker volume ls --filter name=<プロジェクト名>-nas- -q | xargs -r docker volume rm
   ```

4. 5 つの保存領域（基盤のデータ、作業フォルダ、環境の状態、SMB サーバーの状態、本番環境）を消す。基盤のデータの中の DB の写しなど、残したいファイルがあれば先に取り出す。

   ```
   docker volume rm <プロジェクト名>-data <プロジェクト名>-workspaces <プロジェクト名>-env-state <プロジェクト名>-samba-state <プロジェクト名>-prod-state
   ```

5. 起動し、最初の管理者でログインして、利用者と接続設定と環境を作り直す（上の「起動方法」と「初期ユーザー」）。

   ```
   docker compose up -d --build
   ```

## 障害のときの対応

| 起きたこと | 対応 |
|---|---|
| 環境の詳細画面に「NAS に接続できませんでした」 | NAS を復旧し、持ち主が環境を停止して再開する |
| 環境の詳細画面に「Docker を起動できませんでした」 | 持ち主が環境を停止して再開する。直らなければ `docker logs <環境のコンテナ>` を見る |
| 環境の作成で「セットを取得できませんでした」 | `config/settings.yaml` の URL とアクセストークンを確かめる。エラーの環境は削除して作り直す |
| 環境の一覧に「リポジトリを clone できませんでした: 理由」（環境はエラー） | 理由が認証の失敗なら、接続設定のアクセストークンとリポジトリを読む権限を確かめる。見つからないなら URL を確かめる。10 分を超えたなら、空の環境を作って作業フォルダで `git clone <URL> .` を実行する。エラーの環境を削除して作り直す。環境が稼働中になり、作業フォルダに clone した中身があれば復旧 |
| 環境の詳細画面に「claudecodeui にプロジェクトを登録できませんでした」 | 持ち主が、環境の画面で `/workspace/<環境の名前>` をプロジェクトとして開く。環境の画面のプロジェクトの一覧に作業フォルダが出れば復旧 |
| 本番環境の作成かリリースで「リモートのリポジトリに接続できませんでした」（基盤の動作ログにも出る） | 持ち主が、接続設定のアクセストークンと、環境から Git のホストに届くか（環境の中で `git fetch`）を確かめる。Git のホストが止まっているなら、戻るのを待つ（前の版に戻すは確かめないので使える）。もう一度の作成かリリースが受け付けられれば復旧 |
| 環境が「作成中」のまま変わらない | `docker compose restart applab` を実行する。作成中のままの環境はエラーになるので、削除して作り直す |
| 画面が開かない | `docker compose ps` で 3 つのサービスを確かめ、止まっていれば `docker compose up -d` を実行する |
| この Mac で、環境から NAS に届かない | macOS の「ローカルネットワーク」で OrbStack の許可を切り替える |
| 本番のアプリが止まった（持ち主に「止まりました」のメール。本番環境の詳細画面の監視が「止まっている」） | 持ち主が AI に `docker --context prod` で調べてもらい、`applab prod restart` か `applab prod rollback --yes`、本番の調整値か上限の変更、開発兼検証環境で直してリリースし直す。「戻りました」のメールが届き、監視が「動いている」になれば復旧 |
| リリースが起動しなかった（「起動しなかったので前の版に戻しました」か「起動しませんでした」のメール） | 持ち主が開発兼検証環境で直してリリースし直す。本番環境の状態が稼働中、監視が「動いている」になれば復旧 |
| 社内のメールサーバーに送れない（本番環境の詳細画面に「通知のメールを送れませんでした」。基盤のエラーログ） | サーバーを管理する人が、`.env` のメールの設定とメールサーバーを確かめ、`send-test-mail` で送れることを確かめる。次の通知が届けば知らせが消える |
| 本番環境の詳細画面に「Docker を起動できませんでした」 | 持ち主が本番環境を停止して再開する。直らなければ、サーバーを管理する人が `docker logs <プロジェクト名>-prod-<本番環境の番号>` を見る |
| 本番環境が「起動しませんでした」のまま | 持ち主が、直した版をリリースするか、本番の .env を直すか、再起動する |
| 本番環境のディスクが足りない（リリースや本番のアプリの書き込みの失敗。サーバーの空き容量） | 持ち主が `docker --context prod system df` で使用量を調べ、不要な本番環境を削除する。イメージの片付けは、サーバーを管理する人が `docker exec <プロジェクト名>-prod-<本番環境の番号> docker image prune` を実行する |

## バックアップ

基盤にバックアップの機能は無い。サーバーの運用で、5 つの保存領域（`<プロジェクト名>-data`、`-workspaces`、`-env-state`、`-samba-state`、`-prod-state`）を複製する。`-prod-state` は本番環境の保存領域で、本番のデータ（入れ子の Docker の名前付きのボリューム）を含む。

- 本番環境を止めずに複製すると、入れ子の Docker の DB のファイルが途中の状態で写ることがある。DB を使うアプリは、自分のダンプ（例: `pg_dump` の出力）を定期的に名前付きのボリュームに書くようにする（持ち主が AI に頼んで作る）。復旧のときは、そのダンプから戻す。

## テストの実行方法

単体テストと結合テスト:

```
docker compose --profile test run --rm unit pytest tests
```

`.env` が無い場所では、E2E 用の値を使って `docker compose -p applab-e2e --env-file e2e/env.mock --profile test run --rm unit pytest tests` と実行できる。

E2E テスト（mock モード。模擬の AI サーバー、模擬の Git サーバー、E2E の Git サーバー、テスト用のメールサーバー（Mailpit）を使い、NAS を使うシナリオは選ばない）:

```
docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml
```

E2E テスト（real モード。手動で実行する。`.env` の NAS の検証用フォルダに書き込む）:

```
docker compose -p applab-e2e --env-file .env --env-file e2e/env.real --profile real run --rm e2e pytest e2e --junitxml=e2e/results/e2e.xml
```

- E2E は、本番と同じ compose の定義を、別のプロジェクト名（`applab-e2e`）、別のポート、別の保存領域で起動する。始めと終わりに、テスト用の基盤のデータと環境と本番環境をすべて消す。
- どちらのモードでも、作業フォルダのリポジトリのリモートと clone するリポジトリは、E2E の Git サーバー（サービス `app-git`。`e2e/git-server/`。git 標準の配信機能 `git http-backend` を Basic 認証で動かす）に置く。サーバーのポート `APP_GIT_PORT`（既定 18096）に公開し、環境の中からは `host.docker.internal` で届く。テストのたびに使い捨てのリポジトリを作り、コンテナを消すと消える。
- どちらのモードでも、通知のメールはテスト用のメールサーバー（Mailpit。サービス `mailpit`）に送り、テストが Mailpit の API で確かめる。`e2e/env.real` は `.env` の社内のメールサーバーの設定を上書きする。
- 監視とメール、自動で前の版に戻すのシナリオは、要件の待ち時間をそのまま待つので、mock モードの全件は 65〜95 分かかる。
- コードを変えたら、先に E2E のイメージを作り直して起動し直す（`docker compose -p applab-e2e --env-file e2e/env.mock --profile mock build`、続けて `up -d caddy applab samba app-git`）。
- real モードの前に、`.env` に次を書く。
  - `NAS_APP_FOLDER`: NAS の検証用フォルダ。テストは、その下にテストごとの名前のフォルダを作り、終わりに消す。
  - `E2E_SET_REPOSITORY_URL`: セットのリポジトリ。テストが新しい版を push できること。セットのリポジトリが決まるまでは、この Mac の中で本物の Git リポジトリを配信するコンテナを使う（`external/skill-set-repository/local/README.md`）。
  - `E2E_AI_BASE_URL`、`E2E_AI_KEY`、`E2E_AI_MODEL`: 接続先を指定できる AI。LiteLLM プロキシが無い間は、この Mac の Ollama を使う（例: `http://host.docker.internal:11434`、`ollama`、`llama3.2:3b`。最初の応答が 120 秒以内に返るモデルにする）。書かなければ月額契約のログインの方式になり、最初の会話を確かめるテストは通らない。
- この Mac では、macOS の「ローカルネットワーク」で OrbStack を許可しておく（コンテナから NAS に届くようにするため）。
- 対応表と依存の規則のチェック: `bash scripts/isdd/check.sh --strict`
