# 技術選定のための公式情報の調査結果（確認日: 2026-11-28）

コードの作成、ファイルの作成（プロジェクト内）、採否の判断はしていません。Samba の man ページ 5 本だけ、文字列を抜き出すためにスクラッチパッド `/private/tmp/claude-501/-Users-notfolder-Documents-ai-applab/1ccc5683-e1c5-4994-840e-cd3dcf279e33/scratchpad/samba-docs/` に一時保存しました（消して構いません）。
外部への問い合わせに、プロジェクト名・接続先・認証情報は含めていません。
確認日はすべて 2026-11-28 なので、表では列を省き、ここにまとめて書きます。

---

## A. フロントエンド

### A-0. 共通（Vite と Node.js）

| 項目 | 内容 | 出典 URL |
|---|---|---|
| Vite 最新の安定版 | 8.4.0（2026-11-26 公開）。最新メジャーは 8。npm の `previous` タグは 6.4.6 | https://registry.npmjs.org/vite |
| Vite が要求する Node.js | `^20.19.0 \|\| >=22.12.0`（公式ガイドの記載は「20.19+, 22.12+」） | https://vite.dev/guide/ 、https://registry.npmjs.org/vite |
| Vite のサポート範囲 | 通常の修正は 8.4 のみ。重要な修正とセキュリティ修正は 7.3 と 8.3。セキュリティ修正のみは 6.4 と 8.2。それ以前はサポート外。メジャーはおおむね年 1 回 | https://vite.dev/releases |
| Vite ライセンス | MIT | https://registry.npmjs.org/vite |
| Node.js の状態 | 26 系: 2026-10-28 から LTS、EOL 2029-04-30。24 系: LTS、EOL 2028-04-30。22 系: EOL 2027-04-30。Node 20 は一覧の上位 6 件に出ず未確認 | https://endoflife.date/api/nodejs.json |

### A-1. Vue 3 + Vuetify + Vite

| 項目 | 内容 | 出典 URL |
|---|---|---|
| Vue 最新の安定版 | 3.5.46（2026-11-20 公開）。3.6 は rc 段階（3.6.0-rc.17、2026-11-27）で安定版ではない | https://registry.npmjs.org/vue |
| Vue サポート | 3.5 系がサポート中。固定のリリース周期と LTS の定めは公式ページに無い。Vue 2 は 2.7.16 が最終で 2023-12-31 に EOL | https://vuejs.org/about/releases 、https://endoflife.date/api/vue.json |
| Vue ライセンス | MIT | https://registry.npmjs.org/vue |
| Vuetify 最新の安定版 | 4.3.5（2026-11-26 公開）。npm の `latest` は 4 系 | https://registry.npmjs.org/vuetify |
| Vuetify 4 系の状態 | Active。初回リリース 2026-02-23 | https://github.com/vuetifyjs/vuetify/blob/master/packages/docs/src/pages/en/introduction/long-term-support.md |
| Vuetify 3 系の状態 | Maintained（LTS）。LTS 開始 2026-07-27、LTS 終了 2027-07-27。最新は 3.13.8（2026-11-17 公開、npm タグ `v3-stable`） | 同上、https://registry.npmjs.org/vuetify |
| Vuetify の LTS 方針 | 「前のメジャーに対し、重大な不具合とセキュリティの修正を 12 か月提供」。本文には「前メジャーの最新マイナーに最低 6 か月」とも書かれている | 同上 |
| Vuetify 2 系 | Archived（LTS 終了 2025-01-23） | 同上 |
| Vuetify 4 の依存 | peer: `vue ^3.5.0 \|\| ^3.6.0-0`、`vite-plugin-vuetify >=2.1.0`、`typescript >=4.7` | https://registry.npmjs.org/vuetify |
| Vuetify ライセンス | MIT | https://registry.npmjs.org/vuetify |
| Vue Router 最新版 | 5.5.3（2026-11-26 公開）。4 系は 4.6.5（2026-11-13、タグ `v4-latest`）。5 系の peer は `vue ^3.5.34 …`、`vite ^7.3.0 \|\| ^8.0.0`、`pinia ^3.0.4 \|\| ^4.0.2` | https://registry.npmjs.org/vue-router |
| Pinia 最新版 | 4.1.0（2026-10-14 公開）。peer: `vue ^3.5.11`、`typescript >=5.6.0` | https://registry.npmjs.org/pinia |
| @vitejs/plugin-vue | 6.0.11（2026-11-12）。Vite 5〜8 に対応 | https://registry.npmjs.org/@vitejs/plugin-vue |
| 保守状況 | Vue・Vuetify・Vue Router とも 2026-11 に公開あり | 上記 npm |

### A-2. サーバー側テンプレート（Jinja2）+ htmx

| 項目 | 内容 | 出典 URL |
|---|---|---|
| Jinja2 最新の安定版 | 3.1.6（2025-03-05 公開）。Python 3.7 以上 | https://pypi.org/pypi/Jinja2/json |
| Jinja2 ライセンス | BSD-3-Clause | https://github.com/pallets/jinja |
| Jinja2 保守状況 | 最終リリースは 2025-03-05、リポジトリへの最終 push は 2025-06-14。アーカイブはされていない。約 1 年 8 か月リリースが無い | https://api.github.com/repos/pallets/jinja |
| htmx 最新の安定版 | 2 系と 4 系が並立。npm の `latest` は 2.0.11（npm 公開 2026-09-22、GitHub リリース 2026-11-01）。4.0.2（2026-11-18）は npm では `next` タグ | https://registry.npmjs.org/htmx.org 、https://github.com/bigskysoftware/htmx/releases |
| htmx 4 系の扱い | 公式サイトは 4.0 を「リリース済み」と告知。ただし「2.x 利用者が意図せず上がらないよう npm では latest にしていない。2027 年のどこかで latest にする」と記載。サイトの導入例は 2.0.11 | https://htmx.org/ |
| htmx サポート | 1.x は「永続的にサポート」と記載。2.x の期限の記載は見つからず未確認 | https://htmx.org/ |
| htmx ライセンス | 0BSD | https://registry.npmjs.org/htmx.org |
| htmx 保守状況 | 2026-11 にリリースと push あり | https://api.github.com/repos/bigskysoftware/htmx |
| ビルド環境 | htmx は配布ファイルを読み込むだけで使える（Node と Vite は必須ではない） | https://htmx.org/ |

### A-3. React + MUI + Vite

| 項目 | 内容 | 出典 URL |
|---|---|---|
| React 最新の安定版 | 19.3.1（2026-10-14 公開）。react-dom も 19.3.1 | https://registry.npmjs.org/react |
| React サポート | 19 系がサポート中。LTS の定めは無い | https://endoflife.date/api/react.json |
| React ライセンス | MIT | https://registry.npmjs.org/react |
| MUI（@mui/material）最新の安定版 | 9.6.0（2026-11-23 公開）。v9 の初回リリースは 2026-04-08。v10 は alpha（2027-04 予定） | https://registry.npmjs.org/@mui/material 、https://github.com/mui/material-ui/blob/master/docs/data/material/getting-started/support/support.md |
| MUI サポート | v9: 現行の安定メジャー（継続サポート）。v7: LTS（セキュリティと退行のみ）。v6 以前: サポート外。v8 は Material UI には無い（表に行が無い）。方針は「現行メジャーの 1 つ前にセキュリティ更新と退行修正を提供」。期限の日付は書かれていない | 同上 |
| MUI の依存 | peer: `react ^17 \|\| ^18 \|\| ^19`、`@emotion/react ^11.5.0`、`@emotion/styled ^11.3.0` | https://registry.npmjs.org/@mui/material |
| MUI ライセンス | MIT（有償サポートは Core には無いと記載） | 同上 |
| @vitejs/plugin-react | 6.3.0（2026-11-09）。peer は `vite ^8.0.0` | https://registry.npmjs.org/@vitejs/plugin-react |
| 保守状況 | React は 2026-10、MUI は 2026-11 に公開あり | 上記 npm |

---

## B. リバースプロキシ

### B-1. Caddy

| 項目 | 内容 | 出典 URL |
|---|---|---|
| 1. 外部認証への問い合わせ | `forward_auth` で可能。認証サービスへ URI を書き換えた GET を送り、2xx なら `copy_headers` に挙げた応答ヘッダーを元のリクエストに写して次の処理（`reverse_proxy`）へ進む。2xx 以外は認証サービスの応答をそのまま利用者に返す。`A>B` でヘッダー名を変えて写せる | https://caddyserver.com/docs/caddyfile/directives/forward_auth |
| 1. WebSocket への適用 | `forward_auth` のページに WebSocket の記載は無い（未確認）。`reverse_proxy` は「HTTP の Upgrade リクエストを行ってから双方向トンネルに移る」と書かれており、`forward_auth` は同じルート上の前段のハンドラー。実機での確認が要る | https://caddyserver.com/docs/caddyfile/directives/reverse_proxy |
| 2. 実行中のポートと転送先の追加・削除 | admin API で可能。`POST /load`（全体の置き換え）、`/config/[path]` への GET/POST/PUT/PATCH/DELETE、`@id` を付けた要素への `/id/[id]`。例: `DELETE /config/apps/http/servers/<名前>` でそのサーバーだけ止まる。「設定変更は軽量で停止時間ゼロ。新しい設定が失敗したら古い設定に戻る」と記載。同時更新は `Etag` と `If-Match` で防ぐ | https://caddyserver.com/docs/api |
| 2. サーバーを新しく足す操作 | API ページの例は既存サーバーの `listen` への追加まで。`/config/apps/http/servers/<新しい名前>` へ書く例そのものは載っていない（POST/PUT の一般規則から可能と読める。実機確認が要る） | https://caddyserver.com/docs/api |
| 2. リロード時の既存 WebSocket | 既定では、設定をリロードすると WebSocket は強制的に閉じられる（双方に Close を送る）。`stream_close_delay` を指定すると、指定時間はリロード後も開いたままにできる。`stream_timeout` は上限時間 | https://caddyserver.com/docs/caddyfile/directives/reverse_proxy |
| 2. admin API を切った場合 | `admin off` にすると、停止と起動なしでは設定変更ができなくなる（`caddy reload` も admin API を使う） | https://caddyserver.com/docs/caddyfile/options |
| 3. 上流が落ちているときの独自エラー | `handle_errors` ブロックで `respond "文言"` を返せる。状態コードで絞れる（`handle_errors 502 { … }`、`5xx`）。`{err.status_code}` などが使える。注意: 文書は「`reverse_proxy` が上流から受け取ったエラー状態の応答は、エラールートを起動しない」と書く（それは `handle_response` で扱う）。接続失敗がエラールートに入ることは文書には明記が無く、ソースコードで 502（タイムアウトは 504、上流なしは 503）のエラーを返していることを確認した | https://caddyserver.com/docs/caddyfile/directives/handle_errors 、https://github.com/caddyserver/caddy/blob/master/modules/caddyhttp/reverseproxy/reverseproxy.go |
| 4. TLS（社内認証局の証明書） | `tls cert.pem key.pem` で PEM の証明書と秘密鍵を指定できる | https://caddyserver.com/docs/caddyfile/directives/tls |
| 4. HTTP のままの運用 | サイトアドレスに `http://` を付けると自動 HTTPS が働かない。全体オプション `auto_https off` もある | https://caddyserver.com/docs/automatic-https 、https://caddyserver.com/docs/caddyfile/options |
| 5. 最新の安定版 | v2.11.9（2026-11-05 公開） | https://github.com/caddyserver/caddy/releases |
| 5. ライセンス | Apache-2.0 | https://github.com/caddyserver/caddy |
| 5. 公式 Docker イメージ | `caddy`（Docker Official Image、最終更新 2026-11-23）。コンテナ内の `caddy reload` でリロード。Caddyfile を単体ファイルでマウントすると、エディターが inode を変えたときリロードが効かないことがあるとの注意あり | https://hub.docker.com/_/caddy |
| 5. 保守状況 | 最終 push 2026-11-24。サポート期限の公式な表は見つからず未確認 | https://api.github.com/repos/caddyserver/caddy |

### B-2. Traefik

| 項目 | 内容 | 出典 URL |
|---|---|---|
| 1. 外部認証への問い合わせ | ForwardAuth ミドルウェアで可能。「2XX なら許可して元のリクエストを実行、それ以外は認証サービスの応答を返す」。`authResponseHeaders` に挙げたヘッダーを認証サービスの応答から転送リクエストへ写す（同名の既存ヘッダーは置き換え）。`authResponseHeadersRegex` で正規表現指定も可 | https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/forwardauth/ |
| 1. WebSocket への適用 | ForwardAuth のページに WebSocket の記載は無い（未確認）。v3.8 の文書に WebSocket 専用ページも見つからなかった。実機確認が要る | 同上 |
| 2. エントリポイント（待ち受けポート） | 起動時の設定（旧称: 静的設定）に属する。公式の概要は「起動時の設定はプロバイダーへの接続と、待ち受けるエントリポイントを定義する」と書く。アドレスの書式は `[host]:port[/tcp\|/udp]` で 1 エントリポイント 1 ポート。ポート範囲の書式は載っていない。実行中にエントリポイントを足す手段の記載は無い | https://doc.traefik.io/traefik/getting-started/configuration-overview/ 、https://doc.traefik.io/traefik/reference/install-configuration/entrypoints/ |
| 2. 動的設定の範囲 | ルーター、サービス、ミドルウェア、TLS 証明書はルーティング設定（旧称: 動的設定）で、「リクエストの中断や接続の切断なしにホットリロードされる」。file provider は `watch`（既定 true）でファイルの変更を検知。HTTP provider は `endpoint` を `pollInterval`（既定 5 秒）で取りに行く（形式は file provider と同じ YAML/JSON）。ルーターは既存のエントリポイント名を参照するだけ | 同上、https://doc.traefik.io/traefik/reference/install-configuration/providers/others/file/ 、https://doc.traefik.io/traefik/reference/install-configuration/providers/others/http/ |
| 2. 100 ポートへの当てはめ | 文書から読み取れること: 100 個のエントリポイントを起動時にすべて定義しておき、各ポートのルーターとサービスだけを動的に足し引きする形になる（この構成を名指しした公式の記述は無い） | 上記 |
| 2. リロード時の既存 WebSocket | 動的設定の変更は「接続の切断なし」と記載。WebSocket を名指しした記載は無い（未確認）。Docker ではファイル単体のバインドマウントだと更新が届かなくなることがあり、親ディレクトリをマウントして `directory` を使うよう注意書きあり | 上記 |
| 3. 上流が落ちているときの独自エラー | Errors ミドルウェアで、状態コードの範囲に対して別のサービスが返すページに差し替えられる。`service` は必須で、文言を設定に直接書く方法は載っていない（エラーページを返すサービスが別に要る）。Traefik 自身が出す 502/503/504 に効くかはページに明記が無い（未確認。設定例は 502〜504 を範囲に含む） | https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/errorpages/ |
| 4. TLS（社内認証局の証明書） | 動的設定の `tls.certificates` に `certFile` と `keyFile` を書く。`tls.stores.default.defaultCertificate` で既定の証明書も指定可。実行中に追加・削除できる | https://doc.traefik.io/traefik/reference/routing-configuration/http/tls/tls-certificates/ |
| 4. HTTP のままの運用 | TLS はルーターの `tls` 欄で有効にする方式（「HTTPS を扱うルーターは tls 欄を指定する」）。指定しなければ HTTP と読めるが、その旨を明記した文は確認できていない | 同上 |
| 5. 最新の安定版 | v3.8.0（2026-11-23 公開） | https://github.com/traefik/traefik/releases |
| 5. サポート | 3.8: 通常サポート。3.7: 通常サポートは 2026-11-23 で終了、セキュリティのみ。3.6: 2026-08-16 終了。各マイナーは一般提供から 6 か月。公式表では 2.11 のセキュリティサポートは 2026-09-07 までだが、v2.11.64 が 2026-11-23 に出ている（表と実際が合わない） | https://doc.traefik.io/traefik/deprecation/releases/ |
| 5. ライセンス | MIT | https://github.com/traefik/traefik |
| 5. 公式 Docker イメージ | `traefik`（Docker Official Image、タグ `v3.8.0`、最終更新 2026-11-24） | https://hub.docker.com/_/traefik |
| 5. 保守状況 | 最終 push 2026-11-27 | https://api.github.com/repos/traefik/traefik |

### B-3. nginx（OSS 版）

| 項目 | 内容 | 出典 URL |
|---|---|---|
| 1. 外部認証への問い合わせ | `auth_request <uri>` で可能。サブリクエストが 2xx なら許可、401/403 なら拒否、その他はエラー扱い。`auth_request_set $変数 値` で、認証リクエスト完了後に `$upstream_http_*`（認証サービスの応答ヘッダー）を変数に入れられる。上流へ付けるには `proxy_set_header` でその変数を渡す | https://nginx.org/en/docs/http/ngx_http_auth_request_module.html |
| 1. モジュールの有無 | 既定ではビルドされない（`--with-http_auth_request_module` が要る）。nginx.org 公式パッケージのビルド定義（Debian、Alpine、RPM）にはこのオプションが入っている。Docker 公式イメージはこのパッケージを使う | 同上、https://github.com/nginx/pkg-oss |
| 1. WebSocket への適用 | `auth_request` のページに WebSocket の記載は無い（未確認）。WebSocket は `location` で `Upgrade` と `Connection` ヘッダーを明示的に渡して中継する方式なので、同じ `location` に `auth_request` を書く形になる。実機確認が要る | https://nginx.org/en/docs/http/websocket.html |
| 2. 実行中のポートと転送先の追加・削除 | OSS 版に設定 API は無く、設定ファイルを書き換えて reload（HUP）する。reload でマスターが「構文を確認し、新しい待ち受けソケットを開く。失敗したら元の設定で動き続ける。成功したら新しいワーカーを起動し、古いワーカーに穏やかな終了を求める」。`listen` は 1 行 1 ポートで、ポート範囲の書式は http の文書に無い | https://nginx.org/en/docs/control.html 、https://nginx.org/en/docs/http/ngx_http_core_module.html |
| 2. リロード時の既存 WebSocket | 「古いワーカーは待ち受けソケットを閉じ、既存のクライアントの処理を続ける。全クライアントの処理が終わると終了する」。既存の接続は reload では切れず、古いワーカーが残り続ける。`worker_shutdown_timeout` を設定すると、その時間の後に開いている接続を閉じる。無通信 60 秒で切れる既定値（`proxy_read_timeout`）は別にある | https://nginx.org/en/docs/control.html 、https://nginx.org/en/docs/ngx_core_module.html 、https://nginx.org/en/docs/http/websocket.html |
| 3. 上流が落ちているときの独自エラー | `error_page 502 503 504 /50x.html;` や名前付き location（`@fallback`）へ内部転送できる。`=200` などで応答コードも変えられる。文言を直接返すには転送先の location で `return` を使う（`return` は rewrite モジュールの文書で、今回は未読） | https://nginx.org/en/docs/http/ngx_http_core_module.html |
| 3. 名前解決できない場合 | `proxy_pass` に変数を使うと、名前は `resolver` で実行時に解決される。変数を使わずホスト名を書いた場合の起動時の挙動（名前解決できないと起動・reload に失敗するか）は今回の文書では未確認 | https://nginx.org/en/docs/http/ngx_http_proxy_module.html |
| 4. TLS / HTTP | `listen … ssl` と証明書ファイルの指定で HTTPS（`ssl_certificate` のページは未読）。`listen 80` のみなら HTTP のまま | https://nginx.org/en/docs/http/ngx_http_core_module.html |
| 5. 最新版 | mainline 1.31.10、stable 1.30.8（どちらも 2026-11-23 公開） | https://nginx.org/en/download.html 、https://github.com/nginx/nginx/releases |
| 5. ライセンス | BSD-2-Clause | https://github.com/nginx/nginx |
| 5. 公式 Docker イメージ | `nginx`（Docker Official Image、最終更新 2026-11-26）。`latest` は mainline、`stable` は 1.30.8。`/etc/nginx/templates/*.template` を起動時に envsubst で展開する機能あり | https://hub.docker.com/_/nginx |
| 5. 保守状況 | 最終 push 2026-11-27。WebSocket 中継に以前必要だった `proxy_http_version 1.1` は 1.29.7 から既定 | https://api.github.com/repos/nginx/nginx 、https://nginx.org/en/docs/http/ngx_http_proxy_module.html |

---

## C. Samba

### C-0. Samba 本体

| 項目 | 内容 | 出典 URL |
|---|---|---|
| 最新の安定版 | 4.25.1（2026-10-23）。4.25.0 は 2026-09-24 | https://www.samba.org/samba/history/ |
| 系列ごとの状態 | 4.25: 現行安定版（保守モード 2027-03、セキュリティのみ 2027-09、EOL 2028-03）。4.24: 保守モード（EOL 2027-09、最新 4.24.8）。4.23: セキュリティ修正のみ（EOL 2027-03、最新 4.23.13）。4.22: 終了（EOL 2026-09） | https://wiki.samba.org/index.php/Samba_Release_Planning |
| 方針 | 各系列は 完全サポート 6 か月 → 保守 6 か月 → セキュリティのみ 6 か月、合計約 18 か月 | 同上 |
| ライセンス | GPL-3.0-or-later | https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/samba |

### C-1〜C-5. コンテナの候補

| 候補 | 最終更新日 | 保守状況 | ライセンス | 同梱の Samba | 出典 URL |
|---|---|---|---|---|---|
| (1) Debian か Alpine の公式イメージ + samba パッケージ（自作） | パッケージ: Alpine 3.24 は 2026-05-28 ビルド | Debian 13 は EOL 2030-06-30、Alpine 3.24 は EOL 2028-06-01 | Samba は GPL-3.0-or-later | Debian 13（trixie）: 4.22.11（上流では 4.22 系は EOL。Debian が独自に保守）、trixie-backports: 4.24.7。Debian 12: 4.17.12。Alpine 3.24: 4.23.8-r0、Alpine 3.23: 4.22.10、Alpine edge: 4.23.10。どれも 4.25 系ではない | https://sources.debian.org/api/src/samba/ 、https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/samba 、https://endoflife.date |
| (2) ghcr.io/servercontainers/samba | リポジトリの最終 push 2026-07-11、Docker Hub 側のイメージ 2026-07-15 | アーカイブされていない。約 4 か月更新なし。README は Docker Hub から ghcr.io への移行を勧めている。ghcr.io 側のタグ日付は未確認 | LICENSE ファイルが無い（GitHub の判定も「なし」）。利用条件は未確認 | 4.23.8（Alpine 3.24.1。タグ `a3.24.1-s4.23.8-r0`） | https://github.com/ServerContainers/samba 、https://hub.docker.com/r/servercontainers/samba |
| (3) crazy-max/docker-samba | リポジトリの最終 push 2026-11-27。最新リリース 4.23.8-r0（2026-07-17）。`edge` タグは 2026-11-27 | 保守されている | MIT | 4.23.8-r0（Alpine 3.24）。イメージ名は `crazymax/samba` と `ghcr.io/crazy-max/samba`。設定は `/data/config.yml` と環境変数 | https://github.com/crazy-max/docker-samba 、https://hub.docker.com/r/crazymax/samba |
| (4) dperson/samba | リポジトリの最終 push 2024-03-08。Docker Hub の `latest` は 2021-03-31、イメージ全体の最終更新 2021-07-30 | アーカイブ指定は無いが、イメージは 5 年以上更新されていない。未解決の課題 101 件 | AGPL-3.0 | 未確認（Alpine の当時のパッケージ。版の表示なし） | https://github.com/dperson/samba 、https://hub.docker.com/r/dperson/samba |
| (5) quay.io/samba.org/samba-server | イメージ `latest` は 2026-11-19。リポジトリの最終 push 2026-11-11。最新リリース v0.9（2026-06-18） | 保守されている | GPL-3.0 | `latest` はベースの配布物のパッケージ（Fedora 44 または CentOS Stream 10）。具体的な版は未確認。`nightly` はリリース前のビルド。設定は sambacc の JSON（`SAMBACC_CONFIG`） | https://github.com/samba-in-kubernetes/samba-container 、https://quay.io/repository/samba.org/samba-server |

### C-6. Samba の公式ドキュメントで確かめた操作

| 項目 | 内容 | 出典 URL |
|---|---|---|
| `include` | 別の設定ファイルをその場に書いたものとして取り込む。`%u`、`%P`、`%S` 以外の置換が使える。`include = registry` は特別で、グローバル設定を registry から読み、registry の共有も自動で有効になる | https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html |
| `smbcontrol all reload-config` | `reload-config` は「デーモンに smb.conf の再読み込みを強制する」。smbd、nmbd、winbindd に送れる。既存の接続への影響は man ページに記載が無く未確認 | https://www.samba.org/samba/docs/current/man-html/smbcontrol.1.html |
| registry の共有設定（`net conf`） | `registry shares = yes`（既定 no。`config backend = registry` なら自動で yes）。registry の共有は「起動時ではなく、実行時に必要になった時点で smbd が読む」。同名なら smb.conf の共有が優先。`net conf addshare <共有名> <パス> [writeable={y\|N} [guest_ok={y\|N} [comment]]]`、`net conf setparm <区分> <パラメーター> <値>`（区分が無ければ作る）、`net conf delshare <共有名>` | 同上 smb.conf.5、https://www.samba.org/samba/docs/current/man-html/net.8.html |
| usershare | root 以外の利用者が共有を足す仕組み。`usershare path` のディレクトリ（root 所有、グループ書き込み、スティッキービット、1770）と `usershare max shares`（既定 0 = 無効）を設定し、`net usershare add <共有名> <パス> [comment [acl] [guest_ok=[y\|n]]]`、`net usershare delete` を使う。既定では共有するディレクトリが作成者の所有である必要がある（`usershare owner only`） | 同上 |
| `valid users` | その共有にログインを許す利用者の一覧。空（既定）なら誰でも可。`invalid users` にも入っていれば拒否。`@`、`+`、`&` でグループ指定。`[global]` に書くと副作用があるとの注意あり | https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html |
| `read list` | 読み取り専用にする利用者の一覧。`read only` の値に関係なく書き込み不可 | 同上 |
| `write list` | 読み書きを許す利用者の一覧。`read only` の値に関係なく書き込み可。`read list` と `write list` の両方に入っている利用者は書き込み可 | 同上 |
| 利用者の追加（非対話） | `smbpasswd -a <利用者>` で追加（root のみ）。既定のバックエンドでは、その利用者が先に OS の `/etc/passwd` に存在する必要がある。`-s` は「プロンプトを出さず、標準入力からパスワードを読む」。`pdbedit -a -u <利用者>` でも追加でき、`-t`（`--password-from-stdin`）は標準入力から読む（パスワードを 2 回、それぞれ改行で終える）。pdbedit は OS 側のパスワード同期を行わない | https://www.samba.org/samba/docs/current/man-html/smbpasswd.8.html 、https://www.samba.org/samba/docs/current/man-html/pdbedit.8.html |
| 利用者の無効化と削除 | `smbpasswd -d <利用者>` で無効化（以後 SMB の認証はすべて失敗）、`-e` で有効化、`-x` で削除。`pdbedit -c "[D]"` でも無効化フラグを設定できる。無効化が既に接続中のセッションを切るかは記載が無く未確認 | 同上 |
| サーバー側の待ち受けポート | `server smb transports`（旧名 `smb ports`）で変更可。例 `tcp:1445`。既定は `tcp, nbt`（445 と 139） | https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html |

### C-7. 445 以外のポートへのクライアント接続

| 項目 | 内容 | 出典 URL |
|---|---|---|
| Windows（従来） | SMB クライアントの接続先ポートは TCP 445 に固定で変更できなかった | https://techcommunity.microsoft.com/blog/filecab/smb-alternative-ports-now-supported-in-windows-insider/3974509 |
| Windows 11 24H2 / Windows Server 2025 以降 | 別ポートへの接続に対応。条件は Windows 11 24H2 以降または Windows Server 2025 以降、管理者権限、サーバー側がそのポートで待ち受けていること。方法は `NET USE <ドライブ>: \\server\share /TCPPORT:<ポート>` または `New-SmbMapping -LocalPath <ドライブ>: -RemotePath \\server\share -TcpPort <ポート>`（管理者として実行）。Windows の SMB サーバーは TCP の待ち受けポートを変えられないが「Samba などは可能」と記載 | https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-ports |
| Windows のエクスプローラー | エクスプローラーの画面や `\\server\share` の書式でポートを指定する方法は、どちらの公式ページにも書かれていない（未確認）。載っているのはコマンドでのドライブ割り当てだけ。Windows 10 と Windows 11 23H2 以前は対象外 | 同上 2 件 |
| macOS の Finder | Apple の公式ガイドが載せる書式は `smb://DNSname/sharename` と `smb://IPaddress/sharename` のみで、ポート番号の記載は無い（未確認）。`smb://server:ポート/share` で接続できたという報告は利用者フォーラムにあるが、失敗の報告もあり、公式の裏付けは取れていない | https://support.apple.com/guide/mac-help/servers-shared-computers-connect-mac-mchlp3015/mac 、https://support.apple.com/guide/mac-help/connect-mac-shared-computers-servers-mchlp1140/mac |

---

## 選定で注意すべき事実

**フロントエンド**
- Vuetify は 4 系が現行（4.3.5）で、3 系は 2026-07-27 から LTS に入り、2027-07-27 に終わる。チームの経験が 3 系なら、3 系で作ると残り約 8 か月で期限が来る。
- Vue Router は 5 系、Pinia は 4 系が `latest`。Vue Router 5 は Vite 7.3 以上と Vue 3.5.34 以上を要求する。
- Vite 8 は Node.js 20.19 以上または 22.12 以上が必要。@vitejs/plugin-react 6 は Vite 8 専用。
- MUI は v9 が現行で、LTS は v7 のみ。v8 は Material UI には存在しない。
- htmx は 2 系（npm の latest、2.0.11）と 4 系（4.0.2、npm では next）が並立しており、公式は 2027 年に 4 系を latest にすると予告している。
- Jinja2 は 2025-03 の 3.1.6 以降リリースが無い。

**リバースプロキシ**
- 3 候補とも、外部認証への問い合わせと応答ヘッダーの引き渡しは公式文書に書かれている。WebSocket の接続にその認証が効くことを明記した文書は、3 候補とも見つからなかった。
- Traefik の待ち受けポート（エントリポイント）は起動時の設定で、実行中に足す方法は文書に無い。動的に変えられるのはルーター、サービス、ミドルウェア、証明書。
- Caddy は admin API でサーバー（待ち受け）ごと追加・削除できるが、既定では設定のリロード時に WebSocket が強制的に閉じられる。`stream_close_delay` で猶予を付けられる。
- nginx は reload で既存の接続を切らないが、その接続が終わるまで古いワーカープロセスが残る。長く続く WebSocket があると、reload のたびに古いワーカーが積み上がる。`worker_shutdown_timeout` を付けると、その時間で切られる。
- 上流が落ちているときの文言: Caddy は `handle_errors` と `respond` で設定内に文言を書ける（接続失敗でエラールートに入ることは文書ではなくソースで確認）。nginx は `error_page` で可能。Traefik の Errors ミドルウェアはエラーページを返す別サービスが必須で、Traefik 自身が出す 502 に効くかは文書に明記が無い。
- nginx で上流のホスト名を実行時に解決するには `proxy_pass` に変数を使い `resolver` を設定する必要がある。
- Traefik 2.11 は公式表のサポート終了日（2026-09-07）の後もリリースが出ており、表と実際が合っていない。

**Samba**
- 上流の最新は 4.25.1 だが、Debian 13 の標準は 4.22.11（上流では EOL の系列）、Alpine 3.24 は 4.23.8（上流ではセキュリティ修正のみ、EOL 2027-03）。既製イメージ（servercontainers、crazy-max）も 4.23.8。
- dperson/samba はイメージが 2021 年から更新されておらず、ライセンスは AGPL-3.0。
- servercontainers/samba はライセンスファイルが無い。
- quay.io/samba.org/samba-server は Kubernetes 向けの計画から出たイメージで、設定は sambacc の JSON を使う。同梱の Samba の版は確認できていない。
- 共有を実行中に足す方法は 3 通り文書にある: smb.conf（include を含む）を書き換えて `smbcontrol all reload-config`、registry の共有（`net conf addshare`。smbd が必要時に読むので再読み込みの指示が要らない）、usershare。reload と利用者の無効化が既存の接続にどう影響するかは man ページに記載が無い。
- `smbpasswd -a` は、既定では利用者が OS のアカウントとして先に存在している必要がある。
- 445 以外のポート: Samba 側は `server smb transports` で変えられる。Windows は 11 24H2 / Server 2025 以降だけがコマンド（`NET USE /TCPPORT`、`New-SmbMapping -TcpPort`、管理者権限）で接続でき、エクスプローラーからポートを指定する方法は公式文書に無い。それより前の Windows は 445 固定。macOS の Finder はポート指定が公式文書に無く、実機確認が要る。

**未確認のまま残した項目（実機か追加調査が要る）**
- 3 つのプロキシそれぞれで、WebSocket の Upgrade リクエストに外部認証が効くこと。
- Caddy の admin API で新しいサーバーを 1 件足す具体的な呼び出し。
- Traefik の Errors ミドルウェアが、上流への接続失敗時に働くか。
- nginx の `return` と `ssl_certificate` の文書（今回は未読）、変数なしの `proxy_pass` で名前解決できないときの挙動。
- quay.io/samba.org/samba-server と dperson/samba に入っている Samba の版、ghcr.io/servercontainers/samba のタグ日付。
- macOS の Finder と Windows のエクスプローラーからの 445 以外への接続可否。
- Node.js 20 のサポート期限、htmx 2 系のサポート期限、Caddy のサポート期限の方針。
