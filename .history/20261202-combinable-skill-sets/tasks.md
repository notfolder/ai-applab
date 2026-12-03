# tasks.md: セットを組み合わせて入れられるようにし、最初の会話をやめ、claudecodeui から `.env` を開けるようにし、LiteLLM でも自動モードを使えるようにする

変更のディレクトリ: `.history/20261202-combinable-skill-sets/`
正本に重ねて読む文書: `change_requirements.md`（変更要件定義書）、`change_detail_design.md`（変更設計書）、`design_decisions.md`（設計の判断）
issue: GitHub #9（ブランチ `issue-9-combinable-skill-sets`）

上から順に実行する。E2E の時間を縮める作業（1〜5）を先に置き、そのあとの作業で E2E を流す時間が短くなるようにする。設計に無い設計要素が要るとわかったら、実装を止めて `docs/proposals.md` に書き、isdd-spec の設計の見直しを待つ。コードには要件 ID と設計 ID を書かない。作業の決まり（github、`commit.unit` は `task`）に従い、1 件を終えるごとに `#9` を入れてコミットし、`git push` する（`--no-verify` は使わない。ファイルは名前で指定して add する）。

共通のコマンド:

- 単体テストと結合テスト: `docker compose --profile test run --rm unit pytest tests`
- E2E（mock モード、1 本だけ）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`
- E2E（mock モード、全件。作業 5 のあと）: `python3 e2e/run_mock_parallel.py --projects 2`
- E2E（mock モード、全件。作業 5 より前）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml`
- 対応表と依存の規則の確認: `bash scripts/isdd/check.sh`

守ること（プロジェクトの `CLAUDE.md`）:

- claudecodeui には手を加えない。評価用コンテナ `claudecodeui-eval` には触らない（環境のイメージの確かめは、使い捨てのコンテナで行い、終わったら消す）。
- 接続先と認証情報（IP アドレス、ホスト名、共有名、キー、トークン、リポジトリの URL）を、文書、コード、会話、コミットに書かない。値は `.env` と `config/settings.yaml` にだけある。E2E の Git サーバーのアクセストークンは、テストのたびに作って消す Git サーバー用の固定の値にする（既存のとおり）。
- E2E のテストを直したら、落ちた 1 本（足したテストと直したテストも同じ）を単独で数回（3 回）実行して安定を確かめてから、全件を実行する。
- 次の 3 つは、どれも依頼者の承認が要る。承認を得てから行い、承認が無ければ行わずに、残っている作業として報告する。
  - E2E の real モードの実行（NAS の検証用フォルダに書き込む。実行の前に、書き込む内容と評価用コンテナに触れないことを依頼者に示す）。
  - 開発用の基盤（この Mac の `applab` のスタック）の作り直し（作成済みの環境、本番環境、基盤のデータベースを消す。変更設計書 9-1 の作り直しの手順）。この変更の基盤は旧い形の DB では起動しないので、承認の前に開発用の基盤で `docker compose up -d --build` を実行しない。
  - isdd のセットのリポジトリへの push（`sets/isdd/publish.sh`）。
- E2E のあとで `check.sh --strict` が全件「要再実行」になったら、`e2e/.pytest_cache/` を消してから測り直す。

## 0. isdd-setup の導入の確認

- 内容: `scripts/isdd/check.sh` があることを確かめる。この変更では対応表チェックの走査の範囲（変更設計書 7-3）と依存の規則（7-4）は変わらないので、`isdd-setup` を実行し直す必要は無い。`scripts/isdd/VERSION` がスキルの版と違うと出たときだけ、`isdd-setup` を、実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`、走査の範囲は既存設計 7-3 の 8 つで実行し直す。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/completeness.json` の実行形態（container）、認証（true）、外部連携（true）が詳細設計書と一致している。
- 検証の手順: `bash scripts/isdd/check.sh` を実行し、`scripts/isdd/completeness.json` を読む。

## 0-2. 進行中の変更の登録の確認

- 内容: `docs/active_change` の 1 行目が `.history/20261202-combinable-skill-sets/` で、`docs/active_issue` が `github #9` であることを確かめる。今のブランチが `issue-9-combinable-skill-sets` であることを確かめる。正本（`docs/requirements.md`、`docs/detail_design.md`）には、この段階では変更を反映しない（反映は実装後レビューで行う）。下の「変更フローで直した要件」の表記の直しが済んでいることを確かめる（済んでいないと、下の整合チェックが削除した 5 つの要件を未対応として報告する）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` の出力に「進行中の変更」の行があり、`rq_ds_link_checker.py .history/20261202-combinable-skill-sets/change_requirements.md .history/20261202-combinable-skill-sets/change_detail_design.md --base docs/requirements.md`（isdd-build に同梱）が合格する。登録が無いか、整合チェックが合格しなければ、実装を始めず isdd-spec に戻る。
- 検証の手順: 上の 2 つのコマンドと `git branch --show-current` を実行する。

## 1. 設定ファイルに 3 つの秒数を足し、監視、通知のメール、起動の確認で使う

- 内容: `src/applab/config.py` の Settings に `monitor_interval_seconds`、`notification_retry_wait_seconds`、`startup_wait_unit_seconds`（どれも既定 60、1〜60 の整数。範囲の外は読み込みの失敗）を足す（変更設計書 9-2）。`src/applab/main.py` の業務の処理の組み立てで、差し替えの指定（`monitor_interval`、`retry_wait`）が無ければ、設定の 2 つの値を監視の処理と通知の処理に渡す（変更設計書 4-2 の「監視と通知のメール」）。`src/applab/services/production.py` の起動の確認と操作の終わりで、待つ秒数を「起動を待つ時間（分）× `startup_wait_unit_seconds`」にする（変更設計書 4-2 の「起動の確認と操作の終わり」）。`config/settings.example.yaml` に 3 つの項目を、コメント「テストだけで変える。本番では変えない」付きで書く。
- 実装する設計 ID: `DS-SC-SETTINGS-FILE-WITH-INTERVALS`, `DS-CL-SETTINGS`, `DS-MD-CONFIG`, `DS-MD-MAIN`, `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS`, `DS-MD-PRODUCTION-SERVICE`
- 完了条件: 変更設計書 8-1 の「Settings」（3 つの秒数の部分）、「ProductionService」、「基盤の入口の組み立て」の行を、`tests/unit/test_config.py`、`tests/unit/test_production_service.py`、`tests/unit/test_main.py`（無ければ足す）で確かめて通る。既存の単体テストと結合テストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 2. E2E のテスト用のアプリを PostgreSQL のイメージの道具だけで作り直す

- 内容: `e2e/apps/production-app/` を、変更設計書 8-2 の「テスト用のアプリ」の段落のとおりに作り直す（Web の Dockerfile は `postgres:16-alpine` にシェルのスクリプトを写すだけ。`apk add` をしない。busybox の `nc -lk -e` で待ち受け、`psql` で DB を読み書きし、`GET /` と `GET /add?item=` に応答する。版の文字列はスクリプトの 1 行。待ち受けのプロセスはシェルの子にする）。`server.py` を消す。`e2e/conftest.py` と `e2e/test_*.py` のうち、テスト用のアプリの中身に頼る所（版の文字列の書き換え、起動しない版の作り方、監視のシナリオで Web のプロセスを止めるコマンド）を新しいアプリに合わせる。
- 実装する設計 ID: なし（テスト用のアプリ。変更設計書 8-2）
- 完了条件: 使い捨てのコンテナ（`docker:dind` などで入れ子の Docker を動かしたもの、または本番環境のイメージ）の中で `docker compose up -d --build` を実行し、Web が `GET /` に版の文字列を返し、`GET /add?item=x` のあとの `GET /` に `x` が出て、待ち受けのプロセスを止めると Web のコンテナが止まることを確かめて、コンテナを消す。続けて、リリースのシナリオのテスト関数（`e2e/test_production.py` のリリースのテスト）を mock モードで単独で 1 回実行して通る。本番環境の最初のリリースの取得と作成にかかった時間をテストの出力から読み、前回の約 140 秒と比べて報告する。
- 検証の手順: 上のとおり使い捨てのコンテナで確かめ、E2E（mock モード、1 本だけ）のコマンドを実行する。

## 3. E2E の始めと終わりの後片付けを並行にする

- 内容: `e2e/conftest.py` の後片付け（セッションの準備と片付けから呼ぶもの）で、環境と本番環境のコンテナの削除、ネットワークの切り離しと削除、NAS のマウントの保存領域の削除を、それぞれスレッドで同時に行う（同時に 8 つまで。種類の順は変えない）。変更設計書 8-4 の「全件の最後の後片付け」のとおり。
- 実装する設計 ID: なし（テストの道具。変更設計書 8-4）
- 完了条件: 環境を 3 つと本番環境を 1 つ作るテスト関数を 1 本（例: 本番環境の作成のテスト）mock モードで単独で実行し、終わりの後片付けにかかった時間を測って、前回の約 437 秒（全件のとき）との比べ方と一緒に報告する。テストが通り、終わったあとにスタックの名前で始まる環境と本番環境のコンテナ、ネットワーク、NAS のマウントの保存領域が残っていない。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドを実行し、`docker ps -a`、`docker network ls`、`docker volume ls` をスタックの名前で絞って見る。

## 4. 監視とメール、自動で前の版に戻す、本番の .env と上限のテストを短い待ち時間に合わせる

- 内容: `e2e/conftest.py` の基準の設定に、mock モードだけ `monitor_interval_seconds: 6`、`notification_retry_wait_seconds: 6`、`startup_wait_unit_seconds: 30` を書く（real モードでは書かない）。`e2e/test_monitoring_and_email.py` の手順の待ち時間を「要件の時間 × 設定の監視の間隔 ÷ 60」にし、本番環境の操作（再起動など）のあとの手順では、操作が終わる（状態が「動作中」か「起動しなかった」。上限 600 秒）のを待ってから数える。`e2e/test_production.py` の自動で前の版に戻すテストと本番の .env と上限のテストの「2 分待って」は、リリースと自動で前の版に戻す操作が終わるまで、600 秒を上限に待つ（変更設計書 8-2 の 3 つの [追加] のシナリオ。2026-12-02 に `docs/proposals.md` の 1 を依頼者が承認して直した）。
- 実装する設計 ID: `DS-TS-MONITORING-AND-EMAIL-WITH-MOCK-INTERVALS-E2E`, `DS-TS-AUTO-ROLLBACK-WITH-WAIT-UNIT-E2E`, `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-WITH-WAIT-UNIT-E2E`
- 完了条件: 直した 3 本のテスト関数を、それぞれ mock モードで単独で 3 回続けて実行して、3 回とも通る。監視とメールのテストの 1 回の時間を報告する（前回の決まった待ち 1200 秒が約 120 秒になる見込み）。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、3 本を 1 本ずつ 3 回実行する。

## 5. E2E を compose のプロジェクトに分けて同時に流す実行の道具を作る

- 内容: `e2e/run_mock_parallel.py` を、変更設計書 8-4 の「同時に流す実行の道具」の手順 1〜7 のとおりに作る（Python の標準ライブラリだけ）。`.gitignore` に `.e2e-runs/` と `.e2e-config-*/` を足す。
- 実装する設計 ID: なし（テストの道具。変更設計書 8-4）
- 完了条件: `--projects 0` と `--projects 5` で使い方を出して終了コード 2。前回の結果（`e2e/results/e2e.xml`）から作った組分けが、時間の合計が近い 2 つの組になることを、組分けの部分だけを動かして確かめる（例: 前回の実測では、本番環境のファイルを含む組と、監視とメールのファイルを含む組がそれぞれ約 58 分）。2 つのプロジェクトの env のファイルのポートとアドレスの範囲が重ならないことを確かめる。実際に 2 つのプロジェクトで同時に動くことは、作業 26 の全件で確かめる（この時点で全件を流すと、作業 6 からの直しの前の版を流すことになるため）。
- 検証の手順: 上の引数で実行する。組分けの部分を動かして出力を見る。`.e2e-runs/env.mock-2` を読む。

## 6. データクラスと DB の初期化を直す（環境の列を外し、環境に入れたセットを足し、旧い形の DB を断る）

- 内容: `src/applab/models.py` の Environment から `set_name`、`set_version`、`warning_first_conversation`、`first_conversation_id`、`first_conversation_opened` を外し、EnvironmentSkillSet（`environment_skill_sets`。変更設計書 3-1 の表）を足す（環境の削除で一緒に消える外部キー）。`src/applab/database.py` の移し替え（本番環境の参照、接続設定の制約、最初の会話の列）を消し、旧い形の DB の確かめ（`environments` があり `set_name` の列を持てば、変更設計書 6-1 の文言で例外にし、DB を書き換えない）にする（変更設計書 9-1 の初期化）。`create_session_factory` から新しい関数を呼ぶ。
- 実装する設計 ID: `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS`, `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE`, `DS-MD-MODELS`, `DS-MD-DATABASE`, `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP`, `DS-OP-DATABASE-INITIALIZATION-WITH-OLD-SCHEMA-CHECK`
- 完了条件: `tests/unit/test_models.py` と `tests/unit/test_database.py` で、変更設計書 8-1 の「DB の初期化」の行を確かめて通る。DB の形の移し替えのテストを消す。ほかのテストは、この時点では環境とセットの処理を直していないので落ちてよい（作業 9 と 10 のあとで通す）。
- 検証の手順: 単体テストと結合テストのコマンドで、`tests/unit/test_models.py` と `tests/unit/test_database.py` を実行する。

## 7. セットの定義にグループを足し、セットの選び方の検査を作る

- 内容: `src/applab/config.py` の SkillSetEntry に `group`（任意、1〜30 文字）を足す。`src/applab/services/skill_sets.py` の SkillSetService に、セットの選び方の検査（変更設計書 4-2 の「セットの選び方の検査」の 1〜5）と、セットの一覧のグループを足す。`config/settings.example.yaml` のセットの例に `group` を書く。
- 実装する設計 ID: `DS-SC-SKILL-SET-ENTRY-WITH-GROUP`, `DS-MD-CONFIG`, `DS-FN-VALIDATE-SKILL-SET-SELECTION`
- 完了条件: `tests/unit/test_config.py` と `tests/unit/test_skill_sets.py` で、変更設計書 8-1 の「Settings」（グループの部分）と「セットの選び方の検査」の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドで、2 つのファイルを実行する。

## 8. セットの取得、形と名前の重複の検査、スキルの置き方、新しい版の確認を作る

- 内容: `src/applab/services/skill_sets.py` に、セットのリポジトリの形の検査、スキルの名前の重複の検査、スキルの置き方（どれもモジュールの関数）と、SkillSetService の取得と検査と配置、環境ごとの新しい版の確認、セットの名前の並べ方を作る（変更設計書 4-2 の「セットの取得と配置」「セットのリポジトリの形の検査」「スキルの名前の重複の検査」「スキルの置き方」「セットの名前の並べ方」「セットの新しい版の確認」）。1 つのセットの `claude/` を置く旧い関数と、旧い新しい版の確認を消す。
- 実装する設計 ID: `DS-CL-SKILL-SET-SERVICE`, `DS-MD-SKILL-SET-SERVICE`, `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS`, `DS-FN-VALIDATE-SKILL-SET-REPOSITORY`, `DS-FN-FIND-DUPLICATE-SKILL-NAME`, `DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS`, `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT`, `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT`, `DS-SC-AGENT-SKILLS-HOME-LAYOUT`
- 完了条件: `tests/unit/test_skill_sets.py` で、変更設計書 8-1 の「セットのリポジトリの形の検査」「スキルの名前の重複の検査」「スキルの置き方」「SkillSetService の取得と検査と配置」「新しい版の確認」の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドで、`tests/unit/test_skill_sets.py` を実行する。

## 9. 環境の作成の受け付け、一覧、詳細、削除と、2 つの API を直す

- 内容: `src/applab/services/environments.py` の EnvironmentService の作成を、変更設計書 3-3 の環境の作成の受け付けと 3-2 のとおりにする（名前、リポジトリの URL、セットの選び方の検査の順。環境に入れたセットの行を `pending` で足す。選んだセットの名前の一覧を用意の実行に渡す）。一覧と詳細に、セットの名前の一覧（並べ方の関数）と、一覧だけに新しい版があるかの印を返す。詳細の警告から最初の会話を外す。削除の完了で環境に入れたセットの行も消す。`src/applab/api/environments.py` と `src/applab/api/internal.py` の環境の作成の本文を `set_names` にし、セットの一覧にグループを返す（変更設計書 4-1 の Web API とインターフェース仕様）。`src/applab/services/settings_command.py` の環境の作成の受け付けで `set_names` を渡す。
- 実装する設計 ID: `DS-CL-ENVIRONMENT-SERVICE`, `DS-MD-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS`, `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS`, `DS-MD-ENVIRONMENT-API`, `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS`, `DS-MD-COMMAND-INTERNAL-API`
- 完了条件: `tests/unit/test_environment_service.py` で、変更設計書 8-1 の「EnvironmentService」の行を確かめて通る。結合テストの `tests/integration/test_environment_api.py` と `tests/integration/test_command_internal_api.py` で、変更設計書 4-1 のインターフェース仕様の環境 API（作成、一覧と詳細、セットの一覧）と環境の中のコマンド専用の API（環境の作成）の [追加] の行のエラー仕様の全行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 10. 環境の用意の実行を直す（セットと共通のスキルの置き方、最初の会話をやめる、自動モードの判定の環境変数）

- 内容: `src/applab/services/provisioner.py` の EnvironmentProvisioner の用意の実行を、変更設計書 4-2 の「環境の用意の実行」の図と表のとおりにする（初回の作成で SkillSetService の取得と検査と配置を呼び、成功したら環境に入れたセットの版を書き、失敗したら文言を理由にしてエラーにする。共通のスキルをスキルの置き方で置く。権限の扱いの既定は既存のとおり。最初の会話の開始と識別子の記録を消す）。コンテナの指定に、AI の接続方式が「接続先を指定」のときだけ `CLAUDE_CODE_AUTO_MODE_SERVER=0` を足す。
- 実装する設計 ID: `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS`, `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT`
- 完了条件: `tests/unit/test_provisioner.py` で、変更設計書 8-1 の「EnvironmentProvisioner」の行を確かめて通る。最初の会話のテストを消す。既存の用意の実行のテスト（NAS、入れ子の Docker、画面の言語、clone、プロジェクトの登録）も通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 11. 環境の画面に入るページを、いつも claudecodeui の先頭へ移す形にする

- 内容: `src/applab/services/gate.py` の GateService の入るページの用意を、DB に書かず、画面のトークンと「入った」クッキーの名前だけを返す形にする（変更設計書 4-2 の「環境の画面に入る流れ」）。`src/applab/api/gate.py` の入るためのページの HTML を、いつも `/` へ移る形にする。Caddy の設定は変えない。
- 実装する設計 ID: `DS-CL-GATE-SERVICE`, `DS-MD-GATE-SERVICE`, `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP`, `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY`, `DS-MD-GATE-API`
- 完了条件: `tests/unit/test_gate_service.py` で、変更設計書 8-1 の「GateService」の行を確かめて通る。結合テストの `tests/integration/test_gate_api.py` で、入るためのページの移り先がいつも `/` で、ログインの失敗で 502 になることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 12. claudecodeui の連携ライブラリから使わなくなる 3 つの操作を消す

- 内容: `external/claudecodeui/src/claudecodeui_client.py` から、API キーの作成、会話の開始、会話の画面の場所を消す（変更設計書 4-1 の外部システム連携）。呼んでいる所が残っていないことを確かめる。
- 実装する設計 ID: `DS-CL-CLAUDECODEUI-CLIENT`, `DS-MD-CLAUDECODEUI-CLIENT`
- 完了条件: `tests/unit/test_claudecodeui_client.py` から 3 つの操作のテストを消し、残りのテストが通る。`git grep -n "create_api_key\|start_conversation\|conversation_page_path" -- src external environment` の結果が 0 行。
- 検証の手順: 単体テストと結合テストのコマンドと、上の `git grep` を実行する。

## 13. `applab` コマンドを直す

- 内容: `environment/tools/applab.py` の `env create` を、`--set` を繰り返せて `set_names` の配列で送る形にし、`env list` と `env show` のセットの名前を基盤が返した一覧の「, 」の並び（空なら `-`）にし、`set list` にグループの列を足す（変更設計書 4-1 のコマンドの 4 行と引数の決まり）。使い方の文も直す。標準ライブラリだけで書く。
- 実装する設計 ID: `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS`, `DS-MD-APPLAB-TOOL`
- 完了条件: `tests/unit/test_applab_tool.py` で、変更設計書 8-1 の「`applab`」の行を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 14. 環境の一覧画面と作成画面を直す

- 内容: `frontend/src/views/EnvironmentCreateView.vue` のセットの選択を、変更設計書 4-1 の環境の作成画面の [追加] の行と「画面の決まり」とモックアップのとおり、セットごとのチェック欄、グループの表示、セットの選び方の誤りの表示にする（`data-testid` を付ける）。`frontend/src/views/EnvironmentListView.vue` のセットの列を、セットの名前の一覧の「, 」の並び（空なら「-」）にする。`frontend/src/api.ts` の型と環境の作成の本文を直す（変更設計書 7-2 の注記）。環境の詳細画面は変えない。
- 実装する設計 ID: `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES`, `DS-MD-ENVIRONMENT-CREATE-VIEW`, `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS`, `DS-MD-ENVIRONMENT-LIST-VIEW`, `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING`
- 完了条件: `docker compose build applab`（画面のビルドを含む）が通る。画面の動きは作業 18 と 19 の E2E で確かめる。
- 検証の手順: `docker compose build applab` を実行する。

## 15. 共通のスキルを直す

- 内容: `environment/common-skills/` の 6 つの文書から「選択肢を並べて選ばせる機能は使わず、文章で質問する」（と同じ趣旨の文）を消し、`platform-settings` に `.env` のリンクの出し方（3 つの場面、リンクの形、`.env` が無いときに空の `.env` を作り `.gitignore` を確かめること、秘密ごとの登録先の画面）と、`applab env create` の `--set` の繰り返しと `applab set list` のグループの案内を足す（変更設計書 9-1 の共通のスキルの中身の表）。どの文書も `SKILL.md` の先頭の `name` と `description` を保ち、`~/.claude/` の場所を前提にした書き方をしない。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-DOTENV-LINK-GUIDE`
- 完了条件: `git grep -n "選択肢" -- environment/common-skills` の結果が 0 行。`platform-settings` に表の (1)〜(3) とコマンドの案内がある。既存の E2E の共通のスキルのテスト（基盤の設定、作業フォルダ、本番環境の運用）が確かめる見出しと文は残っている。
- 検証の手順: 上の `git grep` を実行し、6 つの文書を読む。

## 16. E2E の Git サーバーにテスト用のセットを作り、模擬の Git サーバーを消し、模擬の AI サーバーにリンクの返事を足す

- 内容: `e2e/conftest.py` のセッションの準備で、変更設計書 8-4 のテスト用のセットの表のとおりに、E2E の Git サーバーにリポジトリを作り、基準の設定のセットをその順で並べる（両方のモード）。新しい版を足す部品を、E2E の Git サーバーの `t2` のリポジトリに push する形にする。`e2e/env.mock` と `e2e/env.real` の `E2E_SET_TOKEN` を E2E の Git サーバーのテスト用のアクセストークンにする。`compose.yaml` からサービス `mock-git` と `e2e` の `mock-git` を待つ指定を消し、`external/skill-set-repository/mock/` と `e2e/` からのシンボリックリンクを消す（変更設計書 9-1 の docker-compose の定義）。`external/claudecodeui/mock/mock_ai_server.py` に、最後の利用者の発言に `/workspace/<名前>/.env` があればリンクの返事を返す決まりを足す（変更設計書 8-4 のモックの方式）。
- 実装する設計 ID: `DS-TS-E2E-SKILL-SET-REPOSITORIES`, `DS-OP-COMPOSE-STACK-WITHOUT-MOCK-GIT`, `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK`
- 完了条件: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock config` に `mock-git` が無い。mock モードのスタックを起動し、テストの準備の部品を動かしたあと、基盤のコンテナの中から `git ls-remote http://app-git:8000/git/public-set-s1.git` が成功し、`set-private` はトークンのヘッダーが無いと 401 になる。模擬の AI サーバーに、パスを含む会話の要求を送るとリンクの返事が、含まない要求には決まった返事が返る（逐次の形式とまとめての形式の両方）。確かめたら止める。
- 検証の手順: 上のとおり確かめる。

## 17. isdd のセットを作り直す（要件外の作業）

- 内容: 変更要件定義書 1-2 の「isdd のセットの直し」のとおり、`sets/isdd/publish.sh` を、セットのリポジトリの直下に `skills/<スキル名>/`（isdd のスキル）と `README.md` だけを置く形に直す（`claude/skills/` を `skills/` にし、`claude/CLAUDE.md` と `first-prompt.md` を写さない）。`sets/isdd/claude/CLAUDE.md` と `sets/isdd/first-prompt.md` を消す。`sets/isdd/README.md` を新しい形に合わせる。`config/settings.yaml`（開発用の基盤の設定。Git の管理外）の isdd のセットにグループ `AI開発フロー` を足す（URL は書き換えない。会話、文書、コミットに書かない）。直したら、承認を得てから `sets/isdd/publish.sh` でセットを作り直す（push 先は `config/settings.yaml` の isdd のセットの URL で、コマンドには `config/settings.yaml` から読んだ値を変数で渡す）。基盤の設計の対象外なので、設計 ID は無い。
- 実装する設計 ID: なし（要件外）
- 完了条件: `sets/isdd/` に `publish.sh` と `README.md` だけがあり、`publish.sh` が作るセットの直下が `skills/` と `README.md` だけになる（push しない試しの実行で、一時フォルダに組み立てた中身を見る）。承認を得たら `publish.sh` が成功し、セットのリポジトリの最新のコミットの直下が `skills/` と `README.md` だけになっている。承認が無ければ push せずに残っている作業として報告する。
- 検証の手順: `publish.sh` の組み立ての部分を一時フォルダで動かして中身を見る。承認のあとは `publish.sh` の出力と、セットのリポジトリの `git ls-tree --name-only HEAD` を見る。

## 18. セットのテスト用の手順を直し、最初の会話のテストを消す（既存の E2E の直し）

- 内容: `e2e/test_environments.py` のセットを選んだ環境の作成、連絡と新しい版、環境の作成のエラーのテスト関数を、変更設計書 8-2 の [追加] の 3 つのシナリオのとおりに直す。最初の会話を開くテスト関数を消す。ほかのテストで `with-prompt` と `no-prompt` を使っている所を `s1` と `s2` に読み替え、最初の会話を確かめていた所を消す（変更設計書 8-2 の「既存のシナリオの読み替え」）。
- 実装する設計 ID: `DS-TS-ENVIRONMENT-CREATION-WITH-COMBINED-SETS-E2E`, `DS-TS-ANNOUNCEMENTS-AND-COMBINED-SET-UPDATE-E2E`, `DS-TS-ENVIRONMENT-CREATION-ERRORS-WITH-SET-NAME-E2E`
- 完了条件: 直した 3 本のテスト関数を、それぞれ mock モードで単独で 3 回続けて実行して、3 回とも通る。読み替えたテスト関数（セットを使うもの、環境の画面に入るもの）を、1 本ずつ mock モードで単独で 1 回実行して通る（直したものは 3 回続けて通る）。`git grep -n "with-prompt\|no-prompt\|first_conversation\|mock-git" -- e2e` の結果が 0 行。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、上のテスト関数を実行する。

## 19. E2E のシナリオを 3 本足す

- 内容: 変更設計書 8-2 の [追加] のシナリオのうち、セットの組み合わせの規則（`e2e/test_environments.py`）、`.env` のリンク（`e2e/test_settings_command.py`）、接続先を指定した環境の自動モード（`e2e/test_users_and_settings.py`）のテスト関数を書く（変更設計書 8-2 のテスト関数の置き場所）。mock モードの代え方（模擬の AI が操作できない手順）は変更設計書 8-2 のとおり。
- 実装する設計 ID: `DS-TS-SKILL-SET-COMBINATION-RULES-E2E`, `DS-TS-DOTENV-LINK-GUIDE-E2E`, `DS-TS-AUTO-MODE-WITH-ENDPOINT-E2E`
- 完了条件: 足した 3 本のテスト関数を、それぞれ mock モードで単独で 3 回続けて実行して、3 回とも通る。real モードは、作業 26 の決まりのとおり、承認を得たときだけ実行する。
- 検証の手順: E2E（mock モード、1 本だけ）のコマンドで、3 本を 1 本ずつ 3 回実行する。

## 20. セットの作り方の手順書を直す（要件外の作業）

- 内容: 変更要件定義書 1-2 の「セットの作り方の手順書の直し」のとおり、プロジェクトのスキル `.claude/skills/create-skill-set/SKILL.md` を、新しいセットの形（リポジトリの直下は `skills/<スキル名>/` と `README.md` だけ、グループ、最初の指示文なし、共通のスキルや同じ環境に入れるセットと同じ名前のスキルはエラー、選択肢の質問の制約なし）に直す。取り込めるかの確かめ方を、基盤と同じ形の検査（変更設計書 4-2 の「セットのリポジトリの形の検査」）で確かめ、作成画面でセットを選んで環境を作り、`~/.agents/skills/` と `~/.claude/skills/` に置かれたスキルを人が確かめる手順にする。
- 実装する設計 ID: なし（要件外）
- 完了条件: `.claude/skills/create-skill-set/SKILL.md` に `claude/`、`first-prompt.md`、`CLAUDE.md` を置く案内と、選択肢を使わない指示が残っていない。新しいセットの形とグループの書き方がある。
- 検証の手順: `git grep -n "first-prompt\|claude/\|選択肢" -- .claude/skills/create-skill-set` を実行し、文書を読む。

## 21. README を直す

- 内容: `README.md` を、変更設計書 9-1 の README の [追加] の行の (1)〜(9) のとおりに直す（セットの説明、「開く」、`.env` の開き方、自動モードの判定と利用料、設定の変更の表、テストの実行方法、障害対応の表、セットを組み合わせる変更のための作り直しの手順、AI でセットを作る手順）。障害対応の表は、変更設計書 第 10 章の [追加] の行と同じ中身にする。接続先と認証情報の値は書かない。
- 実装する設計 ID: `DS-OP-README-WITH-COMBINED-SETS`, `DS-OP-RESET-FOR-COMBINABLE-SKILL-SETS`, `DS-OP-FAILURE-RESPONSE-WITH-REPOSITORY`
- 完了条件: README.md を読むだけで、セットの形と組み合わせ方、`.env` を claudecodeui で開く方法、mock モードの全件の流し方、作り直しの手順（承認を得てから行うこと）がわかる。`first-prompt`、`最初の会話`、`E2E_SET_REPOSITORY_URL` の説明が残っていない。
- 検証の手順: README.md を読む。`git grep -n "first-prompt\|最初の会話\|E2E_SET_REPOSITORY_URL" -- README.md` が 0 行。

## 22. 対応表（docs/trace_map.md）の更新

- 内容: 実装したファイル、クラス、設計 ID を付けた関数を `docs/trace_map.md` に登録する（書式は対応表のルール）。中身の変わる設計要素の行は、新しい設計 ID に書き換え、消した設計要素の行を消す。
  - 書き換え: `DS-SC-ENVIRONMENTS-TABLE-WITH-FIRST-CONVERSATION` → `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS`、`DS-SC-SKILL-SET-ENTRY` → `DS-SC-SKILL-SET-ENTRY-WITH-GROUP`、`DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT` → `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT`、`DS-SC-SETTINGS-FILE-WITH-PRODUCTION` → `DS-SC-SETTINGS-FILE-WITH-INTERVALS`、`DS-FN-CREATE-ENVIRONMENT-WITH-REPOSITORY` → `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS`、`DS-FN-RUN-PROVISIONING-WITH-FIRST-CONVERSATION-RECORD` → `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS`、`DS-FN-BUILD-CONTAINER-SPEC-WITH-APP-FOLDER` → `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT`、`DS-FN-APPLY-SKILL-SET-TO-HOME` → `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS`、`DS-FN-CHECK-SET-UPDATE` → `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT`、`DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE` → `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP`、`DS-FN-MIGRATE-SCHEMA-ON-STARTUP` → `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP`、`DS-FN-FINISH-WITH-STARTUP-CHECK` → `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS`、`DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-PRODUCTION` → `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS`、`DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-REPOSITORY` → `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES`、`DS-IF-SETTINGS-COMMAND-WITH-OPTIONAL-GIT-TOKEN` → `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS`、`DS-IF-ENVIRONMENT-API-WITH-REPOSITORY` → `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS`、`DS-IF-GATE-API-WITH-FIRST-CONVERSATION` → `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY`、`DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-REPOSITORY` → `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS`、`DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E` → `DS-TS-ENVIRONMENT-CREATION-WITH-COMBINED-SETS-E2E`、`DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E` → `DS-TS-ANNOUNCEMENTS-AND-COMBINED-SET-UPDATE-E2E`、`DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E` → `DS-TS-ENVIRONMENT-CREATION-ERRORS-WITH-SET-NAME-E2E`、`DS-TS-MONITORING-AND-EMAIL-E2E` → `DS-TS-MONITORING-AND-EMAIL-WITH-MOCK-INTERVALS-E2E`、`DS-TS-AUTO-ROLLBACK-E2E` → `DS-TS-AUTO-ROLLBACK-WITH-WAIT-UNIT-E2E`、`DS-TS-PRODUCTION-DOTENV-AND-LIMITS-E2E` → `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-WITH-WAIT-UNIT-E2E`、`DS-TS-MOCK-AI-SERVER` → `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK`、`DS-TS-MOCK-GIT-SERVER` → `DS-TS-E2E-SKILL-SET-REPOSITORIES`（連絡と新しい版のテスト関数とセットの組み合わせの規則のテスト関数に結ぶ）
  - 消す: `DS-FN-START-FIRST-CONVERSATION-IN-APP-FOLDER`、`DS-IF-CCUI-CREATE-API-KEY`、`DS-IF-CCUI-START-CONVERSATION`、`DS-IF-CCUI-CONVERSATION-PAGE-PATH`、`DS-TS-OPEN-FIRST-CONVERSATION-E2E`
  - 足す: `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE`、`DS-SC-AGENT-SKILLS-HOME-LAYOUT`、`DS-FN-VALIDATE-SKILL-SET-REPOSITORY`、`DS-FN-FIND-DUPLICATE-SKILL-NAME`、`DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS`、`DS-FN-VALIDATE-SKILL-SET-SELECTION`、`DS-TS-SKILL-SET-COMBINATION-RULES-E2E`、`DS-TS-DOTENV-LINK-GUIDE-E2E`、`DS-TS-AUTO-MODE-WITH-ENDPOINT-E2E`
  
  運用の設計 ID（`DS-OP-*`）の行が対応表にあれば、同じく新しい設計 ID に書き換える。モジュールの行（`DS-MD-DATABASE` など）の備考は、変更設計書 7-2 の [追加] の行の役割に合わせる。
- 実装する設計 ID: 変更設計書の第 11 章の [追加] の設計 ID のすべて
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通る（受け入れ判定は作業 26 の E2E のあとに通る）。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。

## 23. 起動の確認（開発用の基盤の作り直しは承認を得てから）

- 内容: `compose.yaml` で、基盤、Caddy、SMB サーバーが起動し、環境のイメージと本番環境のイメージが作れることを確かめる（詳細設計書 第 9 章）。まず、E2E のスタック（空の DB から始まる）で起動を確かめる。続けて、開発用の基盤の DB の写しを一時フォルダに取り、新しい基盤のイメージでその写しを読ませると、旧い形の DB の文言で起動が止まり、写しが書き換わっていないことを確かめる。開発用の基盤そのものは、変更設計書 9-1 の「セットを組み合わせる変更のための作り直し」の (0) のとおり、消すもの（環境と本番環境の一覧、5 つの保存領域の名前と大きさ、基盤のデータの中の DB）を依頼者に示して承認を得てから作り直す。承認が無ければ、開発用の基盤には触らず（`docker compose up -d --build` を実行しない）、残っている作業として報告する。作り直したら、isdd のセット（作業 17 で push したもの）と s1 相当のセットを選んで環境を 1 つ作り、`~/.agents/skills/` と `~/.claude/skills/` を見る。
- 実装する設計 ID: なし
- 完了条件: E2E のスタックで `caddy`、`applab`、`samba` が動き、基盤のログにエラーが無い。旧い形の DB の写しで起動が止まる（ログに変更設計書 6-1 の文言）。承認を得た場合は、開発用の基盤で `docker compose up -d --build` がエラーなく終わり、環境の一覧が空から始まり、新しく作った環境の一覧にセットの名前が並ぶ（変更設計書 8-5 の確認方法。結果を 8-5 の確認結果に書く材料として報告する）。
- 検証の手順: E2E のスタックの `docker compose -p applab-e2e --env-file e2e/env.mock ps` と `logs applab` を見る。DB の写しの確かめは、基盤のイメージから使い捨てのコンテナを作って行い、終わったら消す。承認のあとは開発用の基盤で `docker compose ps` と `docker compose logs applab` を見る。

## 24. 単体テスト・結合テストの全件通過

- 内容: 単体テストと結合テストを全件実行する。
- 実装する設計 ID: なし
- 完了条件: FAIL が 0 件。失敗したら直して再実行を繰り返す。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 25. README.md の記載

- 内容: README.md の「起動方法」と「初期ユーザー」が今の手順のとおりであることを確かめる。作業 21 の変更が入っていることを確かめる。
- 実装する設計 ID: `DS-OP-README-WITH-COMBINED-SETS`（作業 21 で直したもの）
- 完了条件: README.md を読むだけで、初回の起動と最初の管理者でのログインまで行え、セットの選び方と、環境を開くといつも claudecodeui の先頭が開くことがわかる。
- 検証の手順: README.md を読む。

## 26. E2E テストの全件通過（mock モードは実行の道具で流す。real モードは承認を得てから）

- 内容: 作業 29、30、31 を終えてから行う（2026-12-02 に足した作業。それより前の全件の結果は、作業 29 と 31 でコードが変わるので使えない）。real モードの AI は、`.env` の `E2E_AI_MODEL` の qwen3:4b（2026-12-02 依頼者の承認で llama3.2:3b から変えた。llama3.2:3b は道具を呼ばないため）。E2E を mock モードで全件、作業 5 の実行の道具の既定（1 つのプロジェクト）で流す。各 `DS-TS-*` を、対応表の `DS-TS` の行でテスト関数（`e2e/...::関数名`）に結ぶ。落ちたテストは、直したあと、その 1 本を単独で 3 回続けて実行して安定を確かめてから全件を実行し直す。全件は 95〜100 分ほどかかる見込み（2026-12-02 の実測。1 つのプロジェクトで 39 本 95.7 分）。開始のときに終了の見込みの時刻を報告し、30 分を超えない間隔で進み具合を確かめる（`.e2e-runs/output-<k>.log` の末尾を見る）。`check.sh --strict` が全件「要再実行」になったら `e2e/.pytest_cache/` を消してから測り直す。
  続けて、この変更が影響する real モードのテスト（セットを選んだ環境の作成、連絡と新しい版、環境の作成のエラー、セットの組み合わせの規則、`.env` のリンク、接続先を指定した環境の自動モード、監視とメール、自動で前の版に戻す、本番の .env と上限）と、real モードでしか流れず `check.sh --strict` が要再実行と出すテスト（設定のコマンドで NAS をつなぐ、画面から NAS をつなぐ、環境を作り直したあとの入れ子の Docker、本番環境の画面の 2 本。2026-12-02 依頼者の承認）を、実行の前に、NAS の検証用フォルダに書き込む内容と、評価用コンテナに触れないことを依頼者に示して承認を得たときだけ、real モードで実行する。承認が無ければ実行せず、real モードの受け入れ判定が「未実行」で残ることを報告する。
- 実装する設計 ID: 変更設計書 8-2 の `DS-TS-*` と、既存設計 8-2 の `DS-TS-*`
- 完了条件: mock モードの E2E で FAIL が 0 件。結果が `e2e/results/e2e-mock-1.xml` に出ている。実行の道具の終了コードが 0。全件の時間を、変更の前の 116.7 分と比べて報告する。承認を得た real モードのテストも FAIL が 0 件で、`check.sh --strict` の DS-TS に要再実行と不合格が無い。
- 検証の手順: `python3 e2e/run_mock_parallel.py` を実行する。承認を得たら、real モードのコマンド（既存設計 8-4）に `-k` で上のテスト関数を指定して実行する。

## 27. 実装の完了のチェック

- 内容: 実装の完了のチェッカーを実行する。
- 実装する設計 ID: なし
- 完了条件: `python3 scripts/isdd/implementation_completeness_checker.py .` の全項目が OK。
- 検証の手順: 上のコマンドを実行する。

## 28. すべての変更点を実装したかの確認

- 内容: 変更設計書の第 11 章の [追加] の設計 ID がすべて対応表にあり、[削除] で ID が変わった設計 ID と消した設計 ID（作業 22 の一覧の左側と「消す」）が対応表に残っていないことを確かめる。基盤のコードに最初の会話の記録と、環境のテーブルのセットの列を読む所が残っていないこと、セットのスキルを `~/.claude/` に直接置く所が残っていないこと、文書とコードとコミットに接続先と認証情報の値が無いことを確かめる。
- 実装する設計 ID: 変更設計書の第 11 章のすべて
- 完了条件: 漏れが 0 件。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。`git grep -n "first_conversation\|set_version\|first-prompt\|first_prompt" -- src environment external frontend` の行が 0 行（環境に入れたセットのデータクラスの `set_version` を除く）であることを見る。

## 29. claudecodeui への利用者の登録の待ち時間とやり直し（2026-12-02 に足した作業）

- 内容: claudecodeui の連携ライブラリで、利用者の登録とログインの 1 回の通信の制限時間を 60 秒にする（ほかの操作は 10 秒のまま）。環境の用意の実行で、登録かログインか初回の案内の完了が失敗したら、5 秒待って認証の状態の取得から 1 回だけやり直し、2 回目も失敗したら既存のエラーにする（変更設計書 4-1 の `DS-IF-CCUI-REGISTER-USER` と `DS-IF-CCUI-LOGIN` の [追加] の行、4-2 の「claudecodeui の利用者の登録」の [追加] の行）。単体テストを足す: 登録とログインに 60 秒、ほかの操作に 10 秒の制限時間が渡ること。1 回目の登録が時間切れで、やり直しの認証の状態が「登録は要らない」のときにログインして作成が続くこと。1 回目の登録が失敗し、やり直しの登録が成功すると作成が続くこと。2 回とも失敗すると既存のエラーの理由になること。待つ 5 秒はテストで差し替えられるようにする。
- 実装する設計 ID: `DS-IF-CCUI-REGISTER-USER`、`DS-IF-CCUI-LOGIN`、`DS-CL-CLAUDECODEUI-CLIENT`、`DS-CL-ENVIRONMENT-PROVISIONER`
- 完了条件: 単体テストと結合テストが全件合格。`bash scripts/isdd/check.sh` がエラー 0 件。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 30. mock モードの E2E の実行の道具の既定を 1 つのプロジェクトにする（2026-12-02 に足した作業）

- 内容: `e2e/run_mock_parallel.py` の `--projects` の既定を 1 にし、ファイルの先頭の使い方の例を `python3 e2e/run_mock_parallel.py` にする。README.md のテストの実行方法を変更設計書の `DS-OP-README-WITH-COMBINED-SETS` の (6) に合わせる。プロジェクトの決まり（`CLAUDE.md`）の E2E の全件の時間の行を、2026-12-02 の実測（mock モード 39 本 95.7 分）に直す。
- 実装する設計 ID: `DS-OP-README-WITH-COMBINED-SETS`（実行の道具は対応表の対象外）
- 完了条件: 引数なしで実行すると 1 つのプロジェクトで流れる。README.md に `--projects 2` が残っていない。
- 検証の手順: `python3 e2e/run_mock_parallel.py --projects 5` が使い方を出して終了コード 2 で終わる。`grep -n "projects 2" README.md e2e/run_mock_parallel.py` が 0 行。

## 31. 接続先を指定した環境に、既定のモデルを差し替える環境変数を渡す（2026-12-02 に足した作業）

- 内容: 環境のコンテナの指定の組み立てで、AI の接続方式が「接続先を指定」でモデル名が登録されているとき、`ANTHROPIC_MODEL` に加えて `ANTHROPIC_DEFAULT_OPUS_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL`、`ANTHROPIC_DEFAULT_HAIKU_MODEL` に同じモデル名を渡す（変更設計書 4-2 の「コンテナの指定」の [追加] の行、`DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT`、9-2）。モデル名が無いときと「月額契約にログイン」のときは渡さない。単体テストを足す（3 つが渡ること、モデル名が無いときと月額契約のときに渡らないこと）。README の (4) の説明に、登録したモデルが claudecodeui の会話でも使われることを 1 文足す。
- 実装する設計 ID: `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT`、`DS-CL-ENVIRONMENT-PROVISIONER`
- 完了条件: 単体テストと結合テストが全件合格。`bash scripts/isdd/check.sh` がエラー 0 件。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 32. 共通のスキル platform-settings の説明に `.env` を扱うときを足す（2026-12-03 に足した作業）

- 内容: `environment/common-skills/platform-settings/SKILL.md` の先頭の `description` に、持ち主が `.env` を見たい・直したいと言ったときと、秘密（トークン、パスワード、キー）を扱うときにも使うことを足す（変更設計書 9-1 の共通のスキルの中身の表の `platform-settings` の行）。200 文字の上限があればそれを守る。本文は変えない。続けて、E2E の `test_dotenv_link_guide` を `mock` モードで 1 回、`real` モードで 1 回流す（`real` モードは依頼者の承認済みの範囲。流す前と後に NAS の検証用フォルダの一覧を取る）。`real` モードで落ちたら、AI の返事と会話の記録を集めて報告する。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-DOTENV-LINK-GUIDE`
- 完了条件: 単体テストと結合テストが全件合格。`bash scripts/isdd/check.sh` がエラー 0 件。`test_dotenv_link_guide` が `mock` モードで合格。`real` モードの結果（合格、または落ちた理由）が分かっている。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` と、上の 2 回の E2E を実行する。

## 変更フローで直した要件

要件の中身は直していない。次の表記の直しが要る（2026-12-02 の設計で、整合チェックが削除した 5 つの要件を未対応と報告したため。依頼者の承認を得て直したら、直した日と確認の扱いをこの節に書く）。

- 変更要件定義書の表の区分の `\[削除\]` と `\[追加\]`（Markdown の書式を整える道具が角かっこの前に `\` を足したもの。表示は `[削除]` と同じ）を、`[削除]` と `[追加]` にする（`\[削除\]` が 47 か所、`\[追加\]` が 64 か所）。整合チェックと対応表チェックは `[削除]` の文字で削除した行を見分けるので、今のままでは削除した要件の行を有効な行として読む。
- 「変更後の業務課題と要件の対応表」の「外す要件」の列の 2 つのセル（`RQ-BK-SELF-SERVICE-AI-ENVIRONMENT` と `RQ-BK-IT-HANDOVER-READINESS` の行）の先頭に `[削除] ` を足す（外す要件の行として読ませるため）。
