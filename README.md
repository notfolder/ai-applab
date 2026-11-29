# AI アプリ開発環境の払い出し基盤

非 IT 部門の社員が、ブラウザだけで自分用の AI 開発環境（claudecodeui と Claude Code）を作り、作ったアプリを部門の人に URL で使ってもらうための基盤です。要件は `docs/requirements.md`、設計は `docs/detail_design.md` にあります。

```mermaid
flowchart LR
    BR[利用者のブラウザ] --> CD[Caddy]
    PC[利用者の PC] --> SM[SMB サーバー]
    CD --> PF[基盤]
    CD --> EN[利用者ごとの環境]
    PF --> DK[サーバーの Docker]
    DK --> EN
```

## 必要なもの

- Docker と docker compose（本番は Linux サーバー、開発は Mac の OrbStack）
- サーバーの空きポート: 基盤の画面用（既定 8080）、公開アプリ用（既定 20000〜20099）、環境の画面用（既定 21000〜21299）、SMB 用（既定 445）

## 起動方法

1. 接続先と認証情報を書く。`.env.example` を `.env` に複製し、少なくとも次の 3 つを書く。

   | 名前 | 内容 |
   |---|---|
   | `PUBLIC_HOST` | 利用者がブラウザで開くサーバーのホスト名（URL と SMB 共有の接続先の表示に使う） |
   | `INITIAL_ADMIN_USERNAME` | 最初の管理者のユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字） |
   | `INITIAL_ADMIN_PASSWORD` | 最初の管理者のパスワード（8 文字以上） |

   本番では、`BIND_ADDRESS` に社内ネットワーク側のアドレス、`TLS_CERT_FILE` と `TLS_KEY_FILE` に HTTPS の証明書と秘密鍵のファイルを書く（書くと、すべてのポートが HTTPS になる）。NAS を使うときは `NAS_HOST`、`NAS_SHARE`、`NAS_USERNAME`、`NAS_PASSWORD`、`NAS_APP_FOLDER` を書く。

2. 設定ファイルを書く。`config/settings.example.yaml` を `config/settings.yaml` に複製し、セットの一覧や上限を書く（書かなければ既定値で動く）。

3. 起動する。

   ```
   docker compose up -d
   ```

   初回は、環境のイメージ（claudecodeui、Claude Code、Docker、Git の道具）を作るので 5〜10 分かかる。`caddy`、`applab`（基盤）、`samba` の 3 つが動き続け、`environment-image` は環境のイメージを作るとすぐ終わる。サーバーを再起動すると、Docker が 3 つのサービスと、稼働中だった環境を自動で起動する。

4. ブラウザで `http://<PUBLIC_HOST>:8080/`（証明書を設定したら `https://`）を開く。

## 初期ユーザー（最初の管理者）

- 基盤を初めて起動したとき、利用者が 1 人も居なければ、`.env` の `INITIAL_ADMIN_USERNAME` と `INITIAL_ADMIN_PASSWORD` で管理者が 1 人作られる。
- ログイン画面で、そのユーザー名とパスワードを入れてログインする。
- 上部の「利用者の管理」で、ほかの利用者を登録する（ユーザー名、表示名、仮のパスワード、管理者かどうか）。利用者は「個人設定」で自分のパスワードを変えられる。
- 最初の管理者のパスワードも、ログインのあと「個人設定」で変える。2 回目以降の起動では `.env` の値は使われない。

## 利用者の使い方

1. 「個人設定」で、AI の接続方式（接続先の URL とキーを指定するか、月額契約にログインするか）と、Git の接続先を登録する。
2. 「環境を作る」で、名前とセットを決めて環境を作る。稼働中になったら「開く」で環境の画面（claudecodeui）が開く。
3. 環境の「詳細」で、公開アプリの登録（名前とポート番号）、開ける人の指定、SMB 共有の権限の指定を行う。
4. NAS のフォルダは、環境の中で `applab nas add <NAS 側のフォルダ> /mnt/nas/<名前>` を実行して頼む（環境が作り直される）。
5. 環境の中の AI に頼めば、AI が `applab` コマンドで、持ち主が画面でできる操作（公開アプリの登録と取り下げ、開ける人と SMB 共有の権限の指定、環境の作成・停止・再開・削除、NAS のマウント、接続設定とパスワードの変更、管理者なら利用者の管理）を、持ち主の立場で基盤に頼む。使い方は環境の中の共通のスキル `platform-settings` にあり、`applab` を引数なしで実行しても表示される。
   - キー、アクセストークン、パスワードは、会話やコマンドの引数に書かず、アプリの Git リポジトリの最上位の `.env`（通常は作業フォルダ `/workspace` の直下の `.env`）に書き、`.gitignore` に `.env` を足す。変数の名前は `APPLAB_AI_KEY`、`APPLAB_GIT_TOKEN`、`APPLAB_CURRENT_PASSWORD`、`APPLAB_NEW_PASSWORD`、`APPLAB_TEMP_PASSWORD`。`.env` は SMB 共有には出ない。
   - 1 つの環境では 1 つのアプリだけを作り、作業フォルダ（`/workspace`）そのものをアプリの Git リポジトリにする。2 つ目のアプリは別の環境で作る。

## 設定の変更

| 変えるもの | 書き換えるファイル | 反映のコマンド |
|---|---|---|
| セットの一覧、基盤からの連絡、環境の数の上限、環境 1 つのメモリと CPU の上限、公開アプリの数の上限、権限の扱いの既定 | `config/settings.yaml` | `docker compose restart applab` |
| ホスト名、ポートの範囲、公開するアドレス、HTTPS の証明書、NAS の接続先、セットのリポジトリのアクセストークン | `.env` | `docker compose up -d` |

- セットは、Git リポジトリの `claude/`（環境の利用者の `~/.claude/` へ）と `first-prompt.md`（最初の指示文）を、環境を作るときに 1 度だけ取り込む。作業フォルダには何も置かず、環境を作った直後の作業フォルダは空になる。
- isdd のセットは `sets/isdd/publish.sh` で組み立てる（`sets/isdd/README.md`）。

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

## 障害のときの対応

| 起きたこと | 対応 |
|---|---|
| 環境の詳細画面に「NAS に接続できませんでした」 | NAS を復旧し、持ち主が環境を停止して再開する |
| 環境の詳細画面に「Docker を起動できませんでした」 | 持ち主が環境を停止して再開する。直らなければ `docker logs <環境のコンテナ>` を見る |
| 環境の作成で「セットを取得できませんでした」 | `config/settings.yaml` の URL とアクセストークンを確かめる。エラーの環境は削除して作り直す |
| 環境が「作成中」のまま変わらない | `docker compose restart applab` を実行する。作成中のままの環境はエラーになるので、削除して作り直す |
| 画面が開かない | `docker compose ps` で 3 つのサービスを確かめ、止まっていれば `docker compose up -d` を実行する |
| この Mac で、環境から NAS に届かない | macOS の「ローカルネットワーク」で OrbStack の許可を切り替える |

## バックアップ

基盤にバックアップの機能は無い。サーバーの運用で、4 つの保存領域（`<プロジェクト名>-data`、`-workspaces`、`-env-state`、`-samba-state`）を複製する。

## テストの実行方法

単体テストと結合テスト:

```
docker compose --profile test run --rm unit pytest tests
```

`.env` が無い場所では、E2E 用の値を使って `docker compose -p applab-e2e --env-file e2e/env.mock --profile test run --rm unit pytest tests` と実行できる。

E2E テスト（mock モード。模擬の AI サーバーと模擬の Git サーバーを使い、NAS を使うシナリオは選ばない）:

```
docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml
```

E2E テスト（real モード。手動で実行する。`.env` の NAS の検証用フォルダに書き込む）:

```
docker compose -p applab-e2e --env-file .env --env-file e2e/env.real --profile real run --rm e2e pytest e2e --junitxml=e2e/results/e2e.xml
```

- E2E は、本番と同じ compose の定義を、別のプロジェクト名（`applab-e2e`）、別のポート、別の保存領域で起動する。始めと終わりに、テスト用の基盤のデータと環境をすべて消す。
- real モードの前に、`.env` に次を書く。
  - `NAS_APP_FOLDER`: NAS の検証用フォルダ。テストは、その下にテストごとの名前のフォルダを作り、終わりに消す。
  - `E2E_SET_REPOSITORY_URL`: セットのリポジトリ。テストが新しい版を push できること。セットのリポジトリが決まるまでは、この Mac の中で本物の Git リポジトリを配信するコンテナを使う（`external/skill-set-repository/local/README.md`）。
  - `E2E_AI_BASE_URL`、`E2E_AI_KEY`、`E2E_AI_MODEL`: 接続先を指定できる AI。LiteLLM プロキシが無い間は、この Mac の Ollama を使う（例: `http://host.docker.internal:11434`、`ollama`、`llama3.2:3b`。最初の応答が 120 秒以内に返るモデルにする）。書かなければ月額契約のログインの方式になり、最初の会話を確かめるテストは通らない。
- この Mac では、macOS の「ローカルネットワーク」で OrbStack を許可しておく（コンテナから NAS に届くようにするため）。
- 対応表と依存の規則のチェック: `bash scripts/isdd/check.sh --strict`
