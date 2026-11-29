# tasks.md: AI に基盤の設定を頼めるようにする

変更のディレクトリ: `.history/20261129-platform-settings-command/`
正本に重ねて読む文書: `change_requirements.md`（変更要件定義書）、`change_detail_design.md`（変更設計書）、`design_decisions.md`（設計の判断）

上から順に実行する。設計に無い設計要素が要るとわかったら、実装を止めて `docs/proposals.md` に書き、isdd-spec の設計の見直しを待つ。コードには要件 ID と設計 ID を書かない。

共通のコマンド:

- 単体テストと結合テスト: `docker compose --profile test run --rm unit pytest tests`
- E2E（mock モード、全件）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml`
- E2E（mock モード、1 本だけ）: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" -k <テスト関数の名前>`
- 対応表と依存の規則の確認: `bash scripts/isdd/check.sh`

守ること（プロジェクトの `CLAUDE.md`）:

- claudecodeui には手を加えない。評価用コンテナ `claudecodeui-eval` には触らない。
- 接続先と認証情報（IP アドレス、ホスト名、共有名、キー）を、文書、コード、会話、コミットに書かない。値は `.env` にだけ書く。
- E2E の real モードは NAS の検証用フォルダに書き込むので、実行の前に内容を示して承認を得る。

## 0. isdd-setup の導入の確認

- 内容: `scripts/isdd/check.sh` があることを確かめる。無ければ `isdd-setup` を実行する（実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`、依存の規則は既存設計 7-4 のまま）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/completeness.json` の実行形態（container）、認証（true）、外部連携（true）が詳細設計書と一致している。
- 検証の手順: `bash scripts/isdd/check.sh` を実行し、`scripts/isdd/completeness.json` を読む。

## 0-2. 進行中の変更の登録の確認

- 内容: `docs/active_change` の 1 行目が `.history/20261129-platform-settings-command/` であることを確かめる。正本（`docs/requirements.md`、`docs/detail_design.md`）には、この段階では変更を反映しない（反映は実装後レビューで行う）。
- 実装する設計 ID: なし
- 完了条件: `bash scripts/isdd/check.sh` の出力に「進行中の変更」の行があり、`rq_ds_link_checker.py .history/20261129-platform-settings-command/change_requirements.md .history/20261129-platform-settings-command/change_detail_design.md --base docs/requirements.md`（isdd-build に同梱）が合格する。登録が無ければ実装を始めず isdd-spec に戻る。
- 検証の手順: 上の 2 つのコマンドを実行する。

## 1. claudecodeui の連携ライブラリに、利用者の設定の取得と書き換えを足す

- 内容: `external/claudecodeui/src/claudecodeui_client.py` の ClaudecodeuiClient に、`GET /api/user/preferences`（応答の `preferences` を返す）と `PATCH /api/user/preferences`（書き換える項目だけを送り、応答の `success` が真でなければ失敗）を、画面のトークンを付けて呼ぶメソッドを足す（変更設計書 4-1 の外部システム連携）。業務ロジックは入れない。
- 実装する設計 ID: `DS-IF-CCUI-GET-USER-PREFERENCES`, `DS-IF-CCUI-UPDATE-USER-PREFERENCES`, `DS-MD-CLAUDECODEUI-CLIENT`, `DS-CL-CLAUDECODEUI-CLIENT`
- 完了条件: 2 つのメソッドがあり、`tests/unit/test_claudecodeui_client.py` に、成功、HTTP のエラー、`success` が偽の応答、つながらないときのテストがあり、通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 2. 環境の画面の言語の決め方のモジュールを作る

- 内容: `src/applab/services/ui_language.py` を作り、claudecodeui が持つ 15 の言語の一覧と、`Accept-Language` の値から言語を決める関数を置く（変更設計書 4-2 の「環境の画面の言語の決め方」の画面から作るとき）。
- 実装する設計 ID: `DS-MD-UI-LANGUAGE`, `DS-FN-CHOOSE-UI-LANGUAGE`
- 完了条件: 単体テスト（`tests/unit/test_ui_language.py`）で、`ja-JP` は `ja`、`en-US` は `en`、`zh-TW` と `zh-HK` と `zh-Hant` は `zh-TW`、`zh` と `zh-CN` は `zh-CN`、`pt` と `pt-PT` は `pt-BR`、`th` だけは `en`、書かれた順の先頭で合うもの（`th, ja;q=0.8` は `ja`）、`q=0` を飛ばす、`*` を飛ばす、ヘッダーなしは `en`、を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 3. セットを利用者の設定フォルダにだけ置く

- 内容: `src/applab/services/skill_sets.py` のセットの取得と配置を、利用者のホームのフォルダだけを受け取り、`claude/` の中身を `~/.claude/` に複製し、`first-prompt.md` を読む形にする。`workspace/` は読まず、作業フォルダは受け取らない（変更設計書 3-1 と 4-2）。模擬の Git サーバーのテスト用のセットは `workspace/` を持ったままにする。
- 実装する設計 ID: `DS-FN-APPLY-SKILL-SET-TO-HOME`, `DS-SC-SKILL-SET-REPOSITORY-HOME-LAYOUT`, `DS-MD-SKILL-SET-SERVICE`, `DS-CL-SKILL-SET-SERVICE`
- 完了条件: `tests/unit/test_skill_set_service.py` で、`workspace/` があるセットでも作業フォルダに何も置かれないことと、`claude/` と最初の指示文が今までどおり扱われることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 4. 環境の用意の処理で、画面の言語を書き込み、読み取れるようにする

- 内容: `src/applab/services/provisioner.py` で次を行う（変更設計書 4-2）。
  - 環境の用意の実行が、画面の言語を受け取る。初回の作成では、claudecodeui に利用者を登録し初回の案内を完了したあと、最初の会話の前に言語を書き込む。失敗したら動作ログに出すだけで、警告は立てずに続ける。再開と作り直しでは書き込まない。
  - セットの配置は作業 3 の形で呼ぶ（作業フォルダを渡さない）。
  - 環境の画面の言語の読み取りを足す。記録してあるパスワードで環境の claudecodeui にログインし、利用者の設定の言語を読む。15 の言語に無い、設定が無い、失敗したときは `en` を返す。
- 実装する設計 ID: `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE`, `DS-FN-WRITE-UI-LANGUAGE`, `DS-FN-READ-UI-LANGUAGE`, `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-CL-ENVIRONMENT-PROVISIONER`
- 完了条件: `tests/unit/test_provisioner.py` で、初回の作成で言語が書き込まれること、書き込みに失敗しても稼働中になり警告が立たないこと、再開では書き込まないこと、言語の読み取りの成功と失敗（`en`）を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 5. 環境の作成で言語を受け取り、停止と削除で応答を待てるようにする

- 内容: `src/applab/services/environments.py` で次を行う（変更設計書 3-3 と 4-2）。
  - 環境の作成の受け付けが画面の言語を受け取り（省けば `en`）、環境の用意の実行に渡す。
  - 停止と削除が「応答を待つ」指定を受け取る。指定があれば、受け付けたあと 2 秒待ってから、コンテナを止める、または消す。画面と管理用のコマンドからは指定しない。
- 実装する設計 ID: `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE`, `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT`, `DS-MD-ENVIRONMENT-SERVICE`, `DS-CL-ENVIRONMENT-SERVICE`
- 完了条件: `tests/unit/test_environment_service.py` で、言語が環境の用意の実行に渡ることと、応答を待つ指定のときだけ待つことを確かめて通る。既存のテストも通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 6. 環境 API で、ブラウザが希望する言語を読む

- 内容: `src/applab/api/environments.py` の作成で、`Accept-Language` ヘッダーを作業 2 の関数に渡して言語を決め、環境の作成の受け付けに渡す。画面のファイルは変えない。
- 実装する設計 ID: `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE`, `DS-MD-ENVIRONMENT-API`
- 完了条件: `tests/integration/test_environment_api.py` で、`ja-JP` を付けた作成で `ja`、ヘッダーなしで `en` が渡ることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 7. 環境の中のコマンドからの依頼の処理（SettingsCommandService）を作る

- 内容: `src/applab/services/settings_command.py` を作る（変更設計書 4-2 の「環境の中のコマンドからの依頼」と 5-1）。
  - 合言葉から持ち主と呼び出した環境を割り出す。持ち主が無効なら断る。
  - 名前で対象の環境を選ぶ（空なら呼び出した環境）。呼び出した環境かどうかも返す。
  - 公開アプリを名前で、利用者をユーザー名で選ぶ。
  - 利用者の管理で、持ち主が管理者かを確かめる（「この操作は管理者だけができます」）。
  - 接続設定の一部の変更（AI の部分か Git の部分だけを置き換え、`--kind none` は Git の部分を空にする）。
  - 環境の作成で、呼び出した環境の言語を作業 4 の読み取りで決めて渡す。呼び出した環境そのものの停止と削除で、応答を待つ指定を渡す。
  - 各操作は、画面の API と同じ業務の処理を呼ぶ。`src/applab/api` は import しない。
- 実装する設計 ID: `DS-CL-SETTINGS-COMMAND-SERVICE`, `DS-MD-SETTINGS-COMMAND-SERVICE`, `DS-FN-RESOLVE-COMMAND-CALLER`, `DS-FN-RESOLVE-TARGET-ENVIRONMENT`, `DS-FN-REQUIRE-ADMIN-OWNER`, `DS-FN-MERGE-CONNECTION-SETTINGS`
- 完了条件: 単体テスト（`tests/unit/test_settings_command_service.py`）で、持ち主の割り出し（合言葉が違う、持ち主が無効）、対象の環境の選択（自分、ほかの自分の環境、ほかの人の環境は「その環境はありません」）、公開アプリと利用者が無いときの文言、管理者の確認、接続設定の一部の変更で反対側の部分が残ることを確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 8. 環境の中のコマンド専用の API に置き換える

- 内容: `src/applab/api/internal.py` を、変更設計書 4-1 の「環境の中のコマンド専用の API の一覧」の API に置き換える。どれも合言葉（`X-Applab-Env-Token`）を確かめ、作業 7 の処理で持ち主と対象を割り出してから業務の処理を呼ぶ。今の `/internal/nas-mounts` は、クエリの `env` を足して残す。使われなくなった処理（環境の合言葉から環境を探す今の関数など）は、ほかから呼ばれていなければ消す。
- 実装する設計 ID: `DS-IF-SETTINGS-COMMAND-INTERNAL-API`, `DS-MD-COMMAND-INTERNAL-API`
- 完了条件: `tests/integration/test_nas_mount_api.py` を、環境の中のコマンド専用の API の結合テスト（`tests/integration/test_command_internal_api.py`）に置き換え、変更設計書 4-1 のインターフェース仕様のエラーの全行（401、404「その環境はありません」、400「その公開アプリはありません」、403「この操作は管理者だけができます」、404「その利用者は登録されていません」、画面の API と同じエラー）と、各 API の正常系を確かめて通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 9. 基盤の入口で新しい処理を組み立てる

- 内容: `src/applab/main.py` の業務の処理の一式に SettingsCommandService を足す。
- 実装する設計 ID: なし（基盤の入口のファイルの役割は変わらない）
- 完了条件: 基盤が起動し、結合テストが通る。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。

## 10. `applab` コマンドを作り、`nas-mount` を消す

- 内容（変更設計書 4-1 の「コマンド（CUI）」、4-2 の「秘密の読み取り」、9-1）:
  - `environment/tools/applab.py` を作る。4-1 の操作の一覧のとおりに引数を読み、基盤に依頼し、結果を出す。
  - `environment/tools/applab_secrets.py` を作る。Git リポジトリの最上位の `.env` を、4-2 の順に確かめて読む。
  - 起動用のスクリプト `environment/scripts/applab` を作る。
  - `environment/Dockerfile` で、2 つのファイルを `/usr/local/lib/applab/` に、起動用のスクリプトを `/usr/local/bin/applab` に入れ、`nas-mount` を入れない。
  - `environment/tools/nas_mount.py`、`environment/scripts/nas-mount`、`tests/unit/test_nas_mount_tool.py` を消す。
  - どちらのファイルも標準ライブラリだけで書き、`src` と `external` を import しない。
- 実装する設計 ID: `DS-IF-SETTINGS-COMMAND`, `DS-MD-APPLAB-TOOL`, `DS-MD-APPLAB-SECRETS-TOOL`, `DS-FN-READ-DOTENV-SECRETS`, `DS-SC-DOTENV-SECRETS`, `DS-OP-ENVIRONMENT-IMAGE-WITH-SETTINGS-COMMAND`
- 完了条件:
  - 単体テスト（`tests/unit/test_applab_tool.py`、`tests/unit/test_applab_secrets.py`）が通る。基盤への通信は差し替え、秘密の読み取りは一時フォルダの Git リポジトリで確かめる。
  - テストでは、全操作の出力の形、引数の誤りの使い方と終了コード 1、`--yes` が無いときの知らせと終了コード 1、自分の環境への停止と削除と NAS の変更の先の知らせ、基盤に届かないときの文言、秘密の読み取りの 4 つの文言（順番を含む）、`.env` の形式（空の行、`#`、前後の空白、囲みの引用符、最初の `=`）、出力にパスワードが出ないことを確かめる。
  - 環境のイメージが作れる。
- 検証の手順: 単体テストと結合テストのコマンドを実行する。`docker compose build environment-image` を実行する。

## 11. SMB 共有で `.env` を見えなくする

- 内容: `samba/smb.conf` の `[global]` に `veto files = /.env/` を書く（変更設計書 9-1）。共有ごとの設定（基盤が `net conf setparm` で書く項目）に `veto files` を足さない。
- 実装する設計 ID: `DS-OP-SAMBA-IMAGE-WITH-DOTENV-VETO`
- 完了条件: SMB サーバーのイメージが作れ、作業 13 の秘密の読み取りの E2E の手順 8 が通る。
- 検証の手順: `docker compose build samba` を実行する。作業 13 で確かめる。

## 12. 共通のスキルを 5 つにする

- 内容: `environment/common-skills/` を、変更設計書 9-1 の「共通のスキルの中身」のとおりにする。
  - `platform-settings/SKILL.md` を新しく作る。見出しは「コマンドの使い方」「秘密は .env に書く」「頼まれたときだけ設定を変える」「1 つの環境では 1 つのアプリだけを作る」の 4 つにし、「作業フォルダ（/workspace）そのものを、アプリの Git リポジトリにする」と「2 つ目のアプリは、別の環境を作って、そこで作る」の文を入れる。
  - `nas-mount`、`app-publishing`、`git-merge-request`、`docker-compose-app` を直す。
  - どれも、選択肢を並べて選ばせる機能に頼らず、文章で質問するように書く。
- 実装する設計 ID: `DS-OP-COMMON-SKILLS-WITH-SETTINGS-GUIDE`
- 完了条件: 5 つのスキルの文書があり、`nas-mount` の名前の残りが `applab nas` の説明だけになっている（`git grep -n "nas-mount " environment/common-skills` で、コマンドとしての `nas-mount` が出てこない）。作業 13 の共通のスキルの E2E が通る。
- 検証の手順: 上の `git grep` を実行する。作業 13 で確かめる。

## 13. E2E を足し、既存の E2E を直す

- 内容（変更設計書 8-2 と 8-3）:
  - 新しいシナリオのテスト関数を足す。
    - コマンドによるアプリの公開、コマンドによる環境の操作、秘密の読み取り、`.env` の変数の欠け、コマンドによる利用者の管理、共通のスキルの案内、環境の画面の言語（ブラウザの言語は Playwright のブラウザの文脈の言語で変える）。
    - `applab` は、環境のコンテナの中で、環境の利用者（`node`）として、作業フォルダで実行する。
  - 既存のテストを直す。
    - セットを選んだ環境の作成: `/workspace/CLAUDE.md` を確かめるのをやめ、作業フォルダが空で、セットの中身が `/home/node/.claude/` にあることを確かめる。共通のスキルの一覧（`e2e/test_environments.py` の `COMMON_SKILLS`）に `platform-settings` を足す。
    - NAS のマウント: コマンドを `applab nas` に変える。
    - 入れ子の Docker の作り直し: NAS のマウントの追加を `applab nas add` に変える。
  - 共通の部品（`e2e/conftest.py`）に要るものを足す（例: 環境の中で `node` として作業フォルダでコマンドを実行する部品、`.env` と `.gitignore` を書く部品）。
- 実装する設計 ID: `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`, `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`, `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E`, `DS-TS-SECRETS-FROM-DOTENV-E2E`, `DS-TS-MISSING-DOTENV-VARIABLE-E2E`, `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E`, `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-E2E`, `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E`
- 実行の決まり:
  - 足したテストと直したテストは、まず mock モードで 1 本ずつ実行する（「E2E（mock モード、1 本だけ）」のコマンド）。落ちたら直し、落ちた 1 本を単独で数回続けて実行して安定を確かめてから、全件を実行する。全件は 1 回 15〜25 分かかる（開始のときに終了の見込みの時刻を報告する）。
  - NAS を使うテスト（`real_only` の印。NAS のマウントと、入れ子の Docker の作り直し）は real モードで動く。real モードは NAS の検証用フォルダに書き込むので、実行の前に内容（作るファイル、使う環境、後片付け）を依頼者に示して承認を得る。承認が無ければ real モードは実行しない（受け入れ判定では「未実行」と出る）。
- 完了条件: 新しいテスト関数が 7 本あり、直した 3 本とあわせて、mock モードで対象のテストが通る。
- 検証の手順: 上の実行の決まりのとおりに実行する。

## 14. isdd のセットを直して作り直す

- 内容: `sets/isdd/claude/CLAUDE.md` と `sets/isdd/first-prompt.md` を、「作業フォルダ（/workspace）そのものを 1 つのアプリの Git リポジトリにする。2 つ目のアプリは別の環境で作る」内容に直す。
  - `CLAUDE.md` は「アプリごとに作業フォルダの直下に 1 つフォルダを作る」をやめ、isdd-setup は作業フォルダで実行する、と書く。
  - `first-prompt.md` は、既存のリポジトリを取得するなら作業フォルダに clone する、と書く。
  - `sets/isdd/README.md` の中身の説明も合わせて直す。
  - そのあと `sets/isdd/publish.sh` でセットを作り直す。
- 実装する設計 ID: なし（セットは基盤の外にある。変更要件定義書の 1-2「isdd のセットの直し」）
- 実行の決まり: `publish.sh` は、この Mac の中の Git サーバー（コンテナ `applab-set-repo`）のセットのリポジトリに push する。実行の前に、push 先の URL と、push する中身の差分（`CLAUDE.md` と `first-prompt.md`）を依頼者に示し、承認を得てから実行する。承認が無ければ push しない。
- 完了条件: 直した 3 つのファイルがある。承認を得て `publish.sh` を実行し、push したこと、続けてもう一度実行して「中身は前の版と同じです。push しません」になることを確かめる。
- 検証の手順: `git diff sets/isdd/` を読む。承認のあと `sets/isdd/publish.sh <push 先の URL> v2.5.0` を 2 回実行する。

## 15. セットの作り方のスキルと README を直す

- 内容:
  - `.claude/skills/create-skill-set/SKILL.md` を直す。
    - セットのリポジトリの中身の表から `workspace/` の行を外し、`workspace/` は読まれないこと、作業フォルダは空で始まることを書く。
    - 共通のスキルの一覧に `platform-settings` を足す。
    - 取り込みを確かめるスクリプトの、セットの配置の呼び方を、作業 3 の形（作業フォルダを渡さない）に直す。
    - 最初の指示文と CLAUDE.md で、作業フォルダそのものをアプリの Git リポジトリにするよう指示することを足す。
  - `README.md` を直す。
    - 利用者の使い方の NAS のマウントを `applab nas add <NAS 側のフォルダ> /mnt/nas/<名前>` に変える。
    - 環境の中の AI に `applab` で基盤の設定を頼めることと、秘密を `.env` に書くことを足す。
    - 設定の変更の説明から `workspace/` を外す。
- 実装する設計 ID: なし
- 完了条件: `git grep -n -e "nas-mount add" -e "nas-mount remove" -e "nas-mount list" -e "workspace/" -- README.md .claude/skills/create-skill-set/SKILL.md` で、古い説明が出てこない。
- 検証の手順: 上の `git grep` を実行する。

## 16. 対応表（docs/trace_map.md）の更新

- 内容: 実装したファイル、クラス、設計 ID を付けた関数、E2E のテスト関数を `docs/trace_map.md` に登録する。次の行を新しい設計 ID に書き換える。
  - `DS-FN-CREATE-ENVIRONMENT` → `DS-FN-CREATE-ENVIRONMENT-WITH-UI-LANGUAGE`
  - `DS-FN-RUN-PROVISIONING` → `DS-FN-RUN-PROVISIONING-WITH-UI-LANGUAGE`
  - `DS-FN-STOP-ENVIRONMENT` → `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT`
  - `DS-FN-DELETE-ENVIRONMENT` → `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT`
  - `DS-FN-APPLY-SKILL-SET` → `DS-FN-APPLY-SKILL-SET-TO-HOME`
  - `DS-IF-ENVIRONMENT-API` の 9 行 → `DS-IF-ENVIRONMENT-API-WITH-BROWSER-LANGUAGE`
  - `DS-MD-INTERNAL-API` → `DS-MD-COMMAND-INTERNAL-API`
  - `DS-TS-ENVIRONMENT-CREATION-WITH-SET-E2E` → `DS-TS-ENVIRONMENT-CREATION-WITH-SET-HOME-ONLY-E2E`
  - `DS-TS-NAS-MOUNT-BY-COMMAND-E2E` → `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E`

  次の行は消す: `DS-IF-NAS-MOUNT-INTERNAL-API` の 3 行、`DS-MD-NAS-MOUNT-TOOL`、`DS-IF-NAS-MOUNT-COMMAND`。

  次の行を足す: 作業 1〜13 の [追加] の設計 ID。
- 実装する設計 ID: 変更設計書の第 11 章の [追加] の設計 ID のすべて
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通る。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。

## 17. 起動の確認

- 内容: `compose.yaml` で、基盤、Caddy、SMB サーバーが起動し、環境のイメージが作れることを確かめる（詳細設計書 第 9 章）。
- 実装する設計 ID: なし
- 完了条件: `docker compose up -d --build` がエラーなく終わり、`caddy`、`applab`、`samba` が動いている。
- 検証の手順: `docker compose up -d --build` のあと `docker compose ps` を見る。

## 18. 単体テスト・結合テストの全件通過

- 内容: 単体テストと結合テストを全件実行する。
- 実装する設計 ID: なし
- 完了条件: FAIL が 0 件。失敗したら直して再実行を繰り返す。
- 検証の手順: `docker compose --profile test run --rm unit pytest tests` を実行する。

## 19. E2E テストの全件通過

- 内容: E2E を mock モードで全件実行する。各 `DS-TS-*` を、対応表の `DS-TS` の行でテスト関数（`e2e/...::関数名`）に結ぶ。落ちたテストは、直したあと、その 1 本を単独で数回実行して安定を確かめてから全件を実行し直す。全件は 1 回 15〜25 分かかる（開始のときに終了の見込みの時刻を報告する）。real モードは、作業 13 の実行の決まりのとおり、承認を得たときだけ実行する。
- 実装する設計 ID: 変更設計書 8-2 の `DS-TS-*`
- 完了条件: mock モードの E2E で FAIL が 0 件。結果が `e2e/results/e2e.xml` に出ている。
- 検証の手順: `docker compose -p applab-e2e --env-file e2e/env.mock --profile mock run --rm e2e pytest e2e -m "not real_only" --junitxml=e2e/results/e2e.xml` を実行する。

## 20. README.md の記載

- 内容: README.md の「起動方法」と「初期ユーザー」が今の手順のとおりであることを確かめる。作業 15 の変更（`applab` の案内）が入っていることを確かめる。
- 実装する設計 ID: `DS-OP-README`（中身は変わらない）
- 完了条件: README.md を読むだけで、初回の起動と最初の管理者でのログインまで行え、環境の中の `applab` の使い方がわかる。
- 検証の手順: README.md を読む。

## 21. 実装の完了のチェック

- 内容: 実装の完了のチェッカーを実行する。
- 実装する設計 ID: なし
- 完了条件: `python3 scripts/isdd/implementation_completeness_checker.py .` の全項目が OK。
- 検証の手順: 上のコマンドを実行する。

## 22. すべての変更点を実装したかの確認

- 内容: 変更設計書の第 11 章の [追加] の設計 ID がすべて対応表にあり、[削除] の設計 ID が対応表とコードに残っていないことを確かめる。コマンドとしての `nas-mount` と、セットの `workspace/` の配置が、コード（`src/`、`environment/`、`e2e/`、`tests/`）に残っていないことを確かめる。作業 14 の push を承認を得て行ったか、行っていないならその理由を報告に書く。
- 実装する設計 ID: 変更設計書の第 11 章のすべて
- 完了条件: 漏れが 0 件。
- 検証の手順: `bash scripts/isdd/check.sh --strict` を実行する。`git grep -n -e "nas-mount" -e "nas_mount.py" -- src environment e2e tests` で、残っているのが NAS のマウントのスキルのフォルダの名前とその説明だけであることを見る。`git grep -n "workspace_source\|workspace/" -- src` で何も出ないことを見る。

## 変更フローで直した要件

| 直した文書 | 内容 | 理由 |
|---|---|---|
| `change_requirements.md` | 表の区分の `\[追加\]` `\[削除\]` を `[追加]` `[削除]` に戻した。「変更後の業務課題と要件の対応表」の前の文を、削除した要件（NAS のマウントを頼むコマンド。`RQ-UI-NAS-MOUNT-COMMAND`）の ID を書かない文に言い換えた。内容は変えていない。依頼者の承認を受けて、確認の記録にチェックを入れ直した（2026-11-29） | `\` が付いた区分をチェッカーが削除の行と読まず、削除した要件が有効な要件として数えられ、設計との対応が無いと報告されたため |
