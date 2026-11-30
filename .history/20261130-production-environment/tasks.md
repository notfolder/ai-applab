# tasks.md: 開発兼検証環境と本番環境を分け、リリース、本番の調査、監視とメールでの通知を作る

変更のディレクトリ: `.history/20261130-production-environment/`
正本に重ねて読む文書: `change_requirements.md`（変更要件定義書）、`change_detail_design.md`（変更設計書）、`design_decisions.md`（設計の判断）
issue: GitHub #3（ブランチ `issue-3-production-environment`）

上から順に実行する。設計に無い設計要素が要るとわかったら、実装を止めて `docs/proposals.md` に書き、isdd-spec の設計の見直しを待つ。コードには要件 ID と設計 ID を書かない。作業の決まり（github、`commit.unit` は `task`）に従い、1 件を終えるごとに `#3` を入れてコミットし、`git push` する。

共通のコマンド:

- 単体テストと結合テスト: `docker compose --profile test run --rm unit pytest tests`
- E2E（mock モード、全件）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml`
- E2E（mock モード、1 本だけ）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`
- 対応表と依存の規則の確認: `bash scripts/isdd/check.sh`

守ること（プロジェクトの `CLAUDE.md`）:

- claudecodeui には手を加えない。評価用コンテナ `claudecodeui-eval` には触らない。
- 接続先と認証情報（IP アドレス、ホスト名、共有名、キー、メールサーバーの接続先とアカウント）を、文書、コード、会話、コミットに書かない。値は `.env` にだけ書く。E2E のテスト用のメールサーバーのユーザー名とパスワードは、どの値も受け付ける Mailpit 用の固定の値にする。
- E2E の real モードは NAS の検証用フォルダに書き込むので、実行の前に内容を示して承認を得る。
- E2E のテストを直したら、落ちた 1 本を単独で数回実行して安定を確かめてから、全件を実行する。

## 0. isdd-setup の導入の確認

- 内容: `scripts/isdd/check.sh` があることを確かめる。対応表チェックが走査する範囲に `external/mail/src` を足すため、`isdd-setup` を、実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`、走査の範囲は変更設計書 7-3 の 8 つで実行し直す。依存の規則は変更設計書 7-4 のとおり `scripts/isdd/dependencies.json` を直す（`src/applab` の禁止に `smtplib` を足し、`external/mail/src` から `src` への依存の禁止を足す）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/check.sh` の 3 つのチェッカーの呼び出しに `external/mail/src` があり、`scripts/isdd/completeness.json` の実行形態（container）、認証（true）、外部連携（true）が詳細設計書と一致している。
- 検証の手順: `bash scripts/isdd/check.sh` を実行し、`scripts/isdd/check.sh`、`scripts/isdd/dependencies.json`、`scripts/isdd/completeness.json` を読む。

## 0-2. 進行中の変更の登録の確認

- 内容: `docs/active_change` の 1 行目が `.history/20261130-production-environment/` で、`docs/active_issue` が `github #3` であることを確かめる。今のブランチが `issue-3-production-environment` であることを確かめる。正本（`docs/requirements.md`、`docs/detail_design.md`）には、この段階では変更を反映しない（反映は実装後レビューで行う）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` の出力に「進行中の変更」の行があり、`rq_ds_link_checker.py .history/20261130-production-environment/change_requirements.md .history/20261130-production-environment/change_detail_design.md --base docs/requirements.md`（isdd-build に同梱）が合格する。登録が無ければ実装を始めず isdd-spec に戻る。
- 検証の手順: 上の 2 つのコマンドと `git branch --show-current` を実行する。

## 1. 設定の項目を足す

- 内容: `src/applab/config.py` の Settings に、本番環境の上限の既定値と最大値（`production_memory_default`、`production_cpus_default`、`production_memory_max`、`production_cpus_max`）、`PROD_SUBNET_BASE`、`PRODUCTION_IMAGE`、`PROD_STATE_VOLUME`、メールの設定（`SMTP_HOST`、`SMTP_PORT`、`SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_FROM`、`SMTP_CA_FILE`、`SMTP_TLS_VERIFY`）を足し、公開アプリ用のポートの範囲の既定の終わりを 20999 にする（変更設計書 9-2）。`config/settings.example.yaml` とプロジェクトの直下の `.env.example` に項目の名前と用途を足す（値はダミー）。
- 実装する設計 ID: `DS-MD-CONFIG`, `DS-CL-SETTINGS`, `DS-SC-SETTINGS-FILE-WITH-PRODUCTION`
- 完了条件: `tests/unit/test_config.py` で、新しい項目の既定値、設定ファイルと環境変数からの読み込み、`SMTP_TLS_VERIFY` の `false` の読み取りを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 2. データクラスと DB の形の移し替え

- 内容: `src/applab/models.py` に ProductionEnvironment、ReleasedVersion、ProductionDotenvItem、RelayRecord を足し、PublishedApp と NasMount に本番環境への参照と一意制約と CHECK 制約を足す（変更設計書 3-1）。`src/applab/database.py` に既存の DB の形の移し替えを足す（変更設計書 9-1 の初期化）。
- 実装する設計 ID: `DS-MD-MODELS`, `DS-SC-PRODUCTION-ENVIRONMENTS-TABLE`, `DS-SC-RELEASED-VERSIONS-TABLE`, `DS-SC-PRODUCTION-DOTENV-ITEMS-TABLE`, `DS-SC-RELAY-RECORDS-TABLE`, `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION`, `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION`, `DS-MD-DATABASE`, `DS-FN-MIGRATE-SCHEMA-FOR-PRODUCTION`, `DS-OP-DATABASE-INITIALIZATION-WITH-MIGRATION`
- 完了条件: `tests/unit/test_models.py` と `tests/unit/test_database.py` で、制約（環境 1 つにつき本番環境 1 つ、版の区分ごとに 1 つ、公開アプリと NAS のマウントはどちらか一方に属する）と、旧い形の DB のファイルの移し替え（行が残る、本番環境の参照を持つ行を足せる、2 回目の起動で何もしない）を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 3. メールの連携ライブラリを作る

- 内容: `external/mail/src/mail_client.py` に MailClient を作る（変更設計書 4-1 の外部システム連携）。`smtplib` で EHLO、STARTTLS、EHLO、AUTH、送信、QUIT を行い、打ち切りは 30 秒、証明書の確かめ方は `SMTP_CA_FILE` と `SMTP_TLS_VERIFY` に従う。どの失敗も送信の失敗の例外にする。送り直しはしない。業務ロジックは入れない。`external/mail/docs/research.md` の 7 に、採否（標準ライブラリ `smtplib`、比べた aiosmtplib、承認日）を `design_decisions.md` から書き写す。
- 実装する設計 ID: `DS-MD-MAIL-CLIENT`, `DS-CL-MAIL-CLIENT`, `DS-IF-MAIL-SEND-MESSAGE`
- 完了条件: `tests/unit/test_mail_client.py` で、`smtplib.SMTP` を差し替えて、呼ぶ順、件名と本文（日本語）、認証の失敗、4xx と 5xx、つながらないときの例外、証明書の確かめ方の 3 通りを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 4. Docker の連携ライブラリに操作を足す

- 内容: `external/docker/src/docker_client.py` の DockerClient に、コンテナの上限の変更（`POST /containers/{id}/update`）と、標準出力のファイルへの書き出しつきのコマンドの実行を足す。`external/docker/src/docker_engine_socket.py` を作り、unix ソケットの場所を受け取って asyncio の読み書きの組を返す関数を置く（変更設計書 4-1）。`external/docker/docs/research.md` に、足した操作の出典を書き足す。
- 実装する設計 ID: `DS-MD-DOCKER-CLIENT`, `DS-CL-DOCKER-CLIENT`, `DS-IF-DOCKER-UPDATE-CONTAINER-RESOURCES`, `DS-IF-DOCKER-EXEC-TO-FILE`, `DS-MD-DOCKER-ENGINE-SOCKET`, `DS-IF-DOCKER-OPEN-ENGINE-SOCKET`
- 完了条件: `tests/unit/test_docker_client.py` と `tests/unit/test_docker_engine_socket.py` で、上限の変更の引数（スワップを含めた上限がメモリと同じ）、標準出力の逐次の書き出しと終了コード、一時フォルダの unix ソケットへの接続と、つながらないときの例外を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 5. 本番環境のイメージと起動スクリプトを作る

- 内容: `production/Dockerfile` と `production/scripts/` の起動スクリプトを作る（変更設計書 9-1）。`debian:bookworm-slim` に Docker 社の apt から `docker-ce`、`docker-ce-cli`、`containerd.io`、`docker-compose-plugin` と、`iptables`、`python3`、`coreutils`、`ca-certificates` を入れる。起動スクリプトは、受信の制限、2 つの unix ソケットでの入れ子の Docker の起動と結果のファイル、今の版の `docker compose up -d` を行う。
- 実装する設計 ID: `DS-OP-PRODUCTION-IMAGE`, `DS-OP-PRODUCTION-ENTRYPOINT`
- 完了条件: `docker build production` が通る。作ったイメージを特権つきで起動すると、`/run/applab-relay/docker.sock` ができ、結果のファイルが `ok` になる。`/srv/applab/app/current` に compose のファイルを置いて起動し直すと、アプリが起動する。
- 検証の手順: 上のとおりイメージを作り、使い捨てのコンテナで確かめて消す。

## 6. NAS のマウントの指定の用意を共通にし、環境のコンテナに中継の URL を渡す

- 内容: `src/applab/services/nas_mount_specs.py` を作り、環境の用意の実行の中の NAS の接続の確認と、接続できないマウント先の扱いを移す（変更設計書 4-2 の「NAS のマウントの指定の用意」）。`src/applab/services/provisioner.py` がそれを呼ぶようにし、環境のコンテナの指定に `APPLAB_RELAY_URL`（`tcp://applab:2375`）を足す。
- 実装する設計 ID: `DS-MD-NAS-MOUNT-SPECS`, `DS-FN-PREPARE-NAS-MOUNT-SPECS`, `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-BUILD-CONTAINER-SPEC-WITH-RELAY`
- 完了条件: `tests/unit/test_provisioner.py` と `tests/unit/test_nas_mount_specs.py` で、既存の NAS のマウントのテストが同じ結果になり、コンテナの指定に `APPLAB_RELAY_URL` があることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 7. 環境の起動スクリプトで Docker のコンテキスト `prod` を用意する

- 内容: `environment/scripts/entrypoint.sh` で、入れ子の Docker の起動のあとに、環境の利用者の `~/.docker/config.json` の `HttpHeaders` に `X-Applab-Env-Token` を書き（ほかの項目は残す）、Docker のコンテキスト `prod` を `APPLAB_RELAY_URL` で作るか直す（変更設計書 4-2 の「環境の中の Docker のコンテキスト」）。失敗しても先へ進む。claudecodeui のファイルには触れない。
- 実装する設計 ID: `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-PRODUCTION-CONTEXT`
- 完了条件: 環境のイメージを作り直して環境を作ると、環境の中で `docker context ls` に `prod` があり、`~/.docker/config.json` に合言葉のヘッダーがある。2 回起動し直しても、コンテキストが 1 つで、`config.json` のほかの項目が残る。
- 検証の手順: 作業 24 のあとの起動の確認でまとめて確かめる（ここでは `bash -n environment/scripts/entrypoint.sh` で構文を確かめる）。

## 8. 公開アプリへの接続の試しを作る

- 内容: `src/applab/services/app_probe.py` に AppProbe を作る（変更設計書 4-2 の「監視」の接続の試し方と、「起動の確認と操作の終わり」の 2）。asyncio の TCP の接続で `GET /` を送り、状態の行を読む。起動の確認は、別スレッドから `asyncio.run` で呼べる形にする。
- 実装する設計 ID: `DS-MD-APP-PROBE`, `DS-CL-APP-PROBE`, `DS-FN-PROBE-APP`, `DS-FN-WAIT-FOR-STARTUP`
- 完了条件: `tests/unit/test_app_probe.py` で、テストの中で起こした小さな HTTP サーバーを相手に、200、302（転送先を追わない）、401、503、応答なし（10 秒の打ち切りを短くして確かめる）、つながらないときの成功と失敗と、起動の確認（全部が 1 回ずつ成功で起動した、時間切れで起動しなかった）を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 9. 通知のメールの処理を作る

- 内容: `src/applab/services/notifications.py` に NotificationService を作る（変更設計書 4-1 の通知のメールの形式と、4-2 の「通知のメール」）。件名と本文の組み立て、イベントループへの依頼（スレッドからも呼べる）、60 秒おきに 3 回までの送り直し、失敗で本番環境の通知のメールの警告を立て、成功で消す。
- 実装する設計 ID: `DS-MD-NOTIFICATION-SERVICE`, `DS-CL-NOTIFICATION-SERVICE`, `DS-FN-BUILD-NOTIFICATION-MESSAGE`, `DS-FN-SEND-NOTIFICATION-WITH-RETRY`, `DS-IF-NOTIFICATION-EMAIL`
- 完了条件: `tests/unit/test_notification_service.py` で、6 つの知らせの件名と本文（前の版に戻したときの「本番のデータは戻っていません」、持ち主の変更の本文）、4 回目まで送ってから警告を立てること、成功で警告を消すこと、宛先とメールサーバーの設定が無いときの扱いを、MailClient の代役と短い待ち時間で確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 10. 本番の `.env` の項目の処理を作る

- 内容: `src/applab/services/production_dotenv.py` に ProductionDotenvService を作る（変更設計書 3-1 の「本番環境に置く `.env` のファイル」、4-1 のインターフェース仕様）。
- 実装する設計 ID: `DS-MD-PRODUCTION-DOTENV-SERVICE`, `DS-CL-PRODUCTION-DOTENV-SERVICE`, `DS-FN-VALIDATE-DOTENV-ITEM`, `DS-FN-SNAPSHOT-PRODUCTION-DOTENV`, `DS-FN-WRITE-PRODUCTION-DOTENV-FILE`, `DS-SC-PRODUCTION-DOTENV-FILE`
- 完了条件: `tests/unit/test_production_dotenv_service.py` で、名前の規則（小文字、先頭が数字、101 文字）、値の改行と 4001 文字、伏せ字（末尾 4 文字）、写しの保存と戻し、ファイルの書き出し（`'` と `$` と `"` と `\` を含む値）を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 11. リリースの中身と docker compose の処理を作る

- 内容: `src/applab/services/releases.py` に ReleaseManager を作る（変更設計書 4-2 の「リリース」「前の版に戻す」「変更中の操作」）。リリースの前の確かめ、`git archive` の出力の受け取りと `tarfile` の `data` の扱いでの展開、版のフォルダの入れ替え、本番環境の中の `docker compose` の `up -d --build --remove-orphans`、`up -d`、`restart`、`config --services` を、Docker の連携ライブラリを通して行う。
- 実装する設計 ID: `DS-MD-RELEASE-MANAGER`, `DS-CL-RELEASE-MANAGER`, `DS-FN-CHECK-RELEASE-SOURCE`, `DS-FN-PLACE-RELEASE-CONTENT`, `DS-FN-RUN-COMPOSE-IN-PRODUCTION`
- 完了条件: `tests/unit/test_release_manager.py` で、DockerClient の代役を使い、確かめの順と文言（Git リポジトリでない、コミットが無い、`.env.example` が無い、compose のファイルが無い、足りない項目の名前の順）、コミットの形式の違反、コミットしていない変更の印、`..` と絶対パスを含む tar を断ること、版のフォルダの入れ替え、compose のコマンドの組み立てを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 12. 本番環境の資源の用意と片付けを作る

- 内容: `src/applab/services/production_provisioner.py` に ProductionProvisioner を作る（変更設計書 4-2 の「本番環境の用意の実行」「停止、再開、削除」）。フォルダ、ネットワーク（Caddy と基盤をつなぐ）、コンテナの指定（特権、上限、4 つのマウントと NAS のマウント、`APPLAB_ENV_SUBNET` だけの環境変数）、入れ子の Docker の起動の結果、上限の変更、停止、片付け。
- 実装する設計 ID: `DS-MD-PRODUCTION-PROVISIONER`, `DS-CL-PRODUCTION-PROVISIONER`, `DS-FN-RUN-PRODUCTION-PROVISIONING`, `DS-FN-BUILD-PRODUCTION-CONTAINER-SPEC`, `DS-SC-PRODUCTION-STORAGE`
- 完了条件: `tests/unit/test_production_provisioner.py` で、コンテナの指定（ソケットを渡さない、合言葉と接続設定とメールの設定を渡さない、スワップの上限、マウントの読み取りだけの指定）、作成と作り直しの手順、NAS の警告と Docker の警告、片付けの順と「対象が無ければ何もしない」を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 13. 本番環境の状態と操作の処理を作る

- 内容: `src/applab/services/production.py` に ProductionService を作る（変更設計書 3-2、3-3、4-2）。作成、詳細、リリース、前の版に戻す（持ち主の依頼と自動）、変更中の操作（本番の `.env` と自動の戻し、上限、再起動、NAS のマウントによる作り直し）、停止、再開、削除、起動を待つ時間、操作の開始と起動の確認と操作の終わり、監視の状態と `down_notified`、利用者の本番環境の停止、起動時の整合。時間のかかる操作は既存と同じく別スレッドで実行し、通知は NotificationService に頼む。
- 実装する設計 ID: `DS-MD-PRODUCTION-SERVICE`, `DS-CL-PRODUCTION-SERVICE`, `DS-FN-CREATE-PRODUCTION`, `DS-FN-RELEASE-PRODUCTION`, `DS-FN-ROLLBACK-PRODUCTION`, `DS-FN-RUN-PRODUCTION-CHANGE`, `DS-FN-STOP-PRODUCTION`, `DS-FN-RESUME-PRODUCTION`, `DS-FN-DELETE-PRODUCTION`, `DS-FN-STOP-PRODUCTIONS-OF-USER`, `DS-FN-BEGIN-PRODUCTION-OPERATION`, `DS-FN-FINISH-WITH-STARTUP-CHECK`, `DS-FN-RECONCILE-PRODUCTIONS-ON-STARTUP`
- 完了条件: `tests/unit/test_production_service.py` で、変更設計書 3-3 の「操作ごとに許す状態」の全行、操作の重なりの拒否、版の付け替え（リリースで前の版が 1 つ、戻すと前の版が無い）、起動の確認の結果ごとの遷移と最後の結果と知らせ（自動で前の版に戻す、前の版が無いときの起動しませんでした、`.env` の自動の戻し、戻しても起動しない）、停止中の `.env` と上限の変更が保存だけになること、監視の状態と `down_notified` の扱い、起動時の整合（中断した作成と削除はエラー、ほかは起動しませんでした）を、代役で確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 14. 本番の調査の中継と記録を作る

- 内容: `src/applab/services/relay_records.py` に RelayRecordStore、`src/applab/services/relay.py` に RelayPolicy と RelayServer を作る（変更設計書 4-2 の「本番の調査の中継」）。中継で許す操作の表、断った操作の種類の名前の付け方、exec のコマンドの取り出し、合言葉からの本番環境の割り出し、記録、101 の通信の切り替えのあとの両方向の流し。
- 実装する設計 ID: `DS-MD-RELAY-RECORD-STORE`, `DS-CL-RELAY-RECORD-STORE`, `DS-FN-RECORD-RELAY-OPERATION`, `DS-FN-PURGE-OLD-RELAY-RECORDS`, `DS-MD-RELAY-SERVER`, `DS-CL-RELAY-POLICY`, `DS-CL-RELAY-SERVER`, `DS-FN-CLASSIFY-RELAY-REQUEST`, `DS-FN-EXTRACT-EXEC-COMMAND`, `DS-FN-HANDLE-RELAY-CONNECTION`, `DS-SC-RELAY-ALLOWED-OPERATIONS`, `DS-IF-PRODUCTION-DOCKER-RELAY`
- 完了条件: `tests/unit/test_relay_policy.py` で許す操作の表の全行と、断る操作（`POST /containers/create`、`POST /containers/{id}/stop`、`DELETE /containers/{id}`、`PUT /containers/{id}/archive`、`POST /images/create`、`POST /build`、`POST /networks/{id}/connect`、`DELETE /volumes/{id}`）の名前、API の版の取り除き、`..` の拒否、exec のコマンドの引用と切り詰めが通る。`tests/unit/test_relay_server.py` で、一時フォルダの unix ソケットの模擬の Docker を相手に、変更設計書 4-1 のインターフェース仕様の中継の行のエラーの全種類、許す操作の中継、記録しない補助の要求、101 のあとの両方向の流し、記録を書けないときに通さないことが通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 15. 監視の処理を作る

- 内容: `src/applab/services/monitoring.py` に ProductionMonitor を作る（変更設計書 3-3 と 4-2 の「監視」、4-2 のバッチ）。60 秒ごと、重ねない、監視の対象の判定、条件付きの更新文、3 回で止まっている、成功で戻った、24 時間ごとの 90 日を過ぎた中継の記録の削除、例外で止まらない。
- 実装する設計 ID: `DS-MD-PRODUCTION-MONITOR`, `DS-CL-PRODUCTION-MONITOR`, `DS-FN-EVALUATE-MONITORING-ROUND`, `DS-BT-PRODUCTION-MONITORING`
- 完了条件: `tests/unit/test_production_monitor.py` で、1 回分の判定を直接呼んで、対象と対象外、`unmonitored` から `up`、3 回目の失敗で `down` と「止まりました」1 通、成功で「戻りました」1 通と `down_notified` の扱い、操作が始まった本番環境の結果を捨てること、中継の記録の削除の時機を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 16. 公開アプリ、NAS のマウント、関門を本番環境に広げる

- 内容: `src/applab/services/published_apps.py`（環境か本番環境の公開アプリ。数の上限はそれぞれで数える）、`src/applab/services/nas_mounts.py`（本番環境のマウントと、本番環境の作り直しの依頼）、`src/applab/services/gate.py`（本番環境の公開アプリの送り先と状態の判定）を直す（変更設計書 4-2 の「そのほかの処理」「画面からの NAS のマウント」）。
- 実装する設計 ID: `DS-MD-PUBLISHED-APP-SERVICE`, `DS-CL-PUBLISHED-APP-SERVICE`, `DS-MD-NAS-MOUNT-SERVICE`, `DS-CL-NAS-MOUNT-SERVICE`, `DS-MD-GATE-SERVICE`, `DS-CL-GATE-SERVICE`, `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION`
- 完了条件: `tests/unit/test_published_app_service.py`、`tests/unit/test_nas_mount_service.py`、`tests/unit/test_gate_service.py` で、本番環境の公開アプリの登録（環境と同じ名前でも登録できる、上限 5、ポートは共通の範囲）、本番環境の NAS のマウントの規則、本番環境の状態ごとの関門の判定（停止中は 503）を確かめて通り、既存のテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 17. 環境、接続設定、利用者の処理を直す

- 内容: `src/applab/services/environments.py`（本番環境が無いことの確認、一覧と詳細の本番環境の要約）、`src/applab/services/connection_settings.py`（通知の宛先の確認）、`src/applab/services/users.py`（一覧に本番環境を持つか、無効化で本番環境も停止）を直す（変更設計書 5-1）。
- 実装する設計 ID: `DS-MD-ENVIRONMENT-SERVICE`, `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-REQUIRE-NO-PRODUCTION`, `DS-MD-CONNECTION-SETTINGS-SERVICE`, `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-KEEP-NOTIFICATION-ADDRESS`, `DS-MD-USER-SERVICE`, `DS-CL-USER-SERVICE`
- 完了条件: 単体テストで、本番環境がある環境の削除が「先に本番環境を削除してください」で断られること、本番環境があるあいだのメールアドレスの削除と Git の種類を空にする保存が断られること、無効化で本番環境の停止が頼まれること、一覧の本番環境を持つかを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 18. 持ち主の変更の処理を作る

- 内容: `src/applab/services/owner_transfer.py` に OwnerTransferService を作る（変更設計書 3-2 と 4-2 の「持ち主の変更」）。確かめの順、操作の開始、SMB 共有の付け替え、持ち主と権限と開ける人の付け替え、作業フォルダの `.env` の `APPLAB_` の行の削除、操作を終えてからの作り直し、新しい持ち主への知らせ。
- 実装する設計 ID: `DS-MD-OWNER-TRANSFER-SERVICE`, `DS-CL-OWNER-TRANSFER-SERVICE`, `DS-FN-TRANSFER-ENVIRONMENT-OWNER`, `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-DOTENV`
- 完了条件: `tests/unit/test_owner_transfer_service.py` で、断る理由の全種類と順、稼働中は作り直し・停止中は作り直さない、`.env` の `APPLAB_` の行だけが消えて `APP_MODE` などが残る（ファイルが無いときは何もしない）、SMB の操作の失敗で DB が戻ること、「持ち主になりました」が新しい持ち主にだけ頼まれることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 19. 環境の中のコマンドからの依頼と、その API を直す

- 内容: `src/applab/services/settings_command.py`（対象の本番環境の選択、本番環境の操作、`prod=1`、持ち主の変更、中継の記録の一覧）と `src/applab/api/internal.py`（変更設計書 4-1 の環境の中のコマンド専用の API に足すもの）を直す。
- 実装する設計 ID: `DS-MD-SETTINGS-COMMAND-SERVICE`, `DS-CL-SETTINGS-COMMAND-SERVICE`, `DS-FN-RESOLVE-TARGET-PRODUCTION`, `DS-MD-COMMAND-INTERNAL-API`, `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-PRODUCTION`
- 完了条件: `tests/integration/test_command_internal_api.py` で、変更設計書 4-1 のインターフェース仕様の「環境の中のコマンド専用の API（本番環境）」「（持ち主の変更）」のエラー仕様の全行と、`prod=1` の公開アプリと NAS のマウント、利用者の一覧の本番環境を持つかを確かめて通り、既存のテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 20. 画面の API を足し、直す

- 内容: `src/applab/api/production.py`（本番環境 API）と `src/applab/api/nas_mounts.py`（NAS のマウント API）を作り、`src/applab/api/environments.py`、`src/applab/api/published_apps.py`、`src/applab/api/users.py`、`src/applab/api/connection_settings.py` を直す（変更設計書 4-1 の Web API）。状態を変える API は既存の送り元の確認を付ける。
- 実装する設計 ID: `DS-MD-PRODUCTION-API`, `DS-IF-PRODUCTION-API`, `DS-MD-NAS-MOUNT-API`, `DS-IF-NAS-MOUNT-API`, `DS-MD-ENVIRONMENT-API`, `DS-IF-ENVIRONMENT-API-WITH-PRODUCTION`, `DS-MD-PUBLISHED-APP-API`, `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION`, `DS-MD-USER-API`, `DS-IF-USER-API-WITH-OWNER-TRANSFER`, `DS-MD-CONNECTION-SETTINGS-API`, `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD`
- 完了条件: `tests/integration/test_production_api.py`、`tests/integration/test_nas_mount_api.py` を足し、既存の結合テストに足して、変更設計書 4-1 のインターフェース仕様の [追加] の行のエラー仕様の全行（持ち主でない 403 と、本番環境が無い 404 を含む）を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 21. 基盤の入口で中継と監視を始め、管理用のコマンドにメールの確認を足す

- 内容: `src/applab/main.py` で、業務の処理の一式に作業 8〜18 の処理を組み立て、起動時の整合に本番環境の整合を足し、lifespan で通知のイベントループを覚えて、中継のサーバー（ポート 2375）と監視の処理を始め、止まるときに止める（変更設計書 5-1 の中継と監視の開始と停止）。`src/applab/cli.py` に `send-test-mail <宛先>` を足す（変更設計書 4-1 のコマンド）。
- 実装する設計 ID: `DS-MD-MAIN`, `DS-FN-START-BACKGROUND-TASKS`, `DS-MD-ADMIN-CLI`, `DS-IF-ADMIN-CLI-WITH-TEST-MAIL`
- 完了条件: `tests/unit/test_cli.py` で `send-test-mail` の成功、宛先の形式の違反、送信の失敗を確かめ、`tests/integration/` の起動のテストで、lifespan の中で中継のポートが開き、止めると閉じることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 22. `applab` コマンドに本番環境の操作を足す

- 内容: `environment/tools/applab.py` に、変更設計書 4-1 のコマンドの表の [追加] の行（`applab prod` の 15 の操作、`--prod`、`user transfer`、`env list` と `env show` の本番環境の状態、`user disable` の知らせ）を足す。`environment/tools/applab_secrets.py` が `APPLAB_PROD_<項目の名前>` を読めるようにする（変更設計書 3-1）。標準ライブラリだけで書く。
- 実装する設計 ID: `DS-MD-APPLAB-TOOL`, `DS-IF-SETTINGS-COMMAND-WITH-PRODUCTION`, `DS-MD-APPLAB-SECRETS-TOOL`, `DS-SC-DOTENV-SECRETS-WITH-PRODUCTION`
- 完了条件: `tests/unit/test_applab_tool.py` と `tests/unit/test_applab_secrets.py` で、各操作が呼ぶ API と出力、`rollback` と `delete` の `--yes` が無いときの知らせと終了コード 1、`release` のコミットしていない変更の知らせ、`nas add --prod` の知らせ、`user disable` の本番環境の知らせ、`prod env secret` の秘密の読み取り（変数が無いときの文言）を、基盤への通信を差し替えて確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 23. 画面を作り、直す

- 内容: `frontend/src/views/ProductionDetailView.vue` を作り、`frontend/src/router.ts`（`/environments/:id/production`）、`frontend/src/api.ts`、`EnvironmentListView.vue`、`EnvironmentDetailView.vue`、`UserAdminView.vue`、`PersonalSettingsView.vue` を直す。配置と要素は変更設計書 4-1 のモックアップ（要件定義書 4-5 の画面イメージ）のとおりにし、変えない。
- 実装する設計 ID: `DS-MD-PRODUCTION-DETAIL-VIEW`, `DS-IF-PRODUCTION-DETAIL-SCREEN`, `DS-MD-FRONTEND-ROUTER`, `DS-MD-FRONTEND-API`, `DS-MD-ENVIRONMENT-LIST-VIEW`, `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-PRODUCTION`, `DS-MD-ENVIRONMENT-DETAIL-VIEW`, `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PRODUCTION`, `DS-MD-USER-ADMIN-VIEW`, `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER`, `DS-MD-PERSONAL-SETTINGS-VIEW`, `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-NOTIFICATION-ADDRESS`
- 完了条件: 基盤のイメージのビルドの中の画面のビルドが通る。画面の動きは作業 26 の E2E で確かめる。
- 検証の手順: `docker compose build applab` を実行する。

## 24. docker-compose の定義と設定の見本を直す

- 内容: `compose.yaml` に、`production-image` のサービス、保存領域 `applab-prod-state`（`applab` の `/volumes/prod-state`）、`applab` への環境変数（`PRODUCTION_IMAGE`、`PROD_STATE_VOLUME`、`PROD_SUBNET_BASE`、メールの設定）、`SMTP_CA_FILE` の読み取りだけのマウント、公開アプリ用のポートの範囲の既定 20000〜20999（`caddy` と `applab`）、テスト用のサービス `mailpit`（プロファイル `mock` と `real`、`e2e` が待つ）を足す（変更設計書 9-1）。中継のポートは公開しない。
- 実装する設計 ID: `DS-OP-COMPOSE-STACK-WITH-PRODUCTION`, `DS-OP-MAIL-SETTINGS`
- 完了条件: `docker compose config` がエラーなく通り、`applab` のポートの公開に 2375 が無く、`mailpit` が通常の起動に入らない。
- 検証の手順: `docker compose config` と `docker compose --profile mock config` の出力を見る。

## 25. 共通のスキルを 6 つにする

- 内容: `environment/common-skills/production-operations/` を作り、`platform-settings` と `docker-compose-app` に足す（変更設計書 9-1 の共通のスキルの中身）。どのスキルも、AI が選択肢を示して質問する機能に頼らず、文章で質問するように書く。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-PRODUCTION-GUIDE`
- 完了条件: `production-operations` に 9 つの見出しがあり、`platform-settings` に `applab prod` と `--prod` と `applab user transfer` があり、`docker-compose-app` に本番の調整値を `${名前}` で書くことと名前付きのボリュームがある。既存の見出しを消していない。
- 検証の手順: 3 つのスキルの文書を読む。既存の E2E の共通のスキルのシナリオ（基盤の設定のスキルの 4 つの見出し）が通ることを作業 26 で確かめる。

## 26. E2E を足す

- 内容: 変更設計書 8-2〜8-4 のとおり E2E を足す。
  - `external/mail/mock/mailpit.env` を作り、`e2e/mocks/mail` からシンボリックリンクで参照する。`e2e/env.mock` と `e2e/env.real` に `SMTP_HOST=mailpit`、`SMTP_PORT=1025`、`SMTP_TLS_VERIFY=false`、テスト用の固定のユーザー名とパスワード、`MAIL_FROM` の例示用のアドレスを書く（`e2e/env.real` は `.env` の社内のメールサーバーの設定を上書きする）。
  - `e2e/apps/production-app/` にテスト用のアプリを作る（変更設計書 8-2 のテスト用のアプリ）。
  - `e2e/conftest.py` に、Mailpit の API の読み取りと空にする処理、本番環境の片付け（始めと終わり）、テスト用のアプリを作業フォルダに置いてコミットする処理を足す。
  - 12 のシナリオのテスト関数を `e2e/test_production.py`、`e2e/test_production_relay.py`、`e2e/test_monitoring_and_email.py`、`e2e/test_owner_transfer.py`、`e2e/test_nas_mount_from_screen.py` に書く。画面からの NAS のマウントのテスト関数と、本番環境の画面のシナリオの NAS のマウントの手順のテスト関数に `real_only` の印を付ける。
  - 既存の E2E で、公開用のポートの範囲の既定の変更と環境のコンテナの指定の変更で落ちるものがあれば直す。
- 実装する設計 ID: `DS-TS-PRODUCTION-CREATION-E2E`, `DS-TS-RELEASE-E2E`, `DS-TS-AUTO-ROLLBACK-E2E`, `DS-TS-PRODUCTION-OPERATIONS-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E`, `DS-TS-PRODUCTION-RELAY-E2E`, `DS-TS-MONITORING-AND-EMAIL-E2E`, `DS-TS-PRODUCTION-SCREEN-E2E`, `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E`, `DS-TS-PRODUCTION-DELETE-RULES-E2E`, `DS-TS-OWNER-TRANSFER-E2E`, `DS-TS-COMMON-SKILLS-GUIDE-PRODUCTION-E2E`, `DS-TS-MOCK-MAIL-SERVER`
- 完了条件: 足したテスト関数を 1 本ずつ mock モードで単独で実行して通る（`real_only` を除く）。real モードは、実行の前に、NAS の検証用フォルダに書き込む内容と、評価用コンテナに触れないことを示して承認を得たときだけ実行する。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、足したテスト関数を 1 本ずつ実行する。監視とメールのシナリオは 1 本で 25 分ほどかかるので、始めるときに終了の見込みの時刻を報告する。

## 27. README に運用の手順を書く

- 内容: `README.md` に、本番環境の使い方の概要（作り方、リリース、`docker --context prod`、監視のメール）、社内のメールサーバーの設定と `send-test-mail` での確認（変更設計書 8-5 と 9-1）、バックアップの対象の保存領域が 5 つになったこと、本番のデータの DB のダンプの案内、本番環境の障害対応（変更設計書 第 10 章）、テストの実行方法に Mailpit を足したことを書く。
- 実装する設計 ID: `DS-OP-README`, `DS-OP-MAIL-CHECK-ON-SERVER`, `DS-OP-PRODUCTION-DATA-BACKUP`, `DS-OP-PRODUCTION-MONITORING`, `DS-OP-FAILURE-RESPONSE-WITH-PRODUCTION`
- 完了条件: README.md を読むだけで、メールの設定と確認、バックアップの対象、本番環境の障害のときの手順がわかる。接続先と認証情報の値を書いていない。
- 検証の手順: README.md を読む。`git grep -n -i "smtp" -- README.md` の行に値が無いことを見る。

## 28. 対応表（docs/trace_map.md）の更新

- 内容: 実装したファイル、クラス、設計 ID を付けた関数を `docs/trace_map.md` に登録する（書式は対応表のルール）。中身の変わる設計要素の行は、新しい設計 ID に書き換える。
  - `DS-SC-PUBLISHED-APPS-TABLE` → `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION`
  - `DS-SC-NAS-MOUNTS-TABLE` → `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION`
  - `DS-SC-SETTINGS-FILE` → `DS-SC-SETTINGS-FILE-WITH-PRODUCTION`
  - `DS-SC-DOTENV-SECRETS` → `DS-SC-DOTENV-SECRETS-WITH-PRODUCTION`
  - `DS-FN-DECIDE-APP-ACCESS` → `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION`
  - `DS-FN-BUILD-CONTAINER-SPEC` → `DS-FN-BUILD-CONTAINER-SPEC-WITH-RELAY`
  - `DS-IF-ENVIRONMENT-LIST-SCREEN` → `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-PRODUCTION`
  - `DS-IF-ENVIRONMENT-DETAIL-SCREEN` → `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PRODUCTION`
  - `DS-IF-USER-ADMIN-SCREEN` → `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER`
  - `DS-IF-PERSONAL-SETTINGS-SCREEN` → `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-NOTIFICATION-ADDRESS`
  - `DS-IF-SETTINGS-COMMAND` → `DS-IF-SETTINGS-COMMAND-WITH-PRODUCTION`
  - `DS-IF-ADMIN-CLI` → `DS-IF-ADMIN-CLI-WITH-TEST-MAIL`
  - `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE` → `DS-IF-ENVIRONMENT-API-WITH-PRODUCTION`
  - `DS-IF-PUBLISHED-APP-API` → `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION`
  - `DS-IF-USER-API` → `DS-IF-USER-API-WITH-OWNER-TRANSFER`
  - `DS-IF-CONNECTION-SETTINGS-API` → `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD`
  - `DS-IF-SETTINGS-COMMAND-INTERNAL-API` → `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-PRODUCTION`

  次の行を足す: 作業 1〜26 の [追加] の設計 ID。運用の設計 ID（`DS-OP-*`）は、既存の対応表の書き方に合わせる。
- 実装する設計 ID: 変更設計書の第 11 章の [追加] の設計 ID のすべて
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通る。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。

## 29. 起動の確認

- 内容: `compose.yaml` で、基盤、Caddy、SMB サーバーが起動し、環境のイメージと本番環境のイメージが作れることを確かめる（詳細設計書 第 9 章）。既存の DB の形の移し替えが、開発用の基盤の DB で動くことを確かめる（移す前に `applab-data` の DB のファイルを写しておく）。
- 実装する設計 ID: なし
- 完了条件: `docker compose up -d --build` がエラーなく終わり、`caddy`、`applab`、`samba` が動いている。基盤のログに移し替えのエラーが無く、既存の環境の詳細画面に既存の公開アプリが出る。
- 検証の手順: `docker compose up -d --build` のあと `docker compose ps` と `docker compose logs applab` を見る。

## 30. 単体テスト・結合テストの全件通過

- 内容: 単体テストと結合テストを全件実行する。
- 実装する設計 ID: なし
- 完了条件: FAIL が 0 件。失敗したら直して再実行を繰り返す。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 31. E2E テストの全件通過

- 内容: E2E を mock モードで全件実行する。各 `DS-TS-*` を、対応表の `DS-TS` の行でテスト関数（`e2e/...::関数名`）に結ぶ。落ちたテストは、直したあと、その 1 本を単独で数回実行して安定を確かめてから全件を実行し直す。全件は、既存の 15〜25 分に、この変更の待ち時間を足して 1 回 60〜85 分かかる（開始のときに終了の見込みの時刻を報告し、30 分を超えない間隔で進み具合を確かめる）。`check.sh --strict` が全件「要再実行」になったら `e2e/.pytest_cache/` を消してから測り直す。real モードは、作業 26 の決まりのとおり、承認を得たときだけ実行する。
- 実装する設計 ID: 変更設計書 8-2 の `DS-TS-*`
- 完了条件: mock モードの E2E で FAIL が 0 件。結果が `e2e/results/e2e.xml` に出ている。
- 検証の手順: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml` を実行する。

## 32. README.md の記載

- 内容: README.md の「起動方法」と「初期ユーザー」が今の手順のとおりであることを確かめる。作業 27 の変更が入っていることを確かめる。
- 実装する設計 ID: `DS-OP-README`（作業 27 で直したもの）
- 完了条件: README.md を読むだけで、初回の起動と最初の管理者でのログインまで行え、本番環境の使い方とメールの設定がわかる。
- 検証の手順: README.md を読む。

## 33. 実装の完了のチェック

- 内容: 実装の完了のチェッカーを実行する。
- 実装する設計 ID: なし
- 完了条件: `python3 scripts/isdd/implementation_completeness_checker.py .` の全項目が OK。
- 検証の手順: 上のコマンドを実行する。

## 34. すべての変更点を実装したかの確認

- 内容: 変更設計書の第 11 章の [追加] の設計 ID がすべて対応表にあり、[削除] の設計 ID が対応表に残っていないことを確かめる。中継のポート 2375 がサーバーに公開されていないこと、本番環境のコンテナに合言葉とメールの設定が渡っていないこと、文書とコードとコミットに接続先と認証情報の値が無いことを確かめる。
- 実装する設計 ID: 変更設計書の第 11 章のすべて
- 完了条件: 漏れが 0 件。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。`docker compose config` のポートの公開に 2375 が無いことを見る。本番環境を 1 つ作り、`docker inspect` でそのコンテナの環境変数に `APPLAB_ENV_TOKEN` と `SMTP_` で始まるものが無いことを見て、本番環境を消す。`git grep -n -e "SMTP_PASSWORD=" -- ':!*.example' ':!e2e/env.*'` で値が出ないことを見る。

## 変更フローで直した要件

無し（設計の途中で、変更要件定義書を直す必要は出なかった）。
