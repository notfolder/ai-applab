# 技術選定のための公式情報の調査結果（確認日: 2026-11-28）

読み取り専用の調査だけを行い、ファイルの作成・変更はしていません。値はすべて 2026-11-28 に PyPI、npm レジストリ、Go モジュールプロキシ、GitHub、各公式サイト、endoflife.date から取得したものです。取得できなかった項目は「未確認」と書いています。推奨や採否の判断は含めていません。

途中で GitHub API の回数制限に達したため、一部のリポジトリ（PyJWT、joserfc、SQLAlchemy、SQLModel、uvicorn、pydantic-settings、Starlette、echo）は「アーカイブされているか」「最終 push 日」を GitHub で直接は確認できていません。これらの保守状況は PyPI / Go プロキシのリリース日だけで判断しています。

## A. バックエンドの言語とフレームワーク

### A-1. Python + FastAPI

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| FastAPI 最新版 | 0.165.0（2026-11-18 公開）。0.x 系のまま。PyPI の分類は「4 - Beta」。Python 3.11 以上が必須 | https://pypi.org/project/fastapi/ | 2026-11-28 |
| FastAPI ライセンス | MIT | https://pypi.org/project/fastapi/ | 2026-11-28 |
| FastAPI 保守状況 | 2026-11-15〜11-18 の 4 日間に 4 回リリース。リポジトリは非アーカイブ、最終 push 2026-11-24 | https://github.com/fastapi/fastapi/releases | 2026-11-28 |
| FastAPI の必須依存 | starlette>=1.6.0、pydantic>=2.9.0、anyio、opentelemetry-api>=1.44.0 ほか | https://pypi.org/pypi/fastapi/json | 2026-11-28 |
| Starlette 最新版 | 1.10.0（2026-10-24）、BSD-3-Clause、Python 3.11 以上 | https://pypi.org/project/starlette/ | 2026-11-28 |
| Pydantic 最新版 | 2.14.4（2026-11-19）、MIT | https://pypi.org/project/pydantic/ | 2026-11-28 |
| Python 3.15 | 最新の系列。3.15.0 は 2026-10-09 公開、最新 3.15.2（2026-10-25）。状態は bugfix、サポート終了は 2031-10 予定 | https://devguide.python.org/versions/ 、https://endoflife.date/python | 2026-11-28 |
| Python 3.14 | 最新 3.14.10（2026-10-25）。状態は bugfix（不具合修正は 2027-10 まで）、サポート終了は 2030-10 予定 | 同上 | 2026-11-28 |
| Python 3.13 | 最新 3.13.18（2026-10-25）。状態は security（2026-10 から脆弱性修正のみ）、サポート終了は 2029-10 予定 | 同上 | 2026-11-28 |
| Python 3.10 | 2026-10-01 にサポート終了 | 同上 | 2026-11-28 |
| Python ライセンス | Python Software Foundation License Version 2 | https://github.com/python/cpython/blob/main/LICENSE | 2026-11-28 |

パッチ番号（3.15.2 など）は endoflife.date の値で、python.org のダウンロードページでは直接確認していません。

### A-2. Go（代表として chi。比較用に echo も記載）

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| Go 最新安定版 | go1.27.4（2026-11-10）。1.27.0 は 2026-08-19 公開 | https://go.dev/doc/devel/release 、https://go.dev/dl/?mode=json | 2026-11-28 |
| Go 1 つ前の系列 | go1.26.11（2026-11-10）。1.26.0 は 2026-02-10 公開 | 同上 | 2026-11-28 |
| Go サポート方針 | 各メジャーリリースは、新しいメジャーリリースが 2 つ出るまでサポート。1.26 は 1.28 が出るまで。1.25 は 2026-08-19 に終了 | https://go.dev/doc/devel/release 、https://endoflife.date/go | 2026-11-28 |
| Go ライセンス | BSD-3-Clause | https://github.com/golang/go | 2026-11-28 |
| chi 最新版 | v5.5.0（2026-10-14）、MIT。直近は v5.4.0（2026-10-12）、v5.3.2（2026-08-20）。非アーカイブ、最終 push 2026-11-07 | https://proxy.golang.org/github.com/go-chi/chi/v5/@latest 、https://github.com/go-chi/chi/releases | 2026-11-28 |
| echo 最新版 | v5.4.7 と v4.16.6（どちらも 2026-11-20）、MIT | https://proxy.golang.org/github.com/labstack/echo/v5/@latest 、https://github.com/labstack/echo/blob/master/LICENSE | 2026-11-28 |
| 標準 net/http | Go 本体に含まれる。版とサポートは Go 本体と同じ | https://go.dev/doc/devel/release | 2026-11-28 |

### A-3. Node.js + NestJS / Fastify

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| Node.js 26（コード名 Lithium） | 最新 v26.13.1（2026-11-10）。2026-10-28 から LTS。メンテナンス移行 2027-10-20、終了 2029-04-30 | https://github.com/nodejs/Release/blob/main/schedule.json 、https://nodejs.org/dist/index.json | 2026-11-28 |
| Node.js 24（Krypton） | 最新 v24.22.3（2026-11-10）。2026-10-20 からメンテナンス期間、終了 2028-04-30 | 同上 | 2026-11-28 |
| Node.js 22（Jod） | 最新 22.23.5（2026-11-11、endoflife.date の値）。2025-10-21 からメンテナンス期間、終了 2027-04-30 | 同上、https://endoflife.date/nodejs | 2026-11-28 |
| Node.js 20 | 2026-04-30 にサポート終了 | https://github.com/nodejs/Release/blob/main/schedule.json | 2026-11-28 |
| Node.js ライセンス | MIT 形式の独自ライセンス文（同梱物は個別ライセンス） | https://github.com/nodejs/node/blob/main/LICENSE | 2026-11-28 |
| NestJS 最新版 | @nestjs/core 12.6.3（2026-11-26）、MIT、Node 20 以上。12.0.0 は 2026-08-27 公開（ESM 対応が主題） | https://www.npmjs.com/package/@nestjs/core 、https://github.com/nestjs/nest/releases | 2026-11-28 |
| NestJS 旧系列 | 11 系は 11.2.12（2026-11-25）まで出ている。endoflife.date では 11 系の積極サポートは 2026-08-27 まで、10 系は終了 | https://endoflife.date/nestjs | 2026-11-28 |
| Fastify 最新版 | 5.12.8（2026-11-02）、MIT。5.0.0 は 2024-09-17 公開、LTS 終了日は未定（TBD）。対応 Node は 20/22/24/26 | https://www.npmjs.com/package/fastify 、https://github.com/fastify/fastify/blob/main/docs/Reference/LTS.md | 2026-11-28 |
| Fastify 次期版 | 6.0.0-alpha.6（2026-11-02、プレリリース）。対応 Node は 24/26 の予定 | https://github.com/fastify/fastify/releases | 2026-11-28 |

## B. Docker Engine API クライアント

前提となる Docker Engine 側の事実:

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| Docker Engine 最新版 | 29.10.1（2026-11-24）。29.0 は 2025-11-10 公開。28 系は 2026-05-13 にサポート終了 | https://endoflife.date/docker-engine 、https://github.com/moby/moby/releases | 2026-11-28 |
| Engine 29 系の API バージョン | 29.10 は最大 1.57・最小 1.40。29.3〜29.9 は最大 1.54〜1.56・最小 1.40。29.0〜29.2 は最大 1.52〜1.53・最小 1.44 | https://docs.docker.com/reference/api/engine/ | 2026-11-28 |
| subpath マウントの API | Engine 26.0/26.1 が API 1.45。Mount の VolumeOptions.Subpath は API 1.45 以降 | https://docs.docker.com/reference/api/engine/ | 2026-11-28 |

### B-1. Python: docker（docker-py）

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| 最新版 | 7.2.0（2026-07-09） | https://pypi.org/project/docker/ | 2026-11-28 |
| 直近リリースの間隔 | 7.1.0 が 2024-05-23、7.0.0 が 2023-12-08。7.1.0 から 7.2.0 まで約 2 年 1 か月空いた | https://github.com/docker/docker-py/releases | 2026-11-28 |
| ライセンス | Apache-2.0 | https://pypi.org/project/docker/ | 2026-11-28 |
| 保守状況 | 非アーカイブ、最終 push 2026-11-19、未解決の issue と PR の合計 575 件。Docker 社の組織配下 | https://github.com/docker/docker-py | 2026-11-28 |
| Engine 29 系への対応 | 既定の API バージョンは 1.45（7.2.0 で引き上げ）。Engine 29 系の最小 API（1.40 または 1.44）以上なので接続できる範囲に入る。API 1.46 以降で追加された機能を型付きで扱えるかは未確認 | https://github.com/docker/docker-py/blob/7.2.0/docker/constants.py | 2026-11-28 |
| subpath マウント | 7.2.0 で対応。`docker.types.Mount(..., subpath=...)` が VolumeOptions.Subpath を設定する（ソースで確認）。7.1.0 以前には無い | https://github.com/docker/docker-py/releases/tag/7.2.0 、https://github.com/docker/docker-py/blob/7.2.0/docker/types/services.py | 2026-11-28 |
| 7.2.0 の挙動変更 | `docker.from_env()` が、DOCKER_HOST が未設定のとき Docker CLI のコンテキストに従うようになった | https://github.com/docker/docker-py/releases/tag/7.2.0 | 2026-11-28 |
| 通信方式 | requests と urllib3 に依存する同期クライアント | https://pypi.org/pypi/docker/json | 2026-11-28 |

### B-2. Python: aiodocker

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| 最新版 | 0.27.0（2026-05-27）。その前は 0.26.0（2026-02-17）、0.25.0（2025-12-20）。0.x 系 | https://pypi.org/project/aiodocker/ | 2026-11-28 |
| ライセンス | Apache-2.0 | https://github.com/aio-libs/aiodocker | 2026-11-28 |
| 保守状況 | 非アーカイブ、最終 push 2026-10-05、未解決 28 件。aio-libs 配下。Python 3.10 以上、aiohttp>=3.11.13,<4.0 | https://github.com/aio-libs/aiodocker | 2026-11-28 |
| Engine 29 系への対応 | `api_version="auto"` が既定で、デーモンが返す API バージョンをそのまま使う。29 系での動作確認の記述は未確認 | https://github.com/aio-libs/aiodocker/blob/v0.27.0/aiodocker/docker.py | 2026-11-28 |
| subpath マウント | コンテナ作成は JSON の設定（dict）をそのまま Engine に送る方式。HostConfig.Mounts に VolumeOptions.Subpath を書けば渡る構造だが、専用の引数や型は無く、実機での確認はしていない（未確認） | https://github.com/aio-libs/aiodocker/blob/v0.27.0/aiodocker/containers.py | 2026-11-28 |
| 0.27.0 の互換性のない変更 | イメージの pull/push/build で Engine が進捗ストリームにエラーを返したとき、例外 DockerStreamError を送出するようになった。タグ省略時の pull は latest だけを取得するようになった | https://github.com/aio-libs/aiodocker/blob/v0.27.0/CHANGES.rst | 2026-11-28 |

### B-3. Go: 公式クライアント

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| 旧モジュール github.com/docker/docker | v28.5.2（2025-11-05）で更新停止。Docker v29 から非推奨で、今後更新されないと公式 README に明記 | https://github.com/moby/moby/blob/master/README.md 、https://proxy.golang.org/github.com/docker/docker/@latest | 2026-11-28 |
| 現行モジュール github.com/moby/moby/client | v0.6.3（2026-11-13）。v0.x 系。対になる型定義は github.com/moby/moby/api v1.57.0（2026-11-13） | https://proxy.golang.org/github.com/moby/moby/client/@latest | 2026-11-28 |
| ライセンス | Apache-2.0 | https://github.com/moby/moby | 2026-11-28 |
| 保守状況 | moby/moby は最終 push 2026-11-28。Engine 本体と同じリポジトリで開発 | https://github.com/moby/moby | 2026-11-28 |
| Engine 29 系への対応 | クライアントの最大 API は 1.57、最小は 1.40。Engine 29.10 の最大 1.57 と一致。API バージョンの自動調整は既定で有効 | https://github.com/moby/moby/blob/client/v0.6.3/client/client.go | 2026-11-28 |
| subpath マウント | `mount.VolumeOptions` に `Subpath string` フィールドがある | https://github.com/moby/moby/blob/api/v1.57.0/api/types/mount/mount.go | 2026-11-28 |
| 互換性の注意 | v29 でオプション型が api から client へ移動、フィルターの型が変更。client v0.6.3 にも「次のリリースで削除」と書かれた非推奨の関数がある | https://github.com/moby/moby/releases/tag/docker-v29.0.0 | 2026-11-28 |

### B-4. Node: dockerode

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| 最新版 | 5.0.1（2026-06-24）。5.0.0 は 2026-04-23（uuid 依存の削除と、必要な Node の最低版の引き上げ）。Node 14.17 以上 | https://www.npmjs.com/package/dockerode 、https://github.com/apocas/dockerode/releases | 2026-11-28 |
| ライセンス | Apache-2.0 | https://www.npmjs.com/package/dockerode | 2026-11-28 |
| 保守状況 | 非アーカイブ、最終 push 2026-10-27、未解決 22 件。個人（apocas）のリポジトリで、Docker 社の公式ではない。直近 2 回のリリース内容は主に依存の更新 | https://github.com/apocas/dockerode | 2026-11-28 |
| Engine 29 系への対応 | 通信部分の docker-modem（5.0.7、2026-03-20）は、`version` を指定したときだけ URL に API バージョンを付ける。README のリンク先は API v1.52。29 系での動作確認の記述は未確認 | https://github.com/apocas/docker-modem/blob/master/lib/modem.js 、https://github.com/apocas/dockerode/blob/v5.0.1/README.md | 2026-11-28 |
| subpath マウント | README に「入力のオプションはそのまま Docker に渡す」とある。HostConfig.Mounts に VolumeOptions.Subpath を書けば渡る構造だが、実機での確認はしていない（未確認） | https://github.com/apocas/dockerode/blob/v5.0.1/README.md | 2026-11-28 |

## C. データベースと Python の ORM

| 項目 | 内容 | 出典 URL | 確認日 |
|---|---|---|---|
| SQLite 最新版 | 3.54.1（2026-10-16） | https://www.sqlite.org/index.html | 2026-11-28 |
| SQLite サポート期限 | 3 系に終了日の設定なし（endoflife.date で eol なし） | https://endoflife.date/sqlite | 2026-11-28 |
| SQLite ライセンス | パブリックドメイン | https://www.sqlite.org/copyright.html | 2026-11-28 |
| PostgreSQL 最新版 | 19.0（2026-11-19 公開）。サポート終了 2031-11-19 | https://www.postgresql.org/support/versioning/ | 2026-11-28 |
| PostgreSQL 18 | 18.7、サポート終了 2030-11-14 | 同上 | 2026-11-28 |
| PostgreSQL 17 | 17.12、サポート終了 2029-11-08 | 同上 | 2026-11-28 |
| PostgreSQL 16 / 15 | 16.16（終了 2028-11-09）、15.20（終了 2027-11-11） | 同上 | 2026-11-28 |
| PostgreSQL 14 | 2026-11-12 にサポート終了（最終 14.25） | https://endoflife.date/postgresql | 2026-11-28 |
| PostgreSQL ライセンス | PostgreSQL License（BSD や MIT に近い許諾型） | https://www.postgresql.org/about/licence/ | 2026-11-28 |
| SQLAlchemy 最新版 | 2.1.9（2026-11-16）、MIT、Python 3.11 以上。2.0 系も 2.0.58（2026-11-16）が同日に出ており、2 系列が並行して更新されている | https://pypi.org/project/SQLAlchemy/ | 2026-11-28 |
| SQLModel 最新版 | 0.0.50（2026-11-13）、MIT、分類は「4 - Beta」、0.0.x 系。依存は SQLAlchemy>=2.0.14,<2.2.0 と pydantic>=2.11.0。直近は 0.0.49（2026-11-11）、0.0.48（2026-10-06） | https://pypi.org/project/sqlmodel/ | 2026-11-28 |
| Alembic 最新版 | 1.20.1（2026-10-22）、MIT、Python 3.10 以上。直前は 1.20.0（2026-09-11） | https://pypi.org/project/alembic/ | 2026-11-28 |
| （参考）PostgreSQL ドライバー psycopg | 3.3.9（2026-11-12）、LGPL-3.0-only | https://pypi.org/project/psycopg/ | 2026-11-28 |
| （参考）SQLite の非同期ドライバー aiosqlite | 0.22.1（2025-12-23）、MIT | https://pypi.org/project/aiosqlite/ | 2026-11-28 |

## D. Python の周辺ライブラリ

### D-1. JWT

| ライブラリ | 最新版と公開日 | ライセンス | 保守状況 | 出典 URL | 確認日 |
|---|---|---|---|---|---|
| PyJWT | 2.15.1（2026-09-28） | MIT | 2026 年に 2.13.0（05-21）、2.14.0（09-11）、2.15.0（09-23）、2.15.1 と継続。FastAPI 公式チュートリアルが使用。RSA や ECDSA を使うときは `pyjwt[crypto]` を入れるよう記載 | https://pypi.org/project/PyJWT/ 、https://github.com/fastapi/fastapi/blob/master/docs/en/docs/tutorial/security/oauth2-jwt.md | 2026-11-28 |
| joserfc | 1.8.0（2026-11-03） | BSD-3-Clause | 1.7.5（08-29）、1.7.6/1.7.7（10-18〜19）と継続。Python 3.11 以上 | https://pypi.org/project/joserfc/ | 2026-11-28 |
| Authlib | 1.9.10（2026-11-20） | BSD-3-Clause | 2026-11-16〜11-20 に 4 回リリース | https://pypi.org/project/Authlib/ | 2026-11-28 |
| python-jose | 3.5.0（2025-05-28） | MIT | 最終リリースも最終コミットも 2025-05-28 で、約 1 年半更新なし（リポジトリは非アーカイブ、未解決 124 件）。GitHub の脆弱性データベースに、3.5.0 以下が対象で修正版の無い「重大」の脆弱性（GHSA-3qf3-8w2g-rqmx / CVE-2026-85394、DER 形式の公開鍵でアルゴリズム混同の防御を回避できる、2026-09-03 公開）が登録されている。依存する python-rsa が引退済みという未解決の issue もある | https://pypi.org/project/python-jose/ 、https://github.com/advisories/GHSA-3qf3-8w2g-rqmx 、https://github.com/mpdavis/python-jose/issues/392 | 2026-11-28 |

### D-2. パスワードハッシュ

| ライブラリ | 最新版と公開日 | ライセンス | 保守状況 | 出典 URL | 確認日 |
|---|---|---|---|---|---|
| argon2-cffi | 25.1.0（2025-06-03） | MIT | リリース間隔は長い（前回は 23.1.0、2023-08-15）。リポジトリは最終 push 2026-11-13、未解決 1 件 | https://pypi.org/project/argon2-cffi/ 、https://github.com/hynek/argon2-cffi | 2026-11-28 |
| pwdlib | 0.4.2（2026-11-15） | MIT | 0.x 系、分類は「4 - Beta」。0.4.0〜0.4.2 が 2026-11-14〜15、その前は 0.3.1（2026-08-12）。Python 3.11 以上。argon2-cffi と bcrypt を追加依存として使う。FastAPI 公式チュートリアルが使用 | https://pypi.org/project/pwdlib/ 、https://github.com/frankie567/pwdlib | 2026-11-28 |
| passlib | 1.9.5（2026-11-23） | BSD-3-Clause | 元の作者による開発は 1.7.4（2020-10-08）で止まっていた。2026-11-23 に、別の保守者（GitHub の notypecheck/passlib）が PyPI の passlib という名前で 1.9.5 を公開した。PyPI の説明文には「元のプロジェクトは 2020 年の 1.7.4 以降保守されていない。1.7.5〜1.9.4 は libpass という名前で公開していた。1.9.5 以降は再び passlib で公開する」とある。Python 3.11 以上。名前の引き継ぎの経緯を PyPI の説明文以外の資料では確認していない（未確認） | https://pypi.org/project/passlib/ 、https://pypi.org/project/libpass/ | 2026-11-28 |
| bcrypt | 5.0.0（2025-09-25） | Apache-2.0 | pyca 配下、最終 push 2026-11-23、未解決 13 件。5.0.0 の変更内容は未確認 | https://pypi.org/project/bcrypt/ 、https://github.com/pyca/bcrypt | 2026-11-28 |

### D-3. HTTP クライアント、ASGI サーバー、設定

| ライブラリ | 最新版と公開日 | ライセンス | 保守状況 | 出典 URL | 確認日 |
|---|---|---|---|---|---|
| httpx | 0.29.0（2026-11-26） | BSD-3-Clause | 0.28.1（2024-12-06）から約 2 年ぶりの安定版。変更は Python 3.10 以上への引き上げと FunctionAuth の公開。1.0 の開発版（1.0.dev6、2026-08-31 など）が PyPI にある。分類は「4 - Beta」。未解決 167 件 | https://pypi.org/project/httpx/ 、https://github.com/encode/httpx/blob/master/CHANGELOG.md | 2026-11-28 |
| uvicorn | 0.54.0（2026-09-25） | BSD-3-Clause | 0.x 系、分類は「4 - Beta」。0.53.0（09-14）、0.52.4（08-19）と継続。Python 3.10 以上 | https://pypi.org/project/uvicorn/ | 2026-11-28 |
| pydantic-settings | 2.16.3（2026-11-13） | MIT | 2.16.0〜2.16.3 が 2026-10-14〜11-13。Python 3.11 以上 | https://pypi.org/project/pydantic-settings/ | 2026-11-28 |

### D-4. Git 操作

| ライブラリ | 最新版と公開日 | ライセンス | 保守状況と注意点 | 出典 URL | 確認日 |
|---|---|---|---|---|---|
| GitPython | 3.2.1（2026-10-14） | BSD-3-Clause | README に「メンテナンスモード」と明記（機能開発なし、不具合修正は利用者の安全に関わるものか寄贈されたものだけ、issue の応答は最長 1 か月）。README に「デーモンのような長時間動くプロセスには向かない。システム資源を漏らしやすい」と明記。2026-08-04〜10-14 に 20 件以上のセキュリティ勧告を公開（git のオプションを差し込まれて任意のコマンドが実行される、`Git.ls_remote` が `ext::` の URL を検査しない、clone 時のサブモジュール経由の任意コード実行など）。内部で git コマンドを起動する | https://pypi.org/project/GitPython/ 、https://github.com/gitpython-developers/GitPython/blob/main/README.md 、https://github.com/gitpython-developers/GitPython/security/advisories | 2026-11-28 |
| dulwich | 1.2.22（2026-11-25） | Apache-2.0 または GPL-2.0 以降の選択 | 1.2.18〜1.2.22 が 2026-10-23〜11-25 と頻繁に更新。Python 3.10 以上。2026-05-28 と 07-06 に計 10 件のセキュリティ勧告（サブモジュールの clone で任意のパスへ書き込み、マージドライバーのパス経由のコマンド差し込み、シンボリックリンク経由の書き込みなど） | https://pypi.org/project/dulwich/ 、https://github.com/jelmer/dulwich/security/advisories | 2026-11-28 |
| git コマンドを subprocess で呼ぶ方法 | ライブラリではないので版は git 本体に依存 | git 本体は GPL-2.0（今回は未確認） | GitPython の勧告から読み取れる注意点は、利用者が入力した URL・ブランチ名・オプションをそのまま git の引数に渡すと、`--upload-pack` のようなオプションや `ext::` の URL として解釈されること。git 公式の資料による裏取りは今回していない（未確認） | https://github.com/gitpython-developers/GitPython/security/advisories | 2026-11-28 |

## 保守終了・非推奨・ライセンス変更など、選定で注意すべき事実

- **python-jose**: 最終リリースと最終コミットが 2025-05-28。3.5.0 以下が対象で修正版の無い「重大」の脆弱性（GHSA-3qf3-8w2g-rqmx）が 2026-09-03 に登録されている。非対称鍵の検証に関わるアルゴリズム混同の問題。
- **passlib**: 元のプロジェクトは 1.7.4（2020 年）で保守が止まっている。2026-11-23（調査日の 5 日前）に、別の保守者が同じ PyPI の名前で 1.9.5 を公開した。バージョンを固定せずに `passlib` を入れると、保守者の違うこの版が入る。1.9.5 は Python 3.11 以上が必須。
- **Go の Docker クライアント**: `github.com/docker/docker` は Docker v29 から非推奨で、v28.5.2 を最後に更新されない。現行は `github.com/moby/moby/client`（v0.6.3、v0.x 系）と `github.com/moby/moby/api`。v29 で型の置き場所が変わっており、旧モジュール向けのサンプルコードはそのままでは使えない。
- **docker-py**: 7.1.0（2024-05）から 7.2.0（2026-07）まで約 2 年リリースが無かった。subpath マウントは 7.2.0 で初めて使える。既定の API は 1.45 で、Engine 29.10 の最大 1.57 より古い。7.2.0 から `from_env()` が Docker CLI のコンテキストに従う。
- **dockerode と aiodocker**: どちらも Docker 社の公式ではない。subpath は JSON をそのまま渡す構造から指定できる見込みだが、今回は実機で確かめていない。dockerode の直近のリリースは依存の更新が中心。
- **Docker Engine 29 系の最小 API**: 29.0〜29.2 は 1.44、29.3 以降は 1.40。28 系は 2026-05-13 にサポート終了。
- **GitPython**: メンテナンスモードで、長時間動くプロセスには向かないと README に明記。2026 年 8〜10 月にセキュリティ勧告が集中している。`ls_remote` と clone に関する勧告が含まれる。
- **dulwich**: 2026 年 5 月と 7 月にセキュリティ勧告が 10 件。ライセンスは Apache-2.0 と GPL-2.0 以降の選択式。
- **httpx**: 0.29.0（2026-11-26、調査日の 2 日前）は約 2 年ぶりの安定版。1.0 の開発版が別に進んでいる。
- **FastAPI**: 0.x 系のまま（0.165.0）。Python 3.11 以上が必須。依存する Starlette は 1.x 系。
- **SQLModel**: 0.0.x 系で分類は Beta。対応する SQLAlchemy は 2.2.0 未満。
- **SQLAlchemy**: 2.1 系が現行で、2.0 系も並行して更新中。2.1 系は Python 3.11 以上。
- **Python**: 最新の系列は 3.15（2026-10-09）。3.13 は 2026-10 から脆弱性修正のみ。3.10 は 2026-10-01 に終了。調べたライブラリの多くが Python 3.11 以上を必須にしている。
- **Node.js**: 現行の LTS は 26。24 は 2026-10-20 からメンテナンス期間、22 は 2027-04-30 に終了。20 は終了済み。
- **NestJS**: 12 系が 2026-08-27 に出たばかりで、ESM 対応が主題。11 系も更新は続いている。
- **Fastify**: 5 系の LTS 終了日は未定。6 系はアルファ版。
- **PostgreSQL**: 19.0 が 2026-11-19（調査日の 9 日前）に公開。14 は 2026-11-12 に終了。
- **psycopg（PostgreSQL のドライバー）**: LGPL-3.0-only。ほかの候補は MIT / BSD / Apache-2.0 が中心。
- **ライセンス変更**: 今回調べた範囲で、ライセンスが変更されたという記載は見つからなかった（各プロジェクトの変更履歴を全件読んではいないため、網羅的な確認ではない）。

## 未確認として残った項目

- aiodocker と dockerode で、subpath マウントが Engine 29 系で実際に動くか（構造上は渡せる、実機未確認）。
- aiodocker と dockerode の、Engine 29 系に対する公式の動作確認の記述。
- docker-py が API 1.46 以降の追加機能を扱えるか。
- bcrypt 5.0.0 の変更内容、および旧 passlib 1.7.4 と新しい bcrypt の組み合わせの不具合（今回は資料を取得していない）。
- passlib の PyPI 上の名前が引き継がれた経緯（PyPI の説明文だけで確認）。
- git コマンドを subprocess で呼ぶ場合の注意点の、git 公式資料での裏取り。
- PyJWT、joserfc、SQLAlchemy、SQLModel、uvicorn、pydantic-settings、Starlette、echo の GitHub 上の状態（アーカイブの有無、最終 push 日）。GitHub API の回数制限のため。
- Python と Node.js 22 のパッチ番号の、python.org / nodejs.org での直接確認（endoflife.date の値を使用）。
