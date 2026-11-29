# 詳細設計書: AI アプリ開発環境の払い出し基盤

作成日: 2026-11-28
対象の要件定義書: `docs/requirements.md`
仕様の承認: 2026-11-28 に依頼者が、要件定義書、この詳細設計書、tasks.md を承認した。

## 1. 言語・フレームワーク・アーキテクチャの選定

### 1-1. 判定日時と技術制約

判定日時: 2026-11-28 15:50 JST。

技術制約の要約（要件定義書 1-1）:

- 既存のコードは無い。環境の中身には claudecodeui を手を加えずに使う。
- 本番は社内の Linux サーバー、開発は Mac（OrbStack）。どちらも Docker のコンテナで動かし、docker-compose で起動する。
- チームがよく使うのは FastAPI と Vue.js + Vuetify。
- 登録 20 人程度、同時利用 4〜5 人。

### 1-2. 判断軸ごとの該当有無

| 判断軸 | 該当 | 理由 |
|---|---|---|
| 既存資産との整合 | 無い | 既存のコードが無い |
| チームの技術 | ある | FastAPI と Vue.js + Vuetify を優先する |
| 配備先 | ある | Linux と Mac（OrbStack）の両方のコンテナで動くこと |
| 認証と認可の境界 | ある | 基盤の画面、環境の画面、公開アプリの 3 つを同じログインで確かめる。確かめる場所を基盤の 1 か所に集める |
| 画面の規模 | ある | 6 画面。環境の状態の変化を画面に反映する |
| データの規模と構造 | ある | 利用者 100 件未満、環境 300 件未満。単純な親子で集計は無い |
| 外部連携 | ある | Docker Engine API の公式クライアントがある言語が有利 |
| ライセンスとコスト | ある | 無償のオープンソースに限る |
| 保守性 | ある | 保守が止まっているもの、サポート期限が近いものを外す |

### 1-3. 候補の比較表

確認日はすべて 2026-11-28。調査の全文は `.history/2026-11-28-1445-入れ子のDocker要件追加と技術選定調査/` の `research-backend.md` と `research-frontend-proxy-samba.md` にある。

| 区分 | 候補 | 判断軸ごとの評価 | 出典 URL | 確認日 |
|---|---|---|---|---|
| バックエンド | Python 3.14 + FastAPI 0.165 + docker（docker-py）7.2.0（採用） | チームの技術に合う。Docker 社の配下のクライアントが、保存領域の中のフォルダだけのマウントに対応済み。Python 3.14 は 2030-10 までサポート | https://pypi.org/project/fastapi/ 、https://devguide.python.org/versions/ 、https://github.com/docker/docker-py/releases/tag/7.2.0 | 2026-11-28 |
| バックエンド | Go 1.27 + chi 5.5 + moby/moby/client 0.6.3 | Docker 本体と同じリポジトリのクライアント。チームがよく使う言語ではない。クライアントは 0.x 系 | https://go.dev/doc/devel/release 、https://github.com/moby/moby/blob/master/README.md | 2026-11-28 |
| バックエンド | Node.js 26 + Fastify 5.12 + dockerode 5.0.1 | dockerode は個人のリポジトリで公式ではない | https://www.npmjs.com/package/fastify 、https://github.com/apocas/dockerode | 2026-11-28 |
| 画面 | Vue 3.5 + Vuetify 4.3 + Vite 8.4（採用） | チームの技術に合う。現行の版がすべて保守されている。Vuetify 3 系は 2027-07-27 に終わるので 4 系を使う | https://registry.npmjs.org/vue 、https://registry.npmjs.org/vuetify 、https://vite.dev/releases | 2026-11-28 |
| 画面 | Jinja2 3.1.6 + htmx 2.0.11 | ビルドが要らない。Jinja2 は約 1 年 8 か月リリースが無い。htmx は 2 系と 4 系が並立 | https://pypi.org/pypi/Jinja2/json 、https://htmx.org/ | 2026-11-28 |
| 画面 | React 19.3 + MUI 9.6 + Vite 8.4 | チームがよく使う構成ではない | https://registry.npmjs.org/react 、https://registry.npmjs.org/@mui/material | 2026-11-28 |
| DB | SQLite 3 + SQLAlchemy 2.1（採用） | 件数と構造に合う。コンテナが増えない | https://www.sqlite.org/index.html 、https://pypi.org/project/SQLAlchemy/ | 2026-11-28 |
| DB | PostgreSQL 18 + psycopg 3.3 | コンテナが 1 つ増える。psycopg は LGPL-3.0 | https://www.postgresql.org/support/versioning/ 、https://pypi.org/project/psycopg/ | 2026-11-28 |
| リバースプロキシ | Caddy 2.11.9（採用） | 外部認証への問い合わせ、WebSocket、転送先の実行時の決定、エラー時の文言を実機で確認した。基盤が返した応答をそのまま利用者に返すので設定が短い | https://caddyserver.com/docs/caddyfile/directives/forward_auth 、https://caddyserver.com/docs/caddyfile/directives/handle_errors | 2026-11-28 |
| リバースプロキシ | nginx 1.30.8 | 基盤の断りの文言をそのまま返せない。ポートの範囲を 1 行で書けない | https://nginx.org/en/docs/http/ngx_http_auth_request_module.html | 2026-11-28 |
| リバースプロキシ | Traefik 3.8 | 転送先が動いていないときの文言に別のサービスが要る。各マイナー版のサポートが 6 か月 | https://doc.traefik.io/traefik/deprecation/releases/ | 2026-11-28 |
| SMB サーバー | Debian 13 + samba パッケージ 4.22.11 の自作イメージ（採用） | Debian が 2030-06 まで保守する。実行中に共有と利用者を足す標準の手順を使える | https://sources.debian.org/api/src/samba/ 、https://www.samba.org/samba/docs/current/man-html/net.8.html | 2026-11-28 |
| SMB サーバー | Alpine 3.24 + samba 4.23.8 の自作イメージ | Alpine 3.24 の保守は 2028-06 まで | https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/samba | 2026-11-28 |
| SMB サーバー | crazy-max/docker-samba | 共有と利用者を起動時の設定で決める作りで、実行中に足す使い方に合わない | https://github.com/crazy-max/docker-samba | 2026-11-28 |

リバースプロキシの実機確認（2026-11-28、Caddy 2.11.9、使い捨てのコンテナ）の結果:

| 確かめたこと | 結果 |
|---|---|
| ログインしていない通信を、基盤への問い合わせで断れるか | 断れた。基盤が返した文言がそのまま表示された |
| 基盤が返したヘッダーがアプリへの通信に付くか | 付いた。利用者が同じ名前の偽のヘッダーを付けても、基盤の値で置き換わった |
| WebSocket の接続にも同じ確認が効くか | 効いた |
| 転送先を、設定の書き換えなしに、通信のたびに基盤の返事で決められるか | 決められた |
| 転送先が動いていないときに決まった文言を出せるか | 出せた |

### 1-4. 最終選定結果

| 項目 | 選定結果 | 選定理由 |
|---|---|---|
| 言語 | Python 3.14（バックエンド、環境の中のコマンド）、TypeScript（画面） | チームの技術。調べたライブラリがすべて対応している |
| フレームワーク | FastAPI 0.165、Vue 3.5 + Vuetify 4.3 + Vue Router 5 + Vite 8.4 | チームの技術。6 画面の入力と一覧の部品がそろっている |
| DB | SQLite 3 + SQLAlchemy 2.1 | 利用者 100 件未満、環境 300 件未満で集計が無い |
| リバースプロキシ | Caddy 2.11.9（公式イメージ `caddy:2.11.9`） | 関門に要る動きを実機で確かめた |
| SMB サーバー | Debian 13 + samba パッケージの自作イメージ | 保守の期限が最も長い |
| 環境のイメージ | `node:22-bookworm` + claudecodeui 1.37.11 + Claude Code + Docker Engine + Git の道具 | 評価で動作を確かめた構成。Node.js 22 系のサポートは 2027-04-30 までで、それまでに 24 系か 26 系へ上げる |
| 実行形態 | コンテナ（docker-compose） | 技術制約 |
| 周辺のライブラリ | argon2-cffi 25.1.0（パスワードの保存）、PyJWT 2.15.1（ログインのクッキーと署名付きの証明書）、pydantic-settings 2.16.3（設定の読み込み）、uvicorn 0.54.0（サーバー） | 保守されている。python-jose は修正版の無い重大な脆弱性があるので使わない |

ユーザー承認の記録: 2026-11-28 に依頼者が、バックエンド、画面、DB、リバースプロキシ、SMB サーバーのすべてを上の選定結果で承認した。

### 1-5. フロントエンドとバックエンドを分ける構成

- フロントエンド: Vite でビルドした静的なファイルを、基盤のコンテナのイメージに入れる。基盤（FastAPI）が配信する。
- バックエンド: Caddy が利用者の通信を受けて基盤へ中継する。API のパスの接頭辞は `/api` に統一する。Caddy からの問い合わせ用の `/gate` と、環境の中からの依頼用の `/internal` は、利用者のブラウザからは届かない（Caddy が基盤の画面用のポートで 404 を返す）。
- 認証境界の位置: 基盤。基盤の API、環境の画面、公開アプリのどれも、基盤が発行したログインのクッキーを基盤が確かめる。

## 2. システム構成

### 2-1. コンポーネント一覧

| コンポーネント | 実体 | 役割 | 根拠となる要件 |
|---|---|---|---|
| リバースプロキシ | Caddy のコンテナ | 基盤の画面用、公開アプリ用、環境の画面用のポートで通信を受ける。公開アプリと環境の画面への通信は、中継の前に基盤へ問い合わせる | アプリの公開、関門、環境の画面 |
| 基盤 | FastAPI のコンテナ（画面の静的なファイルと SQLite を含む） | ログイン、利用者と接続設定の管理、環境の作成と操作、公開アプリと共有の権限の管理、関門の判定、署名付きの証明書の発行 | 機能要件の全体 |
| SMB サーバー | Samba のコンテナ | 作業フォルダを SMB 共有として開く | 作業フォルダの SMB 共有 |
| 環境 | 利用者ごとのコンテナ（claudecodeui、Claude Code、Git の道具、入れ子の Docker、`applab` コマンド） | AI 開発環境。1 つの環境で 1 つのアプリを作る。作業フォルダ（`/workspace`）そのものがアプリの Git リポジトリになる | 環境の作成、入れ子の Docker、Git の道具、基盤の設定のコマンド |
| Docker | サーバーの Docker | 環境のコンテナ、ネットワーク、NAS の保存領域を作る | Docker との連携 |
| セットのリポジトリ | 社内外の Git リポジトリ | セットの中身の取得元 | セットの取得 |
| NAS | 部署の NAS | アプリのデータの置き場 | NAS のマウント |

### 2-2. システム全体構成図

```mermaid
flowchart TB
    BR[利用者のブラウザ]
    PC[利用者の PC]
    subgraph SV[サーバー docker-compose]
        CD[リバースプロキシ Caddy]
        PF[基盤 FastAPI と画面と SQLite]
        SM[SMB サーバー Samba]
        EA[環境 A]
        EB[環境 B]
        WS[(作業フォルダの保存領域)]
        ST[(環境の状態の保存領域)]
    end
    DK[サーバーの Docker]
    GR[セットのリポジトリ]
    NS[部署の NAS]
    BR --> CD
    PC --> SM
    CD --> PF
    CD --> EA
    CD --> EB
    PF --> DK
    PF --> GR
    PF --> EA
    PF --> EB
    PF --> SM
    SM --> WS
    EA --> WS
    EB --> WS
    EA --> ST
    EB --> ST
    EA --> NS
```

### 2-3. コンポーネント間のインターフェースとデータフロー

| 送り元 | 送り先 | 手段 | 内容 |
|---|---|---|---|
| ブラウザ | リバースプロキシ | HTTP（本番は HTTPS）、WebSocket | 基盤の画面と API、環境の画面、公開アプリ |
| リバースプロキシ | 基盤 | HTTP | 基盤の画面と API の中継。公開アプリと環境の画面への通信ごとの、ログインと権限と送り先の問い合わせ |
| リバースプロキシ | 環境 | HTTP、WebSocket | 環境の画面（ポート 3001）と、公開アプリ（登録されたポート）への中継。公開アプリへは署名付きの証明書をヘッダーに付ける |
| 基盤 | Docker | Docker Engine API（ソケット） | コンテナ、ネットワーク、NAS の保存領域の操作。環境と SMB サーバーの中でのコマンドの実行 |
| 基盤 | 環境の中の claudecodeui | HTTP | 利用者の登録、ログイン、API キーの作成、初回の案内の完了、最初の会話の開始、利用者の設定（画面の言語）の読み取りと書き込み |
| 基盤 | セットのリポジトリ | Git（HTTPS） | セットの取得、最新の版の確認 |
| 環境の中の `applab` | 基盤 | HTTP（環境専用のネットワークの中） | 持ち主が画面でできる操作の依頼（公開アプリ、開ける人、SMB 共有の権限、環境、セットの一覧、NAS のマウント、接続設定、パスワード、利用者の管理）。秘密は依頼の本文で送る |
| 利用者の PC | SMB サーバー | SMB（ポート 445） | 作業フォルダの読み書き |
| 環境 | NAS | SMB（Docker の保存領域として） | アプリ用フォルダの中のフォルダの読み書き |
| 公開アプリ | 基盤 | HTTP（基盤の画面用のポート） | 署名を確かめる公開鍵の取得 |

### 2-4. ネットワーク構成図

```mermaid
flowchart LR
    subgraph LAN[社内ネットワーク]
        BR[ブラウザと PC]
    end
    subgraph HOST[サーバーが公開するポート]
        P1[基盤の画面用のポート 1 つ]
        P2[公開アプリ用のポートの範囲 既定 20000 から 20099]
        P3[環境の画面用のポートの範囲 既定 21000 から 21299]
        P4[SMB 用のポート 445]
    end
    subgraph CORE[基盤用のネットワーク]
        CD[Caddy]
        PF[基盤]
        SM[Samba]
    end
    subgraph NA[環境 A 専用のネットワーク]
        EA[環境 A]
    end
    subgraph NB[環境 B 専用のネットワーク]
        EB[環境 B]
    end
    BR --> P1
    BR --> P2
    BR --> P3
    BR --> P4
    P1 --> CD
    P2 --> CD
    P3 --> CD
    P4 --> SM
    CD --- PF
    CD --- EA
    CD --- EB
    PF --- EA
    PF --- EB
```

- 環境ごとに専用の Docker ネットワークを 1 つ作り、その環境、Caddy、基盤の 3 つだけが入る。環境どうしは同じネットワークに居ないので、直接は通信できない。
- Docker ネットワークどうしの通信を止めない実行環境（開発用の Mac の OrbStack。送り元をネットワークのゲートウェイのアドレスに書き換えて届ける）でも環境どうしが通信できないよう、環境の起動スクリプトが、環境専用のネットワークの外とゲートウェイのアドレスからの新しい接続を捨てる（第 9 章）。環境の利用者は特権を持つので自分の環境のこの設定は外せるが、ほかの環境の側の設定は残る。
- 環境のコンテナは、サーバーのポートを 1 つも公開しない。公開アプリと環境の画面へは、Caddy を通る経路しか無い。
- 環境専用のネットワークのアドレスは、設定のアドレスの範囲（既定 `10.210.0.0/16`）を 16 個ずつ（`/28`）に区切って、環境ごとに 1 つ割り当てる。Docker の既定のアドレスの範囲はネットワークを 30 個ほどしか作れないため。
- 環境のコンテナには、サーバー自身を指す名前 `host.docker.internal` を登録する。E2E テストの mock モードで、AI の接続先を模擬するサーバーに届くようにするため。

## 3. データ設計

### 3-1. データモデル

DB は必要である。基盤を再起動しても、誰のどの環境か、どのアプリを誰に公開しているかを失わないため。製品は第 1 章で選んだ SQLite で、ファイルは基盤のデータ用の保存領域（`/data/applab.db`）に置く。環境の画面の言語は DB に持たず、環境の作成の受け付けから環境の用意の実行へ、処理の引数で渡す（基盤が作成の途中で起動し直すと、作成中の環境はエラーになり、言語を覚えておく必要が無いため）。

```mermaid
erDiagram
    users ||--o| connection_settings : has
    users ||--o{ environments : owns
    environments ||--o{ published_apps : has
    published_apps ||--o{ app_viewers : allows
    users ||--o{ app_viewers : is_allowed
    environments ||--o{ share_permissions : grants
    users ||--o{ share_permissions : is_granted
    environments ||--o{ nas_mounts : has
```

| DS-ID | データモデル | 内容 |
|---|---|---|
| `DS-SC-USERS-TABLE` | `users` テーブル | 利用者 |
| `DS-SC-CONNECTION-SETTINGS-TABLE` | `connection_settings` テーブル | 接続設定 |
| `DS-SC-ENVIRONMENTS-TABLE` | `environments` テーブル | 環境 |
| `DS-SC-PUBLISHED-APPS-TABLE` | `published_apps` テーブル | 公開アプリ |
| `DS-SC-APP-VIEWERS-TABLE` | `app_viewers` テーブル | 開ける人の指定 |
| `DS-SC-SHARE-PERMISSIONS-TABLE` | `share_permissions` テーブル | 共有の権限 |
| `DS-SC-NAS-MOUNTS-TABLE` | `nas_mounts` テーブル | NAS のマウント |
| `DS-SC-SETTINGS-FILE` | 設定ファイル | `config/settings.yaml` と `.env` の項目（第 9 章） |
| `DS-SC-SKILL-SET-ENTRY` | セットの定義 | 設定ファイルの中のセット 1 件分 |
| `DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT` | セットのリポジトリの中のファイルの置き方（作業フォルダには置かない） | 基盤が読む 2 つの場所 |
| `DS-SC-DOTENV-SECRETS` | 秘密を書く `.env` | `applab` が秘密を読むファイルの場所、形式、変数の名前 |
| `DS-SC-ENVIRONMENT-STORAGE` | 環境のデータの置き場所 | 保存領域の中のフォルダの構成 |
| `DS-SC-SIGNING-KEY-FILE` | 署名の鍵のファイル | 署名付きの証明書の鍵と、ログインのクッキーの鍵 |

**`users`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `username` | TEXT | NOT NULL、UNIQUE | 半角の英小文字、数字、ハイフンで 3〜30 文字。登録後は変えない |
| `display_name` | TEXT | NOT NULL | 1〜50 文字 |
| `password_hash` | TEXT | NOT NULL | argon2 のハッシュ。元の文字列は保存しない |
| `role` | TEXT | NOT NULL、`admin` か `user` | 役割 |
| `is_active` | BOOLEAN | NOT NULL、既定は真 | 有効かどうか |

**`connection_settings`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `user_id` | INTEGER | PK、`users.id` への FK | 利用者ごとに 1 組 |
| `ai_mode` | TEXT | NOT NULL、`endpoint` か `subscription` | AI の接続方式 |
| `ai_base_url` | TEXT | `endpoint` のとき NOT NULL | `http://` か `https://` で始まる |
| `ai_key` | TEXT | `endpoint` のとき NOT NULL | 1〜500 文字 |
| `ai_model` | TEXT | | 1〜100 文字。空なら Claude Code の既定 |
| `git_kind` | TEXT | `gitlab` か `github` か空 | Git の種類 |
| `git_host` | TEXT | Git の種類があるとき NOT NULL | ホスト名 |
| `git_token` | TEXT | Git の種類があるとき NOT NULL | 1〜500 文字 |
| `git_user_name` | TEXT | Git の種類があるとき NOT NULL | 1〜50 文字 |
| `git_user_email` | TEXT | Git の種類があるとき NOT NULL | メールアドレスの形式 |

AI のキーと Git のアクセストークンは、環境に渡すために元の値のまま保存する。DB のファイルは基盤のコンテナだけが読める保存領域に置く。API の応答では末尾 4 文字だけを返す。

**`environments`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `owner_id` | INTEGER | NOT NULL、`users.id` への FK | 持ち主 |
| `name` | TEXT | NOT NULL、`owner_id` との組で UNIQUE | 半角の英小文字、数字、ハイフンで 3〜30 文字 |
| `set_name` | TEXT | | 作成時に選んだセットの名前 |
| `set_version` | TEXT | セットを選んだとき NOT NULL | 取り込んだコミットの識別子（英数字 40 文字）。取り込みが終わるまでと、取り込みに失敗した環境は、仮の値 `pending` が入り、新しい版の確認の対象にしない |
| `state` | TEXT | NOT NULL、`creating`・`running`・`stopped`・`error` | 作成中、稼働中、停止中、エラー |
| `error_message` | TEXT | | エラーの理由（例: セットを取得できませんでした） |
| `busy_operation` | TEXT | | 実行中の操作の名前。空なら操作を受け付けられる |
| `warning_first_conversation` | BOOLEAN | NOT NULL、既定は偽 | 最初の会話を開始できなかった |
| `warning_nas` | BOOLEAN | NOT NULL、既定は偽 | NAS に接続できなかった |
| `warning_docker` | BOOLEAN | NOT NULL、既定は偽 | 入れ子の Docker を起動できなかった |
| `screen_port` | INTEGER | NOT NULL、UNIQUE | 環境の画面用のポート番号 |
| `subnet_index` | INTEGER | NOT NULL、UNIQUE | 環境専用のネットワークのアドレスの区画の番号 |
| `internal_token` | TEXT | NOT NULL、UNIQUE | 環境の中の `applab` が基盤に名乗るための合言葉（基盤が乱数で作る） |
| `ui_password` | TEXT | | 基盤が claudecodeui に登録した利用者のパスワード（基盤が乱数で作る） |

要件のデータ項目「警告」は、3 つの真偽のカラムで持ち、画面には要件の文言で表示する。

**`published_apps`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `environment_id` | INTEGER | NOT NULL、`environments.id` への FK（環境の削除で一緒に削除） | |
| `name` | TEXT | NOT NULL、`environment_id` との組で UNIQUE | 半角の英小文字、数字、ハイフンで 3〜30 文字 |
| `internal_port` | INTEGER | NOT NULL、`environment_id` との組で UNIQUE | 1024〜65535 |
| `public_port` | INTEGER | NOT NULL、UNIQUE | 公開用のポートの範囲の中 |
| `visibility` | TEXT | NOT NULL、`all` か `specified`、既定は `specified` | 開ける人の範囲 |

**`app_viewers`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `app_id` | INTEGER | PK の一部、`published_apps.id` への FK（公開アプリの削除で一緒に削除） | |
| `user_id` | INTEGER | PK の一部、`users.id` への FK | 持ち主の行は登録のときに作り、外せない |

**`share_permissions`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `environment_id` | INTEGER | PK の一部、`environments.id` への FK（環境の削除で一緒に削除） | |
| `user_id` | INTEGER | PK の一部、`users.id` への FK | 持ち主の行は環境の作成のときに作り、外せず、常に読み書き |
| `permission` | TEXT | NOT NULL、`read` か `write` | 読み取りだけ、読み書き |

**`nas_mounts`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `environment_id` | INTEGER | NOT NULL、`environments.id` への FK（環境の削除で一緒に削除） | |
| `nas_path` | TEXT | NOT NULL | アプリ用フォルダからの相対パス。1〜200 文字 |
| `target_path` | TEXT | NOT NULL、`environment_id` との組で UNIQUE | `/mnt/nas/` の下。1〜200 文字 |
| `read_only` | BOOLEAN | NOT NULL | 読み取りだけかどうか |

**セットの定義**（設定ファイル `config/settings.yaml` の `skill_sets` の 1 件）

| 項目 | 必須 | 内容 |
|---|---|---|
| `name` | ○ | 1〜30 文字。重複不可 |
| `description` | | 1〜200 文字 |
| `url` | ○ | リポジトリの URL。`http://` か `https://` で始まる |
| `branch` | | 1〜100 文字。空ならリポジトリの既定 |
| `token_env` | | アクセストークンを入れた環境変数の名前。トークンの値そのものは `.env` に書く |

**セットのリポジトリの中のファイルの置き方**

| リポジトリの中の場所 | 配置先 | 無いとき |
|---|---|---|
| `claude/` の中身 | 環境の `/home/node/.claude/` | 飛ばす |
| `first-prompt.md` | 配置しない。中身を最初の指示文として使う | 最初の会話を始めない |

リポジトリにほかのファイルやフォルダ（`workspace/` を含む）があっても読まない。環境を作った直後の作業フォルダは空になる（既存のリポジトリを作業フォルダに clone できるようにするため）。

**秘密を書く `.env`**

| 項目 | 内容 |
|---|---|
| 場所 | `applab` を実行したフォルダが入っている Git リポジトリの最上位のフォルダの `.env`。作業フォルダそのものをアプリの Git リポジトリにするので、通常は `/workspace/.env` |
| 形式 | 1 行に 1 つ、`名前=値`。空の行と `#` で始まる行は読み飛ばす。名前と値の前後の空白は取り除く。値の全体が `"` か `'` で囲まれていれば、囲みを取り除く。最初の `=` より後ろをすべて値とする |
| 変数の名前 | `APPLAB_AI_KEY`（AI のキー）、`APPLAB_GIT_TOKEN`（Git のアクセストークン）、`APPLAB_CURRENT_PASSWORD`（今のパスワード）、`APPLAB_NEW_PASSWORD`（新しいパスワード）、`APPLAB_TEMP_PASSWORD`（仮のパスワード） |
| 書き換え | `applab` は `.env` を書き換えない。秘密は持ち主が消すまで残る |
| 見え方 | SMB 共有では、どのフォルダの `.env` も一覧に出ず、開けない（第 9 章の SMB サーバーのイメージ）。環境の中の claudecodeui、AI、アプリからは読み書きできる |

**エンティティごとの操作の経路**

| エンティティ | 画面からの操作（画面の API） | コマンドからの操作（環境の中のコマンド専用の API） | 業務の処理 |
|---|---|---|---|
| 利用者 | 利用者の管理 API、認証 API（パスワードの変更） | 一覧、登録、無効化、有効化、パスワードの再設定（持ち主が管理者のときだけ）、自分のパスワードの変更 | UserService |
| 接続設定 | 接続設定 API | 表示、AI の接続方式の変更、Git の接続先の変更 | ConnectionSettingsService |
| 環境 | 環境 API | 一覧、詳細、作成、停止、再開、削除の前の確認、削除 | EnvironmentService |
| 公開アプリ | 公開アプリ API | 一覧、登録、取り下げ、開ける人の範囲の切り替え | PublishedAppService |
| 開ける人の指定 | 公開アプリ API | 一覧、追加、削除 | PublishedAppService |
| 共有の権限 | 共有の権限 API | 一覧（接続先を含む）、追加と変更、削除 | ShareService |
| NAS のマウント | 環境 API（詳細の一覧） | 一覧、追加、解除 | NasMountService |
| セット | 環境 API（セットの一覧） | 一覧 | SkillSetService |

**環境のデータの置き場所**

| 保存領域 | 中のフォルダ | 環境の中で見える場所 | 内容 |
|---|---|---|---|
| 作業フォルダの保存領域（`applab-workspaces`） | `環境の番号/` | `/workspace` | 作業フォルダ。SMB サーバーからも同じフォルダを開く |
| 環境の状態の保存領域（`applab-env-state`） | `環境の番号/home/` | `/home/node` | Claude Code と claudecodeui の設定、会話の記録、ログインの情報 |
| 環境の状態の保存領域（`applab-env-state`） | `環境の番号/docker/` | `/var/lib/docker` | 入れ子の Docker のイメージ、コンテナ、ボリューム |

環境のコンテナには、保存領域の中のその環境のフォルダだけをマウントする。コンテナを停止しても作り直しても、フォルダは残る。環境を削除するときに、基盤がフォルダを消す。

**署名の鍵のファイル**（基盤のデータ用の保存領域）

| ファイル | 内容 | 作る時機 |
|---|---|---|
| `/data/identity_key.pem` | 署名付きの証明書に署名する RSA 2048 ビットの秘密鍵 | 基盤の初回の起動 |
| `/data/session_secret` | ログインのクッキーに署名する 32 バイトの乱数 | 基盤の初回の起動 |

### 3-2. トランザクションと排他制御

| 操作 | トランザクションの範囲 | ロールバックの条件 | 排他制御 |
|---|---|---|---|
| 環境の作成の受け付け | 数の上限の確認、名前の重複の確認、画面用のポートとアドレスの区画の割り当て、環境と持ち主の共有の権限の行の追加 | どれかの確認に失敗したとき、または一意制約に違反したとき | 一意制約による楽観的な方式。ポートか区画が同時の作成と重なったら、割り当てからやり直す（3 回まで）。件数が少なく、重なりがまれなため |
| 環境への操作（停止、再開、削除、作り直し）の開始 | 「実行中の操作が空なら、操作の名前を書く」を 1 つの更新文で行う | 更新できた行が 0 件なら、操作を始めずに断る | 悲観的な方式（環境の行を操作の間ふさぐ）。Docker の操作は数十秒かかり、重なると環境が壊れるため |
| 環境の削除の完了 | 環境の行の削除と、それに伴う公開アプリ、開ける人の指定、共有の権限、NAS のマウントの行の削除 | Docker と SMB サーバーの片付けに失敗したときは、行を消さずに状態をエラーにする（もう一度削除できる） | 上の操作の開始と同じ |
| 公開アプリの登録 | 数の上限の確認、名前とポートの重複の確認、公開用のポートの割り当て、公開アプリと持ち主の開ける人の行の追加 | どれかの確認に失敗したとき、または一意制約に違反したとき | 一意制約による楽観的な方式。同時の登録でポートが重なったら、割り当てからやり直す（3 回まで） |
| 利用者の無効化 | 有効かどうかの更新 | 更新に失敗したとき | 無い。その人の環境の停止は、更新のあとに環境ごとの操作として行う |

環境の中のコマンドからの操作は画面と同じ業務の処理を呼ぶので、トランザクションの範囲と排他制御（環境への操作の重なりの拒否、公開用のポートの割り当てのやり直し）は、画面とコマンドのどちらから来ても同じになる。

### 3-3. 状態遷移

状態は `environments.state` の値で持つ。

```mermaid
stateDiagram-v2
    [*] --> creating: 作成を受け付ける
    creating --> running: 作成の処理が終わる
    creating --> error: 作成の処理が失敗する
    running --> stopped: 停止する
    stopped --> creating: 再開を受け付ける
    running --> creating: 作り直しを受け付ける
    running --> [*]: 削除する
    stopped --> [*]: 削除する
    error --> [*]: 削除する
```

再開は、コンテナを作り直して起動する（接続設定の変更と、NAS と入れ子の Docker のつなぎ直しを反映するため）。再開の処理の間は `creating` とし、画面には「作成中」と表示する。要件の「停止中から稼働中」の遷移は、この処理が終わった時点で成り立つ。環境の中のコマンドからの停止、再開、削除も同じ遷移になる。

| DS-ID | 遷移を行う処理 | 遷移 |
|---|---|---|
| `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE` | 環境の作成の受け付け（環境の画面の言語を受け取り、環境の用意の実行に渡す） | 無い状態から `creating` |
| `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE` | 環境の用意の実行（作成、再開、作り直しに共通。初回の作成で環境の画面の言語を書き込む） | `creating` から `running`。失敗したら `error` |
| `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の停止（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから止める） | `running` から `stopped` |
| `DS-FN-RESUME-ENVIRONMENT` | 環境の再開 | `stopped` から `creating`（続けて環境の用意の実行） |
| `DS-FN-RECREATE-ENVIRONMENT` | 環境の作り直し（NAS のマウントの追加と解除から呼ぶ） | `running` から `creating`（続けて環境の用意の実行） |
| `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の削除（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから消す） | `running`・`stopped`・`error` から無くなる |

許されない遷移（例: 停止中の環境の停止、作成中の環境の削除）を求められたら、操作を始めずに、状態の不一致のエラー（HTTP 409、文言は「ほかの操作を実行中です」）を返す。画面は、その状態でできない操作のボタンを出さない。

## 4. アーキテクチャ設計

### 4-1. 外部設計

#### 画面（GUI）

| DS-ID | 画面 | パス | 要素と機能 |
|---|---|---|---|
| `DS-IF-LOGIN-SCREEN` | ログイン画面 | `/login` | ユーザー名とパスワードの入力欄、ログインのボタン。成功したら、URL の `next` に戻り先があればそこへ、無ければ環境の一覧画面へ進む |
| `DS-IF-ENVIRONMENT-LIST-SCREEN` | 環境の一覧画面 | `/environments` | 基盤からの連絡（1 件以上あるときだけ）、環境の一覧（名前、セットの名前、新しい版の知らせ、状態、公開アプリの数）、環境ごとの開く・詳細・停止・再開・削除のボタン、環境を作るボタン、個人設定とログアウトと利用者の管理（管理者だけ）への入口。削除は確認の画面を出し、Git に保管していない変更の知らせを表示して、環境の名前の入力を求める。作成中か操作の実行中の環境があるあいだは 3 秒ごとに一覧を取り直す。取り直しに失敗しても、3 秒後にもう一度試す |
| `DS-IF-ENVIRONMENT-CREATE-SCREEN` | 環境の作成画面 | `/environments/new` | 名前の入力欄、セットの選択（「選ばない」を含む。名前と説明を表示）、作れる残りの数、作成のボタン |
| `DS-IF-ENVIRONMENT-DETAIL-SCREEN` | 環境の詳細画面 | `/environments/:id` | 警告（最初の会話、NAS の接続、入れ子の Docker）、公開アプリの一覧（名前、ポート番号、URL、開ける人の範囲と開ける人）と登録・取り下げ・範囲の切り替え・開ける人の追加と削除、SMB 共有の接続先と権限の一覧・追加・変更・削除、NAS のマウントの一覧（表示だけ） |
| `DS-IF-PERSONAL-SETTINGS-SCREEN` | 個人設定画面 | `/settings` | AI の接続方式の選択、接続先の URL・キー・モデル名、Git の種類・ホスト名・アクセストークン・名前・メールアドレス、保存のボタン、パスワードの変更（今のパスワードと新しいパスワード） |
| `DS-IF-USER-ADMIN-SCREEN` | 利用者の管理画面 | `/users` | 利用者の一覧（ユーザー名、表示名、役割、有効か無効か）、登録の入力欄（ユーザー名、表示名、仮のパスワード、管理者かどうか）、無効化・有効化・パスワードの再設定のボタン。管理者でない利用者が開いたら、環境の一覧画面へ戻す |

画面のテンプレートとスタイルは各画面の Vue のファイルに含める。環境の作成画面からの作成の依頼には、ブラウザが希望する言語（HTTP の `Accept-Language`）がブラウザによって自動で付く。

```mermaid
flowchart TD
    LOGIN[ログイン画面] --> LIST[環境の一覧画面]
    LIST --> CREATE[環境の作成画面]
    CREATE --> LIST
    LIST --> DETAIL[環境の詳細画面]
    LIST --> ENV[環境の画面 claudecodeui 別のタブ]
    LIST --> SETTINGS[個人設定画面]
    LIST --> USERS[利用者の管理画面]
    GATE[公開アプリの URL] --> LOGIN
    LOGIN --> APP[公開アプリ]
```

モックアップ（環境の一覧画面）:

```
+--------------------------------------------------------------------------+
| AI アプリ開発環境                    山田 太郎 | 個人設定 | 利用者の管理 | ログアウト |
+--------------------------------------------------------------------------+
| [連絡] 12/5 18:00-19:00 はメンテナンスのため停止します                     |
+--------------------------------------------------------------------------+
| 環境                                                    [環境を作る]     |
| 名前        セット  状態    公開アプリ                                   |
| stock-list  isdd    稼働中  1    [開く] [詳細] [停止] [削除]             |
|   セットに新しい版があります。使うには環境を作り直してください           |
| sales-memo  -       停止中  0    [詳細] [再開] [削除]                    |
+--------------------------------------------------------------------------+
```

モックアップ（環境の詳細画面）:

```
+--------------------------------------------------------------------------+
| 環境 stock-list（稼働中）                                                |
| [警告] NAS に接続できませんでした                                        |
+--------------------------------------------------------------------------+
| 公開アプリ                                                               |
| 名前 [            ] ポート番号 [     ] [登録]                            |
| stock-viewer  8000  http://サーバー:20001/                [取り下げ]     |
|   開ける人: (o) 指定した人だけ ( ) 登録者全員                            |
|   yamada-t（持ち主）  sato-k [外す]   ユーザー名 [        ] [足す]       |
+--------------------------------------------------------------------------+
| SMB 共有   接続先: \\サーバー\yamada-t-stock-list                         |
| yamada-t（持ち主） 読み書き                                              |
| sato-k   [読み取りだけ v] [外す]   ユーザー名 [      ] [読み書き v] [足す]|
+--------------------------------------------------------------------------+
| NAS のマウント                                                           |
| stock/2026  ->  /mnt/nas/stock  読み書き                                 |
+--------------------------------------------------------------------------+
```

#### コマンド（CUI）

| DS-ID | コマンド | 使う人と場所 | 内容 |
|---|---|---|---|
| `DS-IF-SETTINGS-COMMAND` | `applab <まとまり> <操作> [引数] [オプション]`（下の表） | 環境の中の AI と利用者 | 持ち主が基盤の画面でできる操作を、持ち主の立場で基盤に頼む |
| `DS-IF-ADMIN-CLI` | `python -m applab.cli list`、`python -m applab.cli stop <持ち主> <環境の名前>`、`python -m applab.cli delete <持ち主> <環境の名前>` | サーバーを管理する人。基盤のコンテナの中で実行する | すべての利用者の環境の一覧（持ち主、名前、状態）、停止、削除 |

`applab` の操作の一覧（引数、標準出力の形）。出力の文言は要件定義書 3 章の「コマンドの仕様」の表のとおり。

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

パスの接頭辞は `/api`。入出力は JSON。ログインが要る API は、ログインのクッキーが無いか無効なら 401 を返す。

| DS-ID | API | パスとメソッド | 用途 |
|---|---|---|---|
| `DS-IF-AUTH-API` | 認証 | `POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/auth/me`、`PUT /api/auth/password` | ログイン、ログアウト、自分の情報の取得、自分のパスワードの変更 |
| `DS-IF-USER-API` | 利用者の管理 | `GET /api/users`、`POST /api/users`、`POST /api/users/{id}/disable`、`POST /api/users/{id}/enable`、`POST /api/users/{id}/reset-password` | 管理者による一覧、登録、無効化、有効化、パスワードの再設定 |
| `DS-IF-CONNECTION-SETTINGS-API` | 接続設定 | `GET /api/connection-settings`、`PUT /api/connection-settings` | 本人の接続設定の取得と保存 |
| `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` | 環境 | `GET /api/announcements`、`GET /api/skill-sets`、`GET /api/environments`、`POST /api/environments`、`GET /api/environments/{id}`、`POST /api/environments/{id}/stop`、`POST /api/environments/{id}/resume`、`GET /api/environments/{id}/unsaved-changes`、`DELETE /api/environments/{id}` | 連絡の一覧、セットの一覧と作れる残りの数、環境の一覧・作成（ブラウザが希望する言語を受け取る）・詳細・停止・再開、削除の前の確認、削除 |
| `DS-IF-PUBLISHED-APP-API` | 公開アプリ | `POST /api/environments/{id}/apps`、`DELETE /api/apps/{id}`、`PUT /api/apps/{id}/visibility`、`POST /api/apps/{id}/viewers`、`DELETE /api/apps/{id}/viewers/{username}` | 登録、取り下げ、開ける人の範囲の切り替え、開ける人の追加と削除 |
| `DS-IF-SHARE-PERMISSION-API` | 共有の権限 | `PUT /api/environments/{id}/share-permissions/{username}`、`DELETE /api/environments/{id}/share-permissions/{username}` | 権限の追加と変更、削除 |
| `DS-IF-SIGNING-KEY-API` | 署名を確かめる公開鍵の配布 | `GET /api/signing-keys` | 公開アプリが、署名付きの証明書を確かめる公開鍵の一覧（JWK Set の形式）を取得する。ログインは要らない |
| `DS-IF-GATE-API` | 関門の判定（Caddy 専用） | `GET /gate/app`、`GET /gate/env`、`GET /gate/env-enter` | 公開アプリと環境の画面への通信ごとの判定と、環境の画面に入るためのページ |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API` | 環境の中のコマンド専用の API | 下の表 | `applab` からの依頼を、持ち主の立場で受け付ける |

環境の中のコマンド専用の API の一覧。どれも、ヘッダー `X-Applab-Env-Token` に環境の合言葉を付ける。対象の環境を選ぶ操作は、クエリの `env` に環境の名前を付ける（空なら、合言葉の環境が対象）。入出力は JSON。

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
| `GET /internal/nas-mounts?env=`、`POST /internal/nas-mounts?env=`、`DELETE /internal/nas-mounts?env=` | NAS のマウントの一覧、追加、解除（本文とクエリは下のインターフェース仕様の「環境の中のコマンド専用の API（NAS のマウント）」） | NasMountService |
| `GET /internal/connection-settings` | 接続設定（キーとトークンは伏せ字） | ConnectionSettingsService |
| `PUT /internal/connection-settings/ai` | AI の接続方式の変更（方式、URL、キー、モデル名） | SettingsCommandService（接続設定の一部の変更） |
| `PUT /internal/connection-settings/git` | Git の接続先の変更（種類、ホスト名、アクセストークン、名前、メールアドレス） | SettingsCommandService（接続設定の一部の変更） |
| `PUT /internal/password` | 自分のパスワードの変更（今のパスワード、新しいパスワード） | UserService |
| `GET /internal/users` | 利用者の一覧 | UserService |
| `POST /internal/users` | 利用者の登録（ユーザー名、表示名、仮のパスワード、管理者かどうか） | UserService |
| `POST /internal/users/{ユーザー名}/disable`、`POST /internal/users/{ユーザー名}/enable`、`POST /internal/users/{ユーザー名}/reset-password` | 利用者の無効化、有効化、パスワードの再設定（仮のパスワード） | UserService |

帳票・出力ファイルは無い。

#### インターフェース仕様

共通のエラーの形: API は、エラーのとき `{"code": 種類, "message": 利用者に見せる文言, "field": 入力欄の名前（入力の誤りのときだけ）}` を返す。画面は、`field` があれば入力欄の下に、無ければ画面の上に `message` を表示する。

| インターフェース | 入力とバリデーション | 出力 | エラー仕様 |
|---|---|---|---|
| 認証 API（ログイン） | ユーザー名、パスワード（どちらも必須） | ログインのクッキー（有効時間 12 時間）と、自分の情報（ユーザー名、表示名、役割） | ユーザー名が無い、パスワードが違う、無効化されている、のどれでも 401「ユーザー名またはパスワードが違います」。回数によるロックはしない |
| 認証 API（パスワードの変更） | 今のパスワード、新しいパスワード（8 文字以上） | 成功。SMB サーバーのパスワードも同じ値に変える | 今のパスワードが違えば 400「今のパスワードが違います」。8 文字未満なら 400「パスワードは 8 文字以上にしてください」 |
| 利用者の管理 API | ユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字）、表示名（1〜50 文字）、仮のパスワード（8 文字以上）、管理者かどうか | 利用者の一覧、登録した利用者 | 管理者でなければ 403。ユーザー名の重複は 400「そのユーザー名は使われています」。形式の違反は 400 と理由。自分自身の無効化は 400「自分自身は無効化できません」 |
| 接続設定 API | データ設計の `connection_settings` の制約のとおり。キーとトークンは、空で送られたら登録済みの値を変えない | 登録済みの内容。キーとトークンは末尾 4 文字だけ（4 文字以下なら伏せ字だけ） | 形式の違反は 400 と理由 |
| 環境 API（作成） | 名前（半角の英小文字、数字、ハイフンで 3〜30 文字）、セットの名前（設定ファイルにあるもの。空でもよい）、ブラウザが希望する言語（`Accept-Language` ヘッダー。無くてもよい。環境の画面の言語は 4-2 の「環境の画面の言語の決め方」で決める） | 作成中の環境。用意の処理は裏で進む | 名前の形式の違反は 400 と理由。同じ持ち主の中の重複は 400「その名前の環境があります」。数の上限は 400「環境は N つまでです。不要な環境を削除してください」（N は設定の値）。AI の接続方式が未選択なら 400「個人設定で AI の接続方式を選んでください」。画面用のポートの空きが無ければ 400「環境の画面用のポートに空きがありません」。言語の値は誤りとして扱わない |
| 環境 API（一覧と詳細） | なし | 自分の環境だけ。一覧は、名前、セットの名前、新しい版があるか、状態、エラーの理由、公開アプリの数、環境の画面の URL。詳細は、加えて警告、公開アプリと開ける人、SMB 共有の接続先と権限、NAS のマウント | 持ち主でない環境は 403「この環境を操作する権限がありません」 |
| 環境 API（停止、再開） | なし | 受け付けた環境 | 持ち主でなければ 403。ほかの操作を実行中か、その状態でできない操作なら 409「ほかの操作を実行中です」 |
| 環境 API（削除の前の確認） | なし | `unsaved`（Git に保管していない変更がある）、`clean`（無い）、`unknown`（稼働中でないので調べられない）のどれか | 持ち主でなければ 403 |
| 環境 API（削除） | 確認のために入力された環境の名前 | 成功 | 名前が一致しなければ 400「環境の名前が違います」。持ち主でなければ 403。ほかの操作を実行中なら 409 |
| 公開アプリ API（登録） | 名前（半角の英小文字、数字、ハイフンで 3〜30 文字）、ポート番号（1024〜65535） | 公開アプリと URL。開ける人の範囲は「指定した人だけ」、開ける人は持ち主だけで始まる | 形式の違反、同じ環境の中の名前かポート番号の重複は 400 と理由。数の上限は 400「公開アプリは N 個までです」。公開用のポートの空きが無ければ 400「公開用のポートに空きがありません」。持ち主でなければ 403 |
| 公開アプリ API（開ける人） | 開ける人の範囲（`all` か `specified`）、足す人または外す人のユーザー名 | 更新後の公開アプリ | 登録されていないか無効なユーザー名は 400「その利用者は登録されていません」。持ち主を外そうとしたら 400「持ち主は外せません」。持ち主でなければ 403 |
| 共有の権限 API | ユーザー名、権限（`read` か `write`） | 更新後の権限の一覧 | 登録されていないか無効なユーザー名は 400「その利用者は登録されていません」。持ち主の変更と削除は 400「持ち主の権限は変えられません」。持ち主でなければ 403 |
| 署名を確かめる公開鍵の配布 API | なし | 公開鍵の一覧（鍵の識別子、種類、RSA の公開鍵の値） | 無い |
| 関門の判定 API（公開アプリ） | Caddy が受けたポート番号、利用者のクッキー | 通してよいとき 200 と 2 つのヘッダー（送り先、署名付きの証明書） | ログインしていなければ、ログイン画面への案内（302。戻り先に元の URL を付ける）。公開アプリの登録が無いポートは 404「このアプリは公開されていません」。開ける人に入っていなければ 403「このアプリを開く権限がありません」。環境が稼働中でなければ 503「アプリは現在動いていません」 |
| 関門の判定 API（環境の画面） | Caddy が受けたポート番号、利用者のクッキー、通信の `Origin` ヘッダー | 通してよいとき 200 と送り先のヘッダー | ログインしていなければログイン画面への案内。持ち主でなければ 403「この環境を操作する権限がありません」。環境が稼働中でなければ 503「環境は現在動いていません」。`Origin` ヘッダーがあり、その環境の画面の URL と違えば 403 |
| 関門の判定 API（環境の画面に入るページ） | 判定を通った持ち主の通信 | 小さな HTML。claudecodeui の画面のトークンをブラウザーの保存領域に入れ、「入った」ことを示すクッキー（有効時間 1 時間）を付けて、環境の画面の先頭へ移る | claudecodeui にログインできなければ 502「環境の画面を開けませんでした」 |
| 環境の中のコマンド専用の API（共通） | 環境の合言葉（ヘッダー）。合言葉の環境の持ち主が有効な利用者であること。`env` があれば、持ち主の環境の名前であること | 各操作の出力は、対応する画面の API と同じ項目 | 合言葉が違うか、持ち主が無効なら 401「環境の合言葉が違います」。`env` が持ち主の環境に無ければ 404「その環境はありません」。公開アプリの名前が対象の環境に無ければ 400「その公開アプリはありません」。利用者の管理の操作で、持ち主が管理者でなければ 403「この操作は管理者だけができます」。操作の対象のユーザー名が登録されていなければ 404「その利用者は登録されていません」。ほかは、呼んだ業務の処理のエラー（画面の API と同じ種類と文言）をそのまま返す |
| 環境の中のコマンド専用の API（NAS のマウント） | 対象の環境（クエリの `env`）。追加は、NAS 側のフォルダ、マウント先、読み取りだけかどうか | 一覧は登録済みのマウント。追加と解除は受け付けの結果 | 共通の行のエラーに加えて、NAS 側のフォルダが相対パスでない、`..` や `.` の区切りを含む、1〜200 文字でないときは 400「アプリ用フォルダの外は指定できません」。マウント先が `/mnt/nas/` の下でない、使える文字（英数字、`.`、`_`、`-`、`/`）以外を含む、1〜200 文字でないときは 400「マウント先は /mnt/nas/ の下にしてください」。同じマウント先があれば 400「そのマウント先は使われています」。6 件目は 400「マウントは 5 件までです」。解除で、そのマウントが無ければ 400「そのマウントはありません」。ほかの操作を実行中か稼働中でなければ 409「ほかの操作を実行中です」 |
| 環境の中のコマンド専用の API（AI の接続方式の変更） | 方式（`endpoint` か `subscription`）。`endpoint` のときは URL、キー（必須）、モデル名（空なら Claude Code の既定） | 変更後の接続設定（伏せ字） | 接続設定 API と同じ（URL の形式違い、キーの長さ） |
| 環境の中のコマンド専用の API（Git の接続先の変更） | 種類（`gitlab`、`github`、`none`）。`gitlab` と `github` のときは、ホスト名、アクセストークン（必須）、名前、メールアドレス | 変更後の接続設定（伏せ字） | 接続設定 API と同じ（ホスト名、メールアドレスの形式違いなど）。AI の接続方式が未登録なら、接続設定 API と同じ「AI の接続方式を選んでください」 |
| 環境の中のコマンド専用の API（環境の停止と削除） | 対象 | 受け付けた環境 | 環境 API と同じ（409「ほかの操作を実行中です」）。対象が合言葉の環境なら、応答を返してから始める（4-2） |
| `applab` コマンド（共通） | 引数の数と形が 4-1 の一覧に合わなければ、使い方（操作の一覧）を標準エラー出力に出して終了コード 1。秘密が要る操作は、基盤に依頼する前に 4-2 の「秘密の読み取り」を行う | 4-1 の一覧のとおり。一覧の項目はタブで区切る。パスワードと仮のパスワードはどの出力にも出さない。キーとアクセストークンは基盤が伏せ字にした値だけを出す | 成功は終了コード 0。API がエラーを返したら、その文言を標準エラー出力に出して終了コード 1。基盤に届かなければ（30 秒で打ち切る）「基盤に接続できません」を標準エラー出力に出して終了コード 1。秘密の読み取りのエラーは 4-2 の文言を標準エラー出力に出して終了コード 1 |
| 管理用のコマンド | 持ち主のユーザー名と環境の名前 | `list` は 1 行に 1 件、持ち主、名前、状態。`stop` と `delete` は結果を 1 行 | 環境が無ければ標準エラー出力に「その環境はありません」を出して終了コード 1。ほかの操作を実行中なら「ほかの操作を実行中です」で終了コード 1 |

業務ルールとバリデーションの対応:

| 業務ルール | 現れる場所 |
|---|---|
| 環境の数の上限 | 環境 API（作成） |
| 持ち主だけの操作 | 環境 API、公開アプリ API、共有の権限 API、関門の判定 API（環境の画面）、環境の中のコマンド専用の API（環境の合言葉から割り出した持ち主の環境だけを操作できる） |
| 公開アプリの数とポートの上限 | 公開アプリ API（登録） |
| NAS のマウントの範囲 | 環境の中のコマンド専用の API（NAS のマウント） |
| NAS に接続できないときの扱い | 環境の用意の実行（4-2） |
| 入れ子の Docker を起動できないときの扱い | 環境の用意の実行（4-2） |
| 削除の前の未保管の知らせ | 環境 API（削除の前の確認） |
| 同時の操作の扱い | 環境 API（停止、再開、削除）、環境の中のコマンド専用の API（環境の停止、再開、削除、NAS のマウント） |
| 無効化された利用者の扱い | 認証 API（ログイン）、利用者の管理 API（無効化）、関門の判定 API、環境の中のコマンド専用の API（持ち主が無効なら断る） |
| コマンドの立場と規則 | 環境の中のコマンド専用の API（合言葉から持ち主を割り出し、持ち主の環境だけを名前で選ぶ。中は画面の API と同じ業務の処理） |
| 戻せない操作の確認 | `applab` コマンド（`env delete` と `user disable` の `--yes`） |
| 秘密の読み取り | `applab` コマンド（4-2 の「秘密の読み取り」） |
| 1 つの環境に 1 つのアプリ | 共通のスキルの文書（基盤は検査しない） |

#### 外部システム連携

外部連携先は、`external/[連携先]/src` の連携ライブラリを通して呼ぶ。基盤の本体から、Docker、HTTP、git を直接は呼ばない。

連携ライブラリの採否（承認日はすべて 2026-11-28。比較表は各 `external/[連携先]/docs/research.md` の 7）:

| 連携先 | 採否 | 理由 |
|---|---|---|
| Docker | 既存ライブラリ docker（docker-py）7.2.0 と types-docker を使い、その上に薄い包みを置く | Docker 社の配下で、必要な操作に対応している。リリースの間隔が長いので版を固定する |
| claudecodeui | 既存のライブラリが無いので、httpx 0.29.0 の上に独自の薄い包みを作る（2026-11-29 に、同じ包みに利用者の設定の読み書きを足した） | テスト用の差し替えの仕組みが httpx の本体にある。問題が出たら 0.28.1 に戻す |
| NAS | SMB のライブラリは使わない。docker（docker-py）で Docker の保存領域（種類は `cifs`）を作る薄い包みにする | 接続テストで確認済みの方法で、認証情報が環境の中に入らない |
| セットのリポジトリ | ライブラリは使わず、git コマンドを呼び出す薄い包みを作る | 公式の道具で動きが最も確か。GitPython はメンテナンスモードでセキュリティ勧告が多い |

| DS-ID | 連携先 | 操作 | 対応する相手の操作 | 内容 |
|---|---|---|---|---|
| `DS-IF-DOCKER-CREATE-CONTAINER` | Docker | コンテナの作成 | `POST /containers/create` | イメージ、名前、環境変数、マウント、ネットワーク、特権、メモリと CPU の上限、再起動の方針、追加のホスト名を指定して作る |
| `DS-IF-DOCKER-START-CONTAINER` | Docker | コンテナの起動 | `POST /containers/{id}/start` | |
| `DS-IF-DOCKER-STOP-CONTAINER` | Docker | コンテナの停止 | `POST /containers/{id}/stop` | 待つ秒数を指定する |
| `DS-IF-DOCKER-REMOVE-CONTAINER` | Docker | コンテナの削除 | `DELETE /containers/{id}` | 無ければ何もしない |
| `DS-IF-DOCKER-INSPECT-CONTAINER` | Docker | コンテナの状態の取得 | `GET /containers/{id}/json` | 動いているかどうか。無ければ「無い」を返す |
| `DS-IF-DOCKER-EXEC-IN-CONTAINER` | Docker | コンテナの中でのコマンドの実行 | `POST /containers/{id}/exec` | コマンド、実行する利用者、渡す環境変数を指定し、終了コードと出力を返す |
| `DS-IF-DOCKER-CREATE-NETWORK` | Docker | ネットワークの作成 | `POST /networks/create` | 名前とアドレスの範囲を指定する |
| `DS-IF-DOCKER-REMOVE-NETWORK` | Docker | ネットワークの削除 | `DELETE /networks/{id}` | 無ければ何もしない |
| `DS-IF-DOCKER-CONNECT-NETWORK` | Docker | コンテナをネットワークにつなぐ | `POST /networks/{id}/connect` | 別名を指定できる |
| `DS-IF-DOCKER-DISCONNECT-NETWORK` | Docker | コンテナをネットワークから外す | `POST /networks/{id}/disconnect` | |
| `DS-IF-CCUI-GET-AUTH-STATUS` | claudecodeui | 認証の状態の取得 | `GET /api/auth/status` | 起動の完了の確認と、1 人目の利用者の登録が要るかの確認 |
| `DS-IF-CCUI-REGISTER-USER` | claudecodeui | 利用者の登録 | `POST /api/auth/register` | 画面のトークンを返す |
| `DS-IF-CCUI-LOGIN` | claudecodeui | ログイン | `POST /api/auth/login` | 画面のトークンを返す |
| `DS-IF-CCUI-CREATE-API-KEY` | claudecodeui | API キーの作成 | `POST /api/settings/api-keys` | 画面のトークンを付けて呼ぶ |
| `DS-IF-CCUI-COMPLETE-ONBOARDING` | claudecodeui | 初回の案内の完了 | `POST /api/user/complete-onboarding` | 画面のトークンを付けて呼ぶ |
| `DS-IF-CCUI-START-CONVERSATION` | claudecodeui | 会話の開始 | `POST /api/agent` | API キー、作業フォルダの場所、指示文、権限の扱い（計画だけ）、モデルの名前（指定があるときだけ）を送り、会話の識別子を受け取る。応答は逐次で受けない |
| `DS-IF-CCUI-GET-USER-PREFERENCES` | claudecodeui | 利用者の設定の取得 | `GET /api/user/preferences` | 画面のトークンを付けて呼び、応答の `preferences` を返す |
| `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | claudecodeui | 利用者の設定の一部の書き換え | `PATCH /api/user/preferences` | 画面のトークンを付けて、書き換える項目だけ（`{"userLanguage": 言語}`）を送る。応答の `success` が真でなければ失敗とする |
| `DS-IF-GIT-CLONE-SHALLOW` | セットのリポジトリ | セットの取得 | `git clone`（履歴は最新の 1 件だけ） | URL、ブランチ、アクセストークン、取得先のフォルダを指定し、取り込んだコミットの識別子を返す |
| `DS-IF-GIT-LS-REMOTE` | セットのリポジトリ | 最新の版の確認 | `git ls-remote` | URL、ブランチ、アクセストークンを指定し、ブランチの最新のコミットの識別子を返す |
| `DS-IF-NAS-CREATE-VOLUME` | NAS | NAS のフォルダの保存領域の作成 | Docker の `POST /volumes/create`（種類は `cifs`） | 保存領域の名前と、アプリ用フォルダからの相対パスを指定する。NAS の接続先と部署共通アカウントは、連携ライブラリを作るときに基盤が設定から読んで渡したものを付ける。ファイルの所有者は環境の利用者の番号（1000）にする |
| `DS-IF-NAS-REMOVE-VOLUME` | NAS | NAS のフォルダの保存領域の削除 | Docker の `DELETE /volumes/{name}` | 無ければ何もしない |
| `DS-IF-NAS-PROBE-VOLUME` | NAS | NAS のフォルダに接続できるかの確認 | 保存領域をマウントした使い捨てのコンテナの起動 | 起動できれば接続できる、失敗すれば接続できないと返す |

git コマンドの呼び出しでは、次を守る。許すプロトコルを HTTP と HTTPS に限る（環境変数 `GIT_ALLOW_PROTOCOL`）。認証を端末で尋ねさせない。利用者と基盤の git の設定ファイルを読ませない。URL は `http://` か `https://` で始まるものだけを受け付け、引数の区切り（`--`）の後ろに渡す。アクセストークンは URL に埋めず、HTTP のヘッダーとして環境変数経由の設定で渡す。

```mermaid
flowchart LR
    SV[基盤の業務の処理] --> DL[Docker の連携ライブラリ]
    SV --> CL[claudecodeui の連携ライブラリ]
    SV --> GL[セットのリポジトリの連携ライブラリ]
    SV --> NL[NAS の連携ライブラリ]
    DL --> DK[サーバーの Docker]
    NL --> DK
    CL --> CC[環境の中の claudecodeui]
    GL --> GR[セットのリポジトリ]
    DK --> NS[部署の NAS]
```

外部 DB 連携は無い。

### 4-2. 内部設計

#### 環境の用意の実行（作成、再開、作り直しに共通）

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

各処理の役割:

| 処理 | 役割 |
|---|---|
| セットの取得と配置 | 基盤のコンテナの一時フォルダに取得し、リポジトリの中の置き方（3-1）に従って、`claude/` の中身だけを環境の `/home/node/.claude/` へ複製する。所有者を環境の利用者にする。作業フォルダには何も置かない。取得に失敗したら、エラーの理由を「セットを取得できませんでした」にする |
| 共通のスキルの配置 | 基盤のイメージに入っている 5 つのスキルを、環境の `/home/node/.claude/skills/` へ複製する。コンテナを作るたびに行い、基盤を更新したあとの再開で新しい内容になる |
| 権限の扱いの既定 | 環境の `/home/node/.claude/settings.json` を読み（無ければ空から始める）、権限の扱いの既定だけを設定の値（既定は自動モード）に書き換えて保存する。セットが置いたフックの設定は残す |
| NAS の接続の確認 | マウントごとに保存領域を作り直し、使い捨てのコンテナで接続できるかを確かめる。1 件でも接続できなければ、NAS の警告を立てる |
| コンテナの指定 | 特権を与える。サーバーの Docker のソケットは渡さない。メモリと CPU の上限は設定の値で、スワップを含めた上限もメモリと同じ値にする（上限を超えた分がスワップに逃げないようにする）。再起動の方針は「止めない限り常に再起動」。環境変数で、環境専用のネットワークのアドレスの範囲、AI の接続先（接続先を指定のときだけ）、Git の種類とホスト名とアクセストークンと名前とメールアドレス、基盤の内部の URL、環境の合言葉、基盤の公開の URL を渡す。NAS の部署共通アカウントは渡さない |
| 入れ子の Docker の起動の結果 | 環境の起動スクリプト（第 9 章）が書いた結果のファイルを、コンテナの中のコマンドの実行で読む。失敗なら入れ子の Docker の警告を立てる。環境は稼働中にする |
| 最初の会話 | 接続方式が「接続先を指定」で、接続設定にモデル名があれば、そのモデル名を指定して始める（指定しないと claudecodeui が自分の既定のモデル名で AI を呼び、接続先にその名前が無いと失敗するため）。起動した直後の claudecodeui は会話の開始に一度失敗することがあるので、失敗したら 5 秒待って、最長 120 秒の範囲で 3 回まで試す。それでも会話の識別子が返らなければ、最初の会話の警告を立てる。環境は稼働中にする |
| 画面の言語の書き込み | 初回の作成で、claudecodeui に利用者を登録したあと、その画面のトークンで、claudecodeui の利用者の設定の言語を、作成の受け付けで決めた言語に書き換える。失敗したら動作ログに出すだけで、警告は立てず、作成は成功として続ける（環境の画面は英語で始まり、claudecodeui の設定画面で変えられる）。再開と作り直しでは書き込まない（持ち主が claudecodeui で変えた言語を残すため） |

停止は、コンテナを止めて状態を停止中にする。コンテナ、ネットワーク、フォルダは残す。停止と削除を依頼したのが対象の環境の中のコマンドなら、受け付けたあと 2 秒待ってから始める（4-2 の「環境の中のコマンドからの依頼」）。

削除は、次の順に行う。コンテナを消す。NAS のマウントの保存領域を消す。Caddy と基盤をネットワークから外してネットワークを消す。SMB サーバーの共有を消す。保存領域の中のその環境のフォルダを消す。DB の行を消す。途中で失敗したら状態をエラーにし、もう一度削除できるようにする（どの手順も、対象が無ければ何もしない作りにする）。

#### 関門の判定

```mermaid
sequenceDiagram
    participant B as ブラウザ
    participant C as Caddy
    participant P as 基盤
    participant A as 環境の中の公開アプリ
    B->>C: 公開アプリの URL を開く
    C->>P: 判定の問い合わせ ポート番号とクッキー
    alt ログインしていない
        P-->>C: ログイン画面への案内
        C-->>B: ログイン画面へ移る
    else 開ける人でない
        P-->>C: 403 このアプリを開く権限がありません
        C-->>B: そのまま返す
    else 通してよい
        P-->>C: 200 送り先と署名付きの証明書
        C->>A: 基盤のクッキーを取り除き 証明書を付けて中継
        A-->>B: アプリの画面
    end
```

- 署名付きの証明書は JWT（RS256）で、ヘッダー `X-Platform-Identity` に入れる。中身は、発行者（`applab`）、ログイン名、表示名、公開アプリの名前、発行時刻、有効期限（発行から 5 分）、鍵の識別子。通信のたびに新しく作る。
- 環境が稼働中でもアプリがそのポートで待ち受けていなければ、Caddy が中継に失敗し、Caddy が「アプリは現在動いていません」を返す。
- 環境の画面も同じ流れで、開けるのは持ち主だけ、送り先は環境のポート 3001、証明書は付けない。

#### 環境の画面に入る流れ

```mermaid
sequenceDiagram
    participant B as ブラウザ
    participant C as Caddy
    participant P as 基盤
    participant U as claudecodeui
    B->>C: 環境の画面の URL の先頭を開く
    C->>P: 判定の問い合わせ
    P-->>C: 200 持ち主である
    Note over C: 入ったことを示すクッキーが無い
    C-->>B: 入るためのページへ移る
    B->>C: 入るためのページ
    C->>P: 入るためのページの要求
    P->>U: 記録してあるパスワードでログイン
    U-->>P: 画面のトークン
    P-->>B: トークンを保存領域に入れて先頭へ移るページ
    B->>C: 環境の画面の先頭を開く
    C->>U: 中継
    U-->>B: claudecodeui の画面 ログインは求められない
```

#### 環境の画面の言語の決め方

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

#### 環境の中のコマンドからの依頼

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

#### 秘密の読み取り

秘密が要る操作（`settings ai --mode endpoint`、`settings git --kind gitlab` と `github`、`password`、`user add`、`user reset-password`）で、`applab` が基盤に依頼する前に、次の順に確かめて読む。どこかで断ったら、基盤には何も依頼しない。

| 順 | 確かめること | 断るときの文言（標準エラー出力、終了コード 1） |
|---|---|---|
| 1 | コマンドを実行したフォルダが Git リポジトリの中にある（`git rev-parse --show-toplevel` で最上位のフォルダを求める） | 「Git リポジトリの中で実行してください」 |
| 2 | 最上位のフォルダに `.env` のファイルがある | 「.env がありません」 |
| 3 | `.env` が Git の管理から外れている（最上位のフォルダで `git check-ignore -q .env` が成功する。すでに Git で管理しているファイルは外れていない扱いになる） | 「.env が Git の管理から外れていません。.gitignore に .env を足してください」 |
| 4 | 操作に要る変数が、3-1 の形式で読んだ `.env` にあり、値が空でない（要る変数を 3-1 の表の順に見て、最初に欠けたものを知らせる） | 「.env に <変数の名前> がありません」 |

`.env` は読むだけで書き換えない。読んだ秘密は、依頼の本文（JSON）で基盤に送り、コマンドの引数、環境変数、ファイル、出力には書かない。

#### そのほかの処理

| 処理 | 内容 |
|---|---|
| 削除の前の確認 | 環境が稼働中なら、環境のイメージに入れた確認用のスクリプト（第 9 章）をコンテナの中で実行する。稼働中でなければ「調べられない」を返す |
| セットの新しい版の確認 | 環境の一覧を返すとき、セットごとに最新のコミットの識別子を取得し、環境が取り込んだ版と違えば「新しい版がある」とする。取得の結果（失敗を含む）は、基盤のメモリに 10 分間覚えておき、その間は取得し直さない。取得に失敗したとき、セットが設定ファイルから消えているとき、セットを選んでいない環境は、「新しい版がある」にしない |
| 利用者の無効化 | 利用者を無効にし、SMB サーバーの利用者を無効にする。続けて、その人の稼働中の環境を 1 つずつ停止する。操作を実行中の環境は、その操作が終わるのを待って（最長 5 分）から停止する |
| SMB サーバーの操作 | 基盤が、SMB サーバーのコンテナの中で Samba の標準のコマンドを実行する。利用者の登録とパスワードの変更では、OS の利用者を作り（無いときだけ）、Samba のパスワードを設定する。パスワードは引数ではなく、実行するコマンドの環境変数で渡す。共有の追加では、共有の名前（持ち主のユーザー名-環境の名前）と作業フォルダの場所を登録し、接続できる利用者、読み取りだけの利用者、読み書きできる利用者の一覧を、共有の権限の行から作って設定する。書き込んだファイルの所有者は、環境の利用者の番号にそろえる |
| 起動時の整合 | 基盤の起動のとき、次を行う。実行中の操作が残っている環境は、状態をエラーにして操作の印を消す。稼働中の環境のコンテナが無いか止まっていれば起動し、できなければエラーにする。Caddy と基盤が各環境のネットワークにつながっていなければつなぎ直す。SMB サーバーに、すべての有効な利用者の OS の利用者があることを確かめ、無ければ作る |

バッチは無い。

## 5. クラス設計

### 5-1. クラス一覧

| DS-ID | クラス | 責務 | 主要属性 | 主要メソッド |
|---|---|---|---|---|
| `DS-CL-SETTINGS` | Settings | `config/settings.yaml` と環境変数から設定を読んで、型の付いた値として持つ | セットの一覧、各種の上限、ポートの範囲、ホスト名、NAS の接続先 | 読み込み、セットの検索 |
| `DS-CL-PASSWORD-HASHER` | PasswordHasher | パスワードをハッシュにし、照合する | なし | ハッシュ化、照合 |
| `DS-CL-SESSION-MANAGER` | SessionManager | ログインのクッキーの値を作り、確かめる | 署名の鍵、有効時間 | 発行、検証 |
| `DS-CL-IDENTITY-SIGNER` | IdentitySigner | 署名付きの証明書を作り、公開鍵の一覧を返す | 秘密鍵、鍵の識別子 | 証明書の発行、公開鍵の一覧 |
| `DS-CL-DOMAIN-ERROR` | DomainError | 業務上のエラー（種類、文言、入力欄の名前、HTTP の状態）を表す | 種類、文言、入力欄の名前 | なし |
| `DS-CL-USER-SERVICE` | UserService | 利用者の登録、認証、無効化、有効化、パスワードの変更を行う | なし | 認証、登録、無効化、有効化、パスワードの再設定、パスワードの変更、最初の管理者の用意 |
| `DS-CL-CONNECTION-SETTINGS-SERVICE` | ConnectionSettingsService | 接続設定を検証して保存し、伏せ字にして返す | なし | 取得、保存、伏せ字化 |
| `DS-CL-ENVIRONMENT-SERVICE` | EnvironmentService | 環境の状態と排他を管理し、操作を受け付けて用意の実行に渡す | なし | 作成、一覧、詳細、停止、再開、作り直し、削除、操作の開始と終了、起動時の整合、持ち主の確認 |
| `DS-CL-ENVIRONMENT-PROVISIONER` | EnvironmentProvisioner | 環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）と claudecodeui の初期設定を作り、消す | なし | 用意の実行、コンテナの指定の組み立て、停止、片付け、最初の会話の開始、削除の前の確認、画面の言語の書き込みと読み取り |
| `DS-CL-SKILL-SET-SERVICE` | SkillSetService | セットを取得して環境の利用者の設定フォルダに配置し、新しい版があるかを答える | 最新の版の覚え書き | 一覧、取得と配置、新しい版の確認 |
| `DS-CL-PUBLISHED-APP-SERVICE` | PublishedAppService | 公開アプリの登録、取り下げ、開ける人の管理を行う | なし | 登録、取り下げ、範囲の切り替え、開ける人の追加と削除、公開用のポートの割り当て |
| `DS-CL-SHARE-SERVICE` | ShareService | SMB サーバーの利用者と共有を、基盤のデータに合わせて設定する | なし | 利用者のパスワードの設定、利用者の無効化と有効化、共有の追加と削除、権限の変更と反映、起動時の整合 |
| `DS-CL-NAS-MOUNT-SERVICE` | NasMountService | NAS のマウントの依頼を検証して記録し、環境の作り直しを頼む | なし | 一覧、追加、解除、検証 |
| `DS-CL-GATE-SERVICE` | GateService | 公開アプリと環境の画面への通信を通してよいかを判定する | なし | 公開アプリの判定、環境の画面の判定、環境の画面に入るページの用意 |
| `DS-CL-SETTINGS-COMMAND-SERVICE` | SettingsCommandService | 環境の中のコマンドからの依頼を、合言葉から割り出した持ち主の立場で、画面の API と同じ業務の処理に渡す | 業務の処理の一式（環境、公開アプリ、共有、NAS のマウント、利用者、接続設定、セット、環境の資源の用意と片付け） | 持ち主の割り出し、対象の環境の選択、公開アプリと利用者の選択、管理者の確認、接続設定の一部の変更、各操作の受け付け |
| `DS-CL-DOCKER-CLIENT` | DockerClient | Docker の操作を 1 つずつ関数にする（連携ライブラリ） | Docker への接続 | 4-1 の Docker の操作 |
| `DS-CL-CLAUDECODEUI-CLIENT` | ClaudecodeuiClient | claudecodeui の API を 1 つずつ関数にする（連携ライブラリ） | 接続先の URL | 4-1 の claudecodeui の操作 |
| `DS-CL-GIT-REPOSITORY-CLIENT` | GitRepositoryClient | git コマンドの呼び出しを 1 つずつ関数にする（連携ライブラリ） | なし | 4-1 のセットのリポジトリの操作 |
| `DS-CL-NAS-VOLUME-CLIENT` | NasVolumeClient | NAS のフォルダを Docker の保存領域として作り、消し、確かめる（連携ライブラリ） | NAS の接続先と部署共通アカウント、Docker への接続 | 4-1 の NAS の操作 |

データモデルの 7 つのテーブルは、それぞれ 1 つのデータクラス（User、ConnectionSettings、Environment、PublishedApp、AppViewer、SharePermission、NasMount）で表す。

設計 ID を付けた主要な関数（状態遷移の 6 つは 3-3）:

| DS-ID | 関数 | 置くクラス | 内容 |
|---|---|---|---|
| `DS-FN-BEGIN-OPERATION` | 操作の開始 | EnvironmentService | 「実行中の操作が空なら書く」を 1 つの更新文で行い、できなければ「ほかの操作を実行中です」のエラーにする |
| `DS-FN-LOAD-OWNED-ENVIRONMENT` | 持ち主の確認 | EnvironmentService | 環境を読み、持ち主が呼び出した利用者でなければ「この環境を操作する権限がありません」のエラーにする |
| `DS-FN-REQUIRE-ADMIN` | 管理者の確認 | API の共通の部品 | 呼び出した利用者が管理者でなければ 403 にする |
| `DS-FN-REQUIRE-SAME-ORIGIN` | 送り元の確認 | API の共通の部品 | 状態を変える API の通信に `Origin` ヘッダーがあり、基盤の画面の URL と違えば 403 にする |
| `DS-FN-RECONCILE-ON-STARTUP` | 起動時の整合 | EnvironmentService | 4-2 の「起動時の整合」 |
| `DS-FN-STOP-ENVIRONMENTS-OF-USER` | 利用者の環境の停止 | EnvironmentService | 無効化された利用者の稼働中の環境を停止する |
| `DS-FN-BUILD-CONTAINER-SPEC` | コンテナの指定の組み立て | EnvironmentProvisioner | 4-2 の「コンテナの指定」 |
| `DS-FN-START-FIRST-CONVERSATION` | 最初の会話の開始 | EnvironmentProvisioner | API キーを作り、計画だけの扱いで、接続設定のモデル名があればそのモデルで会話を始める |
| `DS-FN-CHECK-UNSAVED-CHANGES` | 削除の前の確認 | EnvironmentProvisioner | 4-2 の「削除の前の確認」 |
| `DS-FN-APPLY-SKILL-SET-TO-HOME` | セットの取得と配置 | SkillSetService | 4-2 の「セットの取得と配置」。受け取るのは利用者のホームのフォルダだけで、作業フォルダは受け取らない |
| `DS-FN-CHECK-SET-UPDATE` | 新しい版の確認 | SkillSetService | 4-2 の「セットの新しい版の確認」 |
| `DS-FN-ALLOCATE-PUBLIC-PORT` | 公開用のポートの割り当て | PublishedAppService | 範囲の中で使われていない最も小さい番号を選ぶ。無ければ「公開用のポートに空きがありません」のエラーにする |
| `DS-FN-VALIDATE-NAS-MOUNT` | NAS のマウントの検証 | NasMountService | 4-1 の環境の中のコマンド専用の API（NAS のマウント）のバリデーション |
| `DS-FN-DECIDE-APP-ACCESS` | 公開アプリの判定 | GateService | 4-2 の「関門の判定」 |
| `DS-FN-DECIDE-ENVIRONMENT-ACCESS` | 環境の画面の判定 | GateService | 4-2 の「関門の判定」の環境の画面の場合 |
| `DS-FN-ISSUE-IDENTITY-TOKEN` | 証明書の発行 | IdentitySigner | 4-2 の署名付きの証明書を作る |
| `DS-FN-ENSURE-INITIAL-ADMIN` | 最初の管理者の用意 | UserService | 利用者が 1 人も居なければ、設定のユーザー名とパスワードで管理者を作る |
| `DS-FN-MASK-SECRET` | 伏せ字化 | ConnectionSettingsService | キーとトークンを、末尾 4 文字だけ残して伏せ字にする |
| `DS-FN-CHOOSE-UI-LANGUAGE` | ブラウザの言語から画面の言語を決める | 環境の画面の言語のモジュール（クラスなし） | 4-2 の「環境の画面の言語の決め方」の画面から作るとき |
| `DS-FN-WRITE-UI-LANGUAGE` | 画面の言語の書き込み | EnvironmentProvisioner | 4-2 の「画面の言語の書き込み」 |
| `DS-FN-READ-UI-LANGUAGE` | 環境の画面の言語の読み取り | EnvironmentProvisioner | 4-2 の「環境の画面の言語の決め方」のコマンドで作るとき |
| `DS-FN-RESOLVE-COMMAND-CALLER` | 持ち主の割り出し | SettingsCommandService | 4-2 の「持ち主の割り出し」 |
| `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | 対象の環境の選択 | SettingsCommandService | 4-2 の「対象の環境の選び方」。対象が呼び出した環境かどうかも返す |
| `DS-FN-REQUIRE-ADMIN-OWNER` | 管理者の確認（コマンド） | SettingsCommandService | 持ち主が管理者でなければ「この操作は管理者だけができます」のエラー（403）にする |
| `DS-FN-MERGE-CONNECTION-SETTINGS` | 接続設定の一部の変更 | SettingsCommandService | 4-2 の「接続設定の一部の変更」 |
| `DS-FN-READ-DOTENV-SECRETS` | 秘密の読み取り | 環境の中のコマンドの秘密の読み取りのモジュール（クラスなし） | 4-2 の「秘密の読み取り」 |

### 5-2. クラス図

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

API の入口（ルーター）は、業務の処理のクラスだけを呼ぶ。業務の処理のクラスは、連携ライブラリのクラスだけを通して外部を呼ぶ。連携ライブラリは業務の処理を呼ばない。環境の中のコマンド専用の API の入口は、SettingsCommandService で持ち主と対象を割り出してから、各業務の処理を呼ぶ。

### 5-3. システム内メッセージ

システム内のメッセージ（イベント）は無い。時間のかかる処理（環境の用意、停止、削除）は、画面の API と環境の中のコマンド専用の API のどちらでも、受け付けたあと、基盤のプロセスの中の別スレッドで実行する。画面は環境の一覧を取り直して結果を知る。

```mermaid
sequenceDiagram
    participant V as 画面
    participant R as 環境 API
    participant S as EnvironmentService
    participant W as 別スレッド
    V->>R: 環境の作成
    R->>S: 作成の受け付け
    S-->>R: 作成中の環境
    R-->>V: 作成中の環境
    S->>W: 環境の用意の実行を頼む
    W->>S: 終わったら状態を稼働中かエラーにする
    V->>R: 3 秒ごとに一覧を取り直す
```

## 6. エラーハンドリングとセキュリティ設計

### 6-1. エラーハンドリング

| 想定エラー | 利用者への見え方 | ログ | 処理 |
|---|---|---|---|
| 入力の誤り、業務ルールの違反 | 入力欄の下、または画面の上に理由（4-1 の文言） | 出さない | 中止。データは変えない |
| ログインしていない、有効時間（12 時間）が過ぎた | ログイン画面へ移る | 出さない | 中止 |
| 権限が無い | 「この環境を操作する権限がありません」「このアプリを開く権限がありません」 | 動作ログ | 中止 |
| 操作の重なり | 「ほかの操作を実行中です」 | 出さない | 中止 |
| セットを取得できない（環境の作成） | 環境の状態がエラーになり、一覧に「セットを取得できませんでした」 | エラーログ | 用意を中止。環境は削除できる |
| コンテナを起動できない、claudecodeui が時間内に起動しない | 環境の状態がエラーになり、一覧に「環境を起動できませんでした」 | エラーログ | 用意を中止。環境は削除できる |
| NAS に接続できない（環境の起動） | 環境の詳細画面に「NAS に接続できませんでした」 | エラーログ | 続行。マウント先は書き込みできない空のフォルダ |
| 入れ子の Docker を起動できない | 環境の詳細画面に「Docker を起動できませんでした」 | エラーログ | 続行。環境は稼働中 |
| 最初の会話を始められない | 環境の詳細画面に「最初の会話を開始できませんでした」 | エラーログ | 続行。環境は稼働中 |
| セットの最新の版を取得できない（一覧） | 何も表示しない | 動作ログ | 続行。新しい版の知らせを出さない |
| 公開アプリが待ち受けていない、環境が稼働中でない | 「アプリは現在動いていません」 | 出さない | 中止 |
| 削除の途中の失敗 | 環境の状態がエラーになり、一覧に「環境を削除できませんでした」 | エラーログ | 中止。もう一度削除できる |
| SMB サーバーの操作の失敗 | 画面の上に「SMB 共有の設定に失敗しました」 | エラーログ | 中止。DB の変更は取り消す |
| 想定していないエラー | 画面の上に「エラーが発生しました」 | エラーログ（例外の内容） | 中止 |
| コマンドの引数の誤り | 使い方（標準エラー出力、終了コード 1） | 出さない | 中止。基盤に依頼しない |
| 秘密の読み取りの失敗（Git リポジトリの外、`.env` が無い、Git の管理から外れていない、変数が無いか空） | 4-2 の「秘密の読み取り」の文言（標準エラー出力、終了コード 1） | 出さない | 中止。基盤に依頼しない |
| 基盤に届かない | 「基盤に接続できません」（標準エラー出力、終了コード 1） | 出さない | 中止 |
| 合言葉が違う、持ち主が無効 | 「環境の合言葉が違います」 | 動作ログ | 中止 |
| 対象の環境、公開アプリ、利用者が無い | 「その環境はありません」「その公開アプリはありません」「その利用者は登録されていません」 | 出さない | 中止 |
| 管理者でない持ち主の環境からの利用者の管理 | 「この操作は管理者だけができます」 | 動作ログ | 中止 |
| 環境の画面の言語を読めない、書き込めない | 何も表示しない（環境の画面は英語で始まる） | 動作ログ | 続行 |

### 6-2. 認証

- 方式: 基盤専用のユーザー名とパスワード。SSO は使わない。
- パスワードは argon2 のハッシュで保存する。
- ログインに成功したら、利用者の番号と有効期限（12 時間後）を入れて署名した値を、クッキー `applab_session` で返す。クッキーには、スクリプトから読めない指定（HttpOnly）、別のサイトからの通信に付けない指定（SameSite=Lax）、本番では HTTPS だけで送る指定（Secure）を付ける。
- 通信のたびに、署名と有効期限を確かめ、利用者が有効かどうかを DB で確かめる。無効化された利用者は、その時点から通らない。
- SMB 共有は、SMB サーバーが同じユーザー名とパスワードで確かめる（基盤が、登録と変更のたびに SMB サーバーへ設定する）。
- 環境の中の `applab` コマンドは、環境ごとの合言葉で確かめる。合言葉の環境の持ち主が有効な利用者であることも、依頼のたびに DB で確かめる（無効化された利用者の環境は停止されるが、停止までの間の依頼を断るため）。

### 6-3. 認可

制御の単位はデータ（自分の環境だけを操作できる）である。

| 操作 | 管理者 | 利用者（持ち主） | 利用者（持ち主以外） |
|---|---|---|---|
| 利用者の一覧、登録、無効化、有効化、パスワードの再設定 | ○ | × | × |
| 自分の接続設定とパスワードの変更 | ○ | ○ | ○ |
| 環境の作成 | ○ | ○ | ○ |
| 環境の画面を開く、詳細、停止、再開、削除 | 自分の環境だけ | ○ | × |
| 公開アプリの登録、取り下げ、開ける人の指定 | 自分の環境だけ | ○ | × |
| SMB 共有の権限の指定 | 自分の環境だけ | ○ | × |
| 公開アプリを開く | 開ける人に入っていれば ○ | ○ | 開ける人に入っていれば ○ |
| SMB 共有に接続する | 権限があれば ○ | ○ | 権限があれば ○ |

管理者も、ほかの利用者の環境は画面から操作できない。使われなくなった環境の片付けは、サーバーを管理する人が管理用のコマンドで行う。

環境の中のコマンドからの操作は、その環境の持ち主の権限で行う（上の表の、持ち主の列と同じ）。利用者の管理は、持ち主が管理者のときだけできる。対象にできる環境は持ち主の環境だけで、ほかの利用者の環境は名前で指定しても「その環境はありません」になる。

### 6-4. 監査ログ

監査ログは無い（要件に無い）。環境の中のコマンドからの操作を区別するログも設けない。

### 6-5. その他のセキュリティ対策

| 対策 | 内容 |
|---|---|
| 公開アプリと環境へ基盤のクッキーを渡さない | Caddy は、公開アプリと環境へ中継する前に、通信のクッキーから `applab_session` を取り除く。クッキーはポートが違っても同じサーバーなら送られるので、取り除かないと、公開アプリの作者が開いた人のログインを使えてしまう |
| ほかのポートの画面からの操作を断る | 状態を変える基盤の API と、環境の画面への通信は、`Origin` ヘッダーが自分の URL と違えば断る。公開アプリの画面に仕込まれたスクリプトが、開いた人のログインで基盤や環境を操作するのを防ぐ |
| 偽のヘッダーを通さない | Caddy は、基盤が返した送り先と署名付きの証明書のヘッダーで、利用者が付けた同じ名前のヘッダーを置き換える（実機で確認済み）。送り先のヘッダーは公開アプリへ渡さない |
| 環境の隔離 | 環境ごとの専用のネットワーク（2-4）。環境にサーバーの Docker のソケットを渡さない。環境のポートをサーバーに公開しない。環境に特権を与えることと、特権を使えば環境の中からサーバー本体に手が届くことは、依頼者が了承している |
| claudecodeui のログインを残す | claudecodeui 自身のトークンの確認は切らず、基盤がトークンを取得して持ち主のブラウザーに入れる。関門を通った通信でも、トークンが無ければ claudecodeui が断る |
| 秘密の扱い | AI のキーと Git のアクセストークンは、API の応答では末尾 4 文字だけにする。NAS の部署共通アカウントは、Docker の保存領域の設定にだけ入り、環境の環境変数にもファイルにも入れない。接続先と認証情報は `.env` にだけ書く |
| git コマンドへの入力 | 4-1 の git コマンドの呼び出しの決まり |
| 社内ネットワークに限る | サーバーがポートを公開するアドレスを、設定（`BIND_ADDRESS`）で社内ネットワーク側のアドレスに限る |
| 本番の HTTPS | 証明書と秘密鍵のファイルを設定すると、Caddy がすべてのポートを HTTPS で待ち受ける（第 9 章） |
| 秘密を引数で受け取らない | `applab` は秘密を `.env` から読み、依頼の本文で基盤に送る。環境の中のほかのプロセスから見える引数に秘密を出さない。出力には、パスワードを出さず、キーとアクセストークンは伏せ字と末尾 4 文字だけを出す |
| `.env` を Git に載せない | `applab` は、`.env` が Git の管理から外れていることを確かめてから読む |
| `.env` を SMB 共有で見せない | SMB サーバーの全体の設定で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（第 9 章）。共有の権限を与えた人が、`.env` に書いた持ち主のパスワードとキーを読めないようにするため |
| 環境の中のコマンド専用の API をブラウザから届かせない | Caddy が基盤の画面用のポートで `/internal` に 404 を返す。合言葉は環境のコンテナの環境変数にだけあり、環境の中のプロセスは持ち主の立場で基盤を操作できる（依頼者が「基盤で依頼者ができる全ての操作を AI にさせる」と決めている） |

## 7. コード設計

### 7-1. ディレクトリ構成

```
.
├── src/
│   └── applab/
│       ├── api/
│       └── services/
├── frontend/
│   └── src/
│       ├── plugins/
│       └── views/
├── environment/
│   ├── tools/
│   ├── scripts/
│   └── common-skills/
├── caddy/
├── samba/
├── config/
├── external/
│   ├── docker/
│   │   ├── docs/
│   │   └── src/
│   ├── claudecodeui/
│   │   ├── docs/
│   │   ├── src/
│   │   └── mock/
│   ├── nas/
│   │   ├── docs/
│   │   └── src/
│   └── skill-set-repository/
│       ├── docs/
│       ├── src/
│       └── mock/
├── tests/
├── e2e/
└── docs/
```

Python のパッケージの印のファイル（`__init__.py`）は置かない（中身が無く、対応表に載せるものが無いため）。

### 7-2. ファイル一覧

| DS-ID | ファイル | 役割 | 含まれるクラス | 実現する設計 ID |
|---|---|---|---|---|
| `DS-MD-MAIN` | `src/applab/main.py` | 基盤の入口。API と画面の配信を組み立て（業務の処理の一式に SettingsCommandService を含む）、起動時の初期化と整合を呼ぶ | なし | |
| `DS-MD-CONFIG` | `src/applab/config.py` | 設定の読み込み | Settings | `DS-CL-SETTINGS` |
| `DS-MD-DATABASE` | `src/applab/database.py` | DB への接続と、テーブルの作成 | なし | |
| `DS-MD-MODELS` | `src/applab/models.py` | データクラス | User、ConnectionSettings、Environment、PublishedApp、AppViewer、SharePermission、NasMount | `DS-SC-USERS-TABLE`, `DS-SC-CONNECTION-SETTINGS-TABLE`, `DS-SC-ENVIRONMENTS-TABLE`, `DS-SC-PUBLISHED-APPS-TABLE`, `DS-SC-APP-VIEWERS-TABLE`, `DS-SC-SHARE-PERMISSIONS-TABLE`, `DS-SC-NAS-MOUNTS-TABLE` |
| `DS-MD-SECURITY` | `src/applab/security.py` | パスワード、ログインのクッキー、署名付きの証明書 | PasswordHasher、SessionManager、IdentitySigner | `DS-CL-PASSWORD-HASHER`, `DS-CL-SESSION-MANAGER`, `DS-CL-IDENTITY-SIGNER`, `DS-FN-ISSUE-IDENTITY-TOKEN` |
| `DS-MD-ERRORS` | `src/applab/errors.py` | 業務上のエラー | DomainError | `DS-CL-DOMAIN-ERROR` |
| `DS-MD-USER-SERVICE` | `src/applab/services/users.py` | 利用者の処理 | UserService | `DS-CL-USER-SERVICE`, `DS-FN-ENSURE-INITIAL-ADMIN` |
| `DS-MD-CONNECTION-SETTINGS-SERVICE` | `src/applab/services/connection_settings.py` | 接続設定の処理 | ConnectionSettingsService | `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-MASK-SECRET` |
| `DS-MD-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py` | 環境の状態と操作 | EnvironmentService | `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE`, `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-RESUME-ENVIRONMENT`, `DS-FN-RECREATE-ENVIRONMENT`, `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-BEGIN-OPERATION`, `DS-FN-LOAD-OWNED-ENVIRONMENT`, `DS-FN-RECONCILE-ON-STARTUP`, `DS-FN-STOP-ENVIRONMENTS-OF-USER` |
| `DS-MD-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py` | 環境の資源の用意と片付け | EnvironmentProvisioner | `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE`, `DS-FN-BUILD-CONTAINER-SPEC`, `DS-FN-START-FIRST-CONVERSATION`, `DS-FN-CHECK-UNSAVED-CHANGES`, `DS-FN-WRITE-UI-LANGUAGE`, `DS-FN-READ-UI-LANGUAGE` |
| `DS-MD-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py` | セットの処理 | SkillSetService | `DS-CL-SKILL-SET-SERVICE`, `DS-FN-APPLY-SKILL-SET-TO-HOME`, `DS-FN-CHECK-SET-UPDATE` |
| `DS-MD-PUBLISHED-APP-SERVICE` | `src/applab/services/published_apps.py` | 公開アプリの処理 | PublishedAppService | `DS-CL-PUBLISHED-APP-SERVICE`, `DS-FN-ALLOCATE-PUBLIC-PORT` |
| `DS-MD-SHARE-SERVICE` | `src/applab/services/shares.py` | SMB サーバーの操作 | ShareService | `DS-CL-SHARE-SERVICE` |
| `DS-MD-NAS-MOUNT-SERVICE` | `src/applab/services/nas_mounts.py` | NAS のマウントの処理 | NasMountService | `DS-CL-NAS-MOUNT-SERVICE`, `DS-FN-VALIDATE-NAS-MOUNT` |
| `DS-MD-GATE-SERVICE` | `src/applab/services/gate.py` | 関門の判定 | GateService | `DS-CL-GATE-SERVICE`, `DS-FN-DECIDE-APP-ACCESS`, `DS-FN-DECIDE-ENVIRONMENT-ACCESS` |
| `DS-MD-SETTINGS-COMMAND-SERVICE` | `src/applab/services/settings_command.py` | 環境の中のコマンドからの依頼の処理 | SettingsCommandService | `DS-CL-SETTINGS-COMMAND-SERVICE`, `DS-FN-RESOLVE-COMMAND-CALLER`, `DS-FN-RESOLVE-TARGET-ENVIRONMENT`, `DS-FN-REQUIRE-ADMIN-OWNER`, `DS-FN-MERGE-CONNECTION-SETTINGS` |
| `DS-MD-UI-LANGUAGE` | `src/applab/services/ui_language.py` | 環境の画面の言語の決め方（claudecodeui が持つ言語の一覧と、ブラウザの言語からの当てはめ） | なし | `DS-FN-CHOOSE-UI-LANGUAGE` |
| `DS-MD-API-DEPENDENCIES` | `src/applab/api/dependencies.py` | API の共通の部品（ログインの確認、管理者の確認、送り元の確認、エラーの応答への変換） | なし | `DS-FN-REQUIRE-ADMIN`, `DS-FN-REQUIRE-SAME-ORIGIN` |
| `DS-MD-AUTH-API` | `src/applab/api/auth.py` | 認証 API | なし | `DS-IF-AUTH-API` |
| `DS-MD-USER-API` | `src/applab/api/users.py` | 利用者の管理 API | なし | `DS-IF-USER-API` |
| `DS-MD-CONNECTION-SETTINGS-API` | `src/applab/api/connection_settings.py` | 接続設定 API | なし | `DS-IF-CONNECTION-SETTINGS-API` |
| `DS-MD-ENVIRONMENT-API` | `src/applab/api/environments.py` | 環境 API | なし | `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` |
| `DS-MD-PUBLISHED-APP-API` | `src/applab/api/published_apps.py` | 公開アプリ API | なし | `DS-IF-PUBLISHED-APP-API` |
| `DS-MD-SHARE-PERMISSION-API` | `src/applab/api/share_permissions.py` | 共有の権限 API | なし | `DS-IF-SHARE-PERMISSION-API` |
| `DS-MD-SIGNING-KEY-API` | `src/applab/api/signing_keys.py` | 署名を確かめる公開鍵の配布 API | なし | `DS-IF-SIGNING-KEY-API` |
| `DS-MD-GATE-API` | `src/applab/api/gate.py` | 関門の判定 API | なし | `DS-IF-GATE-API` |
| `DS-MD-COMMAND-INTERNAL-API` | `src/applab/api/internal.py` | 環境の中のコマンド専用の API | なし | `DS-IF-SETTINGS-COMMAND-INTERNAL-API` |
| `DS-MD-ADMIN-CLI` | `src/applab/cli.py` | 管理用のコマンド | なし | `DS-IF-ADMIN-CLI` |
| `DS-MD-APPLAB-TOOL` | `environment/tools/applab.py` | 環境の中の `applab` コマンドの入口。引数の読み取り、基盤への依頼、結果の出力。標準ライブラリだけで書く | なし | `DS-IF-SETTINGS-COMMAND` |
| `DS-MD-APPLAB-SECRETS-TOOL` | `environment/tools/applab_secrets.py` | `applab` の秘密の読み取り（Git リポジトリの最上位の `.env`）。標準ライブラリだけで書く | なし | `DS-FN-READ-DOTENV-SECRETS`, `DS-SC-DOTENV-SECRETS` |
| `DS-MD-DOCKER-CLIENT` | `external/docker/src/docker_client.py` | Docker の連携ライブラリ | DockerClient | `DS-CL-DOCKER-CLIENT`, `DS-IF-DOCKER-CREATE-CONTAINER`, `DS-IF-DOCKER-START-CONTAINER`, `DS-IF-DOCKER-STOP-CONTAINER`, `DS-IF-DOCKER-REMOVE-CONTAINER`, `DS-IF-DOCKER-INSPECT-CONTAINER`, `DS-IF-DOCKER-EXEC-IN-CONTAINER`, `DS-IF-DOCKER-CREATE-NETWORK`, `DS-IF-DOCKER-REMOVE-NETWORK`, `DS-IF-DOCKER-CONNECT-NETWORK`, `DS-IF-DOCKER-DISCONNECT-NETWORK` |
| `DS-MD-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py` | claudecodeui の連携ライブラリ | ClaudecodeuiClient | `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-GET-AUTH-STATUS`, `DS-IF-CCUI-REGISTER-USER`, `DS-IF-CCUI-LOGIN`, `DS-IF-CCUI-CREATE-API-KEY`, `DS-IF-CCUI-COMPLETE-ONBOARDING`, `DS-IF-CCUI-START-CONVERSATION`, `DS-IF-CCUI-GET-USER-PREFERENCES`, `DS-IF-CCUI-UPDATE-USER-PREFERENCES` |
| `DS-MD-GIT-REPOSITORY-CLIENT` | `external/skill-set-repository/src/git_repository_client.py` | セットのリポジトリの連携ライブラリ | GitRepositoryClient | `DS-CL-GIT-REPOSITORY-CLIENT`, `DS-IF-GIT-CLONE-SHALLOW`, `DS-IF-GIT-LS-REMOTE` |
| `DS-MD-NAS-VOLUME-CLIENT` | `external/nas/src/nas_volume_client.py` | NAS の連携ライブラリ | NasVolumeClient | `DS-CL-NAS-VOLUME-CLIENT`, `DS-IF-NAS-CREATE-VOLUME`, `DS-IF-NAS-REMOVE-VOLUME`, `DS-IF-NAS-PROBE-VOLUME` |
| `DS-MD-FRONTEND-MAIN` | `frontend/src/main.ts` | 画面の入口 | なし | |
| `DS-MD-FRONTEND-APP` | `frontend/src/App.vue` | 画面の枠（上部の帯と、画面の差し込み口） | なし | |
| `DS-MD-FRONTEND-ROUTER` | `frontend/src/router.ts` | 画面のパスの定義と、ログインしていないときのログイン画面への移動 | なし | |
| `DS-MD-FRONTEND-API` | `frontend/src/api.ts` | 基盤の API の呼び出しと、エラーの形の読み取り | なし | |
| `DS-MD-FRONTEND-VUETIFY` | `frontend/src/plugins/vuetify.ts` | Vuetify の初期設定 | なし | |
| `DS-MD-LOGIN-VIEW` | `frontend/src/views/LoginView.vue` | ログイン画面 | なし | `DS-IF-LOGIN-SCREEN` |
| `DS-MD-ENVIRONMENT-LIST-VIEW` | `frontend/src/views/EnvironmentListView.vue` | 環境の一覧画面 | なし | `DS-IF-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-ENVIRONMENT-CREATE-VIEW` | `frontend/src/views/EnvironmentCreateView.vue` | 環境の作成画面 | なし | `DS-IF-ENVIRONMENT-CREATE-SCREEN` |
| `DS-MD-ENVIRONMENT-DETAIL-VIEW` | `frontend/src/views/EnvironmentDetailView.vue` | 環境の詳細画面 | なし | `DS-IF-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-MD-PERSONAL-SETTINGS-VIEW` | `frontend/src/views/PersonalSettingsView.vue` | 個人設定画面 | なし | `DS-IF-PERSONAL-SETTINGS-SCREEN` |
| `DS-MD-USER-ADMIN-VIEW` | `frontend/src/views/UserAdminView.vue` | 利用者の管理画面 | なし | `DS-IF-USER-ADMIN-SCREEN` |

対応表の対象外のファイル: `compose.yaml`、各 `Dockerfile`、`caddy/`・`samba/`・`environment/scripts/` の起動スクリプトと設定、`environment/common-skills/` のスキルの文書、`config/` の設定ファイル、`frontend/` のビルドの設定（`package.json`、`vite.config.ts`、`index.html`）、`requirements.txt`。これらは第 9 章の運用設計で扱う。

### 7-3. 対応表の粒度

`class` にする。API の入口は処理をクラスに渡すだけの薄い関数で、画面は Vue のファイル単位で追えば足りるため。設計 ID を付けた関数（3-3 と 5-1）は、粒度にかかわらず対応表に載せる。

対応表チェックが走査する範囲は、`src`、`frontend/src`、`environment/tools`、`external/docker/src`、`external/claudecodeui/src`、`external/nas/src`、`external/skill-set-repository/src` とする。

### 7-4. 依存の規則

| 依存元（ディレクトリ） | 依存してよい先（プロジェクト内） | 依存してはいけない先（プロジェクト内のパスか外部モジュール名） | 理由 |
|---|---|---|---|
| `src/applab` | | `docker`、`httpx`、`requests`、`subprocess` | 外部連携先は連携ライブラリを通して呼ぶ |
| `src/applab/services` | | `src/applab/api` | 業務の処理は API の入口に依存しない |
| `external/docker/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/claudecodeui/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/nas/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/skill-set-repository/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `environment/tools` | | `src`、`external` | 環境の中のコマンドは、環境のイメージに単体で入れる |

`environment/tools` の 2 つのファイル（`applab.py` と `applab_secrets.py`）は、互いだけを import する（環境のイメージに 2 つのファイルを並べて入れる）。`src/applab/services/settings_command.py` は `src/applab/api` を import しない。

### 7-5. コーディング規約

| 対象 | 規約 |
|---|---|
| Python | PEP 8 に従う。型ヒントを付ける。公開のクラスと関数に、処理の説明、引数、戻り値のドキュメントコメントを書く。利用者に見せる文言は `DomainError` に持たせ、API の入口で応答に変える。環境の中のコマンドは、基盤が返した文言をそのまま出す |
| TypeScript と Vue | Vue 3 の `script setup` と TypeScript を使う。API の呼び出しは `api.ts` に集め、画面のファイルから直接は通信しない |
| 共通 | 同じ意味の処理を 2 か所に書かない（入力の検証は業務の処理のクラスに置き、API の入口と管理用のコマンドの両方から呼ぶ） |
| 設計 ID | コードには要件 ID と設計 ID を書かない。設計 ID とコードの対応は、実装のときに `docs/trace_map.md`（対応表）へ記録する |

## 8. テスト設計

### 8-1. テストの種類と方針

| 種類 | 目的 | 方法 |
|---|---|---|
| 単体テスト | クラスと関数の 1 つずつの動き（入力の検証、状態の遷移、判定、伏せ字化、ポートの割り当て、設定の読み込み） | pytest。連携ライブラリは、同じメソッドを持つテスト用の代役に差し替える。連携ライブラリ自身は、httpx の差し替えの仕組みと、コマンドの呼び出しの差し替えで確かめる。`tests/unit/` に置く |
| 結合テスト | API から DB までのつながり。機能要件ごとの正常系と異常系（4-1 のエラー仕様の全行） | pytest と FastAPI のテスト用のクライアント。DB は一時ファイルの SQLite、連携ライブラリは代役。`tests/integration/` に置く |
| 総合テスト・E2E テスト | システム全体。テスト用利用シナリオのすべて | 8-2〜8-4 |

画面のファイル（`frontend/src`）は、入力を API に渡して結果を表示するだけで分岐する処理を持たないので、単体テストは作らず、E2E テストで確かめる。

単体テストと結合テストの実行コマンド:

```
docker compose --profile test run --rm unit pytest tests
```

環境の中の `applab` は、基盤への通信を差し替えて単体テストで確かめ、秘密の読み取りは一時フォルダに作った Git リポジトリで確かめる。環境の中のコマンド専用の API は、結合テストで、4-1 のエラー仕様の全行を確かめる。

非機能・データ・運用の要件の確かめ方: テスト用利用シナリオの「検証する要件ID」に入っている要件は、そのシナリオの E2E で確かめる。入っていない要件は、第 11 章で E2E のシナリオに対応させるか、8-5 の表に書く。

### 8-2. E2E テストのシナリオ

外部連携があるので、`mock` モードと `real` モードの 2 つを設ける。NAS は模擬しない（承認日 2026-11-28 の依頼者の選択）ので、NAS を使う 2 つのシナリオは `real` モードでだけ実行する。そのほかのシナリオは両方のモードで実行する。

| DS-ID | 目的 | 前提条件 | 手順 | 期待結果 |
|---|---|---|---|---|
| `DS-TS-USER-ADMINISTRATION-E2E` | 管理者が利用者を管理でき、一般の利用者にはできないこと | 最初の管理者がいる | 要件のシナリオ「利用者の管理」の手順 1〜6。4 の前に A で環境を 1 つ作っておく | 要件の期待される結果のとおり。加えて、A の無効化のあと A の SMB 共有への接続が失敗する |
| `DS-TS-CONNECTION-SETTINGS-E2E` | 接続設定を登録でき、環境に渡ること | 利用者 A がいる | 要件のシナリオ「接続設定」の手順 1〜6。5 と 6 は、環境のコンテナの中でコマンドを実行して確かめる。`mock` モードでは、Git のホスト名にテスト用の名前、AI の接続先に模擬の AI サーバーを使う | 要件の期待される結果のとおり。5 は、Git の名前とメールアドレスの設定と、Git の道具の認証の設定があること |
| `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | セットを選んで環境を作ると、セットが利用者の設定フォルダにだけ配置され、AI が先に話し始めていること | A の接続設定が「接続先を指定」で登録済み。最初の指示文と `workspace/` フォルダを持つセットがある | 要件のシナリオ「セットを選んだ環境の作成」の手順 1〜5。3 は、環境の一覧画面の「開く」から入る | 2 は 3 分以内に稼働中になる。3 は claudecodeui のログイン画面も初回の案内も出ず、会話の一覧に最初の会話がある。4 でセットのスキルと `CLAUDE.md` が `/home/node/.claude/` にあり、共通のスキル 5 つがあり、作業フォルダの中身が空である。5 は、`real` モードでは確認の表示なしでファイルが作られる。`mock` モードでは、環境の利用者の設定の権限の扱いの既定が自動モードであることを確かめる |
| `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` | 基盤からの連絡と、セットの新しい版の知らせが表示されること | A が、テスト用のセットで作った環境を持つ。連絡は 0 件 | 要件のシナリオ「連絡とセットの新しい版」の手順 1〜4。設定の変更は、テストが設定ファイルを書き換えて基盤のコンテナを起動し直す。3 の「10 分以上あと」は、基盤を起動し直して覚え書きを空にすることで代える | 要件の期待される結果のとおり |
| `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E` | 環境の作成の入力チェック、上限、失敗時の扱い | A の接続設定が登録済み。上限は 3。取得できない URL のセットがある | 要件のシナリオ「環境の作成のエラー」の手順 1〜5 | 要件の期待される結果のとおり |
| `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | 環境の停止、再開、削除、データの保持、操作の重なり、基盤の再起動 | A の稼働中の環境に、作業フォルダのファイルがある | 要件のシナリオ「環境の操作」の手順 1〜8。6 は、テストが基盤、Caddy、SMB サーバーのコンテナを止めて起動し直す | 要件の期待される結果のとおり。6 のあと、利用者、環境、公開アプリの登録が残っている |
| `DS-TS-OWNER-ONLY-ACCESS-E2E` | 持ち主以外が環境を開けず、操作できないこと | A の環境と公開アプリ、利用者 B とその環境がある | 要件のシナリオ「持ち主だけの操作」の手順 1〜4。加えて、B のログインで A の環境の API（詳細、停止、削除、公開アプリの登録）を直接呼ぶ | 要件の期待される結果のとおり。API は 403 |
| `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | アプリを公開でき、関門が開ける人だけを通し、署名付きの証明書を渡すこと | A の環境で、受け取った通信のヘッダーを表示するアプリがポート 8000 で動いている。利用者 B と C がいる | 要件のシナリオ「アプリの公開と関門」の手順 1〜9。加えて、アプリが受け取ったクッキーに基盤のログインのクッキーが無いことを見る | 要件の期待される結果のとおり。9 は「このアプリは公開されていません」 |
| `DS-TS-APP-PUBLISHING-LIMITS-E2E` | 公開アプリの入力チェックと上限、関門を通らない経路が無いこと | A の環境がある。上限は 5 | 要件のシナリオ「公開アプリの上限」の手順 1〜3。3 は、テスト用のコンテナから環境のコンテナのアドレスとポートへ直接つなぐ | 要件の期待される結果のとおり |
| `DS-TS-WORKSPACE-SMB-SHARE-E2E` | 作業フォルダを SMB 共有で開け、権限が効くこと | A の環境と、利用者 B と C がいる | 要件のシナリオ「作業フォルダの SMB 共有」の手順 1〜7。SMB の接続は、テスト用のコンテナから SMB サーバーへ行う | 要件の期待される結果のとおり |
| `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | 環境の中から `applab nas` で NAS のマウントを頼め、範囲の外は断られること（`real` モードだけ） | A の稼働中の環境がある。`.env` に NAS の接続先があり、アプリ用フォルダは検証用フォルダにする | 要件のシナリオ「コマンドによる NAS のマウント」の手順 1〜12（コマンドは `applab nas list`、`applab nas add`、`applab nas remove`） | 要件の期待される結果のとおり。テストが NAS に作ったファイルは、終わりに消す |
| `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | 環境の中で docker compose のアプリを動かして公開でき、再開のあとも動き続けること | A の稼働中の環境がある。メモリの上限は 4GB | 要件のシナリオ「入れ子の Docker の compose のアプリ」の手順 1〜3 と 5〜8。7 は、テストが入れ子の Docker の保存領域の直下に、Docker が必要とするフォルダと同じ名前のファイルを置いてから、停止して再開する。8 はそのファイルを消してから、停止して再開する | 要件の期待される結果のとおり |
| `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E` | NAS のマウントの追加による作り直しのあとも、compose のアプリとイメージが残ること（`real` モードだけ） | 上のシナリオの手順 2 まで終わった環境がある。`.env` に NAS の接続先がある | 要件のシナリオ「入れ子の Docker の compose のアプリ」の手順 4 | アプリが表示され、イメージが残っている |
| `DS-TS-ADMIN-CLEANUP-CLI-E2E` | サーバーを管理する人が、コマンドで環境を停止し削除できること | A の稼働中の環境がある | 基盤のコンテナの中で、管理用のコマンドの一覧、停止、削除を順に実行し、A で環境の一覧画面を見る | 一覧に A の環境が出る。停止のあと停止中になる。削除のあと一覧から消える |
| `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E` | 環境の中から、コマンドで公開アプリ、開ける人、SMB 共有の権限を設定でき、画面と同じ規則が効くこと | 一般の利用者 A の稼働中の環境で、受け取った通信の内容を表示するアプリがポート 8000 で動いている。利用者 B と C がいる | 要件のシナリオ「コマンドによるアプリの公開」の手順 1〜8。コマンドは環境のコンテナの中で、作業フォルダで実行する。4 と 5 と 8 は、B と C でブラウザにログインして URL を開く。7 は A のブラウザで環境の詳細画面を開く | 要件の期待される結果のとおり。3 の文言は、画面の API と同じ「その名前の公開アプリがあります」と「ポート番号は 1024〜65535 にしてください」。8 は「このアプリは公開されていません」 |
| `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E` | 環境の中から、コマンドで自分の環境を作成、停止、再開、削除でき、戻せない操作は確認を求め、ほかの人の環境は操作できないこと | 一般の利用者 A の稼働中の環境 X の作業フォルダに、Git で管理していないファイルがある。テスト用のセットがある。利用者 B の環境 Y がある | 要件のシナリオ「コマンドによる環境の操作」の手順 1〜10。コマンドは X のコンテナの中で実行する。3 と 5 は、`applab env list` を繰り返して状態を見る（最長 3 分） | 要件の期待される結果のとおり。10 は、コマンドの出力に「環境を停止します。会話が中断します」と「依頼を受け付けました」があり、そのあと A の環境の一覧で X が停止中になる |
| `DS-TS-SECRETS-FROM-DOTENV-E2E` | 秘密を `.env` から読み、規則に合わないときは断り、SMB 共有では `.env` が見えないこと | 一般の利用者 A の稼働中の環境の作業フォルダは Git リポジトリでない。B に A の環境の SMB 共有の「読み取りだけ」を与えてある | 要件のシナリオ「秘密の読み取り」の手順 1〜8。1〜5 の URL は `mock` モードでは模擬の AI サーバーの URL にする。8 の SMB の接続は、テスト用のコンテナから SMB サーバーへ行い、作業フォルダの一覧を取り、`.env` を開こうとする | 要件の期待される結果のとおり。6 で `.env` の中身がテストが書いたものと一致する。7 は基盤の API へのログインで確かめる |
| `DS-TS-MISSING-DOTENV-VARIABLE-E2E` | `.env` に要る変数が無いときと値が空のときに断ること | 一般の利用者 A の稼働中の環境で、作業フォルダが Git リポジトリで、`.gitignore` に `.env` があり、`.env` がある | 要件のシナリオ「.env の変数の欠け」の手順 1〜2 | 要件の期待される結果のとおり。接続設定が変わっていないことを、基盤の接続設定 API で確かめる |
| `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | 管理者の環境からコマンドで利用者を管理でき、一般の利用者の環境からはできないこと | 管理者 M と一般の利用者 A のそれぞれに稼働中の環境がある。どちらも作業フォルダが Git リポジトリで、`.gitignore` に `.env` がある | 要件のシナリオ「コマンドによる利用者の管理」の手順 1〜7。3、5、6 のログインは基盤の API で行う | 要件の期待される結果のとおり。コマンドの出力に仮のパスワードが無い |
| `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | 共通のスキルに、基盤の設定のコマンドの案内と、1 つの環境に 1 つのアプリの決まりがあること | 稼働中の環境がある | 環境のコンテナの中で、`/home/node/.claude/skills/` の共通のスキルの文書を読む | 基盤の設定のスキルに、第 9 章の共通のスキルで決めた 4 つの見出し（コマンドの使い方、秘密は .env に書く、頼まれたときだけ設定を変える、1 つの環境では 1 つのアプリだけを作る）があり、その中に「作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする」と「2 つ目のアプリは、別の環境を作って、そこで作る」の文がある。NAS のマウントのスキルに `applab nas` の使い方がある |
| `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | 環境の画面が、環境を作った人のブラウザの言語で始まること | 利用者 A の接続設定が登録済み | 要件のシナリオ「環境の画面の言語」の手順 1〜4。ブラウザの言語は、Playwright のブラウザの文脈の言語（`ja-JP`、`en-US`、`th`）で変える。Q と R を確かめたら削除してから 4 を行う（環境の数の上限に収めるため）。4 は P のコンテナの中で `applab env create` を実行する | 1 と 4 は日本語、2 と 3 は英語。判定は、環境の画面に出る文言と、環境のコンテナの中から読んだ claudecodeui の利用者の設定の言語（`ja`、設定なし）の両方で行う |

入れ子の Docker の作り直しのシナリオ（`DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`）は、NAS のマウントの追加を `applab nas add` で行う。

### 8-3. E2E の実行手段

ブラウザを自動で操作する道具は Playwright にする（承認日 2026-11-28）。

| 候補 | 評価 | 出典 URL | 確認日 |
|---|---|---|---|
| Playwright 1.65.2（Python 版）+ pytest 9.2.0 + pytest-playwright 0.10.0（採用） | バックエンドと同じ言語。複数の利用者の同時ログインを公式に想定。WebSocket に対応。公式イメージは amd64 と arm64 の両方 | https://pypi.org/pypi/playwright/json 、https://playwright.dev/python/docs/browser-contexts 、https://playwright.dev/python/docs/docker | 2026-11-28 |
| Selenium 4.54.0 + `selenium/standalone-chromium` | ブラウザーのコンテナが別に要る。1 コンテナの同時セッションは既定で 1 | https://pypi.org/pypi/selenium/json 、https://github.com/SeleniumHQ/docker-selenium/blob/trunk/README.md | 2026-11-28 |
| Cypress 16.4.0 | 同時に 2 つのブラウザーを操作できない。別のポートの画面は制約の多い書き方が要る | https://docs.cypress.io/app/references/trade-offs 、https://docs.cypress.io/api/commands/origin | 2026-11-28 |

- テスト用のコンテナは、公式イメージ `mcr.microsoft.com/playwright/python:v1.65.2-noble` に、同じ版の playwright、pytest、pytest-playwright、smbprotocol 1.17.0（SMB 共有の確認）、docker（コンテナの中のコマンドの実行と、基盤の起動し直し）を入れて作る。
- docker-compose に、テスト用のサービス `e2e` を、通常の起動では起動しないプロファイルで足す。テストのコード（`e2e/`）をマウントし、書き換えがすぐ反映されるようにする。サーバーの Docker のソケットを、このテスト用のコンテナにだけ渡す。
- プロファイル `mock` は、模擬の AI サーバーと模擬の Git サーバーを起動する。プロファイル `real` は模擬のサーバーを起動しない。
- コマンドと Web API のシナリオ（`applab`、管理用のコマンド、公開鍵の配布）は、実際に実行して、標準出力、標準エラー出力、終了コード、応答を確かめる。`applab` は環境のコンテナの中で、環境の利用者（`node`）として、作業フォルダで実行する。ブラウザの言語は、Playwright のブラウザの文脈ごとの言語の指定で変える。

### 8-4. E2E の実行コマンドと運用

`mock` モード（実装時と CI の必須ゴール）:

```
docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml
```

`real` モード（手動で実行する）:

```
docker compose -p applab-e2e --env-file .env --env-file e2e/env.real --profile real run --rm e2e pytest e2e --junitxml=e2e/results/e2e.xml
```

- テスト資産は `e2e/` に置く。結果は JUnit XML で `e2e/results/` に出す（git の管理外）。テストの実行系は pytest で、受け入れ判定は関数単位で照合する。
- `real_only` の印を付けたテスト（NAS を使う 2 つのシナリオ）は、`mock` モードでは選ばない（スキップにはしない）。この 2 つのシナリオと、それが確かめる要件は、`real` モードを実行するまで受け入れ判定で「未実行」と出る。
- `real` モードの前提: `.env` に NAS の接続先とセットのリポジトリがあること。AI の接続先を指定できる環境（LiteLLM プロキシ）が無い場合は、テストの前に、テスト用の利用者の環境で月額契約のログインを人が行う。開発用の Mac では、macOS の「ローカルネットワーク」で OrbStack を許可する。
- テスト環境は、本番と同じ docker-compose の定義を、別のプロジェクト名（`applab-e2e`）と別のポートと別の保存領域で起動する。値は `e2e/env.mock` と `e2e/env.real` に書く（接続先と認証情報は書かない）。テストが使う URL は、compose の中のサービス名で書く。
- テストは、始めに前回のテストが残した環境のコンテナ、ネットワーク、保存領域を消し、終わりにも自分が作ったものを消す。

モックの方式（承認日はすべて 2026-11-28）:

| DS-ID | 連携先 | 方式 | 理由 | 置き場所と内容 |
|---|---|---|---|---|
| `DS-TS-MOCK-AI-SERVER` | claudecodeui | ローカル HTTP サーバー。claudecodeui は本物を動かし、AI の接続先だけを模擬する | 改変しない本物の claudecodeui で、画面のログインの省略と最初の会話の開始を確かめるため | `external/claudecodeui/mock/`。FastAPI で作り、AI の API の会話の要求に、決まった文章の返事を、逐次の形式とまとめての形式の両方で返す。compose のサービス `mock-ai` として動かし、サーバーのポートに公開して、環境からは `host.docker.internal` で届く |
| `DS-TS-MOCK-GIT-SERVER` | セットのリポジトリ | ローカル HTTP サーバー。dulwich 1.2.22 に付属の配信機能で、テスト用のリポジトリを HTTP で配信する | 追加の製品が要らず、新しい版の追加をテストから行えるため | `external/skill-set-repository/mock/`。compose のサービス `mock-git` として動かす。起動のときに、最初の指示文を持つセット、持たないセット、アクセストークンが要るセットの 3 つを作る。テスト用のセットは `workspace/` を持ち、基盤がそれを読まないことを確かめるのに使う。テストは、このコンテナの中のコマンドの実行で新しい版を足す。`e2e/` からはシンボリックリンクで参照する |

Docker は模擬せず、どちらのモードでもテストを実行するマシンの本物の Docker を使う（基盤の役割がコンテナを動かすことで、模擬では確かめられないため）。NAS は模擬しない。

実装時と CI の必須ゴールは、`mock` モードの E2E の全件通過である。`real` モードは手動の実行だけを必須にする。テストが失敗したら、修正と再実行を繰り返し、全件が成功するまで続ける。

### 8-5. テスト以外で確かめる要件

| RQ-ID | 確認方法 | 確認結果 | 確認日 |
|---|---|---|---|
| `RQ-NF-INTERNAL-NETWORK-ONLY` | 本番のサーバーで、ポートを公開するアドレスが社内ネットワーク側のアドレスになっていること（`BIND_ADDRESS`）を、コンテナの一覧のポートの表示で見る | 未確認 | ― |
| `RQ-NF-CONCURRENT-USERS-5` | 本番のサーバーで、5 人が同時に環境を 1 つずつ稼働させ、どの環境の画面も開けて操作できることを見る。サーバーのメモリが「環境 1 つの上限 × 同時に稼働する数」より大きいことを確かめる | 未確認 | ― |
| `RQ-NF-AVAILABILITY-NOT-REQUIRED` | 設計書に、冗長化などの可用性のための構成が無いことを読んで確かめる | 確認済み（2-1 と 9-1 のサービスは 1 組だけで、9-3 に冗長化をしないと書いてある） | 2026-11-28 |
| `RQ-NF-MIGRATION-NOT-REQUIRED` | 設計書に、データの移行の手順が無く、空の DB から始まることを読んで確かめる | 確認済み（9-1 の初期化は空のテーブルを作るだけで、9-3 にデータ移行は無いと書いてある） | 2026-11-28 |
| `RQ-NF-AUDIT-TRAIL-NOT-REQUIRED` | 設計書に監査ログが無く、出すのが動作ログとエラーログだけであることを読んで確かめる | 確認済み（6-4 に監査ログは無いと書いてあり、第 10 章のログは動作ログとエラーログだけ） | 2026-11-28 |
| `RQ-NF-HTTPS-IN-PRODUCTION` | 本番のサーバーで証明書を設定し、基盤の画面、公開アプリ、環境の画面の URL が HTTPS で開け、HTTP では開けないことを見る | 未確認 | ― |
| `RQ-NF-MAC-AND-LINUX` | 開発用の Mac（OrbStack）と本番の Linux サーバーの両方で、E2E の `mock` モードが全件通ることを見る | 未確認 | ― |

## 9. 運用設計

### 9-1. 起動と構成

| DS-ID | 設計要素 | 内容 |
|---|---|---|
| `DS-OP-COMPOSE-STACK` | docker-compose の定義（`compose.yaml`） | サービスは `caddy`、`applab`（基盤）、`samba` の 3 つ。どれも再起動の方針を「止めない限り常に再起動」にし、`docker compose up -d` の 1 つのコマンドで起動する。サーバーの再起動のあとは Docker が 3 つのサービスと、稼働中だった環境のコンテナを自動で起動する。環境のイメージは、ビルド専用のサービス `environment-image` で作る。保存領域は、基盤のデータ（`applab-data`）、作業フォルダ（`applab-workspaces`）、環境の状態（`applab-env-state`）、SMB サーバーの状態（`applab-samba-state`）の 4 つ。基盤のコンテナにだけ、サーバーの Docker のソケットを渡す。冗長化はしない（可用性の要求が無いため）。テスト用のサービス（`unit`、`e2e`、`mock-ai`、`mock-git`）は、通常は起動しないプロファイルに置く |
| `DS-OP-NETWORK-BINDING` | ポートの公開 | `caddy` が、基盤の画面用のポート、公開アプリ用のポートの範囲、環境の画面用のポートの範囲を、`samba` が SMB 用のポートを、設定のアドレス（`BIND_ADDRESS`）に公開する。本番では社内ネットワーク側のアドレスを指定する |
| `DS-OP-CADDY-CONFIGURATION` | Caddy の設定（`caddy/`） | 公式イメージに起動スクリプトを足したイメージ。起動のとき、環境変数のポートの範囲と証明書の設定から、設定ファイルを生成する。基盤を呼ぶ名前は、基盤用のネットワークにしか無い別名（`applab-core`）にする（基盤は環境ごとの専用ネットワークにも参加するので、サービス名で呼ぶと、削除された環境のネットワーク側のアドレスに中継して失敗することがある）。基盤の画面用のポートは、`/gate` と `/internal` に 404 を返し、ほかを基盤へ中継する。公開アプリ用のポートは、基盤の判定（受けたポート番号をヘッダーで渡す）のあと、基盤のクッキーと送り先のヘッダーを取り除き、基盤が返した送り先へ中継する。中継に失敗したら「アプリは現在動いていません」を返す。環境の画面用のポートは、基盤の判定のあと、入るためのページは基盤へ、先頭のページで「入った」クッキーが無い通信は入るためのページへ移し、ほかは基盤のクッキーを取り除いて基盤が返した送り先へ中継する。実行中に設定を変えない |
| `DS-OP-TLS-CONFIGURATION` | HTTPS の設定 | 証明書と秘密鍵のファイル（`TLS_CERT_FILE`、`TLS_KEY_FILE`）を設定すると、Caddy がすべてのポートを HTTPS で待ち受け、基盤はクッキーに HTTPS だけで送る指定を付け、表示する URL を `https://` にする。設定しなければ HTTP で待ち受ける（開発用） |
| `DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND` | 環境のイメージ（`environment/Dockerfile`） | `node:22-bookworm` に、公開されている配布物の claudecodeui（npm パッケージ、版は 1.37.11 に固定）、Claude Code、`git`、`gh`、`glab`、Docker Engine と compose のプラグイン、Python 3、`applab` コマンド（`environment/tools/` の 2 つのファイルを `/usr/local/lib/applab/` に置き、起動用のスクリプトを `/usr/local/bin/applab` に置く）、起動スクリプト、確認用のスクリプトを入れる。`nas-mount` は入れない。claudecodeui のファイルは書き換えない。環境の利用者（番号 1000）を Docker を使えるグループに入れる |
| `DS-OP-ENVIRONMENT-ENTRYPOINT` | 環境の起動スクリプト（`environment/scripts/`） | コンテナの起動のたびに、次を順に行う。環境専用のネットワークの外と、そのネットワークのゲートウェイのアドレスからの新しい接続を捨てる設定を入れる（入れ子の Docker が公開したポートへの転送にも効く段で判定する）。Git の名前とメールアドレスを設定し、Git の種類に合う道具（`gh` か `glab`）と `git` の認証を、渡されたホスト名とアクセストークンで設定する。入れ子の Docker を起動し、30 秒以内に使えるようになったかを結果のファイルに書く（失敗しても先へ進む）。環境の利用者で claudecodeui をポート 3001 で起動する。プロジェクトとして開けるフォルダは作業フォルダに限る |
| `DS-OP-UNSAVED-CHECK-SCRIPT` | 削除の前の確認用のスクリプト（`environment/scripts/`） | 作業フォルダと、その直下のフォルダを 1 つずつ調べる。Git で管理していて、コミットしていない変更が無く、リモートに無いコミットも無いフォルダは「保管済み」とする。空のフォルダも「保管済み」とする。それ以外が 1 つでもあれば `unsaved`、無ければ `clean` と出す |
| `DS-OP-COMMON-SKILLS-WITH-SETTINGS-GUIDE` | 共通のスキル（`environment/common-skills/`） | 5 つのスキルの文書を基盤のイメージに入れる。どれも、AI が選択肢を示して質問する機能に頼らず、文章で質問するように書く。下の表 |
| `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | SMB サーバーのイメージ（`samba/`） | Debian 13 に samba パッケージを入れる。共有の定義は Samba の登録簿（実行中に足せる方式）で持つ。匿名の接続を許さない。環境の利用者と同じ番号の利用者を入れておく。全体の設定（`smb.conf` の `[global]`）に `veto files = /.env/` を書き、すべての共有で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（共有ごとの設定の既定になるので、作成済みの環境の共有にも、SMB サーバーを起動し直した時点で効く。出典: https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html の `veto files`、確認日 2026-11-29）。共有ごとの設定では `veto files` を書かない（全体の設定が上書きされるため） |
| `DS-OP-DATABASE-INITIALIZATION` | 初期化 | 基盤の起動のとき、DB のファイルが無ければ空のテーブルを作る（移行するデータは無い）。署名の鍵のファイルが無ければ作る。利用者が 1 人も居なければ、設定のユーザー名とパスワードで最初の管理者を作る。続けて起動時の整合（4-2）を行う |
| `DS-OP-ADMIN-CLEANUP-PROCEDURE` | 使われなくなった環境の片付け | サーバーを管理する人が、`docker compose exec applab python -m applab.cli list` で一覧を見て、`stop` か `delete` を実行する。入れ子の Docker のイメージの片付けは、環境のコンテナの中で Docker の片付けのコマンドを実行する。手順は README に書く |
| `DS-OP-SETTINGS-FILE-OPERATION` | 設定の変更 | セット、上限、既定値、連絡を変えるときは、`config/settings.yaml` を書き換えて `docker compose restart applab` を実行する。ポートの範囲、ホスト名、NAS の接続先を変えるときは、`.env` を書き換えて `docker compose up -d` を実行する。画面は設けない |
| `DS-OP-README` | README | 起動方法、最初の管理者でのログイン、設定の変更、片付け、テストの実行方法を `README.md` に書く |

共通のスキルの中身:

| スキル（フォルダの名前） | 中身 |
|---|---|
| `platform-settings` | 見出し「コマンドの使い方」: `applab` の操作の一覧（4-1）と、`--env` で対象の環境を選べること、時間のかかる操作は受け付けだけで終わること、出力と終了コードの読み方。見出し「秘密は .env に書く」: キー、アクセストークン、パスワードを会話やコマンドの引数に書かず、アプリの Git リポジトリの直下の `.env` に変数の名前（3-1）で書くこと、`.gitignore` に `.env` を足すこと、持ち主が自分で書くか AI に書かせること、要らなくなったら消すこと。見出し「頼まれたときだけ設定を変える」: 持ち主に頼まれたときだけ設定を変え、AI から設定を提案するのはよいこと、環境の削除と利用者の無効化は `--yes` の前に知らせを持ち主に伝えて返事をもらうこと、自分の環境の停止、削除、NAS のマウントの変更では会話が中断することを先に伝えること。見出し「1 つの環境では 1 つのアプリだけを作る」: 「作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする」「2 つ目のアプリは、別の環境を作って、そこで作る」の 2 つの文と、2 つ目のアプリを頼まれたら「別の環境を作ってください」と案内すること（`applab env create` で作れること） |
| `nas-mount` | NAS のマウントの頼み方。コマンドは `applab nas list`、`applab nas add`、`applab nas remove`（`--env` で対象の環境を選べる）。自分の環境への追加と解除では作り直しで会話が中断すること。フォルダの名前は 2026-11-29 まで `nas-mount` コマンドを案内していたときのまま（作成済みの環境で、再開のときに上書きされるようにするため） |
| `app-publishing` | アプリの公開と関門。持ち主に頼まれたら AI が `applab app add` で登録し、発行された URL を伝える手順。開ける人の指定を `applab viewer` で行えること。画面で登録してもらう手順は、持ち主が画面で行いたいときの方法として残す。誰が開けるか、署名付きの証明書のヘッダーの名前と中身、公開鍵の取得先、取得できないときは通信を拒むこと |
| `git-merge-request` | Git とマージリクエストの使い方。作業フォルダ（/workspace）そのものを 1 つのリポジトリにする。既存のリポジトリは作業フォルダに clone する。Git の接続先を `applab settings git` で変えられること |
| `docker-compose-app` | docker compose でのアプリの作り方（公開するポートの書き方、資源の上限、再起動の指定）。NAS のフォルダを使うときは `applab nas add` で頼む |

### 9-2. 設定値と環境変数

`config/settings.yaml`（見本を `config/settings.example.yaml` として置く。実際のファイルは git の管理外）:

| 名前 | 用途 | 既定値 | 必須 |
|---|---|---|---|
| `skill_sets` | セットの一覧（3-1 のセットの定義） | 空 | |
| `announcements` | 基盤からの連絡の文章の一覧 | 空 | |
| `max_environments_per_user` | 利用者 1 人が持てる環境の数 | 3 | |
| `environment_memory` | 環境 1 つのメモリの上限 | 4g | |
| `environment_cpus` | 環境 1 つの CPU の上限 | 2 | |
| `max_published_apps_per_environment` | 環境 1 つの公開アプリの数 | 5 | |
| `default_permission_mode` | 権限の扱いの既定 | auto | |

`.env`（変数名と用途の見本を `.env.example` として置く。接続先と認証情報の値はここにだけ書く）:

| 名前 | 用途 | 既定値 | 必須 |
|---|---|---|---|
| `PUBLIC_HOST` | 基盤のホスト名（URL と SMB 共有の接続先の表示に使う） | なし | ○ |
| `BIND_ADDRESS` | ポートを公開するサーバーのアドレス | 0.0.0.0 | |
| `PUBLIC_PORT` | 基盤の画面用のポート | 8080 | |
| `APP_PORT_START`、`APP_PORT_END` | 公開アプリ用のポートの範囲 | 20000、20099 | |
| `ENV_PORT_START`、`ENV_PORT_END` | 環境の画面用のポートの範囲 | 21000、21299 | |
| `SMB_PORT` | SMB 用のポート | 445 | |
| `ENV_SUBNET_BASE` | 環境専用のネットワークのアドレスの範囲 | 10.210.0.0/16 | |
| `TLS_CERT_FILE`、`TLS_KEY_FILE` | HTTPS の証明書と秘密鍵のファイル | 空（HTTP） | 本番では ○ |
| `INITIAL_ADMIN_USERNAME`、`INITIAL_ADMIN_PASSWORD` | 最初の管理者 | なし | ○ |
| `NAS_HOST`、`NAS_SHARE`、`NAS_USERNAME`、`NAS_PASSWORD`、`NAS_DOMAIN` | NAS の接続先と部署共通アカウント | 空（NAS を使わない） | |
| `NAS_APP_FOLDER` | アプリ用フォルダ（共有の直下からの相対パス）。空のときは、NAS の接続先があっても NAS を使わない扱いにする（共有の直下をマウントの範囲にしないため） | 空 | NAS を使うとき ○ |
| セットの定義の `token_env` に書いた名前 | セットのリポジトリのアクセストークン | なし | |

NAS の接続先が空のとき、`applab nas add` は「NAS は設定されていません」で断る。

環境の中の `applab` が読む環境変数は `APPLAB_INTERNAL_URL` と `APPLAB_ENV_TOKEN`（基盤がコンテナに渡す）。秘密を書く作業フォルダの `.env` は、基盤の設定ではなく 3-1 のデータモデルで扱う。

### 9-3. バックアップ、移行、可用性

- バックアップと復旧: 基盤としての機能は無い（要件に無い）。サーバーの運用で、4 つの保存領域を複製する。
- データ移行: 無い（要件に無い）。
- 可用性: 要求が無いので、構成は 1 台のサーバーの 1 組のコンテナとする。基盤を更新するときは、`docker compose up -d --build` で 3 つのサービスを入れ替える。その間、基盤の画面と公開アプリは使えないが、環境のコンテナは動き続ける。作成済みの環境は、持ち主が停止して再開したときに新しい環境のイメージ（`applab` コマンド）と共通のスキルになる。SMB サーバーの `.env` の設定は、基盤の更新で SMB サーバーが入れ替わった時点で効く。

## 10. ログ・監視・アラート・障害対応設計

| DS-ID | 設計要素 | 内容 |
|---|---|---|
| `DS-OP-LOGGING` | ログ | 基盤は、動作ログ（起動、環境への操作の開始と終了、権限の無い操作）とエラーログ（6-1 の表）を、時刻と種類を付けて標準出力に出す。Docker が保存し、`docker compose logs applab` で見る。キー、トークン、パスワードはログに出さない。環境の中のコマンドからの操作は、画面からの操作と同じ動作ログに出る。監査ログは無い。保存期間は決めない（Docker の設定に従う） |
| `DS-OP-FAILURE-RESPONSE` | 障害対応 | 下の表 |

監視・アラートの設計は必須ではないため、監視・アラートの内容と対応方法の記述は行わない。

| 想定する障害 | 気づき方 | 対応手順 | 復旧の確認 |
|---|---|---|---|
| NAS が止まった | 利用者が、環境の詳細画面の「NAS に接続できませんでした」か、アプリの書き込みの失敗で気づく | NAS を復旧する。持ち主が環境を停止して再開する | 警告が消え、マウント先に読み書きできる |
| 入れ子の Docker が起動しない | 利用者が、環境の詳細画面の「Docker を起動できませんでした」で気づく | 持ち主が環境を停止して再開する。直らなければ、サーバーを管理する人が環境のコンテナのログを見る | 警告が消え、環境の中で `docker` のコマンドが動く |
| セットのリポジトリに届かない | 利用者が、環境の作成の「セットを取得できませんでした」で気づく | リポジトリと設定の URL とアクセストークンを確かめる。エラーの環境を削除して作り直す | 環境が稼働中になる |
| サーバーのディスクが足りない | 環境の作成や入れ子の Docker のイメージの取得が失敗する。サーバーを管理する人が基盤のログで気づく | 管理用のコマンドで使われていない環境を削除する。環境の中で Docker の片付けのコマンドを実行する | サーバーの空き容量を見る |
| 環境が「作成中」のまま、または「エラー」になった | 利用者が環境の一覧で気づく | 基盤を起動し直すと、作成中のままの環境はエラーになる。エラーの環境は削除して作り直す。作業フォルダを残したいときは、サーバーを管理する人が保存領域から取り出す | 新しい環境が稼働中になる |
| 基盤、Caddy、SMB サーバーのコンテナが止まった | 利用者が画面を開けないことで気づく | Docker が自動で再起動する。戻らなければ `docker compose up -d` を実行し、ログを見る | 基盤の画面が開く |

## 11. 要件と設計の対応表

| DS-ID | 対応要件ID |
|---|---|
| `DS-SC-USERS-TABLE` | `RQ-DT-USER`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-CONNECTION-SETTINGS-TABLE` | `RQ-DT-CONNECTION-SETTINGS`, `RQ-DT-PLATFORM-DATABASE`, `RQ-DT-SECRET-PROTECTION` |
| `DS-SC-ENVIRONMENTS-TABLE` | `RQ-DT-ENVIRONMENT`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-PUBLISHED-APPS-TABLE` | `RQ-DT-PUBLISHED-APP`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-APP-VIEWERS-TABLE` | `RQ-DT-APP-VIEWER`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-SHARE-PERMISSIONS-TABLE` | `RQ-DT-SHARE-PERMISSION`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-NAS-MOUNTS-TABLE` | `RQ-DT-NAS-MOUNT`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-SETTINGS-FILE` | `RQ-DT-SETTINGS-FILE`, `RQ-NF-CONCURRENT-USERS-5` |
| `DS-SC-SKILL-SET-ENTRY` | `RQ-DT-SKILL-SET` |
| `DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-SC-DOTENV-SECRETS` | `RQ-DT-SECRET-IN-DOTENV`, `RQ-FT-READ-SECRETS-FROM-DOTENV` |
| `DS-SC-ENVIRONMENT-STORAGE` | `RQ-DT-ENVIRONMENT-DATA-RETENTION` |
| `DS-SC-SIGNING-KEY-FILE` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-LIMIT-ENVIRONMENT-COUNT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE` | `RQ-DT-ENVIRONMENT-CREATION-COMPLETED`, `RQ-DT-ENVIRONMENT-CREATION-FAILED`, `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-DEFAULT-AUTO-PERMISSION`, `RQ-NF-ENVIRONMENT-CREATION-3MIN`, `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-STOPPED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-RESUME-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-FN-RECREATE-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RECREATED`, `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-DELETED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-IF-LOGIN-SCREEN` | `RQ-UI-LOGIN-SCREEN` |
| `DS-IF-ENVIRONMENT-LIST-SCREEN` | `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-FT-MARK-SET-UPDATE` |
| `DS-IF-ENVIRONMENT-CREATE-SCREEN` | `RQ-UI-ENVIRONMENT-CREATE-SCREEN` |
| `DS-IF-ENVIRONMENT-DETAIL-SCREEN` | `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-IF-PERSONAL-SETTINGS-SCREEN` | `RQ-UI-PERSONAL-SETTINGS-SCREEN` |
| `DS-IF-USER-ADMIN-SCREEN` | `RQ-UI-USER-ADMIN-SCREEN` |
| `DS-IF-SETTINGS-COMMAND` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-DT-SECRET-IN-DOTENV` |
| `DS-IF-ADMIN-CLI` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` |
| `DS-IF-AUTH-API` | `RQ-FT-AUTHENTICATE-USER`, `RQ-UI-LOGIN-SCREEN` |
| `DS-IF-USER-API` | `RQ-FT-MANAGE-USERS`, `RQ-UI-USER-ADMIN-SCREEN` |
| `DS-IF-CONNECTION-SETTINGS-API` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-UI-PERSONAL-SETTINGS-SCREEN` |
| `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-UI-ENVIRONMENT-CREATE-SCREEN`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-IF-PUBLISHED-APP-API` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS`, `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-IF-SHARE-PERMISSION-API` | `RQ-FT-SET-SHARE-PERMISSIONS`, `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-IF-SIGNING-KEY-API` | `RQ-UI-SIGNING-KEY-API` |
| `DS-IF-GATE-API` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-IF-DOCKER-CREATE-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-START-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-STOP-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-REMOVE-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-INSPECT-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-EXEC-IN-CONTAINER` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-CREATE-NETWORK` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-NF-ENVIRONMENT-ISOLATION` |
| `DS-IF-DOCKER-REMOVE-NETWORK` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-CONNECT-NETWORK` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-DOCKER-DISCONNECT-NETWORK` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-IF-CCUI-GET-AUTH-STATUS` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-REGISTER-USER` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-LOGIN` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-CREATE-API-KEY` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-COMPLETE-ONBOARDING` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-START-CONVERSATION` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-IF-CCUI-GET-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-GIT-CLONE-SHALLOW` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-IF-GIT-LS-REMOTE` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-IF-NAS-CREATE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE`, `RQ-DT-SECRET-PROTECTION` |
| `DS-IF-NAS-REMOVE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-IF-NAS-PROBE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE` |
| `DS-CL-SETTINGS` | `RQ-DT-SETTINGS-FILE`, `RQ-OP-SETTINGS-BY-FILE` |
| `DS-CL-PASSWORD-HASHER` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-CL-SESSION-MANAGER` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-CL-IDENTITY-SIGNER` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-CL-DOMAIN-ERROR` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-CL-USER-SERVICE` | `RQ-FT-MANAGE-USERS`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-CL-CONNECTION-SETTINGS-SERVICE` | `RQ-FT-REGISTER-CONNECTION-SETTINGS` |
| `DS-CL-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-CL-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-PROVIDE-GIT-TOOLS` |
| `DS-CL-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE` |
| `DS-CL-PUBLISHED-APP-SERVICE` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS` |
| `DS-CL-SHARE-SERVICE` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-CL-NAS-MOUNT-SERVICE` | `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-CL-GATE-SERVICE` | `RQ-FT-GATE-APP-ACCESS` |
| `DS-CL-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-CL-DOCKER-CLIENT` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-CL-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-CL-GIT-REPOSITORY-CLIENT` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-CL-NAS-VOLUME-CLIENT` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-FN-BEGIN-OPERATION` | `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-FN-LOAD-OWNED-ENVIRONMENT` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP` |
| `DS-FN-REQUIRE-ADMIN` | `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-FT-MANAGE-USERS` |
| `DS-FN-REQUIRE-SAME-ORIGIN` | `RQ-NF-ENVIRONMENT-ISOLATION` |
| `DS-FN-RECONCILE-ON-STARTUP` | `RQ-OP-COMPOSE-STARTUP` |
| `DS-FN-STOP-ENVIRONMENTS-OF-USER` | `RQ-FT-STOP-DISABLED-USER-ENVIRONMENTS`, `RQ-DT-ENVIRONMENT-STOPPED` |
| `DS-FN-BUILD-CONTAINER-SPEC` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-DT-SECRET-PROTECTION` |
| `DS-FN-START-FIRST-CONVERSATION` | `RQ-FT-START-FIRST-CONVERSATION`, `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-FN-CHECK-UNSAVED-CHANGES` | `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` |
| `DS-FN-APPLY-SKILL-SET-TO-HOME` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-FN-CHECK-SET-UPDATE` | `RQ-FT-MARK-SET-UPDATE` |
| `DS-FN-ALLOCATE-PUBLIC-PORT` | `RQ-FT-LIMIT-PUBLISHED-APPS`, `RQ-FT-PUBLISH-APP` |
| `DS-FN-VALIDATE-NAS-MOUNT` | `RQ-FT-RESTRICT-NAS-MOUNT-RANGE` |
| `DS-FN-DECIDE-APP-ACCESS` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-SET-APP-VIEWERS` |
| `DS-FN-DECIDE-ENVIRONMENT-ACCESS` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-FN-ISSUE-IDENTITY-TOKEN` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-FN-ENSURE-INITIAL-ADMIN` | `RQ-FT-MANAGE-USERS` |
| `DS-FN-MASK-SECRET` | `RQ-DT-SECRET-PROTECTION`, `RQ-DT-SECRET-IN-DOTENV` |
| `DS-FN-CHOOSE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-WRITE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-READ-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-RESOLVE-COMMAND-CALLER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-REQUIRE-ADMIN-OWNER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP` |
| `DS-FN-MERGE-CONNECTION-SETTINGS` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV` |
| `DS-FN-READ-DOTENV-SECRETS` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-DT-SECRET-IN-DOTENV` |
| `DS-MD-MAIN` | `RQ-OP-COMPOSE-STARTUP` |
| `DS-MD-CONFIG` | `RQ-DT-SETTINGS-FILE` |
| `DS-MD-DATABASE` | `RQ-DT-PLATFORM-DATABASE` |
| `DS-MD-MODELS` | `RQ-DT-PLATFORM-DATABASE` |
| `DS-MD-SECURITY` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-MD-ERRORS` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-MD-USER-SERVICE` | `RQ-FT-MANAGE-USERS`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-MD-CONNECTION-SETTINGS-SERVICE` | `RQ-FT-REGISTER-CONNECTION-SETTINGS` |
| `DS-MD-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE` |
| `DS-MD-PUBLISHED-APP-SERVICE` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS` |
| `DS-MD-SHARE-SERVICE` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-MD-NAS-MOUNT-SERVICE` | `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-MD-GATE-SERVICE` | `RQ-FT-GATE-APP-ACCESS` |
| `DS-MD-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-MD-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-API-DEPENDENCIES` | `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-MD-AUTH-API` | `RQ-FT-AUTHENTICATE-USER` |
| `DS-MD-USER-API` | `RQ-FT-MANAGE-USERS` |
| `DS-MD-CONNECTION-SETTINGS-API` | `RQ-FT-REGISTER-CONNECTION-SETTINGS` |
| `DS-MD-ENVIRONMENT-API` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-PUBLISHED-APP-API` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS` |
| `DS-MD-SHARE-PERMISSION-API` | `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-MD-SIGNING-KEY-API` | `RQ-UI-SIGNING-KEY-API` |
| `DS-MD-GATE-API` | `RQ-FT-GATE-APP-ACCESS` |
| `DS-MD-COMMAND-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-MD-ADMIN-CLI` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` |
| `DS-MD-APPLAB-TOOL` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND` |
| `DS-MD-APPLAB-SECRETS-TOOL` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ` |
| `DS-MD-DOCKER-CLIENT` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-MD-CLAUDECODEUI-CLIENT` | `RQ-EX-START-CONVERSATION-BY-API`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-GIT-REPOSITORY-CLIENT` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-MD-NAS-VOLUME-CLIENT` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-MD-FRONTEND-MAIN` | `RQ-UI-LOGIN-SCREEN`, `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-FRONTEND-APP` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-FRONTEND-ROUTER` | `RQ-UI-LOGIN-SCREEN` |
| `DS-MD-FRONTEND-API` | `RQ-UI-LOGIN-SCREEN`, `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-FRONTEND-VUETIFY` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-LOGIN-VIEW` | `RQ-UI-LOGIN-SCREEN` |
| `DS-MD-ENVIRONMENT-LIST-VIEW` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-ENVIRONMENT-CREATE-VIEW` | `RQ-UI-ENVIRONMENT-CREATE-SCREEN` |
| `DS-MD-ENVIRONMENT-DETAIL-VIEW` | `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-MD-PERSONAL-SETTINGS-VIEW` | `RQ-UI-PERSONAL-SETTINGS-SCREEN` |
| `DS-MD-USER-ADMIN-VIEW` | `RQ-UI-USER-ADMIN-SCREEN` |
| `DS-TS-USER-ADMINISTRATION-E2E` | `RQ-TS-VERIFY-USER-ADMINISTRATION`, `RQ-DT-USER`, `RQ-NF-PASSWORD-AUTHENTICATION` |
| `DS-TS-CONNECTION-SETTINGS-E2E` | `RQ-TS-VERIFY-CONNECTION-SETTINGS`, `RQ-DT-CONNECTION-SETTINGS` |
| `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-DT-SKILL-SET`, `RQ-DT-ENVIRONMENT` |
| `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE`, `RQ-OP-SETTINGS-BY-FILE` |
| `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS` |
| `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-TS-OWNER-ONLY-ACCESS-E2E` | `RQ-TS-VERIFY-OWNER-ONLY-ACCESS` |
| `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `RQ-TS-VERIFY-APP-PUBLISHING-AND-GATE`, `RQ-DT-PUBLISHED-APP`, `RQ-DT-APP-VIEWER` |
| `DS-TS-APP-PUBLISHING-LIMITS-E2E` | `RQ-TS-VERIFY-APP-PUBLISHING-LIMITS` |
| `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `RQ-TS-VERIFY-WORKSPACE-SMB-SHARE`, `RQ-DT-SHARE-PERMISSION` |
| `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `RQ-TS-VERIFY-NAS-MOUNT-BY-COMMAND`, `RQ-DT-NAS-MOUNT` |
| `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP` |
| `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E` | `RQ-TS-VERIFY-NESTED-DOCKER-COMPOSE-APP` |
| `DS-TS-ADMIN-CLEANUP-CLI-E2E` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` |
| `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E` | `RQ-TS-VERIFY-APP-PUBLISHING-BY-COMMAND` |
| `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-OPERATIONS-BY-COMMAND` |
| `DS-TS-SECRETS-FROM-DOTENV-E2E` | `RQ-TS-VERIFY-SECRETS-FROM-DOTENV` |
| `DS-TS-MISSING-DOTENV-VARIABLE-E2E` | `RQ-TS-VERIFY-MISSING-DOTENV-VARIABLE` |
| `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` |
| `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-SETTINGS` |
| `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER` |
| `DS-TS-MOCK-AI-SERVER` | `RQ-EX-START-CONVERSATION-BY-API` |
| `DS-TS-MOCK-GIT-SERVER` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-OP-COMPOSE-STACK` | `RQ-OP-COMPOSE-STARTUP`, `RQ-NF-AVAILABILITY-NOT-REQUIRED`, `RQ-NF-MAC-AND-LINUX` |
| `DS-OP-NETWORK-BINDING` | `RQ-NF-INTERNAL-NETWORK-ONLY` |
| `DS-OP-CADDY-CONFIGURATION` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PASS-SIGNED-IDENTITY`, `RQ-NF-ENVIRONMENT-ISOLATION` |
| `DS-OP-TLS-CONFIGURATION` | `RQ-NF-HTTPS-IN-PRODUCTION` |
| `DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND` | `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-UI-SETTINGS-COMMAND` |
| `DS-OP-ENVIRONMENT-ENTRYPOINT` | `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE` |
| `DS-OP-UNSAVED-CHECK-SCRIPT` | `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` |
| `DS-OP-COMMON-SKILLS-WITH-SETTINGS-GUIDE` | `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-GUIDE-SETTINGS-COMMAND`, `RQ-FT-ONE-APP-PER-ENVIRONMENT` |
| `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-HIDE-DOTENV-FROM-SMB` |
| `DS-OP-DATABASE-INITIALIZATION` | `RQ-DT-PLATFORM-DATABASE`, `RQ-NF-MIGRATION-NOT-REQUIRED` |
| `DS-OP-ADMIN-CLEANUP-PROCEDURE` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` |
| `DS-OP-SETTINGS-FILE-OPERATION` | `RQ-OP-SETTINGS-BY-FILE` |
| `DS-OP-README` | `RQ-OP-COMPOSE-STARTUP` |
| `DS-OP-LOGGING` | `RQ-NF-AUDIT-TRAIL-NOT-REQUIRED` |
| `DS-OP-FAILURE-RESPONSE` | `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE` |

### 11-1. 除外要件

除外要件は無い。
