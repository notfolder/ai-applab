# 対応表（設計 ID とコードの対応）

設計 ID（`docs/detail_design.md`）と、それを実現するファイル、クラス、関数の対応。要件 ID との対応は詳細設計書の第 11 章にある。

| DS-ID | 修飾名 | 備考 |
|---|---|---|
| `DS-MD-MAIN` | `src/applab/main.py` | 基盤の入口。API と画面の配信を組み立て（差し替えの指定が無ければ、監視の間隔と通知のメールの送り直しの待ち時間を設定から渡す）、起動時の初期化と整合を呼ぶ |
| `DS-MD-CONFIG` | `src/applab/config.py` | 設定の読み込み（セットの定義のグループと、3 つの秒数の項目を含む） |
| `DS-MD-DATABASE` | `src/applab/database.py` | DB への接続、テーブルの作成、旧い形の DB の確かめ（旧い形なら起動しない） |
| `DS-MD-MODELS` | `src/applab/models.py` | データクラス（12 のテーブル） |
| `DS-MD-SECURITY` | `src/applab/security.py` | パスワード、ログインのクッキー、署名付きの証明書 |
| `DS-MD-ERRORS` | `src/applab/errors.py` | 業務上のエラー |
| `DS-MD-USER-SERVICE` | `src/applab/services/users.py` | 利用者の処理 |
| `DS-MD-CONNECTION-SETTINGS-SERVICE` | `src/applab/services/connection_settings.py` | 接続設定の処理と、接続設定の Git の値の読み取り |
| `DS-MD-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py` | 環境の状態と操作（環境に入れたセットの行の作成と削除、一覧のセットの名前と新しい版の印を含む） |
| `DS-MD-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py` | 環境の資源の用意と片付け、作業フォルダの用意と clone、セットのスキルと共通のスキルの配置、プロジェクトの登録 |
| `DS-MD-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py` | セットの処理（選び方の検査、取得、形と名前の重複の検査、スキルの置き方、新しい版の確認、名前の並べ方） |
| `DS-MD-SETTINGS-COMMAND-SERVICE` | `src/applab/services/settings_command.py` | 環境の中のコマンドからの依頼の処理 |
| `DS-MD-UI-LANGUAGE` | `src/applab/services/ui_language.py` | 環境の画面の言語の決め方 |
| `DS-MD-PUBLISHED-APP-SERVICE` | `src/applab/services/published_apps.py` | 公開アプリの処理 |
| `DS-MD-SHARE-SERVICE` | `src/applab/services/shares.py` | SMB サーバーの操作 |
| `DS-MD-NAS-MOUNT-SERVICE` | `src/applab/services/nas_mounts.py` | NAS のマウントの処理 |
| `DS-MD-GATE-SERVICE` | `src/applab/services/gate.py` | 関門の判定と、環境の画面に入るページの用意 |
| `DS-MD-API-DEPENDENCIES` | `src/applab/api/dependencies.py` | API の共通の部品（ログインの確認、管理者の確認、送り元の確認、エラーの応答への変換） |
| `DS-MD-AUTH-API` | `src/applab/api/auth.py` | 認証 API |
| `DS-MD-USER-API` | `src/applab/api/users.py` | 利用者の管理 API |
| `DS-MD-CONNECTION-SETTINGS-API` | `src/applab/api/connection_settings.py` | 接続設定 API |
| `DS-MD-ENVIRONMENT-API` | `src/applab/api/environments.py` | 環境 API |
| `DS-MD-PUBLISHED-APP-API` | `src/applab/api/published_apps.py` | 公開アプリ API |
| `DS-MD-SHARE-PERMISSION-API` | `src/applab/api/share_permissions.py` | 共有の権限 API |
| `DS-MD-SIGNING-KEY-API` | `src/applab/api/signing_keys.py` | 署名を確かめる公開鍵の配布 API |
| `DS-MD-GATE-API` | `src/applab/api/gate.py` | 関門の判定 API（入るためのページはいつも `/` へ移る） |
| `DS-MD-COMMAND-INTERNAL-API` | `src/applab/api/internal.py` | 環境の中のコマンド専用の API |
| `DS-MD-ADMIN-CLI` | `src/applab/cli.py` | 管理用のコマンド |
| `DS-MD-APPLAB-TOOL` | `environment/tools/applab.py` | 環境の中の `applab` コマンドの入口。引数の読み取り、基盤への依頼、結果の出力。標準ライブラリだけで書く |
| `DS-MD-APPLAB-SECRETS-TOOL` | `environment/tools/applab_secrets.py` | `applab` の秘密の読み取り（本体の作業ツリーの最上位の `.env`。必須の秘密と任意の秘密。本番の秘密を含む）。標準ライブラリだけで書く |
| `DS-MD-DOCKER-CLIENT` | `external/docker/src/docker_client.py` | Docker の連携ライブラリ |
| `DS-MD-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py` | claudecodeui の連携ライブラリ |
| `DS-MD-GIT-REPOSITORY-CLIENT` | `external/skill-set-repository/src/git_repository_client.py` | セットのリポジトリの連携ライブラリ |
| `DS-MD-NAS-VOLUME-CLIENT` | `external/nas/src/nas_volume_client.py` | NAS の連携ライブラリ |
| `DS-MD-FRONTEND-MAIN` | `frontend/src/main.ts` | 画面の入口 |
| `DS-MD-FRONTEND-APP` | `frontend/src/App.vue` | 画面の枠（上部の帯と、画面の差し込み口） |
| `DS-MD-FRONTEND-ROUTER` | `frontend/src/router.ts` | 画面のパスの定義と、ログインしていないときのログイン画面への移動 |
| `DS-MD-FRONTEND-API` | `frontend/src/api.ts` | 基盤の API の呼び出しと、エラーの形の読み取り |
| `DS-MD-FRONTEND-VUETIFY` | `frontend/src/plugins/vuetify.ts` | Vuetify の初期設定 |
| `DS-MD-LOGIN-VIEW` | `frontend/src/views/LoginView.vue` | ログイン画面 |
| `DS-MD-ENVIRONMENT-LIST-VIEW` | `frontend/src/views/EnvironmentListView.vue` | 環境の一覧画面 |
| `DS-MD-ENVIRONMENT-CREATE-VIEW` | `frontend/src/views/EnvironmentCreateView.vue` | 環境の作成画面 |
| `DS-MD-ENVIRONMENT-DETAIL-VIEW` | `frontend/src/views/EnvironmentDetailView.vue` | 環境の詳細画面 |
| `DS-MD-PERSONAL-SETTINGS-VIEW` | `frontend/src/views/PersonalSettingsView.vue` | 個人設定画面 |
| `DS-MD-USER-ADMIN-VIEW` | `frontend/src/views/UserAdminView.vue` | 利用者の管理画面 |
| `DS-CL-SETTINGS` | `src/applab/config.py::Settings` | クラス |
| `DS-SC-SKILL-SET-ENTRY-WITH-GROUP` | `src/applab/config.py::SkillSetEntry` | クラス（グループを含む） |
| `DS-CL-PASSWORD-HASHER` | `src/applab/security.py::PasswordHasher` | クラス |
| `DS-CL-SESSION-MANAGER` | `src/applab/security.py::SessionManager` | クラス |
| `DS-CL-IDENTITY-SIGNER` | `src/applab/security.py::IdentitySigner` | クラス |
| `DS-CL-DOMAIN-ERROR` | `src/applab/errors.py::DomainError` | クラス |
| `DS-CL-USER-SERVICE` | `src/applab/services/users.py::UserService` | クラス |
| `DS-CL-CONNECTION-SETTINGS-SERVICE` | `src/applab/services/connection_settings.py::ConnectionSettingsService` | クラス |
| `DS-CL-ENVIRONMENT-SERVICE` | `src/applab/services/environments.py::EnvironmentService` | クラス |
| `DS-CL-ENVIRONMENT-PROVISIONER` | `src/applab/services/provisioner.py::EnvironmentProvisioner` | クラス |
| `DS-CL-SKILL-SET-SERVICE` | `src/applab/services/skill_sets.py::SkillSetService` | クラス |
| `DS-FN-VALIDATE-SKILL-SET-SELECTION` | `src/applab/services/skill_sets.py::SkillSetService.validate_skill_set_selection` | 関数 |
| `DS-CL-PUBLISHED-APP-SERVICE` | `src/applab/services/published_apps.py::PublishedAppService` | クラス |
| `DS-CL-SHARE-SERVICE` | `src/applab/services/shares.py::ShareService` | クラス |
| `DS-CL-NAS-MOUNT-SERVICE` | `src/applab/services/nas_mounts.py::NasMountService` | クラス |
| `DS-CL-SETTINGS-COMMAND-SERVICE` | `src/applab/services/settings_command.py::SettingsCommandService` | クラス |
| `DS-CL-GATE-SERVICE` | `src/applab/services/gate.py::GateService` | クラス |
| `DS-CL-DOCKER-CLIENT` | `external/docker/src/docker_client.py::DockerClient` | クラス |
| `DS-CL-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient` | クラス |
| `DS-CL-GIT-REPOSITORY-CLIENT` | `external/skill-set-repository/src/git_repository_client.py::GitRepositoryClient` | クラス |
| `DS-CL-NAS-VOLUME-CLIENT` | `external/nas/src/nas_volume_client.py::NasVolumeClient` | クラス |
| `DS-CL-GATE-SERVICE` | `src/applab/services/gate.py::GateDecision` | 判定の結果を運ぶデータクラス |
| `DS-CL-DOCKER-CLIENT` | `external/docker/src/docker_client.py::DockerError` | 連携ライブラリの例外 |
| `DS-IF-DOCKER-CREATE-CONTAINER` | `external/docker/src/docker_client.py::ContainerSpec` | コンテナの作成の指定 |
| `DS-IF-DOCKER-EXEC-IN-CONTAINER` | `external/docker/src/docker_client.py::ExecResult` | コマンドの実行の結果 |
| `DS-CL-CLAUDECODEUI-CLIENT` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiError` | 連携ライブラリの例外 |
| `DS-CL-GIT-REPOSITORY-CLIENT` | `external/skill-set-repository/src/git_repository_client.py::GitError` | 連携ライブラリの例外 |
| `DS-CL-NAS-VOLUME-CLIENT` | `external/nas/src/nas_volume_client.py::NasError` | 連携ライブラリの例外 |
| `DS-SC-USERS-TABLE` | `src/applab/models.py::User` | データクラス |
| `DS-SC-CONNECTION-SETTINGS-TABLE-WITH-OPTIONAL-TOKEN` | `src/applab/models.py::ConnectionSettings` | データクラス |
| `DS-SC-ENVIRONMENTS-TABLE-FOR-COMBINED-SETS` | `src/applab/models.py::Environment` | データクラス |
| `DS-SC-ENVIRONMENT-SKILL-SETS-TABLE` | `src/applab/models.py::EnvironmentSkillSet` | データクラス |
| `DS-SC-PUBLISHED-APPS-TABLE-WITH-PRODUCTION` | `src/applab/models.py::PublishedApp` | データクラス |
| `DS-SC-APP-VIEWERS-TABLE` | `src/applab/models.py::AppViewer` | データクラス |
| `DS-SC-SHARE-PERMISSIONS-TABLE` | `src/applab/models.py::SharePermission` | データクラス |
| `DS-SC-NAS-MOUNTS-TABLE-WITH-PRODUCTION` | `src/applab/models.py::NasMount` | データクラス |
| `DS-FN-CREATE-ENVIRONMENT-WITH-SKILL-SETS` | `src/applab/services/environments.py::EnvironmentService.create_environment` | 関数 |
| `DS-FN-STOP-ENVIRONMENT-WITH-REPLY-WAIT` | `src/applab/services/environments.py::EnvironmentService.stop_environment` | 関数 |
| `DS-FN-RESUME-ENVIRONMENT` | `src/applab/services/environments.py::EnvironmentService.resume_environment` | 関数 |
| `DS-FN-RECREATE-ENVIRONMENT` | `src/applab/services/environments.py::EnvironmentService.recreate_environment` | 関数 |
| `DS-FN-DELETE-ENVIRONMENT-WITH-REPLY-WAIT` | `src/applab/services/environments.py::EnvironmentService.delete_environment` | 関数 |
| `DS-FN-BEGIN-OPERATION` | `src/applab/services/environments.py::EnvironmentService.begin_operation` | 関数 |
| `DS-FN-LOAD-OWNED-ENVIRONMENT` | `src/applab/services/environments.py::EnvironmentService.load_owned_environment` | 関数 |
| `DS-FN-RECONCILE-ON-STARTUP` | `src/applab/services/environments.py::EnvironmentService.reconcile_on_startup` | 関数 |
| `DS-FN-STOP-ENVIRONMENTS-OF-USER` | `src/applab/services/environments.py::EnvironmentService.stop_environments_of_user` | 関数 |
| `DS-FN-RUN-PROVISIONING-WITH-COMBINED-SETS` | `src/applab/services/provisioner.py::EnvironmentProvisioner.run_provisioning` | 関数 |
| `DS-FN-PREPARE-APP-FOLDERS` | `src/applab/services/provisioner.py::EnvironmentProvisioner.prepare_app_folders` | 関数 |
| `DS-FN-CLONE-REPOSITORY-INTO-APP-FOLDER` | `src/applab/services/provisioner.py::EnvironmentProvisioner.clone_repository` | 関数 |
| `DS-FN-REGISTER-APP-FOLDER-PROJECT` | `src/applab/services/provisioner.py::EnvironmentProvisioner.register_project` | 関数 |
| `DS-FN-WRITE-UI-LANGUAGE` | `src/applab/services/provisioner.py::EnvironmentProvisioner.write_ui_language` | 関数 |
| `DS-FN-READ-UI-LANGUAGE` | `src/applab/services/provisioner.py::EnvironmentProvisioner.read_ui_language` | 関数 |
| `DS-FN-BUILD-CONTAINER-SPEC-WITH-AUTO-MODE-JUDGMENT` | `src/applab/services/provisioner.py::EnvironmentProvisioner.build_container_spec` | 関数 |
| `DS-FN-CHECK-UNSAVED-CHANGES-WITH-WORKTREES` | `src/applab/services/provisioner.py::EnvironmentProvisioner.check_unsaved_changes` | 関数 |
| `DS-FN-APPLY-SKILL-SETS-TO-AGENT-SKILLS` | `src/applab/services/skill_sets.py::SkillSetService.apply_skill_sets` | 関数 |
| `DS-FN-VALIDATE-SKILL-SET-REPOSITORY` | `src/applab/services/skill_sets.py::validate_skill_set_repository` | 関数 |
| `DS-FN-FIND-DUPLICATE-SKILL-NAME` | `src/applab/services/skill_sets.py::find_duplicate_skill_name` | 関数 |
| `DS-FN-PLACE-SKILL-FOR-AGENT-TOOLS` | `src/applab/services/skill_sets.py::place_skill_for_agent_tools` | 関数 |
| `DS-SC-SKILL-SET-REPOSITORY-SKILLS-LAYOUT` | `src/applab/services/skill_sets.py::validate_skill_set_repository` | セットのリポジトリの中のファイルの置き方（直下の `skills/<スキル名>/` だけを読み、ほかは置かせない） |
| `DS-SC-AGENT-SKILLS-HOME-LAYOUT` | `src/applab/services/skill_sets.py::place_skill_for_agent_tools` | 環境の中のスキルの置き場所（`~/.agents/skills/` に実体、`~/.claude/skills/` からリンク） |
| `DS-FN-CHOOSE-UI-LANGUAGE` | `src/applab/services/ui_language.py::choose_ui_language` | 関数 |
| `DS-FN-RESOLVE-COMMAND-CALLER` | `src/applab/services/settings_command.py::SettingsCommandService.resolve_command_caller` | 関数 |
| `DS-FN-RESOLVE-TARGET-ENVIRONMENT` | `src/applab/services/settings_command.py::SettingsCommandService.resolve_target_environment` | 関数 |
| `DS-FN-REQUIRE-ADMIN-OWNER` | `src/applab/services/settings_command.py::SettingsCommandService.require_admin_owner` | 関数 |
| `DS-FN-MERGE-CONNECTION-SETTINGS-WITH-OPTIONAL-TOKEN` | `src/applab/services/settings_command.py::SettingsCommandService.merge_connection_settings` | 関数 |
| `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER` | `environment/tools/applab_secrets.py::read_dotenv_secrets` | 関数 |
| `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER` | `environment/tools/applab_secrets.py::parse_dotenv` | 秘密を書く `.env` の形式と変数の名前 |
| `DS-FN-CHECK-SET-UPDATES-OF-ENVIRONMENT` | `src/applab/services/skill_sets.py::SkillSetService.check_set_updates_of_environment` | 関数 |
| `DS-FN-ALLOCATE-PUBLIC-PORT` | `src/applab/services/published_apps.py::PublishedAppService.allocate_public_port` | 関数 |
| `DS-FN-VALIDATE-NAS-MOUNT` | `src/applab/services/nas_mounts.py::NasMountService.validate_nas_mount` | 関数 |
| `DS-FN-DECIDE-APP-ACCESS-WITH-PRODUCTION` | `src/applab/services/gate.py::GateService.decide_app_access` | 関数 |
| `DS-FN-DECIDE-ENVIRONMENT-ACCESS` | `src/applab/services/gate.py::GateService.decide_environment_access` | 関数 |
| `DS-FN-ISSUE-IDENTITY-TOKEN` | `src/applab/security.py::IdentitySigner.issue_identity_token` | 関数 |
| `DS-FN-ENSURE-INITIAL-ADMIN` | `src/applab/services/users.py::UserService.ensure_initial_admin` | 関数 |
| `DS-FN-MASK-SECRET` | `src/applab/services/connection_settings.py::ConnectionSettingsService.mask_secret` | 関数 |
| `DS-FN-REQUIRE-ADMIN` | `src/applab/api/dependencies.py::require_admin` | 関数 |
| `DS-FN-REQUIRE-SAME-ORIGIN` | `src/applab/api/dependencies.py::require_same_origin` | 関数 |
| `DS-IF-DOCKER-CREATE-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.create_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-START-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.start_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-STOP-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.stop_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-REMOVE-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.remove_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-INSPECT-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.inspect_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-EXEC-IN-CONTAINER` | `external/docker/src/docker_client.py::DockerClient.exec_in_container` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-CREATE-NETWORK` | `external/docker/src/docker_client.py::DockerClient.create_network` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-REMOVE-NETWORK` | `external/docker/src/docker_client.py::DockerClient.remove_network` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-CONNECT-NETWORK` | `external/docker/src/docker_client.py::DockerClient.connect_network` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-DISCONNECT-NETWORK` | `external/docker/src/docker_client.py::DockerClient.disconnect_network` | 連携ライブラリの操作 |
| `DS-IF-CCUI-GET-AUTH-STATUS` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.get_auth_status` | 連携ライブラリの操作 |
| `DS-IF-CCUI-REGISTER-USER` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.register_user` | 連携ライブラリの操作 |
| `DS-IF-CCUI-LOGIN` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.login` | 連携ライブラリの操作 |
| `DS-IF-CCUI-COMPLETE-ONBOARDING` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.complete_onboarding` | 連携ライブラリの操作 |
| `DS-IF-CCUI-GET-USER-PREFERENCES` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.get_user_preferences` | 連携ライブラリの操作 |
| `DS-IF-CCUI-UPDATE-USER-PREFERENCES` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.update_user_preferences` | 連携ライブラリの操作 |
| `DS-IF-CCUI-CREATE-PROJECT` | `external/claudecodeui/src/claudecodeui_client.py::ClaudecodeuiClient.create_project` | 連携ライブラリの操作 |
| `DS-IF-GIT-CLONE-SHALLOW` | `external/skill-set-repository/src/git_repository_client.py::GitRepositoryClient.clone_shallow` | 連携ライブラリの操作 |
| `DS-IF-GIT-LS-REMOTE` | `external/skill-set-repository/src/git_repository_client.py::GitRepositoryClient.ls_remote` | 連携ライブラリの操作 |
| `DS-IF-NAS-CREATE-VOLUME` | `external/nas/src/nas_volume_client.py::NasVolumeClient.create_volume` | 連携ライブラリの操作 |
| `DS-IF-NAS-REMOVE-VOLUME` | `external/nas/src/nas_volume_client.py::NasVolumeClient.remove_volume` | 連携ライブラリの操作 |
| `DS-IF-NAS-PROBE-VOLUME` | `external/nas/src/nas_volume_client.py::NasVolumeClient.probe_volume` | 連携ライブラリの操作 |
| `DS-IF-AUTH-API` | `src/applab/api/auth.py::login` | API の入口 |
| `DS-IF-AUTH-API` | `src/applab/api/auth.py::logout` | API の入口 |
| `DS-IF-AUTH-API` | `src/applab/api/auth.py::me` | API の入口 |
| `DS-IF-AUTH-API` | `src/applab/api/auth.py::change_password` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::list_users` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::register_user` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::disable_user` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::enable_user` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::reset_password` | API の入口 |
| `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD` | `src/applab/api/connection_settings.py::get_connection_settings` | API の入口 |
| `DS-IF-CONNECTION-SETTINGS-API-WITH-ADDRESS-GUARD` | `src/applab/api/connection_settings.py::save_connection_settings` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::list_announcements` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::list_skill_sets` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::list_environments` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::create_environment` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::get_environment` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::stop_environment` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::resume_environment` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::get_unsaved_changes` | API の入口 |
| `DS-IF-ENVIRONMENT-API-WITH-SKILL-SETS` | `src/applab/api/environments.py::delete_environment` | API の入口 |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::register_app` | API の入口 |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::unpublish_app` | API の入口 |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::set_visibility` | API の入口 |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::add_viewer` | API の入口 |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::remove_viewer` | API の入口 |
| `DS-IF-SHARE-PERMISSION-API` | `src/applab/api/share_permissions.py::set_share_permission` | API の入口 |
| `DS-IF-SHARE-PERMISSION-API` | `src/applab/api/share_permissions.py::remove_share_permission` | API の入口 |
| `DS-IF-SIGNING-KEY-API` | `src/applab/api/signing_keys.py::get_signing_keys` | API の入口 |
| `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` | `src/applab/api/gate.py::gate_app` | API の入口 |
| `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` | `src/applab/api/gate.py::gate_environment` | API の入口 |
| `DS-IF-GATE-API-WITH-TOP-PAGE-ENTRY` | `src/applab/api/gate.py::gate_environment_enter` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::command_caller` | API の共通の部品（合言葉の確認） |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_self` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_skill_sets` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_environments` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::create_environment` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_environment` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::stop_environment` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::resume_environment` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_unsaved_changes` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::delete_environment` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_apps` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::register_app` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::unpublish_app` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::set_visibility` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::add_viewer` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::remove_viewer` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_share` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::set_share_permission` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::remove_share_permission` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_nas_mounts` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::add_nas_mount` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::remove_nas_mount` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_connection_settings` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::change_ai_settings` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::change_git_settings` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::change_password` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_users` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::register_user` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::disable_user` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::enable_user` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::reset_password` | API の入口 |
| `DS-IF-ADMIN-CLI-WITH-TEST-MAIL` | `src/applab/cli.py::run` | 管理用のコマンド |
| `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS` | `environment/tools/applab.py::main` | 環境の中のコマンド |
| `DS-IF-SETTINGS-COMMAND-WITH-SKILL-SETS` | `environment/tools/applab.py::call_platform` | 環境の中のコマンド専用の API の呼び出し |
| `DS-IF-LOGIN-SCREEN` | `frontend/src/views/LoginView.vue::LoginView` | 画面 |
| `DS-IF-ENVIRONMENT-LIST-SCREEN-WITH-COMBINED-SETS` | `frontend/src/views/EnvironmentListView.vue::EnvironmentListView` | 画面 |
| `DS-IF-ENVIRONMENT-CREATE-SCREEN-WITH-SET-CHECKBOXES` | `frontend/src/views/EnvironmentCreateView.vue::EnvironmentCreateView` | 画面 |
| `DS-IF-ENVIRONMENT-DETAIL-SCREEN-WITH-PROJECT-WARNING` | `frontend/src/views/EnvironmentDetailView.vue::EnvironmentDetailView` | 画面 |
| `DS-IF-PERSONAL-SETTINGS-SCREEN-WITH-OPTIONAL-GIT-TOKEN` | `frontend/src/views/PersonalSettingsView.vue::PersonalSettingsView` | 画面 |
| `DS-IF-USER-ADMIN-SCREEN-WITH-OWNER-TRANSFER` | `frontend/src/views/UserAdminView.vue::UserAdminView` | 画面 |
| `DS-TS-USER-ADMINISTRATION-E2E` | `e2e/test_users_and_settings.py::test_user_administration` | E2E テスト |
| `DS-TS-CONNECTION-SETTINGS-WITH-OPTIONAL-GIT-TOKEN-E2E` | `e2e/test_users_and_settings.py::test_connection_settings` | E2E テスト |
| `DS-TS-ADMIN-CLEANUP-CLI-E2E` | `e2e/test_users_and_settings.py::test_admin_cleanup_cli` | E2E テスト |
| `DS-TS-AUTO-MODE-WITH-ENDPOINT-E2E` | `e2e/test_users_and_settings.py::test_auto_mode_with_endpoint` | E2E テスト |
| `DS-TS-ENVIRONMENT-CREATION-WITH-COMBINED-SETS-E2E` | `e2e/test_environments.py::test_environment_creation_with_set` | E2E テスト |
| `DS-TS-ANNOUNCEMENTS-AND-COMBINED-SET-UPDATE-E2E` | `e2e/test_environments.py::test_announcements_and_set_update` | E2E テスト |
| `DS-TS-ENVIRONMENT-CREATION-ERRORS-WITH-SET-NAME-E2E` | `e2e/test_environments.py::test_environment_creation_errors` | E2E テスト |
| `DS-TS-SKILL-SET-COMBINATION-RULES-E2E` | `e2e/test_environments.py::test_skill_set_combination_rules` | E2E テスト |
| `DS-TS-ENVIRONMENT-OPERATIONS-E2E` | `e2e/test_environments.py::test_environment_operations` | E2E テスト |
| `DS-TS-OWNER-ONLY-ACCESS-E2E` | `e2e/test_environments.py::test_owner_only_access` | E2E テスト |
| `DS-TS-APP-PUBLISHING-AND-GATE-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_and_gate` | E2E テスト |
| `DS-TS-APP-PUBLISHING-LIMITS-E2E` | `e2e/test_apps_and_storage.py::test_app_publishing_limits` | E2E テスト |
| `DS-TS-WORKSPACE-SMB-SHARE-E2E` | `e2e/test_apps_and_storage.py::test_workspace_smb_share` | E2E テスト |
| `DS-TS-NAS-MOUNT-BY-SETTINGS-COMMAND-E2E` | `e2e/test_apps_and_storage.py::test_nas_mount_by_command` | E2E テスト |
| `DS-TS-APP-PUBLISHING-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_app_publishing_by_command` | E2E テスト |
| `DS-TS-ENVIRONMENT-OPERATIONS-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_environment_operations_by_command` | E2E テスト |
| `DS-TS-SECRETS-FROM-DOTENV-E2E` | `e2e/test_settings_command.py::test_secrets_from_dotenv` | E2E テスト |
| `DS-TS-MISSING-DOTENV-AI-KEY-E2E` | `e2e/test_settings_command.py::test_missing_dotenv_variable` | E2E テスト |
| `DS-TS-USER-ADMINISTRATION-BY-COMMAND-E2E` | `e2e/test_settings_command.py::test_user_administration_by_command` | E2E テスト |
| `DS-TS-COMMON-SKILLS-GUIDE-SETTINGS-WITH-APP-FOLDER-E2E` | `e2e/test_settings_command.py::test_common_skills_guide_settings` | E2E テスト |
| `DS-TS-UI-LANGUAGE-FROM-BROWSER-E2E` | `e2e/test_settings_command.py::test_ui_language_from_browser` | E2E テスト |
| `DS-TS-DOTENV-LINK-GUIDE-E2E` | `e2e/test_settings_command.py::test_dotenv_link_guide` | E2E テスト |
| `DS-TS-NESTED-DOCKER-COMPOSE-APP-E2E` | `e2e/test_apps_and_storage.py::test_nested_docker_compose_app` | E2E テスト |
| `DS-TS-NESTED-DOCKER-AFTER-RECREATION-E2E` | `e2e/test_apps_and_storage.py::test_nested_docker_after_recreation` | E2E テスト |
| `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK` | `e2e/test_settings_command.py::test_dotenv_link_guide` | 模擬の AI サーバーが依頼に含まれた `.env` のパスからリンクの返事を返すことを確かめるテスト |
| `DS-TS-MOCK-AI-SERVER-WITH-DOTENV-LINK` | `e2e/test_users_and_settings.py::test_auto_mode_with_endpoint` | 自動モードの判定を返さない接続先として模擬の AI サーバーを使うテスト |
| `DS-TS-E2E-SKILL-SET-REPOSITORIES` | `e2e/test_environments.py::test_announcements_and_set_update` | E2E の Git サーバーのテスト用のセットの取得と、新しい版の追加を確かめるテスト |
| `DS-TS-E2E-SKILL-SET-REPOSITORIES` | `e2e/test_environments.py::test_skill_set_combination_rules` | E2E の Git サーバーのテスト用のセット（グループ、形の誤り、名前の重複）を確かめるテスト |
| `DS-MD-MAIL-CLIENT` | `external/mail/src/mail_client.py` | メールの連携ライブラリ |
| `DS-CL-MAIL-CLIENT` | `external/mail/src/mail_client.py::MailClient` | クラス |
| `DS-CL-MAIL-CLIENT` | `external/mail/src/mail_client.py::MailError` | 連携ライブラリの例外 |
| `DS-CL-MAIL-CLIENT` | `external/mail/src/mail_client.py::MailServerSettings` | メールサーバーの設定 |
| `DS-IF-MAIL-SEND-MESSAGE` | `external/mail/src/mail_client.py::MailClient.send_message` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-UPDATE-CONTAINER-RESOURCES` | `external/docker/src/docker_client.py::DockerClient.update_container_resources` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-EXEC-TO-FILE` | `external/docker/src/docker_client.py::DockerClient.exec_to_file` | 連携ライブラリの操作 |
| `DS-MD-DOCKER-ENGINE-SOCKET` | `external/docker/src/docker_engine_socket.py` | Docker の生の接続の連携ライブラリ |
| `DS-IF-DOCKER-OPEN-ENGINE-SOCKET` | `external/docker/src/docker_engine_socket.py::open_engine_socket` | 連携ライブラリの操作 |
| `DS-IF-DOCKER-OPEN-ENGINE-SOCKET` | `external/docker/src/docker_engine_socket.py::EngineSocketError` | 連携ライブラリの例外 |
| `DS-MD-NAS-MOUNT-SPECS` | `src/applab/services/nas_mount_specs.py` | 環境と本番環境で共通の NAS のマウントの指定の用意 |
| `DS-FN-PREPARE-NAS-MOUNT-SPECS` | `src/applab/services/nas_mount_specs.py::prepare_nas_mount_specs` | 関数 |
| `DS-MD-APP-PROBE` | `src/applab/services/app_probe.py` | 公開アプリへの接続の試しと起動の確認 |
| `DS-CL-APP-PROBE` | `src/applab/services/app_probe.py::AppProbe` | クラス |
| `DS-FN-PROBE-APP` | `src/applab/services/app_probe.py::AppProbe.probe` | 関数 |
| `DS-FN-WAIT-FOR-STARTUP` | `src/applab/services/app_probe.py::AppProbe.wait_for_startup` | 関数 |
| `DS-MD-NOTIFICATION-SERVICE` | `src/applab/services/notifications.py` | 通知のメール |
| `DS-CL-NOTIFICATION-SERVICE` | `src/applab/services/notifications.py::NotificationService` | クラス |
| `DS-CL-NOTIFICATION-SERVICE` | `src/applab/services/notifications.py::NotificationMessage` | 送る通知のメール 1 通を運ぶデータクラス |
| `DS-FN-BUILD-NOTIFICATION-MESSAGE` | `src/applab/services/notifications.py::NotificationService.build_message` | 関数 |
| `DS-FN-BUILD-NOTIFICATION-MESSAGE` | `src/applab/services/notifications.py::NotificationService.build_owner_message` | 関数（持ち主の変更の知らせ） |
| `DS-FN-SEND-NOTIFICATION-WITH-RETRY` | `src/applab/services/notifications.py::NotificationService.send_with_retry` | 関数 |
| `DS-IF-NOTIFICATION-EMAIL` | `src/applab/services/notifications.py::NotificationService.build_message` | 通知のメールの形式 |
| `DS-MD-PRODUCTION-DOTENV-SERVICE` | `src/applab/services/production_dotenv.py` | 本番の `.env` の項目 |
| `DS-CL-PRODUCTION-DOTENV-SERVICE` | `src/applab/services/production_dotenv.py::ProductionDotenvService` | クラス |
| `DS-FN-VALIDATE-DOTENV-ITEM` | `src/applab/services/production_dotenv.py::ProductionDotenvService.validate_item` | 関数 |
| `DS-FN-SNAPSHOT-PRODUCTION-DOTENV` | `src/applab/services/production_dotenv.py::ProductionDotenvService.save_snapshot` | 関数（写しの保存） |
| `DS-FN-SNAPSHOT-PRODUCTION-DOTENV` | `src/applab/services/production_dotenv.py::ProductionDotenvService.restore_snapshot` | 関数（写しへの戻し） |
| `DS-FN-WRITE-PRODUCTION-DOTENV-FILE` | `src/applab/services/production_dotenv.py::ProductionDotenvService.write_file` | 関数 |
| `DS-SC-PRODUCTION-DOTENV-FILE` | `src/applab/services/production_dotenv.py::render_dotenv` | 本番環境に置く `.env` のファイルの形式 |
| `DS-MD-RELEASE-MANAGER` | `src/applab/services/releases.py` | リリースの中身の取り出しと、本番環境の中の docker compose |
| `DS-CL-RELEASE-MANAGER` | `src/applab/services/releases.py::ReleaseManager` | クラス |
| `DS-CL-RELEASE-MANAGER` | `src/applab/services/releases.py::ReleaseCheck` | リリースの前の確かめの結果を運ぶデータクラス |
| `DS-CL-RELEASE-MANAGER` | `src/applab/services/releases.py::ReleaseError` | リリースの中身の失敗の例外 |
| `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH` | `src/applab/services/releases.py::ReleaseManager.check_release_source` | 関数 |
| `DS-FN-CHECK-RELEASE-SOURCE-ON-DEFAULT-BRANCH` | `src/applab/services/releases.py::parse_env_example_names` | `.env.example` の項目の名前の取り出し |
| `DS-FN-PLACE-RELEASE-CONTENT-FROM-APP-FOLDER` | `src/applab/services/releases.py::ReleaseManager.place_release_content` | 関数 |
| `DS-FN-RUN-COMPOSE-IN-PRODUCTION` | `src/applab/services/releases.py::ReleaseManager.run_compose` | 関数 |
| `DS-MD-PRODUCTION-PROVISIONER` | `src/applab/services/production_provisioner.py` | 本番環境の資源の用意と片付け |
| `DS-CL-PRODUCTION-PROVISIONER` | `src/applab/services/production_provisioner.py::ProductionProvisioner` | クラス |
| `DS-CL-PRODUCTION-PROVISIONER` | `src/applab/services/production_provisioner.py::ProvisioningFailed` | 用意の失敗の例外 |
| `DS-FN-RUN-PRODUCTION-PROVISIONING` | `src/applab/services/production_provisioner.py::ProductionProvisioner.run_provisioning` | 関数 |
| `DS-FN-BUILD-PRODUCTION-CONTAINER-SPEC` | `src/applab/services/production_provisioner.py::ProductionProvisioner.build_container_spec` | 関数 |
| `DS-SC-PRODUCTION-STORAGE` | `src/applab/services/production_provisioner.py::ProductionProvisioner.prepare_storage` | 本番環境のデータの置き場所（保存領域の中のフォルダの構成） |
| `DS-MD-PRODUCTION-SERVICE` | `src/applab/services/production.py` | 本番環境の状態と操作 |
| `DS-CL-PRODUCTION-SERVICE` | `src/applab/services/production.py::ProductionService` | クラス |
| `DS-FN-CREATE-PRODUCTION-WITH-OPTIONAL-GIT-TOKEN` | `src/applab/services/production.py::ProductionService.create_production` | 関数 |
| `DS-FN-RELEASE-PRODUCTION-WITH-EFFECTIVE-GIT-HOST` | `src/applab/services/production.py::ProductionService.release_production` | 関数 |
| `DS-FN-ROLLBACK-PRODUCTION` | `src/applab/services/production.py::ProductionService.rollback_production` | 関数 |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `src/applab/services/production.py::ProductionService.set_dotenv_item` | 関数（本番の .env の変更） |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `src/applab/services/production.py::ProductionService.delete_dotenv_item` | 関数（本番の .env の削除） |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `src/applab/services/production.py::ProductionService.set_limits` | 関数（上限の変更） |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `src/applab/services/production.py::ProductionService.restart_production` | 関数（再起動） |
| `DS-FN-RUN-PRODUCTION-CHANGE` | `src/applab/services/production.py::ProductionService.recreate_for_nas` | 関数（NAS のマウントによる作り直し） |
| `DS-FN-STOP-PRODUCTION` | `src/applab/services/production.py::ProductionService.stop_production` | 関数 |
| `DS-FN-RESUME-PRODUCTION` | `src/applab/services/production.py::ProductionService.resume_production` | 関数 |
| `DS-FN-DELETE-PRODUCTION` | `src/applab/services/production.py::ProductionService.delete_production` | 関数 |
| `DS-FN-STOP-PRODUCTIONS-OF-USER` | `src/applab/services/production.py::ProductionService.stop_productions_of_user` | 関数 |
| `DS-FN-BEGIN-PRODUCTION-OPERATION` | `src/applab/services/production.py::ProductionService.begin_production_operation` | 関数 |
| `DS-FN-FINISH-WITH-STARTUP-CHECK-IN-WAIT-UNITS` | `src/applab/services/production.py::ProductionService.finish_with_startup_check` | 関数 |
| `DS-FN-RECONCILE-PRODUCTIONS-ON-STARTUP` | `src/applab/services/production.py::ProductionService.reconcile_productions_on_startup` | 関数 |
| `DS-MD-RELAY-RECORD-STORE` | `src/applab/services/relay_records.py` | 中継の記録 |
| `DS-CL-RELAY-RECORD-STORE` | `src/applab/services/relay_records.py::RelayRecordStore` | クラス |
| `DS-FN-RECORD-RELAY-OPERATION` | `src/applab/services/relay_records.py::RelayRecordStore.record` | 関数 |
| `DS-FN-PURGE-OLD-RELAY-RECORDS` | `src/applab/services/relay_records.py::RelayRecordStore.purge_old` | 関数 |
| `DS-MD-RELAY-SERVER` | `src/applab/services/relay.py` | 本番の調査の中継 |
| `DS-CL-RELAY-POLICY` | `src/applab/services/relay.py::RelayPolicy` | クラス |
| `DS-CL-RELAY-POLICY` | `src/applab/services/relay.py::RelayDecision` | 判定の結果を運ぶデータクラス |
| `DS-CL-RELAY-SERVER` | `src/applab/services/relay.py::RelayServer` | クラス |
| `DS-FN-CLASSIFY-RELAY-REQUEST` | `src/applab/services/relay.py::RelayPolicy.classify_request` | 関数 |
| `DS-FN-EXTRACT-EXEC-COMMAND` | `src/applab/services/relay.py::RelayPolicy.extract_exec_command` | 関数 |
| `DS-FN-HANDLE-RELAY-CONNECTION` | `src/applab/services/relay.py::RelayServer.handle_connection` | 関数 |
| `DS-SC-RELAY-ALLOWED-OPERATIONS` | `src/applab/services/relay.py::RelayPolicy.classify_request` | 中継で許す操作の表（モジュールの ALLOWED_OPERATIONS） |
| `DS-IF-PRODUCTION-DOCKER-RELAY` | `src/applab/services/relay.py::RelayServer.handle_connection` | 中継のインターフェース（環境の中の docker --context prod） |
| `DS-MD-PRODUCTION-MONITOR` | `src/applab/services/monitoring.py` | 監視 |
| `DS-CL-PRODUCTION-MONITOR` | `src/applab/services/monitoring.py::ProductionMonitor` | クラス |
| `DS-FN-EVALUATE-MONITORING-ROUND` | `src/applab/services/monitoring.py::ProductionMonitor.evaluate_monitoring_round` | 関数 |
| `DS-BT-PRODUCTION-MONITORING` | `src/applab/services/monitoring.py::ProductionMonitor.start` | バッチ（60 秒ごとの監視と、90 日を過ぎた中継の記録の削除） |
| `DS-FN-REQUIRE-NO-PRODUCTION` | `src/applab/services/environments.py::EnvironmentService.require_no_production` | 関数 |
| `DS-FN-KEEP-GIT-CONNECTION-AND-ADDRESS` | `src/applab/services/connection_settings.py::ConnectionSettingsService.keep_git_connection_and_address` | 関数 |
| `DS-MD-OWNER-TRANSFER-SERVICE` | `src/applab/services/owner_transfer.py` | 持ち主の変更 |
| `DS-CL-OWNER-TRANSFER-SERVICE` | `src/applab/services/owner_transfer.py::OwnerTransferService` | クラス |
| `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK` | `src/applab/services/owner_transfer.py::OwnerTransferService.transfer_environment_owner` | 関数 |
| `DS-FN-TRANSFER-ENVIRONMENT-OWNER-WITH-GIT-CHECK` | `src/applab/services/owner_transfer.py::OwnerTransferService.transfer_by_names` | 関数（環境の中のコマンドから） |
| `DS-FN-REMOVE-APPLAB-VARIABLES-FROM-APP-FOLDER-DOTENV` | `src/applab/services/owner_transfer.py::OwnerTransferService.remove_applab_variables_from_dotenv` | 関数 |
| `DS-FN-RESOLVE-TARGET-PRODUCTION` | `src/applab/services/settings_command.py::SettingsCommandService.resolve_target_production` | 関数 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::create_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::get_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::delete_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::release_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::rollback_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::restart_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::stop_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::resume_production` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_production_dotenv` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::set_production_dotenv` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::delete_production_dotenv` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::set_production_limits` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::set_production_startup_wait` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::list_relay_records` | API の入口 |
| `DS-IF-SETTINGS-COMMAND-INTERNAL-API-WITH-SKILL-SETS` | `src/applab/api/internal.py::transfer_owner` | API の入口 |
| `DS-MD-PRODUCTION-API` | `src/applab/api/production.py` | 本番環境 API |
| `DS-MD-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py` | NAS のマウント API |
| `DS-IF-PUBLISHED-APP-API-WITH-PRODUCTION` | `src/applab/api/published_apps.py::register_production_app` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::list_user_environments` | API の入口 |
| `DS-IF-USER-API-WITH-OWNER-TRANSFER` | `src/applab/api/users.py::transfer_environment_owner` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::create_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::get_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::delete_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::release_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::rollback_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::restart_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::stop_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::resume_production` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::set_dotenv_item` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::delete_dotenv_item` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::set_limits` | API の入口 |
| `DS-IF-PRODUCTION-API-WITH-DEFAULT-BRANCH` | `src/applab/api/production.py::set_startup_wait` | API の入口 |
| `DS-IF-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py::add_environment_nas_mount` | API の入口 |
| `DS-IF-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py::remove_environment_nas_mount` | API の入口 |
| `DS-IF-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py::add_production_nas_mount` | API の入口 |
| `DS-IF-NAS-MOUNT-API` | `src/applab/api/nas_mounts.py::remove_production_nas_mount` | API の入口 |
| `DS-FN-START-BACKGROUND-TASKS` | `src/applab/main.py::start_background_tasks` | 関数 |
| `DS-FN-START-BACKGROUND-TASKS` | `src/applab/main.py::stop_background_tasks` | 関数（止めるとき） |
| `DS-FN-READ-DOTENV-SECRETS-FROM-APP-FOLDER` | `environment/tools/applab_secrets.py::read_production_secret` | 関数（本番の秘密） |
| `DS-SC-DOTENV-SECRETS-IN-APP-FOLDER` | `environment/tools/applab_secrets.py::production_secret_name` | 本番の秘密の変数の名前 APPLAB_PROD_<項目の名前> |
| `DS-MD-PRODUCTION-DETAIL-VIEW` | `frontend/src/views/ProductionDetailView.vue` | 本番環境の詳細画面 |
| `DS-IF-PRODUCTION-DETAIL-SCREEN-WITH-DEFAULT-BRANCH` | `frontend/src/views/ProductionDetailView.vue::ProductionDetailView` | 画面 |
| `DS-TS-PRODUCTION-CREATION-WITH-PUSH-E2E` | `e2e/test_production.py::test_production_creation` | E2E テスト |
| `DS-TS-RELEASE-FROM-DEFAULT-BRANCH-E2E` | `e2e/test_production.py::test_release` | E2E テスト |
| `DS-TS-AUTO-ROLLBACK-WITH-WAIT-UNIT-E2E` | `e2e/test_production.py::test_auto_rollback` | E2E テスト |
| `DS-TS-PRODUCTION-OPERATIONS-E2E` | `e2e/test_production.py::test_production_operations` | E2E テスト |
| `DS-TS-PRODUCTION-DOTENV-AND-LIMITS-WITH-WAIT-UNIT-E2E` | `e2e/test_production.py::test_production_dotenv_and_limits` | E2E テスト |
| `DS-TS-PRODUCTION-RELAY-E2E` | `e2e/test_production_relay.py::test_production_relay` | E2E テスト |
| `DS-TS-MONITORING-AND-EMAIL-WITH-MOCK-INTERVALS-E2E` | `e2e/test_monitoring_and_email.py::test_monitoring_and_email` | E2E テスト |
| `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_production.py::test_production_screen` | E2E テスト |
| `DS-TS-PRODUCTION-SCREEN-E2E` | `e2e/test_production.py::test_production_screen_nas_mount` | E2E テスト（NAS のマウントの手順。real モードだけ） |
| `DS-TS-NAS-MOUNT-FROM-SCREEN-E2E` | `e2e/test_nas_mount_from_screen.py::test_nas_mount_from_screen` | E2E テスト（real モードだけ） |
| `DS-TS-PRODUCTION-DELETE-RULES-E2E` | `e2e/test_production.py::test_production_delete_rules` | E2E テスト |
| `DS-TS-OWNER-TRANSFER-WITH-GIT-CHECK-E2E` | `e2e/test_owner_transfer.py::test_owner_transfer` | E2E テスト |
| `DS-TS-COMMON-SKILLS-GUIDE-PRODUCTION-E2E` | `e2e/test_production.py::test_common_skills_guide_production` | E2E テスト |
| `DS-TS-MOCK-MAIL-SERVER` | `e2e/test_production.py::test_auto_rollback` | テスト用のメールサーバー（Mailpit）に届いたメールを API で確かめるテスト |
| `DS-SC-PRODUCTION-ENVIRONMENTS-TABLE` | `src/applab/models.py::ProductionEnvironment` | データクラス |
| `DS-SC-RELEASED-VERSIONS-TABLE` | `src/applab/models.py::ReleasedVersion` | データクラス |
| `DS-SC-PRODUCTION-DOTENV-ITEMS-TABLE` | `src/applab/models.py::ProductionDotenvItem` | データクラス |
| `DS-SC-RELAY-RECORDS-TABLE` | `src/applab/models.py::RelayRecord` | データクラス |
| `DS-FN-REJECT-OLD-SCHEMA-ON-STARTUP` | `src/applab/database.py::reject_old_schema_on_startup` | 関数 |
| `DS-SC-SETTINGS-FILE-WITH-INTERVALS` | `src/applab/config.py::Settings` | 設定ファイルと .env の項目（本番環境の上限、本番環境用のアドレスの範囲、メールの設定、監視の間隔、通知のメールの送り直しの待ち時間、起動を待つ時間の単位を含む） |
| `DS-MD-GIT-REMOTE` | `src/applab/services/git_remote.py` | 作業フォルダのリポジトリのリモートの URL の検査、ホストの比べ方、アクセストークンの渡し方、clone の失敗の理由 |
| `DS-FN-VALIDATE-REPOSITORY-URL` | `src/applab/services/git_remote.py::validate_repository_url` | 関数 |
| `DS-FN-MATCH-GIT-HOST` | `src/applab/services/git_remote.py::match_git_host` | 関数 |
| `DS-FN-BUILD-GIT-TOKEN-ENVIRONMENT` | `src/applab/services/git_remote.py::build_git_token_environment` | 関数 |
| `DS-FN-DESCRIBE-CLONE-FAILURE` | `src/applab/services/git_remote.py::describe_clone_failure` | 関数 |
| `DS-MD-APP-FOLDER` | `src/applab/services/app_folder.py` | 作業フォルダと worktree のフォルダの場所と、作業フォルダの `git` の実行 |
| `DS-CL-APP-FOLDER` | `src/applab/services/app_folder.py::AppFolder` | クラス |
| `DS-FN-RUN-GIT-IN-APP-FOLDER` | `src/applab/services/app_folder.py::AppFolder.run_git` | 関数 |
| `DS-FN-REQUIRE-APP-FOLDER-REPOSITORY` | `src/applab/services/app_folder.py::AppFolder.require_repository` | 関数 |
| `DS-SC-ENVIRONMENT-STORAGE-WITH-APP-FOLDER` | `src/applab/services/app_folder.py::AppFolder.host_app_dir` | 環境のデータの置き場所（作業フォルダの保存領域の `環境の番号/app` と `環境の番号/worktrees`） |
| `DS-MD-REMOTE-BRANCH-CHECKER` | `src/applab/services/remote_branch.py` | リモートの既定のブランチへの push 済みの確かめ |
| `DS-CL-REMOTE-BRANCH-CHECKER` | `src/applab/services/remote_branch.py::RemoteBranchChecker` | クラス |
| `DS-FN-CHECK-PUSHED-TO-DEFAULT-BRANCH` | `src/applab/services/remote_branch.py::RemoteBranchChecker.check_pushed` | 関数 |
| `DS-FN-FETCH-REMOTE-DEFAULT-BRANCH` | `src/applab/services/remote_branch.py::RemoteBranchChecker.fetch_remote_default_branch` | 関数 |
| `DS-FN-RESOLVE-COMMIT-ON-DEFAULT-BRANCH` | `src/applab/services/remote_branch.py::RemoteBranchChecker.resolve_commit` | 関数 |
| `DS-FN-READ-DEFAULT-BRANCH-NAME` | `src/applab/services/remote_branch.py::RemoteBranchChecker.read_default_branch_name` | 関数 |
| `DS-TS-ENVIRONMENT-CREATION-WITH-REPOSITORY-E2E` | `e2e/test_app_folder.py::test_environment_creation_with_repository` | E2E テスト |
| `DS-TS-REPOSITORY-URL-ERRORS-E2E` | `e2e/test_app_folder.py::test_repository_url_errors` | E2E テスト |
| `DS-TS-APP-FOLDER-PERMISSIONS-E2E` | `e2e/test_app_folder.py::test_app_folder_permissions` | E2E テスト |
| `DS-TS-COMMON-SKILLS-GUIDE-APP-FOLDER-E2E` | `e2e/test_app_folder.py::test_common_skills_guide_app_folder` | E2E テスト |
| `DS-TS-PUSH-REQUIRED-FOR-PRODUCTION-E2E` | `e2e/test_production.py::test_push_required_for_production` | E2E テスト |
| `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES` | `e2e/test_production.py::test_push_required_for_production` | E2E のアプリのリポジトリを置く Git サーバー（app-git）に push と取り込みを行い、止めて接続できないことを確かめるテスト |
| `DS-TS-E2E-APP-GIT-SERVER-WITH-PUBLIC-REPOSITORIES` | `e2e/test_settings_command.py::test_git_settings_without_token` | E2E の Git サーバーの認証なしのリポジトリ（public-）に、トークンなしで clone と push を行うテスト |
| `DS-FN-READ-GIT-CONNECTION` | `src/applab/services/connection_settings.py::read_git_connection` | 関数 |
| `DS-FN-VALIDATE-GIT-CONNECTION` | `src/applab/services/connection_settings.py::ConnectionSettingsService.validate_git_connection` | 関数 |
| `DS-FN-READ-OPTIONAL-DOTENV-SECRET` | `environment/tools/applab_secrets.py::read_optional_dotenv_secret` | 関数 |
| `DS-FN-PREPARE-ENVIRONMENT-ENTER-PAGE-TO-TOP` | `src/applab/services/gate.py::GateService.prepare_enter_page` | 関数 |
| `DS-TS-GIT-SETTINGS-WITHOUT-TOKEN-E2E` | `e2e/test_settings_command.py::test_git_settings_without_token` | E2E テスト |
