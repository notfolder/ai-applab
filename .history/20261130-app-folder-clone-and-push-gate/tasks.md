# tasks.md: アプリを /workspace/&lt;環境の名前&gt; に置き、clone して環境を作れるようにし、push 済みでなければ本番環境の作成とリリースを断る

変更のディレクトリ: `.history/20261130-app-folder-clone-and-push-gate/`
正本に重ねて読む文書: `change_requirements.md`（変更要件定義書）、`change_detail_design.md`（変更設計書）、`design_decisions.md`（設計の判断）
issue: GitHub #5（ブランチ `issue-5-clone-repository-on-create`）

上から順に実行する。設計に無い設計要素が要るとわかったら、実装を止めて `docs/proposals.md` に書き、isdd-spec の設計の見直しを待つ。コードには要件 ID と設計 ID を書かない。作業の決まり（github、`commit.unit` は `task`）に従い、1 件を終えるごとに `#5` を入れてコミットし、`git push` する（`--no-verify` は使わない）。

共通のコマンド:

- 単体テストと結合テスト: `docker compose --profile test run --rm unit pytest tests`
- E2E（mock モード、全件）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml`
- E2E（mock モード、1 本だけ）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`
- 対応表と依存の規則の確認: `bash scripts/isdd/check.sh`

守ること（プロジェクトの `CLAUDE.md`）:

- claudecodeui には手を加えない。評価用コンテナ `claudecodeui-eval` には触らない。
- 接続先と認証情報（IP アドレス、ホスト名、共有名、キー）を、文書、コード、会話、コミットに書かない。値は `.env` にだけ書く。E2E の Git サーバーのアクセストークンは、テストのたびに作って消す Git サーバー用の固定の値にする。
- E2E の real モードは NAS の検証用フォルダに書き込むので、実行の前に内容を示して承認を得る。
- E2E のテストを直したら、落ちた 1 本を単独で数回実行して安定を確かめてから、全件を実行する。
- 開発用の基盤のデータを消す作業（作業 22）は、実行の前に消すものを示して承認を得る。

## 0. isdd-setup の導入の確認

- 内容: `scripts/isdd/check.sh` があることを確かめる。この変更では対応表チェックの走査の範囲（変更設計書 7-3）と依存の規則（7-4）は変わらないので、`isdd-setup` を実行し直す必要は無い。`scripts/isdd/VERSION` がスキルの版と違うと出たときだけ、`isdd-setup` を、実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`、走査の範囲は既存設計 7-3 の 8 つで実行し直す。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/completeness.json` の実行形態（container）、認証（true）、外部連携（true）が詳細設計書と一致している。
- 検証の手順: `bash scripts/isdd/check.sh` を実行し、`scripts/isdd/completeness.json` を読む。

## 0-2. 進行中の変更の登録の確認

- 内容: `docs/active_change` の 1 行目が `.history/20261130-app-folder-clone-and-push-gate/` で、`docs/active_issue` が `github #5` であることを確かめる。今のブランチが `issue-5-clone-repository-on-create` であることを確かめる。正本（`docs/requirements.md`、`docs/detail_design.md`）には、この段階では変更を反映しない（反映は実装後レビューで行う）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` の出力に「進行中の変更」の行があり、`rq_ds_link_checker.py .history/20261130-app-folder-clone-and-push-gate/change_requirements.md .history/20261130-app-folder-clone-and-push-gate/change_detail_design.md --base docs/requirements.md`（isdd-build に同梱）が合格する。登録が無ければ実装を始めず isdd-spec に戻る。
- 検証の手順: 上の 2 つのコマンドと `git branch --show-current` を実行する。

## 1. データクラスに claudecodeui へのプロジェクトの登録の警告を足す

- 内容: `src/applab/models.py` の Environment に `warning_project`（真偽、NOT NULL、既定は偽）を足す（変更設計書 3-1）。既存の DB の形の移し替えは足さない（作業 22 で開発用の基盤のデータを作り直す。E2E は始めに基盤のデータを空にする）。
- 実装する設計 ID: `DS-MD-MODELS`, `DS-SC-ENVIRONMENTS-TABLE-WITH-PROJECT-WARNING`
- 完了条件: `tests/unit/test_models.py` で、新しい環境の `warning_project` が偽で始まることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 2. 作業フォルダのリポジトリのリモートのモジュールを作る

- 内容: `src/applab/services/git_remote.py` を作り、リポジトリの URL の検査、ホストの比べ方、アクセストークンを渡す環境変数、clone の失敗の理由の 4 つの関数を置く（変更設計書 4-2 の「リポジトリの URL の検査」「リポジトリの clone」、5-1）。外部を呼ばない純粋な関数にし、`subprocess` などを import しない。
- 実装する設計 ID: `DS-MD-GIT-REMOTE`, `DS-FN-VALIDATE-REPOSITORY-URL`, `DS-FN-MATCH-GIT-HOST`, `DS-FN-BUILD-GIT-TOKEN-ENVIRONMENT`, `DS-FN-DESCRIBE-CLONE-FAILURE`
- 完了条件: `tests/unit/test_git_remote.py` で、変更設計書 8-1 の「作業フォルダのリポジトリのリモートのモジュール」の行のすべての場合を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 3. 作業フォルダの git の実行を 1 か所にまとめる

- 内容: `src/applab/services/app_folder.py` を作り、AppFolder クラスに、作業フォルダと worktree のフォルダの場所（環境の中と基盤から見た場所）、作業フォルダの `git` の実行（Docker の連携ライブラリのコンテナの中でのコマンドの実行で、環境の利用者として `git -C /workspace/<環境の名前>`）、最上位の確かめを置く（変更設計書 3-1 の環境のデータの置き場所、4-2 の「作業フォルダの git の実行」）。作業フォルダの保存領域の中のフォルダの名前（`app`、`worktrees`）は、このモジュールの定数にする。
- 実装する設計 ID: `DS-MD-APP-FOLDER`, `DS-CL-APP-FOLDER`, `DS-FN-RUN-GIT-IN-APP-FOLDER`, `DS-FN-REQUIRE-APP-FOLDER-REPOSITORY`, `DS-SC-ENVIRONMENT-STORAGE-WITH-APP-FOLDER`
- 完了条件: `tests/unit/test_app_folder.py` で、変更設計書 8-1 の AppFolder の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 4. claudecodeui の連携ライブラリにプロジェクトの作成を足す

- 内容: `external/claudecodeui/src/claudecodeui_client.py` の ClaudecodeuiClient に、`POST /api/projects/create-project`（本文 `path` と `customName`、画面のトークン）を呼んで応答の `project` を返す操作を足す（変更設計書 4-1 の外部システム連携とインターフェース仕様）。業務ロジックは入れない。`external/claudecodeui/docs/research.md` の 4 に、応答の項目（`projectId`、`path`、`displayName`）と、同じ場所が登録済みのときの 409 を書き足す。
- 実装する設計 ID: `DS-MD-CLAUDECODEUI-CLIENT`, `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-CREATE-PROJECT`
- 完了条件: `tests/unit/test_claudecodeui_client.py` で、httpx の差し替えで、本文、トークンのヘッダー、応答の読み取り、409 と `success` が偽のときのエラーを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 5. 環境のイメージと起動スクリプトと削除の前の確認用のスクリプトを直す

- 内容: `environment/Dockerfile` で `/workspace` を root の持ち物、権限 0755 にする（環境の利用者の持ち物にしない）。`environment/scripts/entrypoint.sh` で、claudecodeui を起動する前に `APPLAB_APP_DIR`（無ければ `/workspace`）に移る。`WORKSPACES_ROOT=/workspace` は残す。`environment/scripts/check-unsaved.sh` に 2 つ目の引数（worktree のフォルダ）を足し、変更設計書 9-1 の削除の前の確認用のスクリプトのとおりに worktree を調べる。
- 実装する設計 ID: `DS-OP-ENVIRONMENT-IMAGE-WITH-APP-FOLDER`, `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-APP-FOLDER`, `DS-OP-UNSAVED-CHECK-SCRIPT-WITH-WORKTREES`
- 完了条件: `docker compose build environment-image` が通る。作ったイメージから使い捨てのコンテナを作り（評価用コンテナには触らない）、`/workspace` に環境の利用者で書き込めないこと、一時の作業フォルダと worktree のフォルダで確認用のスクリプトが、worktree の中のコミットしていない変更で `unsaved`、すべて保管済みで `clean` を出すことを確かめて、コンテナを消す。
- 検証の手順: 上のとおり使い捨てのコンテナで確かめる。

## 6. 環境の用意の実行で、作業フォルダを用意し、clone し、プロジェクトを登録する

- 内容: `src/applab/services/provisioner.py` の EnvironmentProvisioner を、変更設計書 4-2 の「環境の用意の実行」の図と表のとおりに直す。初回の作成で作業フォルダの保存領域に `環境の番号/app/` と `環境の番号/worktrees/` を作って持ち主を 1000 にする。コンテナの指定のマウントを `/workspace/<環境の名前>` と `/workspace/<環境の名前>-worktrees` にし、`APPLAB_APP_DIR` を渡す。リポジトリの URL があれば、claudecodeui の起動を待ったあとに環境の中で clone し（作業 2 の関数と作業 3 の AppFolder を使う）、失敗したら中身を消してエラーにする。claudecodeui に利用者を登録して画面の言語を書いたあと、最初の会話の前に作業フォルダをプロジェクトとして登録し、失敗したら警告を立てて続ける。最初の会話を作業フォルダで始める。削除の前の確認のスクリプトに 2 つの引数を渡す。作業フォルダの場所の決め打ち（`WORKSPACE_PATH`）を AppFolder に置き換える。
- 実装する設計 ID: `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-REPOSITORY`, `DS-FN-PREPARE-APP-FOLDERS`, `DS-FN-CLONE-REPOSITORY-INTO-APP-FOLDER`, `DS-FN-REGISTER-APP-FOLDER-PROJECT`, `DS-FN-BUILD-CONTAINER-SPEC-WITH-APP-FOLDER`, `DS-FN-START-FIRST-CONVERSATION-IN-APP-FOLDER`, `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES`
- 完了条件: `tests/unit/test_provisioner.py` で、変更設計書 8-1 の EnvironmentProvisioner の行を確かめて通る。既存の用意の実行のテスト（セット、NAS、入れ子の Docker、最初の会話、画面の言語）も通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 7. 環境の作成でリポジトリの URL を受け取る

- 内容: `src/applab/services/environments.py` の EnvironmentService の作成で、名前の形式の確かめのすぐあとにリポジトリの URL を検査し、URL を用意の実行に渡す。詳細の警告にプロジェクトの登録の文言を足す（変更設計書 3-1、4-1 のインターフェース仕様の環境 API）。`src/applab/api/environments.py` で本文の `repository_url` を受け取る。`src/applab/api/internal.py` の `POST /internal/environments` で同じ項目を受け取り、`src/applab/services/settings_command.py` から環境の作成に渡す。本番環境の詳細の `default_branch` は作業 11 で足す。
- 実装する設計 ID: `DS-MD-ENVIRONMENT-SERVICE`, `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT-WITH-REPOSITORY`, `DS-MD-ENVIRONMENT-API`, `DS-IF-ENVIRONMENT-API-WITH-REPOSITORY`, `DS-MD-COMMAND-INTERNAL-API`, `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-REPOSITORY`
- 完了条件: `tests/unit/test_environment_service.py` と、結合テストの `tests/integration/test_environment_api.py`、`tests/integration/test_command_internal_api.py` で、URL の検査の順と 3 つの文言（入力欄 `repository_url`）、URL が用意の実行に渡ること、詳細の警告の並びを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 8. SMB 共有の場所を作業フォルダにする

- 内容: `src/applab/services/shares.py` の ShareService の共有の追加で登録する場所を `/workspaces/環境の番号/app` にする（変更設計書 4-2 の「そのほかの処理」の SMB サーバーの操作）。フォルダの名前は作業 3 の定数を使う。
- 実装する設計 ID: `DS-CL-SHARE-SERVICE`
- 完了条件: `tests/unit/test_share_service.py` で、共有の追加のコマンドの場所が `/workspaces/<番号>/app` であることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 9. push 済みの確かめを作る

- 内容: `src/applab/services/remote_branch.py` を作り、RemoteBranchChecker クラスに、push 済みの確かめ（(3)〜(8)）、リモートの最新の取り込みと既定のブランチの取り直し（(4)〜(7)）、既定のブランチの上のコミットの解決、既定のブランチの名前の読み取りを置く（変更設計書 4-2 の「本番環境の作成の前の確かめ」「リモートの最新の取り込みと既定のブランチの取り直し」「リリースの前の確かめ」の手順 4〜5、「既定のブランチの名前の表示」）。`git` は作業 3 の AppFolder を通し、トークンの環境変数は作業 2 の関数で作る。
- 実装する設計 ID: `DS-MD-REMOTE-BRANCH-CHECKER`, `DS-CL-REMOTE-BRANCH-CHECKER`, `DS-FN-CHECK-PUSHED-TO-DEFAULT-BRANCH`, `DS-FN-FETCH-REMOTE-DEFAULT-BRANCH`, `DS-FN-RESOLVE-COMMIT-ON-DEFAULT-BRANCH`, `DS-FN-READ-DEFAULT-BRANCH-NAME`
- 完了条件: `tests/unit/test_remote_branch.py` で、変更設計書 8-1 の RemoteBranchChecker の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 10. リリースの中身の取り出しを作業フォルダから行う

- 内容: `src/applab/services/releases.py` の ReleaseManager の、リリースの前の確かめを、解決済みのコミットを受け取って手順 7〜10（`.env.example`、compose のファイル、本番の `.env` の項目、コミットしていない変更の印）を行う形にする。最上位の確かめとコミットの解決は作業 9 へ移す。`git archive` を作業フォルダ（`/workspace/<環境の名前>`）で行う。作業フォルダの場所の決め打ちを AppFolder に置き換える。
- 実装する設計 ID: `DS-MD-RELEASE-MANAGER`, `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH`, `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER`
- 完了条件: `tests/unit/test_release_manager.py` で、変更設計書 8-1 の ReleaseManager の行と、既存の展開と版の入れ替えのテストを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 11. 本番環境の作成とリリースの前に push 済みを確かめ、詳細に既定のブランチを出す

- 内容: `src/applab/services/production.py` の ProductionService の作成を、変更設計書 3-2 と 4-1 のインターフェース仕様の本番環境 API（作成）の順に直す（本番環境は既にあります、(1)、(2)、削除中、トランザクションの外で (3)〜(8)、行の追加）。リリースを、4-2 の「リリースの前の確かめ」の手順 1〜10 の順に直す。前の版に戻すは変えない。詳細に `default_branch` を足す。`src/applab/api/production.py` と環境の中のコマンド専用の API の本番環境の詳細が `default_branch` を返すことを確かめる。
- 実装する設計 ID: `DS-MD-PRODUCTION-SERVICE`, `DS-CL-PRODUCTION-SERVICE`, `DS-FN-CREATE-PRODUCTION-AFTER-PUSH-CHECK`, `DS-FN-RELEASE-PRODUCTION-FROM-DEFAULT-BRANCH`, `DS-MD-PRODUCTION-API`, `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH`
- 完了条件: `tests/unit/test_production_service.py` と結合テストの `tests/integration/test_production_api.py`、`tests/integration/test_command_internal_api.py` で、変更設計書 8-1 の ProductionService の行と、4-1 のインターフェース仕様の本番環境 API（作成とリリース）のエラー仕様の全行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 12. Git の接続先と通知の宛先を消せない文言にする

- 内容: `src/applab/services/connection_settings.py` の通知の宛先の確認を、Git の接続先とメールアドレスの確認に置き換え、文言を「本番環境があるあいだは、Git の接続先とメールアドレスを消せません」にする（変更設計書 5-1）。Git のホストの変更は通す。
- 実装する設計 ID: `DS-MD-CONNECTION-SETTINGS-SERVICE`, `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS`
- 完了条件: `tests/unit/test_connection_settings_service.py` と結合テストの `tests/integration/test_connection_settings_api.py`、`tests/integration/test_command_internal_api.py` で、新しい文言、Git の種類を空にする保存とメールアドレスを空にする保存を断ること、Git のホストの変更を通すことを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 13. 持ち主の変更の確かめの文言と `.env` の場所を直す

- 内容: `src/applab/services/owner_transfer.py` の持ち主の変更で、新しい持ち主の接続設定に Git の接続先とメールアドレスがあることを確かめ、文言を「新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません」にする。`.env` の `APPLAB_` の行の削除を `環境の番号/app/.env` で行う（変更設計書 4-2 の「持ち主の変更」）。
- 実装する設計 ID: `DS-MD-OWNER-TRANSFER-SERVICE`, `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK`, `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV`
- 完了条件: `tests/unit/test_owner_transfer_service.py` と結合テストの `tests/integration/test_users_api.py` で、新しい文言と、`環境の番号/app/.env` から `APPLAB_` の行だけを消すことを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 14. `applab` コマンドと秘密の読み取りを直す

- 内容: `environment/tools/applab.py` に `env create --repository <URL>` を足し、`env show` にエラーの理由の行を、`prod show` に「リモートの既定のブランチ」の行を足す（変更設計書 4-1 のコマンドの表）。使い方の文にも `--repository` を足す。`environment/tools/applab_secrets.py` の秘密の読み取りで、本体の作業ツリーの最上位の `.env` を読む（変更設計書 3-1 の秘密を書く `.env`、4-2 の「秘密の読み取り」）。どちらも標準ライブラリだけで書く。
- 実装する設計 ID: `DS-MD-APPLAB-TOOL`, `DS-IF-SETTINGS-COMMAND-WITH-REPOSITORY`, `DS-MD-APPLAB-SECRETS-TOOL`, `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER`, `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER`
- 完了条件: `tests/unit/test_applab_tool.py` と `tests/unit/test_applab_secrets.py` で、変更設計書 8-1 の「`applab` と秘密の読み取り」の行を確かめて通る（worktree の中で実行しても本体の作業ツリーの `.env` を読む）。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 15. 画面を直す

- 内容: `frontend/src/views/EnvironmentCreateView.vue` に、リポジトリの URL の入力欄（見出し「clone するリポジトリの URL（空なら空の環境を作ります）」、誤りは入力欄の下）を足し、`frontend/src/api.ts` の環境の作成の本文に `repository_url` を足す。`frontend/src/views/EnvironmentDetailView.vue` で、警告と、環境がエラーのときの理由、本番環境の作成で断られたときの理由を、基盤が返したとおりに出す。`frontend/src/views/ProductionDetailView.vue` のリリースの入力欄の説明を「空ならリモートの既定のブランチの最新」にし、その下に「リモートの既定のブランチ: 」と `default_branch` の名前か文言を出す。個人設定画面のコードは変えない（文言は基盤が返す）。画面のモックアップは変更設計書 4-1 のとおり。
- 実装する設計 ID: `DS-MD-ENVIRONMENT-CREATE-VIEW`, `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-REPOSITORY`, `DS-MD-ENVIRONMENT-DETAIL-VIEW`, `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING`, `DS-MD-PRODUCTION-DETAIL-VIEW`, `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH`, `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-NOTIFICATION-ADDRESS`
- 完了条件: `frontend` のビルド（基盤のイメージのビルドに含まれる）が通る。画面の動きは作業 20 の E2E で確かめる。
- 検証の手順: `docker compose build applab` を実行する。

## 16. 共通のスキルを直す

- 内容: `environment/common-skills/` の `platform-settings`、`git-merge-request`、`production-operations`、`nas-mount`、`docker-compose-app` の文書を、変更設計書 9-1 の共通のスキルの中身の表のとおりに直す（見出し「作業フォルダの使い方」と「本番環境を作る前とリリースの前に、リモートの既定のブランチへ push する」を足し、`/workspace` を `/workspace/<環境の名前>` にする）。どれも、選択肢を並べて選ばせる機能に頼らず、文章で質問するように書く。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-APP-FOLDER-GUIDE`
- 完了条件: 5 つの文書に、変更設計書 9-1 の表の [追加] の行の中身がすべてあり、`git grep -n "/workspace" -- environment/common-skills` の行がすべて `/workspace/<環境の名前>` か、`/workspace` の直下に書き込めないことの説明になっている。
- 検証の手順: 上の `git grep` を実行し、5 つの文書を読む。

## 17. isdd のセットを直す（要件外の作業）

- 内容: 変更要件定義書 1-2 の「isdd のセットの直し」のとおり、`sets/isdd/claude/CLAUDE.md` と `sets/isdd/first-prompt.md` を、作業フォルダが `/workspace/<環境の名前>` であること（環境変数 `APPLAB_APP_DIR` にある）と、作業フォルダが既に Git リポジトリなら「アプリを置く Git リポジトリ」の質問を飛ばして、`git remote -v` で確かめた `origin` を使うことに合わせて直す。clone は作業フォルダが空のときだけ `git clone <URL> .` で行うと書く。直したら `sets/isdd/publish.sh` で、この Mac の中の Git サーバー（コンテナ `applab-set-repo`）のセットを作り直す（push 先の URL は `.env` の `E2E_SET_REPOSITORY_URL` と同じリポジトリ。URL を会話とコミットに書かない）（誤り。正しい push 先は `config/settings.yaml` の isdd のセットの URL。経緯は末尾の記録）。基盤の設計の対象外なので、設計 ID は無い。
- 実装する設計 ID: なし（要件外）
- 完了条件: 2 つの文書に `/workspace` だけの作業フォルダの記述が残っておらず、既に Git リポジトリのときに質問を飛ばす指示がある。`publish.sh` が成功し、セットのリポジトリの最新のコミットに直した 2 つの文書が入っている。
- 検証の手順: `git grep -n "/workspace" -- sets/isdd` を実行する。`publish.sh` の出力と、セットのリポジトリの `git log -1` を見る。

## 18. E2E の Git サーバーを足す

- 内容: `e2e/git-server/` に、`alpine:3.22` に `git`、`git-daemon`、`lighttpd` を入れたイメージ、lighttpd の設定（`/git` を `git http-backend` に渡す。`/git/` の下は Basic 認証で利用者 `oauth2` とテスト用のアクセストークンを通し、`/git/private-` で始まるものは別の利用者だけを通す）、起動スクリプト、Basic 認証の利用者の一覧を作る（変更設計書 8-3、8-4 のモックの方式）。`compose.yaml` にサービス `app-git`（プロファイル `mock` と `real`、`0.0.0.0:${APP_GIT_PORT:-18096}` を中の 8000 に公開）を足し、`e2e` が待つようにする。`e2e/env.mock` と `e2e/env.real` に `APP_GIT_PORT` を書く。
- 実装する設計 ID: `DS-TS-E2E-APP-GIT-SERVER`, `DS-OP-COMPOSE-STACK-WITH-APP-GIT`
- 完了条件: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock up -d app-git` で起動し、テスト用のコンテナから、サーバーのコンテナの中で作った空のリポジトリに、テスト用のアクセストークンのヘッダーを付けて push と clone ができ、トークン無しと `private-` のリポジトリでは 401 で断られる。確かめたら止める。
- 検証の手順: 上のとおり使い捨てのリポジトリで確かめる。

## 19. E2E の共通の準備を新しい作業フォルダと push に合わせる

- 内容: `e2e/conftest.py` の、環境の中でのコマンドの実行と `applab` の既定の作業場所を作業フォルダ（`/workspace/<環境の名前>`）にし、作業フォルダの場所を返す部品を足す。E2E の Git サーバーにリポジトリを作る部品、作業フォルダの `origin` を置いてヘッダー付きで push する部品を足す。本番環境の準備（`register_address`、`commit_production_app`、`released_production`）で、Git の接続先を E2E の Git サーバーにし、コミットのあと既定のブランチに push する（変更設計書 8-2 の「既存のシナリオの読み替え」）。既存のテストの `/workspace` を作業フォルダに直す（`e2e/test_environments.py`、`e2e/test_settings_command.py`、`e2e/test_apps_and_storage.py`、`e2e/test_production.py`、`e2e/test_owner_transfer.py`）。本番環境の作成、リリース、持ち主の変更、基盤の設定の共通のスキルのテストは、変更要件定義書の [追加] の行の文言と前提に直す。
- 実装する設計 ID: `DS-TS-PRODUCTION-CREATION-WITH-PUSH-E2E`, `DS-TS-RELEASE-FROM-DEFAULT-BRANCH-E2E`, `DS-TS-OWNER-TRANSFER-WITH-GIT-CHECK-E2E`, `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-WITH-APP-FOLDER-E2E`
- 完了条件: 直した既存のテスト関数（本番環境の作成、リリース、持ち主の変更、基盤の設定の共通のスキル、セットを選んだ環境の作成、秘密の読み取り、作業フォルダの SMB 共有）を 1 本ずつ mock モードで単独で実行して通る。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、直したテスト関数を 1 本ずつ実行する。

## 20. E2E のシナリオを足す

- 内容: 変更設計書 8-2 の [追加] の 5 つのシナリオのテスト関数を書く。リポジトリを指定した環境の作成、リポジトリの URL の誤り、作業フォルダの書き込みの権限、共通のスキルの案内は `e2e/test_app_folder.py`（[追加]）に、push 済みでない本番環境の作成とリリースは `e2e/test_production.py` に置く。claudecodeui のプロジェクトの一覧と worktree の作成は、環境の画面に入ったページの中から画面のトークンを付けて claudecodeui の API を呼ぶ（変更設計書 8-3）。
- 実装する設計 ID: `DS-TS-ENVIRONMENT-CREATION-WITH-REPOSITORY-E2E`, `DS-TS-REPOSITORY-URL-ERRORS-E2E`, `DS-TS-APP-FOLDER-PERMISSIONS-E2E`, `DS-TS-PUSH-REQUIRED-FOR-PRODUCTION-E2E`, `DS-TS-COMMON-SKILLS-GUIDE-APP-FOLDER-E2E`
- 完了条件: 足したテスト関数を 1 本ずつ mock モードで単独で数回実行して通る。real モードは、実行の前に、NAS の検証用フォルダに書き込む内容と、評価用コンテナに触れないことを示して承認を得たときだけ実行する。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、足したテスト関数を 1 本ずつ実行する。

## 21. README に作業フォルダの置き方と作り直しの手順を書く

- 内容: `README.md` に、作業フォルダの置き方（`/workspace/<環境の名前>` と worktree のフォルダ）、環境の作成でリポジトリの URL を指定できること、本番環境の作成とリリースの前にリモートの既定のブランチへ push すること、変更設計書 9-1 の「作業フォルダの置き方の変更のための作り直し」の手順、clone とプロジェクトの登録とリモートへの接続の障害対応（変更設計書 第 10 章の [追加] の 3 行）、テストの実行方法に E2E の Git サーバーを足したことを書く。
- 実装する設計 ID: `DS-OP-README-WITH-APP-FOLDER`, `DS-OP-RESET-FOR-APP-FOLDER-LAYOUT`, `DS-OP-FAILURE-RESPONSE-WITH-REPOSITORY`
- 完了条件: README.md を読むだけで、作り直しの手順と、clone の失敗とリモートに接続できないときの対応がわかる。接続先と認証情報の値を書いていない。
- 検証の手順: README.md を読む。

## 22. 開発用の基盤を作り直す（承認を得てから）

- 内容: 変更設計書 9-1 の「作業フォルダの置き方の変更のための作り直し」の手順を、開発用の基盤（この Mac の `applab` のスタック）で行う。実行の前に、消すもの（環境と本番環境のコンテナ、ネットワーク、NAS のマウントの保存領域、5 つの保存領域。基盤のデータの保存領域にある DB の写し `applab-backup-20261130.db` を含む）と、作り直したあとにすること（最初の管理者でのログイン、利用者と接続設定の登録）をユーザーに示して承認を得る。承認が無ければ実行せず、残っている作業として報告する。E2E のスタック（`applab-e2e`）は、テストが始めに基盤のデータを空にするので対象にしない。
- 実装する設計 ID: `DS-OP-RESET-FOR-APP-FOLDER-LAYOUT`
- 完了条件: 基盤の環境の一覧が空で、新しく作った環境の作業フォルダが `/workspace/<環境の名前>` にある。変更設計書 8-5 の `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS` の行を、確かめた結果で「確認済み」と日付にする（実装後レビューで行う）。
- 検証の手順: `docker compose up -d --build` のあと、基盤の画面で環境を 1 つ作り、環境のコンテナの中で `ls -ld /workspace /workspace/<環境の名前>` を見る。作った環境は消す。

## 23. 対応表（docs/trace_map.md）の更新

- 内容: 実装したファイル、クラス、設計 ID を付けた関数を `docs/trace_map.md` に登録する（書式は対応表のルール）。中身の変わる設計要素の行は、新しい設計 ID に書き換える。
  - `DS-SC-ENVIRONMENTS-TABLE` → `DS-SC-ENVIRONMENTS-TABLE-WITH-PROJECT-WARNING`
  - `DS-SC-DOTENV-SECRETS-WITH-PRODUCTION` → `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER`
  - `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE` → `DS-FN-CREATE-ENVIRONMENT-WITH-REPOSITORY`
  - `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE` → `DS-FN-RUN-PROVISIONING-WITH-REPOSITORY`
  - `DS-FN-BUILD-CONTAINER-SPEC-WITH-RELAY` → `DS-FN-BUILD-CONTAINER-SPEC-WITH-APP-FOLDER`
  - `DS-FN-START-FIRST-CONVERSATION` → `DS-FN-START-FIRST-CONVERSATION-IN-APP-FOLDER`
  - `DS-FN-CHECK-UNSAVED-CHANGES` → `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES`
  - `DS-FN-READ-DOTENV-SECRETS` → `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER`
  - `DS-FN-CREATE-PRODUCTION` → `DS-FN-CREATE-PRODUCTION-AFTER-PUSH-CHECK`
  - `DS-FN-RELEASE-PRODUCTION` → `DS-FN-RELEASE-PRODUCTION-FROM-DEFAULT-BRANCH`
  - `DS-FN-CHECK-RELEASE-SOURCE` → `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH`
  - `DS-FN-PLACE-RELEASE-CONTENT` → `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER`
  - `DS-FN-KEEP-NOTIFICATION-ADDRESS` → `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS`
  - `DS-FN-TRANSFER-ENVIRONMENT-OWNER` → `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK`
  - `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-DOTENV` → `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV`
  - `DS-IF-ENVIRONMENT-CREATE-SCREEN` → `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-REPOSITORY`
  - `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PRODUCTION` → `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING`
  - `DS-IF-PRODUCTION-DETAIL-SCREEN` → `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH`
  - `DS-IF-SETTINGS-COMMAND-WITH-PRODUCTION` → `DS-IF-SETTINGS-COMMAND-WITH-REPOSITORY`
  - `DS-IF-ENVIRONMENT-API-WITH-PRODUCTION` → `DS-IF-ENVIRONMENT-API-WITH-REPOSITORY`
  - `DS-IF-PRODUCTION-API` → `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH`
  - `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-PRODUCTION` → `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-REPOSITORY`
  - `DS-TS-PRODUCTION-CREATION-E2E` → `DS-TS-PRODUCTION-CREATION-WITH-PUSH-E2E`
  - `DS-TS-RELEASE-E2E` → `DS-TS-RELEASE-FROM-DEFAULT-BRANCH-E2E`
  - `DS-TS-OWNER-TRANSFER-E2E` → `DS-TS-OWNER-TRANSFER-WITH-GIT-CHECK-E2E`
  - `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E` → `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-WITH-APP-FOLDER-E2E`

  運用の設計 ID（`DS-OP-*`）の行が対応表にあれば、同じく新しい設計 ID に書き換える（`DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND` → `DS-OP-ENVIRONMENT-IMAGE-WITH-APP-FOLDER` ほか、変更設計書 第 11 章の [削除] と [追加] の組）。次の行を足す: 作業 1〜20 の [追加] の設計 ID（`DS-MD-APP-FOLDER`、`DS-MD-REMOTE-BRANCH-CHECKER`、`DS-MD-GIT-REMOTE` とそのクラスと関数、`DS-IF-CCUI-CREATE-PROJECT`、`DS-FN-PREPARE-APP-FOLDERS` などと、[追加] の `DS-TS` のテスト関数。`DS-TS-E2E-APP-GIT-SERVER` は push 済みでない本番環境の作成とリリースのテスト関数に結ぶ）。
- 実装する設計 ID: 変更設計書の第 11 章の [追加] の設計 ID のすべて
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通る（受け入れ判定は作業 26 の E2E のあとに通る）。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。

## 24. 起動の確認

- 内容: `compose.yaml` で、基盤、Caddy、SMB サーバーが起動し、環境のイメージと本番環境のイメージが作れることを確かめる（詳細設計書 第 9 章）。作業 22 を承認を得て行った場合は、その起動で確かめてよい。
- 実装する設計 ID: なし
- 完了条件: `docker compose up -d --build` がエラーなく終わり、`caddy`、`applab`、`samba` が動いている。基盤のログにエラーが無い。
- 検証の手順: `docker compose up -d --build` のあと `docker compose ps` と `docker compose logs applab` を見る。

## 25. 単体テスト・結合テストの全件通過

- 内容: 単体テストと結合テストを全件実行する。
- 実装する設計 ID: なし
- 完了条件: FAIL が 0 件。失敗したら直して再実行を繰り返す。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 26. E2E テストの全件通過

- 内容: E2E を mock モードで全件実行する。各 `DS-TS-*` を、対応表の `DS-TS` の行でテスト関数（`e2e/...::関数名`）に結ぶ。落ちたテストは、直したあと、その 1 本を単独で数回実行して安定を確かめてから全件を実行し直す。全件は 1 回 50〜95 分かかる（既存の 40〜85 分に、この変更の 5〜10 分を足したもの。開始のときに終了の見込みの時刻を報告し、30 分を超えない間隔で進み具合を確かめる）。`check.sh --strict` が全件「要再実行」になったら `e2e/.pytest_cache/` を消してから測り直す。real モードは、作業 20 の決まりのとおり、承認を得たときだけ実行する。
- 実装する設計 ID: 変更設計書 8-2 の `DS-TS-*` と、既存設計 8-2 の `DS-TS-*`
- 完了条件: mock モードの E2E で FAIL が 0 件。結果が `e2e/results/e2e.xml` に出ている。
- 検証の手順: E2E（mock モード、全件）のコマンドを実行する。

## 27. README.md の記載

- 内容: README.md の「起動方法」と「初期ユーザー」が今の手順のとおりであることを確かめる。作業 21 の変更が入っていることを確かめる。
- 実装する設計 ID: `DS-OP-README-WITH-APP-FOLDER`（作業 21 で直したもの）
- 完了条件: README.md を読むだけで、初回の起動と最初の管理者でのログインまで行え、作業フォルダの置き方と push してからリリースすることがわかる。
- 検証の手順: README.md を読む。

## 28. 実装の完了のチェック

- 内容: 実装の完了のチェッカーを実行する。
- 実装する設計 ID: なし
- 完了条件: `python3 scripts/isdd/implementation_completeness_checker.py .` の全項目が OK。
- 検証の手順: 上のコマンドを実行する。

## 29. すべての変更点を実装したかの確認

- 内容: 変更設計書の第 11 章の [追加] の設計 ID がすべて対応表にあり、[削除] の設計 ID が対応表に残っていないことを確かめる。基盤のコードに作業フォルダを `/workspace` と決め打ちした所が残っていないこと、アクセストークンが URL、引数、ログ、リポジトリの設定ファイルに出ないこと、文書とコードとコミットに接続先と認証情報の値が無いことを確かめる。
- 実装する設計 ID: 変更設計書の第 11 章のすべて
- 完了条件: 漏れが 0 件。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。`git grep -n '"/workspace"' -- src environment/tools` の行が AppFolder の親のフォルダの定数だけであることを見る。E2E のリポジトリを指定した環境の作成のあと、環境の中で `git -C /workspace/<環境の名前> config --list` にアクセストークンが無く、`docker compose logs applab` にトークンが出ていないことを見る。

## 変更フローで直した要件

無し（設計の途中で、変更要件定義書を直す必要は出なかった）。

## 実装と実装後レビューの記録

- 作業 1〜29 は実装済み。単体テストと結合テスト 2427 件、E2E の mock モード 35 本と real モード 39 本がすべて通り、`bash scripts/isdd/check.sh --strict` はエラー 0 件・警告 0 件だった。
- 作業 17（isdd のセットの直し）は完了した。ただし、この tasks.md の作業 17 の push 先の記述（`.env` の `E2E_SET_REPOSITORY_URL` と同じリポジトリ）は誤りだった。そこは E2E のテスト用のセットのリポジトリで、実装の作業中に一度 isdd のセットをそこへ push してしまったが、`git revert` で元に戻した（テスト用のセットの中身は sample-skill などを含む元の状態に戻り、real モードの全件が通った）。開発用の基盤が使う isdd のセット（`config/settings.yaml` が指すリポジトリ）への push は、ユーザー本人の許可を受けて元のセッションが 2026-12-01 08:55 ごろに `sets/isdd/publish.sh` で行った（isdd の版は v2.5.0 のまま。変わったのは `claude/CLAUDE.md` と `first-prompt.md` だけ。セットのリポジトリの新しいコミットは `eb465cf`）。
- 作業 22（開発用の基盤の作り直し）は、2026-12-01 01:50 に行った。消す前は利用者 1 人、環境 0 件、本番環境 0 件で、承認を得た範囲のものだけを消して作り直した。新しく作った環境の作業フォルダの場所はまだ確かめていないので、詳細設計書 8-5 の `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS` は「未確認」のまま残した。
- 2026-12-01 に実装後レビューで、変更要件定義書と変更設計書を正本（`docs/requirements.md`、`docs/detail_design.md`）に反映し、`docs/active_change` を消した。`docs/operations.md` の 6-2 の 2 つの項目を「要件に反映済み」にし、10 章に記録を足した。

### ユーザーが行う残作業

1. 開発用の基盤の画面で環境を 1 つ作り、環境のコンテナの中で `ls -ld /workspace /workspace/<環境の名前>` を見て、作業フォルダが `/workspace/<環境の名前>` にあることを確かめる。確かめたら、詳細設計書 8-5 の `RQ-NF-NO-MIGRATION-OF-EXISTING-ENVIRONMENTS` の行を「確認済み」と確認日にする。作った環境は消す。
2. 本番の Linux サーバーができたら、詳細設計書 8-5 の未確認の 6 件（`RQ-NF-INTERNAL-NETWORK-ONLY`、`RQ-NF-CONCURRENT-USERS-5`、`RQ-NF-HTTPS-IN-PRODUCTION`、`RQ-NF-MAC-AND-LINUX`、`RQ-OP-CONFIRM-MAIL-ON-SERVER`、`RQ-OP-PRODUCTION-DATA-BACKUP`）を確かめる。
