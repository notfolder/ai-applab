# tasks.md: AI アプリ開発環境の払い出し基盤（新規）

対象の文書: `docs/requirements.md`、`docs/detail_design.md`。上から順に実行する。

## 0. isdd-setup 導入確認タスク

- `scripts/isdd/check.sh` が無ければ `isdd-setup` スキルを実行する。渡す内容: 実行形態はコンテナ、認証あり、外部連携あり、対応表の粒度は `class`。走査の範囲は `src`、`frontend/src`、`environment/tools`、`external/docker/src`、`external/claudecodeui/src`、`external/nas/src`、`external/skill-set-repository/src`。E2E のディレクトリは `e2e`。詳細設計書 7-4 の依存の規則を `scripts/isdd/dependencies.json` に書き写す。
- 完了条件: `bash scripts/isdd/check.sh` が実行でき、`scripts/isdd/completeness.json` の実行形態・認証・外部連携が詳細設計書と一致していること。

## 1. プロジェクトの骨組みと compose

- 実装する設計 ID: `DS-OP-COMPOSE-STACK`, `DS-OP-NETWORK-BINDING`, `DS-MD-MAIN`, `DS-MD-CONFIG`, `DS-CL-SETTINGS`, `DS-SC-SETTINGS-FILE`, `DS-SC-SKILL-SET-ENTRY`, `DS-MD-ERRORS`, `DS-CL-DOMAIN-ERROR`
- 内容: ディレクトリ構成（7-1）、`compose.yaml`（サービス、保存領域、プロファイル `test`・`mock`・`real`）、基盤の Dockerfile と `requirements.txt`（版は 1-4 と 4-1 のとおりに固定）、`config/settings.example.yaml`、`.env.example`、`.gitignore`（`config/settings.yaml`、`e2e/results/`）。設定の読み込みと業務上のエラー。
- 完了条件: 設定の読み込みの単体テストが通る。`docker compose config` がエラーなく終わる。
- 検証: `docker compose --profile test run --rm unit pytest tests/unit -k "config or errors"`

## 2. データベースとデータクラス

- 実装する設計 ID: `DS-MD-DATABASE`, `DS-MD-MODELS`, `DS-SC-USERS-TABLE`, `DS-SC-CONNECTION-SETTINGS-TABLE`, `DS-SC-ENVIRONMENTS-TABLE`, `DS-SC-PUBLISHED-APPS-TABLE`, `DS-SC-APP-VIEWERS-TABLE`, `DS-SC-SHARE-PERMISSIONS-TABLE`, `DS-SC-NAS-MOUNTS-TABLE`, `DS-OP-DATABASE-INITIALIZATION`
- 完了条件: 空の DB からテーブルが作られ、3-1 の制約（一意、参照、一緒に削除）が効くことを単体テストで確かめる。
- 検証: `docker compose --profile test run --rm unit pytest tests/unit -k "models or database"`

## 3. 連携ライブラリ

- 実装する設計 ID: `DS-MD-DOCKER-CLIENT`, `DS-CL-DOCKER-CLIENT`, `DS-IF-DOCKER-CREATE-CONTAINER`, `DS-IF-DOCKER-START-CONTAINER`, `DS-IF-DOCKER-STOP-CONTAINER`, `DS-IF-DOCKER-REMOVE-CONTAINER`, `DS-IF-DOCKER-INSPECT-CONTAINER`, `DS-IF-DOCKER-EXEC-IN-CONTAINER`, `DS-IF-DOCKER-CREATE-NETWORK`, `DS-IF-DOCKER-REMOVE-NETWORK`, `DS-IF-DOCKER-CONNECT-NETWORK`, `DS-IF-DOCKER-DISCONNECT-NETWORK`, `DS-MD-CLAUDECODEUI-CLIENT`, `DS-CL-CLAUDECODEUI-CLIENT`, `DS-IF-CCUI-GET-AUTH-STATUS`, `DS-IF-CCUI-REGISTER-USER`, `DS-IF-CCUI-LOGIN`, `DS-IF-CCUI-CREATE-API-KEY`, `DS-IF-CCUI-COMPLETE-ONBOARDING`, `DS-IF-CCUI-START-CONVERSATION`, `DS-MD-GIT-REPOSITORY-CLIENT`, `DS-CL-GIT-REPOSITORY-CLIENT`, `DS-IF-GIT-CLONE-SHALLOW`, `DS-IF-GIT-LS-REMOTE`, `DS-MD-NAS-VOLUME-CLIENT`, `DS-CL-NAS-VOLUME-CLIENT`, `DS-IF-NAS-CREATE-VOLUME`, `DS-IF-NAS-REMOVE-VOLUME`, `DS-IF-NAS-PROBE-VOLUME`
- 内容: 4 つの連携ライブラリ。業務の処理を入れない。git コマンドの呼び出しの決まり（4-1）を守る。
- 完了条件: 連携ライブラリごとの単体テストが通る（claudecodeui は httpx の差し替えの仕組み、git はコマンドの呼び出しの差し替えと、URL の検証）。
- 検証: `docker compose --profile test run --rm unit pytest tests/unit -k "client"`

## 4. 認証と利用者、接続設定

- 実装する設計 ID: `DS-MD-SECURITY`, `DS-CL-PASSWORD-HASHER`, `DS-CL-SESSION-MANAGER`, `DS-CL-IDENTITY-SIGNER`, `DS-FN-ISSUE-IDENTITY-TOKEN`, `DS-SC-SIGNING-KEY-FILE`, `DS-MD-USER-SERVICE`, `DS-CL-USER-SERVICE`, `DS-FN-ENSURE-INITIAL-ADMIN`, `DS-MD-CONNECTION-SETTINGS-SERVICE`, `DS-CL-CONNECTION-SETTINGS-SERVICE`, `DS-FN-MASK-SECRET`, `DS-MD-API-DEPENDENCIES`, `DS-FN-REQUIRE-ADMIN`, `DS-FN-REQUIRE-SAME-ORIGIN`, `DS-MD-AUTH-API`, `DS-IF-AUTH-API`, `DS-MD-USER-API`, `DS-IF-USER-API`, `DS-MD-CONNECTION-SETTINGS-API`, `DS-IF-CONNECTION-SETTINGS-API`, `DS-MD-SIGNING-KEY-API`, `DS-IF-SIGNING-KEY-API`
- 完了条件: 4-1 のエラー仕様のうち、認証、利用者の管理、接続設定、公開鍵の配布の全行を結合テストで確かめる。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "auth or users or connection_settings or signing"`

## 5. SMB サーバーと共有の処理

- 実装する設計 ID: `DS-OP-SAMBA-IMAGE`, `DS-MD-SHARE-SERVICE`, `DS-CL-SHARE-SERVICE`, `DS-MD-SHARE-PERMISSION-API`, `DS-IF-SHARE-PERMISSION-API`
- 完了条件: 共有の権限 API のエラー仕様の全行を結合テストで確かめる。SMB サーバーのイメージが作れて起動する。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "share"`、`docker compose up -d samba`

## 6. 環境のイメージ

- 実装する設計 ID: `DS-OP-ENVIRONMENT-IMAGE`, `DS-OP-ENVIRONMENT-ENTRYPOINT`, `DS-OP-UNSAVED-CHECK-SCRIPT`, `DS-OP-COMMON-SKILLS`, `DS-MD-NAS-MOUNT-TOOL`, `DS-IF-NAS-MOUNT-COMMAND`
- 内容: 環境の Dockerfile、起動スクリプト、確認用のスクリプト、共通のスキル 4 つ、`nas-mount` コマンド。claudecodeui のファイルは書き換えない。
- 完了条件: イメージが作れる。特権付きで単体で起動すると、claudecodeui がポート 3001 で応答し、入れ子の Docker が動く。`nas-mount` の単体テスト（引数、出力、終了コード）が通る。
- 検証: `docker compose build environment-image`、`docker compose --profile test run --rm unit pytest tests/unit -k "nas_mount_tool"`

## 7. 環境の作成と操作

- 実装する設計 ID: `DS-MD-ENVIRONMENT-SERVICE`, `DS-CL-ENVIRONMENT-SERVICE`, `DS-FN-CREATE-ENVIRONMENT`, `DS-FN-STOP-ENVIRONMENT`, `DS-FN-RESUME-ENVIRONMENT`, `DS-FN-RECREATE-ENVIRONMENT`, `DS-FN-DELETE-ENVIRONMENT`, `DS-FN-BEGIN-OPERATION`, `DS-FN-LOAD-OWNED-ENVIRONMENT`, `DS-FN-RECONCILE-ON-STARTUP`, `DS-FN-STOP-ENVIRONMENTS-OF-USER`, `DS-MD-ENVIRONMENT-PROVISIONER`, `DS-CL-ENVIRONMENT-PROVISIONER`, `DS-FN-RUN-PROVISIONING`, `DS-FN-BUILD-CONTAINER-SPEC`, `DS-FN-START-FIRST-CONVERSATION`, `DS-FN-CHECK-UNSAVED-CHANGES`, `DS-SC-ENVIRONMENT-STORAGE`, `DS-MD-SKILL-SET-SERVICE`, `DS-CL-SKILL-SET-SERVICE`, `DS-FN-APPLY-SKILL-SET`, `DS-FN-CHECK-SET-UPDATE`, `DS-SC-SKILL-SET-REPOSITORY-LAYOUT`, `DS-MD-ENVIRONMENT-API`, `DS-IF-ENVIRONMENT-API`
- 完了条件: 3-3 の全遷移と許されない遷移、3-2 の排他、4-2 の用意の実行の分岐（セットの取得の失敗、NAS に接続できない、入れ子の Docker の失敗、最初の会話の失敗）、環境 API のエラー仕様の全行を、連携ライブラリの代役を使った単体テストと結合テストで確かめる。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "environment or provision or skill_set"`

## 8. 公開アプリ、関門、Caddy

- 実装する設計 ID: `DS-MD-PUBLISHED-APP-SERVICE`, `DS-CL-PUBLISHED-APP-SERVICE`, `DS-FN-ALLOCATE-PUBLIC-PORT`, `DS-MD-PUBLISHED-APP-API`, `DS-IF-PUBLISHED-APP-API`, `DS-MD-GATE-SERVICE`, `DS-CL-GATE-SERVICE`, `DS-FN-DECIDE-APP-ACCESS`, `DS-FN-DECIDE-ENVIRONMENT-ACCESS`, `DS-MD-GATE-API`, `DS-IF-GATE-API`, `DS-OP-CADDY-CONFIGURATION`, `DS-OP-TLS-CONFIGURATION`
- 完了条件: 公開アプリ API と関門の判定 API のエラー仕様の全行を結合テストで確かめる。Caddy のイメージが作れ、生成した設定で起動する（HTTP と、テスト用の証明書での HTTPS の両方）。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "published_app or gate"`、`docker compose up -d caddy`

## 9. NAS のマウント

- 実装する設計 ID: `DS-MD-NAS-MOUNT-SERVICE`, `DS-CL-NAS-MOUNT-SERVICE`, `DS-FN-VALIDATE-NAS-MOUNT`, `DS-MD-INTERNAL-API`, `DS-IF-NAS-MOUNT-INTERNAL-API`
- 完了条件: NAS のマウントの依頼 API のエラー仕様の全行を結合テストで確かめる。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "nas_mount"`

## 10. 管理用のコマンドと運用

- 実装する設計 ID: `DS-MD-ADMIN-CLI`, `DS-IF-ADMIN-CLI`, `DS-OP-ADMIN-CLEANUP-PROCEDURE`, `DS-OP-SETTINGS-FILE-OPERATION`, `DS-OP-LOGGING`, `DS-OP-FAILURE-RESPONSE`
- 完了条件: 管理用のコマンドの単体テスト（出力と終了コード）が通る。ログにキー、トークン、パスワードが出ないことを単体テストで確かめる。
- 検証: `docker compose --profile test run --rm unit pytest tests -k "cli or logging"`

## 11. 画面

- 実装する設計 ID: `DS-MD-FRONTEND-MAIN`, `DS-MD-FRONTEND-APP`, `DS-MD-FRONTEND-ROUTER`, `DS-MD-FRONTEND-API`, `DS-MD-FRONTEND-VUETIFY`, `DS-MD-LOGIN-VIEW`, `DS-IF-LOGIN-SCREEN`, `DS-MD-ENVIRONMENT-LIST-VIEW`, `DS-IF-ENVIRONMENT-LIST-SCREEN`, `DS-MD-ENVIRONMENT-CREATE-VIEW`, `DS-IF-ENVIRONMENT-CREATE-SCREEN`, `DS-MD-ENVIRONMENT-DETAIL-VIEW`, `DS-IF-ENVIRONMENT-DETAIL-SCREEN`, `DS-MD-PERSONAL-SETTINGS-VIEW`, `DS-IF-PERSONAL-SETTINGS-SCREEN`, `DS-MD-USER-ADMIN-VIEW`, `DS-IF-USER-ADMIN-SCREEN`
- 完了条件: 画面がビルドでき、基盤のイメージに入り、6 画面が開く。型の検査が通る。
- 検証: `docker compose build applab`、`docker compose up -d` のあと基盤の画面用のポートでログイン画面が開く

## 12. モックと E2E

- 実装する設計 ID: `DS-TS-MOCK-AI-SERVER`, `DS-TS-MOCK-GIT-SERVER`, `DS-TS-USER-ADMINISTRATION-E2E`, `DS-TS-CONNECTION-SETTINGS-E2E`, `DS-TS-ENVIRONMENT-CREATION-WITH-SET-E2E`, `DS-TS-ANNOUNCEMENTS-AND-SET-UPDATE-E2E`, `DS-TS-ENVIRONMENT-CREATION-ERRORS-E2E`, `DS-TS-ENVIRONMENT-OPERATIONS-E2E`, `DS-TS-OWNER-ONLY-ACCESS-E2E`, `DS-TS-APP-PUBLISHING-AND-GATE-E2E`, `DS-TS-APP-PUBLISHING-LIMITS-E2E`, `DS-TS-WORKSPACE-SMB-SHARE-E2E`, `DS-TS-NAS-MOUNT-BY-COMMAND-E2E`, `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E`, `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E`, `DS-TS-ADMIN-CLEANUP-CLI-E2E`
- 内容: `external/claudecodeui/mock/` と `external/skill-set-repository/mock/`、テスト用のコンテナ、`e2e/env.mock`、`e2e/env.real`、8-2 のシナリオのテスト。NAS を使う 2 つのシナリオには `real_only` の印を付ける。
- 完了条件: `mock` モードで、`real_only` 以外の全件が通る。
- 検証: 詳細設計書 8-4 の `mock` モードのコマンド
- 注意: 評価用コンテナ `claudecodeui-eval` には触らない。`real` モードは NAS に書き込むので、実行の前に内容を依頼者に示して承認を得る。

## 13. 対応表（docs/trace_map.md）更新タスク

- 実装したファイル、クラス、設計 ID を付けた関数を `docs/trace_map.md` に登録する。8-2 の各シナリオを、対応表でテスト関数に結ぶ。
- 完了条件: `bash scripts/isdd/check.sh --strict` がエラー 0 件・警告 0 件で通ること。ただし、`real_only` の 2 つのシナリオは `real` モードを実行するまで受け入れ判定で「未実行」になる。`real` モードを実行できない場合は、その 2 件が未実行であることを依頼者に示す。

## 14. 起動確認タスク

- 実行形態はコンテナ。`compose.yaml` があり、`docker compose up -d` で `caddy`、`applab`、`samba` が起動することを確かめる。
- 完了条件: 起動がエラーなく完了し、基盤の画面に最初の管理者でログインできること。

## 15. 単体テスト・結合テスト全件通過タスク

- `docker compose --profile test run --rm unit pytest tests` を実行する。
- 完了条件: FAIL が 0 件。失敗したら修正と再実行を繰り返す。

## 16. E2E テスト全件通過タスク

- 詳細設計書 8-4 の `mock` モードのコマンドで実行する。8-2 の各シナリオを、対応表の行でテスト関数（`e2e/...::関数名`）に結ぶ。
- 完了条件: FAIL が 0 件。失敗したら修正と再実行を繰り返し、全件通過まで続ける。

## 17. README.md 記載タスク

- 実装する設計 ID: `DS-OP-README`
- 「起動方法」「初期ユーザー（最初の管理者）」「設定の変更」「片付け」「テストの実行方法」を書く。
- 完了条件: README.md を読むだけで、初回の起動から最初の管理者でのログインまでが完結できること。

## 18. 実装完了チェックタスク

- `python3 scripts/isdd/implementation_completeness_checker.py .` を実行する。
- 完了条件: 全項目が OK であること。

## 19. すべての変更点を実装したかの確認タスク

- 詳細設計書の第 11 章の設計 ID を上から順に見て、対応表にあること（データモデルと運用の設計 ID は、該当するファイルや設定があること）を確かめる。詳細設計書 8-5 の表のうち、設計書を読んで確かめられる 3 件（可用性、移行、監査）を確かめて結果を書く。
- 完了条件: 未実装の設計 ID が無いこと。8-5 の表で未確認のまま残る要件（本番のサーバーが要るもの）を依頼者に示すこと。
