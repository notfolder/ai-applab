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
| 画面の規模 | ある | 7 画面。環境と本番環境の状態の変化を画面に反映する |
| データの規模と構造 | ある | 利用者 100 件未満、環境 300 件未満、本番環境 300 件未満。単純な親子で集計は無い |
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
| フレームワーク | FastAPI 0.165、Vue 3.5 + Vuetify 4.3 + Vue Router 5 + Vite 8.4 | チームの技術。7 画面の入力と一覧の部品がそろっている |
| DB | SQLite 3 + SQLAlchemy 2.1 | 利用者 100 件未満、環境 300 件未満、本番環境 300 件未満で集計が無い |
| リバースプロキシ | Caddy 2.11.9（公式イメージ `caddy:2.11.9`） | 関門に要る動きを実機で確かめた |
| SMB サーバー | Debian 13 + samba パッケージの自作イメージ | 保守の期限が最も長い |
| 環境のイメージ | `node:22-bookworm` + claudecodeui 1.37.11 + Claude Code + Docker Engine + Git の道具 | 評価で動作を確かめた構成。Node.js 22 系のサポートは 2027-04-30 までで、それまでに 24 系か 26 系へ上げる |
| 実行形態 | コンテナ（docker-compose） | 技術制約 |
| 周辺のライブラリ | argon2-cffi 25.1.0（パスワードの保存）、PyJWT 2.15.1（ログインのクッキーと署名付きの証明書）、pydantic-settings 2.16.3（設定の読み込み）、uvicorn 0.54.0（サーバー） | 保守されている。python-jose は修正版の無い重大な脆弱性があるので使わない |
| 本番の調査の中継 | 基盤の中に自作する。Python の asyncio の TCP サーバーで HTTP の要求を読み、許す操作の表で判定して記録し、本番環境の入れ子の Docker の Engine API へ渡す。`docker exec` の作成の要求は本文を読んで実行するコマンドを記録し、通信の切り替え（Upgrade）のあとは両方向にそのまま流す | 許す操作の判定と記録を、依存を増やさずに自分で決められる |
| 本番環境のコンテナのイメージ | `debian:bookworm-slim` に、環境と同じ取得元（Docker 社の apt）から `docker-ce` と compose のプラグインと buildx のプラグインを入れる（buildx のプラグインが無いと、docker compose の build が BuildKit を使わない古い作り方になり、環境と動きが変わるため） | 入れ子の Docker と docker compose だけを持つ最小の構成 |
| メールの送信 | Python の標準ライブラリ `smtplib` を、`asyncio.to_thread` で別のスレッドで動かす | 依存が増えない。送るのは 1 日に数十通 |
| 監視の動かし方 | FastAPI の lifespan（`src/applab/main.py`）で、1 分ごとに回る asyncio の処理を 1 つ始める。90 日を過ぎた中継の記録を消す処理も同じところで動かす。基盤は uvicorn の 1 つのプロセスで動くので、二重に動かない | 部品を増やさない |
| E2E のメールの確かめ方 | mock と real のどちらのモードでも、E2E の compose に Mailpit（`axllent/mailpit:v1.34.0`）を足し、届いたメールを Mailpit の API で確かめる。単体テストは `smtplib` を差し替える | 開発用の Mac から社内のメールサーバーに届かない |
| claudecodeui のプロジェクトの作成 | 既存の claudecodeui の連携ライブラリ（httpx の上の独自の薄い包み）に、`POST /api/projects/create-project` を呼ぶ操作を 1 つ足す。新しいライブラリは入れない | プロジェクトの作成と worktree の作成を、使い捨てのコンテナで動くことを確かめた（`external/claudecodeui/docs/research.md` の 2026-11-30 の接続テスト） |
| E2E のアプリのリポジトリを置く Git サーバー | git 標準の配信機能（`git http-backend`）を lighttpd の CGI で動かすコンテナ（`alpine:3.22` に `git`、`git-daemon`、`lighttpd` を入れる。この Mac の中のセットのリポジトリ `external/skill-set-repository/local/` と同じ作り）を E2E に足し、Basic 認証でアクセストークンを確かめる。mock と real の両方のモードで使う | push とリモートの既定のブランチの扱いが git そのものなので、GitLab や GitHub と同じ動きになる。軽く、認証の失敗のシナリオも両方のモードで確かめられる |

ユーザー承認の記録: 2026-11-28 に依頼者が、バックエンド、画面、DB、リバースプロキシ、SMB サーバーのすべてを上の選定結果で承認した。2026-11-30 に依頼者が、本番の調査の中継、本番環境のコンテナのイメージ、メールの送信、監視の動かし方、E2E のメールの確かめ方を上の選定結果で承認した（`.history/20261130-production-environment/design_decisions.md`）。2026-11-30 に依頼者が、claudecodeui のプロジェクトの作成と E2E のアプリのリポジトリを置く Git サーバーを上の選定結果で承認した（`.history/20261130-app-folder-clone-and-push-gate/design_decisions.md`）。

### 1-5. フロントエンドとバックエンドを分ける構成

- フロントエンド: Vite でビルドした静的なファイルを、基盤のコンテナのイメージに入れる。基盤（FastAPI）が配信する。
- バックエンド: Caddy が利用者の通信を受けて基盤へ中継する。API のパスの接頭辞は `/api` に統一する。Caddy からの問い合わせ用の `/gate` と、環境の中からの依頼用の `/internal` は、利用者のブラウザからは届かない（Caddy が基盤の画面用のポートで 404 を返す）。
- 認証境界の位置: 基盤。基盤の API、環境の画面、公開アプリのどれも、基盤が発行したログインのクッキーを基盤が確かめる。

## 2. システム構成

### 2-1. コンポーネント一覧

| コンポーネント | 実体 | 役割 | 根拠となる要件 |
|---|---|---|---|
| リバースプロキシ | Caddy のコンテナ | 基盤の画面用、公開アプリ用、環境の画面用のポートで通信を受ける。公開アプリと環境の画面への通信は、中継の前に基盤へ問い合わせる | アプリの公開、関門、環境の画面 |
| 基盤 | FastAPI のコンテナ（画面の静的なファイルと SQLite を含む）。同じプロセスの中で、本番の調査の中継（ポート 2375）と監視の処理が動く | ログイン、利用者と接続設定の管理、環境の作成と操作、公開アプリと共有の権限の管理、関門の判定、署名付きの証明書の発行、本番環境の作成と操作、リリース、本番の `.env` の管理、起動の確認、本番の調査の中継と記録、監視、通知のメールの送信、持ち主の変更 | 機能要件の全体 |
| SMB サーバー | Samba のコンテナ | 作業フォルダを SMB 共有として開く | 作業フォルダの SMB 共有 |
| 環境 | 利用者ごとのコンテナ（claudecodeui、Claude Code、Git の道具、入れ子の Docker、`applab` コマンド） | AI 開発環境。1 つの環境で 1 つのアプリを作る。作業フォルダ（`/workspace/<環境の名前>`）そのものがアプリの Git リポジトリになる。worktree は `/workspace/<環境の名前>-worktrees` に作られる。`/workspace` の直下には利用者は書き込めない。作成のときにリポジトリの URL があれば、基盤の指示で作業フォルダへ clone する | 環境の作成、リポジトリの clone、入れ子の Docker、Git の道具、基盤の設定のコマンド |
| 本番環境 | 環境ごとに 1 つまでのコンテナ（入れ子の Docker と docker compose だけ。claudecodeui、AI、Git の道具、作業フォルダ、SMB 共有、`applab` は無い） | 部門の人が使う本番のアプリを、リリースされた版で動かす | 本番環境の作成、リリース、本番環境の操作 |
| Docker | サーバーの Docker | 環境と本番環境のコンテナ、ネットワーク、NAS の保存領域を作る | Docker との連携 |
| セットのリポジトリ | 社内外の Git リポジトリ | セットの中身の取得元 | セットの取得 |
| アプリのリポジトリの Git のホスト | 利用者の接続設定の Git のホスト（社内の GitLab、GitHub など） | 作業フォルダのリポジトリのリモート `origin` を置く。環境の中の `git` が、clone、取り込み、push で接続する（基盤は接続しない） | リポジトリの clone、本番環境の作成とリリースの前の push 済みの確かめ |
| NAS | 部署の NAS | アプリのデータの置き場 | NAS のマウント |
| 社内のメール中継サーバー | 社内の SMTP サーバー（ポート 587、STARTTLS、送信専用のアカウント） | 通知のメールを持ち主へ届ける | 通知のメール |

### 2-2. システム全体構成図

```mermaid
flowchart TB
    BR[利用者と部門の人のブラウザ]
    PC[利用者の PC]
    subgraph SV[サーバー docker-compose]
        CD[リバースプロキシ Caddy]
        PF[基盤 FastAPI と画面と SQLite]
        RL[本番の調査の中継 基盤の中]
        MN[監視 基盤の中]
        SM[SMB サーバー Samba]
        EA[環境 A]
        PA[環境 A の本番環境]
        WS[(作業フォルダの保存領域)]
        ST[(環境の状態の保存領域)]
        PS[(本番環境の保存領域)]
    end
    DK[サーバーの Docker]
    ML[社内のメール中継サーバー]
    GR[セットのリポジトリ]
    GH[アプリのリポジトリの Git のホスト]
    NS[部署の NAS]
    BR --> CD
    PC --> SM
    CD --> PF
    CD --> EA
    CD --> PA
    PF --> DK
    PF --> GR
    PF --> EA
    PF --> SM
    EA -->|clone 取り込み push| GH
    EA -->|Docker のコンテキスト prod| RL
    RL -->|許した操作だけ| PS
    MN -->|HTTP で接続を試す| PA
    MN -->|通知のメール| ML
    PF --> PS
    SM --> WS
    EA --> WS
    EA --> ST
    PA --> PS
    EA --> NS
    PA --> NS
```

### 2-3. コンポーネント間のインターフェースとデータフロー

| 送り元 | 送り先 | 手段 | 内容 |
|---|---|---|---|
| ブラウザ | リバースプロキシ | HTTP（本番は HTTPS）、WebSocket | 基盤の画面と API、環境の画面、公開アプリ |
| リバースプロキシ | 基盤 | HTTP | 基盤の画面と API の中継。公開アプリと環境の画面への通信ごとの、ログインと権限と送り先の問い合わせ |
| リバースプロキシ | 環境 | HTTP、WebSocket | 環境の画面（ポート 3001）と、公開アプリ（登録されたポート）への中継。公開アプリへは署名付きの証明書をヘッダーに付ける |
| 基盤 | Docker | Docker Engine API（ソケット） | コンテナ、ネットワーク、NAS の保存領域の操作。環境と SMB サーバーの中でのコマンドの実行 |
| 基盤 | 環境の中の claudecodeui | HTTP | 認証の状態の取得、利用者の登録、ログイン、初回の案内の完了、プロジェクトの作成（作業フォルダの場所と表示の名前）、利用者の設定（画面の言語）の読み取りと書き込み |
| 基盤 | セットのリポジトリ | Git（HTTPS） | セットの取得、最新の版の確認 |
| 環境の中の `applab` | 基盤 | HTTP（環境専用のネットワークの中） | 持ち主が画面でできる操作の依頼（公開アプリ、開ける人、SMB 共有の権限、環境、セットの一覧、NAS のマウント、接続設定、パスワード、利用者の管理）と、本番環境の操作（作成、詳細、リリース、前の版に戻す、再起動、停止、再開、削除、本番の `.env`、上限、起動を待つ時間、中継の記録）、`--prod` を付けた公開アプリ・開ける人・NAS のマウント、持ち主の変更。本番の秘密は依頼の本文で送る |
| 利用者の PC | SMB サーバー | SMB（ポート 445） | 作業フォルダの読み書き |
| 環境と本番環境 | NAS | SMB（Docker の保存領域として） | アプリ用フォルダの中のフォルダの読み書き |
| 公開アプリ | 基盤 | HTTP（基盤の画面用のポート） | 署名を確かめる公開鍵の取得 |
| 環境の中の `docker`（コンテキスト `prod`） | 基盤の本番の調査の中継 | HTTP（環境専用のネットワークの中、基盤のポート 2375）。通信の切り替え（`Upgrade: tcp`）を含む | Docker Engine API の要求。ヘッダー `X-Applab-Env-Token` に環境の合言葉を付ける |
| 基盤の本番の調査の中継 | 本番環境の入れ子の Docker | Docker Engine API（本番環境の保存領域の中の unix ソケット） | 許した操作の要求をそのまま渡し、応答をそのまま返す |
| 基盤 | 環境 | Docker Engine API（サーバーの Docker の、コンテナの中でのコマンドの実行） | 作業フォルダの `git` のコマンドを環境の利用者として実行する。環境の作成のときのリポジトリの clone、本番環境の作成とリリースの前のリモートの最新の取り込みとリモートの既定のブランチの取り直しと push 済みの確かめ、リリースの前の確かめ、指定のコミットの中身の取り出し（`git archive` の出力を受け取る）、既定のブランチの名前の読み取り、削除の前の確認 |
| 環境の中の `git` | アプリのリポジトリの Git のホスト | Git（HTTPS、HTTP、SSH） | clone、取り込み（`fetch`）、リモートの既定のブランチの問い合わせ、push。基盤の指示で動くときは、アクセストークンを HTTP のヘッダーで渡す。利用者と AI が動かすときは、環境の起動スクリプトが設定した `git` の認証を使う |
| 基盤 | 本番環境 | Docker Engine API（サーバーの Docker の、コンテナの中でのコマンドの実行と、コンテナの上限の変更） | `docker compose` の起動、再起動、サービスの一覧。メモリと CPU の上限の変更 |
| 基盤の監視と起動の確認 | 本番環境の中の公開アプリ | HTTP（本番環境専用のネットワークの中） | `GET /` で接続を試す |
| リバースプロキシ | 本番環境 | HTTP、WebSocket | 本番の公開アプリへの中継（関門の判定のあと）。署名付きの証明書をヘッダーに付ける |
| 基盤 | 社内のメール中継サーバー | SMTP（ポート 587、STARTTLS、SMTP AUTH） | 通知のメール |

### 2-4. ネットワーク構成図

```mermaid
flowchart LR
    subgraph LAN[社内ネットワーク]
        BR[ブラウザと PC]
        ML[社内のメール中継サーバー]
    end
    subgraph HOST[サーバーが公開するポート]
        P1[基盤の画面用のポート 1 つ]
        P2[公開アプリ用のポートの範囲 既定 20000 から 20999]
        P3[環境の画面用のポートの範囲 既定 21000 から 21299]
        P4[SMB 用のポート 445]
    end
    subgraph CORE[基盤用のネットワーク]
        CD[Caddy]
        PF[基盤 ポート 8000 と中継のポート 2375]
        SM[Samba]
    end
    subgraph NA[環境 A 専用のネットワーク]
        EA[環境 A]
    end
    subgraph NP[環境 A の本番環境専用のネットワーク]
        PA[環境 A の本番環境]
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
    CD --- PA
    PF --- EA
    PF --- PA
    PF --> ML
```

- 環境ごとに専用の Docker ネットワークを 1 つ作り、その環境、Caddy、基盤の 3 つだけが入る。環境どうしは同じネットワークに居ないので、直接は通信できない。
- Docker ネットワークどうしの通信を止めない実行環境（開発用の Mac の OrbStack。送り元をネットワークのゲートウェイのアドレスに書き換えて届ける）でも環境どうしが通信できないよう、環境の起動スクリプトが、環境専用のネットワークの外とゲートウェイのアドレスからの新しい接続を捨てる（第 9 章）。環境の利用者は特権を持つので自分の環境のこの設定は外せるが、ほかの環境の側の設定は残る。
- 環境のコンテナは、サーバーのポートを 1 つも公開しない。公開アプリと環境の画面へは、Caddy を通る経路しか無い。
- 環境専用のネットワークのアドレスは、設定のアドレスの範囲（既定 `10.210.0.0/16`）を 16 個ずつ（`/28`）に区切って、環境ごとに 1 つ割り当てる。Docker の既定のアドレスの範囲はネットワークを 30 個ほどしか作れないため。
- 環境のコンテナには、サーバー自身を指す名前 `host.docker.internal` を登録する。E2E テストで、AI の接続先を模擬するサーバーと、アプリのリポジトリを置く E2E の Git サーバーに届くようにするため。
- 環境からアプリのリポジトリの Git のホストへは、Git の道具と同じく、環境のコンテナの外向きの通信で届く（clone、リモートの取り込み、push）。基盤そのものは Git のホストに接続しない。
- 本番環境ごとに専用の Docker ネットワークを 1 つ作り、その本番環境、Caddy、基盤の 3 つだけが入る。環境と本番環境は同じネットワークに居ないので、直接は通信できない。アドレスは、本番環境用のアドレスの範囲（設定 `PROD_SUBNET_BASE`、既定 `10.211.0.0/16`）を `/28` ずつに区切って、本番環境ごとに 1 つ割り当てる（環境の範囲と分けるので、割り当ての重なりを本番環境のテーブルの一意制約だけで防げる）。
- 本番環境の起動スクリプトも、環境と同じく、本番環境専用のネットワークの外とゲートウェイのアドレスからの新しい接続を捨てる（Docker ネットワークどうしの通信を止めない OrbStack でも、環境から本番環境に届かないようにするため）。
- 本番環境の入れ子の Docker は、TCP のポートで待ち受けない。待ち受けるのは、本番環境の中の既定の unix ソケットと、本番環境の保存領域の中の中継用の unix ソケットの 2 つだけ。基盤だけがこの保存領域をマウントしているので、入れ子の Docker に届くのは、本番環境の中と基盤の中継だけになる。
- 環境から本番環境の入れ子の Docker への経路は、「環境 → 基盤のポート 2375（環境専用のネットワークの中）→ 基盤 → unix ソケット → 本番環境の入れ子の Docker」の 1 つだけ。中継のポートはサーバーに公開せず、Caddy も中継しないので、ブラウザからは届かない。
- 本番環境のコンテナは、サーバーのポートを 1 つも公開しない。本番の公開アプリへは、Caddy を通る経路しか無い。

## 3. データ設計

### 3-1. データモデル

DB は必要である。基盤を再起動しても、誰のどの環境か、どのアプリを誰に公開しているかを失わないため。製品は第 1 章で選んだ SQLite で、ファイルは基盤のデータ用の保存領域（`/data/applab.db`）に置く。環境の画面の言語は DB に持たず、環境の作成の受け付けから環境の用意の実行へ、処理の引数で渡す（基盤が作成の途中で起動し直すと、作成中の環境はエラーになり、言語を覚えておく必要が無いため）。旧い形の DB からの移し替えは作らない。環境に入れたセットを別のテーブル `environment_skill_sets` に持つ形にしたときに、開発用の基盤のデータを消して作り直したため（9-1 の初期化と「セットを組み合わせる変更のための作り直し」）。旧い形の DB のまま基盤を起動したら、起動を止めて作り直しを案内する。リポジトリの URL は保存しない（環境の作成の受け付けから環境の用意の実行へ、処理の引数で渡す。基盤が作成の途中で起動し直すと、作成中の環境はエラーになるので、覚えておく必要が無い）。

```mermaid
erDiagram
    users ||--o| connection_settings : has
    users ||--o{ environments : owns
    environments ||--o{ environment_skill_sets : includes
    environments ||--o| production_environments : pairs
    environments ||--o{ published_apps : has
    production_environments ||--o{ published_apps : has
    published_apps ||--o{ app_viewers : allows
    users ||--o{ app_viewers : is_allowed
    environments ||--o{ share_permissions : grants
    users ||--o{ share_permissions : is_granted
    environments ||--o{ nas_mounts : has
    production_environments ||--o{ nas_mounts : has
    production_environments ||--o{ released_versions : keeps
    production_environments ||--o{ production_dotenv_items : has
    production_environments ||--o{ relay_records : records
```

| DS-ID | データモデル | 内容 |
|---|---|---|
| `DS-SC-USERS-TABLE` | `users` テーブル | 利用者 |
| `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN` | `connection_settings` テーブル | 接続設定。Git のアクセストークンは任意。種類が GitHub の行のホスト名は `github.com` を書く（下の表） |
| `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS` | `environments` テーブル | 環境。環境に入れたセットは `environment_skill_sets` に持つ（下の表） |
| `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE` | `environment_skill_sets` テーブル | 環境に入れたセット。環境と選んだセットの組ごとに 1 行（下の表） |
| `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION` | `published_apps` テーブル | 環境か本番環境のどちらか一方に属する公開アプリ |
| `DS-SC-APP-VIEWERS-TABLE` | `app_viewers` テーブル | 開ける人の指定 |
| `DS-SC-SHARE-PERMISSIONS-TABLE` | `share_permissions` テーブル | 共有の権限 |
| `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION` | `nas_mounts` テーブル | 環境か本番環境のどちらか一方に属する NAS のマウント |
| `DS-SC-SETTINGS-FILE-WITH-INTERVALS` | 設定ファイル | `config/settings.yaml` と `.env` の項目（第 9 章）。既存の項目に、監視の間隔、通知のメールの送り直しの待ち時間、起動を待つ時間の単位の 3 つを足す（9-2） |
| `DS-SC-SKILL-SET-ENTRY-WITH-GROUP` | セットの定義 | 設定ファイルの中のセット 1 件分。グループ（任意）を持つ（下の表） |
| `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT` | セットのリポジトリの中のファイルの置き方 | 直下の `skills/<スキル名>/` だけを読み、ほかは置かせない置き方（下の表） |
| `DS-SC-AGENT-SKILLS-HOME-LAYOUT` | 環境の中のスキルの置き場所 | セットのスキルと共通のスキルの実体を `~/.agents/skills/` に置き、`~/.claude/skills/` からリンクする置き方（下の表） |
| `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER` | 秘密を書く `.env` | 場所を、作業フォルダのリポジトリの本体の作業ツリー（worktree ではない側）の最上位、つまり作業フォルダの直下にした定義（下の表） |
| `DS-SC-ENVIRONMENT-STORAGE-WITH-APP-FOLDER` | 環境のデータの置き場所 | 作業フォルダと worktree のフォルダを、作業フォルダの保存領域の中の別々のフォルダからマウントする構成（下の表） |
| `DS-SC-SIGNING-KEY-FILE` | 署名の鍵のファイル | 署名付きの証明書の鍵と、ログインのクッキーの鍵 |
| `DS-SC-PRODUCTION-ENVIRONMENTS-TABLE` | `production_environments` テーブル | 本番環境 |
| `DS-SC-RELEASED-VERSIONS-TABLE` | `released_versions` テーブル | リリースした版（今の版と前の版） |
| `DS-SC-PRODUCTION-DOTENV-ITEMS-TABLE` | `production_dotenv_items` テーブル | 本番の `.env` の項目 |
| `DS-SC-RELAY-RECORDS-TABLE` | `relay_records` テーブル | 中継の記録 |
| `DS-SC-PRODUCTION-STORAGE` | 本番環境のデータの置き場所 | 本番環境の保存領域の中のフォルダの構成（下の表） |
| `DS-SC-PRODUCTION-DOTENV-FILE` | 本番環境に置く `.env` のファイル | 本番の `.env` の項目から基盤が作るファイルの形式（下の表） |
| `DS-SC-RELAY-ALLOWED-OPERATIONS` | 中継で許す操作の表 | 中継が通す Docker Engine API のメソッドとパスと、操作の種類の名前（4-2 の「本番の調査の中継」の表） |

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
| `git_host` | TEXT | Git の種類があるとき NOT NULL | ホスト名。種類が GitLab なら利用者が入れた値。種類が GitHub なら、保存するときに基盤が `github.com` を書く。種類を GitHub で登録した古い行に利用者が入れた値が残っていても、基盤は読むときに `github.com` として扱う（4-2 の「接続設定の Git の値の読み取り」） |
| `git_token` | TEXT | | 1〜500 文字。任意。空（NULL）ならトークンなし |
| `git_user_name` | TEXT | Git の種類があるとき NOT NULL | 1〜50 文字 |
| `git_user_email` | TEXT | Git の種類があるとき NOT NULL | メールアドレスの形式 |

表全体の制約（CHECK）: `ai_mode` が `endpoint` か `subscription`。`endpoint` のときは `ai_base_url` と `ai_key` が空でない。`git_kind` は空か `gitlab` か `github`。`git_kind` があるときは、`git_host`、`git_user_name`、`git_user_email` が空でない（`git_token` は問わない）。

AI のキーと Git のアクセストークンは、環境に渡すために元の値のまま保存する。DB のファイルは基盤のコンテナだけが読める保存領域に置く。API の応答では末尾 4 文字だけを返し、トークンが無ければ空の文字列を返す。

**`environments`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `owner_id` | INTEGER | NOT NULL、`users.id` への FK | 持ち主 |
| `name` | TEXT | NOT NULL、`owner_id` との組で UNIQUE | 半角の英小文字、数字、ハイフンで 3〜30 文字。作業フォルダの名前（`/workspace/<環境の名前>`）にも使う。登録後は変えない |
| `state` | TEXT | NOT NULL、`creating`・`running`・`stopped`・`error` | 作成中、稼働中、停止中、エラー |
| `error_message` | TEXT | | エラーの理由（例: セットを取得できませんでした: isdd、セット isdd に skills/ 以外のファイルがあります: CLAUDE.md、リポジトリを clone できませんでした: 理由） |
| `busy_operation` | TEXT | | 実行中の操作の名前。空なら操作を受け付けられる |
| `warning_nas` | BOOLEAN | NOT NULL、既定は偽 | NAS に接続できなかった |
| `warning_docker` | BOOLEAN | NOT NULL、既定は偽 | 入れ子の Docker を起動できなかった |
| `warning_project` | BOOLEAN | NOT NULL、既定は偽 | claudecodeui に作業フォルダをプロジェクトとして登録できなかった。初回の作成でだけ書き、再開と作り直しでは前の値を残す |
| `screen_port` | INTEGER | NOT NULL、UNIQUE | 環境の画面用のポート番号 |
| `subnet_index` | INTEGER | NOT NULL、UNIQUE | 環境専用のネットワークのアドレスの区画の番号 |
| `internal_token` | TEXT | NOT NULL、UNIQUE | 環境の中の `applab` が基盤に名乗るための合言葉（基盤が乱数で作る） |
| `ui_password` | TEXT | | 基盤が claudecodeui に登録した利用者のパスワード（基盤が乱数で作る） |

要件のデータ項目「警告」は、3 つの真偽のカラムで持ち、画面とコマンドには要件の文言で、NAS の接続、入れ子の Docker、claudecodeui へのプロジェクトの登録の順に出す。`warning_project` の文言は「claudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/<環境の名前> を開いてください」（`<環境の名前>` は環境の名前に置き換える）。

**`environment_skill_sets`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `environment_id` | INTEGER | NOT NULL、`environments.id` への FK（環境の削除で一緒に削除） | どの環境に入れたセットか |
| `set_name` | TEXT | NOT NULL、`environment_id` との組で UNIQUE | 環境を作るときに選んだセットの名前（設定ファイルのセットの名前。1〜30 文字） |
| `set_version` | TEXT | NOT NULL | 取り込んだコミットの識別子（英数字 40 文字）。作成を受け付けてから取り込みが終わるまでと、取り込みに失敗した環境は、仮の値 `pending` が入り、新しい版の確認の対象にしない |

行は、環境の作成の受け付けのトランザクションの中で、選んだセットごとに 1 行を `pending` で足す。環境の用意の実行がすべてのセットの取り込みと配置を終えたら、行ごとに取り込んだコミットの識別子に書き換える（1 つのトランザクション）。取り込んだ版は、そのあと変えない（作成済みの環境に、セットの新しい版を後から反映しない）。行は、環境の削除の完了で環境の行と一緒に消す。表示の順は行に持たず、読むときに決める（4-2 の「セットの名前の並べ方」）。

**`production_environments`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | 本番環境の番号 |
| `environment_id` | INTEGER | NOT NULL、UNIQUE、`environments.id` への FK | 組になる環境。UNIQUE で「環境 1 つにつき 1 つまで」を守る |
| `state` | TEXT | NOT NULL、`creating`・`running`・`releasing`・`rolling_back`・`changing`・`stopped`・`startup_failed`・`error` | 作成中、稼働中、リリース中、前の版に戻し中、変更中、停止中、起動しませんでした、エラー |
| `monitoring_state` | TEXT | NOT NULL、`unmonitored`・`up`・`down`、既定は `unmonitored` | 監視していない、動いている、止まっている |
| `consecutive_failures` | INTEGER | NOT NULL、0 以上、既定は 0 | 監視で続けて失敗した回数 |
| `down_notified` | BOOLEAN | NOT NULL、既定は偽 | 「止まりました」を知らせて、まだ「戻りました」を知らせていない |
| `memory_gb` | INTEGER | NOT NULL、1 以上、設定の最大値以下 | メモリの上限。作成のときは設定の既定値 |
| `cpus` | INTEGER | NOT NULL、1 以上、設定の最大値以下 | CPU の上限。作成のときは設定の既定値 |
| `startup_wait_minutes` | INTEGER | NOT NULL、1〜30、既定は 2 | 起動を待つ時間 |
| `last_result` | TEXT | | 最後のリリース、前の版に戻す、本番の `.env` の変更の結果の文言 |
| `error_message` | TEXT | | エラーの理由（「本番環境を作れませんでした」など） |
| `busy_operation` | TEXT | | 実行中の操作の名前。空なら操作を受け付けられる |
| `warning_nas` | BOOLEAN | NOT NULL、既定は偽 | NAS に接続できなかった |
| `warning_docker` | BOOLEAN | NOT NULL、既定は偽 | 入れ子の Docker を起動できなかった |
| `warning_mail` | BOOLEAN | NOT NULL、既定は偽 | 通知のメールを送れなかった |
| `subnet_index` | INTEGER | NOT NULL、UNIQUE | 本番環境専用のネットワークのアドレスの区画の番号 |
| `previous_dotenv` | TEXT | | 最後の本番の `.env` の変更の前の項目の写し（JSON の配列。各要素は名前、値、秘密かどうか）。自動で前に戻すときに使う |

要件のデータ項目「警告」は 3 つの真偽のカラムで持ち、画面とコマンドには要件の文言（「NAS に接続できませんでした」「Docker を起動できませんでした」「通知のメールを送れませんでした」）で出す。持ち主は `environments.owner_id` から引く（本番環境に持ち主のカラムは持たない。持ち主を変えると本番環境も一緒に変わるため）。

**`released_versions`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `production_id` | INTEGER | NOT NULL、`production_environments.id` への FK（本番環境の削除で一緒に削除） | |
| `kind` | TEXT | NOT NULL、`current` か `previous`、`production_id` との組で UNIQUE | 今の版か前の版か。それぞれ 1 つまで |
| `commit` | TEXT | NOT NULL、英小文字の 16 進数 40 文字 | リリースしたコミット |
| `released_at` | DATETIME | NOT NULL | リリースを受け付けた日時 |

**`production_dotenv_items`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `production_id` | INTEGER | NOT NULL、`production_environments.id` への FK（本番環境の削除で一緒に削除） | |
| `name` | TEXT | NOT NULL、`production_id` との組で UNIQUE | 半角の英大文字、数字、下線で 1〜100 文字。先頭は英大文字 |
| `value` | TEXT | NOT NULL | 0〜4000 文字。改行（`\n` と `\r`）を含まない |
| `is_secret` | BOOLEAN | NOT NULL | 秘密として足したか。画面とコマンドでは、秘密は末尾 4 文字だけを出す |

**`relay_records`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `production_id` | INTEGER | NOT NULL、`production_environments.id` への FK（本番環境の削除で一緒に削除）。`production_id` と `recorded_at` の組に索引 | |
| `recorded_at` | DATETIME | NOT NULL | 中継が要求を受けた日時 |
| `operation` | TEXT | NOT NULL、1〜100 文字 | 操作の種類（中継で許す操作の表の名前。断った操作は 4-2 の付け方の名前） |
| `command` | TEXT | 0〜4000 文字。`docker exec` の作成のときだけ値を入れ、ほかの操作では空（NULL） | `docker exec` で実行したコマンド。4000 文字を超えたら切り詰める。要求の本文に `Cmd` が無いか読めなければ空の文字列 |
| `refused` | BOOLEAN | NOT NULL | 断ったかどうか |

**`published_apps`**

| カラム | 型 | 制約 | 内容 |
|---|---|---|---|
| `id` | INTEGER | PK、自動採番 | |
| `environment_id` | INTEGER | `environments.id` への FK（環境の削除で一緒に削除） | 環境の公開アプリのとき |
| `production_id` | INTEGER | `production_environments.id` への FK（本番環境の削除で一緒に削除） | 本番環境の公開アプリのとき |
| `name` | TEXT | NOT NULL。`environment_id` との組で UNIQUE、`production_id` との組で UNIQUE | 半角の英小文字、数字、ハイフンで 3〜30 文字 |
| `internal_port` | INTEGER | NOT NULL。`environment_id` との組で UNIQUE、`production_id` との組で UNIQUE | 1024〜65535 |
| `public_port` | INTEGER | NOT NULL、UNIQUE | 公開用のポートの範囲の中（環境と本番環境で共通の範囲） |
| `visibility` | TEXT | NOT NULL、`all` か `specified`、既定は `specified` | 開ける人の範囲 |

表全体の制約: `environment_id` と `production_id` のどちらか一方だけが空でない（CHECK 制約）。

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
| `environment_id` | INTEGER | `environments.id` への FK（環境の削除で一緒に削除） | 環境のマウントのとき |
| `production_id` | INTEGER | `production_environments.id` への FK（本番環境の削除で一緒に削除） | 本番環境のマウントのとき |
| `nas_path` | TEXT | NOT NULL | アプリ用フォルダからの相対パス。1〜200 文字 |
| `target_path` | TEXT | NOT NULL。`environment_id` との組で UNIQUE、`production_id` との組で UNIQUE | `/mnt/nas/` の下。1〜200 文字 |
| `read_only` | BOOLEAN | NOT NULL | 読み取りだけかどうか |

表全体の制約: `environment_id` と `production_id` のどちらか一方だけが空でない（CHECK 制約）。

**セットの定義**（設定ファイル `config/settings.yaml` の `skill_sets` の 1 件）

| 項目 | 必須 | 内容 |
|---|---|---|
| `name` | ○ | 1〜30 文字。重複不可 |
| `description` | | 1〜200 文字 |
| `url` | ○ | リポジトリの URL。`http://` か `https://` で始まる |
| `branch` | | 1〜100 文字。空ならリポジトリの既定 |
| `token_env` | | アクセストークンを入れた環境変数の名前。トークンの値そのものは `.env` に書く |
| `group` | | 1〜30 文字。文字の種類は問わない（例: `AI開発フロー`）。同じグループのセットは、1 つの環境に 1 つだけ選べる。書かなければ、ほかのセットといくつでも組み合わせられる |

設定ファイルの読み込みで、`group` が 0 文字か 31 文字以上なら、ほかの項目の違反と同じく、基盤は起動しない。

**セットのリポジトリの中のファイルの置き方**

| リポジトリの中の場所 | 扱い |
|---|---|
| 直下の `skills/<スキル名>/`（`SKILL.md` を持つフォルダ） | 1 つのスキル。フォルダの名前をスキルの名前にする。フォルダの中身を丸ごと、環境の `~/.agents/skills/<スキル名>/` に複製する（下の「環境の中のスキルの置き場所」）。`SKILL.md` の中身は確かめない |
| 直下の `README.md` | 読まない。環境に置かない |
| 直下の `.git` | 読まない（Git が使うもの） |
| 直下のそのほかのファイルとフォルダ（`claude/`、`first-prompt.md`、`workspace/`、`.gitignore` などを含む） | 置けない。あればリポジトリの形の誤りで環境の作成を中止する（4-2 の「セットのリポジトリの形の検査」） |
| `skills/` の直下の、`SKILL.md` を持たないフォルダ、フォルダでないもの（ファイル、シンボリックリンク） | 置けない。あればリポジトリの形の誤り |

セットの中身は作業フォルダに置かない。環境を作った直後の作業フォルダは、リポジトリの URL を指定しなければ空、指定すればそのリポジトリを clone したものになる。

**環境の中のスキルの置き場所**（環境の状態の保存領域の `環境の番号/home/`、環境の中の `/home/node`）

| 場所 | 中身 | 作る時機 |
|---|---|---|
| `/home/node/.agents/skills/<スキル名>/` | スキルの実体（フォルダ）。Codex など、`~/.agents/skills/` を読む道具が読む | セットのスキルは初回の作成のとき。共通のスキルはコンテナを作るたび（再開と作り直しを含む） |
| `/home/node/.claude/skills/<スキル名>` | `/home/node/.agents/skills/<スキル名>` を指すシンボリックリンク（リンク先は絶対パス）。Claude Code が読む | 上と同じ時機に、上と組で作る |

持ち主はどれも環境の利用者（番号 1000）。置くときに、同じ名前のものが `~/.agents/skills/` か `~/.claude/skills/` にあれば（フォルダでもリンクでも）、先に消してから置く。共通のスキルは、名前が基盤のイメージの共通のスキルのフォルダの名前と同じものだけを置き換え、ほかのスキル（セットのスキル、利用者や AI が足したスキル）には触らない。再開と作り直しでは、共通のスキルとセットのスキルの名前の重複を確かめない（基盤を更新して共通のスキルの名前が増え、作成済みの環境のセットのスキルと同じ名前になったときは、共通のスキルで置き換わる）。`~/.claude/CLAUDE.md` は置かない。

権限の扱いの既定は、基盤が環境の利用者の Claude Code の設定（`/home/node/.claude/settings.json`）に書く（要件定義書 1-2 の「権限の扱いの既定の書き先」）。書き方は、ファイルを読み、無ければ空から始め、権限の扱いの既定だけを書き換え、ほかの項目は残す。

**秘密を書く `.env`**

| 項目 | 内容 |
|---|---|
| 場所 | `applab` を実行したフォルダが入っている Git リポジトリの本体の作業ツリーの最上位のフォルダの `.env`。本体の作業ツリーは、`git rev-parse --path-format=absolute --git-common-dir` の答えが `/.git` で終わるときはその親のフォルダ、そうでないときは `git rev-parse --show-toplevel` の答え。作業フォルダそのものをアプリの Git リポジトリにするので、作業フォルダの中でも worktree の中でも、通常は `/workspace/<環境の名前>/.env` になる |
| 形式 | 1 行に 1 つ、`名前=値`。空の行と `#` で始まる行は読み飛ばす。名前と値の前後の空白は取り除く。値の全体が `"` か `'` で囲まれていれば、囲みを取り除く。最初の `=` より後ろをすべて値とする |
| 変数の名前 | `APPLAB_AI_KEY`（AI のキー）、`APPLAB_GIT_TOKEN`（Git のアクセストークン。任意の秘密として読む。4-2 の「秘密の読み取り」）、`APPLAB_CURRENT_PASSWORD`（今のパスワード）、`APPLAB_NEW_PASSWORD`（新しいパスワード）、`APPLAB_TEMP_PASSWORD`（仮のパスワード）、本番の秘密の `APPLAB_PROD_<項目の名前>`（例: 本番の項目 `DB_PASSWORD` は `APPLAB_PROD_DB_PASSWORD`） |
| 書き換え | `applab` は `.env` を書き換えない。秘密は持ち主が消すまで残る。持ち主の変更のときだけ、基盤が作業フォルダの直下の `.env`（保存領域の `環境の番号/app/.env`）から `APPLAB_` で始まる行を消す（4-2 の「持ち主の変更」） |
| 見え方 | SMB 共有では、どのフォルダの `.env` も一覧に出ず、開けない（第 9 章の SMB サーバーのイメージ）。環境の中の AI とアプリからは読み書きできる。claudecodeui では、ファイルの一覧に `.env` は出ない（作業フォルダの直下の `.gitignore` に当てはまるため。claudecodeui 1.37.11 の動き）が、AI が会話に出す `.env` の Markdown のリンク（`[.env](/workspace/<環境の名前>/.env)`）から開いて読み書きできる（9-1 の共通のスキル） |

**エンティティごとの操作の経路**

| エンティティ | 画面からの操作（画面の API） | コマンドからの操作（環境の中のコマンド専用の API） | 業務の処理 |
|---|---|---|---|
| 利用者 | 利用者の管理 API、認証 API（パスワードの変更） | 一覧（本番環境を持つかを含む）、登録、無効化、有効化、パスワードの再設定（持ち主が管理者のときだけ）、自分のパスワードの変更 | UserService |
| 接続設定 | 接続設定 API | 表示、AI の接続方式の変更、Git の接続先の変更（トークンの削除を含む） | ConnectionSettingsService、SettingsCommandService |
| 環境 | 環境 API、利用者の管理 API（持ち主の変更）、関門の判定 API（環境の画面に入るページ） | 一覧、詳細、作成（セットの名前の一覧とリポジトリの URL を含む）、停止、再開、削除の前の確認（worktree を含む）、削除、持ち主の変更（持ち主が管理者のときだけ） | EnvironmentService、EnvironmentProvisioner、OwnerTransferService、GateService |
| 環境に入れたセット | 環境 API（作成と一緒に作る（版は `pending`。用意の実行が取り込んだ版に書き換える）。一覧と詳細のセットの名前、新しい版の確認。削除は環境の削除と一緒） | 作成と一緒に作る。一覧と詳細のセットの名前 | EnvironmentService、EnvironmentProvisioner、SkillSetService |
| 本番環境 | 本番環境 API | 作成（push 済みの確かめを含む）、詳細（リモートの既定のブランチの名前を含む）、リリース、前の版に戻す、再起動、停止、再開、削除、上限の変更、起動を待つ時間の変更 | ProductionService、RemoteBranchChecker |
| リリースした版 | 本番環境 API（詳細、リリース、前の版に戻す） | 詳細、リリース（リモートの既定のブランチにあるコミットだけ）、前の版に戻す | ProductionService、ReleaseManager、RemoteBranchChecker |
| 本番の `.env` の項目 | 本番環境 API | 一覧、追加と変更（秘密でない、秘密）、削除 | ProductionDotenvService、ProductionService |
| 公開アプリ | 公開アプリ API | 一覧、登録、取り下げ、開ける人の範囲の切り替え（`--prod` で本番環境） | PublishedAppService |
| 開ける人の指定 | 公開アプリ API | 一覧、追加、削除（`--prod` で本番環境） | PublishedAppService |
| 共有の権限 | 共有の権限 API | 一覧（接続先を含む）、追加と変更、削除 | ShareService |
| NAS のマウント | NAS のマウント API | 一覧、追加、解除（`--prod` で本番環境） | NasMountService |
| 中継の記録 | 本番環境 API（詳細） | 一覧 | RelayRecordStore（作成は RelayServer） |
| セット | 環境 API（セットの一覧。グループを含む） | 一覧（グループを含む） | SkillSetService |

**環境のデータの置き場所**

| 保存領域 | 中のフォルダ | 環境の中で見える場所 | 環境の利用者の書き込み | 内容 |
|---|---|---|---|---|
| 作業フォルダの保存領域（`applab-workspaces`） | `環境の番号/app/` | `/workspace/<環境の名前>` | できる（持ち主は環境の利用者の番号 1000） | 作業フォルダ。アプリの Git リポジトリ。SMB サーバーからはこのフォルダだけを開く |
| 作業フォルダの保存領域（`applab-workspaces`） | `環境の番号/worktrees/` | `/workspace/<環境の名前>-worktrees` | できる（持ち主は 1000） | worktree のフォルダ。claudecodeui が worktree を `<リポジトリの親>/<リポジトリ名>-worktrees/<ブランチ名>` に作るので、作業フォルダの隣に置く。SMB 共有には含めない |
| （保存領域ではなく、環境のイメージの中のフォルダ） | ― | `/workspace` | できない（root の持ち物、権限は 0755） | 上の 2 つのマウント先の親。claudecodeui の `WORKSPACES_ROOT`。root がここに書いたものはコンテナを作り直すと消える |
| 環境の状態の保存領域（`applab-env-state`） | `環境の番号/home/` | `/home/node` | できる | Claude Code と claudecodeui の設定、会話の記録、ログインの情報、claudecodeui のプロジェクトの登録 |
| 環境の状態の保存領域（`applab-env-state`） | `環境の番号/docker/` | `/var/lib/docker` | ― | 入れ子の Docker のイメージ、コンテナ、ボリューム |

環境のコンテナには、保存領域の中のその環境のフォルダだけを、保存領域の中のフォルダの指定（`Subpath`）でマウントする。基盤はこの保存領域を `/volumes/workspaces` にマウントし、初回の作成で `環境の番号/app/` と `環境の番号/worktrees/` を作って持ち主を 1000 にする。コンテナを停止しても作り直しても、持ち主を変えても、フォルダは残る。環境を削除するときに、基盤が `環境の番号/` ごと消す。

**本番環境のデータの置き場所**

本番環境の保存領域（`applab-prod-state`）の中に、本番環境の番号のフォルダを作る。基盤はこの保存領域を `/volumes/prod-state` にマウントする。本番環境のコンテナには、自分のフォルダの中の 4 つだけを、保存領域の中のフォルダの指定（`Subpath`）でマウントする。

| 保存領域の中のフォルダ | 本番環境の中で見える場所 | 本番環境の中での扱い | 内容 |
|---|---|---|---|
| `本番環境の番号/docker/` | `/var/lib/docker` | 読み書き | 入れ子の Docker のイメージ、コンテナ、ボリューム（本番のデータ） |
| `本番環境の番号/app/` | `/srv/applab/app` | 読み取りだけ | リリースした版の中身。`current/`（今の版）と `previous/`（前の版）。リリースの途中だけ `incoming/` と `incoming.tar` がある |
| `本番環境の番号/env/` | `/srv/applab/env` | 読み取りだけ | 本番環境に置く `.env` のファイル（`.env`） |
| `本番環境の番号/relay/` | `/run/applab-relay` | 読み書き | 入れ子の Docker が中継のために待ち受ける unix ソケット（`docker.sock`） |

本番環境を停止しても作り直しても、フォルダは残る。本番環境を削除するときに、基盤がフォルダを消す。

**本番環境に置く `.env` のファイル**

| 項目 | 内容 |
|---|---|
| 場所 | 本番環境の保存領域の `本番環境の番号/env/.env`（本番環境の中では `/srv/applab/env/.env`） |
| 作る時機 | 本番の `.env` の項目を変えたとき、自動で前に戻したとき、リリースと前の版に戻すの前、本番環境の作成のとき（空のファイル）。DB の項目から毎回全体を書き直す |
| 形式 | 1 行に 1 つ、項目の名前の順に `名前=値`。値は、`'` を含まなければ `'` で囲む（docker compose は `'` で囲んだ値の中の `$` を読み替えない）。`'` を含むときは `"` で囲み、値の中の `\` を `\\`、`"` を `\"`、`$` を `\$` に置き換える |
| 使い方 | 本番環境の中の `docker compose` に `--env-file /srv/applab/env/.env` で渡す。compose のファイルの `${名前}` の値になる |

**署名の鍵のファイル**（基盤のデータ用の保存領域）

| ファイル | 内容 | 作る時機 |
|---|---|---|
| `/data/identity_key.pem` | 署名付きの証明書に署名する RSA 2048 ビットの秘密鍵 | 基盤の初回の起動 |
| `/data/session_secret` | ログインのクッキーに署名する 32 バイトの乱数 | 基盤の初回の起動 |

### 3-2. トランザクションと排他制御

| 操作 | トランザクションの範囲 | ロールバックの条件 | 排他制御 |
|---|---|---|---|
| 環境の作成の受け付け | トランザクションの前に、名前の形式、リポジトリの URL、セットの指定（4-2 の「セットの選び方の検査」）を検査する（DB を読まない）。トランザクションでは、数の上限の確認、名前の重複の確認、画面用のポートとアドレスの区画の割り当て、環境と持ち主の共有の権限の行の追加、選んだセットごとの環境に入れたセットの行（版は `pending`）の追加を行う。リポジトリの URL は行に書かない | どれかの確認に失敗したとき、または一意制約に違反したとき | 既存のとおり（一意制約による楽観的な方式。ポートか区画が同時の作成と重なったら、割り当てからやり直す。3 回まで） |
| 環境への操作（停止、再開、削除、作り直し）の開始 | 「実行中の操作が空なら、操作の名前を書く」を 1 つの更新文で行う | 更新できた行が 0 件なら、操作を始めずに断る | 悲観的な方式（環境の行を操作の間ふさぐ）。Docker の操作は数十秒かかり、重なると環境が壊れるため |
| 環境の削除の完了 | 環境の行の削除と、それに伴う環境に入れたセット、公開アプリ、開ける人の指定、共有の権限、NAS のマウントの行の削除 | Docker と SMB サーバーの片付けに失敗したときは、行を消さずに状態をエラーにする（もう一度削除できる） | 既存のとおり（環境への操作の開始と同じ） |
| 取り込んだセットの版の記録 | 環境の用意の実行で、すべてのセットの取り込みと配置が終わったあと、その環境の環境に入れたセットの行の版を、セットごとに取り込んだコミットの識別子に書き換える | 書き込みに失敗したとき（用意の失敗として、環境をエラーにする） | 環境の操作の開始と同じ（作成中の環境の行は、用意の実行だけが書く） |
| 公開アプリの登録 | 数の上限の確認、名前とポートの重複の確認、公開用のポートの割り当て、公開アプリと持ち主の開ける人の行の追加 | どれかの確認に失敗したとき、または一意制約に違反したとき | 一意制約による楽観的な方式。同時の登録でポートが重なったら、割り当てからやり直す（3 回まで） |
| 利用者の無効化 | 有効かどうかの更新 | 更新に失敗したとき | 無い。その人の環境の停止は、更新のあとに環境ごとの操作として行う |
| 本番環境の作成の受け付け | 最初の読み取りで、持ち主の確認、本番環境が無いこと、接続設定に Git の種類とメールアドレスがあること（アクセストークンは問わない）、環境が稼働中であること、環境が削除中でないことを確かめ、接続設定の Git の値の読み取り（4-2）で、push 済みの確かめに渡すホスト名とアクセストークン（無ければ空）を決める（読み取りだけ）。続けて、トランザクションの外で、環境の中の `git` による push 済みの確かめを行う（数十秒かかることがあり、その間 DB を握らないため）。続けて、トランザクションで、組になる環境が削除中でないことの確認、アドレスの区画の割り当て、本番環境の行の追加を行う | トランザクションの中のどれかの確認に失敗したとき、または一意制約に違反したとき | 一意制約による楽観的な方式。push 済みの確かめのあいだに別の依頼が本番環境を作ったときは、`environment_id` の一意制約で「本番環境は既にあります」にする。確かめのあいだに環境が停止されても、作成は続ける（本番環境の用意は環境のコンテナを使わないため） |
| 本番環境への操作（リリース、前の版に戻す、再起動、停止、再開、削除、本番の `.env` の変更、上限の変更、NAS のマウントによる作り直し）の開始 | 「実行中の操作が空で、状態がその操作を許す状態なら、操作の名前と操作中の状態を書き、監視の状態を `unmonitored`、続けて失敗した回数を 0 にする」を 1 つの更新文で行う | 更新できた行が 0 件なら、操作を始めずに「ほかの操作を実行中です」で断る | 悲観的な方式（本番環境の行を操作の間ふさぐ）。画面とコマンドのどちらから来ても同じ。本番環境が停止中のときの本番の `.env` と上限の変更は、状態を書き換えず、実行中の操作の名前だけを書く |
| リリースの受け付け | トランザクションの前に、4-2 の「リリースの前の確かめ」（push 済みの確かめを含む。DB は読み取りだけ）を行う。続けて、上の操作の開始と、リリースした版の付け替え（前の版の行を消し、今の版の行を前の版にし、新しい今の版の行を足す）を 1 つのトランザクションで行う | 版の付け替えに失敗したとき | 上の操作の開始と同じ |
| 前の版に戻す（持ち主の依頼と、起動しなかったときの自動） | リリースした版の付け替え（今の版の行を消し、前の版の行を今の版にする） | 付け替えに失敗したとき | 実行中の操作の中で行う |
| 本番の `.env` の変更の受け付け | 上の操作の開始、変える前の項目の写し（`previous_dotenv`）の保存、項目の追加・変更・削除 | どれかに失敗したとき | 上の操作の開始と同じ |
| 本番の `.env` を自動で前に戻す | 項目をすべて消し、写しの項目を足す | 失敗したとき | 実行中の操作の中で行う |
| 本番環境の削除の完了 | 本番環境の行の削除と、公開アプリ、開ける人の指定、NAS のマウント、リリースした版、本番の `.env` の項目、中継の記録の行の削除（FK の一緒に削除） | Docker と保存領域の片付けに失敗したときは、行を消さずに状態をエラーにする（もう一度削除できる） | 上の操作の開始と同じ |
| 持ち主の変更 | 環境の操作の開始（実行中の操作 `transfer`）、新しい持ち主の確認、`environments.owner_id` の書き換え、共有の権限の付け替え（元の持ち主の行を消し、新しい持ち主の行を読み書きで作る）、環境と本番環境の公開アプリの開ける人に新しい持ち主の行を足す | どれかの確認に失敗したとき、SMB サーバーの共有の付け替えに失敗したとき | 環境の操作の開始と同じ（悲観的な方式）。停止、再開、削除、作り直しと重ならない |
| 中継の記録の追加 | 1 件の行の追加 | 失敗したとき（中継は要求を断る） | 無い |
| 接続設定の保存 | 本人の接続設定の行の読み取り、Git の部分の検証（4-2 の「接続設定の Git の部分の検証」。登録済みのトークンを残すか、消すか、新しい値にするかを決める）、本番環境があるあいだの Git の接続先とメールアドレスの確認、行の追加か更新を 1 つのトランザクションで行う | どれかの検証か確認に失敗したとき | 無い（行は本人だけが書くため）。画面とコマンドのどちらから来ても同じ処理を通る |
| 監視の結果の書き込み | 本番環境 1 件の監視の状態、続けて失敗した回数、「止まりました」を知らせたかの更新。実行中の操作が空で状態が稼働中のときだけ書く（条件付きの更新文） | 更新できた行が 0 件なら、その回の結果を捨てる（その間に操作が始まったため） | 条件付きの更新文で、操作の開始と重ならないようにする |

環境の中のコマンドからの操作は画面と同じ業務の処理を呼ぶので、トランザクションの範囲と排他制御（環境と本番環境への操作の重なりの拒否、公開用のポートの割り当てのやり直し）は、画面とコマンドのどちらから来ても同じになる。

本番環境の公開アプリの登録は、環境の公開アプリの登録と同じトランザクションと排他制御（公開用のポートの一意制約による割り当てのやり直し）で行う。公開用のポートは環境と本番環境で共通の範囲から割り当てる。

### 3-3. 状態遷移

環境の状態は `environments.state`、本番環境の状態は `production_environments.state`、本番環境の監視の状態は `production_environments.monitoring_state` で持つ。

環境の状態遷移:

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

再開は、コンテナを作り直して起動する（接続設定の変更と、NAS と入れ子の Docker のつなぎ直しを反映するため）。再開の処理の間は `creating` とし、画面には「作成中」と表示する。要件の「停止中から稼働中」の遷移は、この処理が終わった時点で成り立つ。環境の中のコマンドからの停止、再開、削除も同じ遷移になる。持ち主の変更で稼働中の環境を作り直すときは、作り直しの処理を呼ぶので、「作り直しを受け付ける」と同じ遷移になる。

本番環境の状態遷移と監視の状態遷移:

```mermaid
stateDiagram-v2
    [*] --> creating: 本番環境の作成を受け付ける
    creating --> running: 作成の処理が終わる
    creating --> error: 作成の処理が失敗する
    running --> releasing: リリースを受け付ける
    startup_failed --> releasing: リリースを受け付ける
    releasing --> running: 起動を確かめた
    releasing --> rolling_back: 起動しなかった 前の版がある
    releasing --> startup_failed: 起動しなかった 前の版が無い
    running --> rolling_back: 前の版に戻すを受け付ける
    rolling_back --> running: 起動を確かめた
    rolling_back --> startup_failed: 起動しなかった
    running --> changing: 本番の .env か上限の変更、再起動、NAS のマウントによる作り直しを受け付ける
    startup_failed --> changing: 本番の .env か上限の変更、再起動を受け付ける
    changing --> running: 起動を確かめた
    changing --> startup_failed: 前に戻しても起動しなかった
    running --> stopped: 停止する、持ち主が無効化される
    startup_failed --> stopped: 停止する、持ち主が無効化される
    stopped --> running: 再開する
    stopped --> startup_failed: 再開の処理が失敗する
    running --> [*]: 削除する
    stopped --> [*]: 削除する
    startup_failed --> [*]: 削除する
    error --> [*]: 削除する
```

```mermaid
stateDiagram-v2
    [*] --> unmonitored: 本番環境を作る
    unmonitored --> up: 起動を確かめた、または監視の対象になった
    up --> down: 3 回続けて失敗した 止まりましたを知らせる
    down --> up: 1 回成功した 戻りましたを知らせる
    up --> unmonitored: 操作を始める、停止する、監視の対象から外れる
    down --> unmonitored: 操作を始める、停止する、監視の対象から外れる
```

監視の対象は「状態が `running`、実行中の操作が空、今の版がある、公開アプリが 1 つ以上ある」本番環境。監視の処理は、1 分ごとに対象の本番環境を調べ、対象なのに `unmonitored` なら `up` にしてから接続を試し、対象でないのに `unmonitored` でなければ `unmonitored` にする。これで、最初のリリースが起動するまで、本番の公開アプリが 0 件の間、操作の間、停止中は監視しない。操作が起動の確認に通って終わったら、操作の終わりの処理が `up` にする。「止まりました」を知らせたまま（`down_notified` が真）の本番環境は、接続の成功を確かめて `up` になったとき（起動の確認に通ったとき、または監視の 1 回分が成功したとき）に「戻りました」を知らせる。操作の間に `unmonitored` を経ても、「止まりました」と「戻りました」は 1 回ずつになる。

起動の確認を行う操作は、リリース、前の版に戻す、本番の `.env` の変更、上限の変更、再起動、NAS のマウントによる作り直し（今の版があるときだけ。今の版が無ければ確認せずに稼働中にする）。再開は起動の確認を行わず、稼働中にして監視を始め直す（止まっていれば監視が 3 分で知らせる）。再開の処理そのもの（コンテナの作成と起動）が失敗したときだけ、起動しませんでしたにする（要件の状態遷移に無い失敗の扱い。エラーにすると削除しかできず、本番のデータを消すことになるため）。

基盤の再起動で中断した操作の後始末（起動時の整合）は、遷移の表に無い特別な扱いにする。中断したのが作成か削除ならエラー（もう一度削除できる）、それ以外は起動しませんでしたにする（リリース、本番の `.env` の変更、再起動などで、いまの中身が分からないため）。

| DS-ID | 遷移を行う処理 | 遷移 |
|---|---|---|
| `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS` | 環境の作成の受け付け（名前の形式、リポジトリの URL、セットの指定を検査し、環境と環境に入れたセットの行を足し、環境の画面の言語とリポジトリの URL と選んだセットの名前の一覧を環境の用意の実行に渡す） | 無い状態から `creating` |
| `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS` | 環境の用意の実行（作成、再開、作り直しに共通。初回の作成で、作業フォルダと worktree のフォルダを作り、選んだすべてのセットを取得して検査し、スキルを置いて版を記録し、リポジトリの URL があれば clone し、claudecodeui に作業フォルダをプロジェクトとして登録する。コンテナを作るたびに共通のスキルを置き直す。最初の会話は始めない） | `creating` から `running`。セットの取得、セットのリポジトリの形の検査、スキルの名前の重複の検査、コンテナの起動、claudecodeui の起動、リポジトリの clone のどれかに失敗したら `error` |
| `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の停止（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから止める） | `running` から `stopped` |
| `DS-FN-RESUME-ENVIRONMENT` | 環境の再開 | `stopped` から `creating`（続けて環境の用意の実行） |
| `DS-FN-RECREATE-ENVIRONMENT` | 環境の作り直し（NAS のマウントの追加と解除から呼ぶ） | `running` から `creating`（続けて環境の用意の実行） |
| `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | 環境の削除（依頼したコマンドが対象の環境の中で動いているときは、2 秒待ってから消す） | `running`・`stopped`・`error` から無くなる |
| `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN` | 本番環境の作成の受け付け（4-2 の「本番環境の作成の前の確かめ」に通ったときだけ。(1) はアクセストークンを問わない） | 無い状態から `creating` |
| `DS-FN-RUN-PRODUCTION-PROVISIONING` | 本番環境の用意の実行（作成、再開、NAS のマウントによる作り直しに共通。4-2） | `creating` から `running`。失敗したら `error`（作成のとき）か `startup_failed`（再開と作り直しのとき） |
| `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST` | リリースの受け付けと実行（4-2 の「リリースの前の確かめ」に通ったリモートの既定のブランチのコミットだけ。push 済みの確かめに渡すホスト名とアクセストークンは、接続設定の Git の値の読み取りで決める） | `running`・`startup_failed` から `releasing`。続けて起動の確認の結果で `running`、`rolling_back`、`startup_failed` |
| `DS-FN-ROLLBACK-PRODUCTION` | 前の版に戻す（持ち主の依頼と、リリースが起動しなかったときの自動） | `running`・`releasing` から `rolling_back`。続けて `running` か `startup_failed` |
| `DS-FN-RUN-PRODUCTION-CHANGE` | 変更中の操作の実行（本番の `.env` の変更と自動の戻し、上限の変更、再起動、NAS のマウントによる作り直し） | `running`・`startup_failed` から `changing`。続けて `running` か `startup_failed`。本番環境が停止中のときの `.env` と上限の変更は、保存だけで状態を変えない |
| `DS-FN-STOP-PRODUCTION` | 本番環境の停止 | `running`・`startup_failed` から `stopped` |
| `DS-FN-RESUME-PRODUCTION` | 本番環境の再開 | `stopped` から `running`（本番環境の用意の実行を再開として呼ぶ）。再開の処理が失敗したら `startup_failed` |
| `DS-FN-DELETE-PRODUCTION` | 本番環境の削除 | `running`・`stopped`・`startup_failed`・`error` から無くなる |
| `DS-FN-STOP-PRODUCTIONS-OF-USER` | 無効化された利用者の本番環境の停止 | `running`・`startup_failed` から `stopped` |
| `DS-FN-BEGIN-PRODUCTION-OPERATION` | 本番環境への操作の開始（3-2） | 監視の状態を `unmonitored` にする |
| `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS` | 起動の確認と操作の終わり（4-2 の「起動の確認と操作の終わり」。待つ秒数は、本番環境の起動を待つ時間（分）× 設定の起動を待つ時間の単位（秒。既定 60）） | 確認に通れば `running` と `up`。通らなければ呼んだ操作が決めた次の処理（前の版に戻す、`.env` の自動の戻し、`startup_failed`） |
| `DS-FN-EVALUATE-MONITORING-ROUND` | 監視の 1 回分の判定（4-2 の「監視」） | `unmonitored` から `up`、`up` から `down`、`down` から `up`、対象から外れたら `unmonitored` |

許されない遷移（例: 停止中の環境の停止、作成中の環境の削除）を求められたら、操作を始めずに、状態の不一致のエラー（HTTP 409、文言は「ほかの操作を実行中です」）を返す。画面は、その状態でできない操作のボタンを出さない。

許されない遷移（例: 停止中の本番環境のリリース、作成中の本番環境の削除）を求められたら、操作を始めずに「ほかの操作を実行中です」（HTTP 409）で断る。画面は、その状態でできない操作のボタンを出さない。操作ごとに許す状態は次のとおり。

| 操作 | 許す状態 |
|---|---|
| リリース、再起動 | `running`、`startup_failed` |
| 前の版に戻す | `running` |
| 停止 | `running`、`startup_failed` |
| 再開 | `stopped` |
| 削除 | `running`、`stopped`、`startup_failed`、`error` |
| 本番の `.env` の変更、上限の変更 | `running`、`startup_failed`（反映して起動を確かめる）、`stopped`（保存だけ。次の再開で反映する） |
| NAS のマウントの追加と解除 | `running` |
| 起動を待つ時間の変更、公開アプリと開ける人の操作 | 状態を問わない（実行中の操作とも重ねてよい。本番環境の行の 1 つのカラムか、公開アプリの行だけを書くため） |

## 4. アーキテクチャ設計

### 4-1. 外部設計

#### 画面（GUI）

| DS-ID | 画面 | パス | 要素と機能 |
|---|---|---|---|
| `DS-IF-LOGIN-SCREEN` | ログイン画面 | `/login` | ユーザー名とパスワードの入力欄、ログインのボタン。成功したら、URL の `next` に戻り先があればそこへ、無ければ環境の一覧画面へ進む |
| `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS` | 環境の一覧画面 | `/environments` | 基盤からの連絡（1 件以上あるときだけ）、環境の一覧（名前、セットの名前、新しい版の知らせ、状態、公開アプリの数、「本番」の列。本番の列は、本番環境が無ければ「無し」、あれば「本番環境の状態・監視の状態」）、環境ごとの開く・詳細・停止・再開・削除のボタンと、本番環境があるときだけの `[本番]` のボタン（本番環境の詳細画面へ移る）、環境を作るボタン、個人設定とログアウトと利用者の管理（管理者だけ）への入口。環境の行の「セット」の列は、基盤が返したセットの名前の一覧（表示の順）を「, 」で並べる。一覧が空なら「-」。入れたセットのうち 1 つでも新しい版があれば（基盤が返した新しい版があるかの印が真なら）、その環境の下に「セットに新しい版があります。使うには環境を作り直してください」を 1 つ出す。「開く」は、環境の画面の URL を別のタブで開く（いつも claudecodeui の先頭が開く）。削除は確認の画面を出し、Git に保管していない変更の知らせを表示して、環境の名前の入力を求める。操作が断られたら一覧の上に理由（「先に本番環境を削除してください」など）。作成中か操作の実行中の環境か本番環境があるあいだは 3 秒ごとに一覧を取り直す。取り直しに失敗しても、3 秒後にもう一度試す |
| `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES` | 環境の作成画面 | `/environments/new` | 名前の入力欄。見出し「セット（入れるものにチェック。チェックしなければセットを入れない）」の下に、基盤が返したセットの一覧の順（設定ファイルに書いた順）に、セットごとのチェック欄、名前、説明、グループのあるセットだけその下に「グループ: <グループの名前>」。「選ばない」の項目は無い。最初はどれもチェックしない。セットの選び方の誤り（入力欄 `set_names` の理由）は、チェック欄の並びの下に出す（理由が複数行なら行ごとに改行して出す）。リポジトリの URL の入力欄、作れる残りの数、作成のボタン。作成のボタンで、チェックしたセットの名前を、一覧の順に並べた配列にして送る |
| `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING` | 環境の詳細画面 | `/environments/:id` | 警告（NAS の接続、入れ子の Docker、claudecodeui へのプロジェクトの登録の順。基盤が返した文言を並べる）、公開アプリの一覧（名前、ポート番号、URL、開ける人の範囲と開ける人）と登録・取り下げ・範囲の切り替え・開ける人の追加と削除、SMB 共有の接続先と権限の一覧・追加・変更・削除、NAS のマウントの一覧と追加（NAS 側のフォルダ、マウント先、読み取りだけか）と解除（`[外す]`）。`[足す]` と `[外す]` は「環境を作り直します。会話が中断します」の確認を出してから頼む。本番環境の欄（無ければ「本番環境はありません」と `[本番環境を作る]`、あれば状態と監視の状態と `[本番環境の詳細]`）。`[本番環境を作る]` が断られたら、ボタンの下に基盤が返した理由（4-2 の「本番環境の作成の前の確かめ」の文言と「本番環境は既にあります」）を出す。環境がエラーなら、画面の上にエラーの理由（「セットを取得できませんでした: isdd」、「セット isdd に skills/ 以外のファイルがあります: CLAUDE.md」、「セット guide と dup に同じ名前のスキル g-a があります」、「リポジトリを clone できませんでした: 理由」などを含む）を出す。そのほかの理由は入力欄の下に出す |
| `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN` | 個人設定画面 | `/settings` | AI の接続方式の選択、接続先の URL・キー・モデル名。Git の欄は、種類の選択（GitLab、GitHub、使わない）、ホスト名の入力欄（種類が GitLab のときだけ出す。GitHub のときは入力欄の代わりに「ホスト名: github.com」の文字を出す。「使わない」のときはどちらも出さない）、アクセストークンの入力欄（見出し「アクセストークン（任意）」。伏せ字。登録済みならその右に「（登録済み ****末尾 4 文字）」）、「登録済みのアクセストークンを消す」のチェック（種類が GitLab か GitHub で、登録済みのトークンがあるときだけ出す）、コミットに載せる名前、メールアドレス（下に「通知のメールの宛先にもなります」）。保存のボタン、パスワードの変更。本番環境があるあいだに Git の接続先かメールアドレスを消そうとしたら、メールアドレスの入力欄の下に基盤が返した「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」を出す。Git の欄の決まりは下の表 |
| `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER` | 利用者の管理画面 | `/users` | 利用者の一覧（ユーザー名、表示名、役割、有効か無効か）、登録の入力欄（ユーザー名、表示名、仮のパスワード、管理者かどうか）、無効化・有効化・パスワードの再設定のボタン、利用者ごとの `[環境]` のボタン（押すと、その利用者の環境の一覧（名前、本番環境の有無、新しい持ち主のユーザー名の入力欄、`[持ち主を変える]`）を出す）。本番環境を持つ利用者の `[無効化]` の確認には「この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください」を足す。管理者でない利用者が開いたら、環境の一覧画面へ戻す |
| `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH` | 本番環境の詳細画面 | `/environments/:id/production` | 本番環境の状態、監視の状態、警告、版（今の版、前の版、最後の結果）、操作（リリースするコミット（入力欄の説明は「空ならリモートの既定のブランチの最新」。その下に「リモートの既定のブランチ: 」と、本番環境 API の詳細が返した既定のブランチの名前。分からなければ返された文言「環境が停止中のため分かりません」か「分かりません」）、再起動するサービス、前の版に戻す、停止か再開、削除）、本番の `.env` の項目（一覧と変える・消す、足す。秘密は伏せ字の入力欄で入れ、一覧では末尾 4 文字だけ）、上限と起動を待つ時間、公開アプリ（環境の詳細画面と同じ形）、NAS のマウント（環境の詳細画面と同じ形）、中継の記録（直近 90 日、新しい順）。リリースが断られたら、画面の上に基盤が返した理由（4-2 の「リリースの前の確かめ」の文言）を出す。確認の文言はコマンドの `--yes` が無いときの文言と同じ。操作の実行中は 3 秒ごとに取り直す。持ち主でない利用者が開いたら「この環境を操作する権限がありません」 |

画面のテンプレートとスタイルは各画面の Vue のファイルに含める。環境の作成画面からの作成の依頼には、ブラウザが希望する言語（HTTP の `Accept-Language`）がブラウザによって自動で付く。

```mermaid
flowchart TD
    LOGIN[ログイン画面] --> LIST[環境の一覧画面]
    LIST --> CREATE[環境の作成画面]
    CREATE --> LIST
    LIST --> DETAIL[環境の詳細画面]
    LIST --> ENV[環境の画面 claudecodeui 別のタブ]
    DETAIL --> ENV
    LIST --> PROD[本番環境の詳細画面]
    DETAIL --> PROD
    LIST --> SETTINGS[個人設定画面]
    LIST --> USERS[利用者の管理画面]
    GATE[公開アプリの URL] --> LOGIN
    LOGIN --> APP[公開アプリ]
```

モックアップの記号: `[登録]` のように名前の入った角かっこはボタン、空白だけの `[ ]` は入力欄、項目の前の `[ ]` と `[x]` はチェック欄、`(o)` と `( )` は選択、`[読み書き v]` のように `v` の付いたものは選択肢の一覧を表す。

モックアップ（環境の一覧画面）:

```
+------------------------------------------------------------------------------+
| AI アプリ開発環境               山田 太郎 | 個人設定 | 利用者の管理 | ログアウト |
+------------------------------------------------------------------------------+
| [連絡] 12/5 18:00-19:00 はメンテナンスのため停止します                         |
+------------------------------------------------------------------------------+
| 先に本番環境を削除してください            <- 操作が断られたときの理由         |
+------------------------------------------------------------------------------+
| 環境                                                          [環境を作る]   |
| 名前        セット              状態    公開アプリ 本番                      |
| stock-list  isdd, gitlab-guide  稼働中  1          稼働中・動いている        |
|             [開く] [詳細] [本番] [停止] [削除]                               |
|   セットに新しい版があります。使うには環境を作り直してください              |
| sales-memo  -                   停止中  0          無し                      |
|             [詳細] [再開] [削除]                                             |
+------------------------------------------------------------------------------+
```

モックアップ（環境の作成画面。設定ファイルに isdd（グループ「AI開発フロー」）、ai-dlc（グループ「AI開発フロー」）、gitlab-guide（グループなし）があり、isdd と gitlab-guide にチェックを入れたとき）:

```
+------------------------------------------------------------------------------+
| 環境を作る                                              作れる残り: 2 個     |
+------------------------------------------------------------------------------+
| 名前        [                              ]                                 |
|             半角の英小文字、数字、ハイフンで 3〜30 文字                      |
|             (名前の誤りはここに出る)                                         |
|                                                                              |
| セット（入れるものにチェック。チェックしなければセットを入れない）           |
|             [x] isdd          要件定義から実装までの手順                     |
|                               グループ: AI開発フロー                         |
|             [ ] ai-dlc        AWS の AI 駆動の開発手順                       |
|                               グループ: AI開発フロー                         |
|             [x] gitlab-guide  社内 GitLab の使い方                           |
|             (セットの選び方の誤りはここに出る。例:                           |
|              isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）)    |
|                                                                              |
| clone するリポジトリの URL（空なら空の環境を作ります）                       |
|             [                                                    ]           |
|             (URL の誤りはここに出る)                                         |
|                                                                              |
|                                                         [作成]               |
+------------------------------------------------------------------------------+
```

環境の作成画面の決まり:

| 項目 | 決まり |
|---|---|
| 同じグループのセットを選んだとき | 作成のボタンを押したときに基盤が断り、画面はチェック欄の並びの下に基盤が返した文言（例: 「isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）」）を出す。チェックを入れた時点では知らせない（画面の側では確かめない）。チェックは外さない |
| セットが設定ファイルに 1 つも無いとき | 見出しの下に「セットはありません」を出す（チェック欄は無い） |
| E2E が使う要素 | チェック欄に `data-testid="create-set-<セットの名前>"`、グループの表示に `create-set-group-<セットの名前>`、セットの選び方の誤りに `create-error-sets`、一覧のセットの列に `env-set` |

モックアップ（環境の詳細画面）:

```
+------------------------------------------------------------------------------+
| 環境 stock-list（稼働中）                                                    |
| [警告] NAS に接続できませんでした                                            |
| [警告] claudecodeui にプロジェクトを登録できませんでした。環境の画面で       |
|        /workspace/stock-list を開いてください                                |
+------------------------------------------------------------------------------+
| 公開アプリ                                                                   |
| 名前 [            ] ポート番号 [     ] [登録]                                |
| stock-viewer  8000  http://サーバー:20001/                    [取り下げ]     |
|   開ける人: (o) 指定した人だけ ( ) 登録者全員                                |
|   yamada-t（持ち主）  sato-k [外す]   ユーザー名 [        ] [足す]           |
+------------------------------------------------------------------------------+
| SMB 共有   接続先: \\サーバー\yamada-t-stock-list                              |
| yamada-t（持ち主） 読み書き                                                  |
| sato-k   [読み取りだけ v] [外す]   ユーザー名 [      ] [読み書き v] [足す]    |
+------------------------------------------------------------------------------+
| NAS のマウント                                                               |
| stock/2026  ->  /mnt/nas/stock  読み書き                          [外す]     |
| NAS 側のフォルダ [          ] マウント先 /mnt/nas/[        ]                 |
|   [ ] 読み取りだけ                                                  [足す]   |
|   アプリ用フォルダの外は指定できません      <- 入力欄の下に理由            |
+------------------------------------------------------------------------------+
| 本番環境                                                                     |
| 本番環境はありません                                      [本番環境を作る]   |
|   リモートの既定のブランチに push されていないため、本番環境を作れません     |
|                                              <- 断られたときの理由          |
| （本番環境があるとき）稼働中・動いている                  [本番環境の詳細]   |
+------------------------------------------------------------------------------+

[足す] を押したときの確認:
+----------------------------------------------------+
| 環境を作り直します。会話が中断します               |
|                                [やめる] [作り直す] |
+----------------------------------------------------+
```

モックアップ（本番環境の詳細画面）:

```
+------------------------------------------------------------------------------+
| 本番環境 stock-list（本番）                                    [環境の一覧]  |
| 状態: 稼働中    監視: 動いている                                             |
| [警告] 通知のメールを送れませんでした                                        |
| ほかの操作を実行中です                    <- 操作が断られたときの理由         |
+------------------------------------------------------------------------------+
| 版                                                                           |
| 今の版   3f2a9c1  2026-12-01 10:00                                           |
| 前の版   8b71d0e  2026-11-30 15:20                                           |
| 最後の結果: 起動しなかったので前の版に戻しました                             |
+------------------------------------------------------------------------------+
| 操作                                                                         |
| コミット [            ]（空ならリモートの既定のブランチの最新）  [リリース]  |
|          リモートの既定のブランチ: main                                      |
| サービス [            ]（空ならすべて）                        [再起動]      |
| [前の版に戻す]  [停止]  [削除]          （停止中は [停止] が [再開] になる）  |
+------------------------------------------------------------------------------+
| 本番の .env                                                                  |
| DB_MAX_CONNECTIONS   50                                   [変える] [消す]    |
| DB_PASSWORD          ********abcd（秘密）                 [変える] [消す]    |
| 名前 [                ] 値 [                ] [ ] 秘密（値を伏せ字で入れる）|
|                                                                     [足す]   |
|   項目の名前は半角の英大文字、数字、下線にしてください  <- 入力欄の下に理由 |
+------------------------------------------------------------------------------+
| 上限と起動を待つ時間                                                         |
| メモリ [ 2 ] GB（最大 4）  CPU [ 1 ] 個（最大 2）  起動を待つ時間 [ 2 ] 分   |
|                                                                   [変える]   |
+------------------------------------------------------------------------------+
| 公開アプリ（環境の詳細画面と同じ形）                                         |
| 名前 [            ] ポート番号 [     ] [登録]                                |
| stock-viewer  8000  http://サーバー:20101/                    [取り下げ]     |
|   開ける人: ( ) 指定した人だけ (o) 登録者全員                                |
+------------------------------------------------------------------------------+
| NAS のマウント（環境の詳細画面と同じ形）                                     |
| stock/prod  ->  /mnt/nas/stock  読み書き                          [外す]     |
| NAS 側のフォルダ [          ] マウント先 /mnt/nas/[        ] [ ] 読み取りだけ |
|                                                                     [足す]   |
+------------------------------------------------------------------------------+
| 中継の記録（直近 90 日、新しい順）                                           |
| 2026-12-01 10:05  exec    psql -c "select count(*) from pg_stat_activity"    |
| 2026-12-01 10:04  logs                                                       |
| 2026-12-01 10:03  stop    断った                                             |
+------------------------------------------------------------------------------+

[前の版に戻す] を押したときの確認:
+------------------------------------------------------------+
| 前の版（8b71d0e）に戻します。データは戻りません            |
|                                       [やめる] [戻す]      |
+------------------------------------------------------------+

[削除] を押したときの確認:
+------------------------------------------------------------+
| 本番のデータも消えます。戻せません                         |
| 確かめるため、環境の名前を入力してください [            ]  |
|                                       [やめる] [削除]      |
+------------------------------------------------------------+

NAS のマウントの [足す] と [外す] を押したときの確認:
+------------------------------------------------------------+
| 本番環境を作り直します。本番のアプリが止まります           |
|                                     [やめる] [作り直す]    |
+------------------------------------------------------------+
```

本番環境の詳細画面の表示の決まり: 版のコミットは先頭 7 文字を出す。公開アプリの欄の開ける人の指定は、環境の詳細画面と同じ部品（指定した人だけのときの開ける人の一覧、外す、足す）を使う。秘密の項目の `[変える]` は、伏せ字の入力欄を出す。秘密でない項目の `[変える]` は、値の入力欄を出す。上限の入力欄の最大値の表示は、設定の最大値を出す。

モックアップ（利用者の管理画面）:

```
+------------------------------------------------------------------------------+
| 利用者の管理                                                   [環境の一覧]  |
+------------------------------------------------------------------------------+
| ユーザー名 [        ] 表示名 [          ] 仮のパスワード [        ]          |
| [ ] 管理者                                                        [登録]     |
+------------------------------------------------------------------------------+
| ユーザー名  表示名     役割    状態                                          |
| yamada-t    山田 太郎  利用者  有効  [無効化] [パスワードの再設定] [環境]    |
| sato-k      佐藤 花子  利用者  有効  [無効化] [パスワードの再設定] [環境]    |
+------------------------------------------------------------------------------+
| yamada-t の環境                                                              |
| stock-list  本番環境あり  新しい持ち主 [        ]           [持ち主を変える] |
| sales-memo  本番環境なし  新しい持ち主 [        ]           [持ち主を変える] |
|   新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません    |
+------------------------------------------------------------------------------+

本番環境を持つ利用者の [無効化] を押したときの確認:
+------------------------------------------------------------------------+
| 無効化すると、その利用者はログインできず、環境が停止します             |
| この利用者の本番環境が止まります。部門の人が使っているなら、           |
| 先に持ち主を変えてください                                             |
|                                               [やめる] [無効化する]    |
+------------------------------------------------------------------------+
```

個人設定画面の Git の欄の決まり:

| 項目 | 決まり |
|---|---|
| 種類の切り替え | 画面を開いたまま種類を切り替えても、入力中のホスト名とアクセストークンの値は消さない。保存のときに、ホスト名は種類が GitLab のときだけ送り（GitHub のときは空で送る）、アクセストークンは入力欄の値をそのまま送る |
| トークンが無いときの説明 | 種類が GitLab か GitHub で、登録済みのトークンが無く入力欄も空のとき、または「登録済みのアクセストークンを消す」にチェックを入れたときに、アクセストークンの入力欄の下に「アクセストークンが無いと、非公開のリポジトリの読み書きと、gh / glab でのリポジトリやプルリクエストの作成ができません」を出す |
| 消すチェックの送り方 | チェックを入れて保存すると、接続設定 API の本文の `clear_git_token` を真で送る。チェックを入れたうえでトークンの入力欄にも値を入れて保存したときは、基盤が断り、トークンの入力欄の下に基盤が返した「アクセストークンを消すときは、新しいアクセストークンを入れないでください」を出す（画面の側では確かめない） |
| 保存のあと | 基盤が返した登録済みの内容で画面を描き直す。トークンの入力欄とチェックは空に戻す。トークンを消したあとは、登録済みの表示とチェックが消え、トークンが無いときの説明が出る |
| 理由の出し方 | 基盤が返した `field` の入力欄の下に `message` を出す（ホスト名の誤りはホスト名の入力欄、トークンの誤りはトークンの入力欄、本番環境があるあいだの削除はメールアドレスの入力欄） |
| 登録済みの内容の表示 | 基盤が返したとおり。種類が GitHub ならホスト名は `github.com`（古い行に残る別のホスト名は出さない） |

モックアップ（個人設定画面。種類が GitLab で、トークンが登録済みのとき）:

```
+------------------------------------------------------------------------------+
| 個人設定                                                       [環境の一覧]  |
+------------------------------------------------------------------------------+
| AI の接続方式  (o) 接続先を指定  ( ) 月額契約にログイン                      |
| 接続先の URL [                    ]  キー [            ]（登録済み ****wxyz） |
| モデル名 [            ]                                                      |
+------------------------------------------------------------------------------+
| Git の種類 [GitLab v]  ホスト名 [                ]                           |
| アクセストークン（任意） [            ]（登録済み ****abcd）                 |
|   アクセストークンを消すときは、新しいアクセストークンを入れないでください   |
|                                              <- 断られたときの理由          |
| [ ] 登録済みのアクセストークンを消す                                         |
| コミットに載せる名前 [          ]                                            |
| メールアドレス [                    ]                                        |
|   通知のメールの宛先にもなります                                             |
|   本番環境があるあいだは、Git の接続先とメールアドレスを消せません  <- 理由  |
|                                                                   [保存]     |
+------------------------------------------------------------------------------+
| パスワードの変更                                                             |
| 今のパスワード [        ]  新しいパスワード [        ]          [変える]     |
+------------------------------------------------------------------------------+
```

モックアップ（個人設定画面の Git の欄。種類が GitHub で、アクセストークンが無いとき。ホスト名の入力欄と消すチェックは出さない）:

```
+------------------------------------------------------------------------------+
| Git の種類 [GitHub v]  ホスト名: github.com                                  |
| アクセストークン（任意） [            ]                                      |
|   アクセストークンが無いと、非公開のリポジトリの読み書きと、gh / glab での   |
|   リポジトリやプルリクエストの作成ができません                               |
| コミットに載せる名前 [          ]                                            |
| メールアドレス [                    ]                                        |
|   通知のメールの宛先にもなります                                             |
|                                                                   [保存]     |
+------------------------------------------------------------------------------+
```

モックアップ（個人設定画面の Git の欄。種類が「使わない」のとき）:

```
+------------------------------------------------------------------------------+
| Git の種類 [使わない v]                                                      |
|                                                                   [保存]     |
+------------------------------------------------------------------------------+
```

環境の一覧画面の「開く」は、環境の画面の URL を別のタブで開く。環境の画面に入ると、いつも claudecodeui の先頭が開く（4-2 の「環境の画面に入る流れ」）。

#### コマンド（CUI）

| DS-ID | コマンド | 使う人と場所 | 内容 |
|---|---|---|---|
| `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS` | `applab <まとまり> <操作> [引数] [オプション]`（下の表） | 環境の中の AI と利用者 | 持ち主が基盤の画面でできる操作を、持ち主の立場で基盤に頼む。本番環境の操作と、clone するリポジトリの URL の指定を含む。`settings git` は、GitHub ではホスト名を受け取らず、アクセストークンは任意で、`--clear-token` で登録済みのトークンを消せる。環境の作成で、`--set` を繰り返して複数のセットを指定できる。環境の一覧と詳細は、環境に入れたセットの名前を「, 」で並べる。セットの一覧はグループを出す |
| `DS-IF-ADMIN-CLI-WITH-TEST-MAIL` | `python -m applab.cli list`、`python -m applab.cli stop <持ち主> <環境の名前>`、`python -m applab.cli delete <持ち主> <環境の名前>`、`python -m applab.cli send-test-mail <宛先>` | サーバーを管理する人。基盤のコンテナの中で実行する | すべての利用者の環境の一覧（持ち主、名前、状態）、停止、削除。`send-test-mail` は、基盤の `.env` のメールサーバーの設定で、件名「[applab] 通知のメールの確認」の短いメールを 1 通送る（送り直さない）。成功したら「送りました」、失敗したら標準エラー出力にメールサーバーの応答か例外の内容を出して終了コード 1 |
| `DS-IF-PRODUCTION-DOCKER-RELAY` | `docker --context prod <操作>`（環境の中の Docker のコンテキスト `prod`） | 環境の中の AI と利用者 | 組になる本番環境の入れ子の Docker を、許した操作だけで調べる（4-2 の「本番の調査の中継」） |

`applab` の操作の一覧（引数、標準出力の形）。出力の文言は要件定義書 3 章の「コマンドの仕様」の表のとおり。

本番環境の操作（`applab prod`）の共通の決まり: `--env <環境の名前>` で、その環境の本番環境を指す。付けなければ、コマンドを実行した環境の本番環境。作成以外は、本番環境が無ければ基盤が「本番環境はありません」を返す。時間のかかる操作（作成、リリース、前の版に戻す、再起動、停止、再開、削除、本番の `.env` と上限の変更）は、基盤が受け付けたら「依頼を受け付けました」を出して終わる。

公開アプリ、開ける人、NAS のマウントの操作（`applab app`、`applab viewer`、`applab nas` の 10 の操作）は、どれにも `[--prod]` を付けられる。`--prod` があれば、同じ API にクエリ `prod=1` を付け、対象の環境の本番環境を操作する。

| コマンド | 呼ぶ API（下の「環境の中のコマンド専用の API」） | 標準出力 | `.env` から読む変数 |
|---|---|---|---|
| `applab app list [--env <名前>] [--prod]` | 公開アプリの一覧 | 1 行に 1 件、名前、環境の中のポート番号、URL、開ける人の範囲（`all` は「登録者全員」、`specified` は「指定した人だけ」）。0 件なら「公開アプリはありません」 | なし |
| `applab app add <名前> <ポート番号> [--env <名前>] [--prod]` | 公開アプリの登録 | 「公開アプリを登録しました」、タブ、URL を 1 行 | なし |
| `applab app remove <名前> [--env <名前>] [--prod]` | 公開アプリの取り下げ | 「公開アプリを取り下げました」 | なし |
| `applab viewer list <公開アプリの名前> [--env <名前>] [--prod]` | 公開アプリの一覧 | 1 行目に開ける人の範囲。2 行目から 1 行に 1 件、ユーザー名（持ち主を含む） | なし |
| `applab viewer add <公開アプリの名前> <ユーザー名> [--env <名前>] [--prod]` | 開ける人の追加 | 「開ける人に足しました」 | なし |
| `applab viewer remove <公開アプリの名前> <ユーザー名> [--env <名前>] [--prod]` | 開ける人の削除 | 「開ける人から外しました」 | なし |
| `applab viewer scope <公開アプリの名前> all\|selected [--env <名前>] [--prod]` | 開ける人の範囲の切り替え（`selected` は `specified` にして送る） | 「開ける人の範囲を変えました」 | なし |
| `applab share show [--env <名前>]` | SMB 共有の表示 | 1 行目に接続先。2 行目から 1 行に 1 件、ユーザー名と権限（`read` は「読み取りだけ」、`write` は「読み書き」） | なし |
| `applab share set <ユーザー名> read\|readwrite [--env <名前>]` | SMB 共有の権限の追加と変更（`readwrite` は `write` にして送る） | 「共有の権限を変えました」 | なし |
| `applab share remove <ユーザー名> [--env <名前>]` | SMB 共有の権限の削除 | 「共有の権限を外しました」 | なし |
| `applab env list` | 環境の一覧 | 1 行に 1 件、名前、セットの名前（基盤が返したセットの名前の一覧を「, 」で並べる。一覧が空なら `-`）、状態（作成中、稼働中、停止中、エラー）、公開アプリの数、本番環境の状態（無ければ「本番環境なし」）、新しい版があるかの印が真なら「セットに新しい版があります」。項目はタブで区切る | なし |
| `applab env show [--env <名前>]` | 環境の詳細 | 1 行に 1 項目。「状態」、エラーの理由があれば「エラー」と理由（「セットを取得できませんでした: isdd」、「リポジトリを clone できませんでした: 理由」など）、「セット」とセットの名前（一覧と同じ並べ方。空なら `-`）、「環境の画面」（URL）、公開アプリごとに「公開アプリ」と名前と URL、「SMB 共有」（接続先）、マウントごとに「NAS のマウント」と NAS 側のフォルダとマウント先と読み書きの別、「本番環境」と本番環境の状態（無ければ「本番環境なし」）、警告ごとに「警告」と文言（NAS の接続、入れ子の Docker、プロジェクトの登録）。項目名と値はタブで区切る | なし |
| `applab env create <名前> [--set <セットの名前>]... [--repository <URL>]` | 環境の作成（本文は、名前、`set_names`（`--set` の値を書いた順に並べた配列。`--set` が無ければ空の配列。同じ名前を繰り返しても、そのまま送り、基盤が 1 つにする）、リポジトリの URL（`--repository` の値。付けなければ送らない）） | 「依頼を受け付けました」。基盤が断ったら（「そのセットはありません: foo」、「isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）」、URL の誤りなど）、基盤が返した文言を標準エラー出力に出して終了コード 1 | なし |
| `applab env stop [--env <名前>]` | 環境の停止 | 対象がコマンドを実行した環境なら、先に「環境を停止します。会話が中断します」。受け付けたら「依頼を受け付けました」 | なし |
| `applab env resume --env <名前>` | 環境の再開 | 「依頼を受け付けました」 | なし |
| `applab env delete [--env <名前>] [--yes]` | `--yes` が無ければ削除の前の確認、あれば環境の削除 | `--yes` が無いときは標準エラー出力に、削除の前の確認の結果に応じた画面と同じ知らせ（`unsaved` は「Git に保管していない変更があります。削除すると戻せません」、`unknown` は「Git に保管していない変更があるかを確認できません」、`clean` は出さない）と「削除すると戻せません。削除するときは --yes を付けて実行し直してください」を出し、終了コード 1。`--yes` があれば、対象がコマンドを実行した環境なら先に「環境を削除します。会話が中断します」、受け付けたら「依頼を受け付けました」 | なし |
| `applab nas list [--env <名前>] [--prod]` | NAS のマウントの一覧 | 1 行に 1 件、NAS 側のフォルダ、マウント先、「読み取りだけ」か「読み書き」。0 件なら「マウントはありません」 | なし |
| `applab nas add <NAS 側のフォルダ> <マウント先> [--read-only] [--env <名前>] [--prod]` | NAS のマウントの追加 | `--prod` があれば、先に「本番環境を作り直します。本番のアプリが止まります」。`--prod` が無く、対象がコマンドを実行した環境なら、先に「環境を作り直します。会話が中断します」。受け付けたら「依頼を受け付けました」 | なし |
| `applab nas remove <マウント先> [--env <名前>] [--prod]` | NAS のマウントの解除 | `applab nas add` と同じ | なし |
| `applab set list` | セットの一覧 | 1 行に 1 件、セットの名前、説明（無ければ空）、グループ（無ければ空）をタブで区切る（設定ファイルに書いた順）。0 件なら「セットはありません」 | なし |
| `applab settings show` | 接続設定の表示 | 1 行に 1 項目、項目名とタブと値。AI の接続方式（「接続先を指定」「月額契約にログイン」）、AI の接続先の URL、AI のキー（伏せ字と末尾 4 文字）、AI のモデル名、Git の種類（「GitLab」「GitHub」）、Git のホスト名（種類が GitHub なら基盤が返した `github.com`）、Git のアクセストークン（伏せ字と末尾 4 文字）、コミットに載せる名前、メールアドレス。登録が無い項目は「未登録」（アクセストークンが無いときの Git のアクセストークンの行も「未登録」） | なし |
| `applab settings ai --mode endpoint --url <URL> [--model <モデル名>]`、`applab settings ai --mode subscription` | AI の接続方式の変更 | 「接続設定を変えました。環境を停止して再開すると反映されます」 | `endpoint` のとき `APPLAB_AI_KEY` |
| `applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス> [--clear-token]`、`applab settings git --kind github --name <名前> --email <メールアドレス> [--clear-token]`、`applab settings git --kind none` | Git の接続先の変更（本文は、種類、ホスト名（`--host` の値。付けなければ空）、アクセストークン（4-2 の「秘密の読み取り」の任意の秘密の読み取りで読んだ値。無ければ空）、名前、メールアドレス、`clear_token`（`--clear-token` があれば真）） | `settings ai` と同じ（「接続設定を変えました。環境を停止して再開すると反映されます」） | `gitlab` と `github` のとき `APPLAB_GIT_TOKEN`（任意。4-2 の「秘密の読み取り」の任意の秘密の読み取りで読む） |
| `applab password` | 自分のパスワードの変更 | 「パスワードを変えました」 | `APPLAB_CURRENT_PASSWORD`、`APPLAB_NEW_PASSWORD` |
| `applab user list` | 利用者の一覧 | 1 行に 1 件、ユーザー名、表示名、役割（「管理者」「利用者」）、「有効」か「無効」 | なし |
| `applab user add <ユーザー名> <表示名> [--admin]` | 利用者の登録 | 「利用者を登録しました」 | `APPLAB_TEMP_PASSWORD` |
| `applab user disable <ユーザー名> [--yes]` | `--yes` が無ければ利用者の一覧（本番環境を持つかを見る）、あれば利用者の無効化 | `--yes` が無ければ標準エラー出力に「無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください」を出し、その利用者が本番環境を持つなら続けて「この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください」を出して、何もせず終了コード 1。あれば「利用者を無効化しました」 | なし |
| `applab user enable <ユーザー名>` | 利用者の有効化 | 「利用者を有効化しました」 | なし |
| `applab user reset-password <ユーザー名>` | 利用者のパスワードの再設定 | 「パスワードを再設定しました」 | `APPLAB_TEMP_PASSWORD` |
| `applab prod create [--env <名前>]` | 本番環境の作成 | 「依頼を受け付けました」 | なし |
| `applab prod show [--env <名前>]` | 本番環境の詳細 | 1 行に 1 項目。「状態」（作成中、稼働中、リリース中、前の版に戻し中、変更中、停止中、起動しませんでした、エラー）、「監視」（動いている、止まっている、監視していない）、「今の版」（コミット 40 文字と日時。無ければ「無し」）、「前の版」（同じ）、「最後の結果」（無ければ「無し」）、「リモートの既定のブランチ」と既定のブランチの名前（分からなければ基盤が返した「環境が停止中のため分かりません」か「分かりません」）、公開アプリごとに「公開アプリ」と名前と URL、「上限」（「メモリ 2GB（最大 4GB）、CPU 1 個（最大 2 個）」の形）、「起動を待つ時間」（「2 分」の形）、マウントごとに「NAS のマウント」と NAS 側のフォルダとマウント先と読み書きの別、警告ごとに「警告」と文言 | なし |
| `applab prod release [--commit <コミット>] [--env <名前>]` | リリース（`--commit` を付けなければコミットを空で送り、基盤がリモートの既定のブランチの最新にする） | 基盤の応答にコミットしていない変更があるという印があれば、先に「コミットしていない変更は含めていません」。そのあと「依頼を受け付けました」 | なし |
| `applab prod rollback [--yes] [--env <名前>]` | `--yes` が無ければ本番環境の詳細、あれば前の版に戻す | `--yes` が無ければ、詳細の前の版が無いときは標準エラー出力に「戻せる前の版がありません」、あるときは標準エラー出力に「前の版（コミットの先頭 7 文字）に戻します。データは戻りません。戻すときは --yes を付けて実行し直してください」を出し、どちらも終了コード 1。`--yes` があれば「依頼を受け付けました」 | なし |
| `applab prod restart [<サービスの名前>] [--env <名前>]` | 再起動 | 「依頼を受け付けました」 | なし |
| `applab prod stop [--env <名前>]` | 停止 | 「依頼を受け付けました」 | なし |
| `applab prod resume [--env <名前>]` | 再開 | 「依頼を受け付けました」 | なし |
| `applab prod delete [--yes] [--env <名前>]` | `--yes` が無ければ本番環境の詳細（本番環境があるかを確かめる）、あれば削除 | `--yes` が無ければ標準エラー出力に「本番のデータも消えます。戻せません。削除するときは --yes を付けて実行し直してください」を出し、終了コード 1。`--yes` があれば「依頼を受け付けました」 | なし |
| `applab prod env list [--env <名前>]` | 本番の `.env` の一覧 | 1 行に 1 件、項目の名前と値（秘密は伏せ字と末尾 4 文字）。0 件なら「項目はありません」 | なし |
| `applab prod env set <項目の名前> <値> [--env <名前>]` | 本番の `.env` の項目の追加と変更（秘密でない） | 「依頼を受け付けました」 | なし |
| `applab prod env secret <項目の名前> [--env <名前>]` | 本番の `.env` の項目の追加と変更（秘密） | 「依頼を受け付けました」 | `APPLAB_PROD_<項目の名前>` |
| `applab prod env unset <項目の名前> [--env <名前>]` | 本番の `.env` の項目の削除 | 「依頼を受け付けました」 | なし |
| `applab prod limit [--memory <GB>] [--cpus <個数>] [--env <名前>]` | 上限の変更（片方だけでもよい。どちらも無ければ使い方を出す） | 「依頼を受け付けました」 | なし |
| `applab prod wait <分> [--env <名前>]` | 起動を待つ時間の変更 | 「起動を待つ時間を変えました」 | なし |
| `applab prod audit [--env <名前>]` | 中継の記録 | 1 行に 1 件、新しい順に、日時（`YYYY-MM-DD HH:MM:SS`）、操作の種類、`docker exec` で実行したコマンド（無ければ空）、断った操作は「断った」。0 件なら「記録はありません」 | なし |
| `applab user transfer <今の持ち主のユーザー名> <環境の名前> <新しい持ち主のユーザー名>` | 持ち主の変更 | 「依頼を受け付けました」 | なし |

「対象がコマンドを実行した環境」は、`--env` を付けないとき、または `--env` の名前が、環境の中のコマンド専用の API で調べた自分の環境の名前と同じときを指す。

`applab settings git` の引数の決まり:

| 場合 | 扱い |
|---|---|
| `--kind gitlab` で、`--host`、`--name`、`--email` のどれかが無い | 使い方を標準エラー出力に出して終了コード 1（ほかの引数の誤りと同じ） |
| `--kind github` で、`--name` か `--email` が無い | 使い方を標準エラー出力に出して終了コード 1 |
| `--kind github` に `--host` を付けた | 引数の誤りにはせず、そのまま基盤に送る。基盤が「GitHub ではホスト名を指定しません」で断り、`applab` はその文言を標準エラー出力に出して終了コード 1 |
| `--kind none` に `--host`、`--name`、`--email`、`--clear-token` のどれかを付けた | 使い方を標準エラー出力に出して終了コード 1 |
| `--clear-token` と `.env` の `APPLAB_GIT_TOKEN`（値が空でない）を同時に受けた | 引数の誤りにはせず、両方を基盤に送る。基盤が「アクセストークンを消すときは、新しいアクセストークンを入れないでください」で断る |
| 順序 | 引数の確かめ、任意の秘密の読み取り、基盤への依頼の順に行う。`.env` が Git の管理から外れていないときは、基盤に依頼せずに 4-2 の「秘密の読み取り」の文言で断る |

`applab env create` の引数の決まり: `--set` は何回でも付けられる。`--set` の直後に値が無ければ、使い方を標準エラー出力に出して終了コード 1（既存の引数の誤りと同じ）。セットの名前が設定ファイルにあるか、同じグループかは `applab` では確かめず、基盤が確かめる。

`applab env delete`、`applab settings git`、`applab prod create`、`applab prod release`、`applab user transfer` の断る文言（「先に本番環境を削除してください」「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」「GitHub ではホスト名を指定しません」「アクセストークンを消すときは、新しいアクセストークンを入れないでください」、4-2 の「本番環境の作成の前の確かめ」と「リリースの前の確かめ」の文言、「新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません」）は、基盤が返す文言をそのまま出す。

#### Web API

パスの接頭辞は `/api`。入出力は JSON。ログインが要る API は、ログインのクッキーが無いか無効なら 401 を返す。

| DS-ID | API | パスとメソッド | 用途 |
|---|---|---|---|
| `DS-IF-AUTH-API` | 認証 | `POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/auth/me`、`PUT /api/auth/password` | ログイン、ログアウト、自分の情報の取得、自分のパスワードの変更 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | 利用者の管理 | `GET /api/users`、`POST /api/users`、`POST /api/users/{id}/disable`、`POST /api/users/{id}/enable`、`POST /api/users/{id}/reset-password`、`GET /api/users/{id}/environments`、`POST /api/users/{id}/environments/{environment_id}/transfer` | 管理者による一覧（本番環境を持つかを含む）、登録、無効化、有効化、パスワードの再設定、利用者の環境の一覧（名前、本番環境の有無）、持ち主の変更（新しい持ち主のユーザー名） |
| `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD` | 接続設定 | `GET /api/connection-settings`、`PUT /api/connection-settings` | 本人の接続設定の取得と保存。取得の Git のホスト名は、接続設定の Git の値の読み取りの値（種類が GitHub なら `github.com`）。保存は、Git のホスト名を種類が GitLab のときだけ使い、アクセストークンは任意で、本文の `clear_git_token` が真なら登録済みのトークンを消す。本番環境があるあいだの Git の接続先とメールアドレスの削除を断る（トークンだけを消す保存は断らない） |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | 環境 | `GET /api/announcements`、`GET /api/skill-sets`、`GET /api/environments`、`POST /api/environments`、`GET /api/environments/{id}`、`POST /api/environments/{id}/stop`、`POST /api/environments/{id}/resume`、`GET /api/environments/{id}/unsaved-changes`、`DELETE /api/environments/{id}` | 連絡の一覧、セットの一覧（名前、説明、グループ）と作れる残りの数、環境の一覧・作成（ブラウザが希望する言語と、本文の `set_names`（セットの名前の配列。空でもよい）と `repository_url` を受け取る）・詳細・停止・再開、削除の前の確認、削除。一覧と詳細に、セットの名前の一覧（表示の順）と新しい版があるかの印、本番環境の要約、警告の文言（NAS の接続、入れ子の Docker、プロジェクトの登録）を返す |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | 公開アプリ | `POST /api/environments/{id}/apps`、`POST /api/environments/{id}/production/apps`、`DELETE /api/apps/{id}`、`PUT /api/apps/{id}/visibility`、`POST /api/apps/{id}/viewers`、`DELETE /api/apps/{id}/viewers/{username}` | 環境と本番環境の公開アプリの登録、取り下げ、開ける人の範囲の切り替え、開ける人の追加と削除。公開アプリの番号で操作する API は、公開アプリが属する環境か、本番環境の組になる環境の持ち主だけが使える |
| `DS-IF-SHARE-PERMISSION-API` | 共有の権限 | `PUT /api/environments/{id}/share-permissions/{username}`、`DELETE /api/environments/{id}/share-permissions/{username}` | 権限の追加と変更、削除 |
| `DS-IF-SIGNING-KEY-API` | 署名を確かめる公開鍵の配布 | `GET /api/signing-keys` | 公開アプリが、署名付きの証明書を確かめる公開鍵の一覧（JWK Set の形式）を取得する。ログインは要らない |
| `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` | 関門の判定（Caddy 専用） | `GET /gate/app`、`GET /gate/env`、`GET /gate/env-enter` | 公開アプリと環境の画面への通信ごとの判定と、環境の画面に入るためのページ。入るためのページは、いつも claudecodeui の先頭（`/`）へ移る |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | 環境の中のコマンド専用の API | 下の「環境の中のコマンド専用の API の一覧」 | `applab` からの依頼を、持ち主の立場で受け付ける。環境の作成で、セットの名前の配列とリポジトリの URL を受け取る。セットの一覧にグループを返す。本番環境の詳細でリモートの既定のブランチの名前を返す。Git の接続先の変更は、GitHub でホスト名を受け取らず、アクセストークンは任意で、`clear_token` で登録済みのトークンを消す |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | 本番環境 | `POST /api/environments/{id}/production`、`GET /api/environments/{id}/production`、`DELETE /api/environments/{id}/production`、`POST /api/environments/{id}/production/release`、`POST /api/environments/{id}/production/rollback`、`POST /api/environments/{id}/production/restart`、`POST /api/environments/{id}/production/stop`、`POST /api/environments/{id}/production/resume`、`PUT /api/environments/{id}/production/dotenv/{name}`、`DELETE /api/environments/{id}/production/dotenv/{name}`、`PUT /api/environments/{id}/production/limits`、`PUT /api/environments/{id}/production/startup-wait` | 本番環境の作成、詳細（版、リモートの既定のブランチの名前、本番の `.env` の項目、公開アプリ、NAS のマウント、中継の記録、上限の最大値を含む）、削除、リリース、前の版に戻す、再起動、停止、再開、本番の `.env` の項目の追加と変更と削除、上限の変更、起動を待つ時間の変更。作成とリリースでは 4-2 の push 済みの確かめを行う |
| `DS-IF-NAS-MOUNT-API` | NAS のマウント | `POST /api/environments/{id}/nas-mounts`、`DELETE /api/environments/{id}/nas-mounts?target_path=`、`POST /api/environments/{id}/production/nas-mounts`、`DELETE /api/environments/{id}/production/nas-mounts?target_path=` | 画面からの環境と本番環境の NAS のマウントの追加と解除（一覧は環境 API と本番環境 API の詳細） |

本番環境 API の入出力の要点:

| パスとメソッド | 入力 | 出力 |
|---|---|---|
| `POST /api/environments/{id}/production` | なし | 作成中の本番環境の要約 |
| `GET /api/environments/{id}/production` | なし | 状態、監視の状態、警告の文言、今の版と前の版（コミットと日時）、最後の結果、リモートの既定のブランチの名前（`default_branch`。`{"name": 既定のブランチの名前}`。分からなければ `{"name": null, "message": "環境が停止中のため分かりません"}` か `{"name": null, "message": "分かりません"}`）、公開アプリ（名前、ポート番号、URL、開ける人の範囲、開ける人）、上限と最大値、起動を待つ時間、NAS のマウント、本番の `.env` の項目（名前、値。秘密は伏せ字と末尾 4 文字、秘密かどうか）、中継の記録（直近 90 日、新しい順） |
| `DELETE /api/environments/{id}/production` | 確認のために入力された環境の名前（コマンドからは、合言葉の環境の操作として名前を省ける。下の表） | 成功 |
| `POST .../production/release` | コミット（空ならリモートの既定のブランチの最新。英数字と `.`、`_`、`/`、`-`、`~`、`^` で 1〜100 文字。先頭は `-` 以外） | 受け付けた本番環境の要約と、コミットしていない変更があったかの印 |
| `POST .../production/restart` | サービスの名前（空ならすべて） | 受け付けた本番環境の要約 |
| `PUT .../production/dotenv/{name}` | 値、秘密かどうか | 受け付けた本番環境の要約 |
| `PUT .../production/limits` | メモリ（GB の整数）、CPU（個数の整数）。片方だけでもよい | 受け付けた本番環境の要約 |
| `PUT .../production/startup-wait` | 分（整数） | 本番環境の要約 |

環境の中のコマンド専用の API の一覧。どれも、ヘッダー `X-Applab-Env-Token` に環境の合言葉を付ける。対象の環境を選ぶ操作は、クエリの `env` に環境の名前を付ける（空なら、合言葉の環境が対象）。入出力は JSON。

| パスとメソッド | 用途 | 呼ぶ業務の処理 |
|---|---|---|
| `GET /internal/self` | 合言葉の環境の名前と、持ち主のユーザー名と役割 | SettingsCommandService |
| `GET /internal/skill-sets` | セットの一覧（名前、説明、グループ。設定ファイルに書いた順） | SkillSetService |
| `GET /internal/environments` | 持ち主の環境の一覧（環境 API の一覧と同じ項目） | EnvironmentService |
| `POST /internal/environments` | 環境の作成（名前、`set_names`（セットの名前の配列。空でもよい）、リポジトリの URL（空でもよい）） | SettingsCommandService を通して EnvironmentService |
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
| `PUT /internal/connection-settings/git` | Git の接続先の変更（種類、ホスト名、アクセストークン、名前、メールアドレス、`clear_token`） | SettingsCommandService（接続設定の一部の変更） |
| `PUT /internal/password` | 自分のパスワードの変更（今のパスワード、新しいパスワード） | UserService |
| `GET /internal/users` | 利用者の一覧（本番環境を持つかを含む） | UserService |
| `POST /internal/users` | 利用者の登録（ユーザー名、表示名、仮のパスワード、管理者かどうか） | UserService |
| `POST /internal/users/{ユーザー名}/disable`、`POST /internal/users/{ユーザー名}/enable`、`POST /internal/users/{ユーザー名}/reset-password` | 利用者の無効化、有効化、パスワードの再設定（仮のパスワード） | UserService |
| `POST /internal/production?env=`、`GET /internal/production?env=`、`DELETE /internal/production?env=` | 本番環境の作成（push 済みの確かめを含む）、詳細（本番環境 API の詳細と同じ項目。リモートの既定のブランチの名前を含む）、削除（確認の名前は求めない。`--yes` はコマンドが確かめる） | ProductionService |
| `POST /internal/production/release?env=`、`POST /internal/production/rollback?env=`、`POST /internal/production/restart?env=`、`POST /internal/production/stop?env=`、`POST /internal/production/resume?env=` | リリース（コミット）、前の版に戻す、再起動（サービスの名前）、停止、再開 | ProductionService |
| `GET /internal/production/dotenv?env=`、`PUT /internal/production/dotenv/{名前}?env=`、`DELETE /internal/production/dotenv/{名前}?env=` | 本番の `.env` の一覧、追加と変更（値、秘密かどうか）、削除 | ProductionService |
| `PUT /internal/production/limits?env=`、`PUT /internal/production/startup-wait?env=` | 上限の変更、起動を待つ時間の変更 | ProductionService |
| `GET /internal/production/relay-records?env=` | 中継の記録（直近 90 日、新しい順） | RelayRecordStore |
| `/internal/apps...` と `/internal/nas-mounts` のすべてのパスに、クエリ `prod=1` | `prod=1` があれば、対象の環境の本番環境の公開アプリ、開ける人、NAS のマウントを操作する | PublishedAppService、NasMountService |
| `POST /internal/users/{ユーザー名}/environments/{環境の名前}/transfer` | 持ち主の変更（新しい持ち主のユーザー名） | OwnerTransferService |

#### 帳票・出力ファイル

| DS-ID | 出力 | 形式と項目 |
|---|---|---|
| `DS-IF-NOTIFICATION-EMAIL` | 通知のメール | 下の表 |

通知のメールの形式（文字コードは UTF-8、本文はテキストだけ）:

| 項目 | 内容 |
|---|---|
| 宛先 | 持ち主の接続設定のメールアドレス（送る時点の持ち主。持ち主の変更の知らせは新しい持ち主） |
| 送信元 | 基盤の `.env` の `MAIL_FROM` |
| 件名 | `[applab] 環境の名前（本番）: ` に続けて、知らせの種類（「止まりました」「戻りました」「起動しなかったので前の版に戻しました」「起動しなかったので本番の .env を前に戻しました」「起動しませんでした」「持ち主になりました」のどれか） |
| 本文（持ち主の変更の知らせ以外） | 1 行目「日時: 」と基盤の時刻（`YYYY-MM-DD HH:MM`）、「本番環境: 環境の名前（本番）」、「知らせ: 」と知らせの種類、「公開アプリ:」に続けて公開アプリごとに名前と URL を 1 行ずつ、「本番環境の詳細画面: 」と URL（基盤の画面の URL に `/environments/環境の番号/production`）。前の版に戻したときは最後に「本番のデータは戻っていません」の行を足す |
| 本文（持ち主の変更の知らせ） | 「日時: 」と基盤の時刻、「環境: 環境の名前」、「知らせ: 持ち主になりました」、「変えた管理者: 」と管理者のユーザー名 |

#### インターフェース仕様

共通のエラーの形: API は、エラーのとき `{"code": 種類, "message": 利用者に見せる文言, "field": 入力欄の名前（入力の誤りのときだけ）}` を返す。画面は、`field` があれば入力欄の下に、無ければ画面の上に `message` を表示する。

| インターフェース | 入力とバリデーション | 出力 | エラー仕様 |
|---|---|---|---|
| 認証 API（ログイン） | ユーザー名、パスワード（どちらも必須） | ログインのクッキー（有効時間 12 時間）と、自分の情報（ユーザー名、表示名、役割） | ユーザー名が無い、パスワードが違う、無効化されている、のどれでも 401「ユーザー名またはパスワードが違います」。回数によるロックはしない |
| 認証 API（パスワードの変更） | 今のパスワード、新しいパスワード（8 文字以上） | 成功。SMB サーバーのパスワードも同じ値に変える | 今のパスワードが違えば 400「今のパスワードが違います」。8 文字未満なら 400「パスワードは 8 文字以上にしてください」 |
| 利用者の管理 API | ユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字）、表示名（1〜50 文字）、仮のパスワード（8 文字以上）、管理者かどうか | 利用者の一覧、登録した利用者 | 管理者でなければ 403。ユーザー名の重複は 400「そのユーザー名は使われています」。形式の違反は 400 と理由。自分自身の無効化は 400「自分自身は無効化できません」 |
| 接続設定 API | AI の部分はデータ設計の `connection_settings` の制約のとおりで、キーは空で送られたら登録済みの値を変えない。Git の部分は 4-2 の「接続設定の Git の部分の検証」のとおり（種類、ホスト名は GitLab のときだけ必須で、GitHub のときは送られた値を使わず `github.com` を書く、アクセストークンは任意で空なら登録済みの値を残す、`clear_git_token` が真なら登録済みのトークンを消す、名前、メールアドレス） | 登録済みの内容。キーとトークンは末尾 4 文字だけ（トークンが無ければ空の文字列）。Git のホスト名は接続設定の Git の値の読み取りの値（種類が GitHub なら `github.com`） | 形式の違反は 400 と理由（入力欄の名前つき）。`clear_git_token` が真で、アクセストークンにも値があれば 400「アクセストークンを消すときは、新しいアクセストークンを入れないでください」（入力欄 `git_token`）。本人の環境に本番環境があるあいだに、Git の接続先かメールアドレスを消す保存（Git の種類を空にする保存を含む）は 400「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」（入力欄 `git_user_email`）。アクセストークンだけを消す保存と、Git のホストの変更は受け付ける |
| 環境 API（作成） | 名前（半角の英小文字、数字、ハイフンで 3〜30 文字）、`set_names`（セットの名前の配列。無いか `null` なら空の配列として扱う。4-2 の「セットの選び方の検査」）、リポジトリの URL（`repository_url`。空でもよい）、ブラウザが希望する言語（`Accept-Language`。無くてもよい） | 作成中の環境（セットの名前の一覧は、重なりを除いた選んだセットを表示の順に並べたもの）。用意の処理（セットの取得と検査と配置、clone を含む）は裏で進む | 次の順に確かめ、最初に当たったもので断る。名前の形式の違反は 400 と理由。リポジトリの URL の違反は 400 と既存の文言（入力欄 `repository_url`）。`set_names` が配列でないか、文字列でない要素があれば 400「セットの指定が正しくありません」（入力欄 `set_names`）。設定ファイルに無いセットの名前があれば 400「そのセットはありません: <名前>」（指定の順で最初の 1 つ。入力欄 `set_names`）。同じグループのセットを 2 つ以上選んでいれば 400 と「<セット>と<セット>は同時に選べません（グループ: <グループの名前>）」の形の文言（入力欄 `set_names`。4-2 の「セットの選び方の検査」）。そのあとは次の順（重複、数の上限、AI の接続方式が未選択、画面用のポートの空きなし）。言語の値は誤りとして扱わない |
| 環境 API（一覧と詳細） | なし | 自分の環境だけ。一覧は、名前、セットの名前の一覧（4-2 の「セットの名前の並べ方」の順の配列。セットを選ばない環境は空の配列）、新しい版があるかの印（4-2 の「セットの新しい版の確認」。一覧だけに含め、詳細には含めない）、状態、エラーの理由（セットの理由と「リポジトリを clone できませんでした: 理由」を含む）、公開アプリの数、環境の画面の URL。詳細は、加えて警告（NAS、入れ子の Docker、プロジェクトの登録の順）、公開アプリと開ける人、SMB 共有の接続先と権限、NAS のマウント。一覧と詳細の両方に、本番環境の要約 | 持ち主でない環境は 403「この環境を操作する権限がありません」 |
| 環境 API（セットの一覧） | なし | セットの一覧（名前、説明（無ければ空）、グループ（無ければ空）。設定ファイルに書いた順）と、作れる残りの数 | 無い（ログインが要るのは既存のとおり） |
| 環境 API（停止、再開） | なし | 受け付けた環境 | 持ち主でなければ 403。ほかの操作を実行中か、その状態でできない操作なら 409「ほかの操作を実行中です」 |
| 環境 API（削除の前の確認） | なし | `unsaved`（Git に保管していない変更がある）、`clean`（無い）、`unknown`（稼働中でないので調べられない）のどれか | 持ち主でなければ 403 |
| 環境 API（削除） | 確認のために入力された環境の名前 | 成功 | 本番環境があれば 400「先に本番環境を削除してください」。名前が一致しなければ 400「環境の名前が違います」。持ち主でなければ 403。ほかの操作を実行中なら 409 |
| 公開アプリ API（登録） | 名前（半角の英小文字、数字、ハイフンで 3〜30 文字）、ポート番号（1024〜65535） | 公開アプリと URL。開ける人の範囲は「指定した人だけ」、開ける人は持ち主だけで始まる | 形式の違反、同じ環境の中の名前かポート番号の重複は 400 と理由。数の上限は 400「公開アプリは N 個までです」。公開用のポートの空きが無ければ 400「公開用のポートに空きがありません」。持ち主でなければ 403 |
| 公開アプリ API（開ける人） | 開ける人の範囲（`all` か `specified`）、足す人または外す人のユーザー名 | 更新後の公開アプリ | 登録されていないか無効なユーザー名は 400「その利用者は登録されていません」。持ち主を外そうとしたら 400「持ち主は外せません」。持ち主でなければ 403 |
| 共有の権限 API | ユーザー名、権限（`read` か `write`） | 更新後の権限の一覧 | 登録されていないか無効なユーザー名は 400「その利用者は登録されていません」。持ち主の変更と削除は 400「持ち主の権限は変えられません」。持ち主でなければ 403 |
| 署名を確かめる公開鍵の配布 API | なし | 公開鍵の一覧（鍵の識別子、種類、RSA の公開鍵の値） | 無い |
| 関門の判定 API（公開アプリ） | Caddy が受けたポート番号、利用者のクッキー | 通してよいとき 200 と 2 つのヘッダー（送り先、署名付きの証明書） | ログインしていなければ、ログイン画面への案内（302。戻り先に元の URL を付ける）。公開アプリの登録が無いポートは 404「このアプリは公開されていません」。開ける人に入っていなければ 403「このアプリを開く権限がありません」。環境が稼働中でなければ 503「アプリは現在動いていません」 |
| 関門の判定 API（環境の画面） | Caddy が受けたポート番号、利用者のクッキー、通信の `Origin` ヘッダー | 通してよいとき 200 と送り先のヘッダー | ログインしていなければログイン画面への案内。持ち主でなければ 403「この環境を操作する権限がありません」。環境が稼働中でなければ 503「環境は現在動いていません」。`Origin` ヘッダーがあり、その環境の画面の URL と違えば 403 |
| 関門の判定 API（環境の画面に入るページ） | 判定を通った持ち主の通信 | 小さな HTML。claudecodeui の画面のトークンをブラウザーの保存領域（`localStorage` の `auth-token`）に入れ、「入った」ことを示すクッキー（有効時間 1 時間）を付けて、`/` へ `location.replace` で移る。応答には `Cache-Control: no-store` を付ける | claudecodeui にログインできなければ 502「環境の画面を開けませんでした」 |
| 環境の中のコマンド専用の API（共通） | 環境の合言葉（ヘッダー）。合言葉の環境の持ち主が有効な利用者であること。`env` があれば、持ち主の環境の名前であること | 各操作の出力は、対応する画面の API と同じ項目 | 合言葉が違うか、持ち主が無効なら 401「環境の合言葉が違います」。`env` が持ち主の環境に無ければ 404「その環境はありません」。公開アプリの名前が対象の環境に無ければ 400「その公開アプリはありません」。利用者の管理の操作で、持ち主が管理者でなければ 403「この操作は管理者だけができます」。操作の対象のユーザー名が登録されていなければ 404「その利用者は登録されていません」。ほかは、呼んだ業務の処理のエラー（画面の API と同じ種類と文言）をそのまま返す |
| 環境の中のコマンド専用の API（NAS のマウント） | 対象の環境（クエリの `env`）。追加は、NAS 側のフォルダ、マウント先、読み取りだけかどうか | 一覧は登録済みのマウント。追加と解除は受け付けの結果 | 共通の行のエラーに加えて、NAS 側のフォルダが相対パスでない、`..` や `.` の区切りを含む、1〜200 文字でないときは 400「アプリ用フォルダの外は指定できません」。マウント先が `/mnt/nas/` の下でない、使える文字（英数字、`.`、`_`、`-`、`/`）以外を含む、1〜200 文字でないときは 400「マウント先は /mnt/nas/ の下にしてください」。同じマウント先があれば 400「そのマウント先は使われています」。6 件目は 400「マウントは 5 件までです」。解除で、そのマウントが無ければ 400「そのマウントはありません」。ほかの操作を実行中か稼働中でなければ 409「ほかの操作を実行中です」 |
| 環境の中のコマンド専用の API（AI の接続方式の変更） | 方式（`endpoint` か `subscription`）。`endpoint` のときは URL、キー（必須）、モデル名（空なら Claude Code の既定） | 変更後の接続設定（伏せ字） | 接続設定 API と同じ（URL の形式違い、キーの長さ） |
| 環境の中のコマンド専用の API（Git の接続先の変更） | 種類（`gitlab`、`github`、`none`）。`gitlab` のときは、ホスト名、アクセストークン（任意。空なら登録済みの値を残す）、名前、メールアドレス、`clear_token`（真偽。省けば偽）。`github` のときは、ホスト名を空で、ほかは `gitlab` と同じ。`none` のときは、Git の部分を空にする | 変更後の接続設定（伏せ字） | 種類がどれでもなければ 400「Git の種類を選んでください」。`github` でホスト名が空でなければ 400「GitHub ではホスト名を指定しません」（入力欄 `git_host`。接続設定は変えない）。ほかは接続設定 API と同じ（ホスト名とメールアドレスの形式違い、「アクセストークンを消すときは、新しいアクセストークンを入れないでください」、「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」）。AI の接続方式が未登録なら、接続設定 API と同じ「AI の接続方式を選んでください」 |
| 環境の中のコマンド専用の API（環境の停止と削除） | 対象 | 受け付けた環境 | 環境 API と同じ（409「ほかの操作を実行中です」）。対象が合言葉の環境なら、応答を返してから始める（4-2） |
| `applab` コマンド（共通） | 引数の数と形が 4-1 の一覧（`settings git` は 4-1 の「`applab settings git` の引数の決まり」）に合わなければ、使い方（操作の一覧）を標準エラー出力に出して終了コード 1。秘密が要る操作は、基盤に依頼する前に 4-2 の「秘密の読み取り」を行う（`settings git` のアクセストークンは任意の秘密の読み取り） | 4-1 の一覧のとおり。一覧の項目はタブで区切る。パスワードと仮のパスワードはどの出力にも出さない。キーとアクセストークンは基盤が伏せ字にした値だけを出す | 成功は終了コード 0。API がエラーを返したら、その文言を標準エラー出力に出して終了コード 1。基盤に届かなければ（30 秒で打ち切る）「基盤に接続できません」を標準エラー出力に出して終了コード 1。秘密の読み取りのエラーは 4-2 の文言を標準エラー出力に出して終了コード 1 |
| 管理用のコマンド | 持ち主のユーザー名と環境の名前 | `list` は 1 行に 1 件、持ち主、名前、状態。`stop` と `delete` は結果を 1 行 | 環境が無ければ標準エラー出力に「その環境はありません」を出して終了コード 1。ほかの操作を実行中なら「ほかの操作を実行中です」で終了コード 1 |
| 本番環境 API（共通） | パスの環境の番号。呼び出した利用者が、その環境の持ち主であること | 各操作の出力 | 持ち主でなければ 403「この環境を操作する権限がありません」。作成以外で本番環境が無ければ 404「本番環境はありません」。その状態でできない操作か、ほかの操作を実行中なら 409「ほかの操作を実行中です」 |
| 本番環境 API（作成） | なし | 作成中の本番環境 | 次の順に確かめ、最初に当たったもので断る。本番環境があれば 400「本番環境は既にあります」。続けて 4-2 の「本番環境の作成の前の確かめ」の (1)〜(2) を確かめ、(2) のあとに組になる環境を削除中なら 409「ほかの操作を実行中です」、続けて (3)〜(8) を確かめる（どれも 400 と 4-2 の表の文言）。続けて行の追加の一意制約に違反したら 400「本番環境は既にあります」 |
| 本番環境 API（リリース） | コミット（上の形式。形式の違反は「そのコミットはありません」と同じ扱い） | 受け付けた本番環境と、コミットしていない変更があったかの印 | 4-2 の「リリースの前の確かめ」の順に確かめ、最初に当たったもので 400 と文言を返す。続けて操作の開始（409） |
| 本番環境 API（前の版に戻す） | なし | 受け付けた本番環境 | 前の版が無ければ 400「戻せる前の版がありません」。続けて操作の開始（409） |
| 本番環境 API（再起動） | サービスの名前（空でもよい） | 受け付けた本番環境 | 名前があり、今の版の compose のサービスに無いか、今の版が無ければ 400「そのサービスはありません」。続けて操作の開始（409） |
| 本番環境 API（停止、再開） | なし | 受け付けた本番環境 | 操作の開始（409） |
| 本番環境 API（削除） | 確認のために入力された環境の名前 | 成功 | 名前が組になる環境の名前と違えば 400「環境の名前が違います」。続けて操作の開始（409） |
| 本番環境 API（本番の `.env` の追加と変更） | 名前（半角の英大文字、数字、下線で 1〜100 文字、先頭は英大文字）、値（0〜4000 文字、改行を含まない）、秘密かどうか | 受け付けた本番環境 | 名前の違反は 400「項目の名前は半角の英大文字、数字、下線にしてください」。値に改行があれば 400「値に改行は使えません」。4000 文字を超えれば 400「値は 4000 文字までです」。続けて操作の開始（409） |
| 本番環境 API（本番の `.env` の削除） | 名前 | 受け付けた本番環境 | その名前の項目が無ければ 400「その項目はありません」。続けて操作の開始（409） |
| 本番環境 API（上限の変更） | メモリと CPU（どちらも 1 以上の整数。片方は省ける） | 受け付けた本番環境 | 整数でないか、1 未満か、設定の最大値を超えれば 400「上限は最大でメモリ NGB、CPU M 個です」（N と M は設定の最大値）。続けて操作の開始（409） |
| 本番環境 API（起動を待つ時間の変更） | 分（1〜30 の整数） | 本番環境の要約 | 範囲の外か整数でなければ 400「1 から 30 までの分で指定してください」 |
| NAS のマウント API | 環境の中のコマンド専用の API（NAS のマウント）と同じ入力とバリデーション。本番環境のときは、本番環境があること | 受け付けの結果 | 環境の中のコマンド専用の API（NAS のマウント）と同じ文言。持ち主でなければ 403。本番環境が無ければ 404「本番環境はありません」 |
| 利用者の管理 API（持ち主の変更） | パスの利用者と環境の番号、新しい持ち主のユーザー名。呼び出した利用者が管理者であること | 受け付けた環境 | 管理者でなければ 403。パスの環境がその利用者の環境でなければ 404「その環境はありません」。新しい持ち主が登録されていないか無効なら 400「その利用者は登録されていません」。新しい持ち主の環境が上限に達していれば 400「環境は N つまでです。不要な環境を削除してください」。新しい持ち主に同じ名前の環境があれば 400「新しい持ち主に同じ名前の環境があります」。新しい持ち主の接続設定に Git の接続先かメールアドレスが無ければ 400「新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません」。ほかの操作を実行中なら 409「ほかの操作を実行中です」 |
| 環境の中のコマンド専用の API（環境の作成） | 名前、`set_names`（セットの名前の配列。無いか `null` なら空の配列）、リポジトリの URL（空でもよい）。言語は 4-2 の「環境の画面の言語の決め方」のコマンドの場合で決める | 作成中の環境 | 環境 API（作成）と同じ種類と文言（「そのセットはありません: foo」、同じグループの文言を含む） |
| claudecodeui の連携ライブラリ（プロジェクトの作成） | 画面のトークン、作業フォルダの場所、表示の名前 | 登録したプロジェクト（識別子 `projectId`、場所、表示の名前） | 応答の状態が 2xx でない、`success` が真でない、つながらない、10 秒で応答が無い、のどれでも連携ライブラリのエラー（業務の処理は 4-2 のとおり警告にする） |
| 環境の中のコマンド専用の API（本番環境） | 共通の行のとおり。`prod=1` と本番環境の操作は、対象の環境の本番環境を対象にする | 本番環境 API と同じ項目 | 共通の行のエラーに加えて、本番環境 API と同じ種類と文言。`prod=1` か本番環境の操作（作成を除く）で本番環境が無ければ 404「本番環境はありません」 |
| 環境の中のコマンド専用の API（持ち主の変更） | 今の持ち主のユーザー名、環境の名前、新しい持ち主のユーザー名 | 受け付けた環境 | 持ち主が管理者でなければ 403「この操作は管理者だけができます」。今の持ち主が登録されていなければ 404「その利用者は登録されていません」。その利用者にその名前の環境が無ければ 404「その環境はありません」。ほかは利用者の管理 API（持ち主の変更）と同じ |
| 本番の調査の中継 | 4-2 の「本番の調査の中継」の受け付けの手順 | 本番環境の入れ子の Docker の応答をそのまま返す | 応答の本文は Docker Engine API と同じ形 `{"message": 文言}`（`docker` のコマンドは「Error response from daemon: 文言」と出す）。合言葉が無いか違うか、持ち主が無効なら 401「環境の合言葉が違います」。本番環境が無ければ 404「本番環境はありません」。本番環境が停止中、作成中、エラーなら 409「本番環境は停止中です」。許さない操作は 403「この操作は本番の調査の中継では使えません。applab で頼んでください」。入れ子の Docker に届かなければ 502「Docker を起動できませんでした」 |
| `applab` コマンド（本番の秘密） | `applab prod env secret` は、4-2 の「秘密の読み取り」の手順で `APPLAB_PROD_<項目の名前>` を読む。項目の名前の形式は基盤が確かめる | `applab` コマンド（共通）のとおり | 秘密の読み取りのエラー（`applab` コマンド（共通）のとおり） |
| 管理用のコマンド（通知のメールの確認） | 宛先（メールアドレスの形式） | 「送りました」 | 形式の違反は「メールアドレスの形式が違います」。送れなければメールサーバーの応答か例外の内容。どちらも標準エラー出力と終了コード 1 |

業務ルールとバリデーションの対応:

| 業務ルール | 現れる場所 |
|---|---|
| 環境の数の上限 | 環境 API（作成） |
| 持ち主だけの操作 | 環境 API、公開アプリ API、共有の権限 API、関門の判定 API（環境の画面）、環境の中のコマンド専用の API（環境の合言葉から割り出した持ち主の環境だけを操作できる） |
| 公開アプリの数とポートの上限 | 公開アプリ API（登録） |
| NAS のマウントの範囲 | 環境の中のコマンド専用の API（NAS のマウント） |
| NAS に接続できないときの扱い | 環境の用意の実行（4-2） |
| 入れ子の Docker を起動できないときの扱い | 環境の用意の実行（4-2） |
| 削除の前の未保管の知らせ | 環境 API（削除の前の確認）、9-1 の削除の前の確認用のスクリプト（作業フォルダと worktree のフォルダ） |
| 同時の操作の扱い | 環境 API（停止、再開、削除）、環境の中のコマンド専用の API（環境の停止、再開、削除、NAS のマウント） |
| 無効化された利用者の扱い | 認証 API（ログイン）、利用者の管理 API（無効化）、関門の判定 API、環境の中のコマンド専用の API（持ち主が無効なら断る） |
| コマンドの立場と規則 | 環境の中のコマンド専用の API（合言葉から持ち主を割り出し、持ち主の環境だけを名前で選ぶ。中は画面の API と同じ業務の処理） |
| 戻せない操作の確認 | `applab` コマンド（`env delete`、`prod delete`、`prod rollback`、`user disable` の `--yes`） |
| 秘密の読み取り | `applab` コマンド（4-2 の「秘密の読み取り」。必須の秘密と任意の秘密） |
| 1 つの環境に 1 つのアプリ | 3-1 の環境のデータの置き場所（`/workspace` の直下は書き込めない）、9-1 の環境のイメージ、共通のスキルの文書（isdd のセットには書かない） |
| リポジトリの URL の検査 | 環境 API（作成）、環境の中のコマンド専用の API（環境の作成）、4-2 の「リポジトリの URL の検査」 |
| clone に失敗したとき | 4-2 の「リポジトリの clone」 |
| 本番環境の数 | 本番環境 API（作成）の「本番環境は既にあります」、`production_environments.environment_id` の一意制約 |
| 本番環境の作成の前の確かめ | 本番環境 API（作成）、4-2 の「本番環境の作成の前の確かめ」 |
| リリースの前の push 済みの確かめ | 本番環境 API（リリース）、4-2 の「リリースの前の確かめ」 |
| リモートの最新の取り込み | 4-2 の「リモートの最新の取り込みと既定のブランチの取り直し」 |
| リリースの前の確かめ | 本番環境 API（リリース）、ReleaseManager のリリースの前の確かめ |
| 起動しなかったリリース | 4-2 の「リリース」と「起動の確認と操作の終わり」 |
| 戻せる版 | 本番環境 API（前の版に戻す）、`released_versions` の一意制約 |
| 本番のデータ | 4-2 の「リリース」（入れ子の Docker の保存領域とボリュームに触れない） |
| 起動しなかった本番の `.env` の変更 | 4-2 の「変更中の操作」 |
| 本番環境の上限 | 本番環境 API（上限の変更） |
| 中継で使える操作 | 4-2 の「本番の調査の中継」 |
| 監視を止める間 | 3-3 の監視の対象、3-2 の操作の開始 |
| 通知のメールを送れないとき | 4-2 の「通知のメール」 |
| Git の接続先と通知の宛先を消せない | 接続設定 API、環境の中のコマンド専用の API（Git の接続先の変更）。どちらも同じ確かめの関数を通る |
| 本番環境がある環境の削除 | 環境 API（削除）、環境の中のコマンド専用の API（環境の削除） |
| 本番環境の削除の確認 | 本番環境 API（削除）、`applab prod delete` の `--yes` |
| 本番環境を持つ利用者の無効化 | 利用者の管理画面の確認、`applab user disable` |
| 持ち主の変更の規則 | 利用者の管理 API（持ち主の変更）、4-2 の「持ち主の変更」 |
| 持ち主だけの操作（本番環境） | 本番環境 API、NAS のマウント API、公開アプリ API、本番の調査の中継（合言葉の環境の本番環境だけ） |
| 公開アプリの数とポートの上限（本番環境） | 公開アプリ API（登録）。上限は環境と本番環境のそれぞれに、設定の同じ値を当てる |
| 同時の操作の扱い（本番環境、持ち主の変更） | 3-2 の操作の開始 |
| GitHub のホスト名 | 接続設定 API と環境の中のコマンド専用の API（Git の接続先の変更）が通る 4-2 の「接続設定の Git の部分の検証」、環境の中のコマンド専用の API の「GitHub ではホスト名を指定しません」、基盤が Git の値を読むすべての所が通る 4-2 の「接続設定の Git の値の読み取り」、個人設定画面（ホスト名の入力欄を GitLab のときだけ出す） |
| アクセストークンは任意 | 4-2 の「接続設定の Git の部分の検証」（空なら登録済みを残す）、`connection_settings` の制約、4-2 の「本番環境の作成の前の確かめ」の (1)、環境の起動スクリプト（9-1。トークンが無ければ認証を作らない）、4-2 の「リポジトリの clone」と「リモートの最新の取り込みと既定のブランチの取り直し」（トークンが無ければヘッダーを付けない）、4-2 の「秘密の読み取り」の任意の秘密の読み取り |
| アクセストークンを消す | 4-2 の「接続設定の Git の部分の検証」（消す指定と新しいトークンの同時の指定を断る）、個人設定画面の消すチェック、`applab settings git --clear-token` |
| 同じグループのセット | 環境 API（作成）と環境の中のコマンド専用の API（環境の作成）が通る 4-2 の「セットの選び方の検査」。画面は基盤の文言を出すだけ |
| セットのリポジトリの形 | 4-2 の「セットのリポジトリの形の検査」（環境の用意の実行） |
| スキルの名前の重複 | 4-2 の「スキルの名前の重複の検査」（環境の用意の実行） |
| セットの取得の失敗 | 4-2 の「セットの取得と配置」（環境の用意の実行） |

#### 外部システム連携

外部連携先は、`external/[連携先]/src` の連携ライブラリを通して呼ぶ。基盤の本体から、Docker、HTTP、git、SMTP を直接は呼ばない。

連携ライブラリの採否（承認日は、表に書いたもののほかは 2026-11-28。比較表は各 `external/[連携先]/docs/research.md` の 7）:

| 連携先 | 採否 | 理由 |
|---|---|---|
| Docker | 既存ライブラリ docker（docker-py）7.2.0 と types-docker を使い、その上に薄い包みを置く | Docker 社の配下で、必要な操作に対応している。リリースの間隔が長いので版を固定する |
| claudecodeui | 既存のライブラリが無いので、httpx 0.29.0 の上に独自の薄い包みを作る（2026-11-29 に、同じ包みに利用者の設定の読み書きを足した。2026-12-01 に、通信をしない会話の画面の場所の関数を足した） | テスト用の差し替えの仕組みが httpx の本体にある。問題が出たら 0.28.1 に戻す |
| NAS | SMB のライブラリは使わない。docker（docker-py）で Docker の保存領域（種類は `cifs`）を作る薄い包みにする | 接続テストで確認済みの方法で、認証情報が環境の中に入らない |
| セットのリポジトリ | ライブラリは使わず、git コマンドを呼び出す薄い包みを作る | 公式の道具で動きが最も確か。GitPython はメンテナンスモードでセキュリティ勧告が多い |
| 社内のメール中継サーバー | 既存のライブラリは使わず、Python の標準ライブラリ `smtplib` の上に独自の薄い包みを作る（承認日 2026-11-30。`design_decisions.md`） | 依存が増えない。接続テストで使ったものと同じ。送るのは 1 日に数十通 |
| Docker（本番環境の入れ子の Docker への生の接続） | 既存のライブラリは使わず、Python の標準ライブラリ asyncio の unix ソケットの接続を返す薄い包みを作る（承認日 2026-11-30。中継の自作の判断に含む） | 中継は要求と応答のバイト列をそのまま流すので、docker-py の型付きの操作では渡せない |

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
| `DS-IF-CCUI-REGISTER-USER` | claudecodeui | 利用者の登録 | `POST /api/auth/register` | 画面のトークンを返す。1 回の通信の制限時間は 60 秒（ほかの操作は 10 秒）。起動した直後の claudecodeui は、1 人目の利用者の登録でデータベースの用意とパスワードのハッシュを行うので、10 秒を超えることがある（2026-11-29〜12-02 の E2E で 4 回、基盤のログに「claudecodeui への利用者の登録、原因: ReadTimeout」。2026-12-02 依頼者の承認） |
| `DS-IF-CCUI-LOGIN` | claudecodeui | ログイン | `POST /api/auth/login` | 画面のトークンを返す。1 回の通信の制限時間は 60 秒（利用者の登録と同じくパスワードのハッシュを確かめるため。2026-12-02 依頼者の承認） |
| `DS-IF-CCUI-COMPLETE-ONBOARDING` | claudecodeui | 初回の案内の完了 | `POST /api/user/complete-onboarding` | 画面のトークンを付けて呼ぶ |
| `DS-IF-CCUI-GET-USER-PREFERENCES` | claudecodeui | 利用者の設定の取得 | `GET /api/user/preferences` | 画面のトークンを付けて呼び、応答の `preferences` を返す |
| `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | claudecodeui | 利用者の設定の一部の書き換え | `PATCH /api/user/preferences` | 画面のトークンを付けて、書き換える項目だけ（`{"userLanguage": 言語}`）を送る。応答の `success` が真でなければ失敗とする |
| `DS-IF-GIT-CLONE-SHALLOW` | セットのリポジトリ | セットの取得 | `git clone`（履歴は最新の 1 件だけ） | URL、ブランチ、アクセストークン、取得先のフォルダを指定し、取り込んだコミットの識別子を返す |
| `DS-IF-GIT-LS-REMOTE` | セットのリポジトリ | 最新の版の確認 | `git ls-remote` | URL、ブランチ、アクセストークンを指定し、ブランチの最新のコミットの識別子を返す |
| `DS-IF-NAS-CREATE-VOLUME` | NAS | NAS のフォルダの保存領域の作成 | Docker の `POST /volumes/create`（種類は `cifs`） | 保存領域の名前と、アプリ用フォルダからの相対パスを指定する。NAS の接続先と部署共通アカウントは、連携ライブラリを作るときに基盤が設定から読んで渡したものを付ける。ファイルの所有者は環境の利用者の番号（1000）にする |
| `DS-IF-NAS-REMOVE-VOLUME` | NAS | NAS のフォルダの保存領域の削除 | Docker の `DELETE /volumes/{name}` | 無ければ何もしない |
| `DS-IF-NAS-PROBE-VOLUME` | NAS | NAS のフォルダに接続できるかの確認 | 保存領域をマウントした使い捨てのコンテナの起動 | 起動できれば接続できる、失敗すれば接続できないと返す |
| `DS-IF-MAIL-SEND-MESSAGE` | 社内のメール中継サーバー | メールの送信 | SMTP の EHLO、STARTTLS、EHLO、AUTH、MAIL FROM、RCPT TO、DATA、QUIT | 宛先、件名、本文を受け取り、作るときに渡されたメールサーバーの設定（ホスト名、ポート、ユーザー名、パスワード、送信元、証明書の確かめ方）で 1 通送る。接続から送信までの打ち切りは 30 秒。STARTTLS ができない、認証に失敗した、応答が 4xx か 5xx、つながらない、のどれでも送信の失敗の例外にする。送り直しはしない（送り直しは業務の処理が決める） |
| `DS-IF-DOCKER-UPDATE-CONTAINER-RESOURCES` | Docker | コンテナの上限の変更 | `POST /containers/{id}/update` | メモリ（スワップを含めた上限も同じ値）と CPU の上限を、動いているコンテナのまま変える |
| `DS-IF-DOCKER-EXEC-TO-FILE` | Docker | コンテナの中でのコマンドの実行と、標準出力のファイルへの書き出し | `POST /containers/{id}/exec`、`POST /exec/{id}/start`、`GET /exec/{id}/json` | コマンド、実行する利用者、作業フォルダ、書き出し先のファイルの場所を指定し、標準出力のバイト列を逐次ファイルに書き、終了コードと標準エラー出力を返す（リリースの中身の取り出しに使う） |
| `DS-IF-DOCKER-OPEN-ENGINE-SOCKET` | Docker | Docker Engine API の口への生の接続 | unix ソケットへの接続 | ソケットの場所を受け取り、asyncio の読み書きの組を返す。つながらなければ接続の失敗の例外にする |
| `DS-IF-CCUI-CREATE-PROJECT` | claudecodeui | プロジェクトの作成 | `POST /api/projects/create-project` | 画面のトークンを `Authorization` ヘッダーに付け、本文 `{"path": 作業フォルダの場所, "customName": 表示の名前}` を送り、応答の `project`（`projectId`、`path`、`displayName`）を返す。同じ場所が既に登録されていると、claudecodeui は 409 を返す（連携ライブラリのエラーにする）。出典: `external/claudecodeui/docs/research.md` の 4 と 2026-11-30 の接続テスト、claudecodeui 1.37.11 の `server/modules/projects/projects.routes.ts` |

claudecodeui の連携ライブラリの操作のうち、利用者の登録とログインは、1 回の通信の制限時間を 60 秒にする（ほかの操作は 10 秒）。認証の状態の取得、利用者の登録、ログイン、初回の案内の完了は、プロジェクトの登録、画面の言語の書き込み、環境の画面に入るページ（claudecodeui のログイン画面を出さないこと）に使う。会話の開始など、基盤が使わない claudecodeui の API は連携ライブラリに持たない（`external/claudecodeui/docs/research.md` の API の一覧は調査の記録として残す）。セットのリポジトリの連携ライブラリ（`git clone` の浅い取得と `git ls-remote`）は、選んだセットの数だけ呼ぶ。

git コマンドの呼び出しでは、次を守る。許すプロトコルを HTTP と HTTPS に限る（環境変数 `GIT_ALLOW_PROTOCOL`）。認証を端末で尋ねさせない。利用者と基盤の git の設定ファイルを読ませない。URL は `http://` か `https://` で始まるものだけを受け付け、引数の区切り（`--`）の後ろに渡す。アクセストークンは URL に埋めず、HTTP のヘッダーとして環境変数経由の設定で渡す。

`smtplib` の証明書の確かめ方: 既定はシステムの証明書で確かめる。設定 `SMTP_CA_FILE` があれば、そのファイルの証明書で確かめる。設定 `SMTP_TLS_VERIFY` が `false` のときだけ確かめない（E2E のテスト用のメールサーバーの自己署名の証明書のため。本番では設定しない）。

```mermaid
flowchart LR
    SV[基盤の業務の処理] --> DL[Docker の連携ライブラリ]
    SV --> ES[Docker の生の接続の連携ライブラリ]
    SV --> ML[メールの連携ライブラリ]
    SV --> CL[claudecodeui の連携ライブラリ]
    SV --> GL[セットのリポジトリの連携ライブラリ]
    SV --> NL[NAS の連携ライブラリ]
    DL --> DK[サーバーの Docker]
    ES --> PD[本番環境の入れ子の Docker]
    ML --> MS[社内のメール中継サーバー]
    NL --> DK
    CL --> CC[環境の中の claudecodeui]
    GL --> GR[セットのリポジトリ]
    DK --> NS[部署の NAS]
```

外部 DB 連携は無い。

### 4-2. 内部設計

時間のかかる環境と本番環境の操作は、受け付けたあと基盤のプロセスの中の別スレッドで実行する。

#### 環境の用意の実行（作成、再開、作り直しに共通）

```mermaid
flowchart TD
    S[開始 状態は作成中] --> CN[持ち主の接続設定を読み Git の値は接続設定の Git の値の読み取りで決める]
    CN --> F{初回の作成か}
    F -->|はい| D1[保存領域に その環境の作業フォルダと worktree のフォルダと設定と Docker のフォルダを作る]
    D1 --> G{セットを選んだか}
    G -->|はい| G1[選んだセットを設定ファイルの順にすべて一時フォルダへ取得する]
    G1 -->|取得に失敗| ERR[一時フォルダを消し 状態をエラーにして理由を記録する]
    G1 --> G2[セットごとにリポジトリの形を確かめる]
    G2 -->|誤りがある| ERR
    G2 --> G3[スキルの名前の重複を確かめる]
    G3 -->|重複がある| ERR
    G3 --> G4[スキルを利用者の agents の skills に置き claude の skills からリンクを張り 版を記録する]
    G -->|いいえ| N1
    G4 --> N1[環境専用のネットワークを作り Caddy と基盤をつなぐ]
    N1 --> SH[SMB サーバーに作業フォルダの共有を足す]
    F -->|いいえ| RM[古いコンテナを消す]
    SH --> CS
    RM --> CS[共通のスキルを同じ置き方で置き直し 権限の扱いの既定を書く]
    CS --> NP[NAS のマウントごとに保存領域を作り 接続できるかを確かめる]
    NP --> CC[コンテナを作って起動する 接続先を指定の環境には自動モードの判定の環境変数を付ける]
    CC -->|起動に失敗| ERR
    CC --> W[claudecodeui の起動を待つ 最長 120 秒]
    W -->|時間切れ| ERR
    W --> DC[入れ子の Docker の起動の結果を読む]
    DC --> U{初回の作成か}
    U -->|はい| RP{リポジトリの URL があるか}
    RP -->|はい| CL[環境の中で作業フォルダへ clone する 最長 10 分]
    CL -->|失敗| CF[途中まで clone したものを消し 状態をエラーにして理由を記録する]
    CL --> U1
    RP -->|いいえ| U1[claudecodeui に利用者を登録し 初回の案内を完了にする]
    U1 --> LG[画面の言語を書き込む 失敗しても続ける]
    LG --> PJ[作業フォルダをプロジェクトとして登録する 失敗したら警告にして続ける]
    PJ --> OK
    U -->|いいえ| OK[警告を書き 状態を稼働中にする]
```

各処理の役割:

| 処理 | 役割 |
|---|---|
| 接続設定の読み取り | 持ち主の接続設定の行を読み、AI の部分は行の値のまま、Git の部分は下の「接続設定の Git の値の読み取り」の値（種類が GitHub ならホスト名は `github.com`、アクセストークンが無ければ空）にして、コンテナの指定とリポジトリの clone に渡す |
| 作業フォルダの用意 | 初回の作成で、作業フォルダの保存領域（基盤の中では `/volumes/workspaces`）に `環境の番号/app/` と `環境の番号/worktrees/` を作り、持ち主を環境の利用者（1000）にする。中は空のまま。再開と作り直しでは作らない（残っているものを使う） |
| セットの取得と配置 | 初回の作成で、選んだセットがあるときだけ行う。選んだセットを、設定ファイルに書いた順に 1 つずつ、基盤のコンテナの一時フォルダに取得する（セットのリポジトリの連携ライブラリの浅い取得。URL、ブランチ、アクセストークンはセットの定義のとおり）。取得に失敗したら、そこで止め（残りのセットは取得しない）、エラーの理由を「セットを取得できませんでした: <失敗したセットの名前>」にする。すべて取得できたら、設定ファイルの順に、下の「セットのリポジトリの形の検査」を行い、最初に見つけた誤りの文言をエラーの理由にする。続けて、下の「スキルの名前の重複の検査」を行い、最初に見つけた重複の文言をエラーの理由にする。どれにも当たらなければ、セットごとに `skills/` の直下のスキルを、下の「スキルの置き方」で環境の利用者の `/home/node/.agents/skills/<スキル名>/` に置き、`/home/node/.claude/skills/<スキル名>` からリンクを張る。最後に、環境に入れたセットの行の版を、取り込んだコミットの識別子に書き換える（3-2）。どの場合も、一時フォルダは最後に消す。エラーのときは、環境に何も置かない（検査はすべて置く前に行う）。作業フォルダには何も置かない |
| 共通のスキルの配置 | 基盤のイメージに入っている 6 つのスキル（`environment/common-skills/` の各フォルダ）を、下の「スキルの置き方」で、環境の `/home/node/.agents/skills/<スキル名>/` に置き、`/home/node/.claude/skills/<スキル名>` からリンクを張る。コンテナを作るたびに行い、基盤を更新したあとの再開で新しい内容になる。置き換えるのは共通のスキルと同じ名前のものだけ |
| 権限の扱いの既定 | 環境の `/home/node/.claude/settings.json` を読み（無ければ空から始める）、権限の扱いの既定だけを設定の値（既定は自動モード）に書き換えて保存する。ほかの項目は残す（セットはこのファイルを置かなくなった。Claude Code に限った設定として基盤が書く） |
| NAS の接続の確認 | マウントごとに保存領域を作り直し、使い捨てのコンテナで接続できるかを確かめる。1 件でも接続できなければ、NAS の警告を立てる。本番環境と共通の関数（「NAS のマウントの指定の用意」）で行う |
| コンテナの指定 | 既存のとおり（特権、メモリと CPU の上限、再起動の方針、マウント、環境変数）。環境変数のうち、AI の接続方式が「接続先を指定」のときは、AI の接続先（`ANTHROPIC_BASE_URL`、`ANTHROPIC_AUTH_TOKEN`、モデル名があれば `ANTHROPIC_MODEL`、`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`）に加えて、`CLAUDE_CODE_AUTO_MODE_SERVER=0` を渡す（自動モードの判定に Claude Code 自身の判定を使わせる。判定の要求も AI の接続先を通る）。モデル名があれば、`ANTHROPIC_DEFAULT_OPUS_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL`、`ANTHROPIC_DEFAULT_HAIKU_MODEL` にも同じモデル名を渡す（claudecodeui は、会話でモデルが選ばれていないと Claude Code に「既定のモデル」を渡し（配布物の `server/modules/providers/list/claude/claude-runtime.provider.ts`）、Claude Code はそれを Claude のモデル名に読み替えるので、`ANTHROPIC_MODEL` だけでは登録したモデルが使われず、接続先にその名前が無いと会話が失敗する。2026-12-02 の real モードの E2E で、Ollama への要求がすべて 404 になったことで分かった。2026-12-02 依頼者の承認）。「月額契約にログイン」のときは渡さない。値は、コンテナを作るときの持ち主の接続設定で決める（作成済みの環境には、持ち主が停止して再開したとき、作り直したとき、持ち主を変えたときに効く）。環境の起動スクリプトは、コンテナの環境変数をそのまま claudecodeui に渡すので、claudecodeui が動かす Claude Code にも、利用者のシェルにも届く |
| 入れ子の Docker の起動の結果 | 環境の起動スクリプト（第 9 章）が書いた結果のファイルを、コンテナの中のコマンドの実行で読む。失敗なら入れ子の Docker の警告を立てる。環境は稼働中にする |
| リポジトリの clone | 下の「リポジトリの clone」 |
| 画面の言語の書き込み | 初回の作成で、claudecodeui に利用者を登録したあと、その画面のトークンで、claudecodeui の利用者の設定の言語を、作成の受け付けで決めた言語に書き換える。失敗したら動作ログに出すだけで、警告は立てず、作成は成功として続ける（環境の画面は英語で始まり、claudecodeui の設定画面で変えられる）。再開と作り直しでは書き込まない（持ち主が claudecodeui で変えた言語を残すため） |
| claudecodeui の利用者の登録 | 初回の作成で、claudecodeui の起動を待ったあと（リポジトリの URL があれば clone のあと）に行う。認証の状態を取得し、1 人目の利用者の登録が要るなら環境の持ち主のユーザー名と基盤が作ったパスワードで利用者を登録し、要らないならその 2 つでログインして、画面のトークンを得る。得たトークンで初回の案内を完了にする。登録かログインか初回の案内の完了が失敗したら（応答が無い、つながらない、エラーの状態が返る）、5 秒待って、認証の状態の取得からもう 1 回だけやり直す（1 回目の登録が claudecodeui の中では済んでいて応答だけが届かなかったときは、2 回目は登録が要らないと返るのでログインになる）。2 回目も失敗したら、エラーの理由を「環境を起動できませんでした（手順: claudecodeui への利用者の登録）」にする（2026-12-02 依頼者の承認） |
| プロジェクトの登録 | 初回の作成で、claudecodeui に利用者を登録して画面の言語を書き込んだあと、その画面のトークンで、作業フォルダの場所（`/workspace/<環境の名前>`）と表示の名前（環境の名前）を claudecodeui のプロジェクトの作成に送る。失敗したら動作ログに出し、プロジェクトの登録の警告を立てて、作成は成功として続ける。再開と作り直しでは行わず、警告は前の値を残す |

セットのリポジトリの形の検査（取得した 1 つのセットについて、次の順に確かめ、最初に当たったもので止める。名前の比べ方と並べ方は、文字列の並びの順（Python の文字列の比較の順））:

| 順 | 確かめること | 当たったときの文言 |
|---|---|---|
| 1 | リポジトリの直下の名前（`.git` を除く）を並べた順に見て、`skills` と `README.md` 以外のものがある | 「セット <セットの名前> に skills/ 以外のファイルがあります: <最初に見つけた名前>」（フォルダでもファイルでも同じ文言） |
| 2 | 直下に `skills` が無いか、`skills` がフォルダでない（シンボリックリンクを含む） | 「セット <セットの名前> にスキルがありません」 |
| 3 | `skills/` の直下の名前を並べた順に見て、フォルダでないもの（ファイル、シンボリックリンク）か、直下に `SKILL.md` を持たないフォルダがある | 「セット <セットの名前> の skills/ に、SKILL.md を持たないものがあります: skills/<最初に見つけた名前>」 |
| 4 | `skills/` の直下にフォルダが 1 つも無い | 「セット <セットの名前> にスキルがありません」 |

スキルの名前の重複の検査（すべてのセットの形の検査に通ったあと、次の順に確かめ、最初に当たったもので止める）:

| 順 | 確かめること | 当たったときの文言 |
|---|---|---|
| 1 | 選んだセットを設定ファイルの順に見て、そのセットのスキルの名前（並べた順）ごとに、それより前のセットに同じ名前のスキルがある | 「セット <前のセットの名前> と <そのセットの名前> に同じ名前のスキル <スキルの名前> があります」 |
| 2 | 1 に当たらないとき、同じ順に見て、共通のスキル（基盤のイメージの `environment/common-skills/` のフォルダの名前）に同じ名前がある | 「セット <そのセットの名前> と共通のスキルに同じ名前のスキル <スキルの名前> があります」 |

スキルの置き方（セットのスキルと共通のスキルで共通の 1 つの関数）:

| 手順 | 内容 |
|---|---|
| 1 | 置く元のスキルのフォルダと、スキルの名前と、環境の状態の保存領域の中の利用者のホーム（基盤からは `/volumes/env-state/<環境の番号>/home`）を受け取る |
| 2 | ホームの `.agents/skills/<スキル名>` と `.claude/skills/<スキル名>` に何かあれば（フォルダでもファイルでもシンボリックリンクでも）消す。シンボリックリンクはリンクそのものだけを消し、リンク先は消さない |
| 3 | 元のフォルダの中身を `.agents/skills/<スキル名>/` へ複製する。フォルダの中のシンボリックリンクはリンクのまま複製し、リンク先を読まない（セットのリポジトリに基盤の中のファイルを指すリンクがあっても、基盤のファイルを環境に写さないため）。`.git` は複製しない |
| 4 | `.claude/skills/<スキル名>` に、`/home/node/.agents/skills/<スキル名>`（環境の中の絶対パス）を指すシンボリックリンクを作る |
| 5 | 作ったフォルダ、ファイル、リンクの持ち主を、環境の利用者（番号 1000）にする。`.agents/skills/` と `.claude/skills/` が無ければ、持ち主を環境の利用者にして作る |

停止は、コンテナを止めて状態を停止中にする。コンテナ、ネットワーク、フォルダは残す。停止と削除を依頼したのが対象の環境の中のコマンドなら、受け付けたあと 2 秒待ってから始める（4-2 の「環境の中のコマンドからの依頼」）。

削除は、次の順に行う。コンテナを消す。NAS のマウントの保存領域を消す。Caddy と基盤をネットワークから外してネットワークを消す。SMB サーバーの共有を消す。保存領域の中のその環境のフォルダ（`環境の番号/`。作業フォルダと worktree のフォルダを含む）を消す。DB の行を消す。途中で失敗したら状態をエラーにし、もう一度削除できるようにする（どの手順も、対象が無ければ何もしない作りにする）。

#### セットの選び方の検査

環境の作成の受け付け（画面とコマンドで共通）で、名前の形式とリポジトリの URL の検査のあとに行う。DB は読まない。

| 手順 | 内容 |
|---|---|
| 1 | `set_names` が無いか `null` なら空の配列にする。配列でないか、文字列でない要素があれば「セットの指定が正しくありません」 |
| 2 | 各要素の前後の空白を取り除き、空の要素を除き、同じ名前を 2 回目から除く（最初の位置を残す） |
| 3 | 残った名前を指定の順に見て、設定ファイルのセットに無い名前があれば「そのセットはありません: <名前>」（最初の 1 つ） |
| 4 | 残った名前のセットのうち、グループのあるものを、グループごとにまとめる。セットが 2 つ以上あるグループごとに、そのグループのセットの名前を設定ファイルに書いた順に「 と 」で並べ、「<並べた名前> は同時に選べません（グループ: <グループの名前>）」の 1 行を作る（例: 「isdd と ai-dlc と foo は同時に選べません（グループ: AI開発フロー）」）。行が 1 つ以上あれば、グループの順（そのグループのセットのうち、設定ファイルで最も前にあるものの順）に改行で区切って 1 つの文言にし、断る |
| 5 | 通ったら、選んだセットの名前を設定ファイルに書いた順に並べ直して返す（環境に入れたセットの行と、用意の実行での取得の順に使う） |

どの誤りも、入力欄 `set_names` の入力の誤り（400）にする。

#### セットの名前の並べ方

環境の一覧と詳細（画面の API と環境の中のコマンド専用の API）で、環境に入れたセットの名前を並べるとき、設定ファイルにあるセットを設定ファイルに書いた順に並べ、そのあとに設定ファイルから消えたセットを名前の順に並べる。

#### リポジトリの clone

初回の作成で、リポジトリの URL があるとき、claudecodeui の起動を待ったあと、claudecodeui に利用者を登録する前に行う。

| 手順 | 内容 |
|---|---|
| 1 | 持ち主の接続設定の Git の値を、下の「接続設定の Git の値の読み取り」で読む（種類が GitHub ならホスト名は `github.com`）。リポジトリの URL が `http://` か `https://` で、URL のホストが読んだホスト名と同じ（下の「ホストの比べ方」）で、アクセストークンがあるなら、アクセストークンを HTTP のヘッダー `Authorization: Basic <「oauth2:アクセストークン」の Base64>` として渡す環境変数（`GIT_CONFIG_COUNT=1`、`GIT_CONFIG_KEY_0=http.extraHeader`、`GIT_CONFIG_VALUE_0=ヘッダー`）を作る。それ以外（ホストが違う、SSH の形、Git の接続先が未登録、アクセストークンが無い）は、アクセストークンを渡さず、認証なしで clone する。トークンを渡す環境変数を作る関数は、トークンが空なら作らない |
| 2 | 環境のコンテナの中で、環境の利用者（`node`）として、`timeout --kill-after=10 600 git clone -- <URL> /workspace/<環境の名前>` を実行する。渡す環境変数は、手順 1 の環境変数と、`GIT_TERMINAL_PROMPT=0`（認証を端末で尋ねさせない）、`GIT_ALLOW_PROTOCOL=http:https:ssh`、`GIT_SSH_COMMAND=ssh -o BatchMode=yes`（SSH の鍵が無いときに問い合わせで止まらないようにする）。clone するのはリポジトリの既定のブランチ（`git clone` が取り出すリモートの `HEAD`）。履歴はすべて取る。空のリポジトリの clone は成功として扱う |
| 3 | 終了コードが 0 なら成功。作業フォルダのリポジトリのリモート `origin` は、渡した URL（利用者名とアクセストークンは入っていない）になる。アクセストークンはその 1 回の実行の環境変数にだけあり、リポジトリの設定ファイルには書かれない |
| 4 | 終了コードが 0 でなければ、基盤が作業フォルダの保存領域の `環境の番号/app/` の中身をすべて消し（フォルダは残す）、環境の状態をエラー、エラーの理由を「リポジトリを clone できませんでした: 」に下の「clone の失敗の理由」の文言を続けたものにして、用意を中止する |

clone の時間は、環境の作成の 3 分の目標に含めない。

clone の失敗の理由（`git` の標準エラー出力の行を、大文字と小文字を区別せずに上から照らし、最初に当たったもの）:

| 条件 | 理由の文言 |
|---|---|
| 終了コードが 124 か 137（`timeout` が打ち切った） | 「10 分以内に終わりませんでした」 |
| 出力に `authentication failed`、`could not read username`、`could not read password`、`http basic: access denied`、`the requested url returned error: 401`、`the requested url returned error: 403` のどれかがある | 「認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください」 |
| 出力に `repository not found`、`not found`、`does not appear to be a git repository`、`the requested url returned error: 404` のどれかがある | 「リポジトリが見つかりません。URL と読む権限を確かめてください」 |
| それ以外 | `git` が出した最後の空でない行（前後の空白を取り除く。500 文字で切り詰める）。行が無ければ「git が終了コード N で終わりました」（N は終了コード） |

トークンなしで認証の要るリポジトリを clone したときも、上の「認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください」になる（文言はトークンの有無で変えない）。

#### 接続設定の Git の値の読み取り

基盤が接続設定の Git の部分を使う所（環境の用意の実行、リポジトリの clone、本番環境の作成とリリースの前の push 済みの確かめ、接続設定 API と `applab settings show` の表示、環境の中のコマンドからの接続設定の一部の変更）は、すべてこの関数を通して値を読む。DB は読まない純粋な関数で、接続設定の処理のモジュールに置く。

| 入力 | 出力 |
|---|---|
| 接続設定の行（無ければ空） | 次の 5 つ。Git の種類（`gitlab`、`github`、空）、ホスト名、アクセストークン、コミットに載せる名前、メールアドレス |

| 場合 | ホスト名 | ほかの値 |
|---|---|---|
| 行が無い、または Git の種類が空 | 空 | すべて空 |
| 種類が `github` | `github.com`（行に残る値は使わない） | 行の値のまま。アクセストークンが無ければ空 |
| 種類が `gitlab` | 行の `git_host` | 行の値のまま。アクセストークンが無ければ空 |

#### 接続設定の Git の部分の検証

接続設定の保存（接続設定 API と、環境の中のコマンドからの接続設定の一部の変更の両方）で、Git の部分を上から順に確かめ、最初に当たったもので断る（400、入力欄の名前つき）。断ったときは接続設定を変えない。

| 順 | 確かめること | 断るときの文言（入力欄） |
|---|---|---|
| 1 | 種類が空なら、Git の部分（種類、ホスト名、アクセストークン、名前、メールアドレス）をすべて空にして保存する（以降を確かめない） | ― |
| 2 | 種類が `gitlab` か `github` | 「Git の種類は GitLab か GitHub を選んでください」（`git_kind`） |
| 3 | 種類が `gitlab` なら、ホスト名がホスト名の形。種類が `github` なら、送られたホスト名は使わず、保存する値を `github.com` にする | 「Git のホスト名を入力してください」（`git_host`） |
| 4 | 消す指定（画面は `clear_git_token`、コマンドは `clear_token`）が真で、送られたアクセストークンが空でないなら断る | 「アクセストークンを消すときは、新しいアクセストークンを入れないでください」（`git_token`） |
| 5 | 送られたアクセストークンが空でなければ 500 文字以下。保存する値は、消す指定が真なら空（NULL）、送られた値が空でなければその値、空なら登録済みの値（登録済みが無ければ空） | 「アクセストークンは 1〜500 文字で入力してください」（`git_token`） |
| 6 | 名前が 1〜50 文字 | 「名前は 1〜50 文字で入力してください」（`git_user_name`） |
| 7 | メールアドレスの形 | 「メールアドレスの形式が正しくありません」（`git_user_email`） |

続けて、「Git の接続先と通知の宛先の確認」（本番環境があるあいだに、メールアドレスが空になる保存を断る）を行う。この確認はアクセストークンを見ないので、トークンだけを消す保存は本番環境があるあいだも通る。

種類を `github` から `gitlab` などに変えても、送られたアクセストークンが空なら登録済みのトークンを残す（入力欄を空のまま保存したら登録済みを残す、という決まりのとおり）。

#### リポジトリの URL の検査

環境の作成の受け付けで、名前の形式の確かめのすぐあとに行う。上から順に確かめ、最初に当たったもので断る。

| 順 | 確かめること | 断るときの文言 |
|---|---|---|
| 1 | 前後の空白を取り除く。空なら clone しない（以降を確かめない） | ― |
| 2 | 500 文字以下 | 「URL は 500 文字までにしてください」 |
| 3 | 先頭が `-` でない。空白と制御文字を含まない | 「URL の形が正しくありません」 |
| 4 | `http://` か `https://` で始まる（大文字と小文字を区別しない）なら、URL を部品に分け、利用者名もパスワードも無い | 「URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください」 |
| 5 | `http://` か `https://` で始まるなら、ホスト名があり、英数字と `.` と `-` だけでできていて、ポートがあれば 1〜65535 の数字 | 「URL の形が正しくありません」 |
| 6 | `ssh://` で始まるなら、ホスト名がある。どれでもなければ、SSH の短い形（`[利用者名@]ホスト名:パス`。利用者名は英数字と `.`、`_`、`-`、ホスト名は英数字と `.`、`-`、パスは 1 文字以上で `://` を含まない）に合う | 「URL の形が正しくありません」 |

ホストの比べ方（clone のアクセストークンの判断と、本番環境の作成とリリースの前の確かめの (5) で共通）: URL のホスト名は、`http://`、`https://`、`ssh://` の形なら URL を部品に分けたときのホスト名、SSH の短い形なら `@` と `:` のあいだ（`@` が無ければ先頭から `:` まで）とする。接続設定の Git のホスト名は、末尾の `:ポート番号` を取り除く。2 つを大文字と小文字を区別せずに比べる。ポート番号と利用者名は比べない。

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
- 本番環境の公開アプリも同じ流れで、送り先と状態の判定だけが違う（「そのほかの処理」の公開アプリの関門の判定）。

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
    alt 入ったことを示すクッキーがある
        C->>U: 中継
        U-->>B: claudecodeui の先頭
    else クッキーが無い
        C-->>B: 入るためのページへ移る
        B->>C: 入るためのページ
        C->>P: 入るためのページの要求
        P->>U: 記録してあるパスワードでログイン
        U-->>P: 画面のトークン
        P-->>B: トークンを入れて 先頭へ移るページ
        B->>C: 先頭を開く
        C->>U: 中継
        U-->>B: claudecodeui の先頭
    end
```

| 処理 | 内容 |
|---|---|
| Caddy の振り分け | 9-1 の Caddy の設定のとおり。先頭のページ（`GET /`）で「入った」クッキーが無い通信だけを入るためのページへ移す |
| 入るためのページの用意 | 関門の判定（環境の画面）を通ったあと、記録してあるパスワードで claudecodeui にログインして画面のトークンを得る（失敗したら 502）。画面のトークンと「入った」クッキーの名前を返す。DB には書かない |
| 入るためのページ | 画面のトークンを `localStorage` の `auth-token` に入れ、「入った」クッキー（有効時間 1 時間）を付けて、`/` へ `location.replace` で移る小さな HTML。claudecodeui のログイン画面は出ない |
| claudecodeui の先頭 | claudecodeui がどの画面を出すかは claudecodeui に任せる。基盤は会話を始めないので、会話の一覧は利用者が始めた会話だけになる |
| 2 回目から | 「入った」クッキーがある 1 時間のあいだは、Caddy が入るためのページを通さずに claudecodeui の先頭へ中継する |

「入った」クッキーは環境の画面用のポートごとの名前なので、ある環境を削除したあと 1 時間以内に、同じポートを割り当てられた新しい環境を同じブラウザーで開くと、入るためのページを通らずに先頭へ中継される。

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
| 対象の本番環境の選び方 | クエリ `prod=1` か本番環境の操作（`/internal/production...`）なら、対象の環境の本番環境を選ぶ。無ければ（作成を除き）「本番環境はありません」 |
| 公開アプリと利用者の選び方 | 公開アプリは、対象の環境（`prod=1` なら対象の本番環境）の中から名前で探す。利用者の管理の操作の相手は、ユーザー名から探す。見つかった番号で、画面の API と同じ業務の処理を呼ぶ |
| 接続設定の一部の変更 | 登録済みの接続設定を読み（Git の部分は「接続設定の Git の値の読み取り」の値）、AI の部分（方式、URL、キー、モデル名）か、Git の部分（種類、ホスト名、アクセストークン、名前、メールアドレス、消す指定）だけを依頼の値に置き換え、ほかの部分は登録済みの値のまま、接続設定の保存の処理に渡す。登録済みのキーは、空で渡して「登録済みの値を変えない」扱いにする。Git の部分は、種類が `none` なら Git の部分を空にして渡す（Git の接続先を未登録に戻す）。種類が `gitlab` か `github` でなければ「Git の種類を選んでください」で断る。種類が `github` で依頼のホスト名が空でなければ「GitHub ではホスト名を指定しません」で断る。アクセストークンは任意で、空なら空のまま渡す（保存の処理が登録済みの値を残す）。消す指定は、依頼の `clear_token` をそのまま保存の処理の消す指定に渡す。反映は、画面と同じく環境を停止して再開したとき |
| 環境の作成 | 名前と `set_names`（依頼の値をそのまま。検査は環境の作成の受け付けが行う）とリポジトリの URL に加えて、「環境の画面の言語の決め方」のコマンドの場合で決めた言語を、環境の作成の受け付けに渡す |
| 呼び出した環境そのものへの停止と削除 | 対象が呼び出した環境なら、停止と削除を受け付けたあと、2 秒待ってから、コンテナを止める、または消す（依頼したコマンドに応答が届く前に、コマンドを実行しているコンテナを止めないため。NAS のマウントの追加と解除による作り直しと同じ扱い）。別の環境なら待たない |

#### 秘密の読み取り

必須の秘密が要る操作（`settings ai --mode endpoint`、`password`、`user add`、`user reset-password`、`prod env secret`）で、`applab` が基盤に依頼する前に、次の順に確かめて読む（必須の秘密の読み取り）。どこかで断ったら、基盤には何も依頼しない。`settings git --kind gitlab` と `github` のアクセストークン（`APPLAB_GIT_TOKEN`）は、下の任意の秘密の読み取りで読む。

| 順 | 確かめること | 断るときの文言（標準エラー出力、終了コード 1） |
|---|---|---|
| 1 | コマンドを実行したフォルダが Git リポジトリの中にある（`git rev-parse --show-toplevel` が成功する）。続けて、3-1 の秘密を書く `.env` の「場所」の決め方で、本体の作業ツリーの最上位のフォルダを求める（worktree の中で実行しても、作業フォルダの直下の `.env` を読むため）。手順 2〜4 はこのフォルダで行う | 「Git リポジトリの中で実行してください」 |
| 2 | 最上位のフォルダに `.env` のファイルがある | 「.env がありません」 |
| 3 | `.env` が Git の管理から外れている（最上位のフォルダで `git check-ignore -q .env` が成功する。すでに Git で管理しているファイルは外れていない扱いになる） | 「.env が Git の管理から外れていません。.gitignore に .env を足してください」 |
| 4 | 操作に要る変数が、3-1 の形式で読んだ `.env` にあり、値が空でない（要る変数を 3-1 の表の順に見て、最初に欠けたものを知らせる） | 「.env に <変数の名前> がありません」 |

`.env` は読むだけで書き換えない。読んだ秘密は、依頼の本文（JSON）で基盤に送り、コマンドの引数、環境変数、ファイル、出力には書かない。

任意の秘密の読み取り（`settings git --kind gitlab` と `github` の `APPLAB_GIT_TOKEN`）は、次の順に読む。本体の作業ツリーの最上位を求める処理と、`.gitignore` の確かめと、`.env` の形式の読み方は、必須の秘密の読み取りと共通の内部の処理にする。

| 順 | 確かめること | 結果 |
|---|---|---|
| 1 | コマンドを実行したフォルダが Git リポジトリの中にある（`git rev-parse --show-toplevel` が成功する）。続けて、必須の秘密の読み取りの手順 1 と同じく本体の作業ツリーの最上位のフォルダを求める | Git リポジトリの外なら、`.env` が無いものとして扱い、値は「無い」で終える（断らない） |
| 2 | 最上位のフォルダに `.env` のファイルがある | 無ければ、値は「無い」で終える（断らない） |
| 3 | `.env` が Git の管理から外れている（必須の秘密の読み取りの手順 3 と同じ確かめ） | 外れていなければ、「.env が Git の管理から外れていません。.gitignore に .env を足してください」で断る（標準エラー出力、終了コード 1。基盤には何も依頼しない） |
| 4 | `.env` に変数があり、値が空でない | 変数が無いか値が空なら、値は「無い」で終える（断らない）。あれば、その値を返す |

「無い」のときは、依頼の本文のアクセストークンを空で送る（基盤は登録済みのトークンを残す）。

#### 本番環境の作成の前の確かめ

本番環境の作成の受け付けで、上から順に確かめ、最初に当たった理由だけで断る（どれも 400）。「本番環境は既にあります」はこの表より先に確かめる。

| 順 | 確かめること | 断るときの文言 |
|---|---|---|
| (1) | 持ち主の接続設定に、Git の接続先（Git の種類。ホスト名は種類から決まるか、種類が GitLab なら保存のときに必須にしてある）とメールアドレスがある。アクセストークンは問わない | 「接続設定に Git の接続先とメールアドレスを登録してください」 |
| (2) | 組になる環境が稼働中である（続けて、環境が削除中なら 409「ほかの操作を実行中です」） | 「環境を再開してから本番環境を作ってください」 |
| (3) | 作業フォルダが Git リポジトリの最上位である（下の「作業フォルダの git の実行」の、最上位の確かめ） | 「作業フォルダが Git リポジトリではありません」 |
| (4)〜(7) | 下の「リモートの最新の取り込みと既定のブランチの取り直し」 | 下の表の文言 |
| (8) | 環境の中で `git rev-parse --verify --quiet refs/remotes/origin/<既定のブランチ>^{commit}` が成功する（リモートの既定のブランチに 1 つ以上コミットがある） | 「リモートの既定のブランチに push されていないため、本番環境を作れません」 |

(5) で比べる接続設定の Git のホスト名と、(6)(7) で渡すアクセストークンは、「接続設定の Git の値の読み取り」の値にする（種類が GitHub ならホスト名は `github.com`。トークンが無ければ空）。リリースの前の確かめの手順 3 でも同じ。

#### リモートの最新の取り込みと既定のブランチの取り直し

本番環境の作成とリリースの前に、push 済みかを確かめる処理。環境のコンテナの中で、環境の利用者として、作業フォルダで実行する。上から順に確かめ、最初に当たった理由で断る。

| 順 | 確かめること | 断るときの文言 |
|---|---|---|
| (4) | `git remote get-url origin` が成功し、空でない URL を返す | 「リモートのリポジトリ（origin）がありません。接続設定の Git のホストにリポジトリを作り、push してください」 |
| (5) | その URL のホスト名が、持ち主の接続設定の Git のホスト名と同じ（「ホストの比べ方」）。URL のホスト名を取り出せないとき、Git の接続先が未登録のときも違うものとして扱う | 「リモートのリポジトリが、接続設定の Git のホストと違います」 |
| (6) | `timeout 60 git fetch --prune origin` が成功する（消されたブランチも反映する） | 「リモートのリポジトリに接続できませんでした」 |
| (7) | `timeout 60 git remote set-head origin --auto` が成功し、続けて `git symbolic-ref --quiet --short refs/remotes/origin/HEAD` が `origin/<ブランチ名>` を返す。`origin/` を取り除いたものを既定のブランチの名前とする | 「リモートの既定のブランチが分かりません。リモートのリポジトリに push してください」 |

(6) と (7) の `git` には、clone と同じく `GIT_TERMINAL_PROMPT=0`、`GIT_ALLOW_PROTOCOL=http:https:ssh`、`GIT_SSH_COMMAND=ssh -o BatchMode=yes` を渡す。`origin` の URL が `http://` か `https://` で、アクセストークンがあるときだけ、アクセストークンを HTTP のヘッダーで渡す環境変数（clone の手順 1 と同じ）も渡す。トークンが無ければヘッダーを付けずに取り込む（認証の要るリモートなら (6) の「リモートのリポジトリに接続できませんでした」になる）。(5) でホストが同じことを確かめてあるので、トークンは接続設定の Git のホストにだけ送られる。マージリクエストでマージした版も、この取り込みでそのまま確かめられる。

#### 作業フォルダの git の実行

作業フォルダで `git` を実行する処理を 1 か所にまとめる。リポジトリの clone、push 済みの確かめ、リリースの前の確かめ、中身の取り出し、既定のブランチの名前の読み取りは、どれもこれを通る。

| 処理 | 内容 |
|---|---|
| 場所 | 環境の中の作業フォルダは `/workspace/<環境の名前>`、worktree のフォルダは `/workspace/<環境の名前>-worktrees`。基盤から見た場所は `/volumes/workspaces/環境の番号/app` と `/volumes/workspaces/環境の番号/worktrees` |
| 実行 | Docker の連携ライブラリの「コンテナの中でのコマンドの実行」で、環境のコンテナの中で、環境の利用者（`node`）として `git -C /workspace/<環境の名前> <引数>` を実行する。渡された環境変数を付ける。終了コードと出力を返す |
| 最上位の確かめ | `git rev-parse --is-inside-work-tree` が `true` を返し、`git rev-parse --show-toplevel` が `/workspace/<環境の名前>` を返すこと。違えば「作業フォルダが Git リポジトリではありません」のエラー |

#### 本番環境の用意の実行（作成、再開、NAS のマウントによる作り直しに共通）

```mermaid
flowchart TD
    S[開始] --> F{初回の作成か}
    F -->|はい| D1[本番環境の保存領域に docker app env relay のフォルダを作り 空の .env を書く]
    D1 --> N1[本番環境専用のネットワークを作り Caddy と基盤をつなぐ]
    F -->|いいえ| RM[古いコンテナを消す]
    N1 --> NP
    RM --> NP[NAS のマウントごとに保存領域を作り 接続できるかを確かめる]
    NP --> CC[コンテナを作って起動する 接続できない NAS のマウント先は書き込みできない空のフォルダにする]
    CC -->|起動に失敗| ERR[作成ならエラー それ以外は起動しませんでした]
    CC --> DC[入れ子の Docker の起動の結果を読む 最長 60 秒]
    DC --> OK[警告を更新し 状態を稼働中にする]
```

| 処理 | 内容 |
|---|---|
| アドレスの区画 | 作成の受け付けで、本番環境用のアドレスの範囲の中で使われていない最も小さい区画の番号を選ぶ |
| 名前 | コンテナは `{スタックの名前}-prod-{本番環境の番号}`、ネットワークは `{スタックの名前}-prod-{本番環境の番号}-net`。Caddy と基盤は、このコンテナの名前で本番環境に届く |
| NAS の接続の確認 | 環境と同じ処理（NAS のマウントの指定の用意）を、本番環境の NAS のマウントで呼ぶ。1 件でも接続できなければ NAS の警告を立てる |
| コンテナの指定 | 本番環境のイメージ。特権を与える。サーバーの Docker のソケットは渡さない。メモリの上限（スワップを含めた上限も同じ値）と CPU の上限は本番環境の行の値。再起動の方針は「止めない限り常に再起動」。マウントは 3-1 の本番環境のデータの置き場所の 4 つと NAS のマウント。環境変数は本番環境専用のネットワークのアドレスの範囲（`APPLAB_ENV_SUBNET`）だけで、合言葉、接続設定、NAS の部署共通アカウントは渡さない |
| 入れ子の Docker の起動の結果 | 本番環境の起動スクリプト（第 9 章）が書いた結果のファイルを、コンテナの中のコマンドの実行で読む。失敗なら入れ子の Docker の警告を立て、状態は稼働中にする |
| 今の版の起動 | 本番環境の起動スクリプトが、今の版があれば `docker compose up -d` を実行する（再開と作り直しとサーバーの再起動のあとに、本番のアプリが戻るようにするため）。基盤は待たない |

作成の処理が終わったら、状態を稼働中、監視の状態を `unmonitored` のままにする。作り直し（NAS のマウント）の後は、変更中の操作として起動の確認を行う。再開の後は、起動の確認をせずに稼働中にする（3-3）。

#### リリース

```mermaid
sequenceDiagram
    participant A as applab か画面
    participant P as ProductionService
    participant B as RemoteBranchChecker
    participant R as ReleaseManager
    participant E as 環境のコンテナ
    participant PR as 本番環境のコンテナ
    A->>P: リリース コミット
    P->>B: push 済みの確かめ
    B->>E: 最上位の確かめ origin fetch set-head
    E-->>B: 結果
    B->>E: コミットの解決と 既定のブランチに含まれるかの確かめ
    B-->>P: 40 文字のコミット
    P->>R: リリースの前の確かめ
    R->>E: 中身の一覧 .env.example 変更の有無
    R-->>P: 足りない項目 コミットしていない変更の印
    P->>P: 操作の開始 版の付け替え 状態はリリース中
    P-->>A: 受け付け コミットしていない変更の印
    P->>R: 中身を置く
    R->>E: 作業フォルダで git archive の出力を受け取る
    R->>R: 本番環境の保存領域に展開し 今の版と前の版を入れ替える
    P->>R: .env を書き docker compose を起動する
    R->>PR: docker compose up -d --build --remove-orphans
    P->>P: 起動の確認と操作の終わり
```

リリースの前の確かめ（受け付けの前に、同期で行う。上から順に確かめ、最初に当たったもので断る）:

| 手順 | 内容 | 断るときの文言 |
|---|---|---|
| 1 | 組になる環境が稼働中である | 「環境を再開してからリリースしてください」 |
| 2 | 作業フォルダが Git リポジトリの最上位である（「作業フォルダの git の実行」の最上位の確かめ） | 「作業フォルダが Git リポジトリではありません」 |
| 3 | 「リモートの最新の取り込みと既定のブランチの取り直し」の (4)〜(7) | その表の文言 |
| 4 | コミットが空なら `refs/remotes/origin/<既定のブランチ>` にする。空でなければ形式（英数字と `.`、`_`、`/`、`-`、`~`、`^` で 1〜100 文字、先頭は `-` 以外）を確かめる。`git rev-parse --verify --quiet --end-of-options <コミット>^{commit}` で 40 文字のコミットに直す | 形式の違反と解決の失敗は「そのコミットはありません」 |
| 5 | `git merge-base --is-ancestor <40 文字のコミット> refs/remotes/origin/<既定のブランチ>` の終了コードが 0（リモートの既定のブランチに含まれる） | 「そのコミットはリモートの既定のブランチ（<既定のブランチ>）にありません」 |
| 6 | 本番の公開アプリが 1 つ以上ある（DB） | 「先に本番の公開アプリを登録してください」 |
| 7 | `git ls-tree --name-only <コミット>` の直下の名前の一覧に `.env.example` がある | 「.env.example がありません」 |
| 8 | 同じ一覧に compose のファイル（`compose.yaml`、`compose.yml`、`docker-compose.yaml`、`docker-compose.yml` のどれか）がある | 「compose のファイルがありません」 |
| 9 | `git show <コミット>:.env.example` で中身を読み、項目の名前（空の行と `#` で始まる行を読み飛ばし、`=` を含む行の `=` より前の前後の空白を取り除いたもの。行頭の `export ` は取り除く）のうち、本番の `.env` の項目に無いものが無い | 「本番の .env に次の項目がありません: 名前, 名前」（書かれた順） |
| 10 | `git status --porcelain` の出力が空でなければ、コミットしていない変更がある印を立てる（断らない。Git で管理していないファイルを含み、`.gitignore` で無視されるものは含まない） | ― |

前の版に戻すときは、push 済みかを確かめない。

リリースの実行（別スレッド）:

| 手順 | 内容 |
|---|---|
| 1 | 受け付けの中で、前の版の行を消し、今の版の行を前の版にし、指定のコミットと受け付けた日時で今の版の行を足す |
| 2 | 環境のコンテナの中で、環境の利用者として作業フォルダ（`/workspace/<環境の名前>`）で `git archive --format=tar <コミット>` を実行し、標準出力を本番環境の保存領域の `app/incoming.tar` に書き出す（コンテナの中でのコマンドの実行と、標準出力のファイルへの書き出し） |
| 3 | `app/incoming/` を空にして作る。tar のメンバーの名前に絶対パス（`/` か `\` で始まるもの）があれば、展開の前に断る（`tarfile` の `data` の扱いは、絶対パスの先頭の `/` を取り除いて展開するだけで、断らないため）。続けて tar を Python の `tarfile` の `data` の扱い（`..`、装置のファイル、フォルダの外を指すリンクを断る）で展開し、tar を消す |
| 4 | `app/previous/` を消し、`app/current/` があれば `app/previous/` に名前を変え、`app/incoming/` を `app/current/` に名前を変える |
| 5 | 本番環境に置く `.env` のファイルを書き直す |
| 6 | 本番環境のコンテナの中で、`timeout 1800 docker compose -p app --project-directory /srv/applab/app/current --env-file /srv/applab/env/.env up -d --build --remove-orphans` を実行する。compose のプロジェクトの名前を版によらず `app` にするので、名前付きのボリューム（本番のデータ）は版をまたいで残る。本番環境の入れ子の Docker の保存領域とボリュームには、基盤は触れない |
| 7 | 起動の確認と操作の終わりを、「起動しなかったら前の版に戻す（前の版が無ければ起動しませんでした）」の指定で行う。手順 2〜4 か 6 が失敗したとき（終了コードが 0 でない、時間切れ）も、起動しなかったものとして扱う |

成功したら、最後の結果を「リリースしました」にする。

#### 既定のブランチの名前の表示

本番環境の詳細を返すとき、組になる環境が稼働中なら、環境の中で、環境の利用者として作業フォルダで `git symbolic-ref --quiet --short refs/remotes/origin/HEAD` を実行し（リモートには接続しない）、`origin/<ブランチ名>` が返れば `origin/` を取り除いた名前を返す。環境が停止中なら「環境が停止中のため分かりません」を返す。そのほか（作業フォルダが Git リポジトリでない、記録が無い、実行に失敗した、環境が作成中かエラー）は「分かりません」を返す。

#### 前の版に戻す

| 手順 | 内容 |
|---|---|
| 1 | 持ち主の依頼のときは、受け付けで操作の開始（状態は前の版に戻し中）。リリースが起動しなかったときの自動は、実行中の操作のまま状態を前の版に戻し中にする |
| 2 | 版の行を付け替える（今の版の行を消し、前の版の行を今の版にする。前の版は無くなる） |
| 3 | 本番環境の保存領域で `app/current/` を消し、`app/previous/` を `app/current/` に名前を変える |
| 4 | 本番環境に置く `.env` のファイルを書き直し、リリースの手順 6 と同じ `docker compose up` を実行する |
| 5 | 起動の確認と操作の終わりを、「起動しなかったら起動しませんでした」の指定で行う |

成功したら、最後の結果を、持ち主の依頼のときは「前の版に戻しました」、自動のときは「起動しなかったので前の版に戻しました」にし、自動のときは「起動しなかったので前の版に戻しました」のメール（「本番のデータは戻っていません」の行を足す）を送る。

#### 変更中の操作

| 操作 | 内容 | 起動の確認に通らなかったとき |
|---|---|---|
| 本番の `.env` の変更 | 受け付けで、変える前の項目を写しに保存してから項目を変える。実行で本番環境に置く `.env` のファイルを書き直し、今の版があれば `timeout 600 docker compose -p app --project-directory /srv/applab/app/current --env-file /srv/applab/env/.env up -d` を実行する（docker compose は、設定が変わったサービスだけを作り直す）。成功したら最後の結果を「本番の .env を変えました」にする | 写しの項目に戻し、ファイルを書き直して同じ `up -d` を実行し、もう一度起動の確認を行う。通れば最後の結果を「起動しなかったので本番の .env を前に戻しました」にして同じ件名のメールを送る。通らなければ起動しませんでしたにする |
| 上限の変更 | 本番環境の行の上限を書き換え、本番環境のコンテナの上限を、動いているまま変える（コンテナの上限の変更） | 起動しませんでしたにする |
| 再起動 | 今の版があれば `timeout 600 docker compose -p app --project-directory /srv/applab/app/current --env-file /srv/applab/env/.env restart [サービスの名前]` を実行する | 起動しませんでしたにする |
| NAS のマウントによる作り直し | 本番環境の用意の実行を作り直しとして呼ぶ | 起動しませんでしたにする |

再起動のサービスの名前は、受け付けで、本番環境のコンテナの中の `docker compose ... config --services` の出力にあるかを確かめる。本番環境が停止中のときの本番の `.env` の変更と上限の変更は、DB とファイルを書くだけにし、状態を変えない（次の再開で、コンテナの指定とファイルから反映される）。

#### 起動の確認と操作の終わり

| 手順 | 内容 |
|---|---|
| 1 | 今の版が無ければ、確認をせずに 3 へ進む |
| 2 | 起動を待つ時間（本番環境の起動を待つ時間（分）× 設定の起動を待つ時間の単位（秒。既定 60。9-2））のあいだ、5 秒ごとに、本番の公開アプリのすべてへ監視と同じ接続（「監視」の接続の試し方）を試す。どの公開アプリも 1 回ずつ成功した時点で「起動した」とする。時間が過ぎたら「起動しなかった」とする。画面とコマンドの表示（「2 分」など）は分のまま変えない |
| 3 | 起動したら、状態を稼働中、実行中の操作を空にし、公開アプリが 1 つ以上あれば監視の状態を `up`（続けて失敗した回数は 0）にする。`down_notified` が真なら「戻りました」を送る |
| 4 | 起動しなかったら、呼んだ操作の指定に従う。リリースは前の版があれば前の版に戻す、無ければ 5。本番の `.env` の変更は写しに戻して確認し直す。ほかは 5 |
| 5 | 状態を起動しませんでした、実行中の操作を空にし、最後の結果を（リリース、前の版に戻す、本番の `.env` の変更のときだけ）「起動しませんでした」にして、「起動しませんでした」のメールを送る |

#### 停止、再開、削除

- 停止は、本番環境のコンテナを止め（待つのは 30 秒）、状態を停止中、監視の状態を `unmonitored` にする。コンテナ、ネットワーク、フォルダは残す。
- 再開は、本番環境の用意の実行を再開として呼び、稼働中にする。
- 削除は、次の順に行う。コンテナを消す。NAS のマウントの保存領域を消す。Caddy と基盤をネットワークから外してネットワークを消す。本番環境の保存領域の中のその本番環境のフォルダを消す。DB の行を消す（関連する行は一緒に消える）。途中で失敗したら状態をエラーにし、もう一度削除できるようにする（どの手順も、対象が無ければ何もしない作りにする）。
- 無効化された利用者の本番環境は、利用者の環境の停止（「そのほかの処理」の利用者の無効化）と同じく、操作を実行中の本番環境はその操作が終わるのを待って（最長 5 分）から停止する。

#### 本番の調査の中継

基盤の lifespan で、asyncio の TCP サーバーを基盤のコンテナのポート 2375 で始める。接続ごとに 1 つの要求だけを扱い、応答を返したら接続を閉じる（`docker` のコマンドは、次の要求で新しい接続を作る）。

```mermaid
sequenceDiagram
    participant D as 環境の中の docker
    participant R as RelayServer
    participant Q as RelayPolicy
    participant S as RelayRecordStore
    participant N as 本番環境の入れ子の Docker
    D->>R: 要求の頭 合言葉のヘッダー
    R->>R: 合言葉から環境と本番環境を割り出す 状態を確かめる
    R->>Q: メソッドとパスを判定する
    alt 許さない操作
        R->>S: 断った操作を記録する
        R-->>D: 403 この操作は本番の調査の中継では使えません
    else 許す操作
        R->>R: exec の作成なら本文を読みコマンドを取り出す
        R->>S: 操作を記録する 記録しない補助の要求は除く
        R->>N: unix ソケットに要求をそのまま送る
        N-->>R: 応答
        alt 101 で通信を切り替えた exec の開始
            R-->>D: 応答を返し 以後は両方向にそのまま流す
        else それ以外
            R-->>D: 応答を相手が閉じるまで流す
        end
    end
```

受け付けの手順:

| 手順 | 内容 |
|---|---|
| 1 | 要求の頭（要求の行とヘッダー）を、空の行まで読む。最大 64KB、30 秒で打ち切る。超えたら 400 で閉じる |
| 2 | ヘッダー `X-Applab-Env-Token` の合言葉で環境を探し、持ち主が有効であることを確かめる（DB の読み取りは `asyncio.to_thread` で行う） |
| 3 | 環境の本番環境を探す。状態が停止中、作成中、エラーなら断る |
| 4 | パスの先頭の API の版（`/v1.数字`）を取り除いてから、クエリを除いたパスとメソッドを、中継で許す操作の表で判定する。パスの区切りの中の名前は `[A-Za-z0-9_.:@/-]` だけを許し、`..` を含むパスは許さない操作として扱う |
| 5 | 許す操作のうち、本文があるもの（exec の作成と開始）は `Content-Length` の分だけ読む（最大 64KB）。`Transfer-Encoding: chunked` の本文を持つ要求は、許す操作にあたっても断る（許す操作に、その形の本文を送るものは無い） |
| 6 | exec の作成なら、本文の JSON の `Cmd`（文字列の配列）を取り出し、POSIX のシェルの書き方で引用して空白で区切った 1 つの文字列にする（4000 文字で切り詰める）。`Cmd` が無ければ空の文字列で記録する |
| 7 | 中継の記録を 1 件書く。書けなければ 500 で断る（記録の無い操作を通さないため） |
| 8 | 入れ子の Docker の中継用の unix ソケット（本番環境の保存領域の `relay/docker.sock`）に接続する。つながらなければ 502 |
| 9 | 要求の頭を送る。`Connection` ヘッダーは、`Upgrade` ヘッダーがあるとき（exec の開始）は元のまま、それ以外は `close` に書き換える。合言葉のヘッダーは取り除く。続けて読んだ本文を送る |
| 10 | 応答の頭を読み、状態が 101 なら、応答の頭を返してから、両方向のバイト列を、どちらかが閉じるまでそのまま流す（`docker exec` の入出力）。それ以外は、応答の頭と本文を、入れ子の Docker が閉じるまでそのまま流す（`docker logs -f` と `docker events` も同じ） |

中継で許す操作の表（API の版を取り除いたパス。`{id}` はコンテナかイメージかネットワークかボリュームの名前か番号、`{exec}` は exec の番号）:

| 操作の種類の名前 | メソッドとパス | 記録 |
|---|---|---|
| `ping` | `GET /_ping`、`HEAD /_ping` | しない（`docker` のコマンドが毎回行う接続の確認のため） |
| `version` | `GET /version` | する |
| `info` | `GET /info` | する |
| `ps` | `GET /containers/json` | する |
| `inspect` | `GET /containers/{id}/json`、`GET /images/{id}/json`、`GET /networks/{id}`、`GET /volumes/{id}` | する |
| `logs` | `GET /containers/{id}/logs` | する |
| `stats` | `GET /containers/{id}/stats` | する |
| `top` | `GET /containers/{id}/top` | する |
| `diff` | `GET /containers/{id}/changes` | する |
| `cp` | `GET /containers/{id}/archive` | する |
| `cp` | `HEAD /containers/{id}/archive` | しない（取り出しの前の確認のため） |
| `images` | `GET /images/json` | する |
| `network ls` | `GET /networks` | する |
| `volume ls` | `GET /volumes` | する |
| `system df` | `GET /system/df` | する |
| `events` | `GET /events`（`docker stats` が使う） | する |
| `exec` | `POST /containers/{id}/exec` | する（実行したコマンドも） |
| `exec` | `POST /exec/{exec}/start`、`POST /exec/{exec}/resize`、`GET /exec/{exec}/json` | しない（exec の作成と同じ操作の続きのため） |

断った操作の種類の名前: コンテナの操作（`POST /containers/{id}/<操作>`）は最後の区切りの名前（`stop`、`start`、`restart`、`kill`、`pause`、`unpause`、`rename`、`update`、`attach`、`wait` など）。`DELETE /containers/{id}` は `rm`、`POST /containers/create` は `create`、`PUT /containers/{id}/archive` は `cp`、`POST /images/create` は `pull`、`POST /build` は `build`、`DELETE /images/{id}` は `rmi`。どれにも当たらなければ、メソッドと、名前の区切りを `{id}` に置き換えたパス（例: `POST /networks/{id}/connect`）を 100 文字で切り詰めたもの。

`docker inspect` の結果に本番の秘密（環境変数）が含まれても、中継は伏せずにそのまま返す（AI の接続先に送られることは要件で許されている）。中継の中で本番を書き換える `docker exec` も止めない（記録と共通のスキルの決まりで抑える）。

#### 環境の中の Docker のコンテキスト

| 処理 | 内容 |
|---|---|
| 環境のコンテナの指定 | 「環境の用意の実行」のコンテナの指定に、中継の URL（環境変数 `APPLAB_RELAY_URL`、値は `tcp://applab:2375`。`applab` は基盤が環境専用のネットワークで持つ別名）を足す |
| 環境の起動スクリプト | 起動のたびに、環境の利用者の `~/.docker/config.json` を読み（無ければ空から始める）、`HttpHeaders` の `X-Applab-Env-Token` だけを環境の合言葉に書き換えて保存する（ほかの項目は残す。Docker の CLI は、このヘッダーをすべての要求と通信の切り替えの要求に付ける）。続けて、Docker のコンテキスト `prod` を、`APPLAB_RELAY_URL` を接続先にして作る（あれば接続先を書き直す）。既定のコンテキストは変えない |

#### 監視

基盤の lifespan で始める asyncio の処理が、設定の監視の間隔（秒。既定 60。9-2）ごとに次を行う。基盤の入口の業務の処理の組み立てで、差し替えの指定（単体テストと結合テスト）が無ければ設定の値を監視の処理に渡す。1 回の処理が間隔を超えても、次の回は前の回が終わってから始める（重ねない）。3 回続けて失敗したら止まったとみなす決まりは、間隔によらない。

| 手順 | 内容 |
|---|---|
| 1 | すべての本番環境について、監視の対象（3-3）かを DB で調べる。対象でないのに監視の状態が `unmonitored` でなければ、`unmonitored`、続けて失敗した回数を 0 にする |
| 2 | 対象の本番環境ごとに、公開アプリのすべてへ同時に接続を試す。1 つでも失敗したら、その回はその本番環境の失敗とする |
| 3 | 監視の状態が `unmonitored` なら `up` にしてから判定する。成功なら、続けて失敗した回数を 0、状態を `up` にし、`down_notified` が真なら「戻りました」を送る。失敗なら回数を 1 増やし、3 以上で状態が `up` なら `down` にし、`down_notified` を真にして「止まりました」を送る |
| 4 | 書き込みは、3-2 の条件付きの更新文で行う（その間に操作が始まった本番環境の結果は捨てる） |
| 5 | 前に中継の記録を消してから 24 時間たっていれば（基盤の起動の直後の回を含む）、記録の日時が 90 日より前の行を消す |

接続の試し方: 本番環境のコンテナの名前と、公開アプリの環境の中のポート番号へ、HTTP/1.1 の `GET /`（ヘッダーは `Host` と `Connection: close` だけ）を送り、応答の状態の行を読む。接続から状態の行を読むまでの打ち切りは 10 秒。状態が 100〜499 なら成功（3xx の転送先は追わない。関門を通らないので 401 と 403 を返すアプリも成功）、500〜599、応答が無い、つながらない、時間切れなら失敗。

「戻りました」を送ったら `down_notified` を偽にする。監視の処理で例外が起きたら、エラーログに出して、次の回に続ける。

#### 通知のメール

| 処理 | 内容 |
|---|---|
| 送り方 | 送る処理は、基盤の asyncio の処理の中の 1 つの仕事として始める（別スレッドの操作から送るときは、lifespan で覚えたイベントループに `asyncio.run_coroutine_threadsafe` で頼む）。送信は `asyncio.to_thread` で別のスレッドで行い、監視の処理を待たせない。イベントループを覚えていないとき（管理用のコマンドと単体テスト）は、呼んだスレッドで送る（呼んだスレッドでイベントループが動いているときは、別のスレッドを 1 つ立てて送る） |
| 送り直し | 送れなければ設定の通知のメールの送り直しの待ち時間（秒。既定 60。9-2）だけ待って送り直し、送り直しは 3 回まで（最初の 1 回と合わせて 4 回）。基盤の入口の組み立てで、差し替えの指定が無ければ設定の値を通知の処理に渡す。それでも送れなければ、エラーログに「通知のメールを送れませんでした」と本番環境と件名を出し、本番環境があれば通知のメールの警告を立てる |
| 警告を消す | その本番環境の通知のメールを送れたら、通知のメールの警告を消す |
| 宛先が無い | 送る時点で宛先のメールアドレスが無ければ、送れなかったものとして扱う（送り直しはしない） |
| メールサーバーの設定が無い | `SMTP_HOST` が空なら、送れなかったものとして扱う（送り直しはしない） |

#### 持ち主の変更

```mermaid
flowchart TD
    S[管理者が持ち主の変更を頼む] --> C[新しい持ち主の確かめ 登録 上限 同じ名前 Git の接続先とメールアドレス]
    C -->|当てはまる| NG[理由を返して断る]
    C --> B[環境の操作の開始]
    B --> SH[SMB サーバーの共有を元の名前で消す]
    SH --> DB[持ち主と共有の権限を付け替え 開ける人に新しい持ち主を足す]
    DB --> SA[SMB サーバーの共有を新しい名前で足す]
    SA --> EV[作業フォルダの直下の .env から APPLAB_ で始まる行を消す]
    EV --> R{環境は稼働中か}
    R -->|はい| RC[環境を作り直す 新しい持ち主の接続設定で起動する]
    R -->|いいえ| END[操作を終える]
    RC --> M[新しい持ち主に持ち主になりましたを送る]
    END --> M
```

| 処理 | 内容 |
|---|---|
| 新しい持ち主の確かめ | インターフェース仕様の利用者の管理 API（持ち主の変更）の順に確かめる。新しい持ち主の接続設定は、Git の種類とメールアドレスの両方があることを確かめる（アクセストークンは求めない） |
| 共有の付け替え | 元の持ち主の共有の権限の行を消し、新しい持ち主の行を読み書きで作る（新しい持ち主の行が既にあれば読み書きに変える）。SMB 共有の名前は「新しい持ち主のユーザー名-環境の名前」になる |
| 開ける人 | 環境と本番環境のすべての公開アプリの開ける人に、新しい持ち主の行を足す（無いときだけ）。元の持ち主の行は残す（開ける人の指定は残すため） |
| `.env` の行を消す | 基盤のコンテナから、作業フォルダの保存領域の `環境の番号/app/.env`（作業フォルダの直下の `.env`）を読み、名前（`=` の前の前後の空白を取り除いたもの）が `APPLAB_` で始まる行だけを消して書き戻す。ファイルが無ければ何もしない。停止中の環境でも行う。worktree の中の `.env` は読まない（`applab` は作業フォルダの直下の `.env` だけを読むため） |
| 作り直し | 持ち主の変更の操作を終えて（実行中の操作を空にして）から、稼働中なら環境の作り直しを呼ぶ（状態は作成中を経て稼働中）。停止中なら作り直さず、次の再開で新しい持ち主の接続設定で起動する |
| 残すもの | 作業フォルダ、worktree のフォルダ、会話の記録（claudecodeui のプロジェクトの登録を含む）、環境に入れたセットとセットのスキル（作り直しでもセットを取得し直さない）、本番環境（作り直さない）、本番の `.env`、本番のデータ、中継の記録 |

#### 画面からの NAS のマウント

画面の NAS のマウント API は、環境の中のコマンド専用の API と同じ NAS のマウントの業務の処理（検証、記録、作り直し）を呼ぶ。本番環境のときは、記録したあと、変更中の操作の「NAS のマウントによる作り直し」を始める。

#### NAS のマウントの指定の用意

「環境の用意の実行」の中の「NAS の接続の確認」と「接続できない NAS のマウント先を書き込みできない空のフォルダにする」の処理を、環境と本番環境で共通の 1 つの関数にする。関数は、NAS のマウントの一覧と保存領域の名前の付け方を受け取り、保存領域を作り直して接続を確かめ、コンテナのマウントの指定の一覧と、接続できないものがあったかを返す。

#### 起動時の整合（本番環境）

「そのほかの処理」の環境の起動時の整合のあとに行う。

| 処理 | 内容 |
|---|---|
| 中断した操作 | 実行中の操作が残っている本番環境は、作成か削除なら状態をエラー、それ以外なら起動しませんでしたにし、操作の印を消す（3-3） |
| コンテナ | 状態が稼働中か起動しませんでしたの本番環境のコンテナが無いか止まっていれば、本番環境の用意の実行を再開として呼ぶ。できなければ起動しませんでしたにする |
| ネットワーク | Caddy と基盤が各本番環境のネットワークにつながっていなければつなぎ直す |
| 中継と監視 | lifespan で、中継のサーバーと監視の処理を始める。基盤が止まるときは、監視の処理を止め、中継のサーバーを閉じる |

#### そのほかの処理

| 処理 | 内容 |
|---|---|
| 削除の前の確認 | 環境が稼働中なら、環境のイメージに入れた確認用のスクリプト（9-1）を、環境の利用者として、引数に作業フォルダ（`/workspace/<環境の名前>`）と worktree のフォルダ（`/workspace/<環境の名前>-worktrees`）を付けて、コンテナの中で実行する。稼働中でなければ「調べられない」を返す |
| セットの新しい版の確認 | 環境の一覧を返すとき、環境ごとに、環境に入れたセットを 1 つずつ見る。版が `pending` のもの、設定ファイルから消えたものは飛ばす。残りのセットごとに最新のコミットの識別子を取得し（セットのリポジトリの連携ライブラリの `git ls-remote`）、取り込んだ版と違えば、その環境の新しい版があるかの印を真にする（1 つでも当たれば真。取得に失敗したセットは「新しい版がある」にしないが、ほかのセットで真になれば真のまま）。取得の結果（失敗を含む）は、セットの名前ごとに基盤のメモリに 10 分間覚えておき、その間は取得し直さない。セットを選ばない環境は偽 |
| 利用者の無効化 | 利用者を無効にし、SMB サーバーの利用者を無効にする。続けて、その人の稼働中の環境を 1 つずつ停止する。操作を実行中の環境は、その操作が終わるのを待って（最長 5 分）から停止する |
| SMB サーバーの操作 | 基盤が、SMB サーバーのコンテナの中で Samba の標準のコマンドを実行する。利用者の登録とパスワードの変更では、OS の利用者を作り（無いときだけ）、Samba のパスワードを設定する。パスワードは引数ではなく、実行するコマンドの環境変数で渡す。共有の追加では、共有の名前（持ち主のユーザー名-環境の名前）と、SMB サーバーの中の作業フォルダの保存領域の `/workspaces/環境の番号/app`（作業フォルダだけ。worktree のフォルダは含めない）を登録し、接続できる利用者、読み取りだけの利用者、読み書きできる利用者の一覧を、共有の権限の行から作って設定する。書き込んだファイルの所有者は、環境の利用者の番号にそろえる |
| 起動時の整合 | 基盤の起動のとき、次を行う。実行中の操作が残っている環境は、状態をエラーにして操作の印を消す。稼働中の環境のコンテナが無いか止まっていれば起動し、できなければエラーにする。Caddy と基盤が各環境のネットワークにつながっていなければつなぎ直す。SMB サーバーに、すべての有効な利用者の OS の利用者があることを確かめ、無ければ作る。続けて、「起動時の整合（本番環境）」を行う |
| 公開アプリの関門の判定 | 公開用のポートの公開アプリが本番環境のものなら、送り先を本番環境のコンテナの名前と環境の中のポート番号にし、本番環境の状態が稼働中、リリース中、前の版に戻し中、変更中、起動しませんでしたのどれかでなければ「アプリは現在動いていません」（503）にする。開ける人の判定と署名付きの証明書は「関門の判定」のとおり |
| 本番の `.env` の項目の伏せ字 | 接続設定の伏せ字化の関数（末尾 4 文字だけ残す）を使う |
| 環境の一覧と詳細の本番環境の要約 | 本番環境の有無、状態、監視の状態を返す |

バッチ:

| DS-ID | バッチ | 動く時機 | 内容 |
|---|---|---|---|
| `DS-BT-PRODUCTION-MONITORING` | 本番環境の監視 | 基盤の起動から設定の監視の間隔（既定 60 秒）ごと（基盤の lifespan の asyncio の処理） | 「監視」の手順 1〜5（中継の記録の 90 日を過ぎた行の削除を含む） |

## 5. クラス設計

### 5-1. クラス一覧

| DS-ID | クラス | 責務 | 主要属性 | 主要メソッド |
|---|---|---|---|---|
| `DS-CL-SETTINGS` | Settings | `config/settings.yaml` と環境変数から設定を読んで、型の付いた値として持つ | 既存の属性（セットの一覧（グループを含む）、各種の上限、ポートの範囲、ホスト名、NAS の接続先、本番環境の上限の既定値と最大値、本番環境用のアドレスの範囲、本番環境の保存領域とイメージの名前、メールサーバーの設定）に、監視の間隔、通知のメールの送り直しの待ち時間、起動を待つ時間の単位を足す | 読み込み（グループの長さと 3 つの秒数の範囲の検証を含む）、セットの検索 |
| `DS-CL-PASSWORD-HASHER` | PasswordHasher | パスワードをハッシュにし、照合する | なし | ハッシュ化、照合 |
| `DS-CL-SESSION-MANAGER` | SessionManager | ログインのクッキーの値を作り、確かめる | 署名の鍵、有効時間 | 発行、検証 |
| `DS-CL-IDENTITY-SIGNER` | IdentitySigner | 署名付きの証明書を作り、公開鍵の一覧を返す | 秘密鍵、鍵の識別子 | 証明書の発行、公開鍵の一覧 |
| `DS-CL-DOMAIN-ERROR` | DomainError | 業務上のエラー（種類、文言、入力欄の名前、HTTP の状態）を表す | 種類、文言、入力欄の名前 | なし |
| `DS-CL-USER-SERVICE` | UserService | 利用者の登録、認証、無効化、有効化、パスワードの変更を行う | なし | 認証、登録、無効化、有効化、パスワードの再設定、パスワードの変更、最初の管理者の用意。一覧は本番環境を持つかを含む。無効化は、環境に続けて本番環境も停止を頼む |
| `DS-CL-CONNECTION-SETTINGS-SERVICE` | ConnectionSettingsService | 接続設定を検証して保存し、伏せ字にして返す | なし | 取得（Git の値は接続設定の Git の値の読み取りを通す）、保存（Git の部分の検証、本番環境があるあいだの Git の接続先とメールアドレスの削除を断る）、伏せ字化 |
| `DS-CL-ENVIRONMENT-SERVICE` | EnvironmentService | 環境の状態と排他を管理し、操作を受け付けて用意の実行に渡す | なし | 作成（セットの選び方の検査を呼び、環境に入れたセットの行を足し、選んだセットの名前の一覧を用意の実行に渡す）、一覧（セットの名前の並べ方と新しい版の確認を呼ぶ）、詳細（警告は NAS、入れ子の Docker、プロジェクトの登録の 3 つ）、停止、再開、作り直し、削除（環境に入れたセットも消す）、操作の開始と終了、起動時の整合、持ち主の確認 |
| `DS-CL-ENVIRONMENT-PROVISIONER` | EnvironmentProvisioner | 環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）と作業フォルダの中身（clone）と claudecodeui の初期設定を作り、消す | なし | 用意の実行（セットの取得と配置を SkillSetService に頼み、共通のスキルをスキルの置き方で置く）、作業フォルダの用意、リポジトリの clone、プロジェクトの登録、コンテナの指定の組み立て（自動モードの判定の環境変数を含む）、停止、片付け、削除の前の確認、画面の言語の書き込みと読み取り。会話は始めない |
| `DS-CL-SKILL-SET-SERVICE` | SkillSetService | セットの選び方を確かめ、選んだセットを取得して形と名前の重複を確かめてから環境の利用者のスキルの置き場所に置き、環境に入れたセットに新しい版があるかを答える | 最新の版の覚え書き（セットの名前ごと） | 一覧（グループを含む）、セットの選び方の検査、取得と検査と配置、新しい版の確認（環境ごと）、セットの名前の並べ方 |
| `DS-CL-PUBLISHED-APP-SERVICE` | PublishedAppService | 環境と本番環境の公開アプリの登録、取り下げ、開ける人の管理を行う | なし | 登録（環境か本番環境を受け取る。数の上限は環境と本番環境のそれぞれで数える）、取り下げ、範囲の切り替え、開ける人の追加と削除、公開用のポートの割り当て |
| `DS-CL-SHARE-SERVICE` | ShareService | SMB サーバーの利用者と共有を、基盤のデータに合わせて設定する | なし | 利用者のパスワードの設定、利用者の無効化と有効化、共有の追加（場所は作業フォルダの保存領域の `環境の番号/app`）と削除、権限の変更と反映、起動時の整合 |
| `DS-CL-APP-FOLDER` | AppFolder | 環境の作業フォルダと worktree のフォルダの場所を決め、環境の中で作業フォルダの `git` を環境の利用者として実行する | Docker の連携ライブラリ、基盤の設定 | 場所（環境の中と基盤から見た場所）、作業フォルダの git の実行、最上位の確かめ |
| `DS-CL-REMOTE-BRANCH-CHECKER` | RemoteBranchChecker | 作業フォルダのリポジトリが、接続設定の Git のホストにあるリモートの既定のブランチに push 済みかを、リモートの最新を取り込んで確かめる | AppFolder | push 済みの確かめ、リモートの最新の取り込みと既定のブランチの取り直し、既定のブランチの上のコミットの解決、既定のブランチの名前の読み取り |
| `DS-CL-NAS-MOUNT-SERVICE` | NasMountService | 環境と本番環境の NAS のマウントの依頼を検証して記録し、作り直しを頼む | なし | 一覧、追加、解除、検証。本番環境のときは本番環境の作り直しを頼む |
| `DS-CL-GATE-SERVICE` | GateService | 環境と本番環境の公開アプリと、環境の画面への通信を通してよいかを判定し、環境の画面に入るページを用意する | なし | 公開アプリの判定（本番環境を含む）、環境の画面の判定、環境の画面に入るページの用意（画面のトークンと「入った」クッキーの名前。移り先はいつも `/`。DB に書かない） |
| `DS-CL-SETTINGS-COMMAND-SERVICE` | SettingsCommandService | 環境の中のコマンドからの依頼を、合言葉から割り出した持ち主の立場で、画面の API と同じ業務の処理に渡す | 業務の処理の一式（環境、本番環境、持ち主の変更、中継の記録、公開アプリ、共有、NAS のマウント、利用者、接続設定、セット、環境の資源の用意と片付け） | 持ち主の割り出し、対象の環境と本番環境の選択、公開アプリと利用者の選択、管理者の確認、接続設定の一部の変更、各操作の受け付け |
| `DS-CL-DOCKER-CLIENT` | DockerClient | Docker の操作を 1 つずつ関数にする（連携ライブラリ） | Docker への接続 | 4-1 の Docker の操作（コンテナの上限の変更と、標準出力のファイルへの書き出しつきのコマンドの実行を含む） |
| `DS-CL-CLAUDECODEUI-CLIENT` | ClaudecodeuiClient | claudecodeui の API を 1 つずつ関数にする（連携ライブラリ） | 接続先の URL | 4-1 の claudecodeui の操作（認証の状態の取得、利用者の登録、ログイン、初回の案内の完了、利用者の設定の取得と書き換え、プロジェクトの作成） |
| `DS-CL-GIT-REPOSITORY-CLIENT` | GitRepositoryClient | git コマンドの呼び出しを 1 つずつ関数にする（連携ライブラリ） | なし | 4-1 のセットのリポジトリの操作 |
| `DS-CL-NAS-VOLUME-CLIENT` | NasVolumeClient | NAS のフォルダを Docker の保存領域として作り、消し、確かめる（連携ライブラリ） | NAS の接続先と部署共通アカウント、Docker への接続 | 4-1 の NAS の操作 |
| `DS-CL-PRODUCTION-SERVICE` | ProductionService | 本番環境の状態と排他を管理し、操作を受け付けて実行に渡す | 業務の処理の一式（本番環境の資源、リリース、push 済みの確かめ、本番の `.env`、接続の試し、通知） | 作成（push 済みの確かめのあと）、詳細（既定のブランチの名前を含む）、リリース（リモートの既定のブランチのコミットだけ）、前の版に戻す、再起動、停止、再開、削除、本番の `.env` の変更、上限の変更、起動を待つ時間の変更、操作の開始、起動の確認と操作の終わり、変更中の操作の実行、利用者の本番環境の停止、起動時の整合、持ち主の確認 |
| `DS-CL-PRODUCTION-PROVISIONER` | ProductionProvisioner | 本番環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）を作り、変え、消す | なし | 用意の実行、コンテナの指定の組み立て、停止、上限の変更、片付け |
| `DS-CL-RELEASE-MANAGER` | ReleaseManager | 環境の作業フォルダの Git から版を取り出して本番環境に置き、本番環境の中で docker compose を動かす | なし | リリースの前の確かめ、中身を置く、前の版のフォルダに戻す、compose の起動、再起動、サービスの一覧 |
| `DS-CL-PRODUCTION-DOTENV-SERVICE` | ProductionDotenvService | 本番の `.env` の項目を検証して保存し、写しを残して戻し、ファイルに書き出す | なし | 一覧（伏せ字）、検証、追加と変更、削除、写しの保存、写しへの戻し、ファイルの書き出し |
| `DS-CL-APP-PROBE` | AppProbe | 本番の公開アプリへ HTTP で接続を試す | 打ち切りの秒数 | 接続の試し（asyncio）、起動の確認（別スレッドから `asyncio.run` で呼ぶ） |
| `DS-CL-PRODUCTION-MONITOR` | ProductionMonitor | 1 分ごとに監視の対象を調べて監視の状態を変え、通知を頼み、古い中継の記録を消す | 最後に中継の記録を消した時刻 | 開始、停止、1 回分の判定 |
| `DS-CL-NOTIFICATION-SERVICE` | NotificationService | 通知のメールの中身を作り、送り直しを含めて送り、送れたかを本番環境の警告に反映する | イベントループ | 中身の組み立て、送信の依頼（スレッドからも呼べる）、送り直しつきの送信 |
| `DS-CL-RELAY-POLICY` | RelayPolicy | Docker Engine API の要求のメソッドとパスを、中継で許す操作の表で判定し、操作の種類の名前と exec のコマンドを決める | 中継で許す操作の表 | 判定、exec のコマンドの取り出し |
| `DS-CL-RELAY-SERVER` | RelayServer | 中継のポートで要求を受け、合言葉から本番環境を割り出し、判定と記録のあと入れ子の Docker へそのまま流す | 待ち受けのポート、ソケットの場所の付け方 | 開始、停止、接続の処理 |
| `DS-CL-RELAY-RECORD-STORE` | RelayRecordStore | 中継の記録を書き、本番環境ごとに一覧にし、90 日を過ぎたものを消す | なし | 記録、一覧、古い記録の削除 |
| `DS-CL-OWNER-TRANSFER-SERVICE` | OwnerTransferService | 環境の持ち主の変更を確かめ、持ち主と権限と共有を付け替え、新しい持ち主に知らせる | 業務の処理の一式（環境、共有、通知） | 持ち主の変更、`.env` の `APPLAB_` の行の削除 |
| `DS-CL-MAIL-CLIENT` | MailClient | SMTP でメールを 1 通送る（連携ライブラリ） | メールサーバーの設定 | 4-1 のメールの送信 |

データモデルの 12 のテーブルは、それぞれ 1 つのデータクラス（User、ConnectionSettings、Environment、EnvironmentSkillSet、PublishedApp、AppViewer、SharePermission、NasMount、ProductionEnvironment、ReleasedVersion、ProductionDotenvItem、RelayRecord）で表す。PublishedApp と NasMount は、環境か本番環境のどちらか一方への参照を持つ。

設計 ID を付けた主要な関数（状態遷移の関数は 3-3）:

| DS-ID | 関数 | 置くクラス | 内容 |
|---|---|---|---|
| `DS-FN-BEGIN-OPERATION` | 操作の開始 | EnvironmentService | 「実行中の操作が空なら書く」を 1 つの更新文で行い、できなければ「ほかの操作を実行中です」のエラーにする |
| `DS-FN-LOAD-OWNED-ENVIRONMENT` | 持ち主の確認 | EnvironmentService | 環境を読み、持ち主が呼び出した利用者でなければ「この環境を操作する権限がありません」のエラーにする |
| `DS-FN-REQUIRE-ADMIN` | 管理者の確認 | API の共通の部品 | 呼び出した利用者が管理者でなければ 403 にする |
| `DS-FN-REQUIRE-SAME-ORIGIN` | 送り元の確認 | API の共通の部品 | 状態を変える API の通信に `Origin` ヘッダーがあり、基盤の画面の URL と違えば 403 にする |
| `DS-FN-RECONCILE-ON-STARTUP` | 起動時の整合 | EnvironmentService | 4-2 の「起動時の整合」 |
| `DS-FN-STOP-ENVIRONMENTS-OF-USER` | 利用者の環境の停止 | EnvironmentService | 無効化された利用者の稼働中の環境を停止する |
| `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT` | 環境のコンテナの指定の組み立て | EnvironmentProvisioner | 4-2 の「環境の用意の実行」のコンテナの指定（作業フォルダと worktree のフォルダのマウント、`APPLAB_APP_DIR`、本番の調査の中継の URL、AI の接続方式が「接続先を指定」のときの `CLAUDE_CODE_AUTO_MODE_SERVER=0` と、モデル名があるときの既定のモデルを差し替える 3 つの環境変数を含む） |
| `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES` | 削除の前の確認 | EnvironmentProvisioner | 4-2 の「そのほかの処理」の削除の前の確認 |
| `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS` | セットの取得と検査と配置 | SkillSetService | 4-2 の「セットの取得と配置」。選んだセットの名前の一覧（設定ファイルの順）、利用者のホームのフォルダ、共通のスキルの名前の一覧を受け取り、すべて取得し、形の検査、名前の重複の検査のあと、スキルを置く。取り込んだコミットの識別子をセットの名前ごとに返す。どれかに当たったら、文言を持つ用意の失敗のエラーにする（何も置かない） |
| `DS-FN-VALIDATE-SKILL-SET-REPOSITORY` | セットのリポジトリの形の検査 | SkillSetService のモジュール（クラスなし） | 4-2 の「セットのリポジトリの形の検査」の 1〜4。取得したフォルダとセットの名前を受け取り、スキルの名前の一覧（並べた順）を返すか、最初に見つけた誤りの文言を返す |
| `DS-FN-FIND-DUPLICATE-SKILL-NAME` | スキルの名前の重複の検査 | SkillSetService のモジュール（クラスなし） | 4-2 の「スキルの名前の重複の検査」の 1〜2。セットの名前とスキルの名前の一覧の組（設定ファイルの順）と、共通のスキルの名前の一覧を受け取り、最初に見つけた重複の文言か「重複なし」を返す |
| `DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS` | スキルの置き方 | SkillSetService のモジュール（クラスなし） | 4-2 の「スキルの置き方」の 1〜5。セットのスキルの配置と、EnvironmentProvisioner の共通のスキルの配置の両方が使う |
| `DS-FN-VALIDATE-SKILL-SET-SELECTION` | セットの選び方の検査 | SkillSetService | 4-2 の「セットの選び方の検査」の 1〜5。設定ファイルの順に並べ直した選んだセットの名前の一覧を返すか、入力欄 `set_names` の入力の誤りのエラーにする |
| `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT` | 新しい版の確認 | SkillSetService | 4-2 の「セットの新しい版の確認」。環境に入れたセットの名前と版の一覧を受け取り、新しい版があるかの印を返す |
| `DS-FN-ALLOCATE-PUBLIC-PORT` | 公開用のポートの割り当て | PublishedAppService | 範囲の中で使われていない最も小さい番号を選ぶ。無ければ「公開用のポートに空きがありません」のエラーにする |
| `DS-FN-VALIDATE-NAS-MOUNT` | NAS のマウントの検証 | NasMountService | 4-1 の環境の中のコマンド専用の API（NAS のマウント）のバリデーション |
| `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION` | 公開アプリの判定 | GateService | 4-2 の「関門の判定」と、「そのほかの処理」の本番環境の公開アプリの送り先と状態の判定 |
| `DS-FN-DECIDE-ENVIRONMENT-ACCESS` | 環境の画面の判定 | GateService | 4-2 の「関門の判定」の環境の画面の場合 |
| `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP` | 環境の画面に入るページの用意 | GateService | 4-2 の「環境の画面に入る流れ」の入るためのページの用意。claudecodeui にログインして、画面のトークンと「入った」クッキーの名前を返す。移り先は返さない（入るためのページはいつも `/` へ移る）。DB に書かない |
| `DS-FN-ISSUE-IDENTITY-TOKEN` | 証明書の発行 | IdentitySigner | 4-2 の署名付きの証明書を作る |
| `DS-FN-ENSURE-INITIAL-ADMIN` | 最初の管理者の用意 | UserService | 利用者が 1 人も居なければ、設定のユーザー名とパスワードで管理者を作る |
| `DS-FN-MASK-SECRET` | 伏せ字化 | ConnectionSettingsService | キーとトークンを、末尾 4 文字だけ残して伏せ字にする |
| `DS-FN-READ-GIT-CONNECTION` | 接続設定の Git の値の読み取り | 接続設定の処理のモジュール（クラスなし） | 4-2 の「接続設定の Git の値の読み取り」。DB を読まない。ConnectionSettingsService、EnvironmentProvisioner、ProductionService、SettingsCommandService が使う |
| `DS-FN-VALIDATE-GIT-CONNECTION` | 接続設定の Git の部分の検証 | ConnectionSettingsService | 4-2 の「接続設定の Git の部分の検証」の 1〜7。入力の Git の部分と登録済みの行を受け取り、保存する値（種類、ホスト名、アクセストークン、名前、メールアドレス）を返すか、入力の誤りのエラーにする |
| `DS-FN-CHOOSE-UI-LANGUAGE` | ブラウザの言語から画面の言語を決める | 環境の画面の言語のモジュール（クラスなし） | 4-2 の「環境の画面の言語の決め方」の画面から作るとき |
| `DS-FN-WRITE-UI-LANGUAGE` | 画面の言語の書き込み | EnvironmentProvisioner | 4-2 の「画面の言語の書き込み」 |
| `DS-FN-READ-UI-LANGUAGE` | 環境の画面の言語の読み取り | EnvironmentProvisioner | 4-2 の「環境の画面の言語の決め方」のコマンドで作るとき |
| `DS-FN-RESOLVE-COMMAND-CALLER` | 持ち主の割り出し | SettingsCommandService | 4-2 の「持ち主の割り出し」 |
| `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | 対象の環境の選択 | SettingsCommandService | 4-2 の「対象の環境の選び方」。対象が呼び出した環境かどうかも返す |
| `DS-FN-REQUIRE-ADMIN-OWNER` | 管理者の確認（コマンド） | SettingsCommandService | 持ち主が管理者でなければ「この操作は管理者だけができます」のエラー（403）にする |
| `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN` | 接続設定の一部の変更 | SettingsCommandService | 4-2 の「環境の中のコマンドからの依頼」の「接続設定の一部の変更」（GitHub でホスト名があれば断り、アクセストークンは任意で、消す指定を渡す） |
| `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER` | 秘密の読み取り | 環境の中のコマンドの秘密の読み取りのモジュール（クラスなし） | 4-2 の「秘密の読み取り」の必須の秘密の読み取り（手順 1 で本体の作業ツリーの最上位を求める）。本体の作業ツリーの最上位を求める処理と、`.gitignore` の確かめと、`.env` の形式の読み方は、任意の秘密の読み取りと共通の内部の処理にする |
| `DS-FN-READ-OPTIONAL-DOTENV-SECRET` | 任意の秘密の読み取り | 環境の中のコマンドの秘密の読み取りのモジュール（クラスなし） | 4-2 の「秘密の読み取り」の任意の秘密の読み取りの 1〜4。変数の名前を受け取り、値か「無い」を返す。`.env` が Git の管理から外れていなければ、必須の秘密の読み取りと同じ例外で断る |
| `DS-FN-RUN-GIT-IN-APP-FOLDER` | 作業フォルダの git の実行 | AppFolder | 4-2 の「作業フォルダの git の実行」の実行 |
| `DS-FN-REQUIRE-APP-FOLDER-REPOSITORY` | 最上位の確かめ | AppFolder | 4-2 の「作業フォルダの git の実行」の最上位の確かめ |
| `DS-FN-CHECK-PUSHED-TO-DEFAULT-BRANCH` | push 済みの確かめ | RemoteBranchChecker | 環境の番号、環境の名前、Git のホスト名とアクセストークン、(8) を確かめるかを受け取り、最上位の確かめ（(3)）、リモートの最新の取り込みと既定のブランチの取り直し（(4)〜(7)）、求められたときだけ (8) を行い、既定のブランチの名前を返す |
| `DS-FN-FETCH-REMOTE-DEFAULT-BRANCH` | リモートの最新の取り込みと既定のブランチの取り直し | RemoteBranchChecker | 4-2 の同じ名前の節の (4)〜(7) |
| `DS-FN-RESOLVE-COMMIT-ON-DEFAULT-BRANCH` | 既定のブランチの上のコミットの解決 | RemoteBranchChecker | 4-2 の「リリースの前の確かめ」の手順 4〜5。40 文字のコミットを返す |
| `DS-FN-READ-DEFAULT-BRANCH-NAME` | 既定のブランチの名前の読み取り | RemoteBranchChecker | 4-2 の「既定のブランチの名前の表示」 |
| `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH` | リリースの前の確かめ | ReleaseManager | 解決済みの 40 文字のコミットを受け取り、4-2 の「リリースの前の確かめ」の手順 7〜10 を行う。足りない項目の名前と、コミットしていない変更の印を返す |
| `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER` | 中身を置く | ReleaseManager | 4-2 の「リリースの実行」の 2〜4（作業フォルダ `/workspace/<環境の名前>` で `git archive`） |
| `DS-FN-RUN-COMPOSE-IN-PRODUCTION` | 本番環境の中の docker compose | ReleaseManager | 4-2 の `up -d --build --remove-orphans`、`up -d`、`restart`、`config --services` を、本番環境のコンテナの中でのコマンドの実行で行い、終了コードと出力を返す |
| `DS-FN-VALIDATE-DOTENV-ITEM` | 本番の `.env` の項目の検証 | ProductionDotenvService | 4-1 のインターフェース仕様の名前と値の規則 |
| `DS-FN-SNAPSHOT-PRODUCTION-DOTENV` | 写しの保存と戻し | ProductionDotenvService | 変える前の項目を `previous_dotenv` に保存し、自動で前に戻すときに項目を写しの内容に置き換える |
| `DS-FN-WRITE-PRODUCTION-DOTENV-FILE` | ファイルの書き出し | ProductionDotenvService | 3-1 の「本番環境に置く `.env` のファイル」の形式で書く |
| `DS-FN-PROBE-APP` | 接続の試し | AppProbe | 4-2 の「監視」の接続の試し方 |
| `DS-FN-WAIT-FOR-STARTUP` | 起動の確認 | AppProbe | 4-2 の「起動の確認と操作の終わり」の 2 |
| `DS-FN-BUILD-PRODUCTION-CONTAINER-SPEC` | 本番環境のコンテナの指定の組み立て | ProductionProvisioner | 4-2 の「本番環境の用意の実行」のコンテナの指定 |
| `DS-FN-PREPARE-NAS-MOUNT-SPECS` | NAS のマウントの指定の用意 | NAS のマウントの指定のモジュール（クラスなし） | 4-2 の「NAS のマウントの指定の用意」 |
| `DS-FN-CLASSIFY-RELAY-REQUEST` | 中継の要求の判定 | RelayPolicy | 4-2 の「本番の調査の中継」の手順 4、許す操作の表、断った操作の種類の名前 |
| `DS-FN-EXTRACT-EXEC-COMMAND` | exec のコマンドの取り出し | RelayPolicy | 4-2 の「本番の調査の中継」の手順 6 |
| `DS-FN-HANDLE-RELAY-CONNECTION` | 中継の接続の処理 | RelayServer | 4-2 の「本番の調査の中継」の手順 1〜3 と 5、7〜10 |
| `DS-FN-RECORD-RELAY-OPERATION` | 中継の記録 | RelayRecordStore | 日時、操作の種類、コマンド、断ったかを 1 件書く |
| `DS-FN-PURGE-OLD-RELAY-RECORDS` | 古い中継の記録の削除 | RelayRecordStore | 日時が 90 日より前の行を消す |
| `DS-FN-BUILD-NOTIFICATION-MESSAGE` | 通知のメールの中身の組み立て | NotificationService | 4-1 の通知のメールの形式 |
| `DS-FN-SEND-NOTIFICATION-WITH-RETRY` | 送り直しつきの送信 | NotificationService | 4-2 の「通知のメール」 |
| `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK` | 持ち主の変更 | OwnerTransferService | 4-2 の「持ち主の変更」（新しい持ち主の Git の接続先とメールアドレスの確かめを含む） |
| `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV` | `.env` の `APPLAB_` の行の削除 | OwnerTransferService | 4-2 の「持ち主の変更」の `.env` の行を消す（`環境の番号/app/.env`） |
| `DS-FN-REQUIRE-NO-PRODUCTION` | 本番環境が無いことの確認 | EnvironmentService | 環境の削除の受け付けの最初に、本番環境があれば「先に本番環境を削除してください」のエラーにする |
| `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS` | Git の接続先と通知の宛先の確認 | ConnectionSettingsService | 保存の前に、本人の環境に本番環境があり、メールアドレスが空になる（Git の種類を空にする保存を含む）なら「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」のエラーにする。Git のホストの変更と、アクセストークンだけを消す保存は通す（アクセストークンは見ない） |
| `DS-FN-RECONCILE-PRODUCTIONS-ON-STARTUP` | 本番環境の起動時の整合 | ProductionService | 4-2 の「起動時の整合」 |
| `DS-FN-RESOLVE-TARGET-PRODUCTION` | 対象の本番環境の選択 | SettingsCommandService | 対象の環境を選んだあと、その本番環境を返す。無ければ「本番環境はありません」（404） |
| `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP` | 旧い形の DB の確かめ | DB への接続のモジュール（クラスなし） | 9-1 の初期化の旧い形の確かめ。DB のファイルに `environments` テーブルがあり、`set_name` の列を持つ（この変更より前の形）なら、作り直しを案内する例外にする（基盤は起動しない）。DB を書き換えない |
| `DS-FN-START-BACKGROUND-TASKS` | 中継と監視の開始と停止 | 基盤の入口のモジュール（クラスなし） | lifespan で、初期化のあと通知のイベントループを覚え、中継のサーバーと監視の処理を始める。止まるときは逆の順に止める |
| `DS-FN-VALIDATE-REPOSITORY-URL` | リポジトリの URL の検査 | 作業フォルダのリポジトリのリモートのモジュール（クラスなし） | 4-2 の「リポジトリの URL の検査」。前後の空白を取り除いた URL（空なら空）を返し、違反なら入力欄 `repository_url` の入力の誤りのエラーにする |
| `DS-FN-MATCH-GIT-HOST` | ホストの比べ方 | 作業フォルダのリポジトリのリモートのモジュール（クラスなし） | 4-2 の「ホストの比べ方」。リポジトリの URL と接続設定の Git のホスト名を受け取り、同じかを返す |
| `DS-FN-BUILD-GIT-TOKEN-ENVIRONMENT` | アクセストークンを渡す環境変数 | 作業フォルダのリポジトリのリモートのモジュール（クラスなし） | URL と接続設定（Git のホスト名とアクセストークン。呼ぶ側が接続設定の Git の値の読み取りで決めた値）を受け取り、URL が `http://` か `https://` で、アクセストークンがあり、ホストが同じなら、4-2 の「リポジトリの clone」の手順 1 の環境変数を返す。そうでなければ（トークンが空のときを含む）空。`GIT_TERMINAL_PROMPT`、`GIT_ALLOW_PROTOCOL`、`GIT_SSH_COMMAND` も一緒に返す |
| `DS-FN-DESCRIBE-CLONE-FAILURE` | clone の失敗の理由 | 作業フォルダのリポジトリのリモートのモジュール（クラスなし） | 4-2 の「clone の失敗の理由」。終了コードと出力を受け取り、理由の文言を返す |
| `DS-FN-PREPARE-APP-FOLDERS` | 作業フォルダの用意 | EnvironmentProvisioner | 4-2 の「作業フォルダの用意」 |
| `DS-FN-CLONE-REPOSITORY-INTO-APP-FOLDER` | リポジトリの clone | EnvironmentProvisioner | 4-2 の「リポジトリの clone」の手順 1〜4。失敗したら、理由を持つ用意の失敗のエラーにする |
| `DS-FN-REGISTER-APP-FOLDER-PROJECT` | プロジェクトの登録 | EnvironmentProvisioner | 4-2 の「プロジェクトの登録」。登録できたかを返す |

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
    class ProductionService
    class ProductionProvisioner
    class ReleaseManager
    class ProductionDotenvService
    class AppProbe
    class ProductionMonitor
    class NotificationService
    class RelayServer
    class RelayPolicy
    class RelayRecordStore
    class OwnerTransferService
    class MailClient
    class AppFolder
    class RemoteBranchChecker
    SettingsCommandService --> EnvironmentService
    SettingsCommandService --> ProductionService
    SettingsCommandService --> OwnerTransferService
    SettingsCommandService --> RelayRecordStore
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
    EnvironmentProvisioner --> AppFolder
    SkillSetService --> GitRepositoryClient
    ShareService --> DockerClient
    NasMountService --> EnvironmentService
    UserService --> PasswordHasher
    UserService --> ShareService
    UserService --> EnvironmentService
    GateService --> SessionManager
    GateService --> IdentitySigner
    GateService --> ClaudecodeuiClient
    ProductionService --> ProductionProvisioner
    ProductionService --> ReleaseManager
    ProductionService --> RemoteBranchChecker
    ProductionService --> ProductionDotenvService
    ProductionService --> AppProbe
    ProductionService --> NotificationService
    ProductionService --> RelayRecordStore
    ProductionProvisioner --> DockerClient
    ProductionProvisioner --> NasVolumeClient
    ReleaseManager --> DockerClient
    ReleaseManager --> AppFolder
    RemoteBranchChecker --> AppFolder
    AppFolder --> DockerClient
    ProductionMonitor --> AppProbe
    ProductionMonitor --> NotificationService
    ProductionMonitor --> RelayRecordStore
    NotificationService --> MailClient
    RelayServer --> RelayPolicy
    RelayServer --> RelayRecordStore
    OwnerTransferService --> EnvironmentService
    OwnerTransferService --> ShareService
    OwnerTransferService --> NotificationService
    UserService --> ProductionService
    NasMountService --> ProductionService
```

API の入口（ルーター）は、業務の処理のクラスだけを呼ぶ。業務の処理のクラスは、連携ライブラリのクラスだけを通して外部を呼ぶ。接続設定の Git の値の読み取りは、接続設定の処理のモジュールにある、外部を呼ばず DB も読まない関数で、EnvironmentProvisioner、ProductionService、SettingsCommandService、ConnectionSettingsService が使う（クラスの依存は増えない）。GateService は ClaudecodeuiClient を使い、claudecodeui にログインして画面のトークンを得る。EnvironmentProvisioner は、SkillSetService のモジュールのスキルの置き方の関数を、共通のスキルの配置にも使う（業務の処理どうしの import で、依存の規則に当たらない）。連携ライブラリは業務の処理を呼ばない。環境の中のコマンド専用の API の入口は、SettingsCommandService で持ち主と対象を割り出してから、各業務の処理を呼ぶ。RelayServer は、Docker の生の接続の連携ライブラリの関数を呼んで入れ子の Docker に接続する。AppProbe は、基盤の中の通信なので連携ライブラリを使わず、Python の標準ライブラリ asyncio の TCP の接続で接続を試す。AppFolder は Docker の連携ライブラリだけを呼ぶ。作業フォルダのリポジトリのリモートのモジュール（URL の検査、ホストの比べ方、トークンの渡し方、clone の失敗の理由）は、外部を呼ばない純粋な関数だけを持ち、EnvironmentService、EnvironmentProvisioner、RemoteBranchChecker が使う。ShareService は、作業フォルダの保存領域の中のフォルダの名前（`app`）を AppFolder のモジュールの定数から読む。

### 5-3. システム内メッセージ

システム内のメッセージ（イベント）は無い。時間のかかる処理（環境の用意（リポジトリの clone を含む）、停止、削除）は、画面の API と環境の中のコマンド専用の API のどちらでも、受け付けたあと、基盤のプロセスの中の別スレッドで実行する。画面は環境の一覧を取り直して結果を知る。時間のかかる本番環境の操作も同じく別スレッドで実行する。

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

監視、中継、通知のメールの送信は、基盤のイベントループの上の asyncio の処理で動き、DB の読み書きと SMTP の送信は `asyncio.to_thread` で別のスレッドに渡す。

```mermaid
sequenceDiagram
    participant L as lifespan
    participant M as ProductionMonitor
    participant R as RelayServer
    participant N as NotificationService
    participant W as 操作の別スレッド
    L->>N: イベントループを覚える
    L->>R: 中継のサーバーを始める
    L->>M: 監視の処理を始める
    M->>M: 監視の間隔ごとに 1 回分の判定
    M->>N: 止まりましたか戻りましたを送る
    W->>N: 起動しなかったなどを送る run_coroutine_threadsafe
    N->>N: to_thread で送り 失敗なら 60 秒待って送り直す
```

## 6. エラーハンドリングとセキュリティ設計

### 6-1. エラーハンドリング

| 想定エラー | 利用者への見え方 | ログ | 処理 |
|---|---|---|---|
| 入力の誤り、業務ルールの違反 | 入力欄の下、または画面の上に理由（4-1 の文言） | 出さない | 中止。データは変えない |
| ログインしていない、有効時間（12 時間）が過ぎた | ログイン画面へ移る | 出さない | 中止 |
| 権限が無い | 「この環境を操作する権限がありません」「このアプリを開く権限がありません」 | 動作ログ | 中止 |
| 操作の重なり | 「ほかの操作を実行中です」 | 出さない | 中止 |
| 選んだセットのどれかを取得できない（環境の作成） | 環境の状態がエラーになり、一覧と詳細画面と `applab env show` に「セットを取得できませんでした: <セットの名前>」 | エラーログ（環境の番号、セットの名前、git の最後の行。アクセストークンは出さない） | 用意を中止。残りのセットは取得しない。環境に何も置かない。環境は削除できる |
| セットのリポジトリの形の誤り（環境の作成） | 環境の状態がエラーになり、一覧と詳細画面と `applab env show` に 4-2 の「セットのリポジトリの形の検査」の文言 | 動作ログ（環境の番号と文言） | 用意を中止。環境に何も置かない。環境は削除できる |
| スキルの名前の重複（環境の作成） | 環境の状態がエラーになり、一覧と詳細画面と `applab env show` に 4-2 の「スキルの名前の重複の検査」の文言 | 動作ログ（環境の番号と文言） | 用意を中止。環境に何も置かない。環境は削除できる |
| 設定ファイルに無いセットの名前、同じグループのセット（環境の作成の受け付け） | 入力欄の下（画面はセットのチェック欄の下、コマンドは標準エラー出力）に 4-2 の「セットの選び方の検査」の文言 | 出さない | 中止。環境を作らない |
| コンテナを起動できない、claudecodeui が時間内に起動しない | 環境の状態がエラーになり、一覧に「環境を起動できませんでした」 | エラーログ | 用意を中止。環境は削除できる |
| NAS に接続できない（環境の起動） | 環境の詳細画面に「NAS に接続できませんでした」 | エラーログ | 続行。マウント先は書き込みできない空のフォルダ |
| 入れ子の Docker を起動できない | 環境の詳細画面に「Docker を起動できませんでした」 | エラーログ | 続行。環境は稼働中 |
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
| 本番環境の作成に失敗した（ネットワーク、コンテナの起動） | 本番環境の状態がエラーになり、「本番環境を作れませんでした」 | エラーログ | 用意を中止。本番環境は削除できる |
| 本番環境の入れ子の Docker を起動できない | 本番環境の詳細画面と `applab prod show` に「Docker を起動できませんでした」 | エラーログ | 続行。本番環境は稼働中。監視の対象なら、監視が止まったと知らせる |
| NAS に接続できない（本番環境の起動） | 本番環境の詳細画面と `applab prod show` に「NAS に接続できませんでした」 | エラーログ | 続行。マウント先は書き込みできない空のフォルダ |
| リリースの中身の取り出し、展開、docker compose の起動が失敗した | 起動しなかったときと同じ（自動で前の版に戻す、または起動しませんでした） | エラーログ（コマンドの終了コードと標準エラー出力） | 起動しなかったものとして続ける |
| 起動の確認に通らない | 最後の結果と、通知のメール | 動作ログ | 4-2 の「起動の確認と操作の終わり」 |
| 本番環境の削除の途中の失敗 | 本番環境の状態がエラーになり、「本番環境を削除できませんでした」 | エラーログ | 中止。もう一度削除できる |
| 通知のメールを送れない | 本番環境の詳細画面と `applab prod show` に「通知のメールを送れませんでした」 | エラーログ（本番環境、件名、メールサーバーの応答か例外の内容。パスワードは出さない） | 送り直しの待ち時間（既定 60 秒）ごとに 3 回まで送り直す。それでも送れなければ警告を立てる |
| 中継の要求が許されない、合言葉が違う、本番環境が無いか停止中 | `docker` のコマンドの「Error response from daemon:」に続く文言（4-1 のインターフェース仕様） | 許されない操作は出さない（中継の記録に残る）。合言葉が違うときは動作ログ | 中止。入れ子の Docker には送らない |
| 中継が入れ子の Docker に届かない | 「Docker を起動できませんでした」 | エラーログ | 中止 |
| 中継の記録を書けない | 「エラーが発生しました」（500） | エラーログ | 中止。入れ子の Docker には送らない |
| 監視の処理の中の想定していないエラー | 何も表示しない | エラーログ（例外の内容） | その回を捨てて、次の回に続ける |
| 持ち主の変更の途中で SMB サーバーの操作が失敗した | 画面の上に「SMB 共有の設定に失敗しました」 | エラーログ | 中止。DB の変更は取り消す（共有は元の名前で足し直す） |
| 旧い形の DB のまま基盤を起動した | 基盤が起動しない | エラーログ「DB の形が旧い形です。README の『セットを組み合わせる変更のための作り直し』の手順で基盤のデータを消してから起動してください」 | 起動を中止する。DB のファイルは書き換えない |
| リポジトリの URL の誤り | 入力欄の下（コマンドは標準エラー出力）に 4-2 の「リポジトリの URL の検査」の文言 | 出さない | 中止。環境を作らない |
| リポジトリを clone できない（認証の失敗、リポジトリが無い、10 分を超えた、そのほか） | 環境の状態がエラーになり、一覧と詳細画面と `applab env show` に「リポジトリを clone できませんでした: 理由」 | エラーログ（環境の番号、終了コード、理由の文言。URL は出すがアクセストークンは出さない） | 用意を中止。途中まで clone したものを消す。環境は削除できる |
| claudecodeui にプロジェクトを登録できない | 環境の詳細画面と `applab env show` に「claudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/<環境の名前> を開いてください」 | エラーログ（例外の種類） | 続行。環境は稼働中 |
| 本番環境の作成かリリースで、push 済みでない、`origin` が無いか違うホスト、リモートに接続できない、既定のブランチが分からない、コミットが既定のブランチに無い | 4-2 の文言（画面は理由の欄、コマンドは標準エラー出力） | リモートに接続できないときだけ動作ログ（環境の番号と `git` の最後の行） | 中止。本番環境を作らない、リリースしない |

### 6-2. 認証

- 方式: 基盤専用のユーザー名とパスワード。SSO は使わない。
- パスワードは argon2 のハッシュで保存する。
- ログインに成功したら、利用者の番号と有効期限（12 時間後）を入れて署名した値を、クッキー `applab_session` で返す。クッキーには、スクリプトから読めない指定（HttpOnly）、別のサイトからの通信に付けない指定（SameSite=Lax）、本番では HTTPS だけで送る指定（Secure）を付ける。
- 通信のたびに、署名と有効期限を確かめ、利用者が有効かどうかを DB で確かめる。無効化された利用者は、その時点から通らない。
- SMB 共有は、SMB サーバーが同じユーザー名とパスワードで確かめる（基盤が、登録と変更のたびに SMB サーバーへ設定する）。
- claudecodeui のログインは、基盤が画面のトークンを取得して持ち主のブラウザーに入れる。入るためのページはトークンを入れてから claudecodeui の先頭へ移るので、claudecodeui のログイン画面は出ない。
- 環境の中の `applab` コマンドは、環境ごとの合言葉で確かめる。合言葉の環境の持ち主が有効な利用者であることも、依頼のたびに DB で確かめる（無効化された利用者の環境は停止されるが、停止までの間の依頼を断るため）。
- 本番の調査の中継は、環境の中の `applab` と同じ環境ごとの合言葉で確かめる。合言葉は、環境の起動スクリプトが Docker の CLI の設定（`~/.docker/config.json` の `HttpHeaders`）に書き、Docker の CLI がすべての要求に付ける。中継は、合言葉の環境の持ち主が有効な利用者であることも、要求のたびに DB で確かめる。
- 本番環境のコンテナには、合言葉、接続設定、メールサーバーの接続情報を渡さない。本番環境の中から基盤の操作を頼む手段は無い。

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
| 本番環境の作成、詳細、すべての操作（リリース、前の版に戻す、再起動、停止、再開、削除、本番の `.env`、上限、起動を待つ時間、公開アプリ、開ける人、NAS のマウント、中継の記録） | 自分の環境の本番環境だけ | ○ | × |
| 本番の調査の中継 | 自分の環境の中から、その本番環境だけ | 自分の環境の中から、その本番環境だけ | × |
| 環境の持ち主の変更（どの利用者の環境でも） | ○ | × | × |
| 本番の公開アプリを開く | 開ける人に入っていれば ○ | ○ | 開ける人に入っていれば ○ |

管理者も、ほかの利用者の環境と本番環境は画面から操作できない。持ち主の変更は、管理者が他人の環境に対してできる唯一の操作である。使われなくなった環境の片付けは、サーバーを管理する人が管理用のコマンドで行う。

環境の中のコマンドからの操作は、その環境の持ち主の権限で行う（上の表の、持ち主の列と同じ）。利用者の管理と持ち主の変更は、持ち主が管理者のときだけできる。対象にできる環境は持ち主の環境だけで、ほかの利用者の環境は名前で指定しても「その環境はありません」になる。

### 6-4. 監査ログ

監査ログは無い（要件に無い）。環境の中のコマンドからの操作を区別するログも設けない。中継の記録は、持ち主が本番の調査で行われた操作を確かめるための業務のデータとして DB に持ち（3-1）、改ざん防止の仕組みは設けない。

### 6-5. その他のセキュリティ対策

| 対策 | 内容 |
|---|---|
| 公開アプリと環境へ基盤のクッキーを渡さない | Caddy は、公開アプリと環境へ中継する前に、通信のクッキーから `applab_session` を取り除く。クッキーはポートが違っても同じサーバーなら送られるので、取り除かないと、公開アプリの作者が開いた人のログインを使えてしまう |
| ほかのポートの画面からの操作を断る | 状態を変える基盤の API と、環境の画面への通信は、`Origin` ヘッダーが自分の URL と違えば断る。公開アプリの画面に仕込まれたスクリプトが、開いた人のログインで基盤や環境を操作するのを防ぐ |
| 偽のヘッダーを通さない | Caddy は、基盤が返した送り先と署名付きの証明書のヘッダーで、利用者が付けた同じ名前のヘッダーを置き換える（実機で確認済み）。送り先のヘッダーは公開アプリへ渡さない |
| 環境と本番環境の隔離 | 環境ごと、本番環境ごとの専用のネットワーク（2-4）。環境と本番環境にサーバーの Docker のソケットを渡さない。環境と本番環境のポートをサーバーに公開しない。本番環境の入れ子の Docker は TCP で待ち受けず、中継用の unix ソケットは基盤だけがマウントする保存領域に置く。環境から本番環境へは、中継が許した操作だけが届く。特権を与えることと、特権を使えば中からサーバー本体に手が届くことは、依頼者が了承している |
| claudecodeui のログインを残す | claudecodeui 自身のトークンの確認は切らず、基盤がトークンを取得して持ち主のブラウザーに入れる。関門を通った通信でも、トークンが無ければ claudecodeui が断る |
| 秘密の扱い | AI のキーと Git のアクセストークンは、API の応答では末尾 4 文字だけにする。NAS の部署共通アカウントは、Docker の保存領域の設定にだけ入り、環境の環境変数にもファイルにも入れない。接続先と認証情報は `.env` にだけ書く |
| git コマンドへの入力 | 4-1 の git コマンドの呼び出しの決まり |
| 社内ネットワークに限る | サーバーがポートを公開するアドレスを、設定（`BIND_ADDRESS`）で社内ネットワーク側のアドレスに限る |
| 本番の HTTPS | 証明書と秘密鍵のファイルを設定すると、Caddy がすべてのポートを HTTPS で待ち受ける（第 9 章） |
| 秘密を引数で受け取らない | `applab` は秘密を `.env` から読み、依頼の本文で基盤に送る。環境の中のほかのプロセスから見える引数に秘密を出さない。出力には、パスワードを出さず、キーとアクセストークンは伏せ字と末尾 4 文字だけを出す |
| `.env` を Git に載せない | `applab` は、`.env` が Git の管理から外れていることを確かめてから読む |
| `.env` を SMB 共有で見せない | SMB サーバーの全体の設定で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（第 9 章）。共有の権限を与えた人が、`.env` に書いた持ち主のパスワードとキーを読めないようにするため |
| 環境の中のコマンド専用の API をブラウザから届かせない | Caddy が基盤の画面用のポートで `/internal` に 404 を返す。合言葉は環境のコンテナの環境変数にだけあり、環境の中のプロセスは持ち主の立場で基盤を操作できる（依頼者が「基盤で依頼者ができる全ての操作を AI にさせる」と決めている） |
| 中継の要求の確かめ | 中継は、パスの API の版を取り除いてから、許す操作の表と完全に一致するものだけを通す。名前に使える文字を限り、`..` を含むパスを断る。合言葉のヘッダーは入れ子の Docker に渡さない。記録を書けなければ通さない |
| リリースの中身の展開 | tar は Python の `tarfile` の `data` の扱いで展開し、絶対パス、`..`、装置のファイル、展開先の外を指すリンクを断る |
| `git` のコマンドへの入力（リリース） | コミットは 4-1 の形式に限り、`--end-of-options` の後ろに渡す。リリースできるのは、`git merge-base --is-ancestor` でリモートの既定のブランチに含まれると確かめたコミットだけ。`git` は環境のコンテナの中で、環境の利用者として、作業フォルダで実行する |
| 本番の秘密の扱い | 本番の秘密は、画面とコマンドでは末尾 4 文字だけを出す。値は DB と本番環境の保存領域の `.env` だけに置き、ログに出さない。`applab prod env secret` は値を作業フォルダの `.env` から読み、引数に出さない |
| メールサーバーの接続情報 | `SMTP_HOST` などは基盤のサーバーの `.env` だけに書き、基盤のコンテナにだけ渡す。環境と本番環境には渡さない。STARTTLS の証明書は既定で確かめる |
| 持ち主の変更での秘密の片付け | 作業フォルダの直下の `.env`（保存領域の `環境の番号/app/.env`）の `APPLAB_` で始まる行を基盤が消す |
| 中継のポートをブラウザから届かせない | 中継のポート 2375 はサーバーに公開せず、Caddy も中継しない |
| `/workspace` の直下に書き込ませない | 環境のイメージの `/workspace` を root の持ち物、権限 0755 にし、作業フォルダと worktree のフォルダだけを環境の利用者の持ち物のフォルダとしてマウントする。claudecodeui の画面からの clone と新しいプロジェクトの作成は、`/workspace` に書き込めないので失敗する（利用者が特権を使えば外せることは、既存の決め事のとおり依頼者が了承している） |
| clone と取り込みの `git` への入力 | リポジトリの URL は 4-2 の検査に通ったものだけを、引数の区切り（`--`）の後ろに渡す。許すプロトコルを HTTP、HTTPS、SSH に限る（`GIT_ALLOW_PROTOCOL`）。認証を端末で尋ねさせない（`GIT_TERMINAL_PROMPT=0`、SSH は `BatchMode=yes`）。`git` は環境のコンテナの中で、環境の利用者として実行する（作業フォルダのリポジトリの設定やフックが基盤の中で動かないようにするため） |
| アクセストークンの渡し方 | 基盤が実行する `git` には、アクセストークンを URL にも引数にも書かず、HTTP のヘッダーとして、その 1 回の `git` の実行の環境変数（`GIT_CONFIG_*`）にだけ入れる。渡すのは、URL が `http://` か `https://` で、ホストが接続設定の Git のホスト（種類が GitHub なら `github.com`）と同じで、トークンが登録されているときだけ（ほかのホストにトークンを送らないため）。トークンが無ければ何も渡さない。URL に利用者名やパスワードが入っていれば、作成を断る。ログにはトークンとヘッダーを出さない |
| 環境の中の `git` の認証の範囲 | 環境の起動スクリプトが `git` の認証に書くのは、接続設定のホストの `https://` と `http://` の 2 行だけで、ほかのホストには書かない。`http://` の行は、利用者や AI がそのホストへ暗号化していない HTTP で接続したときに、トークンを暗号化せずに送る。社内の GitLab が HTTP だけで動いている場合に使えるようにするための依頼者の判断で、トークンを送る相手は接続設定のホストに限る。トークンが無ければ、`git` の認証のファイル、`credential.helper` の設定、`gh` と `glab` のログインの設定を残さない（前の起動で書いたものも消す） |
| セットの中身の扱い | 基盤はセットのリポジトリの中身を実行しない。読むのは直下の名前と `skills/` の直下の名前と `SKILL.md` の有無だけで、`SKILL.md` の中身も読まない。スキルのフォルダの複製では、シンボリックリンクをリンクのまま複製し、リンク先を読まない（基盤のコンテナの中のファイルを環境に写さないため）。`skills/<スキル名>` そのものがシンボリックリンクなら、形の誤りとして断る。置き先は環境の状態の保存領域の、その環境の利用者のホームの `.agents/skills/` と `.claude/skills/` の下だけで、スキルの名前は `skills/` の直下のフォルダの名前（`/` を含まない）なので、置き先の外には書かない |
| 自動モードの判定の環境変数 | `CLAUDE_CODE_AUTO_MODE_SERVER=0` は、AI の接続方式が「接続先を指定」の環境にだけ付ける。判定の要求も持ち主が指定した AI の接続先に送られ、ほかの接続先には送られない（2026-12-02 のモックでの実測。判定の分の利用料が増えることは README に書く） |
| `.env` の Markdown のリンク | 共通のスキルは、AI に `.env` を `.gitignore` に入れたままにさせ、リンクを出す前に `.gitignore` に `.env` があることを確かめさせる（無ければ足させる）。claudecodeui のファイルの一覧に `.env` を出す仕組みは作らない（claudecodeui に手を加えない） |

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
├── production/
│   └── scripts/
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
│   ├── mail/
│   │   ├── docs/
│   │   ├── src/
│   │   └── mock/
│   ├── nas/
│   │   ├── docs/
│   │   └── src/
│   └── skill-set-repository/
│       ├── docs/
│       ├── src/
│       └── local/
├── tests/
├── e2e/
│   ├── apps/
│   ├── git-server/
│   ├── mocks/
│   └── run_mock_parallel.py
└── docs/
```

Python のパッケージの印のファイル（`__init__.py`）は置かない（中身が無く、対応表に載せるものが無いため）。

`e2e/git-server/` は、E2E のアプリのリポジトリを置く Git サーバーのイメージの定義（対応表の対象外）。

### 7-2. ファイル一覧

| DS-ID | ファイル | 役割 | 含まれるクラス | 実現する設計 ID |
|---|---|---|---|---|
| `DS-MD-MAIN` | `src/applab/main.py` | 基盤の入口。API と画面の配信を組み立て（業務の処理の一式に本番環境、持ち主の変更、通知、中継、監視の処理を含む。差し替えの指定が無ければ、監視の間隔と通知のメールの送り直しの待ち時間を設定から渡す）、起動時の初期化と整合を呼び、lifespan で中継と監視を始める | なし | `DS-FN-START-BACKGROUND-TASKS` |
| `DS-MD-CONFIG` | `src/applab/config.py` | 設定の読み込み（セットの定義のグループと、3 つの秒数の項目を含む） | Settings、SkillSetEntry | `DS-CL-SETTINGS`, `DS-SC-SETTINGS-FILE-WITH-INTERVALS`, `DS-SC-SKILL-SET-ENTRY-WITH-GROUP` |
| `DS-MD-DATABASE` | `src/applab/database.py` | DB への接続、テーブルの作成、旧い形の DB の確かめ（旧い形なら起動しない） | なし | `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP` |
| `DS-MD-MODELS` | `src/applab/models.py` | データクラス | User、ConnectionSettings、Environment、EnvironmentSkillSet、ProductionEnvironment、ReleasedVersion、ProductionDotenvItem、RelayRecord、PublishedApp、AppViewer、SharePermission、NasMount | `DS-SC-USERS-TABLE`, `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN`, `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS`, `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE`, `DS-SC-PRODUCTION-ENVIRONMENTS-TABLE`, `DS-SC-RELEASED-VERSIONS-TABLE`, `DS-SC-PRODUCTION-DOTENV-ITEMS-TABLE`, `DS-SC-RELAY-RECORDS-TABLE`, `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION`, `DS-SC-APP-VIEWERS-TABLE`, `DS-SC-SHARE-PERMISSIONS-TABLE`, `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION` |
| `DS-MD-SECURITY` | `src/applab/security.py` | パスワード、ログインのクッキー、署名付きの証明書 | PasswordHasher、SessionManager、IdentitySigner | `DS-CL-PASSWORD-HASHER`, `DS-CL-SESSION-MANAGER`, `DS-CL-IDENTITY-SIGNER`, `DS-FN-ISSUE-IDENTITY-TOKEN` |
| `DS-MD-ERRORS` | `src/applab/errors.py` | 業務上のエラー | DomainError | `DS-CL-DOMAIN-ERROR` |
| `DS-MD-USER-SERVICE` | `src/applab/services/users.py` | 利用者の処理 | UserService | `DS-CL-USER-SERVICE`, `DS-FN-ENSURE-INITIAL-ADMIN` |
| `DS-MD-CONNECTION-SETTINGS-SERVICE` | `src/applab/services/connection_settings.py` | 接続設定の処理と、接続設定の Git の値の読み取り | ConnectionSettingsService | `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-MASK-SECRET`, `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS`, `DS-FN-READ-GIT-CONNECTION`, `DS-FN-VALIDATE-GIT-CONNECTION` |
| `DS-MD-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py` | 環境の状態と操作（環境に入れたセットの行の作成と削除、一覧のセットの名前と新しい版の印を含む） | EnvironmentService | `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS`, `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-RESUME-ENVIRONMENT`, `DS-FN-RECREATE-ENVIRONMENT`, `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-BEGIN-OPERATION`, `DS-FN-LOAD-OWNED-ENVIRONMENT`, `DS-FN-RECONCILE-ON-STARTUP`, `DS-FN-STOP-ENVIRONMENTS-OF-USER`, `DS-FN-REQUIRE-NO-PRODUCTION` |
| `DS-MD-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py` | 環境の資源の用意と片付け、作業フォルダの用意と clone、セットのスキルと共通のスキルの配置、プロジェクトの登録 | EnvironmentProvisioner | `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS`, `DS-FN-PREPARE-APP-FOLDERS`, `DS-FN-CLONE-REPOSITORY-INTO-APP-FOLDER`, `DS-FN-REGISTER-APP-FOLDER-PROJECT`, `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT`, `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES`, `DS-FN-WRITE-UI-LANGUAGE`, `DS-FN-READ-UI-LANGUAGE` |
| `DS-MD-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py` | セットの処理（選び方の検査、取得、形と名前の重複の検査、スキルの置き方、新しい版の確認、名前の並べ方） | SkillSetService | `DS-CL-SKILL-SET-SERVICE`, `DS-FN-VALIDATE-SKILL-SET-SELECTION`, `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS`, `DS-FN-VALIDATE-SKILL-SET-REPOSITORY`, `DS-FN-FIND-DUPLICATE-SKILL-NAME`, `DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS`, `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT`, `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT`, `DS-SC-AGENT-SKILLS-HOME-LAYOUT` |
| `DS-MD-PUBLISHED-APP-SERVICE` | `src/applab/services/published_apps.py` | 環境と本番環境の公開アプリの処理 | PublishedAppService | `DS-CL-PUBLISHED-APP-SERVICE`, `DS-FN-ALLOCATE-PUBLIC-PORT` |
| `DS-MD-SHARE-SERVICE` | `src/applab/services/shares.py` | SMB サーバーの操作 | ShareService | `DS-CL-SHARE-SERVICE` |
| `DS-MD-NAS-MOUNT-SERVICE` | `src/applab/services/nas_mounts.py` | 環境と本番環境の NAS のマウントの処理 | NasMountService | `DS-CL-NAS-MOUNT-SERVICE`, `DS-FN-VALIDATE-NAS-MOUNT` |
| `DS-MD-GATE-SERVICE` | `src/applab/services/gate.py` | 関門の判定と、環境の画面に入るページの用意 | GateService | `DS-CL-GATE-SERVICE`, `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION`, `DS-FN-DECIDE-ENVIRONMENT-ACCESS`, `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP` |
| `DS-MD-SETTINGS-COMMAND-SERVICE` | `src/applab/services/settings_command.py` | 環境の中のコマンドからの依頼の処理 | SettingsCommandService | `DS-CL-SETTINGS-COMMAND-SERVICE`, `DS-FN-RESOLVE-COMMAND-CALLER`, `DS-FN-RESOLVE-TARGET-ENVIRONMENT`, `DS-FN-RESOLVE-TARGET-PRODUCTION`, `DS-FN-REQUIRE-ADMIN-OWNER`, `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN` |
| `DS-MD-UI-LANGUAGE` | `src/applab/services/ui_language.py` | 環境の画面の言語の決め方（claudecodeui が持つ言語の一覧と、ブラウザの言語からの当てはめ） | なし | `DS-FN-CHOOSE-UI-LANGUAGE` |
| `DS-MD-API-DEPENDENCIES` | `src/applab/api/dependencies.py` | API の共通の部品（ログインの確認、管理者の確認、送り元の確認、エラーの応答への変換） | なし | `DS-FN-REQUIRE-ADMIN`, `DS-FN-REQUIRE-SAME-ORIGIN` |
| `DS-MD-AUTH-API` | `src/applab/api/auth.py` | 認証 API | なし | `DS-IF-AUTH-API` |
| `DS-MD-USER-API` | `src/applab/api/users.py` | 利用者の管理 API | なし | `DS-IF-USER-API-WITH-OWNER-TRANSFER` |
| `DS-MD-CONNECTION-SETTINGS-API` | `src/applab/api/connection_settings.py` | 接続設定 API | なし | `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD` |
| `DS-MD-ENVIRONMENT-API` | `src/applab/api/environments.py` | 環境 API | なし | `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` |
| `DS-MD-PUBLISHED-APP-API` | `src/applab/api/published_apps.py` | 公開アプリ API | なし | `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` |
| `DS-MD-SHARE-PERMISSION-API` | `src/applab/api/share_permissions.py` | 共有の権限 API | なし | `DS-IF-SHARE-PERMISSION-API` |
| `DS-MD-SIGNING-KEY-API` | `src/applab/api/signing_keys.py` | 署名を確かめる公開鍵の配布 API | なし | `DS-IF-SIGNING-KEY-API` |
| `DS-MD-GATE-API` | `src/applab/api/gate.py` | 関門の判定 API（入るためのページはいつも `/` へ移る） | なし | `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` |
| `DS-MD-COMMAND-INTERNAL-API` | `src/applab/api/internal.py` | 環境の中のコマンド専用の API | なし | `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` |
| `DS-MD-ADMIN-CLI` | `src/applab/cli.py` | 管理用のコマンド | なし | `DS-IF-ADMIN-CLI-WITH-TEST-MAIL` |
| `DS-MD-APPLAB-TOOL` | `environment/tools/applab.py` | 環境の中の `applab` コマンドの入口。引数の読み取り、基盤への依頼、結果の出力。標準ライブラリだけで書く | なし | `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS` |
| `DS-MD-APPLAB-SECRETS-TOOL` | `environment/tools/applab_secrets.py` | `applab` の秘密の読み取り（本体の作業ツリーの最上位の `.env`。本番の秘密を含む。必須の秘密と任意の秘密）。標準ライブラリだけで書く | なし | `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER`, `DS-FN-READ-OPTIONAL-DOTENV-SECRET`, `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER` |
| `DS-MD-DOCKER-CLIENT` | `external/docker/src/docker_client.py` | Docker の連携ライブラリ | DockerClient | `DS-CL-DOCKER-CLIENT`, `DS-IF-DOCKER-CREATE-CONTAINER`, `DS-IF-DOCKER-START-CONTAINER`, `DS-IF-DOCKER-STOP-CONTAINER`, `DS-IF-DOCKER-REMOVE-CONTAINER`, `DS-IF-DOCKER-INSPECT-CONTAINER`, `DS-IF-DOCKER-EXEC-IN-CONTAINER`, `DS-IF-DOCKER-CREATE-NETWORK`, `DS-IF-DOCKER-REMOVE-NETWORK`, `DS-IF-DOCKER-CONNECT-NETWORK`, `DS-IF-DOCKER-DISCONNECT-NETWORK`, `DS-IF-DOCKER-UPDATE-CONTAINER-RESOURCES`, `DS-IF-DOCKER-EXEC-TO-FILE` |
| `DS-MD-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py` | claudecodeui の連携ライブラリ | ClaudecodeuiClient | `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-GET-AUTH-STATUS`, `DS-IF-CCUI-REGISTER-USER`, `DS-IF-CCUI-LOGIN`, `DS-IF-CCUI-COMPLETE-ONBOARDING`, `DS-IF-CCUI-GET-USER-PREFERENCES`, `DS-IF-CCUI-UPDATE-USER-PREFERENCES`, `DS-IF-CCUI-CREATE-PROJECT` |
| `DS-MD-GIT-REPOSITORY-CLIENT` | `external/skill-set-repository/src/git_repository_client.py` | セットのリポジトリの連携ライブラリ | GitRepositoryClient | `DS-CL-GIT-REPOSITORY-CLIENT`, `DS-IF-GIT-CLONE-SHALLOW`, `DS-IF-GIT-LS-REMOTE` |
| `DS-MD-NAS-VOLUME-CLIENT` | `external/nas/src/nas_volume_client.py` | NAS の連携ライブラリ | NasVolumeClient | `DS-CL-NAS-VOLUME-CLIENT`, `DS-IF-NAS-CREATE-VOLUME`, `DS-IF-NAS-REMOVE-VOLUME`, `DS-IF-NAS-PROBE-VOLUME` |
| `DS-MD-FRONTEND-MAIN` | `frontend/src/main.ts` | 画面の入口 | なし | |
| `DS-MD-FRONTEND-APP` | `frontend/src/App.vue` | 画面の枠（上部の帯と、画面の差し込み口） | なし | |
| `DS-MD-FRONTEND-ROUTER` | `frontend/src/router.ts` | 画面のパスの定義（本番環境の詳細画面を含む）と、ログインしていないときのログイン画面への移動 | なし |  |
| `DS-MD-FRONTEND-API` | `frontend/src/api.ts` | 基盤の API の呼び出し（本番環境 API、NAS のマウント API、持ち主の変更を含む）と、エラーの形の読み取り | なし |  |
| `DS-MD-FRONTEND-VUETIFY` | `frontend/src/plugins/vuetify.ts` | Vuetify の初期設定 | なし | |
| `DS-MD-LOGIN-VIEW` | `frontend/src/views/LoginView.vue` | ログイン画面 | なし | `DS-IF-LOGIN-SCREEN` |
| `DS-MD-ENVIRONMENT-LIST-VIEW` | `frontend/src/views/EnvironmentListView.vue` | 環境の一覧画面 | なし | `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS` |
| `DS-MD-ENVIRONMENT-CREATE-VIEW` | `frontend/src/views/EnvironmentCreateView.vue` | 環境の作成画面 | なし | `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES` |
| `DS-MD-ENVIRONMENT-DETAIL-VIEW` | `frontend/src/views/EnvironmentDetailView.vue` | 環境の詳細画面 | なし | `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING` |
| `DS-MD-PERSONAL-SETTINGS-VIEW` | `frontend/src/views/PersonalSettingsView.vue` | 個人設定画面 | なし | `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN` |
| `DS-MD-USER-ADMIN-VIEW` | `frontend/src/views/UserAdminView.vue` | 利用者の管理画面 | なし | `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER` |
| `DS-MD-PRODUCTION-SERVICE` | `src/applab/services/production.py` | 本番環境の状態と操作 | ProductionService | `DS-CL-PRODUCTION-SERVICE`, `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN`, `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST`, `DS-FN-ROLLBACK-PRODUCTION`, `DS-FN-RUN-PRODUCTION-CHANGE`, `DS-FN-STOP-PRODUCTION`, `DS-FN-RESUME-PRODUCTION`, `DS-FN-DELETE-PRODUCTION`, `DS-FN-STOP-PRODUCTIONS-OF-USER`, `DS-FN-BEGIN-PRODUCTION-OPERATION`, `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS`, `DS-FN-RECONCILE-PRODUCTIONS-ON-STARTUP` |
| `DS-MD-PRODUCTION-PROVISIONER` | `src/applab/services/production_provisioner.py` | 本番環境の資源の用意と片付け | ProductionProvisioner | `DS-CL-PRODUCTION-PROVISIONER`, `DS-FN-RUN-PRODUCTION-PROVISIONING`, `DS-FN-BUILD-PRODUCTION-CONTAINER-SPEC` |
| `DS-MD-RELEASE-MANAGER` | `src/applab/services/releases.py` | リリースの中身の取り出しと、本番環境の中の docker compose | ReleaseManager | `DS-CL-RELEASE-MANAGER`, `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH`, `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER`, `DS-FN-RUN-COMPOSE-IN-PRODUCTION` |
| `DS-MD-PRODUCTION-DOTENV-SERVICE` | `src/applab/services/production_dotenv.py` | 本番の `.env` の項目 | ProductionDotenvService | `DS-CL-PRODUCTION-DOTENV-SERVICE`, `DS-FN-VALIDATE-DOTENV-ITEM`, `DS-FN-SNAPSHOT-PRODUCTION-DOTENV`, `DS-FN-WRITE-PRODUCTION-DOTENV-FILE`, `DS-SC-PRODUCTION-DOTENV-FILE` |
| `DS-MD-APP-PROBE` | `src/applab/services/app_probe.py` | 公開アプリへの接続の試しと起動の確認 | AppProbe | `DS-CL-APP-PROBE`, `DS-FN-PROBE-APP`, `DS-FN-WAIT-FOR-STARTUP` |
| `DS-MD-PRODUCTION-MONITOR` | `src/applab/services/monitoring.py` | 監視 | ProductionMonitor | `DS-CL-PRODUCTION-MONITOR`, `DS-FN-EVALUATE-MONITORING-ROUND`, `DS-BT-PRODUCTION-MONITORING` |
| `DS-MD-NOTIFICATION-SERVICE` | `src/applab/services/notifications.py` | 通知のメール | NotificationService | `DS-CL-NOTIFICATION-SERVICE`, `DS-FN-BUILD-NOTIFICATION-MESSAGE`, `DS-FN-SEND-NOTIFICATION-WITH-RETRY`, `DS-IF-NOTIFICATION-EMAIL` |
| `DS-MD-RELAY-SERVER` | `src/applab/services/relay.py` | 本番の調査の中継 | RelayPolicy、RelayServer | `DS-CL-RELAY-POLICY`, `DS-CL-RELAY-SERVER`, `DS-FN-CLASSIFY-RELAY-REQUEST`, `DS-FN-EXTRACT-EXEC-COMMAND`, `DS-FN-HANDLE-RELAY-CONNECTION`, `DS-SC-RELAY-ALLOWED-OPERATIONS`, `DS-IF-PRODUCTION-DOCKER-RELAY` |
| `DS-MD-RELAY-RECORD-STORE` | `src/applab/services/relay_records.py` | 中継の記録 | RelayRecordStore | `DS-CL-RELAY-RECORD-STORE`, `DS-FN-RECORD-RELAY-OPERATION`, `DS-FN-PURGE-OLD-RELAY-RECORDS` |
| `DS-MD-OWNER-TRANSFER-SERVICE` | `src/applab/services/owner_transfer.py` | 持ち主の変更 | OwnerTransferService | `DS-CL-OWNER-TRANSFER-SERVICE`, `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK`, `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV` |
| `DS-MD-NAS-MOUNT-SPECS` | `src/applab/services/nas_mount_specs.py` | 環境と本番環境で共通の NAS のマウントの指定の用意 | なし | `DS-FN-PREPARE-NAS-MOUNT-SPECS` |
| `DS-MD-PRODUCTION-API` | `src/applab/api/production.py` | 本番環境 API | なし | `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` |
| `DS-MD-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py` | NAS のマウント API | なし | `DS-IF-NAS-MOUNT-API` |
| `DS-MD-MAIL-CLIENT` | `external/mail/src/mail_client.py` | メールの連携ライブラリ | MailClient | `DS-CL-MAIL-CLIENT`, `DS-IF-MAIL-SEND-MESSAGE` |
| `DS-MD-DOCKER-ENGINE-SOCKET` | `external/docker/src/docker_engine_socket.py` | Docker の生の接続の連携ライブラリ（asyncio の unix ソケットの接続を返す関数） | なし | `DS-IF-DOCKER-OPEN-ENGINE-SOCKET` |
| `DS-MD-PRODUCTION-DETAIL-VIEW` | `frontend/src/views/ProductionDetailView.vue` | 本番環境の詳細画面 | なし | `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH` |
| `DS-MD-APP-FOLDER` | `src/applab/services/app_folder.py` | 作業フォルダと worktree のフォルダの場所と、作業フォルダの `git` の実行 | AppFolder | `DS-CL-APP-FOLDER`, `DS-FN-RUN-GIT-IN-APP-FOLDER`, `DS-FN-REQUIRE-APP-FOLDER-REPOSITORY` |
| `DS-MD-REMOTE-BRANCH-CHECKER` | `src/applab/services/remote_branch.py` | リモートの既定のブランチへの push 済みの確かめ | RemoteBranchChecker | `DS-CL-REMOTE-BRANCH-CHECKER`, `DS-FN-CHECK-PUSHED-TO-DEFAULT-BRANCH`, `DS-FN-FETCH-REMOTE-DEFAULT-BRANCH`, `DS-FN-RESOLVE-COMMIT-ON-DEFAULT-BRANCH`, `DS-FN-READ-DEFAULT-BRANCH-NAME` |
| `DS-MD-GIT-REMOTE` | `src/applab/services/git_remote.py` | 作業フォルダのリポジトリのリモート（clone するリポジトリと `origin`）の URL の検査、ホストの比べ方、アクセストークンの渡し方、clone の失敗の理由 | なし | `DS-FN-VALIDATE-REPOSITORY-URL`, `DS-FN-MATCH-GIT-HOST`, `DS-FN-BUILD-GIT-TOKEN-ENVIRONMENT`, `DS-FN-DESCRIBE-CLONE-FAILURE` |

`frontend/src/api.ts`（基盤の API の呼び出し）は、接続設定の保存の本文に `clear_git_token` を持つ。`src/applab/api/connection_settings.py` と `src/applab/api/internal.py` は、本文を業務の処理へそのまま渡す。

対応表の対象外のファイル: `compose.yaml`、各 `Dockerfile`（`production/Dockerfile` を含む）、`caddy/`・`samba/`・`environment/scripts/`・`production/scripts/` の起動スクリプトと設定、`external/mail/mock/` のテスト用のメールサーバーの設定、`e2e/apps/` の E2E 用のテスト用のアプリ、`e2e/git-server/` の E2E のアプリのリポジトリを置く Git サーバー（テスト用のセットのリポジトリも置く）、`e2e/run_mock_parallel.py` の E2E を同時に流す実行の道具、`environment/common-skills/` のスキルの文書、`config/` の設定ファイル、`frontend/` のビルドの設定（`package.json`、`vite.config.ts`、`index.html`）、`requirements.txt`。これらは第 9 章の運用設計と第 8 章のテスト設計で扱う。

### 7-3. 対応表の粒度

`class` にする。API の入口は処理をクラスに渡すだけの薄い関数で、画面は Vue のファイル単位で追えば足りるため。設計 ID を付けた関数（3-3 と 5-1）は、粒度にかかわらず対応表に載せる。

対応表チェックが走査する範囲は、`src`、`frontend/src`、`environment/tools`、`external/docker/src`、`external/claudecodeui/src`、`external/mail/src`、`external/nas/src`、`external/skill-set-repository/src` とする。

### 7-4. 依存の規則

| 依存元（ディレクトリ） | 依存してよい先（プロジェクト内） | 依存してはいけない先（プロジェクト内のパスか外部モジュール名） | 理由 |
|---|---|---|---|
| `src/applab` |  | `docker`、`httpx`、`requests`、`subprocess`、`smtplib` | 外部連携先は連携ライブラリを通して呼ぶ |
| `src/applab/services` | | `src/applab/api` | 業務の処理は API の入口に依存しない |
| `external/docker/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/claudecodeui/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/nas/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `external/skill-set-repository/src` | | `src` | 連携ライブラリに業務ロジックを入れない |
| `environment/tools` | | `src`、`external` | 環境の中のコマンドは、環境のイメージに単体で入れる |
| `external/mail/src` |  | `src` | 連携ライブラリに業務ロジックを入れない |

`environment/tools` の 2 つのファイル（`applab.py` と `applab_secrets.py`）は、互いだけを import する（環境のイメージに 2 つのファイルを並べて入れる）。`src/applab/services/settings_command.py` は `src/applab/api` を import しない。ProductionService と EnvironmentProvisioner と SettingsCommandService が接続設定の処理のモジュールの関数（接続設定の Git の値の読み取り）を import するのは、業務の処理どうしの import で、規則に当たらない。`external/docker/src` の 2 つのファイルは互いを import しない。

### 7-5. コーディング規約

| 対象 | 規約 |
|---|---|
| Python | PEP 8 に従う。型ヒントを付ける。公開のクラスと関数に、処理の説明、引数、戻り値のドキュメントコメントを書く。利用者に見せる文言は `DomainError` に持たせ、API の入口で応答に変える。環境の中のコマンドは、基盤が返した文言をそのまま出す |
| TypeScript と Vue | Vue 3 の `script setup` と TypeScript を使う。API の呼び出しは `api.ts` に集め、画面のファイルから直接は通信しない |
| asyncio の処理 | asyncio の処理の中では、DB の読み書きと SMTP の送信を `asyncio.to_thread` で行い、イベントループを止めない |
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

本番環境、中継、監視、通知のメール、持ち主の変更について、単体テストと結合テストで確かめること:

| 対象 | 単体テストと結合テストで確かめること |
|---|---|
| RelayPolicy | 許す操作の表のすべての行が通り、作成、起動、停止、再起動、削除、コンテナへのファイルの書き込み、イメージの取得と作成、ネットワークとボリュームの操作が断られること。API の版の取り除き、`..` を含むパス、断った操作の種類の名前、exec のコマンドの取り出し（引用と 4000 文字の切り詰め） |
| RelayServer | 一時フォルダの unix ソケットで動く模擬の Docker を相手に、合言葉の誤り、本番環境が無い、停止中、許さない操作の応答と記録、許す操作の中継と記録、101 の通信の切り替えのあとの両方向のバイト列、記録しない補助の要求 |
| ReleaseManager | コンテナの中でのコマンドの実行を代役にして、リリースの前の確かめの順と文言、`.env.example` の読み方、tar の展開（`..` と絶対パスを断る。絶対パスは展開の前に自分で確かめて断る）、版のフォルダの入れ替え、docker compose のコマンドの組み立て |
| ProductionDotenvService | 名前と値の規則、伏せ字、写しの保存と戻し、ファイルの書き出し（`'` を含む値と `$` を含む値） |
| ProductionService | 状態ごとに許す操作、操作の開始の排他、版の付け替え、起動の確認の結果ごとの遷移（前の版に戻す、`.env` の自動の戻し、起動しませんでした）、監視の状態と `down_notified`、起動時の整合 |
| ProductionMonitor | 監視の対象の判定、3 回の失敗で止まっている、1 回の成功で戻った、操作の間の結果を捨てる、90 日を過ぎた記録の削除 |
| NotificationService と MailClient | `smtplib` を差し替えて、件名と本文、STARTTLS と認証の順、4 回目まで送り直すこと、失敗で警告を立て、成功で消すこと |
| OwnerTransferService | 断る理由の順、共有の付け替え、開ける人の追加、`.env` の `APPLAB_` の行だけを消すこと、稼働中と停止中の扱い |
| 本番環境 API、NAS のマウント API、利用者の管理 API（持ち主の変更）、環境の中のコマンド専用の API（本番環境） | 結合テストで、4-1 のインターフェース仕様のエラー仕様の全行 |
| `applab` | 本番環境の操作、`--prod`、`--yes` の知らせ、`user transfer`、`user disable` の知らせを、基盤への通信を差し替えて確かめる |

作業フォルダ、リポジトリの clone、push 済みの確かめについて、単体テストと結合テストで確かめること:

| 対象 | 単体テストと結合テストで確かめること |
|---|---|
| 作業フォルダのリポジトリのリモートのモジュール | URL の検査の順と文言（空、500 文字と 501 文字、`-x`、空白入り、`https://user:token@…`、`https://user@…`、ホスト名の誤り、ポートの範囲、`ssh://`、`git@host:org/repo.git`、`host:path`、`ftp://…`）。ホストの比べ方（大文字と小文字、ポート番号、利用者名、SSH の短い形）。トークンを渡す環境変数（同じホストの HTTP と HTTPS だけで作り、ヘッダーの Base64 が `oauth2:トークン` であること。違うホストと SSH では作らないこと）。clone の失敗の理由（終了コード 124 と 137、認証の失敗の各行、見つからないの各行、最後の行、出力なし） |
| AppFolder | Docker の連携ライブラリの代役で、作業フォルダの場所、`git -C` の組み立て、環境の利用者での実行、最上位の確かめ（`/workspace/<環境の名前>` 以外を返したら断る） |
| RemoteBranchChecker | コンテナの中のコマンドの実行の代役で、(3)〜(8) の順と文言、(8) を求めないときに確かめないこと、既定のブランチの名前の取り出し、トークンのヘッダーを渡すこと、コミットの解決（空なら既定のブランチの先頭、形式の違反、解決の失敗、既定のブランチに含まれない）、既定のブランチの名前の読み取り（停止中、記録なし、実行の失敗） |
| EnvironmentProvisioner | 作業フォルダと worktree のフォルダの作成と持ち主、コンテナの指定のマウントと `APPLAB_APP_DIR`、clone の指示（引数、環境変数、トークンの有無）、clone の失敗で中身を消してエラーにすること、プロジェクトの登録の失敗で警告を立てて続けること、再開で clone と登録をしないこと、削除の前の確認の引数 |
| EnvironmentService | 作成でリポジトリの URL の検査を名前の形式のすぐあとに行うこと、URL を用意の実行に渡すこと、詳細の警告の並びと文言 |
| ReleaseManager | 中身の取り出しの `git archive` を作業フォルダで行うこと、確かめの手順 7〜10 |
| ProductionService | 本番環境の作成の確かめの順（本番環境は既にあります、(1)、(2)、削除中、(3)〜(8)）、リリースの確かめの順（4-2 の手順 1〜10）、前の版に戻すで push 済みを確かめないこと、詳細の既定のブランチの名前 |
| ConnectionSettingsService と OwnerTransferService | 新しい文言、Git のホストの変更は通すこと、`環境の番号/app/.env` から `APPLAB_` の行だけを消すこと |
| ShareService | 共有の場所が `/workspaces/環境の番号/app` であること |
| claudecodeui の連携ライブラリ | httpx の差し替えで、プロジェクトの作成の本文、トークンのヘッダー、応答の読み取り、409 と `success` が偽のときのエラー |
| `applab` と秘密の読み取り | `env create --repository`、`env show` のエラーの行と警告、`prod show` の既定のブランチの行を、基盤への通信を差し替えて確かめる。秘密の読み取りは、一時フォルダの Git リポジトリに worktree を作り、worktree の中で実行しても本体の作業ツリーの `.env` を読むこと |
| 環境 API、本番環境 API、環境の中のコマンド専用の API、接続設定 API、利用者の管理 API | 結合テストで、4-1 のインターフェース仕様のうち、リポジトリの URL、プロジェクトの登録の警告、本番環境の作成とリリースの push 済みの確かめ、既定のブランチの名前、Git の接続先とメールアドレスの文言にかかわる行のエラー仕様の全行 |

Git の接続設定（GitHub のホスト名、任意のアクセストークン、トークンの削除）について、単体テストと結合テストで確かめること:

| 対象 | 単体テストと結合テストで確かめること |
|---|---|
| 接続設定の Git の値の読み取り | 行が無い、種類が空、種類が GitHub（行のホスト名が別の値でも `github.com`）、種類が GitLab（行の値）、トークンが無い（空） |
| ConnectionSettingsService | Git の部分の検証の順と文言（4-2 の「接続設定の Git の部分の検証」の 1〜7）。GitLab でホスト名が空なら断ること。GitHub で送られたホスト名を使わず `github.com` を書くこと。トークンが空なら登録済みを残すこと、登録済みが無ければトークンなしで保存すること。消す指定でトークンを消すこと。消す指定と新しいトークンの同時の指定を断り、接続設定が変わらないこと。本番環境があるあいだもトークンだけを消す保存は通り、種類を空にする保存は断ること。取得の応答のホスト名と伏せ字（トークンが無ければ空の文字列） |
| SettingsCommandService | 接続設定の一部の変更で、GitHub でホスト名があれば「GitHub ではホスト名を指定しません」で断り接続設定が変わらないこと、トークンが空でも保存できること、`clear_token` が保存の処理に渡ること、`none` で Git の部分を空にすること |
| EnvironmentProvisioner | 種類が GitHub で行に別のホスト名がある接続設定で、コンテナの環境変数の `GIT_HOST` が `github.com` になり、clone のトークンのヘッダーが `github.com` の URL だけに付くこと。トークンが無いとき、コンテナの環境変数の `GIT_TOKEN` が空で、clone にヘッダーを付けないこと |
| ProductionService | 本番環境の作成の確かめの (1) がトークンの無い接続設定を通し、Git の種類かメールアドレスが無ければ断ること。作成とリリースで RemoteBranchChecker に渡すホスト名とトークンが、接続設定の Git の値の読み取りの値（種類が GitHub なら `github.com`、トークンが無ければ空）であること |
| `applab` と秘密の読み取り | `settings git` の引数の決まり（GitHub は `--host` なしで通る、GitHub に `--host` を付けたら基盤に送る、GitLab で `--host` が無ければ使い方、`--clear-token` で本文の `clear_token` が真、`none` に余計な引数で使い方）、`settings show` のトークンが無いときの「未登録」を、基盤への通信を差し替えて確かめる。任意の秘密の読み取りは、一時フォルダで、Git リポジトリの外、`.env` が無い、`.env` が Git の管理から外れていない（断る）、変数が無い、値が空、値がある、の 6 つを確かめる |
| 接続設定 API、環境の中のコマンド専用の API | 結合テストで、4-1 のインターフェース仕様の接続設定 API、環境の中のコマンド専用の API（Git の接続先の変更）の行のエラー仕様の全行 |

セットの組み合わせ、最初の会話をやめたこと、自動モードの判定の環境変数、E2E の時間を縮める設定について、単体テストと結合テストで確かめること:

| 対象 | 単体テストと結合テストで確かめること |
|---|---|
| Settings | セットの定義のグループ（無い、1 文字、30 文字、0 文字と 31 文字は読み込みの失敗）。3 つの秒数の項目の既定が 60 で、1〜60 の整数だけを受け付けること |
| DB の初期化 | 新しい DB で `environment_skill_sets` が作られ、`environments` にセットと最初の会話の列が無いこと。`set_name` の列を持つ旧い形の `environments` がある DB では、旧い形の確かめが例外にし、DB のファイルが書き換わらないこと |
| セットの選び方の検査 | 空、`null`、配列でない、文字列でない要素、前後の空白、空の要素、同じ名前の繰り返し（1 つになる）、無いセットの名前（指定の順で最初の 1 つの文言）、同じグループの 2 つと 3 つ（設定ファイルの順に「 と 」で並べる）、反したグループが 2 つ（グループの順に 2 行）、グループの無いセットはいくつでも通ること、返す順が設定ファイルの順であること |
| セットのリポジトリの形の検査 | 一時フォルダに作ったリポジトリの形で、正しい形（`skills/` と `README.md` と `.git`）、直下に `CLAUDE.md`・`claude/`・`.gitignore` がある（最初の 1 つの名前）、`skills` が無い、`skills` がファイル、`skills` がシンボリックリンク、`skills/` にファイル、`SKILL.md` の無いフォルダ、シンボリックリンク、`skills/` が空、の文言 |
| スキルの名前の重複の検査 | セットどうしの重複（前のセットと後のセットの名前の順）、共通のスキルとの重複、両方があるときはセットどうしの重複を先に出すこと、重複なし |
| スキルの置き方 | `~/.agents/skills/<名前>/` に中身が写り、`~/.claude/skills/<名前>` が絶対パスのリンクで、持ち主が 1000 であること。前からあるフォルダ・ファイル・リンクを置き換えること（リンク先は消さない）。中のシンボリックリンクをリンクのまま写すこと |
| SkillSetService の取得と検査と配置 | セットのリポジトリの連携ライブラリの代役で、設定ファイルの順に取得すること、2 つ目の取得の失敗で 3 つ目を取得せず「セットを取得できませんでした: <2 つ目の名前>」になること、形の誤りと重複で何も置かないこと、通れば全スキルを置き、セットの名前ごとの版を返すこと、一時フォルダが残らないこと |
| 新しい版の確認 | 環境に入れたセットの 1 つだけが新しい、1 つが取得の失敗でもう 1 つが新しい（真）、取得の失敗だけ（偽）、`pending` と設定ファイルから消えたセットを飛ばすこと、セットの名前ごとに 10 分覚えること |
| EnvironmentService | 作成で、セットの選び方の検査をリポジトリの URL の検査のあとに行うこと、環境に入れたセットの行を `pending` で足すこと、一覧と詳細のセットの名前の並べ方（設定ファイルの順、消えたセットは後ろに名前の順）、詳細の警告が 3 種類であること、削除で環境に入れたセットの行が消えること |
| EnvironmentProvisioner | 初回の作成で、SkillSetService の取得と検査と配置を呼び、成功したら版を書くこと、失敗したらエラーの理由を記録してコンテナを作らないこと。セットを選ばないときは呼ばないこと。共通のスキルを毎回スキルの置き方で置くこと。コンテナの指定で、「接続先を指定」なら `CLAUDE_CODE_AUTO_MODE_SERVER` が `0`、「月額契約にログイン」なら無いこと。会話を始めないこと（claudecodeui の連携ライブラリの代役に会話の開始が無い） |
| GateService | 入るページの用意が、ログインのあと画面のトークンとクッキーの名前を返し、DB を書かないこと。ログインに失敗したら 502 |
| ProductionService | 起動の確認で待つ秒数が、起動を待つ時間（分）× 設定の単位（秒）であること |
| 基盤の入口の組み立て | 差し替えの指定が無ければ、監視の処理と通知の処理に設定の監視の間隔と送り直しの待ち時間が渡ること |
| `applab` | `env create` の `--set` の繰り返しが `set_names` の配列になること（無ければ空の配列。値の無い `--set` は使い方）、`env list` と `env show` のセットの名前の並べ方と `-`、`set list` のグループの列を、基盤への通信を差し替えて確かめる |
| 環境 API、環境の中のコマンド専用の API、関門の判定 API | 結合テストで、4-1 のインターフェース仕様の、セットの指定と入るためのページにかかわる行のエラー仕様の全行（「セットの指定が正しくありません」、「そのセットはありません: <名前>」、同じグループの文言の 1 行と 2 行）。セットの一覧のグループ。入るためのページの HTML の移り先がいつも `/` であること |

単体テストと結合テストは、基盤の入口の業務の処理の組み立て（`src/applab/main.py`）に差し替えの部品（Docker、git、NAS、claudecodeui、メール、公開アプリへの接続の試し、送り直しの待ち時間、生の接続、中継のポート、監視の間隔など）を渡して動かす。

非機能・データ・運用の要件の確かめ方: テスト用利用シナリオの「検証する要件ID」に入っている要件は、そのシナリオの E2E で確かめる。入っていない要件は、第 11 章で E2E のシナリオに対応させるか、8-5 の表に書く。

### 8-2. E2E テストのシナリオ

外部連携があるので、`mock` モードと `real` モードの 2 つを設ける。NAS は模擬しない（承認日 2026-11-28 の依頼者の選択）ので、NAS を使う 2 つのシナリオは `real` モードでだけ実行する。そのほかのシナリオは両方のモードで実行する。

| DS-ID | 目的 | 前提条件 | 手順 | 期待結果 |
|---|---|---|---|---|
| `DS-TS-USER-ADMINISTRATION-E2E` | 管理者が利用者を管理でき、一般の利用者にはできないこと | 最初の管理者がいる | 要件のシナリオ「利用者の管理」の手順 1〜6。4 の前に A で環境を 1 つ作っておく | 要件の期待される結果のとおり。加えて、A の無効化のあと A の SMB 共有への接続が失敗する |
| `DS-TS-CONNECTION-SETTINGS-WITH-OPTIONAL-GIT-TOKEN-E2E` | 接続設定を登録でき、環境に渡り、Git は種類に要る項目だけで登録でき、トークンを消せること | 利用者 A がいる | 要件のシナリオ「接続設定」の手順 1〜10。5、6、10 は環境のコンテナの中でコマンドを実行して確かめる。`mock` モードでは、Git のホスト名にテスト用の名前（`gitlab.example.test`）、AI の接続先に模擬の AI サーバーを使う。8 と 9 は画面で操作し、結果を画面と接続設定 API の両方で見る | 要件の期待される結果のとおり。5 は、Git の名前とメールアドレスの設定があり、`~/.git-credentials` に `https://oauth2:<トークン>@<ホスト名>` と `http://oauth2:<トークン>@<ホスト名>` の 2 行があり、`glab` がそのホストで認証済み。10 は、`git config --global user.name` と `user.email` が設定され、`~/.git-credentials` が無く、`git config --global credential.helper` が空で、`gh` と `glab` のログインの設定ファイルが無い |
| `DS-TS-ENVIRONMENT-CREATION-WITH-COMBINED-SETS-E2E` | 複数のセットを選んで環境を作ると、すべてのセットのスキルと共通のスキルが `~/.agents/skills/` に置かれて `~/.claude/skills/` からリンクされ、最初の会話は無く、環境を開くと claudecodeui の先頭が開くこと | 要件定義書の第 7 章の、セットを選んだ環境の作成のシナリオの前提条件。S1 と S2 は 8-4 のテスト用のセットの `s1`（スキル s1-a、s1-b と `README.md`）と `s2`（スキル s2-a）。A の接続設定は「接続先を指定」（`mock` モードでは模擬の AI サーバー、`real` モードでは `.env` の AI の接続先） | 要件の手順 1〜7。1 と 7 はブラウザの作成画面でチェック欄を使う。3 は、環境の一覧画面の「開く」から入り、開いたタブで最初に要求した URL のパスと、claudecodeui のプロジェクトの一覧に `appw` が出ていることを画面で見る。会話の一覧が空であることは、画面に出る文字と、環境の中の `/home/node/.claude/projects/` の下に会話の記録のファイル（`.jsonl`）が無いことで確かめる。4 と 7 は環境のコンテナの中で、環境の利用者として `ls -la` と `readlink` を実行する。5 は `/home/node/.claude/skills/platform-settings/SKILL.md` を読む。6 は、`real` モードでは claudecodeui の会話でファイルを作るよう頼む。`mock` モードでは、模擬の AI はファイルを作れないので、環境の利用者の Claude Code の設定の権限の扱いの既定が自動モードであることを確かめる（既存の作成のシナリオと同じ代え方） | 要件の期待される結果のとおり。2 は作成中から 3 分以内に稼働中になり、一覧のセットの列が「s1, s2」。3 は URL のパスが `/` で、ログイン画面が出ない。4 の `~/.claude/skills/<名前>` のリンク先は `/home/node/.agents/skills/<名前>`。`~/.agents/skills/` と `~/.claude/` の直下に `README.md` が無い |
| `DS-TS-ANNOUNCEMENTS-AND-COMBINED-SET-UPDATE-E2E` | 基盤からの連絡と、入れたセットのどれかに新しい版があるときの印が表示されること | 要件定義書の第 7 章の、連絡とセットの新しい版のシナリオの前提条件。T1 と T2 は 8-4 のテスト用のセットの `t1` と `t2`。連絡は 0 件 | 要件の手順 1〜4。設定の変更は、テストが設定ファイルを書き換えて基盤のコンテナを起動し直す。3 の新しい版は、テストが E2E の Git サーバーの `t2` のリポジトリの `skills/t2-a/` の中のファイルを書き換えてコミットし、push する。3 の「10 分以上あと」は、基盤を起動し直して覚え書きを空にすることで代える。4 の届かない URL は、E2E の Git サーバーの無いリポジトリの URL | 要件の期待される結果のとおり。3 の知らせは、その環境の下に 1 つだけ |
| `DS-TS-ENVIRONMENT-CREATION-ERRORS-WITH-SET-NAME-E2E` | 環境の作成の入力チェック、上限、失敗時の扱い（選んだセットの 1 つが取得できないときを含む） | 要件定義書の第 7 章の、環境の作成のエラーのシナリオの前提条件。F は 8-4 のテスト用のセットの `broken`（届かない URL）、G は `private-set`（アクセストークンが要るセット） | 要件の手順 1〜5。2 はブラウザの作成画面で G と F にチェックを入れて作る | 要件の期待される結果のとおり。2 の理由は、一覧画面と詳細画面と `applab env show` の「エラー」の行で「セットを取得できませんでした: broken」 |
| `DS-TS-SKILL-SET-COMBINATION-RULES-E2E` | 同じグループのセットを画面とコマンドで断り、コマンドで複数のセットを指定でき、セットのリポジトリの形とスキルの名前の重複の誤りで環境をエラーにすること | 要件定義書の第 7 章の、セットの組み合わせの規則のシナリオの前提条件。isdd、ai-dlc、guide、dup、common-dup、bad は 8-4 のテスト用のセット（設定ファイルにはこの順で並び、前後にほかのテスト用のセットもある） | 要件の手順 1〜9。1、3、4、5 は X のコンテナの中で、環境の利用者として作業フォルダで実行する。2、6、7、8 はブラウザの作成画面で作る。環境の数の上限（3）に収めるため、q は 4 を確かめたら消し、s、t、u は状態がエラーになって理由を確かめたらすぐに消す（9 を前倒しする） | 要件の期待される結果のとおり。1 は isdd と ai-dlc の行のグループの列が「AI開発フロー」で、ほかの行（ほかのテスト用のセットを含む）のグループの列は空。2 の文言はチェック欄の下の `create-error-sets` に出る。6、7、8 の理由は、一覧画面と `applab env show` の「エラー」の行で同じ |
| `DS-TS-DOTENV-LINK-GUIDE-E2E` | AI が `.env` のリンクを会話に出し、利用者が claudecodeui でそのリンクから `.env` を開いて書け、`.env` は Git の管理から外れたままで、SMB 共有では見えないこと | 要件定義書の第 7 章の、`.env` のリンクのシナリオの前提条件。appx の作業フォルダは、テストが `git init` して `.gitignore`（`.env` を含まない行だけ）をコミットしたもの | 要件の手順 1〜5。1 は環境のコンテナの中で `/home/node/.claude/skills/platform-settings/SKILL.md` を読む。2 と 3 はブラウザで環境の画面に入り、appx のプロジェクトで新しい会話を始める。`real` モードでは「.env を見たい」と頼み、AI の返事を待つ。`mock` モードでは、模擬の AI はファイルを作れないので、テストが AI の操作の代わりに環境の利用者として空の `.env` を作り `.gitignore` に `.env` を足してから、「.env を見たい（/workspace/appx/.env）」と頼む（模擬の AI サーバーは依頼に含まれたパスから `[.env](/workspace/appx/.env)` の返事を作る。8-4）。3 は、返事の中のリンクを押し、開いたファイルの編集の画面に `APPLAB_AI_KEY=<テスト用の値>` を書いて、claudecodeui の保存の操作で保存する。4 は環境のコンテナの中で実行する。5 はテスト用のコンテナから SMB サーバーへ B で接続して一覧を取り、`.env` を開こうとする | 要件の期待される結果のとおり。2 は、返事の中に、押せるリンク（画面の `a` 要素。``` で囲んだ文字ではない）があり、リンクの先が `/workspace/appx/.env`。`real` モードでは、AI が `.env` と `.gitignore` の行を作っている |
| `DS-TS-AUTO-MODE-WITH-ENDPOINT-E2E` | AI の接続先を指定した環境では、自動モードの判定を Claude Code 自身が行い、判定を返さない接続先でも自動モードで操作が進み、月額契約の環境には設定が付かないこと | 要件定義書の第 7 章の、接続先を指定した環境の自動モードのシナリオの前提条件。A の接続先は、`mock` モードでは模擬の AI サーバー、`real` モードでは `.env` の AI の接続先（どちらも自動モードの判定を返さない） | 要件の手順 1〜4。1、3、4 の環境変数は、環境のコンテナの中で環境の利用者として `printenv CLAUDE_CODE_AUTO_MODE_SERVER` を実行して読む。2 は、`real` モードでは claudecodeui の自動モードの会話で、作業フォルダに決まった名前のファイルを作るコマンドの実行を頼み、ファイルができたことと、会話に「Auto mode is unavailable」が出ないことを確かめる。`mock` モードでは、模擬の AI はコマンドの実行を頼めないので、環境の利用者の Claude Code の設定の権限の扱いの既定が自動モードであることを確かめる。4 の AI の接続方式の変更と、停止と再開は、基盤の API で行う | 要件の期待される結果のとおり。3 は `printenv` の終了コードが 1 で、何も出ない |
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
| `DS-TS-MISSING-DOTENV-AI-KEY-E2E` | `.env` に要る変数が無いときと値が空のときに断ること | 一般の利用者 A の稼働中の環境で、作業フォルダが Git リポジトリで、`.gitignore` に `.env` があり、`.env` がある。A の接続設定の AI の接続方式は「月額契約にログイン」（AI のキーは登録されていない） | 要件のシナリオ「.env の変数の欠け」の手順 1〜2（`applab settings ai --mode endpoint --url <URL>`。URL は `mock` モードでは模擬の AI サーバーの URL） | 要件の期待される結果のとおり。接続設定が変わっていないことを、基盤の接続設定 API で確かめる |
| `DS-TS-GIT-SETTINGS-WITHOUT-TOKEN-E2E` | `applab settings git` で、GitHub はホスト名なしで、トークンは任意で登録でき、トークンを消せ、トークンなしで clone と本番環境の作成ができること | 要件のシナリオ「`applab settings git` のトークンなしの登録」の前提条件。H は E2E の Git サーバーの、認証なしで読み書きできるリポジトリ（名前が `public-` で始まるもの。8-4）。R はテストが E2E の Git サーバーに既定のブランチ `main` で作り、ファイルを 1 つ入れて push したもの。H のホスト名は `host.docker.internal:<APP_GIT_PORT>` | 要件の手順 1〜8。コマンドは X のコンテナの中で、環境の利用者として実行する（1 は `/tmp`、2〜8 は作業フォルダ）。3 のトークンは E2E の Git サーバーのテスト用の値。8 の push は、作業フォルダで `git init`、コミット、`origin` を H の空の `public-` のリポジトリにして、ヘッダーを付けずに `git push` する。終わりに、作った本番環境と appy を消す | 要件の期待される結果のとおり。7 は appy の状態を `applab env list` で見て（最長 3 分）、appy のコンテナの中の作業フォルダに R のファイルがある。8 は `applab prod show` で本番環境があることを見る |
| `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | 管理者の環境からコマンドで利用者を管理でき、一般の利用者の環境からはできないこと | 管理者 M と一般の利用者 A のそれぞれに稼働中の環境がある。どちらも作業フォルダが Git リポジトリで、`.gitignore` に `.env` がある | 要件のシナリオ「コマンドによる利用者の管理」の手順 1〜7。3、5、6 のログインは基盤の API で行う | 要件の期待される結果のとおり。コマンドの出力に仮のパスワードが無い |
| `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-WITH-APP-FOLDER-E2E` | 共通のスキルに、基盤の設定のコマンドの案内と、1 つの環境に 1 つのアプリの決まりがあること | 稼働中の環境がある | 環境のコンテナの中で、`/home/node/.claude/skills/` の共通のスキルの文書を読む | 基盤の設定のスキルに、第 9 章の共通のスキルで決めた 4 つの見出し（コマンドの使い方、秘密は .env に書く、頼まれたときだけ設定を変える、1 つの環境では 1 つのアプリだけを作る）があり、その中に「作業フォルダ（/workspace/<環境の名前>）そのものを、アプリの Git リポジトリにする」と「2 つ目のアプリは、別の環境を作って、そこで作る」の文がある。NAS のマウントのスキルに `applab nas` の使い方がある |
| `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | 環境の画面が、環境を作った人のブラウザの言語で始まること | 利用者 A の接続設定が登録済み | 要件のシナリオ「環境の画面の言語」の手順 1〜4。ブラウザの言語は、Playwright のブラウザの文脈の言語（`ja-JP`、`en-US`、`th`）で変える。Q と R を確かめたら削除してから 4 を行う（環境の数の上限に収めるため）。4 は P のコンテナの中で `applab env create` を実行する | 1 と 4 は日本語、2 と 3 は英語。判定は、環境の画面に出る文言と、環境のコンテナの中から読んだ claudecodeui の利用者の設定の言語（`ja`、設定なし）の両方で行う |
| `DS-TS-PRODUCTION-CREATION-WITH-PUSH-E2E` | 本番環境を作れ、数と、Git の接続先とメールアドレスの規則が効くこと | 要件のシナリオ「本番環境の作成」の前提条件。X と Y の作業フォルダは、E2E の Git サーバーのリポジトリの既定のブランチに push 済み（push は、Git の接続先を登録する前に、テストがヘッダーを付けた `git push` で行う） | 要件の手順 1〜7。1〜3 と 7 はブラウザで、4 と 6 は環境のコンテナの中で `applab` を実行する。2 で登録する Git の接続先は E2E の Git サーバー | 要件の期待される結果のとおり。3 は一覧の本番の列に「稼働中・監視していない」が出る |
| `DS-TS-RELEASE-FROM-DEFAULT-BRANCH-E2E` | 確かめた版だけを本番に出せ、リリースの前の確かめが効き、本番の `.env` とデータが残ること | 要件のシナリオ「リリース」の前提条件。テスト用のアプリを作業フォルダに置いてコミットし、E2E の Git サーバーのリポジトリの既定のブランチに push してある | 要件の手順 1〜9。7 と 9 は、コミットしたあと既定のブランチに push してからリリースする。6 と 8 は、部門の人の役の利用者でブラウザから本番の URL を開く | 要件の期待される結果のとおり。8 で、6 で入れたデータが表示される。本番環境の保存領域の `.env` に本番の `.env` の項目があり、作業フォルダの `.env` の値が写っていない |
| `DS-TS-AUTO-ROLLBACK-WITH-WAIT-UNIT-E2E` | 起動しない版を出すと自動で前の版に戻り、メールで知らせ、戻せる版が 1 つだけであること | 要件のシナリオ「自動で前の版に戻す」の前提条件。`mock` モードでは、設定ファイルの起動を待つ時間の単位を 30 秒にする（正しい版が起動する時間より十分長く、正しい版を戻さない値。9-2）。`real` モードでは設定しない（60 秒） | 要件の手順 1〜5。2 の「2 分待って」は、リリースと、自動で前の版に戻す操作が終わる（本番環境の状態が「動作中」になる、または前の版に戻せずに「起動しなかった」になる）まで、600 秒を上限に待つ（既存の待ち方。起動を待つ時間の単位を縮めた分だけ待ちが縮む。組み立ての時間は縮まないので、決まった秒数では待たない。2026-12-02 依頼者の承認） | 要件の期待される結果のとおり |
| `DS-TS-PRODUCTION-OPERATIONS-E2E` | 前の版に戻す、再起動、停止、再開、起動を待つ時間の変更ができ、戻せない操作は確認を求め、操作が重なると断ること | 要件のシナリオ「本番環境の操作」の前提条件 | 要件の手順 1〜7 | 要件の期待される結果のとおり |
| `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-WITH-WAIT-UNIT-E2E` | 本番の `.env` と上限を変えられ、起動しない変更は自動で前に戻ること | 要件のシナリオ「本番の .env と上限」の前提条件。起動を待つ時間の単位は、上の自動で前の版に戻すシナリオと同じ | 要件の手順 1〜5。2 の「2 分待って」は、リリースと、自動で前の版に戻す操作が終わる（本番環境の状態が「動作中」になる、または前の版に戻せずに「起動しなかった」になる）まで、600 秒を上限に待つ（既存の待ち方。起動を待つ時間の単位を縮めた分だけ待ちが縮む。組み立ての時間は縮まないので、決まった秒数では待たない。2026-12-02 依頼者の承認）。5 のあと、テストがサーバーの Docker で本番環境のコンテナの上限を読む | 要件の期待される結果のとおり。本番環境のコンテナのメモリの上限が 3GB、CPU が 2 個 |
| `DS-TS-PRODUCTION-RELAY-E2E` | 環境の中から中継を通して本番の Docker を調べられ、許さない操作は断られ、記録が残り、ほかの本番環境に直接届かないこと | 要件のシナリオ「本番の調査の中継」の前提条件。本番の `.env` に秘密の項目がある | 要件の手順 1〜7。6 は、X のコンテナの中から、Y の本番環境のコンテナのアドレス（テストがサーバーの Docker で調べる）のポート 2375 と 2376 と公開アプリのポートへ、5 秒の打ち切りでつなごうとする | 要件の期待される結果のとおり。1 の `inspect` の結果に本番の秘密の値が伏せずに出る。2 の `exec` で本番のコンテナの中にファイルを作れる（仕組みでは止めない）。5 の記録に `ps`、`logs`、`stats`、`inspect`、`exec`、`cp` と、断った `stop`、`rm`、`create`、`cp` が出る |
| `DS-TS-MONITORING-AND-EMAIL-WITH-MOCK-INTERVALS-E2E` | 本番が止まると持ち主にメールが届き、戻ると知らせ、操作の間と停止中は知らせず、送れないときは送り直して画面に出すこと | 要件のシナリオ「監視とメール」の前提条件。`mock` モードでは、設定ファイルの監視の間隔と通知のメールの送り直しの待ち時間を 6 秒にする（要件の 60 秒の 10 分の 1。9-2）。`real` モードでは設定しない（要件の 60 秒） | 要件の手順 1〜8。テスト用のメールサーバーの停止と起動は、テストがサーバーの Docker で Mailpit のコンテナを止めて起動する。手順の待ち時間（4 分、2 分、4 分、8 分、2 分）は、要件の時間に「設定の監視の間隔 ÷ 60 秒」を掛けた時間にする（`mock` モードでは 10 分の 1 の 24 秒、12 秒、24 秒、48 秒、12 秒。`real` モードでは要件の時間のまま）。本番環境の操作（再起動など）のあとの手順では、操作が終わる（本番環境の状態が「動作中」か「起動しなかった」になる。600 秒を上限に待つ）のを待ってから、この時間を数える（操作そのものの時間は監視の間隔で縮まないため。2026-12-02 依頼者の承認） | 要件の期待される結果のとおり |
| `DS-TS-PRODUCTION-SCREEN-E2E` | コマンドでできる本番環境の操作が、すべて本番環境の詳細画面からもできること | 要件のシナリオ「本番環境の画面」の前提条件 | 要件の手順 1〜7。5（NAS のマウント）は `real` モードだけの別のテスト関数で行う | 要件の期待される結果のとおり |
| `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E` | 環境の詳細画面から NAS のマウントを頼めること（`real` モードだけ） | 要件のシナリオ「画面からの NAS のマウント」の前提条件。アプリ用フォルダは検証用フォルダにする | 要件の手順 1〜4 | 要件の期待される結果のとおり。テストが NAS に作ったファイルは、終わりに消す |
| `DS-TS-PRODUCTION-DELETE-RULES-E2E` | 本番環境がある環境は消せず、本番環境の削除は確認を求めること | 要件のシナリオ「本番環境の削除の規則」の前提条件 | 要件の手順 1〜5 | 要件の期待される結果のとおり。4 のあと、本番環境のコンテナ、ネットワーク、本番環境の保存領域のフォルダが無い |
| `DS-TS-OWNER-TRANSFER-WITH-GIT-CHECK-E2E` | 管理者が持ち主を変えられ、元の持ち主の秘密が残らず、新しい持ち主に知らせが届くこと | 要件のシナリオ「持ち主の変更」の前提条件。B の接続設定の Git の接続先は E2E の Git サーバー。C は Git の接続先もメールアドレスも登録していない | 要件の手順 1〜8。4 は X のコンテナの中で作業フォルダの直下の `.env` を読み、SMB 共有は B と A でテスト用のコンテナから接続して確かめる | 要件の期待される結果のとおり |
| `DS-TS-COMMON-SKILLS-GUIDE-PRODUCTION-E2E` | 共通のスキルに本番環境の運用の案内があること | 稼働中の環境がある | 環境のコンテナの中で、`/home/node/.claude/skills/` の共通のスキルの文書を読む | 本番環境の運用のスキルに、第 9 章の共通のスキルで決めた 9 つの見出しがあり、docker compose のスキルに本番の調整値を変数で書くことの案内がある |
| `DS-TS-ENVIRONMENT-CREATION-WITH-REPOSITORY-E2E` | リポジトリの URL を指定して環境を作ると、作業フォルダに clone され、claudecodeui のプロジェクトとして登録されていること | 要件のシナリオ「リポジトリを指定した環境の作成」の前提条件。Git の接続先は E2E の Git サーバー（ホスト名は `host.docker.internal`、アクセストークンはテスト用の値）。R は、テストが E2E の Git サーバーに既定のブランチ `main` の空のリポジトリとして作り、ファイルを 1 つ入れて push したもの | 要件の手順 1〜7。1 と 7 はブラウザで作る。3 は、環境の一覧画面の「開く」から環境の画面に入り、プロジェクトの一覧に `appx` が出ていることを画面で見て、続けて画面の中から claudecodeui のプロジェクトの一覧の API（`GET /api/projects`）で場所を、API キーの作成と会話の開始の API（`POST /api/agent`、場所は `/workspace/appx`）で会話を始められることを確かめる。4 と 7 は環境のコンテナの中でコマンドを実行する。5 と 6 は appx のコンテナの中で `applab` を実行する | 要件の期待される結果のとおり。2 は 3 分以内に稼働中になる。3 で `appx` のプロジェクトの場所が `/workspace/appx` で、会話の識別子が返る |
| `DS-TS-REPOSITORY-URL-ERRORS-E2E` | リポジトリの URL の誤りを断り、clone に失敗したら環境をエラーにして理由を出すこと | 要件のシナリオ「リポジトリの URL の誤り」の前提条件。P は、E2E の Git サーバーの、テスト用のアクセストークンでは読めない場所（`private-` で始まる名前）に作ったリポジトリ | 要件の手順 1〜5。1 と 3〜5 はブラウザ、2 は環境のコンテナの中で `applab env create` を実行する（そのための環境を 1 つ先に作る） | 要件の期待される結果のとおり。3 と 4 の理由は、一覧画面と詳細画面と `applab env show` の「エラー」の行の 3 か所で同じ |
| `DS-TS-APP-FOLDER-PERMISSIONS-E2E` | `/workspace` の直下には書き込めず、作業フォルダと worktree のフォルダには書き込め、worktree の未保管の変更も削除の前に知らせること | 要件のシナリオ「作業フォルダの書き込みの権限」の前提条件。appx の作業フォルダは E2E の Git サーバーのリポジトリを clone したもので、すべて push 済み | 要件の手順 1〜6。1 と 2 は環境のコンテナの中で環境の利用者としてコマンドを実行する。3 は、環境の画面に入り、画面の中から claudecodeui の worktree の作成の API（`POST /api/worktrees/create`。プロジェクトの識別子とブランチ名 `feature-a`）を呼ぶ。4 はテスト用のコンテナから SMB サーバーへ A で接続して一覧を取る。5 は環境のコンテナの中で worktree のファイルを書き換えてから、ブラウザで環境の一覧画面の削除を押す。6 は画面で停止と再開を行い、環境のコンテナの中で確かめる | 要件の期待される結果のとおり |
| `DS-TS-PUSH-REQUIRED-FOR-PRODUCTION-E2E` | リモートの既定のブランチに push していなければ本番環境を作れず、既定のブランチにあるコミットだけをリリースでき、前の版に戻すときは確かめないこと | 要件のシナリオ「push 済みでない本番環境の作成とリリース」の前提条件。H は E2E の Git サーバー。R はテストが作った既定のブランチ `main` の空のリポジトリ | 要件の手順 1〜10。`applab` は X のコンテナの中で実行する。環境の中からの push は、テストがアクセストークンの HTTP のヘッダーを付けた `git push` で行う（環境の起動スクリプトが書いた `git` の認証に頼らずに、テストが送るトークンを決めるため）。2 の H 以外のホストは `other.example.test`。6 と 7 の前に、本番の公開アプリと本番の `.env` の項目をそろえる。7 の「別の作業コピー」は、テストが E2E の Git サーバーのコンテナの中で作る。8 はブラウザで本番環境の詳細画面を開く。9 と 10 は、テストがサーバーの Docker で E2E の Git サーバーのコンテナを止め、終わったら起動し直す | 要件の期待される結果のとおり |
| `DS-TS-COMMON-SKILLS-GUIDE-APP-FOLDER-E2E` | 共通のスキルに、作業フォルダの使い方と、push してから本番に出すことの案内があること | 稼働中の環境がある | 環境のコンテナの中で、`/home/node/.claude/skills/` の共通のスキルの文書を読む | Git とマージリクエストのスキルに見出し「作業フォルダの使い方」があり、その中に 9-1 の共通のスキルで決めた 4 つの案内がある。本番環境の運用のスキルに見出し「本番環境を作る前とリリースの前に、リモートの既定のブランチへ push する」があり、その中に断られたときの直し方の 3 つ（`origin` を接続設定の Git のホストに置く、既定のブランチに push する、マージリクエストでマージしてからリリースする）がある |

セットを使うシナリオ（コマンドによる環境の操作、環境の画面の言語など）は、8-4 のテスト用のセットの `s1` と `s2` を使う。環境の画面に入る手順を持つシナリオ（環境の画面の言語、リポジトリを指定した環境の作成、作業フォルダの書き込みの権限など）では、どの環境も、入ると claudecodeui の先頭が開く。共通のスキルの案内のシナリオ（基盤の設定、本番環境の運用、作業フォルダの使い方）は、文書を `/home/node/.claude/skills/<スキル名>/SKILL.md`（`~/.agents/skills/` へのリンクの先）で読む。本番環境にリリースするシナリオは、下の「テスト用のアプリ」を使い、監視のシナリオで Web のプロセスを止める手順は、Web の待ち受けのプロセスを止める（止めるとコンテナも止まる）。

入れ子の Docker の作り直しのシナリオ（`DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`）は、NAS のマウントの追加を `applab nas add` で行う。

本番環境、中継、監視とメール、持ち主の変更、画面からの NAS のマウントのシナリオも、 `mock` と `real` の両方のモードで実行する。ただし NAS を使う手順は `real` モードだけで行う（NAS は模擬しない）。どのシナリオも、メールはテスト用のメールサーバー（Mailpit）で受け取り、Mailpit の API で確かめる。本番環境にリリースするアプリは、`e2e/apps/production-app/`（下の「テスト用のアプリ」）を、テストが環境の作業フォルダに置いてコミットしたもの。

本番環境を作るシナリオと、リリースを含むシナリオ（自動で前の版に戻す、本番環境の操作、本番の `.env` と上限、本番の調査の中継、監視とメール、本番環境の画面、本番環境の削除の規則、画面からの NAS のマウントのうち本番環境を使うもの）は、要件定義書の第 7 章の前書きのとおり、共通の準備で、持ち主の接続設定の Git の接続先を E2E の Git サーバーにし、E2E の Git サーバーに既定のブランチ `main` の空のリポジトリを作って作業フォルダの `origin` にし、「コミットする」を「コミットしてリモートの既定のブランチに push する」と読む。

シナリオの中の「作業フォルダ」は、環境の中の `/workspace/<環境の名前>` を指す（要件定義書 1-2 の「用語『作業フォルダ』の書き方」）。`applab` は作業フォルダで実行する。

テスト用のアプリ（`e2e/apps/production-app/`。対応表の対象外）は、compose のファイル、`.env.example`（`DB_PASSWORD`、`DB_MAX_CONNECTIONS`、`WEB_PORT`、`WEB_MEMORY`）、Web のイメージを作る Dockerfile、Web のシェルのスクリプトで作る。Web と DB のどちらも PostgreSQL の公式イメージ `postgres:16-alpine` を使い、Web の Dockerfile はそのイメージにスクリプトを写すだけにする（`apk add` などのパッケージの取得をしない。DB と同じイメージなので、本番環境の入れ子の Docker が取得するイメージは 1 つだけになる。設計の判断の記録 `.history/20261202-combinable-skill-sets/design_decisions.md`）。Web は、イメージに入っている busybox の `nc` を常駐の形（`-lk -e`）で `${WEB_PORT}` に待ち受けさせ、接続ごとにシェルのスクリプトで要求の 1 行目を読んで、`GET /` なら版の文字列と DB の一覧の HTML を、`GET /add?item=<名前>` なら DB に 1 件書いてから同じ HTML を、HTTP/1.0 の応答で返す。DB の読み書きは `psql`（`-h db -U postgres`、パスワードは `DB_PASSWORD`）で行い、表が無ければ作る。DB に届かないときは 503 を返す。版の文字列はスクリプトの中の 1 行に持ち、テストは版ごとにその行を書き換えてコミットする。待ち受けのプロセスはシェルの子として動かし、止めるとコンテナも止まるようにする（監視のシナリオで止めるため）。Web のサービスには再起動の指定を付けない。起動しない版は、Web の起動のコマンドを、すぐ終了するコマンドに変えてコミットしたもの。Web の起動のコマンドは、停止の合図（SIGTERM）を受けたらすぐ終わるようにする（受けないと Docker が 10 秒待ってから強制終了し、再起動に約 18 秒かかるため）。DB のサービスには `POSTGRES_INITDB_ARGS: --no-sync` を付け、初回の DB の作成でディスクへの書き込みの確定を待たない（本番環境の入れ子の Docker では初回の作成に約 50 秒かかり、`mock` モードの起動を待つ時間に収まらないため。付けると約 7 秒。テスト用のアプリだけの設定。2026-12-02 依頼者の承認）。

### 8-3. E2E の実行手段

ブラウザを自動で操作する道具は Playwright にする（承認日 2026-11-28）。

| 候補 | 評価 | 出典 URL | 確認日 |
|---|---|---|---|
| Playwright 1.65.2（Python 版）+ pytest 9.2.0 + pytest-playwright 0.10.0（採用） | バックエンドと同じ言語。複数の利用者の同時ログインを公式に想定。WebSocket に対応。公式イメージは amd64 と arm64 の両方 | https://pypi.org/pypi/playwright/json 、https://playwright.dev/python/docs/browser-contexts 、https://playwright.dev/python/docs/docker | 2026-11-28 |
| Selenium 4.54.0 + `selenium/standalone-chromium` | ブラウザーのコンテナが別に要る。1 コンテナの同時セッションは既定で 1 | https://pypi.org/pypi/selenium/json 、https://github.com/SeleniumHQ/docker-selenium/blob/trunk/README.md | 2026-11-28 |
| Cypress 16.4.0 | 同時に 2 つのブラウザーを操作できない。別のポートの画面は制約の多い書き方が要る | https://docs.cypress.io/app/references/trade-offs 、https://docs.cypress.io/api/commands/origin | 2026-11-28 |

- テスト用のコンテナは、公式イメージ `mcr.microsoft.com/playwright/python:v1.65.2-noble` に、同じ版の playwright、pytest、pytest-playwright、smbprotocol 1.17.0（SMB 共有の確認）、docker（コンテナの中のコマンドの実行と、基盤の起動し直し）を入れて作る。
- docker-compose に、テスト用のサービス `e2e` を、通常の起動では起動しないプロファイルで足す。テストのコード（`e2e/`）をマウントし、書き換えがすぐ反映されるようにする。サーバーの Docker のソケットを、このテスト用のコンテナにだけ渡す。
- プロファイル `mock` は、模擬の AI サーバーを起動する。プロファイル `real` は模擬のサーバーを起動しない。テスト用のセットは、両方のモードで、E2E の Git サーバー（`app-git`）に置く（8-4）。
- コマンドと Web API のシナリオ（`applab`、管理用のコマンド、公開鍵の配布）は、実際に実行して、標準出力、標準エラー出力、終了コード、応答を確かめる。`applab` は環境のコンテナの中で、環境の利用者（`node`）として、作業フォルダで実行する。ブラウザの言語は、Playwright のブラウザの文脈ごとの言語の指定で変える。
- docker-compose の `mock` と `real` の両方のプロファイルで、テスト用のメールサーバーのサービス `mailpit` を起動する。テストは、`http://mailpit:8025/api/v1/messages` で届いたメールを読み、シナリオの始めに `DELETE /api/v1/messages` で空にする。
- `docker --context prod` のシナリオは、環境のコンテナの中で、環境の利用者（`node`）として実行し、標準出力、標準エラー出力、終了コードを確かめる。
- docker-compose の `mock` と `real` の両方のプロファイルで、E2E のアプリのリポジトリを置く Git サーバーのサービス `app-git` を起動する。環境のコンテナは環境専用のネットワークにしか居ないので、`app-git` はサーバーのポート（`APP_GIT_PORT`、既定 18096）に公開し、環境の中からは `http://host.docker.internal:<APP_GIT_PORT>/git/<リポジトリの名前>.git` で届く（模擬の AI サーバーと同じ方式）。`e2e` は `app-git` の起動を待つ。
- テストは、`app-git` のコンテナの中で、サーバーと同じ利用者として `git init --bare --initial-branch=main` でリポジトリを作る。テスト用のアクセストークンでは読めないリポジトリは、名前を `private-` で始める。
- 認証なしのリポジトリは、テストが `app-git` のコンテナの中で、サーバーと同じ利用者として、名前を `public-` で始めて `git init --bare --initial-branch=main` で作り、そのリポジトリの設定で `http.receivepack` を真にする（認証の無い要求では、`git http-backend` は設定で許したときだけ push を受け付けるため。出典: https://git-scm.com/docs/git-http-backend 、確認日 2026-11-30）。
- テスト用のセットは、テストの始め（セッションの準備）に、テストが `app-git` のコンテナの中で、サーバーと同じ利用者として、8-4 のテスト用のセットの表のとおりにリポジトリを作る（既定のブランチ `main` の bare のリポジトリに、作業コピーから中身をコミットして push する）。基盤からは compose の中のサービス名で `http://app-git:8000/git/<リポジトリの名前>.git` に届く。
- `.env` のリンクの確かめは、環境の画面に入ったブラウザで、claudecodeui の会話の返事の中のリンクの要素を押して行う。ファイルの保存は、claudecodeui の編集の画面の保存の操作で行い、保存のあとの中身は環境のコンテナの中で読む。
- claudecodeui のプロジェクトの一覧と worktree の作成は、環境の画面に入ったブラウザのページの中から、画面のトークン（ブラウザの保存領域の `auth-token`）を付けて claudecodeui の API を呼んで確かめる。

### 8-4. E2E の実行コマンドと運用

`mock` モード（実装時と CI の必須ゴール）は、実行の道具で流す。既定は 1 つのプロジェクトで順番に流し、引数で数を指定したときだけ、compose のプロジェクトをその数だけ立て、テストのファイルを組に分けて同時に流す（承認日 2026-12-02。既定を 1 にしたのは 2026-12-02 の実測による）:

```
python3 e2e/run_mock_parallel.py
```

1 本だけ、または 1 つのファイルだけを流すときは、1 つのプロジェクトで実行する（`docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`）。`real` モードは 1 つのプロジェクトで順番に流す（NAS と Ollama を同時に使わないため）。

同時に流す実行の道具（`e2e/run_mock_parallel.py`。テストを実行するマシンで、Python の標準ライブラリだけで動かす。対応表の対象外）:

| 手順 | 内容 |
|---|---|
| 1 | 引数 `--projects <数>` を読む（既定 1、1〜4 の整数。範囲の外なら使い方を出して終了コード 2）。`-k` などの pytest の引数は受け取らない（全件を流すための道具） |
| 2 | プロジェクトごとの値を決める。1 つ目は、既存のプロジェクト名 `applab-e2e` と `e2e/env.mock` をそのまま使う。k 番目（k は 2 から）は、プロジェクト名を `applab-e2e-<k>` にし、`e2e/env.mock` を写した `.e2e-runs/env.mock-<k>` を作って、次の値だけを書き換える: `PUBLIC_PORT`、`APP_PORT_START`、`APP_PORT_END`、`ENV_PORT_START`、`ENV_PORT_END`、`SMB_PORT`、`MOCK_AI_PORT`、`APP_GIT_PORT` は `e2e/env.mock` の値に `(k − 1) × 100` を足す。`ENV_SUBNET_BASE` と `PROD_SUBNET_BASE` は、2 つ目の数を `e2e/env.mock` の値から `2 × (k − 1)` だけ増やす。`CONFIG_DIR` は `./.e2e-config-<k>`。`SKILL_SET_TOKEN_ENV_FILE` はその env のファイル自身。`.e2e-runs/` と `.e2e-config-*/` は Git の管理外にする |
| 3 | テストのファイル（`e2e/test_*.py`）を、前回の実測の時間で組に分ける。時間は、`e2e/results/` の `mock` モードの結果（`e2e.xml` と `e2e-mock-*.xml`）の `testcase` の時間を、テストのファイルごとに足したもの。結果に無いファイルは 300 秒とみなす。時間の長い順に、そのときの合計が最も短い組へ入れる |
| 4 | 前回の `mock` モードの結果（`e2e/results/e2e.xml` と `e2e/results/e2e-mock-*.xml`）を消す（既存の `mock` モードのコマンドが `e2e.xml` を上書きしていたのと同じ扱い）。`real` モードの結果（`e2e-real-*.xml`）は消さない |
| 5 | プロジェクトごとに、順番に `docker compose -p <名前> --env-file <env のファイル> --profile mock build` を実行する（イメージは同じ中身なので、2 つ目からは手元の層を使う） |
| 6 | プロジェクトごとに同時に、`docker compose -p <名前> --env-file <env のファイル> --profile mock run --rm e2e pytest <組のファイル> -m "not real_only" -p no:cacheprovider --junitxml=e2e/results/e2e-mock-<k>.xml` を実行する（`e2e/` は全プロジェクトで共有するので、pytest の覚え書き（`e2e/.pytest_cache/`）を書かせない）。出力はプロジェクトごとに `.e2e-runs/output-<k>.log` に書き、開始と終了と結果の 1 行を標準出力に出す |
| 7 | すべての組が終わったら、プロジェクトごとに `docker compose -p <名前> --env-file <env のファイル> --profile mock down` を実行する（保存領域は残す。次の実行の始めにテストが消す）。どれかの組の pytest の終了コードが 0 でなければ、終了コード 1。すべて 0 なら 0 |

受け入れ判定（`scripts/isdd/check.sh`）は `e2e/results/*.xml` をすべて読むので、組ごとの結果のファイルを 1 つにまとめなくてよい。

`real` モード（手動で実行する）:

```
docker compose -p applab-e2e --env-file .env --env-file e2e/env.real --profile real run --rm e2e pytest e2e --junitxml=e2e/results/e2e.xml
```

- テスト資産は `e2e/` に置く。結果は JUnit XML で `e2e/results/` に出す（git の管理外）。テストの実行系は pytest で、受け入れ判定は関数単位で照合する。
- `real_only` の印を付けたテスト（NAS を使う 2 つのシナリオと、画面からの NAS のマウントのシナリオのテスト関数と、本番環境の画面のシナリオの NAS のマウントの手順のテスト関数）は、`mock` モードでは選ばない（スキップにはしない）。これらのテスト関数と、それが確かめる要件は、`real` モードを実行するまで受け入れ判定で「未実行」と出る。
- `real` モードの前提: `.env` に NAS の接続先があること（テスト用のセットは E2E の Git サーバーに置くので、セットのリポジトリは要らない）。AI の接続先を指定できる環境（LiteLLM プロキシ）が無い場合は、テストの前に、テスト用の利用者の環境で月額契約のログインを人が行う。開発用の Mac では、macOS の「ローカルネットワーク」で OrbStack を許可する。
- `real` モードの既知の未達（2026-12-03）: `DS-TS-DOTENV-LINK-GUIDE-E2E` の手順 2（AI に「.env を見たい」と頼むと `.env` のリンクを出す）は、この Mac の Ollama の `qwen3:4b` では満たされない（AI が共通のスキル platform-settings を読まず、リンクを出さない。`mock` モードは合格）。依頼者の承認を得て未達として記録し、社内の LiteLLM の接続先で後日確かめる（`.history/BACKLOG.md`）。
- テスト環境は、本番と同じ docker-compose の定義を、別のプロジェクト名（`applab-e2e`）と別のポートと別の保存領域で起動する。値は `e2e/env.mock` と `e2e/env.real` に書く（接続先と認証情報は書かない）。テストが使う URL は、compose の中のサービス名で書く。2 つのファイルでは、本番環境用のアドレスの範囲（`PROD_SUBNET_BASE`）を、E2E の環境用の範囲と開発用の基盤の範囲のどちらにも重ならない範囲にする（既定の範囲は E2E の環境用の範囲と同じため）。公開用のポートの範囲は 50 個、環境の画面用のポートの範囲は 100 個にする（本番環境のシナリオで、全件の実行の中で作る環境の数が増えるため）。通知のメールの設定（`SMTP_HOST` など）は `mailpit` に向け、`SMTP_TLS_VERIFY` を `false` にする。
- テストは、始めに前回のテストが残した環境と本番環境のコンテナ、ネットワーク、保存領域を消し、終わりにも自分が作ったものを消す。
- `mailpit` のサービスは `mock` と `real` のプロファイルに入るので、同じコマンドで起動する。
- 監視とメールのシナリオは、`real` モードでは要件の待ち時間（合わせて 20 分）をそのまま待つ。`mock` モードでは 10 分の 1 にする（下の「E2E の時間を縮めるテストの設計」）。
- リポジトリの clone と push を含む 5 本のシナリオで、全件の実行時間は 5〜10 分ほど長くなる。
- `e2e/env.mock` と `e2e/env.real` には接続先と認証情報を書かない。E2E の Git サーバーのアクセストークンは、テストのたびに作って消す使い捨ての Git サーバーの固定の値で、テストのコードと `e2e/git-server/` に置く。

モックの方式（承認日は、表に書いたもののほかは 2026-11-28）:

| DS-ID | 連携先 | 方式 | 理由 | 置き場所と内容 |
|---|---|---|---|---|
| `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK` | AI の接続先（基盤の外部連携ではない。環境の中の Claude Code の接続先） | 既存のとおり（ローカル HTTP サーバー。claudecodeui は本物を動かし、AI の接続先だけを模擬する）。加えて、会話の要求の最後の利用者の発言に `/workspace/<名前>/.env` の形のパスがあれば、返事の文章を `[.env](/workspace/<名前>/.env)`（最初に見つけたパス）にする | 改変しない本物の claudecodeui で、環境の画面のログインの省略と、会話の返事のリンクから `.env` を開いて保存できることを `mock` モードで確かめるため。模擬の AI は自動モードの判定を返さないので、接続先を指定した環境の自動モードのシナリオの接続先にも使う | `external/claudecodeui/mock/`。FastAPI で作り、AI の API の会話の要求に、決まった文章の返事（パスがあればリンクの返事）を、逐次の形式とまとめての形式の両方で返す。compose のサービス `mock-ai` として動かし、サーバーのポートに公開して、環境からは `host.docker.internal` で届く |
| `DS-TS-E2E-SKILL-SET-REPOSITORIES` | セットのリポジトリ | E2E の Git サーバー（`app-git`。git 標準の配信機能。既存のサーバーをそのまま使う）に、テストが始めに作るテスト用のセットのリポジトリ | 新しいセットの形（直下の `skills/` だけ）と、組み合わせの規則（グループ、形の誤り、名前の重複）を、両方のモードで同じセットで確かめるため。新しい版の追加とアクセストークンの確かめも、E2E の Git サーバーの push と Basic 認証で行える | `e2e/conftest.py`（セッションの準備）が下のテスト用のセットの表のとおりに作る。設定ファイルの基準の設定に、表の順でセットを並べる。名前が `public-` で始まるリポジトリは認証なしで読め、`set-private` はテスト用のアクセストークンを求める（E2E の Git サーバーの既存の決まり）。リポジトリはコンテナを消すと消える |
| `DS-TS-MOCK-MAIL-SERVER` | 社内のメール中継サーバー | 既存のモックサーバーツール。Mailpit（`axllent/mailpit:v1.34.0`）を、STARTTLS を必須にし（自己署名の証明書を起動の設定で作る）、どのユーザー名とパスワードも受け付ける設定で動かす（承認日 2026-11-30） | 開発用の Mac から社内のメールサーバーに届かない。受け取ったメールを API で読め、止めて送れないときも作れる | `external/mail/mock/mailpit.env`（Mailpit の起動の設定。`MP_SMTP_REQUIRE_STARTTLS`、`MP_SMTP_AUTH_ACCEPT_ANY`、`MP_SMTP_TLS_CERT` と `MP_SMTP_TLS_KEY` に `sans:mailpit`）。compose のサービス `mailpit` が `env_file` で読む。`e2e/mocks/mail` からシンボリックリンクで参照する。基盤は `e2e/env.mock` と `e2e/env.real` の `SMTP_HOST=mailpit`、`SMTP_PORT=1025`、`SMTP_TLS_VERIFY=false` で送る（ユーザー名とパスワードはテスト用の固定の値） |
| `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES` | アプリのリポジトリの Git のホスト（環境の中の `git` の接続先。基盤の外部連携ではない） | git 標準の配信機能（`git http-backend`）を lighttpd の CGI で動かすローカルの Git サーバー。Basic 認証でアクセストークンを確かめる（承認日 2026-11-30）。加えて、名前が `public-` で始まるリポジトリは認証を求めない | push とリモートの既定のブランチの扱いが git そのものなので、GitLab や GitHub と同じ動きになる。認証の失敗も両方のモードで確かめられる。トークンなしの clone と push 済みの確かめ（認証の要らない Git サーバーや公開リポジトリだけを使う人の使い方）も、両方のモードで確かめられる | `e2e/git-server/`（`alpine:3.22` に `git`、`git-daemon`、`lighttpd` を入れたイメージ、lighttpd の設定、起動スクリプト、Basic 認証の利用者の一覧）。`/git/public-` で始まる要求は Basic 認証を求めずに `git http-backend` に渡す。`public-` のリポジトリへの push は、そのリポジトリの設定の `http.receivepack` が真のときだけ受け付ける（テストが作るときに設定する）。ほかの `/git/` の下の要求には Basic 認証を求め、利用者 `oauth2` とテスト用のアクセストークンの組を通す。`/git/private-` で始まるリポジトリは、別の利用者だけを通す（テスト用のアクセストークンでは 401 になる）。認証した要求では `git http-backend` が push を受け付ける（`REMOTE_USER` があるとき `http.receivepack` が既定で有効になるため。出典: https://git-scm.com/docs/git-http-backend 、確認日 2026-11-30）。リポジトリは `/srv/git` に置き、コンテナを消すと消える。compose のサービス `app-git` として動かす |

テスト用のセット（設定ファイルの基準の設定に、この順で並べる。「リポジトリ」は E2E の Git サーバーのリポジトリの名前）:

| セットの名前 | リポジトリ | グループ | 中身 | 使うシナリオ |
|---|---|---|---|---|
| `s1` | `public-set-s1` | なし | `skills/s1-a/SKILL.md`、`skills/s1-b/SKILL.md`、`README.md` | セットを選んだ環境の作成（S1）、セットを使うほかのシナリオ |
| `s2` | `public-set-s2` | なし | `skills/s2-a/SKILL.md` | セットを選んだ環境の作成（S2）、セットを使うほかのシナリオ |
| `t1` | `public-set-t1` | なし | `skills/t1-a/SKILL.md` | 連絡とセットの新しい版（T1） |
| `t2` | `public-set-t2` | なし | `skills/t2-a/SKILL.md`（新しい版は `skills/t2-a/` の中のファイルを書き換えて足す） | 連絡とセットの新しい版（T2） |
| `isdd` | `public-set-isdd` | `AI開発フロー` | `skills/isdd-a/SKILL.md` | セットの組み合わせの規則 |
| `ai-dlc` | `public-set-ai-dlc` | `AI開発フロー` | `skills/ai-dlc-a/SKILL.md` | セットの組み合わせの規則 |
| `guide` | `public-set-guide` | なし | `skills/g-a/SKILL.md` | セットの組み合わせの規則 |
| `dup` | `public-set-dup` | なし | `skills/g-a/SKILL.md` | セットの組み合わせの規則 |
| `common-dup` | `public-set-common-dup` | なし | `skills/nas-mount/SKILL.md`（共通のスキルと同じ名前） | セットの組み合わせの規則 |
| `bad` | `public-set-bad` | なし | `skills/b-a/SKILL.md`、`CLAUDE.md` | セットの組み合わせの規則 |
| `private-set` | `set-private` | なし | `skills/p-a/SKILL.md`（設定の `token_env` は `E2E_SET_TOKEN`。値は E2E の Git サーバーのテスト用のアクセストークン） | 環境の作成のエラー（G） |
| `broken` | `public-set-missing`（作らない） | なし | 無い（取得に失敗する） | 環境の作成のエラー（F） |

`E2E_SET_TOKEN` の値は、`e2e/env.mock` と `e2e/env.real` に、E2E の Git サーバーのテスト用のアクセストークン（テストのたびに作って消す Git サーバーの固定の値。既存の扱い）を書く。`real` モードも E2E の Git サーバーのテスト用のセットを使うので、E2E は `.env` の `E2E_SET_REPOSITORY_URL` を読まなくなる。

E2E の時間を縮めるテストの設計（要件は変えない）:

| 項目 | 内容 |
|---|---|
| 監視とメールの待ち時間 | `mock` モードでは、テストが書く設定ファイル（基準の設定）に、監視の間隔 6 秒と通知のメールの送り直しの待ち時間 6 秒を書く（9-2。要件の 60 秒の 10 分の 1）。監視とメールのシナリオの手順の待ち時間も 10 分の 1 にする（8-2）。`real` モードの基準の設定には書かない（要件の値） |
| 起動を待つ時間の単位 | `mock` モードでは、基準の設定に起動を待つ時間の単位 30 秒を書く。起動しない版を確かめるシナリオの待ち時間を「分 × 単位」にする（8-2）。`real` モードでは書かない |
| 全件の最後の後片付け | テストの始めと終わりの後片付け（`e2e/conftest.py` のセッションの準備と片付け）で、環境と本番環境のコンテナの削除、ネットワークの切り離しと削除、NAS のマウントの保存領域の削除を、それぞれスレッドで同時に行う（同時に 8 つまで。前回の実測でネットワークの削除が 1 個約 7 秒、コンテナが約 2.5 秒で、全件で約 437 秒かかっていた）。種類の順（コンテナ、ネットワーク、保存領域）は変えない。どれかが失敗したら、既存のとおりその場で失敗にする |
| テスト用のアプリ | 8-2 の「テスト用のアプリ」のとおり作り直す（本番環境を作るたびの取得と作成の約 140 秒、全件で約 11 回を縮める） |
| 同時に流す | 上の実行の道具 |

時間の実測: `mock` モードの全件は、1 つのプロジェクトで 93〜100 分（2026-12-02。この変更の前は 116〜117 分）。

Docker は模擬せず、どちらのモードでもテストを実行するマシンの本物の Docker を使う（基盤の役割がコンテナを動かすことで、模擬では確かめられないため）。NAS は模擬しない。

実装時と CI の必須ゴールは、`mock` モードの E2E の全件通過である。`real` モードは手動の実行だけを必須にする。テストが失敗したら、修正と再実行を繰り返し、全件が成功するまで続ける。

### 8-5. テスト以外で確かめる要件

| RQ-ID | 確認方法 | 確認結果 | 確認日 |
|---|---|---|---|
| `RQ-NF-INTERNAL-NETWORK-ONLY` | 本番のサーバーで、ポートを公開するアドレスが社内ネットワーク側のアドレスになっていること（`BIND_ADDRESS`）を、コンテナの一覧のポートの表示で見る | 未確認 | ― |
| `RQ-NF-CONCURRENT-USERS-5` | 本番のサーバーで、5 人が同時に環境を 1 つずつ稼働させ、どの環境の画面も開けて操作できることを見る。サーバーのメモリが「環境 1 つの上限 × 同時に稼働する数」より大きいことを確かめる | 未確認 | ― |
| `RQ-NF-AVAILABILITY-NOT-REQUIRED` | 設計書に、冗長化などの可用性のための構成が無いことを読んで確かめる | 確認済み（2-1 と 9-1 のサービスは 1 組だけで、9-3 に冗長化をしないと書いてある） | 2026-11-28 |
| `RQ-NF-MIGRATION-NOT-REQUIRED` | 設計書に、ほかのシステムからのデータの移行の手順が無く、基盤を初めて動かすときは空の DB から始まることを読んで確かめる | 確認済み（9-1 の初期化は、DB のファイルが無ければ空のテーブルを作る。旧い形の DB は移し替えずに起動を止める。ほかのシステムからの移行の手順は無い） | 2026-12-02 |
| `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` | 設計書に、環境ごとに 1 つのセットを記録した既存のデータを新しい形へ移す処理が無いことを読んで確かめる。セットを組み合わせる変更を開発用の基盤に入れるときに、9-1 の「セットを組み合わせる変更のための作り直し」を、消すものの中身を依頼者に示して承認を得てから行い、基盤の環境の一覧が空で、新しく作った環境の一覧にセットの名前が並ぶことを見る | 未確認（設計書には移し替えが無く、旧い形の DB では起動しないことを確かめた。2026-12-03 に、消すものの中身を依頼者に示して承認を得て、開発用の基盤の作り直し（DB と 4 つの状態の保存領域を消し、`docker compose up -d --build` で起動）を行い、基盤が起動して最初の管理者が作られたことを確かめた。新しく作った環境の一覧にセットの名前が並ぶことは、依頼者がログインして接続設定を登録し、環境を作ってから確かめる） | ― |
| `RQ-NF-AUDIT-TRAIL-NOT-REQUIRED` | 設計書に監査ログが無く、出すのが動作ログとエラーログだけであることを読んで確かめる | 確認済み（6-4 に監査ログは無いと書いてあり、第 10 章のログは動作ログとエラーログだけ） | 2026-11-28 |
| `RQ-NF-HTTPS-IN-PRODUCTION` | 本番のサーバーで証明書を設定し、基盤の画面、公開アプリ、環境の画面の URL が HTTPS で開け、HTTP では開けないことを見る | 未確認 | ― |
| `RQ-NF-MAC-AND-LINUX` | 開発用の Mac（OrbStack）と本番の Linux サーバーの両方で、E2E の `mock` モードが全件通ることを見る | 未確認 | ― |
| `RQ-OP-CONFIRM-MAIL-ON-SERVER` | 本番の Linux サーバーで基盤を動かし始めるときに、サーバーを管理する人が `.env` に社内のメール中継サーバーの設定を書き、`docker compose exec applab python -m applab.cli send-test-mail <自分のメールアドレス>` を実行して、「送りました」と出て、メールが届くことを見る。証明書を確かめられないと出たら、社内の証明書の発行元のファイルを `SMTP_CA_FILE` に設定して実行し直す | 未確認 | ― |
| `RQ-OP-PRODUCTION-DATA-BACKUP` | サーバーを管理する人が、サーバーのバックアップの対象に本番環境の保存領域（`applab-prod-state`）を入れたことを、バックアップの設定で見る。README に対象の保存領域が 5 つと書いてあることを読む | 未確認 | ― |
| `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS` | 設計書に、作業フォルダが `/workspace` そのものにある既存の環境を新しい置き方へ移す処理が無いことを読んで確かめる。作業フォルダの置き方を変える基盤の更新を入れるときに、開発用の基盤で 9-1 の「作業フォルダの置き方の変更のための作り直し」の手順を行い、基盤の環境の一覧が空で、新しく作った環境の作業フォルダが `/workspace/<環境の名前>` にあることを見る | 未確認（2026-12-01 01:50 に開発用の基盤で作り直しの手順を行い、基盤の環境の一覧が空になったことまでを見た。新しく作った環境の作業フォルダの場所はまだ見ていない） | ― |

## 9. 運用設計

### 9-1. 起動と構成

| DS-ID | 設計要素 | 内容 |
|---|---|---|
| `DS-OP-COMPOSE-STACK-WITHOUT-MOCK-GIT` | docker-compose の定義（`compose.yaml`） | サービスは `caddy`、`applab`（基盤）、`samba` の 3 つ。どれも再起動の方針を「止めない限り常に再起動」にし、`docker compose up -d` の 1 つのコマンドで起動する。サーバーの再起動のあとは Docker が 3 つのサービスと、稼働中だった環境と本番環境のコンテナを自動で起動する。環境のイメージは、ビルド専用のサービス `environment-image` で作る。本番環境のイメージは、ビルド専用のサービス `production-image` で作る（`production/` をビルドし、`{スタックの名前}-production:latest` にする。`applab` はこれの完了を待つ）。保存領域は、基盤のデータ（`applab-data`）、作業フォルダ（`applab-workspaces`）、環境の状態（`applab-env-state`）、SMB サーバーの状態（`applab-samba-state`）、本番環境（`applab-prod-state`。`applab` の `/volumes/prod-state` にマウントする）の 5 つ。基盤のコンテナにだけ、サーバーの Docker のソケットを渡す。`applab` に、本番環境のイメージと保存領域の名前、`PROD_SUBNET_BASE`、メールの設定（9-2）を渡し、`SMTP_CA_FILE` があればそのファイルを読み取りだけでマウントする。公開用のポートの範囲の既定は 20000〜20999（`caddy` と `applab` の両方）。中継のポート 2375 はサーバーに公開しない。冗長化はしない（可用性の要求が無いため）。テスト用のサービス（`unit`、`e2e`、`mock-ai`、`mailpit`、`app-git`。模擬の Git サーバー `mock-git` は置かない）は、通常は起動しないプロファイルに置く（`mailpit` と `app-git` はプロファイル `mock` と `real`。`e2e` はこれらを待つ）。`app-git` は `e2e/git-server/` をビルドし、`0.0.0.0:${APP_GIT_PORT:-18096}` を中の 8000 に公開する |
| `DS-OP-NETWORK-BINDING` | ポートの公開 | `caddy` が、基盤の画面用のポート、公開アプリ用のポートの範囲、環境の画面用のポートの範囲を、`samba` が SMB 用のポートを、設定のアドレス（`BIND_ADDRESS`）に公開する。本番では社内ネットワーク側のアドレスを指定する |
| `DS-OP-CADDY-CONFIGURATION` | Caddy の設定（`caddy/`） | 公式イメージに起動スクリプトを足したイメージ。起動のとき、環境変数のポートの範囲と証明書の設定から、設定ファイルを生成する。基盤を呼ぶ名前は、基盤用のネットワークにしか無い別名（`applab-core`）にする（基盤は環境ごとの専用ネットワークにも参加するので、サービス名で呼ぶと、削除された環境のネットワーク側のアドレスに中継して失敗することがある）。基盤の画面用のポートは、`/gate` と `/internal` に 404 を返し、ほかを基盤へ中継する。公開アプリ用のポートは、基盤の判定（受けたポート番号をヘッダーで渡す）のあと、基盤のクッキーと送り先のヘッダーを取り除き、基盤が返した送り先へ中継する。中継に失敗したら「アプリは現在動いていません」を返す。環境の画面用のポートは、基盤の判定のあと、入るためのページは基盤へ、先頭のページで「入った」クッキーが無い通信は入るためのページへ移し、ほかは基盤のクッキーを取り除いて基盤が返した送り先へ中継する。実行中に設定を変えない |
| `DS-OP-TLS-CONFIGURATION` | HTTPS の設定 | 証明書と秘密鍵のファイル（`TLS_CERT_FILE`、`TLS_KEY_FILE`）を設定すると、Caddy がすべてのポートを HTTPS で待ち受け、基盤はクッキーに HTTPS だけで送る指定を付け、表示する URL を `https://` にする。設定しなければ HTTP で待ち受ける（開発用） |
| `DS-OP-ENVIRONMENT-IMAGE-WITH-APP-FOLDER` | 環境のイメージ（`environment/Dockerfile`） | `node:22-bookworm` に、公開されている配布物の claudecodeui（npm パッケージ、版は 1.37.11 に固定）、Claude Code、`git`、`gh`、`glab`、Docker Engine と compose のプラグイン、Python 3、`applab` コマンド（`environment/tools/` の 2 つのファイルを `/usr/local/lib/applab/` に置き、起動用のスクリプトを `/usr/local/bin/applab` に置く）、起動スクリプト、確認用のスクリプトを入れる。`nas-mount` は入れない。claudecodeui のファイルは書き換えない。環境の利用者（番号 1000）を Docker を使えるグループに入れる。`/workspace` は root の持ち物、権限 0755 で作る（環境の利用者は書き込めない）。環境変数 `WORKSPACES_ROOT=/workspace` と作業ディレクトリ `/workspace` を設定する |
| `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-OPTIONAL-GIT-TOKEN` | 環境の起動スクリプト（`environment/scripts/`） | コンテナの起動のたびに、次を順に行う。環境専用のネットワークの外と、そのネットワークのゲートウェイのアドレスからの新しい接続を捨てる設定を入れる（入れ子の Docker が公開したポートへの転送にも効く段で判定する）。Git の名前とメールアドレスがあれば設定する。続けて、前の起動で書いた `git` の認証のファイル（`~/.git-credentials`）、`gh` のログインの設定（`~/.config/gh/hosts.yml`）、`glab` のログインの設定（`~/.config/glab-cli/config.yml`）を消し、`git config --global --unset-all credential.helper` で `credential.helper` の設定を外す（設定が無くて失敗しても先へ進む）。Git の種類、ホスト名（基盤が渡す値。種類が GitHub なら `github.com`）、アクセストークンのどれかが空なら、ここで Git の認証の設定を終える（トークンが無ければ認証を作らない）。3 つがあれば、`credential.helper` を `store` にし、`~/.git-credentials` に `https://oauth2:<URL 用に符号化したトークン>@<ホスト名>` と `http://oauth2:<URL 用に符号化したトークン>@<ホスト名>` の 2 行を書き（持ち主は環境の利用者、権限は 0600）、種類が GitHub なら `gh` の、GitLab なら `glab` のログインの設定を、そのホスト名とトークンで書く。入れ子の Docker を起動し、30 秒以内に使えるようになったかを結果のファイルに書く（失敗しても先へ進む）。続けて、環境の利用者で、4-2 の「環境の中の Docker のコンテキスト」を行う（失敗しても先へ進む）。最後に、作業フォルダ（環境変数 `APPLAB_APP_DIR`。無ければ `/workspace`）に移ってから、環境の利用者で claudecodeui を `WORKSPACES_ROOT=/workspace` でポート 3001 で起動する。プロジェクトとして開けるフォルダは `/workspace` の下（作業フォルダと worktree のフォルダ）に限る |
| `DS-OP-UNSAVED-CHECK-SCRIPT-WITH-WORKTREES` | 削除の前の確認用のスクリプト（`environment/scripts/`） | 引数は作業フォルダと worktree のフォルダ（省けば作業フォルダは `/workspace`、worktree のフォルダは調べない）。作業フォルダは、作業フォルダそのものと、その直下のフォルダを 1 つずつ調べる。Git で管理していて、コミットしていない変更が無く、リモートに無いコミットも無いフォルダは「保管済み」とする。空のフォルダも「保管済み」とする。続けて、worktree のフォルダの直下のものを 1 つずつ調べる。空のフォルダは「保管済み」。`git status --porcelain` の出力が空で、リモートに無いコミットも無い Git の作業ツリーのフォルダは「保管済み」。ファイルと、それ以外のフォルダは「保管していない」。worktree のフォルダが無ければ飛ばす。1 つでも保管済みでないものがあれば `unsaved`、無ければ `clean` と出す |
| `DS-OP-COMMON-SKILLS-WITH-DOTENV-LINK-GUIDE` | 共通のスキル（`environment/common-skills/`） | 6 つのスキルの文書を基盤のイメージに入れる（スキルの数は変わらない）。環境には、4-2 の「スキルの置き方」で `~/.agents/skills/<スキル名>/` に置き、`~/.claude/skills/<スキル名>` からリンクする。どの文書にも「選択肢を並べて選ばせる機能は使わず、文章で質問する」の指示を書かない（2026-12-02 に、自動モードでも claudecodeui の画面に選択肢が出て、答えが AI に届くことを確かめた）。どの文書も Agent Skills の公開の仕様の形（`SKILL.md` の先頭に `name` と `description`）のまま、Claude Code に限った書き方（`~/.claude/` の場所を前提にした案内など）をしない。中身は下の表 |
| `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | SMB サーバーのイメージ（`samba/`） | Debian 13 に samba パッケージを入れる。共有の定義は Samba の登録簿（実行中に足せる方式）で持つ。匿名の接続を許さない。環境の利用者と同じ番号の利用者を入れておく。全体の設定（`smb.conf` の `[global]`）に `veto files = /.env/` を書き、すべての共有で、名前が `.env` のファイルとフォルダを、一覧に出さず、開けず、作れないようにする（共有ごとの設定の既定になるので、作成済みの環境の共有にも、SMB サーバーを起動し直した時点で効く。出典: https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html の `veto files`、確認日 2026-11-29）。共有ごとの設定では `veto files` を書かない（全体の設定が上書きされるため） |
| `DS-OP-DATABASE-INITIALIZATION-WITH-OLD-SCHEMA-CHECK` | 初期化 | 基盤の起動のとき、DB のファイルが無ければ空のテーブルを作る（何も移さない）。あれば、テーブルを作る前に、`environments` テーブルがあり `set_name` の列を持つ（この変更より前の形）かを確かめ、持っていれば、エラーログに「DB の形が旧い形です。README の『セットを組み合わせる変更のための作り直し』の手順で基盤のデータを消してから起動してください」を出して起動を止める（DB を書き換えない）。旧い形でなければ、無いテーブルを作る。旧い形からの移し替え（本番環境の参照、接続設定の制約、最初の会話の列）は行わない（セットを組み合わせる変更より前の DB はどれも旧い形の環境のテーブルを持ち、作り直しで消すため）。続けて、署名の鍵のファイル、最初の管理者、起動時の整合（環境と本番環境）を行う |
| `DS-OP-RESET-FOR-COMBINABLE-SKILL-SETS` | セットを組み合わせる変更のための作り直し | セットを組み合わせる変更（2026-12）を入れるときに 1 回だけ、サーバーを管理する人が行う。環境ごとに 1 つのセットを記録した既存のデータと、作成済みの環境と本番環境を新しい形へ移さない（要件）。手順は、作業フォルダの置き方の変更のための作り直し（この表の `DS-OP-RESET-FOR-APP-FOLDER-LAYOUT`）の (1)〜(5) と同じで、その前に (0) を足す。(0) 消すもの（環境と本番環境の一覧（持ち主、名前、状態）、5 つの保存領域の名前と大きさ、基盤のデータの中の DB）を依頼者に示し、消してよいかの承認を得る。承認が無ければ行わない。(1) 作業フォルダに残したいものがあれば、持ち主が先にリモートへ push する。(2) `docker compose down`。(3) スタックの名前で始まる環境と本番環境のコンテナ、そのネットワーク、NAS のマウントの保存領域を消す。(4) 5 つの保存領域を消す（残したいファイルがあれば先に取り出す）。(5) `docker compose up -d --build` で起動し、最初の管理者でログインし、利用者と接続設定と環境を作り直す。セットのリポジトリは、新しい形（直下の `skills/` と `README.md` だけ）にしてから使う（isdd のセットは `sets/isdd/publish.sh` で作り直す）。手順は README に書く。開発用の基盤で行う（2026-12-03 に、依頼者の承認を得て行った）。本番のサーバーはまだ動かしていないので、本番のサーバーでは行わない |
| `DS-OP-ADMIN-CLEANUP-PROCEDURE` | 使われなくなった環境の片付け | サーバーを管理する人が、`docker compose exec applab python -m applab.cli list` で一覧を見て、`stop` か `delete` を実行する。入れ子の Docker のイメージの片付けは、環境のコンテナの中で Docker の片付けのコマンドを実行する。手順は README に書く |
| `DS-OP-SETTINGS-FILE-OPERATION` | 設定の変更 | セット、上限、既定値、連絡を変えるときは、`config/settings.yaml` を書き換えて `docker compose restart applab` を実行する。ポートの範囲、ホスト名、NAS の接続先、メールサーバーの設定を変えるときは、`.env` を書き換えて `docker compose up -d` を実行する。画面は設けない |
| `DS-OP-README-WITH-COMBINED-SETS` | README | 起動方法、最初の管理者でのログイン、設定の変更（セットのグループと、テストだけで変える 3 つの秒数の項目（本番では変えない）を含む）、片付け、テストの実行方法、本番環境の使い方、通知のメールの設定と確認（8-5）、5 つの保存領域のバックアップ、本番環境の障害対応（第 10 章の表のとおり）、作業フォルダの置き方（`/workspace/<環境の名前>` と worktree のフォルダ）、環境の作成でリポジトリの URL を指定できること、接続設定の Git（GitHub ではホスト名を入れない、アクセストークンは任意で消せる）、本番環境の作成とリリースの前にリモートの既定のブランチへ push すること、「作業フォルダの置き方の変更のための作り直し」と「セットを組み合わせる変更のための作り直し」の手順を `README.md` に書く。セットの説明は、Git リポジトリの直下の `skills/<スキル名>/` だけを持つスキルの詰め合わせ（ほかに置けるのは `README.md` だけ）で、環境を作るときに 0 個以上選べること、設定ファイルのグループで同じグループのセットを 1 つだけにできること、取り込んだスキルは環境の利用者の `~/.agents/skills/` に置かれ `~/.claude/skills/` からリンクされること（Claude Code と Codex などが読める）、形の誤りと共通のスキルや選んだセットどうしの名前の重複は環境のエラーになることを書く。「AI でセットを作る」の手順は、新しいセットの形に合わせ、配置されたスキルを確かめる手順にする。「開く」は、いつも claudecodeui の先頭が開くと書く。秘密を `.env` に書くときは、AI に「.env を見たい」と頼めば会話にリンクが出て、claudecodeui で開いて書けること（ファイルの一覧には出ない）を書く。AI の接続方式が「接続先を指定」の環境では、自動モードの判定を Claude Code 自身が行い、判定の要求も接続先を通るので利用料が増えることと、個人設定で登録したモデルが claudecodeui の会話でも使われることを書く。テストの実行方法の `mock` モードの全件は `python3 e2e/run_mock_parallel.py` で、`--projects <数>` で同時に流せること（この Mac の OrbStack では 2 つ同時に流すと Docker がコンテナを止められない失敗が出て、時間もほとんど縮まないので、既定の 1 を使う）と、1 本だけを流すときのコマンドを書く。`real` モードの前提に `E2E_SET_REPOSITORY_URL` は要らない（テスト用のセットは E2E の Git サーバーに置く）。接続先と認証情報の値は書かない |
| `DS-OP-RESET-FOR-APP-FOLDER-LAYOUT` | 作業フォルダの置き方の変更のための作り直し | 作業フォルダを `/workspace` そのものから `/workspace/<環境の名前>` に移す基盤の更新を入れるときに 1 回だけ、サーバーを管理する人が行う。作業フォルダが `/workspace` そのものにある環境を新しい置き方へ移さない（要件）。手順: (1) 作業フォルダに残したいものがあれば、持ち主が先にリモートへ push する。(2) `docker compose down` で基盤、Caddy、SMB サーバーを止める。(3) スタックの名前で始まる環境と本番環境のコンテナ（`{スタックの名前}-env-*`、`{スタックの名前}-prod-*`）、そのネットワーク（`{スタックの名前}-envnet-*`、`{スタックの名前}-prod-*-net`）、NAS のマウントの保存領域（`{スタックの名前}-nas-*`）を消す。(4) 5 つの保存領域（基盤のデータ、作業フォルダ、環境の状態、SMB サーバーの状態、本番環境）を消す（基盤のデータの中の DB の写しなど、残したいファイルがあれば先に取り出す）。(5) `docker compose up -d --build` で起動し、最初の管理者でログインし、利用者と接続設定と環境を作り直す。手順は README に書く。開発用の基盤では 2026-12-01 に行った。本番のサーバーはまだ動かしていないので、本番のサーバーでは行わない |
| `DS-OP-PRODUCTION-IMAGE` | 本番環境のイメージ（`production/Dockerfile`） | `debian:bookworm-slim` に、Docker 社の apt から `docker-ce`、`docker-ce-cli`、`containerd.io`、`docker-buildx-plugin`、`docker-compose-plugin` を入れ、`iptables`、`python3`、`coreutils`（`timeout`）、`ca-certificates` を入れる。`docker-buildx-plugin` は、無いと docker compose の build が BuildKit を使わない古い作り方になり、環境と動きが変わるので入れる。版は環境のイメージと同じ取得元の最新にそろえる。claudecodeui、AI、Git の道具、`applab` は入れない |
| `DS-OP-PRODUCTION-ENTRYPOINT` | 本番環境の起動スクリプト（`production/scripts/`） | コンテナの起動のたびに、次を順に行う。本番環境専用のネットワークの外と、そのネットワークのゲートウェイのアドレスからの新しい接続を捨てる設定を入れる（環境の起動スクリプトと同じ方式）。入れ子の Docker を、既定の unix ソケットと `/run/applab-relay/docker.sock` の 2 つで待ち受けるように起動し（古いソケットのファイルがあれば先に消す）、30 秒以内に使えるようになったかを結果のファイルに書く（失敗しても先へ進む）。使えるようになり、`/srv/applab/app/current` に compose のファイルがあれば、`docker compose -p app --project-directory /srv/applab/app/current --env-file /srv/applab/env/.env up -d` を実行する（失敗しても先へ進む）。そのあと入れ子の Docker の終わりを待つ |
| `DS-OP-MAIL-SETTINGS` | メールの送信の設定 | メールサーバーの接続先と送信専用のアカウントと送信元は、基盤のサーバーの `.env` だけに書く（9-2）。`applab` のサービスにだけ渡し、環境と本番環境のコンテナには渡さない。開発用の Mac では空のままでよい（通知は送れず、本番環境の詳細画面に「通知のメールを送れませんでした」が出る） |
| `DS-OP-MAIL-CHECK-ON-SERVER` | 社内のメールサーバーでの確認 | 本番の Linux サーバーで基盤を動かし始めるときに、8-5 の手順で通知のメールを送れることを確かめる。手順は README に書く |
| `DS-OP-PRODUCTION-DATA-BACKUP` | 本番のデータのバックアップ | 基盤としての機能は設けない。サーバーの運用で、本番環境の保存領域（`applab-prod-state`）を、ほかの 4 つの保存領域と一緒に複製する。本番環境を止めずに複製すると入れ子の Docker の DB のファイルが途中の状態になることがあるので、DB のアプリは自分のダンプを名前付きのボリュームに書くことを、サーバーを管理する人と持ち主に README で案内する。手順は README に書く |

共通のスキルの中身:

| スキル（フォルダの名前） | 中身 |
|---|---|
| `platform-settings` | `SKILL.md` の先頭の `description` に、基盤の設定のコマンドを使うときに加えて、持ち主が `.env` を見たい・直したいと言ったときと、秘密（トークン、パスワード、キー）を扱うときにも使うことを書く（AI は `description` を見てスキルを読むかを決めるため。2026-12-03 依頼者の承認）。見出し「コマンドの使い方」: `applab` の操作の一覧（4-1）と、`--env` で対象の環境を選べること、時間のかかる操作は受け付けだけで終わること、出力と終了コードの読み方。環境の作成の例は `applab env create <名前> --set <セットの名前> --set <セットの名前> --repository <URL>`（`--set` は繰り返せる。付けなければセットを入れない。`--repository` で clone するリポジトリを指定できる）で、`applab set list` にグループが出て、同じグループのセットは 1 つだけ選べること、`applab prod show` にリモートの既定のブランチが出ること。Git の接続先の変更は、`applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス>`、`applab settings git --kind github --name <名前> --email <メールアドレス>`（GitHub ではホスト名を付けない。ホスト名は github.com に決まる）、`applab settings git --kind none` の 3 つで、`--clear-token` で登録済みのアクセストークンを消せること。アクセストークンが無いと、非公開のリポジトリの読み書きと、gh / glab でのリポジトリやプルリクエストの作成ができないこと。見出し「秘密は .env に書く」: キー、アクセストークン、パスワードを会話やコマンドの引数に書かず、作業フォルダの直下（/workspace/<環境の名前>/.env。worktree の中で実行しても、作業フォルダの直下の .env を読む）に変数の名前（3-1）で書くこと（変数の表の `APPLAB_GIT_TOKEN` の行の「使う操作」は「`applab settings git --kind gitlab` と `github`（任意。.env に無ければ、登録済みのトークンを残す）」）、`.gitignore` に `.env` を足すこと、持ち主が自分で書くか AI に書かせること、要らなくなったら消すこと。`.env` を作ったとき、利用者に `.env` を直してもらうとき、利用者が `.env` を見たい・直したいと言ったときは、`[.env](/workspace/<環境の名前>/.env)` の形の Markdown のリンクを会話に出すこと（`<環境の名前>` は環境変数 `APPLAB_APP_DIR` の最後の部分。``` で囲んだパスにしない。claudecodeui のファイルの一覧には `.env` が出ないので、利用者はこのリンクから開いて書く）。`.env` が無ければ、空の `.env` を作り、作業フォルダの `.gitignore` に `.env` があることを確かめ（無ければ足し）、それからリンクを出すこと。`.env` は `.gitignore` に入れたままにすること。AI のキーと Git のアクセストークンは個人設定画面で、本番の秘密は本番環境の詳細画面で、パスワードは個人設定画面か利用者の管理画面で登録できることも案内すること。見出し「頼まれたときだけ設定を変える」: 持ち主に頼まれたときだけ設定を変え、AI から設定を提案するのはよいこと、環境の削除と利用者の無効化は `--yes` の前に知らせを持ち主に伝えて返事をもらうこと、自分の環境の停止、削除、NAS のマウントの変更では会話が中断することを先に伝えること。見出し「1 つの環境では 1 つのアプリだけを作る」: 「作業フォルダ（/workspace/<環境の名前>）そのものを、アプリの Git リポジトリにする」「2 つ目のアプリは、別の環境を作って、そこで作る」の 2 つの文と、2 つ目のアプリを頼まれたら「別の環境を作ってください」と案内すること（`applab env create` で作れること）、`/workspace` の直下には書き込めないこと、作業フォルダの場所は環境変数 `APPLAB_APP_DIR` に入っていること。見出し「コマンドの使い方」に、`applab prod` の操作の一覧と、`--prod` で本番環境の公開アプリ、開ける人、NAS のマウントを指せること、`applab user transfer` を足す。見出し「頼まれたときだけ設定を変える」に、本番環境の削除と前の版に戻すは `--yes` の前に知らせ（データが消える、データは戻らない）を持ち主に伝えて返事をもらうこと、本番環境の NAS のマウントの変更では本番のアプリが止まることを先に伝えることを足す |
| `nas-mount` | NAS のマウントの頼み方。コマンドは `applab nas list`、`applab nas add`、`applab nas remove`（`--env` で対象の環境を選べる）。自分の環境への追加と解除では作り直しで会話が中断すること。作業フォルダは /workspace/<環境の名前>。フォルダの名前は 2026-11-29 まで `nas-mount` コマンドを案内していたときのまま（作成済みの環境で、再開のときに上書きされるようにするため） |
| `app-publishing` | アプリの公開と関門。持ち主に頼まれたら AI が `applab app add` で登録し、発行された URL を伝える手順。開ける人の指定を `applab viewer` で行えること。画面で登録してもらう手順は、持ち主が画面で行いたいときの方法として残す。誰が開けるか、署名付きの証明書のヘッダーの名前と中身、公開鍵の取得先、取得できないときは通信を拒むこと |
| `git-merge-request` | Git とマージリクエストの使い方（道具の設定、ブランチ、コミットと push、マージリクエスト、人がマージする）。作業フォルダ（/workspace/<環境の名前>）そのものを 1 つのリポジトリにする。Git の接続先を `applab settings git` で変えられること（GitLab は `--host` 付き、GitHub は `--host` なし）。Git の道具が設定されていないときの案内は「基盤の個人設定で Git の種類、ホスト名（GitLab のときだけ）、アクセストークン（非公開のリポジトリを使うときと、gh / glab でリポジトリやプルリクエストを作るとき）、名前、メールアドレスを登録し、環境を停止して再開してください」。アクセストークンを登録していないときは、gh / glab でのプルリクエストの作成ができないので、利用者にトークンの登録を頼むか、Git のホストの画面でプルリクエストを作ってもらうこと。見出し「作業フォルダの使い方」に次の 4 つを書く。(1) 作業するのは作業フォルダ（/workspace/<環境の名前>）の中だけ。(2) claudecodeui の画面からの clone と新しいプロジェクトの作成は、/workspace に書き込めないので使えない。(3) 既存のリポジトリは、環境の作成画面でリポジトリの URL を指定するか（`applab env create <名前> --repository <URL>`）、空の作業フォルダで `git clone <URL> .` を実行して入れる。(4) claudecodeui の worktree は使える（/workspace/<環境の名前>-worktrees に作られる。削除の前に未保管の変更が知らされる） |
| `docker-compose-app` | docker compose でのアプリの作り方（公開するポートの書き方、資源の上限、再起動の指定）。NAS のフォルダを使うときは `applab nas add` で頼む。本番の調整値を `${名前}` で書くこと、本番のデータは名前付きのボリュームに置くこと（リリースで置き換わるのは中身のフォルダだけで、ボリュームは残る）、compose のファイルはリポジトリ（作業フォルダ /workspace/<環境の名前>）の直下に既定の名前で置くこと |
| `production-operations` | 10 の見出しを置く。「本番環境を作る前とリリースの前に、リモートの既定のブランチへ push する」（先頭）: 本番環境の作成とリリースは、作業フォルダのリポジトリのリモート `origin`（接続設定の Git のホストのリポジトリ）の既定のブランチに push 済みのときだけ受け付けられること。リリースできるのは既定のブランチにあるコミットだけで、`--commit` を付けなければ既定のブランチの最新になること。断られたときの直し方（`origin` が無い、ホストが違う → 接続設定の Git のホストにリポジトリを作り `git remote add origin <URL>` か `git remote set-url origin <URL>` で置く。既定のブランチが分からない、push されていない → 既定のブランチに push する。コミットが既定のブランチに無い → マージリクエストを出し、人がマージしてからリリースする）。リモートに接続できないと出たら、接続設定のアクセストークン（非公開のリポジトリならトークンが要る）と、この環境から Git のホストに届くか（`git fetch`）を確かめること。「リリースの頼み方と結果の確かめ方」: 持ち主に頼まれたら `applab prod release`（`--commit` で既定のブランチにあるコミットを選べる）、コミットしていない変更は出ないこと、受け付けたあと `applab prod show` で状態と最後の結果を確かめること、起動しなければ基盤が前の版に戻すこと。「本番の調整値は compose のファイルに変数で書く」: メモリの上限、DB の接続数、プロセスの数を `${名前}` で書き、値は `applab prod env set` で本番の `.env` に置くこと、秘密は `applab prod env secret` と `.env` の `APPLAB_PROD_<名前>` で渡すこと。「.env.example に項目の名前を書く」: 本番で要る項目の名前をすべて書き、値は書かないこと、足りないとリリースが止まること。「DB の形の移行はアプリの起動のときに行う」。「本番は調べるだけにし、直すのは開発兼検証環境で行う」: `docker --context prod` で使える操作と断られる操作、止める・消す・作るは `applab prod` で頼むこと。「本番のデータを直すのは持ち主に頼まれたときだけ」。「本番のデータを開発兼検証環境に写さない」。「直すついでにライブラリとイメージの更新を確かめる」。「本番環境ができたら、開発兼検証環境の公開アプリの開ける人を見直す」 |

### 9-2. 設定値と環境変数

`config/settings.yaml`（見本を `config/settings.example.yaml` として置く。実際のファイルは git の管理外）:

| 名前 | 用途 | 既定値 | 必須 |
|---|---|---|---|
| `skill_sets` | セットの一覧（3-1 のセットの定義。グループを含む） | 空 | |
| `announcements` | 基盤からの連絡の文章の一覧 | 空 | |
| `max_environments_per_user` | 利用者 1 人が持てる環境の数 | 3 | |
| `environment_memory` | 環境 1 つのメモリの上限 | 4g | |
| `environment_cpus` | 環境 1 つの CPU の上限 | 2 | |
| `max_published_apps_per_environment` | 環境 1 つの公開アプリの数 | 5 | |
| `default_permission_mode` | 権限の扱いの既定 | auto | |
| `production_memory_default` | 本番環境のメモリの上限の既定（GB の整数） | 2 |  |
| `production_cpus_default` | 本番環境の CPU の上限の既定（個数の整数） | 1 |  |
| `production_memory_max` | 持ち主が変えられるメモリの上限の最大値（GB の整数） | 4 |  |
| `production_cpus_max` | 持ち主が変えられる CPU の上限の最大値（個数の整数） | 2 |  |
| `monitor_interval_seconds` | 本番環境の監視の間隔（秒。1〜60 の整数）。要件の「1 分ごと」の値で、E2E の `mock` モードだけ短くする | 60 | |
| `notification_retry_wait_seconds` | 通知のメールを送り直すまでに待つ秒数（1〜60 の整数）。E2E の `mock` モードだけ短くする | 60 | |
| `startup_wait_unit_seconds` | 起動を待つ時間の 1 分を何秒として待つか（1〜60 の整数）。E2E の `mock` モードだけ短くする | 60 | |

範囲の外の値や整数でない値は、ほかの項目の違反と同じく、読み込みの失敗にする（基盤は起動しない）。見本の `config/settings.example.yaml` には、セットの `group` の例と、この 3 つの項目（コメントで「テストだけで変える。本番では変えない」）を書く。

`.env`（変数名と用途の見本を `.env.example` として置く。接続先と認証情報の値はここにだけ書く）:

| 名前 | 用途 | 既定値 | 必須 |
|---|---|---|---|
| `PUBLIC_HOST` | 基盤のホスト名（URL と SMB 共有の接続先の表示に使う） | なし | ○ |
| `BIND_ADDRESS` | ポートを公開するサーバーのアドレス | 0.0.0.0 | |
| `PUBLIC_PORT` | 基盤の画面用のポート | 8080 | |
| `APP_PORT_START`、`APP_PORT_END` | 公開アプリ用のポートの範囲（環境と本番環境で共通） | 20000、20999 |  |
| `ENV_PORT_START`、`ENV_PORT_END` | 環境の画面用のポートの範囲 | 21000、21299 | |
| `SMB_PORT` | SMB 用のポート | 445 | |
| `ENV_SUBNET_BASE` | 環境専用のネットワークのアドレスの範囲 | 10.210.0.0/16 | |
| `TLS_CERT_FILE`、`TLS_KEY_FILE` | HTTPS の証明書と秘密鍵のファイル | 空（HTTP） | 本番では ○ |
| `INITIAL_ADMIN_USERNAME`、`INITIAL_ADMIN_PASSWORD` | 最初の管理者 | なし | ○ |
| `NAS_HOST`、`NAS_SHARE`、`NAS_USERNAME`、`NAS_PASSWORD`、`NAS_DOMAIN` | NAS の接続先と部署共通アカウント | 空（NAS を使わない） | |
| `NAS_APP_FOLDER` | アプリ用フォルダ（共有の直下からの相対パス）。空のときは、NAS の接続先があっても NAS を使わない扱いにする（共有の直下をマウントの範囲にしないため） | 空 | NAS を使うとき ○ |
| セットの定義の `token_env` に書いた名前 | セットのリポジトリのアクセストークン | なし | |
| `PROD_SUBNET_BASE` | 本番環境専用のネットワークのアドレスの範囲 | 10.211.0.0/16 |  |
| `SMTP_HOST` | メールサーバーのホスト名。空なら通知のメールを送らない（送れなかったものとして扱う） | 空 | 本番では ○ |
| `SMTP_PORT` | メールサーバーのポート | 587 |  |
| `SMTP_USERNAME`、`SMTP_PASSWORD` | 送信専用のアカウント | 空 | 本番では ○ |
| `MAIL_FROM` | 送信元のアドレス | 空 | 本番では ○ |
| `SMTP_CA_FILE` | STARTTLS の証明書を確かめる発行元のファイル。空ならシステムの既定の証明書 | 空 |  |
| `SMTP_TLS_VERIFY` | STARTTLS の証明書を確かめるか。E2E だけ `false` | true |  |
| `APP_GIT_PORT` | E2E の Git サーバーを公開するサーバーのポート（E2E だけ。`e2e/env.mock` と `e2e/env.real` で変えられる） | 18096 |  |

`max_published_apps_per_environment`（既定 5）は、本番環境 1 つあたりの公開アプリの上限にも使う。`external/mail/.env.example` の `MAIL_TEST_TO` は接続テストだけで使い、基盤は読まない。

NAS の接続先が空のとき、`applab nas add` は「NAS は設定されていません」で断る。

環境の中の `applab` が読む環境変数は `APPLAB_INTERNAL_URL` と `APPLAB_ENV_TOKEN`（基盤がコンテナに渡す）。環境のコンテナには、本番の調査の中継の URL（`APPLAB_RELAY_URL`）と、作業フォルダの場所（`APPLAB_APP_DIR`、値は `/workspace/<環境の名前>`）も渡す（4-2）。基盤のコンテナに compose が渡す環境変数には、本番環境のイメージの名前（`PRODUCTION_IMAGE`）と本番環境の保存領域の名前（`PROD_STATE_VOLUME`）がある。秘密を書く作業フォルダの `.env` は、基盤の設定ではなく 3-1 のデータモデルで扱う。

環境のコンテナに渡す環境変数には、AI の接続方式が「接続先を指定」のときだけ `CLAUDE_CODE_AUTO_MODE_SERVER=0` が加わり、モデル名があれば `ANTHROPIC_DEFAULT_OPUS_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL`、`ANTHROPIC_DEFAULT_HAIKU_MODEL` が加わる（4-2 の「環境の用意の実行」のコンテナの指定）。E2E の `e2e/env.mock` と `e2e/env.real` の `E2E_SET_TOKEN` は、E2E の Git サーバーのテスト用のアクセストークンにする（8-4）。

### 9-3. バックアップ、移行、可用性

- バックアップと復旧: 基盤としての機能は無い。サーバーの運用で、5 つの保存領域（基盤のデータ、作業フォルダ（worktree のフォルダを含む）、環境の状態、SMB サーバーの状態、本番環境）を複製する（9-1 の本番のデータのバックアップ）。
- データ移行: 基盤の DB は移し替えない。旧い形（環境のテーブルにセットの名前の列がある形）の DB のまま起動したら、起動を止めて作り直しを案内する（9-1 の初期化）。セットを組み合わせる変更を開発用の基盤に入れるときに、9-1 の「セットを組み合わせる変更のための作り直し」で、依頼者の承認を得て基盤のデータと環境と本番環境を消して作り直す（要件）。本番のサーバーはまだ動かしていないので、作り直すのは開発用の基盤だけ。それより前の移し替え（本番環境の参照、接続設定の制約、最初の会話の列）も行わない。作業フォルダが `/workspace` そのものにある既存の環境は、新しい置き方へ移さない（9-1 の「作業フォルダの置き方の変更のための作り直し」で作り直した）。作り直したあとの環境は、作成のときに新しい置き方でセットのスキルと共通のスキルを持つ。
- 可用性: 要求が無いので、構成は 1 台のサーバーの 1 組のコンテナとする。基盤を更新するときは、`docker compose up -d --build` で 3 つのサービスを入れ替える。その間、基盤の画面と公開アプリ（本番の公開アプリを含む）は使えず、監視と中継も止まるが、環境と本番環境のコンテナは動き続ける。作成済みの環境は、持ち主が停止して再開したときに、Docker のコンテキスト `prod` を持つようになる。同じく、停止して再開したときに、新しい環境の起動スクリプト（`git` の認証の `http://` の行、トークンが無いときの認証の片付け）と新しい共通のスキルになる。作成済みの環境は、持ち主が停止して再開したときに新しい環境のイメージ（`applab` コマンド）と共通のスキルになる。SMB サーバーの `.env` の設定は、基盤の更新で SMB サーバーが入れ替わった時点で効く。作業フォルダの置き方を変える基盤の更新は、作り直しの手順と一緒に行う（既存の環境を停止して再開する入れ替えは行わない）。

## 10. ログ・監視・アラート・障害対応設計

| DS-ID | 設計要素 | 内容 |
|---|---|---|
| `DS-OP-LOGGING` | ログ | 基盤は、動作ログ（起動、環境への操作の開始と終了、権限の無い操作）とエラーログ（6-1 の表）を、時刻と種類を付けて標準出力に出す。Docker が保存し、`docker compose logs applab` で見る。キー、トークン、パスワードはログに出さない。環境の中のコマンドからの操作は、画面からの操作と同じ動作ログに出る。監査ログは無い。保存期間は決めない（Docker の設定に従う） |
| `DS-OP-FAILURE-RESPONSE-WITH-REPOSITORY` | 障害対応 | 下の表（環境と本番環境の障害。リポジトリの clone、claudecodeui へのプロジェクトの登録、本番環境の作成とリリースでのリモートへの接続、トークンを登録していない利用者の認証の失敗、セットの取得とリポジトリの形とスキルの名前の重複による環境のエラー、旧い形の DB のままの起動、社内の LiteLLM を接続先にした環境の自動モードの断りを含む） |
| `DS-OP-PRODUCTION-MONITORING` | 本番環境の監視とアラート | 監視するのは本番の公開アプリだけ（4-2 の「監視」）。アラートは、持ち主への通知のメール（4-1 の通知のメールの形式、4-2 の「通知のメール」）。基盤そのものの監視とアラートは設けない。基盤が止まっている間は、監視も通知も止まる |

ログは、一般的な動作ログとエラーログを出す。本番環境について出す動作ログは、本番環境への操作の開始と終わり、起動の確認の結果、監視の状態の変化、通知のメールの送信の結果。中継の操作は DB の中継の記録に残し、動作ログには出さない。作業フォルダについて出す動作ログは、リポジトリの clone の開始と結果（失敗の理由。アクセストークンとヘッダーは出さない）、claudecodeui へのプロジェクトの登録の失敗、本番環境の作成とリリースでリモートのリポジトリに接続できなかったこと。セットについて出す動作ログは、セットのリポジトリの形の誤りとスキルの名前の重複の文言（環境の番号と文言）。セットを取得できなかったときはエラーログ（環境の番号、セットの名前、git の最後の行。アクセストークンは出さない）。監視の間隔は設定の値（既定 60 秒）。

監視とアラートは、本番の公開アプリだけを対象にする（`DS-OP-PRODUCTION-MONITORING`）。基盤そのものの監視とアラートは設けない。

| 想定する障害 | 気づき方 | 対応手順 | 復旧の確認 |
|---|---|---|---|
| NAS が止まった | 利用者が、環境の詳細画面の「NAS に接続できませんでした」か、アプリの書き込みの失敗で気づく | NAS を復旧する。持ち主が環境を停止して再開する | 警告が消え、マウント先に読み書きできる |
| 入れ子の Docker が起動しない | 利用者が、環境の詳細画面の「Docker を起動できませんでした」で気づく | 持ち主が環境を停止して再開する。直らなければ、サーバーを管理する人が環境のコンテナのログを見る | 警告が消え、環境の中で `docker` のコマンドが動く |
| セットのリポジトリに届かない | 利用者が、環境の一覧の「セットを取得できませんでした: <セットの名前>」で気づく | サーバーを管理する人が、そのセットのリポジトリと、設定の URL とアクセストークンを確かめる。利用者はエラーの環境を削除して作り直す（そのセットを外して作ってもよい） | 環境が稼働中になる |
| セットのリポジトリの形の誤り、またはスキルの名前の重複で環境がエラーになる | 利用者が、環境の一覧の「セット X に skills/ 以外のファイルがあります: …」「セット X と Y に同じ名前のスキル Z があります」などで気づく | 形の誤りなら、セットを作った人がリポジトリの直下を `skills/` と `README.md` だけにする（isdd のセットは `sets/isdd/publish.sh` で作り直す）。名前の重複なら、利用者がぶつからない組み合わせで作り直すか、セットを作った人がスキルの名前を変える。エラーの環境は削除して作り直す | 環境が稼働中になり、一覧に入れたセットの名前が並ぶ |
| サーバーのディスクが足りない | 環境の作成や入れ子の Docker のイメージの取得が失敗する。サーバーを管理する人が基盤のログで気づく | 管理用のコマンドで使われていない環境を削除する。環境の中で Docker の片付けのコマンドを実行する | サーバーの空き容量を見る |
| 環境が「作成中」のまま、または「エラー」になった | 利用者が環境の一覧で気づく | 基盤を起動し直すと、作成中のままの環境はエラーになる。エラーの環境は削除して作り直す。作業フォルダを残したいときは、サーバーを管理する人が保存領域から取り出す | 新しい環境が稼働中になる |
| 基盤、Caddy、SMB サーバーのコンテナが止まった | 利用者が画面を開けないことで気づく | Docker が自動で再起動する。戻らなければ `docker compose up -d` を実行し、ログを見る | 基盤の画面が開く |
| 本番のアプリが止まった | 持ち主に「止まりました」のメールが届く。本番環境の詳細画面の監視が「止まっている」 | 持ち主が AI に `docker --context prod` で調べてもらい、`applab prod restart` か `applab prod rollback --yes`、本番の調整値か上限の変更、開発兼検証環境で直してリリースし直す | 「戻りました」のメールが届き、監視が「動いている」になる |
| リリースが起動しなかった | 「起動しなかったので前の版に戻しました」か「起動しませんでした」のメール | 持ち主が開発兼検証環境で直してリリースし直す | 本番環境の状態が稼働中、監視が「動いている」 |
| 社内のメールサーバーに送れない | 本番環境の詳細画面の「通知のメールを送れませんでした」。基盤のエラーログ | サーバーを管理する人が、`.env` のメールの設定とメールサーバーを確かめ、`send-test-mail` で送れることを確かめる | 次の通知が届き、警告が消える |
| 本番環境の入れ子の Docker が起動しない | 本番環境の詳細画面の「Docker を起動できませんでした」。リリースのあとなら監視のメール | 持ち主が本番環境を停止して再開する。直らなければ、サーバーを管理する人が本番環境のコンテナのログを見る | 警告が消え、監視が「動いている」 |
| 本番環境が「起動しませんでした」のまま | 本番環境の一覧と詳細画面 | 持ち主が、直した版をリリースするか、本番の `.env` を直すか、再起動する | 本番環境の状態が稼働中 |
| 本番環境のディスクが足りない | リリースの失敗、本番のアプリの書き込みの失敗。サーバーを管理する人がサーバーの空き容量で気づく | 持ち主が `docker --context prod system df` で使用量を調べ、不要な本番環境を削除する。イメージの片付けは、サーバーを管理する人が本番環境のコンテナの中で Docker の片付けのコマンドを実行する | サーバーの空き容量を見る |
| 旧い形の DB のまま基盤を起動した | 基盤が起動しない。基盤のエラーログの「DB の形が旧い形です。…」 | サーバーを管理する人が、README の「セットを組み合わせる変更のための作り直し」を、消すものを示して承認を得てから行う | 基盤の画面が開き、環境の一覧が空 |
| リポジトリを clone できない | 利用者が、環境の一覧の「リポジトリを clone できませんでした: 理由」で気づく | 理由が認証の失敗なら、接続設定のアクセストークンとリポジトリを読む権限を確かめる。見つからないなら URL を確かめる。10 分を超えたなら、空の環境を作って作業フォルダで `git clone <URL> .` を実行する。エラーの環境を削除して作り直す | 環境が稼働中になり、作業フォルダに clone した中身がある |
| claudecodeui にプロジェクトを登録できなかった | 利用者が、環境の詳細画面の警告で気づく | 環境の画面で `/workspace/<環境の名前>` をプロジェクトとして開く | 環境の画面のプロジェクトの一覧に作業フォルダが出る |
| 本番環境の作成かリリースで「リモートのリポジトリに接続できませんでした」が出る | 利用者が、画面かコマンドの理由で気づく。基盤の動作ログ | 持ち主が、接続設定のアクセストークンと、環境から Git のホストに届くか（環境の中で `git fetch`）を確かめる。Git のホストが止まっているなら、戻るのを待つ（前の版に戻すは確かめないので使える） | もう一度の作成かリリースが受け付けられる |
| トークンを登録していない利用者の clone か本番環境の作成かリリースで「認証に失敗しました」か「リモートのリポジトリに接続できませんでした」が出る | 利用者が、環境の一覧の理由か、画面かコマンドの理由で気づく | リポジトリが非公開なら、持ち主が個人設定画面か `applab settings git` でアクセストークンを登録する（clone はエラーの環境を削除して作り直す。本番環境の作成とリリースはもう一度頼む）。環境の中の `git` と `gh` / `glab` で使うには、環境を停止して再開する | 環境が稼働中になる。本番環境の作成かリリースが受け付けられる |
| 社内の LiteLLM を接続先にした環境で、AI の操作が「Auto mode is unavailable」で断られる | 利用者が環境の画面で気づく | 持ち主が環境を停止して再開する（この変更より前に作った環境や、接続方式を変えたあと再開していない環境には、自動モードの判定の環境変数が付いていないため）。直らなければ、環境の中で `printenv CLAUDE_CODE_AUTO_MODE_SERVER` が `0` かを確かめる | 自動モードの会話でコマンドが実行される |

## 11. 要件と設計の対応表

| DS-ID | 対応要件ID |
|---|---|
| `DS-SC-USERS-TABLE` | `RQ-DT-USER`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN` | `RQ-DT-CONNECTION-SETTINGS`, `RQ-DT-PLATFORM-DATABASE`, `RQ-DT-SECRET-PROTECTION`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-FIX-GITHUB-HOST` |
| `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS` | `RQ-DT-ENVIRONMENT`, `RQ-DT-PLATFORM-DATABASE`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` |
| `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE` | `RQ-DT-ENVIRONMENT-SKILL-SET`, `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE`, `RQ-DT-ENVIRONMENT-DELETED` |
| `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION` | `RQ-DT-PUBLISHED-APP`, `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-PUBLISH-APP`, `RQ-FT-LIMIT-PUBLISHED-APPS` |
| `DS-SC-APP-VIEWERS-TABLE` | `RQ-DT-APP-VIEWER`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-SHARE-PERMISSIONS-TABLE` | `RQ-DT-SHARE-PERMISSION`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION` | `RQ-DT-NAS-MOUNT`, `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-SC-SETTINGS-FILE-WITH-INTERVALS` | `RQ-DT-SETTINGS-FILE`, `RQ-NF-CONCURRENT-USERS-5`, `RQ-FT-LIMIT-PRODUCTION-RESOURCES`, `RQ-FT-LIMIT-PUBLISHED-APPS`, `RQ-DT-SKILL-SET`, `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-RETRY-NOTIFICATION-EMAIL`, `RQ-FT-SET-STARTUP-WAIT-TIME` |
| `DS-SC-SKILL-SET-ENTRY-WITH-GROUP` | `RQ-DT-SKILL-SET`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP` |
| `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-NF-AGENT-TOOL-NEUTRAL-SKILLS` |
| `DS-SC-AGENT-SKILLS-HOME-LAYOUT` | `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-NF-AGENT-TOOL-NEUTRAL-SKILLS`, `RQ-FT-PROVIDE-COMMON-SKILLS` |
| `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER` | `RQ-DT-SECRET-IN-DOTENV`, `RQ-FT-READ-SECRETS-FROM-DOTENV` |
| `DS-SC-ENVIRONMENT-STORAGE-WITH-APP-FOLDER` | `RQ-DT-ENVIRONMENT-DATA-RETENTION`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-ONE-APP-PER-ENVIRONMENT`, `RQ-FT-SHARE-WORKSPACE-SMB` |
| `DS-SC-SIGNING-KEY-FILE` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-LIMIT-ENVIRONMENT-COUNT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS` | `RQ-DT-ENVIRONMENT-CREATION-COMPLETED`, `RQ-DT-ENVIRONMENT-CREATION-FAILED`, `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-DT-ENVIRONMENT-RECREATED`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-DEFAULT-AUTO-PERMISSION`, `RQ-NF-ENVIRONMENT-CREATION-3MIN`, `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-EX-CONTROL-CONTAINERS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-FN-PREPARE-APP-FOLDERS` | `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-ONE-APP-PER-ENVIRONMENT`, `RQ-DT-ENVIRONMENT-DATA-RETENTION` |
| `DS-FN-CLONE-REPOSITORY-INTO-APP-FOLDER` | `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-FN-DESCRIBE-CLONE-FAILURE` | `RQ-FT-HANDLE-CLONE-FAILURE` |
| `DS-FN-REGISTER-APP-FOLDER-PROJECT` | `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-PREPARE-APP-FOLDER` |
| `DS-FN-VALIDATE-REPOSITORY-URL` | `RQ-FT-VALIDATE-REPOSITORY-URL` |
| `DS-FN-MATCH-GIT-HOST` | `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE` |
| `DS-FN-BUILD-GIT-TOKEN-ENVIRONMENT` | `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-FETCH-REMOTE-BEFORE-CHECK`, `RQ-FT-OPTIONAL-GIT-TOKEN` |
| `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-STOPPED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-RESUME-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RESUMED`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-FN-RECREATE-ENVIRONMENT` | `RQ-DT-ENVIRONMENT-RECREATED`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-TRANSFER-OWNER-RULES` |
| `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | `RQ-DT-ENVIRONMENT-DELETED`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-IF-LOGIN-SCREEN` | `RQ-UI-LOGIN-SCREEN` |
| `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS` | `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-FT-MARK-SET-UPDATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-DT-ENVIRONMENT-SKILL-SET`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES` |
| `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES` | `RQ-UI-ENVIRONMENT-CREATE-SCREEN`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-DT-SKILL-SET` |
| `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING` | `RQ-UI-ENVIRONMENT-DETAIL-SCREEN`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES` |
| `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN` | `RQ-UI-PERSONAL-SETTINGS-SCREEN`, `RQ-FT-KEEP-NOTIFICATION-ADDRESS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER` | `RQ-UI-USER-ADMIN-SCREEN`, `RQ-FT-TRANSFER-ENVIRONMENT-OWNER`, `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER` |
| `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-DT-SECRET-IN-DOTENV`, `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN`, `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-DT-SKILL-SET`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-IF-ADMIN-CLI-WITH-TEST-MAIL` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND`, `RQ-OP-CONFIRM-MAIL-ON-SERVER` |
| `DS-IF-AUTH-API` | `RQ-FT-AUTHENTICATE-USER`, `RQ-UI-LOGIN-SCREEN` |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `RQ-FT-MANAGE-USERS`, `RQ-UI-USER-ADMIN-SCREEN`, `RQ-FT-TRANSFER-ENVIRONMENT-OWNER`, `RQ-FT-TRANSFER-OWNER-RULES` |
| `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-UI-PERSONAL-SETTINGS-SCREEN`, `RQ-FT-KEEP-NOTIFICATION-ADDRESS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SHOW-ANNOUNCEMENTS`, `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-UI-ENVIRONMENT-CREATE-SCREEN`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-FT-MARK-SET-UPDATE`, `RQ-DT-ENVIRONMENT-SKILL-SET`, `RQ-DT-SKILL-SET` |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS`, `RQ-UI-ENVIRONMENT-DETAIL-SCREEN`, `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-IF-SHARE-PERMISSION-API` | `RQ-FT-SET-SHARE-PERMISSIONS`, `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-IF-SIGNING-KEY-API` | `RQ-UI-SIGNING-KEY-API` |
| `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PASS-SIGNED-IDENTITY`, `RQ-FT-PUBLISH-APP`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-IF-CCUI-CREATE-PROJECT` | `RQ-EX-REGISTER-PROJECT-BY-API` |
| `DS-MD-APP-FOLDER` | `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE` |
| `DS-MD-REMOTE-BRANCH-CHECKER` | `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-FETCH-REMOTE-BEFORE-CHECK` |
| `DS-MD-GIT-REMOTE` | `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE` |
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
| `DS-IF-CCUI-GET-AUTH-STATUS` | `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-DT-ENVIRONMENT-CREATION-COMPLETED` |
| `DS-IF-CCUI-REGISTER-USER` | `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-CCUI-LOGIN` | `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-IF-CCUI-COMPLETE-ONBOARDING` | `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-CCUI-GET-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-IF-GIT-CLONE-SHALLOW` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-IF-GIT-LS-REMOTE` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-IF-NAS-CREATE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE`, `RQ-DT-SECRET-PROTECTION` |
| `DS-IF-NAS-REMOVE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-IF-NAS-PROBE-VOLUME` | `RQ-EX-MOUNT-NAS-SHARE`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE` |
| `DS-CL-SETTINGS` | `RQ-DT-SETTINGS-FILE`, `RQ-OP-SETTINGS-BY-FILE`, `RQ-FT-LIMIT-PRODUCTION-RESOURCES`, `RQ-DT-SKILL-SET`, `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-RETRY-NOTIFICATION-EMAIL`, `RQ-FT-SET-STARTUP-WAIT-TIME` |
| `DS-CL-PASSWORD-HASHER` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-CL-SESSION-MANAGER` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-CL-IDENTITY-SIGNER` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-CL-DOMAIN-ERROR` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-CL-USER-SERVICE` | `RQ-FT-MANAGE-USERS`, `RQ-FT-AUTHENTICATE-USER`, `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER` |
| `DS-CL-CONNECTION-SETTINGS-SERVICE` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-FT-KEEP-NOTIFICATION-ADDRESS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-CL-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-DT-ENVIRONMENT-SKILL-SET`, `RQ-DT-ENVIRONMENT-DELETED` |
| `DS-CL-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-DEFAULT-AUTO-PERMISSION` |
| `DS-CL-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS` |
| `DS-CL-PUBLISHED-APP-SERVICE` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS`, `RQ-FT-LIMIT-PUBLISHED-APPS` |
| `DS-CL-SHARE-SERVICE` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-CL-NAS-MOUNT-SERVICE` | `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-CL-GATE-SERVICE` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PUBLISH-APP`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-CL-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-CL-DOCKER-CLIENT` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-CL-CLAUDECODEUI-CLIENT` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-CL-GIT-REPOSITORY-CLIENT` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-CL-NAS-VOLUME-CLIENT` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-FN-BEGIN-OPERATION` | `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-FN-LOAD-OWNED-ENVIRONMENT` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP` |
| `DS-FN-REQUIRE-ADMIN` | `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-FT-MANAGE-USERS`, `RQ-FT-TRANSFER-ENVIRONMENT-OWNER` |
| `DS-FN-REQUIRE-SAME-ORIGIN` | `RQ-NF-ENVIRONMENT-ISOLATION` |
| `DS-FN-RECONCILE-ON-STARTUP` | `RQ-OP-COMPOSE-STARTUP` |
| `DS-FN-STOP-ENVIRONMENTS-OF-USER` | `RQ-FT-STOP-DISABLED-USER-ENVIRONMENTS`, `RQ-DT-ENVIRONMENT-STOPPED` |
| `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-DT-SECRET-PROTECTION`, `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-ONE-APP-PER-ENVIRONMENT`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT`, `RQ-FT-REGISTER-CONNECTION-SETTINGS` |
| `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES` | `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` |
| `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS` | `RQ-FT-APPLY-SKILL-SET`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-NF-ENVIRONMENT-CREATION-3MIN` |
| `DS-FN-VALIDATE-SKILL-SET-REPOSITORY` | `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET` |
| `DS-FN-FIND-DUPLICATE-SKILL-NAME` | `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES` |
| `DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS` | `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-NF-AGENT-TOOL-NEUTRAL-SKILLS` |
| `DS-FN-VALIDATE-SKILL-SET-SELECTION` | `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-UI-SETTINGS-COMMAND` |
| `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT` | `RQ-FT-MARK-SET-UPDATE`, `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-FN-ALLOCATE-PUBLIC-PORT` | `RQ-FT-LIMIT-PUBLISHED-APPS`, `RQ-FT-PUBLISH-APP` |
| `DS-FN-VALIDATE-NAS-MOUNT` | `RQ-FT-RESTRICT-NAS-MOUNT-RANGE`, `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-SET-APP-VIEWERS`, `RQ-FT-PUBLISH-APP` |
| `DS-FN-DECIDE-ENVIRONMENT-ACCESS` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-FN-ISSUE-IDENTITY-TOKEN` | `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-FN-ENSURE-INITIAL-ADMIN` | `RQ-FT-MANAGE-USERS` |
| `DS-FN-MASK-SECRET` | `RQ-DT-SECRET-PROTECTION`, `RQ-DT-SECRET-IN-DOTENV`, `RQ-DT-PRODUCTION-SECRET-PROTECTION` |
| `DS-FN-CHOOSE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-WRITE-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-READ-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-FN-RESOLVE-COMMAND-CALLER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND` |
| `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-REQUIRE-ADMIN-OWNER` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-FT-TRANSFER-ENVIRONMENT-OWNER` |
| `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-DT-SECRET-IN-DOTENV` |
| `DS-FN-RUN-GIT-IN-APP-FOLDER` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-FETCH-REMOTE-BEFORE-CHECK` |
| `DS-FN-REQUIRE-APP-FOLDER-REPOSITORY` | `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-CHECK-BEFORE-RELEASE` |
| `DS-FN-CHECK-PUSHED-TO-DEFAULT-BRANCH` | `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE` |
| `DS-FN-FETCH-REMOTE-DEFAULT-BRANCH` | `RQ-FT-FETCH-REMOTE-BEFORE-CHECK`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-FN-RESOLVE-COMMIT-ON-DEFAULT-BRANCH` | `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-RELEASE-TO-PRODUCTION` |
| `DS-FN-READ-DEFAULT-BRANCH-NAME` | `RQ-UI-PRODUCTION-DETAIL-SCREEN`, `RQ-UI-SETTINGS-COMMAND` |
| `DS-MD-MAIN` | `RQ-OP-COMPOSE-STARTUP`, `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-RETRY-NOTIFICATION-EMAIL` |
| `DS-MD-CONFIG` | `RQ-DT-SETTINGS-FILE`, `RQ-DT-SKILL-SET` |
| `DS-MD-DATABASE` | `RQ-DT-PLATFORM-DATABASE`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` |
| `DS-MD-MODELS` | `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-MD-SECURITY` | `RQ-NF-PASSWORD-AUTHENTICATION`, `RQ-FT-PASS-SIGNED-IDENTITY` |
| `DS-MD-ERRORS` | `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-REJECT-CONCURRENT-OPERATION` |
| `DS-MD-USER-SERVICE` | `RQ-FT-MANAGE-USERS`, `RQ-FT-AUTHENTICATE-USER`, `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER` |
| `DS-MD-CONNECTION-SETTINGS-SERVICE` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-FT-KEEP-NOTIFICATION-ADDRESS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-MD-ENVIRONMENT-SERVICE` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP` |
| `DS-MD-ENVIRONMENT-PROVISIONER` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-CLONE-REPOSITORY-ON-CREATE`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT` |
| `DS-MD-SKILL-SET-SERVICE` | `RQ-FT-APPLY-SKILL-SET`, `RQ-FT-MARK-SET-UPDATE`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS` |
| `DS-MD-PUBLISHED-APP-SERVICE` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS`, `RQ-FT-LIMIT-PUBLISHED-APPS` |
| `DS-MD-SHARE-SERVICE` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-MD-NAS-MOUNT-SERVICE` | `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-MD-GATE-SERVICE` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PUBLISH-APP`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-MD-SETTINGS-COMMAND-SERVICE` | `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-MD-UI-LANGUAGE` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER` |
| `DS-MD-API-DEPENDENCIES` | `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-FT-AUTHENTICATE-USER` |
| `DS-MD-AUTH-API` | `RQ-FT-AUTHENTICATE-USER` |
| `DS-MD-USER-API` | `RQ-FT-MANAGE-USERS`, `RQ-FT-TRANSFER-ENVIRONMENT-OWNER` |
| `DS-MD-CONNECTION-SETTINGS-API` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-FT-KEEP-NOTIFICATION-ADDRESS` |
| `DS-MD-ENVIRONMENT-API` | `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION`, `RQ-FT-VALIDATE-REPOSITORY-URL`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP` |
| `DS-MD-PUBLISHED-APP-API` | `RQ-FT-PUBLISH-APP`, `RQ-FT-SET-APP-VIEWERS` |
| `DS-MD-SHARE-PERMISSION-API` | `RQ-FT-SET-SHARE-PERMISSIONS` |
| `DS-MD-SIGNING-KEY-API` | `RQ-UI-SIGNING-KEY-API` |
| `DS-MD-GATE-API` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-MD-COMMAND-INTERNAL-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-CREATE-ENVIRONMENT` |
| `DS-MD-ADMIN-CLI` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND`, `RQ-OP-CONFIRM-MAIL-ON-SERVER` |
| `DS-MD-APPLAB-TOOL` | `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-CONFIRM-IRREVERSIBLE-COMMAND`, `RQ-FT-CREATE-ENVIRONMENT`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-CLEAR-GIT-TOKEN`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP` |
| `DS-MD-APPLAB-SECRETS-TOOL` | `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-FT-OPTIONAL-GIT-TOKEN` |
| `DS-MD-DOCKER-CLIENT` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-MD-CLAUDECODEUI-CLIENT` | `RQ-FT-SET-UI-LANGUAGE-FROM-BROWSER`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-MD-GIT-REPOSITORY-CLIENT` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY` |
| `DS-MD-NAS-VOLUME-CLIENT` | `RQ-EX-MOUNT-NAS-SHARE` |
| `DS-MD-FRONTEND-MAIN` | `RQ-UI-LOGIN-SCREEN`, `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-FRONTEND-APP` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-FRONTEND-ROUTER` | `RQ-UI-LOGIN-SCREEN`, `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-MD-FRONTEND-API` | `RQ-UI-LOGIN-SCREEN`, `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-MD-FRONTEND-VUETIFY` | `RQ-UI-ENVIRONMENT-LIST-SCREEN` |
| `DS-MD-LOGIN-VIEW` | `RQ-UI-LOGIN-SCREEN` |
| `DS-MD-ENVIRONMENT-LIST-VIEW` | `RQ-UI-ENVIRONMENT-LIST-SCREEN`, `RQ-DT-ENVIRONMENT-SKILL-SET` |
| `DS-MD-ENVIRONMENT-CREATE-VIEW` | `RQ-UI-ENVIRONMENT-CREATE-SCREEN`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP` |
| `DS-MD-ENVIRONMENT-DETAIL-VIEW` | `RQ-UI-ENVIRONMENT-DETAIL-SCREEN` |
| `DS-MD-PERSONAL-SETTINGS-VIEW` | `RQ-UI-PERSONAL-SETTINGS-SCREEN` |
| `DS-MD-USER-ADMIN-VIEW` | `RQ-UI-USER-ADMIN-SCREEN` |
| `DS-TS-USER-ADMINISTRATION-E2E` | `RQ-TS-VERIFY-USER-ADMINISTRATION`, `RQ-DT-USER`, `RQ-NF-PASSWORD-AUTHENTICATION` |
| `DS-TS-CONNECTION-SETTINGS-WITH-OPTIONAL-GIT-TOKEN-E2E` | `RQ-TS-VERIFY-CONNECTION-SETTINGS`, `RQ-DT-CONNECTION-SETTINGS` |
| `DS-TS-ENVIRONMENT-CREATION-WITH-COMBINED-SETS-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-DT-SKILL-SET`, `RQ-DT-ENVIRONMENT`, `RQ-DT-ENVIRONMENT-SKILL-SET`, `RQ-NF-AGENT-TOOL-NEUTRAL-SKILLS` |
| `DS-TS-ANNOUNCEMENTS-AND-COMBINED-SET-UPDATE-E2E` | `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE`, `RQ-OP-SETTINGS-BY-FILE` |
| `DS-TS-ENVIRONMENT-CREATION-ERRORS-WITH-SET-NAME-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS` |
| `DS-TS-SKILL-SET-COMBINATION-RULES-E2E` | `RQ-TS-VERIFY-SKILL-SET-COMBINATION-RULES` |
| `DS-TS-DOTENV-LINK-GUIDE-E2E` | `RQ-TS-VERIFY-DOTENV-LINK-GUIDE` |
| `DS-TS-AUTO-MODE-WITH-ENDPOINT-E2E` | `RQ-TS-VERIFY-AUTO-MODE-WITH-ENDPOINT` |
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
| `DS-TS-MISSING-DOTENV-AI-KEY-E2E` | `RQ-TS-VERIFY-MISSING-DOTENV-VARIABLE` |
| `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `RQ-TS-VERIFY-USER-ADMINISTRATION-BY-COMMAND` |
| `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-WITH-APP-FOLDER-E2E` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-SETTINGS` |
| `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES` | `RQ-TS-VERIFY-PUSH-REQUIRED-FOR-PRODUCTION`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-REPOSITORY`, `RQ-TS-VERIFY-REPOSITORY-URL-ERRORS`, `RQ-TS-VERIFY-GIT-SETTINGS-WITHOUT-TOKEN` |
| `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `RQ-TS-VERIFY-UI-LANGUAGE-FROM-BROWSER` |
| `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK` | `RQ-TS-VERIFY-DOTENV-LINK-GUIDE`, `RQ-TS-VERIFY-AUTO-MODE-WITH-ENDPOINT`, `RQ-FT-GUIDE-DOTENV-LINK` |
| `DS-TS-E2E-SKILL-SET-REPOSITORIES` | `RQ-EX-FETCH-SKILL-SET-REPOSITORY`, `RQ-TS-VERIFY-SKILL-SET-COMBINATION-RULES`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-SET`, `RQ-TS-VERIFY-ANNOUNCEMENTS-AND-SET-UPDATE`, `RQ-TS-VERIFY-ENVIRONMENT-CREATION-ERRORS` |
| `DS-OP-COMPOSE-STACK-WITHOUT-MOCK-GIT` | `RQ-OP-COMPOSE-STARTUP`, `RQ-NF-AVAILABILITY-NOT-REQUIRED`, `RQ-NF-MAC-AND-LINUX`, `RQ-FT-LIMIT-PUBLISHED-APPS`, `RQ-NF-ENVIRONMENT-ISOLATION` |
| `DS-OP-NETWORK-BINDING` | `RQ-NF-INTERNAL-NETWORK-ONLY` |
| `DS-OP-CADDY-CONFIGURATION` | `RQ-FT-GATE-APP-ACCESS`, `RQ-FT-PASS-SIGNED-IDENTITY`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-FT-OPERATE-ENVIRONMENT` |
| `DS-OP-TLS-CONFIGURATION` | `RQ-NF-HTTPS-IN-PRODUCTION` |
| `DS-OP-ENVIRONMENT-IMAGE-WITH-APP-FOLDER` | `RQ-NF-UNMODIFIED-CLAUDECODEUI`, `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-UI-SETTINGS-COMMAND`, `RQ-FT-ONE-APP-PER-ENVIRONMENT`, `RQ-FT-PREPARE-APP-FOLDER` |
| `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-OPTIONAL-GIT-TOKEN` | `RQ-FT-PROVIDE-GIT-TOOLS`, `RQ-FT-RUN-NESTED-DOCKER`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-FIX-GITHUB-HOST` |
| `DS-OP-UNSAVED-CHECK-SCRIPT-WITH-WORKTREES` | `RQ-FT-WARN-UNSAVED-CHANGES-ON-DELETE` |
| `DS-OP-COMMON-SKILLS-WITH-DOTENV-LINK-GUIDE` | `RQ-FT-PROVIDE-COMMON-SKILLS`, `RQ-FT-GUIDE-SETTINGS-COMMAND`, `RQ-FT-ONE-APP-PER-ENVIRONMENT`, `RQ-FT-GUIDE-PRODUCTION-OPERATIONS`, `RQ-NF-NO-TECHNICAL-GUARD-FOR-PRODUCTION-EDIT`, `RQ-FT-GUIDE-APP-FOLDER`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-CLEAR-GIT-TOKEN`, `RQ-FT-GUIDE-DOTENV-LINK`, `RQ-FT-HIDE-DOTENV-FROM-SMB`, `RQ-FT-PLACE-SKILLS-FOR-AGENT-TOOLS`, `RQ-NF-AGENT-TOOL-NEUTRAL-SKILLS` |
| `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO` | `RQ-FT-SHARE-WORKSPACE-SMB`, `RQ-FT-HIDE-DOTENV-FROM-SMB` |
| `DS-OP-DATABASE-INITIALIZATION-WITH-OLD-SCHEMA-CHECK` | `RQ-DT-PLATFORM-DATABASE`, `RQ-NF-MIGRATION-NOT-REQUIRED`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` |
| `DS-OP-RESET-FOR-COMBINABLE-SKILL-SETS` | `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` |
| `DS-OP-ADMIN-CLEANUP-PROCEDURE` | `RQ-OP-ORPHAN-CLEANUP-BY-COMMAND` |
| `DS-OP-SETTINGS-FILE-OPERATION` | `RQ-OP-SETTINGS-BY-FILE` |
| `DS-OP-README-WITH-COMBINED-SETS` | `RQ-OP-COMPOSE-STARTUP`, `RQ-OP-CONFIRM-MAIL-ON-SERVER`, `RQ-OP-PRODUCTION-DATA-BACKUP`, `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-CLEAR-GIT-TOKEN`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS`, `RQ-FT-RESTRICT-ONE-SET-PER-GROUP`, `RQ-FT-GUIDE-DOTENV-LINK`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT` |
| `DS-OP-RESET-FOR-APP-FOLDER-LAYOUT` | `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS` |
| `DS-OP-LOGGING` | `RQ-NF-AUDIT-TRAIL-NOT-REQUIRED` |
| `DS-OP-FAILURE-RESPONSE-WITH-REPOSITORY` | `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-NOTIFY-BY-EMAIL`, `RQ-FT-HANDLE-CLONE-FAILURE`, `RQ-EX-REGISTER-PROJECT-BY-API`, `RQ-FT-FETCH-REMOTE-BEFORE-CHECK`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-HANDLE-SKILL-SET-FETCH-FAILURE`, `RQ-FT-REJECT-NON-SKILL-FILES-IN-SET`, `RQ-FT-REJECT-DUPLICATE-SKILL-NAMES`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS`, `RQ-FT-USE-LOCAL-AUTO-MODE-JUDGMENT-FOR-ENDPOINT` |
| `DS-TS-ENVIRONMENT-CREATION-WITH-REPOSITORY-E2E` | `RQ-TS-VERIFY-ENVIRONMENT-CREATION-WITH-REPOSITORY` |
| `DS-TS-REPOSITORY-URL-ERRORS-E2E` | `RQ-TS-VERIFY-REPOSITORY-URL-ERRORS` |
| `DS-TS-APP-FOLDER-PERMISSIONS-E2E` | `RQ-TS-VERIFY-APP-FOLDER-PERMISSIONS` |
| `DS-TS-PUSH-REQUIRED-FOR-PRODUCTION-E2E` | `RQ-TS-VERIFY-PUSH-REQUIRED-FOR-PRODUCTION` |
| `DS-TS-COMMON-SKILLS-GUIDE-APP-FOLDER-E2E` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-APP-FOLDER` |
| `DS-SC-PRODUCTION-ENVIRONMENTS-TABLE` | `RQ-DT-PRODUCTION-ENVIRONMENT`, `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-ONE-PRODUCTION-PER-ENVIRONMENT`, `RQ-FT-SET-STARTUP-WAIT-TIME`, `RQ-DT-PRODUCTION-CHANGED`, `RQ-DT-MONITORING-DOWN`, `RQ-DT-MONITORING-RECOVERED`, `RQ-DT-MONITORING-PAUSED` |
| `DS-SC-RELEASED-VERSIONS-TABLE` | `RQ-DT-RELEASED-VERSION`, `RQ-DT-PLATFORM-DATABASE`, `RQ-FT-KEEP-ONE-PREVIOUS-VERSION` |
| `DS-SC-PRODUCTION-DOTENV-ITEMS-TABLE` | `RQ-DT-PRODUCTION-DOTENV-ITEM`, `RQ-DT-PLATFORM-DATABASE`, `RQ-DT-PRODUCTION-SECRET-PROTECTION` |
| `DS-SC-RELAY-RECORDS-TABLE` | `RQ-DT-RELAY-RECORD`, `RQ-DT-PLATFORM-DATABASE`, `RQ-DT-RELAY-RECORD-RETENTION` |
| `DS-SC-PRODUCTION-STORAGE` | `RQ-DT-ENVIRONMENT-DATA-RETENTION`, `RQ-FT-KEEP-PRODUCTION-DATA` |
| `DS-SC-PRODUCTION-DOTENV-FILE` | `RQ-FT-CHANGE-PRODUCTION-DOTENV`, `RQ-FT-RELEASE-TO-PRODUCTION` |
| `DS-SC-RELAY-ALLOWED-OPERATIONS` | `RQ-FT-RESTRICT-RELAY-OPERATIONS` |
| `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-ONE-PRODUCTION-PER-ENVIRONMENT`, `RQ-DT-PRODUCTION-CREATED`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-FIX-GITHUB-HOST` |
| `DS-FN-RUN-PRODUCTION-PROVISIONING` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-DT-PRODUCTION-CREATED`, `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST` | `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE`, `RQ-DT-PRODUCTION-RELEASED`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-CHECK-BEFORE-RELEASE`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN` |
| `DS-FN-ROLLBACK-PRODUCTION` | `RQ-FT-ROLLBACK-PRODUCTION`, `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE`, `RQ-FT-KEEP-ONE-PREVIOUS-VERSION`, `RQ-DT-PRODUCTION-ROLLED-BACK` |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `RQ-FT-CHANGE-PRODUCTION-DOTENV`, `RQ-FT-AUTO-REVERT-PRODUCTION-DOTENV`, `RQ-FT-CHANGE-PRODUCTION-LIMITS`, `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-DT-PRODUCTION-CHANGED` |
| `DS-FN-STOP-PRODUCTION` | `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-DT-PRODUCTION-STOPPED` |
| `DS-FN-RESUME-PRODUCTION` | `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-DT-PRODUCTION-RESUMED` |
| `DS-FN-DELETE-PRODUCTION` | `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-CONFIRM-PRODUCTION-DELETE`, `RQ-DT-PRODUCTION-DELETED` |
| `DS-FN-STOP-PRODUCTIONS-OF-USER` | `RQ-FT-WARN-DISABLING-PRODUCTION-OWNER`, `RQ-DT-PRODUCTION-STOPPED` |
| `DS-FN-BEGIN-PRODUCTION-OPERATION` | `RQ-FT-REJECT-CONCURRENT-OPERATION`, `RQ-FT-PAUSE-MONITORING-DURING-OPERATIONS`, `RQ-DT-MONITORING-PAUSED` |
| `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS` | `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE`, `RQ-FT-AUTO-REVERT-PRODUCTION-DOTENV`, `RQ-FT-PAUSE-MONITORING-DURING-OPERATIONS`, `RQ-DT-PRODUCTION-RELEASED`, `RQ-DT-PRODUCTION-CHANGED`, `RQ-FT-SET-STARTUP-WAIT-TIME` |
| `DS-FN-EVALUATE-MONITORING-ROUND` | `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-PAUSE-MONITORING-DURING-OPERATIONS`, `RQ-DT-MONITORING-DOWN`, `RQ-DT-MONITORING-RECOVERED`, `RQ-DT-MONITORING-PAUSED` |
| `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH` | `RQ-FT-CHECK-BEFORE-RELEASE`, `RQ-FT-RELEASE-TO-PRODUCTION` |
| `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER` | `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-KEEP-ONE-PREVIOUS-VERSION` |
| `DS-FN-RUN-COMPOSE-IN-PRODUCTION` | `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-KEEP-PRODUCTION-DATA`, `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-FN-VALIDATE-DOTENV-ITEM` | `RQ-FT-CHANGE-PRODUCTION-DOTENV` |
| `DS-FN-SNAPSHOT-PRODUCTION-DOTENV` | `RQ-FT-AUTO-REVERT-PRODUCTION-DOTENV`, `RQ-FT-CHANGE-PRODUCTION-DOTENV` |
| `DS-FN-WRITE-PRODUCTION-DOTENV-FILE` | `RQ-FT-CHANGE-PRODUCTION-DOTENV`, `RQ-FT-RELEASE-TO-PRODUCTION` |
| `DS-FN-PROBE-APP` | `RQ-FT-MONITOR-PRODUCTION-APPS` |
| `DS-FN-WAIT-FOR-STARTUP` | `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE`, `RQ-FT-SET-STARTUP-WAIT-TIME` |
| `DS-FN-BUILD-PRODUCTION-CONTAINER-SPEC` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-LIMIT-PRODUCTION-RESOURCES`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-EX-CONTROL-CONTAINERS`, `RQ-DT-PRODUCTION-SECRET-PROTECTION` |
| `DS-FN-PREPARE-NAS-MOUNT-SPECS` | `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE`, `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-FN-CLASSIFY-RELAY-REQUEST` | `RQ-FT-RESTRICT-RELAY-OPERATIONS` |
| `DS-FN-EXTRACT-EXEC-COMMAND` | `RQ-FT-RECORD-RELAY-OPERATIONS` |
| `DS-FN-HANDLE-RELAY-CONNECTION` | `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-RESTRICT-RELAY-OPERATIONS`, `RQ-FT-RESTRICT-TO-OWNER`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-NF-AI-RECEIVES-PRODUCTION-DATA` |
| `DS-FN-RECORD-RELAY-OPERATION` | `RQ-FT-RECORD-RELAY-OPERATIONS` |
| `DS-FN-PURGE-OLD-RELAY-RECORDS` | `RQ-DT-RELAY-RECORD-RETENTION` |
| `DS-FN-BUILD-NOTIFICATION-MESSAGE` | `RQ-FT-NOTIFICATION-EMAIL-CONTENT` |
| `DS-FN-SEND-NOTIFICATION-WITH-RETRY` | `RQ-FT-NOTIFY-BY-EMAIL`, `RQ-FT-RETRY-NOTIFICATION-EMAIL` |
| `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK` | `RQ-FT-TRANSFER-ENVIRONMENT-OWNER`, `RQ-FT-TRANSFER-OWNER-RULES`, `RQ-NF-TWO-ROLES-AND-OWNERSHIP`, `RQ-DT-ENVIRONMENT-RECREATED`, `RQ-DT-ENVIRONMENT-DATA-RETENTION` |
| `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV` | `RQ-FT-TRANSFER-OWNER-RULES` |
| `DS-FN-REQUIRE-NO-PRODUCTION` | `RQ-FT-REFUSE-ENVIRONMENT-DELETE-WITH-PRODUCTION` |
| `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS` | `RQ-FT-KEEP-NOTIFICATION-ADDRESS`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-FN-RECONCILE-PRODUCTIONS-ON-STARTUP` | `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-FN-RESOLVE-TARGET-PRODUCTION` | `RQ-FT-ACT-AS-OWNER-BY-COMMAND`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND` |
| `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP` | `RQ-DT-PLATFORM-DATABASE`, `RQ-NF-RESET-FOR-COMBINABLE-SKILL-SETS` |
| `DS-FN-START-BACKGROUND-TASKS` | `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-RELAY-PRODUCTION-DOCKER` |
| `DS-BT-PRODUCTION-MONITORING` | `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-DT-RELAY-RECORD-RETENTION` |
| `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH` | `RQ-UI-PRODUCTION-DETAIL-SCREEN`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-CONFIRM-PRODUCTION-DELETE`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE` |
| `DS-IF-PRODUCTION-DOCKER-RELAY` | `RQ-UI-PRODUCTION-DOCKER-RELAY`, `RQ-FT-RELAY-PRODUCTION-DOCKER` |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `RQ-UI-PRODUCTION-DETAIL-SCREEN`, `RQ-FT-REQUEST-SETTINGS-BY-COMMAND`, `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-ROLLBACK-PRODUCTION`, `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-CHANGE-PRODUCTION-DOTENV`, `RQ-FT-CHANGE-PRODUCTION-LIMITS`, `RQ-FT-SET-STARTUP-WAIT-TIME`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-ONE-PRODUCTION-PER-ENVIRONMENT` |
| `DS-IF-NAS-MOUNT-API` | `RQ-FT-REQUEST-NAS-MOUNT`, `RQ-UI-ENVIRONMENT-DETAIL-SCREEN`, `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-IF-NOTIFICATION-EMAIL` | `RQ-FT-NOTIFICATION-EMAIL-CONTENT`, `RQ-FT-NOTIFY-BY-EMAIL` |
| `DS-IF-MAIL-SEND-MESSAGE` | `RQ-EX-SEND-NOTIFICATION-EMAIL` |
| `DS-IF-DOCKER-UPDATE-CONTAINER-RESOURCES` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-FT-CHANGE-PRODUCTION-LIMITS` |
| `DS-IF-DOCKER-EXEC-TO-FILE` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-FT-RELEASE-TO-PRODUCTION` |
| `DS-IF-DOCKER-OPEN-ENGINE-SOCKET` | `RQ-EX-CONTROL-CONTAINERS`, `RQ-FT-RELAY-PRODUCTION-DOCKER` |
| `DS-CL-PRODUCTION-SERVICE` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-SET-STARTUP-WAIT-TIME`, `RQ-FT-RESTRICT-TO-OWNER`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-CL-APP-FOLDER` | `RQ-FT-PREPARE-APP-FOLDER`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-CL-REMOTE-BRANCH-CHECKER` | `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-FETCH-REMOTE-BEFORE-CHECK` |
| `DS-CL-PRODUCTION-PROVISIONER` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-CHANGE-PRODUCTION-LIMITS`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-CL-RELEASE-MANAGER` | `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-CHECK-BEFORE-RELEASE` |
| `DS-CL-PRODUCTION-DOTENV-SERVICE` | `RQ-FT-CHANGE-PRODUCTION-DOTENV`, `RQ-DT-PRODUCTION-SECRET-PROTECTION` |
| `DS-CL-APP-PROBE` | `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-AUTO-ROLLBACK-ON-STARTUP-FAILURE` |
| `DS-CL-PRODUCTION-MONITOR` | `RQ-FT-MONITOR-PRODUCTION-APPS` |
| `DS-CL-NOTIFICATION-SERVICE` | `RQ-FT-NOTIFY-BY-EMAIL`, `RQ-FT-RETRY-NOTIFICATION-EMAIL` |
| `DS-CL-RELAY-POLICY` | `RQ-FT-RESTRICT-RELAY-OPERATIONS`, `RQ-NF-NO-TECHNICAL-GUARD-FOR-PRODUCTION-EDIT` |
| `DS-CL-RELAY-SERVER` | `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-NF-AI-RECEIVES-PRODUCTION-DATA` |
| `DS-CL-RELAY-RECORD-STORE` | `RQ-FT-RECORD-RELAY-OPERATIONS`, `RQ-DT-RELAY-RECORD-RETENTION` |
| `DS-CL-OWNER-TRANSFER-SERVICE` | `RQ-FT-TRANSFER-ENVIRONMENT-OWNER`, `RQ-FT-TRANSFER-OWNER-RULES` |
| `DS-CL-MAIL-CLIENT` | `RQ-EX-SEND-NOTIFICATION-EMAIL` |
| `DS-MD-PRODUCTION-SERVICE` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-OPERATE-PRODUCTION-ENVIRONMENT`, `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-ROLLBACK-PRODUCTION`, `RQ-FT-CHECK-PUSHED-BEFORE-PRODUCTION-CREATE`, `RQ-FT-CHECK-DEFAULT-BRANCH-BEFORE-RELEASE`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-SET-STARTUP-WAIT-TIME` |
| `DS-MD-PRODUCTION-PROVISIONER` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT`, `RQ-EX-CONTROL-CONTAINERS` |
| `DS-MD-RELEASE-MANAGER` | `RQ-FT-RELEASE-TO-PRODUCTION`, `RQ-FT-CHECK-BEFORE-RELEASE` |
| `DS-MD-PRODUCTION-DOTENV-SERVICE` | `RQ-FT-CHANGE-PRODUCTION-DOTENV` |
| `DS-MD-APP-PROBE` | `RQ-FT-MONITOR-PRODUCTION-APPS` |
| `DS-MD-PRODUCTION-MONITOR` | `RQ-FT-MONITOR-PRODUCTION-APPS` |
| `DS-MD-NOTIFICATION-SERVICE` | `RQ-FT-NOTIFY-BY-EMAIL` |
| `DS-MD-RELAY-SERVER` | `RQ-FT-RELAY-PRODUCTION-DOCKER`, `RQ-FT-RESTRICT-RELAY-OPERATIONS` |
| `DS-MD-RELAY-RECORD-STORE` | `RQ-FT-RECORD-RELAY-OPERATIONS` |
| `DS-MD-OWNER-TRANSFER-SERVICE` | `RQ-FT-TRANSFER-ENVIRONMENT-OWNER` |
| `DS-MD-NAS-MOUNT-SPECS` | `RQ-FT-BLOCK-WRITE-ON-NAS-FAILURE` |
| `DS-MD-PRODUCTION-API` | `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-MD-NAS-MOUNT-API` | `RQ-FT-REQUEST-NAS-MOUNT` |
| `DS-MD-MAIL-CLIENT` | `RQ-EX-SEND-NOTIFICATION-EMAIL` |
| `DS-MD-DOCKER-ENGINE-SOCKET` | `RQ-EX-CONTROL-CONTAINERS` |
| `DS-MD-PRODUCTION-DETAIL-VIEW` | `RQ-UI-PRODUCTION-DETAIL-SCREEN` |
| `DS-TS-PRODUCTION-CREATION-WITH-PUSH-E2E` | `RQ-TS-VERIFY-PRODUCTION-CREATION`, `RQ-DT-PRODUCTION-ENVIRONMENT` |
| `DS-TS-RELEASE-FROM-DEFAULT-BRANCH-E2E` | `RQ-TS-VERIFY-RELEASE`, `RQ-DT-RELEASED-VERSION`, `RQ-DT-PRODUCTION-DOTENV-ITEM`, `RQ-DT-PLATFORM-DATABASE` |
| `DS-TS-AUTO-ROLLBACK-WITH-WAIT-UNIT-E2E` | `RQ-TS-VERIFY-AUTO-ROLLBACK` |
| `DS-TS-PRODUCTION-OPERATIONS-E2E` | `RQ-TS-VERIFY-PRODUCTION-OPERATIONS` |
| `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-WITH-WAIT-UNIT-E2E` | `RQ-TS-VERIFY-PRODUCTION-DOTENV-AND-LIMITS`, `RQ-DT-SETTINGS-FILE` |
| `DS-TS-PRODUCTION-RELAY-E2E` | `RQ-TS-VERIFY-PRODUCTION-RELAY`, `RQ-DT-RELAY-RECORD`, `RQ-NF-AI-RECEIVES-PRODUCTION-DATA`, `RQ-NF-NO-TECHNICAL-GUARD-FOR-PRODUCTION-EDIT` |
| `DS-TS-MONITORING-AND-EMAIL-WITH-MOCK-INTERVALS-E2E` | `RQ-TS-VERIFY-MONITORING-AND-EMAIL` |
| `DS-TS-PRODUCTION-SCREEN-E2E` | `RQ-TS-VERIFY-PRODUCTION-SCREEN` |
| `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E` | `RQ-TS-VERIFY-NAS-MOUNT-FROM-SCREEN` |
| `DS-TS-PRODUCTION-DELETE-RULES-E2E` | `RQ-TS-VERIFY-PRODUCTION-DELETE-RULES` |
| `DS-TS-OWNER-TRANSFER-WITH-GIT-CHECK-E2E` | `RQ-TS-VERIFY-OWNER-TRANSFER` |
| `DS-TS-COMMON-SKILLS-GUIDE-PRODUCTION-E2E` | `RQ-TS-VERIFY-COMMON-SKILLS-GUIDE-PRODUCTION` |
| `DS-TS-MOCK-MAIL-SERVER` | `RQ-EX-SEND-NOTIFICATION-EMAIL`, `RQ-TS-VERIFY-MONITORING-AND-EMAIL`, `RQ-TS-VERIFY-AUTO-ROLLBACK` |
| `DS-OP-PRODUCTION-IMAGE` | `RQ-FT-CREATE-PRODUCTION-ENVIRONMENT` |
| `DS-OP-PRODUCTION-ENTRYPOINT` | `RQ-NF-ENVIRONMENT-ISOLATION`, `RQ-FT-WARN-ON-NESTED-DOCKER-FAILURE`, `RQ-FT-KEEP-PRODUCTION-DATA` |
| `DS-OP-MAIL-SETTINGS` | `RQ-DT-PRODUCTION-SECRET-PROTECTION`, `RQ-DT-SETTINGS-FILE`, `RQ-EX-SEND-NOTIFICATION-EMAIL` |
| `DS-OP-MAIL-CHECK-ON-SERVER` | `RQ-OP-CONFIRM-MAIL-ON-SERVER` |
| `DS-OP-PRODUCTION-DATA-BACKUP` | `RQ-OP-PRODUCTION-DATA-BACKUP` |
| `DS-OP-PRODUCTION-MONITORING` | `RQ-FT-MONITOR-PRODUCTION-APPS`, `RQ-FT-NOTIFY-BY-EMAIL` |
| `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP` | `RQ-FT-OPERATE-ENVIRONMENT`, `RQ-NF-UNMODIFIED-CLAUDECODEUI` |
| `DS-FN-READ-GIT-CONNECTION` | `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN` |
| `DS-FN-VALIDATE-GIT-CONNECTION` | `RQ-FT-REGISTER-CONNECTION-SETTINGS`, `RQ-FT-FIX-GITHUB-HOST`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-CLEAR-GIT-TOKEN` |
| `DS-FN-READ-OPTIONAL-DOTENV-SECRET` | `RQ-FT-CHECK-DOTENV-BEFORE-READ`, `RQ-FT-OPTIONAL-GIT-TOKEN`, `RQ-FT-READ-SECRETS-FROM-DOTENV`, `RQ-DT-SECRET-IN-DOTENV` |
| `DS-TS-GIT-SETTINGS-WITHOUT-TOKEN-E2E` | `RQ-TS-VERIFY-GIT-SETTINGS-WITHOUT-TOKEN` |

### 11-1. 除外要件

除外要件は無い。
