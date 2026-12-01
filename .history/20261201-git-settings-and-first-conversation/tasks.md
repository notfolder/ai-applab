# tasks.md: Git の接続設定を使う Git サービスに要る項目だけにし、初めて環境に入ったときに最初の会話を開く

変更のディレクトリ: `.history/20261201-git-settings-and-first-conversation/`
正本に重ねて読む文書: `change_requirements.md`（変更要件定義書）、`change_detail_design.md`（変更設計書）、`design_decisions.md`（設計の判断）
issue: GitHub #7（ブランチ `issue-7-simplify-git-settings-and-first-conversation`）

上から順に実行する。設計に無い設計要素が要るとわかったら、実装を止めて `docs/proposals.md` に書き、isdd-spec の設計の見直しを待つ。コードには要件 ID と設計 ID を書かない。作業の決まり（github、`commit.unit` は `task`）に従い、1 件を終えるごとに `#7` を入れてコミットし、`git push` する（`--no-verify` は使わない）。

共通のコマンド:

- 単体テストと結合テスト: `docker compose --profile test run --rm unit pytest tests`
- E2E（mock モード、全件）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml`
- E2E（mock モード、1 本だけ）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`
- 対応表と依存の規則の確認: `bash scripts/isdd/check.sh`

守ること（プロジェクトの `CLAUDE.md`）:

- claudecodeui には手を加えない。評価用コンテナ `claudecodeui-eval` には触らない（環境のイメージの確かめは、使い捨てのコンテナで行い、終わったら消す）。
- 接続先と認証情報（IP アドレス、ホスト名、共有名、キー、トークン、リポジトリの URL）を、文書、コード、会話、コミットに書かない。値は `.env` と `config/settings.yaml` にだけある。E2E の Git サーバーのアクセストークンは、テストのたびに作って消す Git サーバー用の固定の値にする（既存のとおり）。
- E2E のテストを直したら、落ちた 1 本（足したテストと直したテストも同じ）を単独で数回（3 回）実行して安定を確かめてから、全件を実行する。
- E2E の real モードは NAS の検証用フォルダに書き込むので、実行の前に、書き込む内容と評価用コンテナに触れないことを依頼者に示して承認を得る。承認が無ければ real モードは実行せず、残っている作業として報告する。
- E2E のあとで `check.sh --strict` が全件「要再実行」になったら、`e2e/.pytest_cache/` を消してから測り直す。
- 開発用の基盤（この Mac の `applab` のスタック）の DB は、この変更の起動で移し替わる（データは消さない）。起動の前に DB のファイルを写しておく（作業 19）。

## 0. isdd-setup の導入の確認

- 内容: `scripts/isdd/check.sh` があることを確かめる。この変更では対応表チェックの走査の範囲（変更設計書 7-3）と依存の規則（7-4）は変わらないので、`isdd-setup` を実行し直す必要は無い。`scripts/isdd/VERSION` がスキルの版と違うと出たときだけ、`isdd-setup` を、実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`、走査の範囲は既存設計 7-3 の 8 つで実行し直す。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/completeness.json` の実行形態（container）、認証（true）、外部連携（true）が詳細設計書と一致している。
- 検証の手順: `bash scripts/isdd/check.sh` を実行し、`scripts/isdd/completeness.json` を読む。

## 0-2. 進行中の変更の登録の確認

- 内容: `docs/active_change` の 1 行目が `.history/20261201-git-settings-and-first-conversation/` で、`docs/active_issue` が `github #7` であることを確かめる。今のブランチが `issue-7-simplify-git-settings-and-first-conversation` であることを確かめる。正本（`docs/requirements.md`、`docs/detail_design.md`）には、この段階では変更を反映しない（反映は実装後レビューで行う）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` の出力に「進行中の変更」の行があり、`rq_ds_link_checker.py .history/20261201-git-settings-and-first-conversation/change_requirements.md .history/20261201-git-settings-and-first-conversation/change_detail_design.md --base docs/requirements.md`（isdd-build に同梱）が合格する。登録が無ければ実装を始めず isdd-spec に戻る。
- 検証の手順: 上の 2 つのコマンドと `git branch --show-current` を実行する。

## 1. データクラスの接続設定の制約と環境の列を直す

- 内容: `src/applab/models.py` の ConnectionSettings の CHECK 制約から `git_token is not null` の条件を外す（変更設計書 3-1 の表全体の制約）。Environment に `first_conversation_id`（TEXT、NULL を許す）と `first_conversation_opened`（BOOLEAN、NOT NULL、既定は偽、DB の既定値 `0`）を足す。
- 実装する設計 ID: `DS-MD-MODELS`, `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN`, `DS-SC-ENVIRONMENTS-TABLE-WITH-FIRST-CONVERSATION`
- 完了条件: `tests/unit/test_models.py` で、種類が GitLab でトークンの無い接続設定の行を保存できること、種類があって名前かメールアドレスかホスト名が無い行は制約で断られること、新しい環境の `first_conversation_id` が空で `first_conversation_opened` が偽で始まることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 2. DB の形の移し替えを広げる

- 内容: `src/applab/database.py` の移し替えを、変更設計書 9-1 の初期化の (1)〜(3) を 1 つのトランザクションで行う関数に置き換える（既存の公開アプリと NAS のマウントの作り直しの手順を (2) の接続設定の作り直しにも使い、(3) で環境の 2 つの列を足す）。`create_session_factory` から新しい関数を呼ぶ。
- 実装する設計 ID: `DS-MD-DATABASE`, `DS-FN-MIGRATE-SCHEMA-ON-STARTUP`, `DS-OP-DATABASE-INITIALIZATION-WITH-GIT-SETTINGS-MIGRATION`
- 完了条件: `tests/unit/test_database.py` で、変更設計書 8-1 の「DB の形の移し替え」の行のすべての場合を確かめて通る（旧い形の DB の行が残る、環境の既存の行が空と偽になる、トークンの無い接続設定を保存できる、2 回目の起動と新しい DB では何も移さない、途中の失敗で DB が書き換え前のまま）。既存の移し替えのテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 3. 接続設定の Git の値の読み取りと Git の部分の検証を作る

- 内容: `src/applab/services/connection_settings.py` に、接続設定の Git の値の読み取りの関数（モジュールの関数。変更設計書 4-2 の同じ名前の節）を足す。ConnectionSettingsService の保存の Git の部分を、Git の部分の検証（4-2 の 1〜7）に置き換え、本文の `clear_git_token` を受け取る。取得の応答の Git の値を、読み取りの関数を通した値にする（種類が GitHub ならホスト名は `github.com`、トークンが無ければ伏せ字は空の文字列）。既存の「Git の接続先と通知の宛先の確認」は変えない。
- 実装する設計 ID: `DS-MD-CONNECTION-SETTINGS-SERVICE`, `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-READ-GIT-CONNECTION`, `DS-FN-VALIDATE-GIT-CONNECTION`, `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD`
- 完了条件: `tests/unit/test_connection_settings_service.py` で、変更設計書 8-1 の「接続設定の Git の値の読み取り」と「ConnectionSettingsService」の行を確かめて通る。結合テストの `tests/integration/test_connection_settings_api.py` で、変更設計書 4-1 のインターフェース仕様の接続設定 API（[追加] の行）のエラー仕様の全行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 4. 環境の中のコマンドからの接続設定の一部の変更を直す

- 内容: `src/applab/services/settings_command.py` の接続設定の一部の変更を、変更設計書 4-2 の「接続設定の一部の変更」の [追加] の行のとおりに直す（GitHub でホスト名があれば「GitHub ではホスト名を指定しません」で断る、アクセストークンを必須にしない、`clear_token` を保存の処理の消す指定に渡す）。登録済みの値を読む所は作業 3 の読み取りの関数を使う。`src/applab/api/internal.py` は変えない。
- 実装する設計 ID: `DS-MD-SETTINGS-COMMAND-SERVICE`, `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN`, `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-REPOSITORY`
- 完了条件: `tests/unit/test_settings_command_service.py` で、変更設計書 8-1 の SettingsCommandService の行を確かめて通る。結合テストの `tests/integration/test_command_internal_api.py` で、変更設計書 4-1 のインターフェース仕様の環境の中のコマンド専用の API（Git の接続先の変更）の [追加] の行のエラー仕様の全行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 5. `applab settings git` と任意の秘密の読み取りを直す

- 内容: `environment/tools/applab_secrets.py` に、任意の秘密の読み取りの関数（変更設計書 4-2 の「秘密の読み取り」の任意の秘密の読み取りの 1〜4）を足す。本体の作業ツリーの最上位を求める処理、`.gitignore` の確かめ、`.env` の形式の読み方は、必須の秘密の読み取りと共通の内部の処理にする（必須の秘密の読み取りの動きは変えない）。`environment/tools/applab.py` の `settings git` を、変更設計書 4-1 の「`applab settings git` の引数の決まり」のとおりに直し（`--clear-token` を足し、`--kind github` は `--host` を求めず、アクセストークンは任意の秘密の読み取りで読む）、使い方の文も直す。`settings show` のトークンが無いときは「未登録」にする（基盤が空の伏せ字を返したとき）。どちらも標準ライブラリだけで書く。
- 実装する設計 ID: `DS-MD-APPLAB-TOOL`, `DS-IF-SETTINGS-COMMAND-WITH-OPTIONAL-GIT-TOKEN`, `DS-MD-APPLAB-SECRETS-TOOL`, `DS-FN-READ-OPTIONAL-DOTENV-SECRET`
- 完了条件: `tests/unit/test_applab_tool.py` と `tests/unit/test_applab_secrets.py` で、変更設計書 8-1 の「`applab` と秘密の読み取り」の行を確かめて通る。既存の必須の秘密の読み取りのテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 6. claudecodeui の連携ライブラリに会話の画面の場所を足す

- 内容: `external/claudecodeui/src/claudecodeui_client.py` の ClaudecodeuiClient に、会話の識別子から会話の画面の場所（`/session/<符号化した識別子>`）を返す、通信をしない静的な関数を足す（変更設計書 4-1 のインターフェース仕様と外部システム連携）。業務ロジックは入れない。`external/claudecodeui/docs/research.md` の 4 に会話の画面の経路があることを確かめる（2026-12-01 の接続テストで記録済み）。
- 実装する設計 ID: `DS-MD-CLAUDECODEUI-CLIENT`, `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-CONVERSATION-PAGE-PATH`
- 完了条件: `tests/unit/test_claudecodeui_client.py` で、変更設計書 8-1 の「claudecodeui の連携ライブラリ」の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 7. 環境の画面に入るページで、初めてなら最初の会話の画面へ移す

- 内容: `src/applab/services/gate.py` の GateService の入るページの用意を、変更設計書 4-2 の「環境の画面に入る流れ」の「入るためのページの用意」のとおりに直す（claudecodeui へのログインのあと、条件付きの更新文で「開いた」を記録し、移り先を返す。移り先は作業 6 の関数で作る）。`src/applab/api/gate.py` の入るためのページの HTML を、返された移り先へ `location.replace` で移る形にする（移り先は JSON の文字列として埋め込む）。記録の更新文が失敗したら 502「環境の画面を開けませんでした」にする。Caddy の設定は変えない。
- 実装する設計 ID: `DS-MD-GATE-SERVICE`, `DS-CL-GATE-SERVICE`, `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE`, `DS-MD-GATE-API`, `DS-IF-GATE-API-WITH-FIRST-CONVERSATION`
- 完了条件: `tests/unit/test_gate_service.py` で、変更設計書 8-1 の GateService の行を確かめて通る。結合テストの `tests/integration/test_gate_api.py` で、入るためのページの HTML の移り先が 1 回目は `/session/<識別子>`、2 回目は `/`、識別子の無い環境は `/` であること、ログインの失敗で 502 になり記録しないことを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 8. 環境の用意の実行で、最初の会話の識別子を記録し、Git の値を読み取りの関数で読む

- 内容: `src/applab/services/provisioner.py` の EnvironmentProvisioner の用意の実行で、持ち主の接続設定の Git の部分を作業 3 の読み取りの関数の値にしてから、コンテナの指定とリポジトリの clone に渡す（変更設計書 4-2 の「環境の用意の実行」の「接続設定の読み取り」の行）。初回の作成で最初の会話の開始が識別子を返したら、終わりの書き込みで `first_conversation_id` に書く（4-2 の「最初の会話」の [追加] の行）。再開と作り直しでは識別子と「開いたか」を書き換えない。コンテナの指定の組み立てと clone とトークンの環境変数の関数は変えない。
- 実装する設計 ID: `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-FIRST-CONVERSATION-RECORD`
- 完了条件: `tests/unit/test_provisioner.py` で、変更設計書 8-1 の EnvironmentProvisioner の行を確かめて通る。既存の用意の実行のテスト（セット、NAS、入れ子の Docker、最初の会話、画面の言語、clone、プロジェクトの登録）も通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 9. 本番環境の作成とリリースで、トークンを問わず、Git の値を読み取りの関数で読む

- 内容: `src/applab/services/production.py` の ProductionService の作成の (1) をアクセストークンを問わない確かめにし（変更設計書 4-2 の「本番環境の作成の前の確かめ」の [追加] の行）、作成とリリースで RemoteBranchChecker に渡すホスト名とアクセストークンを、作業 3 の読み取りの関数の値にする。RemoteBranchChecker は変えない。
- 実装する設計 ID: `DS-MD-PRODUCTION-SERVICE`, `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN`, `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST`
- 完了条件: `tests/unit/test_production_service.py` で、変更設計書 8-1 の ProductionService の行を確かめて通る。結合テストの `tests/integration/test_production_api.py` と `tests/integration/test_command_internal_api.py` の本番環境の作成とリリースのテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 10. 環境の起動スクリプトの `git` の認証を直す

- 内容: `environment/scripts/entrypoint.sh` の Git の認証の設定を、変更設計書 9-1 の環境の起動スクリプト（[追加] の行）のとおりに直す（前の起動の認証のファイルと `credential.helper` の設定を消す、トークンが無ければ認証を作らない、あれば `https://` と `http://` の 2 行を書く）。
- 実装する設計 ID: `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-OPTIONAL-GIT-TOKEN`
- 完了条件: `docker compose build environment-image` が通る。作ったイメージから使い捨てのコンテナを 2 つ作り（評価用コンテナには触らない）、`GIT_KIND=gitlab`、`GIT_HOST`、`GIT_TOKEN`、`GIT_USER_NAME`、`GIT_USER_EMAIL` にテスト用の値を渡したほうで `~/.git-credentials` に `https://` と `http://` の 2 行があり `glab` の設定があること、`GIT_TOKEN` を空にしたほうで `~/.git-credentials` と `gh` と `glab` の設定が無く、`git config --global credential.helper` が空で、名前とメールアドレスは設定されていることを確かめて、コンテナを消す。
- 検証の手順: 上のとおり使い捨てのコンテナで確かめる（起動スクリプトの Git の設定の部分だけを、コンテナの中で環境の利用者のホームを空にして実行してもよい）。

## 11. 個人設定画面を直す

- 内容: `frontend/src/views/PersonalSettingsView.vue` の Git の欄を、変更設計書 4-1 の個人設定画面の [追加] の行と「個人設定画面の決まり」とモックアップのとおりに直す（種類の選択に「使わない」、ホスト名の入力欄は GitLab のときだけ、GitHub のときは「ホスト名: github.com」、見出し「アクセストークン（任意）」、消すチェックは登録済みのときだけ、トークンが無いときの説明、理由は基盤が返した入力欄の下）。`frontend/src/api.ts` の接続設定の保存の本文に `clear_git_token` を足す。E2E が使う要素に `data-testid` を付ける（種類の選択、ホスト名の入力欄、ホスト名の表示、トークンの入力欄、消すチェック、トークンが無いときの説明、各入力欄の理由）。
- 実装する設計 ID: `DS-MD-PERSONAL-SETTINGS-VIEW`, `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN`
- 完了条件: `frontend` のビルド（基盤のイメージのビルドに含まれる）が通る。画面の動きは作業 15 の E2E で確かめる。
- 検証の手順: `docker compose build applab` を実行する。

## 12. 共通のスキルを直す

- 内容: `environment/common-skills/` の `platform-settings`、`git-merge-request`、`production-operations` の文書を、変更設計書 9-1 の共通のスキルの中身の表（[追加] の 3 行）のとおりに直す。どれも、選択肢を並べて選ばせる機能に頼らず、文章で質問するように書く。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-OPTIONAL-GIT-TOKEN-GUIDE`
- 完了条件: 3 つの文書に表の中身がすべてあり、`git grep -n "settings git" -- environment/common-skills` の行で、GitHub の例に `--host` が付いておらず、`APPLAB_GIT_TOKEN` を必須と書いた所が残っていない。既存の E2E の共通のスキルのテスト（基盤の設定、作業フォルダ、本番環境の運用）が確かめる見出しと文は残っている。
- 検証の手順: 上の `git grep` を実行し、3 つの文書を読む。

## 13. isdd のセットを直す（要件外の作業）

- 内容: 変更要件定義書 1-2 の「isdd のセットの直し」のとおり、`sets/isdd/first-prompt.md` を利用者の一言「はじめに何をすればよいですか？」だけにする。`sets/isdd/claude/CLAUDE.md` に次を書く。(1) その問いには「作りたいアプリの相談をしてください。」とだけ答える。(2) 相談を受けたら、作業フォルダ（環境変数 `APPLAB_APP_DIR`）の状態（空か、isdd の文書があるか、コードだけがあるか）と相談の内容で、スキル（isdd-spec の新規か変更、isdd-reverse-engineering）を選ぶ。(3) 作業フォルダが Git リポジトリでなければ、ファイルを作る前に `git init` だけ行い、リモートのリポジトリは push が要るとき（本番環境を作る前など）に利用者に文章で聞く。既存の決まり（1 つの環境に 1 つのアプリ、`/workspace` の直下に書けない、作業フォルダが既に Git リポジトリなら clone も `git init` もしない）は残す。直したら、`sets/isdd/publish.sh` でセットを作り直す。push 先は `config/settings.yaml` の isdd のセットの URL（`skill_sets` の `name` が `isdd` の項目の `url`）で、`.env` の `E2E_SET_REPOSITORY_URL`（E2E のテスト用のセットのリポジトリ）ではない。URL を会話、文書、コミットに書かない（コマンドには `config/settings.yaml` から読んだ値を変数で渡す）。依頼者が差分の確認なしでの push を承認した（2026-12-01）。基盤の設計の対象外なので、設計 ID は無い。
- 実装する設計 ID: なし（要件外）
- 完了条件: `sets/isdd/first-prompt.md` が利用者の一言だけで、`sets/isdd/claude/CLAUDE.md` に (1)〜(3) と既存の決まりがある。承認を得て `publish.sh` が成功し、セットのリポジトリの最新のコミットに直した 2 つのファイルが入っている（isdd の版は今の版のまま）。
- 検証の手順: 2 つのファイルを読む。`publish.sh` の出力と、セットのリポジトリの `git log -1 --stat` を見る。開発用の基盤で isdd のセットを選んで環境を作るのは、依頼者が確かめる（作業 21 の real モードの承認と一緒に聞く）。

## 14. E2E の Git サーバーに認証なしのリポジトリを足す

- 内容: `e2e/git-server/` の lighttpd の設定を、変更設計書 8-4 のモックの方式の [追加] の行のとおりに直す（`/git/public-` で始まる要求は Basic 認証を求めずに `git http-backend` に渡す。ほかは既存のとおり）。`e2e/conftest.py` に、`public-` で始まる名前で、`http.receivepack` を真にしたリポジトリを作る部品を足す（変更設計書 8-3）。
- 実装する設計 ID: `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES`
- 完了条件: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock up -d --build app-git` で起動し、テスト用のコンテナから、`public-` のリポジトリにヘッダー無しで push と clone ができ、ほかのリポジトリはヘッダー無しでは 401、テスト用のアクセストークンのヘッダー付きなら push と clone ができ、`private-` のリポジトリはテスト用のアクセストークンでは 401 になる。確かめたら止める。
- 検証の手順: 上のとおり使い捨てのリポジトリで確かめる。

## 15. 既存の E2E の 2 本を新しい要件のシナリオに直す

- 内容: `e2e/test_users_and_settings.py` の接続設定のテスト関数を、変更設計書 8-2 の接続設定のシナリオ（[追加] の行）のとおりに直す（手順 1〜10。5 で `https://` と `http://` の 2 行、7 で GitHub のホスト名の表示、8 で同時の指定の断り、9 でトークンの削除、10 で停止と再開のあとに認証が無いこと）。`e2e/test_settings_command.py` の `.env` の変数の欠けのテスト関数を、`APPLAB_AI_KEY` のシナリオ（[追加] の行）に直す（前提で AI の接続方式を「月額契約にログイン」にする）。
- 実装する設計 ID: `DS-TS-CONNECTION-SETTINGS-WITH-OPTIONAL-GIT-TOKEN-E2E`, `DS-TS-MISSING-DOTENV-AI-KEY-E2E`
- 完了条件: 直した 2 本のテスト関数を、それぞれ mock モードで単独で 3 回続けて実行して、3 回とも通る。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、直したテスト関数を 1 本ずつ 3 回実行する。

## 16. E2E のシナリオを 2 本足し、影響のある既存のテストを単独で確かめる

- 内容: 変更設計書 8-2 の [追加] の 2 つのシナリオのテスト関数を書く。Git の接続先のトークンなしの登録は `e2e/test_settings_command.py`、最初の会話を開くは `e2e/test_environments.py` に置く（変更設計書 8-2 のテスト関数の置き場所）。最初の会話を開くの手順 4 は、新しいブラウザの文脈で開く。続けて、環境の画面に入る既存のテストと、環境の中の `git` の認証にかかわる既存のテスト（セットを選んだ環境の作成、環境の画面の言語、リポジトリを指定した環境の作成、作業フォルダの書き込みの権限、push 済みでない本番環境の作成とリリース）を、1 本ずつ mock モードで単独で 1 回実行する。落ちたら直し、直したテスト関数は単独で 3 回続けて通るまで確かめる。
- 実装する設計 ID: `DS-TS-GIT-SETTINGS-WITHOUT-TOKEN-E2E`, `DS-TS-OPEN-FIRST-CONVERSATION-E2E`
- 完了条件: 足した 2 本のテスト関数を、それぞれ mock モードで単独で 3 回続けて実行して、3 回とも通る。影響のある既存の 5 本が単独で通る（直したものは 3 回続けて通る）。real モードは、作業 21 の決まりのとおり、承認を得たときだけ実行する。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、足したテスト関数と既存の 5 本を 1 本ずつ実行する。

## 17. README を直す

- 内容: `README.md` を、変更設計書 9-1 の README の [追加] の行の (1)〜(5) のとおりに直す（clone の説明、初めて開いたときの最初の会話、接続設定の Git の説明、障害対応の表の 2 行と DB の移し替えの行、E2E の Git サーバーの認証なしのリポジトリ）。障害対応の表は、変更設計書 第 10 章の [追加] の行と同じ中身にする。
- 実装する設計 ID: `DS-OP-README-WITH-OPTIONAL-GIT-TOKEN`, `DS-OP-FAILURE-RESPONSE-WITH-REPOSITORY`
- 完了条件: README.md を読むだけで、GitHub ではホスト名を入れないこと、アクセストークンが任意で消せること、初めて開いたときに最初の会話が開くこと、トークンなしで認証に失敗したときの直し方がわかる。接続先と認証情報の値を書いていない。
- 検証の手順: README.md を読む。

## 18. 対応表（docs/trace_map.md）の更新

- 内容: 実装したファイル、クラス、設計 ID を付けた関数を `docs/trace_map.md` に登録する（書式は対応表のルール）。中身の変わる設計要素の行は、新しい設計 ID に書き換える。
  - `DS-SC-CONNECTION-SETTINGS-TABLE` → `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN`
  - `DS-SC-ENVIRONMENTS-TABLE-WITH-PROJECT-WARNING` → `DS-SC-ENVIRONMENTS-TABLE-WITH-FIRST-CONVERSATION`
  - `DS-FN-MIGRATE-SCHEMA-FOR-PRODUCTION` → `DS-FN-MIGRATE-SCHEMA-ON-STARTUP`
  - `DS-FN-MERGE-CONNECTION-SETTINGS` → `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN`
  - `DS-FN-RUN-PROVISIONING-WITH-REPOSITORY` → `DS-FN-RUN-PROVISIONING-WITH-FIRST-CONVERSATION-RECORD`
  - `DS-FN-CREATE-PRODUCTION-AFTER-PUSH-CHECK` → `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN`
  - `DS-FN-RELEASE-PRODUCTION-FROM-DEFAULT-BRANCH` → `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST`
  - `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-NOTIFICATION-ADDRESS` → `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN`
  - `DS-IF-SETTINGS-COMMAND-WITH-REPOSITORY` → `DS-IF-SETTINGS-COMMAND-WITH-OPTIONAL-GIT-TOKEN`
  - `DS-IF-GATE-API` → `DS-IF-GATE-API-WITH-FIRST-CONVERSATION`
  - `DS-TS-CONNECTION-SETTINGS-E2E` → `DS-TS-CONNECTION-SETTINGS-WITH-OPTIONAL-GIT-TOKEN-E2E`
  - `DS-TS-MISSING-DOTENV-VARIABLE-E2E` → `DS-TS-MISSING-DOTENV-AI-KEY-E2E`
  - `DS-TS-E2E-APP-GIT-SERVER` → `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES`（push 済みでない本番環境の作成とリリースのテスト関数と、Git の接続先のトークンなしの登録のテスト関数に結ぶ）

  運用の設計 ID（`DS-OP-*`）の行が対応表にあれば、同じく新しい設計 ID に書き換える（`DS-OP-DATABASE-INITIALIZATION-WITH-MIGRATION` → `DS-OP-DATABASE-INITIALIZATION-WITH-GIT-SETTINGS-MIGRATION`、`DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-APP-FOLDER` → `DS-OP-ENVIRONMENT-ENTRYPOINT-WITH-OPTIONAL-GIT-TOKEN`、`DS-OP-COMMON-SKILLS-WITH-APP-FOLDER-GUIDE` → `DS-OP-COMMON-SKILLS-WITH-OPTIONAL-GIT-TOKEN-GUIDE`、`DS-OP-README-WITH-APP-FOLDER` → `DS-OP-README-WITH-OPTIONAL-GIT-TOKEN`）。次の行を足す: `DS-FN-READ-GIT-CONNECTION`、`DS-FN-VALIDATE-GIT-CONNECTION`、`DS-FN-READ-OPTIONAL-DOTENV-SECRET`、`DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE`、`DS-IF-CCUI-CONVERSATION-PAGE-PATH`、`DS-TS-GIT-SETTINGS-WITHOUT-TOKEN-E2E`、`DS-TS-OPEN-FIRST-CONVERSATION-E2E`。モジュールの行（`DS-MD-DATABASE` など）の備考は、変更設計書 7-2 の [追加] の行の役割に合わせる。
- 実装する設計 ID: 変更設計書の第 11 章の [追加] の設計 ID のすべて
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通る（受け入れ判定は作業 21 の E2E のあとに通る）。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。

## 19. 起動の確認

- 内容: `compose.yaml` で、基盤、Caddy、SMB サーバーが起動し、環境のイメージと本番環境のイメージが作れることを確かめる（詳細設計書 第 9 章）。この起動で、開発用の基盤の DB が移し替わる（データは消さない）。起動の前に、基盤のデータの保存領域の `applab.db` を同じ保存領域の中に日付付きの名前で写しておく（移し替えに失敗したときに戻せるようにするため）。写しは消さずに残し、残したことを報告する。
- 実装する設計 ID: なし
- 完了条件: `docker compose up -d --build` がエラーなく終わり、`caddy`、`applab`、`samba` が動いている。基盤のログに「DB の形を移し替えました: 」の行（接続設定と環境）があり、エラーが無い。基盤の画面で個人設定画面に登録済みの接続設定が出る（開発用の基盤に利用者がいるとき）。
- 検証の手順: DB を写したあと `docker compose up -d --build` を実行し、`docker compose ps` と `docker compose logs applab` を見る。

## 20. 単体テスト・結合テストの全件通過

- 内容: 単体テストと結合テストを全件実行する。
- 実装する設計 ID: なし
- 完了条件: FAIL が 0 件。失敗したら直して再実行を繰り返す。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 21. E2E テストの全件通過

- 内容: E2E を mock モードで全件実行する。各 `DS-TS-*` を、対応表の `DS-TS` の行でテスト関数（`e2e/...::関数名`）に結ぶ。落ちたテストは、直したあと、その 1 本を単独で 3 回続けて実行して安定を確かめてから全件を実行し直す。全件は 1 回 55〜105 分かかる見込み（前の変更の tasks.md の見込みの 50〜95 分に、この変更で足す 2 本の 6〜10 分を足したもの。前回の real モードの全件 39 本の実測は約 128 分）。開始のときに終了の見込みの時刻を報告し、30 分を超えない間隔で進み具合を確かめる。`check.sh --strict` が全件「要再実行」になったら `e2e/.pytest_cache/` を消してから測り直す。real モードは、実行の前に、NAS の検証用フォルダに書き込む内容と、評価用コンテナに触れないことを依頼者に示して承認を得たときだけ実行する。承認が無ければ実行せず、real モードの受け入れ判定が「未実行」で残ることを報告する。
- 実装する設計 ID: 変更設計書 8-2 の `DS-TS-*` と、既存設計 8-2 の `DS-TS-*`
- 完了条件: mock モードの E2E で FAIL が 0 件。結果が `e2e/results/e2e.xml` に出ている。
- 検証の手順: E2E（mock モード、全件）のコマンドを実行する。

## 22. README.md の記載

- 内容: README.md の「起動方法」と「初期ユーザー」が今の手順のとおりであることを確かめる。作業 17 の変更が入っていることを確かめる。
- 実装する設計 ID: `DS-OP-README-WITH-OPTIONAL-GIT-TOKEN`（作業 17 で直したもの）
- 完了条件: README.md を読むだけで、初回の起動と最初の管理者でのログインまで行え、Git の接続設定の登録のしかたと、初めて開いたときに最初の会話が開くことがわかる。
- 検証の手順: README.md を読む。

## 23. 実装の完了のチェック

- 内容: 実装の完了のチェッカーを実行する。
- 実装する設計 ID: なし
- 完了条件: `python3 scripts/isdd/implementation_completeness_checker.py .` の全項目が OK。
- 検証の手順: 上のコマンドを実行する。

## 24. すべての変更点を実装したかの確認

- 内容: 変更設計書の第 11 章の [追加] の設計 ID がすべて対応表にあり、[削除] で ID が変わった設計 ID（作業 18 の一覧の左側）が対応表に残っていないことを確かめる。基盤のコードで接続設定の `git_host` と `git_token` を直接読んでいる所が、接続設定の Git の値の読み取りの関数の中と、保存の処理と、データクラスだけであること、アクセストークンが URL、引数、ログに出ないこと、文書とコードとコミットに接続先と認証情報の値が無いことを確かめる。
- 実装する設計 ID: 変更設計書の第 11 章のすべて
- 完了条件: 漏れが 0 件。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。`git grep -n "git_host\|git_token" -- src` の行を読み、上の 3 か所のほかに無いことを見る。`docker compose logs applab` にトークンが出ていないことを見る。

## 変更フローで直した要件

無し（設計の途中で、変更要件定義書を直す必要は出なかった）。

## 実装と実装後レビューの記録

- 作業 1〜12、14〜18、20〜24 は実装済み。E2E の mock モードの全件は 2 回目で 37 本すべて通った（1 回目は `test_environment_creation_errors` が claudecodeui への利用者の登録の待ち時間切れで 1 本落ち、単独で 3 回通った。`.history/IDEAS.md` の既知の不安定な失敗）。real モードは依頼者が許可した 4 本（接続設定、`.env` の変数の欠け、トークンなしの `applab settings git`、初めて入ったときの会話）だけを実行して通った。real モードの全件は依頼者の判断で実行していない。そのため `bash scripts/isdd/check.sh --strict` は、NAS を使う real モード専用の 4 つの `DS-TS`（`DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`、`DS-TS-NAS-MOUNT-FROM-SCREEN-E2E`、`DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`、`DS-TS-PRODUCTION-SCREEN-E2E`）が「要再実行」（結果ファイルがコードより古い）で終了コード 1 になる。対応表チェックと依存チェックはエラー 0 件・警告 0 件。
- 作業 13（isdd のセットの直し）は、セットの文書の直しはコミット済み。`sets/isdd/publish.sh` によるセットのリポジトリへの push は、権限の判定で断られて未実施（依頼者に扱いを確かめている）。
- 作業 19（開発用の基盤の立ち上げ直し）は、実装後レビューのあとで行う（依頼者の承認済み）。DB の移し替えは、開発用の基盤の DB の写しで確かめた（ログ「DB の形を移し替えました: connection_settings, environments.first_conversation_id, environments.first_conversation_opened」、2 回目は何もしない）。
- 2026-12-01 に実装後レビューで、変更要件定義書と変更設計書を正本（`docs/requirements.md`、`docs/detail_design.md`）に反映し、`docs/active_change` を消した。`docs/operations.md` には、この変更で変わる運用の決め事が無いので直していない。
