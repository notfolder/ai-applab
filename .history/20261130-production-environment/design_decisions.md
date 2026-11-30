# 設計の判断: 開発兼検証環境と本番環境を分け、リリース、本番の調査、監視とメールでの通知を作る

変更要件定義書: `.history/20261130-production-environment/change_requirements.md`
issue: GitHub #3

言語、フレームワーク、DB、画面の技術は、既存設計（`docs/detail_design.md` 第 1 章。Python 3.14 + FastAPI、Vue + Vuetify、SQLite、docker-py）をそのまま引き継ぐ。承認が要ったのは、この変更で新しく足す部品の 5 つ。

| 判断 | 承認された内容 | 理由と出典 | 承認日 |
|---|---|---|---|
| 本番の調査の中継の作り方 | 基盤に中継を自作する。Python の asyncio で HTTP の中継を作り、許す操作の表で判定して記録する。`docker exec` は送られてくる中身（作成の通信の本文）を読んで、実行するコマンドを記録する。通信の切り替え（Upgrade）のあとは、両方向にそのまま流す | 出来合いの道具は、メソッドとパスの正規表現で許す操作を決めるもの（wollomatic/socket-proxy）や、中身を見るのがコンテナの作成だけのもの（sockguard）で、`docker exec` で実行したコマンドを記録できず、`RQ-FT-RECORD-RELAY-OPERATIONS` を満たさない。https://github.com/wollomatic/socket-proxy 、https://github.com/CodesWhat/sockguard （確認日 2026-11-30） | 2026-11-30 |
| 本番環境のコンテナのイメージ | 環境と同じ取得元（Docker 社の apt）から `docker-ce` と compose のプラグインだけを入れたイメージを作る。もとは `debian:bookworm-slim` | 開発兼検証環境（`environment/Dockerfile`。`node:22-bookworm` に Docker 社の apt から `docker-ce` を入れる）と、Docker と compose の版をそろえ、「確かめた版が本番で動かない」原因を減らすため | 2026-11-30 |
| メールの送信に使うライブラリ | Python の標準ライブラリ `smtplib` を、`asyncio.to_thread` で別のスレッドで動かす | 依存が増えない。接続テスト（`external/mail/docs/research.md` の 3）で使ったものと同じ。送るのは 1 日に数十通。比べた aiosmtplib は 5.1.3 が最新で、5.1.2 より前に STARTTLS の脆弱性があった。https://tracker.debian.org/pkg/aiosmtplib （確認日 2026-11-30） | 2026-11-30 |
| 監視の動かし方 | 基盤の起動のとき（FastAPI の lifespan。`src/applab/main.py`）に、1 分ごとに回る asyncio の処理を 1 つ始める。90 日を過ぎた中継の記録を消す処理も同じところで動かす | 基盤は uvicorn の 1 つのプロセスで動く（`Dockerfile` の起動のコマンドにワーカーの数の指定が無い）ので、監視が二重に動かない。要件は基盤が動いている間の監視だけを求める | 2026-11-30 |
| E2E テストとモックの方式（メール） | E2E テストは、mock と real のどちらのモードでも、E2E の compose に Mailpit（`axllent/mailpit`）のコンテナを足し、届いたメールを Mailpit の API で確かめる。単体テストは `smtplib` を差し替えて、送った中身と送り直しの回数を確かめる | 開発用の Mac からは社内のメールサーバーに届かない（依頼者 2026-11-30）。社内のメールサーバーでの確認は `RQ-OP-CONFIRM-MAIL-ON-SERVER`（本番のサーバーで手で確かめる）で行う。Mailpit は調べた中で v1.34.0 が最も新しい（SMTP のサーバーが落ちる脆弱性を直した版）。https://newreleases.io/project/github/axllent/mailpit/release/v1.34.0 （確認日 2026-11-30） | 2026-11-30 |
