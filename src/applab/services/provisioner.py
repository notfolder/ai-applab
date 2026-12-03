"""環境の資源の用意と片付け。

環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）と、作業フォルダの中身（リポジトリの clone）と、
セットのスキルと共通のスキルの配置と、claudecodeui の初期設定（利用者の登録、作業フォルダのプロジェクトの登録）を
作り、消す。
"""

import json
import logging
import os
import secrets
import shutil
import time
from typing import Any, Callable, Optional, Sequence

from claudecodeui_client import ClaudecodeuiClient, ClaudecodeuiError
from docker_client import ContainerSpec, DockerClient, DockerError
from nas_volume_client import NasError, NasVolumeClient
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import ENVIRONMENT_UI_PORT, ENVIRONMENT_UID, INTERNAL_ALIAS, RELAY_PORT, Settings
from applab.database import session_scope
from applab.errors import DomainError
from applab.models import ConnectionSettings, Environment, EnvironmentSkillSet
from applab.services.app_folder import APP_FOLDER_NAME, WORKTREES_FOLDER_NAME, AppFolder
from applab.services.connection_settings import read_git_connection
from applab.services.git_remote import build_git_token_environment, describe_clone_failure
from applab.services.nas_mount_specs import prepare_nas_mount_specs
from applab.services.shares import ShareService
from applab.services.skill_sets import SkillSetService, chown_tree, place_skill_for_agent_tools
from applab.services.ui_language import DEFAULT_UI_LANGUAGE, normalize_ui_language

logger = logging.getLogger("applab.provisioner")

START_FAILED = "環境を起動できませんでした"
UI_WAIT_SECONDS = 120
# 接続先を指定した環境に、登録したモデル名を渡す環境変数（既定のモデルと、既定のモデルを差し替える 3 つ）
MODEL_ENVIRONMENT_VARIABLES = (
    "ANTHROPIC_MODEL",
    "ANTHROPIC_DEFAULT_OPUS_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
)
# claudecodeui への利用者の登録を試す回数と、やり直す前に待つ秒数（待つ関数はテストで差し替える）
UI_REGISTER_ATTEMPTS = 2
UI_REGISTER_RETRY_SECONDS = 5
STOP_WAIT_SECONDS = 20
DOCKER_STATUS_FILE = "/run/applab/docker-status"
UNSAVED_CHECK_COMMAND = "applab-check-unsaved"
ENVIRONMENT_USER = "node"
CLONE_FAILED = "リポジトリを clone できませんでした: "
CLONE_TIMEOUT_SECONDS = 600
CLONE_KILL_AFTER_SECONDS = 10


def _failure(message: str, step: str = "") -> DomainError:
    """用意の失敗を作る。どの手順で失敗したかを、ログ用に持たせる。"""
    error = DomainError("provisioning_failed", message, None, 500)
    error.step = step  # type: ignore[attr-defined]
    return error


def _describe_cause(error: BaseException) -> str:
    """失敗の原因を、ログに出せる形（例外の種類と、あれば HTTP の状態の番号）にする。

    例外の文言には、渡した環境変数の値（キーやトークン）が入ることがあるので出さない。
    """
    parts = []
    cause = error.__cause__
    while cause is not None and len(parts) < 3:
        status = getattr(cause, "status_code", None)
        parts.append(type(cause).__name__ + (f"（状態 {status}）" if isinstance(status, int) else ""))
        cause = cause.__cause__
    return " ← ".join(parts) if parts else "原因の例外なし"


class EnvironmentProvisioner:
    """環境 1 つ分の資源と claudecodeui の初期設定を作り、消す。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        docker: DockerClient,
        claudecodeui: Callable[[str], ClaudecodeuiClient],
        nas: NasVolumeClient,
        skill_sets: SkillSetService,
        shares: ShareService,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        app_folder: Optional[AppFolder] = None,
    ) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            settings: 基盤の設定。
            docker: Docker の連携ライブラリ。
            claudecodeui: 接続先の URL から claudecodeui の連携ライブラリを作る関数。
            nas: NAS の連携ライブラリ。
            skill_sets: セットの処理。
            shares: SMB サーバーの操作。
            sleep: 待つ関数。テストで差し替える。
            clock: 経過時間を測る時計。テストで差し替える。
            app_folder: 作業フォルダの場所と ``git`` の実行。空なら設定と Docker の連携ライブラリから作る。
        """
        self._sessions = sessions
        self._settings = settings
        self._docker = docker
        self._claudecodeui = claudecodeui
        self._nas = nas
        self._skill_sets = skill_sets
        self._shares = shares
        self._sleep = sleep
        self._clock = clock
        self._app_folder = app_folder or AppFolder(settings, docker)

    # ---- 場所と名前 ----

    def state_dir(self, environment_id: int) -> str:
        """環境の状態のフォルダの場所（基盤から見た場所）。"""
        return os.path.join(self._settings.env_state_dir, str(environment_id))

    def ui_url(self, environment_id: int) -> str:
        """基盤から環境の中の claudecodeui に届く URL。"""
        return f"http://{self._settings.environment_container(environment_id)}:{ENVIRONMENT_UI_PORT}"

    def _update(self, environment_id: int, **values: Any) -> None:
        with session_scope(self._sessions) as db:
            db.execute(update(Environment).where(Environment.id == environment_id).values(**values))

    # ---- 用意の実行 ----

    def run_provisioning(
        self,
        environment_id: int,
        first: bool,
        obsolete_volumes: Sequence[str] = (),
        ui_language: str = DEFAULT_UI_LANGUAGE,
        repository_url: str = "",
        set_names: Sequence[str] = (),
    ) -> None:
        """環境の用意を実行する（作成、再開、作り直しに共通）。

        終わったら状態を稼働中にする。セットの取得、セットのリポジトリの形の検査、スキルの名前の重複の検査、
        コンテナの起動、claudecodeui の起動、リポジトリの clone に失敗したら、状態をエラーにして理由を記録する。
        NAS、入れ子の Docker、プロジェクトの登録の失敗は警告にとどめる。初回の作成では、作業フォルダと
        worktree のフォルダを作り、選んだセットがあれば、セットの処理に取得と検査と配置を頼み、取り込んだ版を
        環境に入れたセットの行に書く。コンテナを作るたびに、共通のスキルをスキルの置き方で置き直す。
        リポジトリの URL があれば claudecodeui の起動を待ったあとに作業フォルダへ clone する。claudecodeui に
        利用者を登録したあと、画面の言語を書き込み（失敗しても動作ログに出すだけで続ける）、作業フォルダを
        プロジェクトとして登録する。会話は始めない。持ち主の接続設定の Git の値は、接続設定の Git の値の
        読み取りで決めてから、コンテナの指定とリポジトリの clone に渡す。

        Args:
            environment_id: 環境の番号。
            first: 初回の作成なら True。再開と作り直しなら False。
            obsolete_volumes: 古いコンテナを消したあとに消す、使わなくなった NAS の保存領域の名前。
            ui_language: 環境の画面の言語（claudecodeui の言語の値）。初回の作成でだけ使う。
            repository_url: 作業フォルダへ clone するリポジトリの URL（検査済み）。空なら clone しない。
                初回の作成でだけ使う。
            set_names: 選んだセットの名前の一覧（設定ファイルの順）。初回の作成でだけ使う。
        """
        try:
            warnings = self._provision(environment_id, first, obsolete_volumes, ui_language, repository_url, set_names)
        except DomainError as error:
            logger.error(
                "環境 %d の用意に失敗しました: %s（手順: %s、原因: %s）",
                environment_id,
                error.message,
                getattr(error, "step", "") or "不明",
                _describe_cause(error),
            )
            self._update(environment_id, state="error", error_message=error.message)
            return
        except Exception as error:  # 想定していないエラーでも、環境を作成中のまま残さない
            logger.error("環境 %d の用意に失敗しました: %s", environment_id, type(error).__name__)
            self._update(environment_id, state="error", error_message=START_FAILED)
            return
        self._update(environment_id, state="running", error_message=None, **warnings)
        logger.info("環境 %d を稼働中にしました", environment_id)

    def _provision(
        self,
        environment_id: int,
        first: bool,
        obsolete_volumes: Sequence[str],
        ui_language: str,
        repository_url: str,
        set_names: Sequence[str],
    ) -> dict[str, Any]:
        settings = self._settings
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                raise _failure(START_FAILED, "環境の読み込み")
            owner_username = environment.owner.username
            environment_name = environment.name
            subnet_index = environment.subnet_index
            connection = db.get(ConnectionSettings, environment.owner_id)
            connection_values: dict[str, Any] = (
                {column.name: getattr(connection, column.name) for column in ConnectionSettings.__table__.columns}
                if connection is not None
                else {}
            )
            if connection is not None:
                # Git の値は接続設定の Git の値の読み取りで決める（GitHub なら github.com、トークンが無ければ空）
                git = read_git_connection(connection)
                connection_values.update(
                    {
                        "git_kind": git["kind"] or None,
                        "git_host": git["host"],
                        "git_token": git["token"],
                        "git_user_name": git["user_name"],
                        "git_user_email": git["user_email"],
                    }
                )
            internal_token = environment.internal_token
            mounts = [(m.id, m.nas_path, m.target_path, m.read_only) for m in environment.nas_mounts]

        container = settings.environment_container(environment_id)
        network = settings.environment_network(environment_id)
        home_dir = os.path.join(self.state_dir(environment_id), "home")
        docker_dir = os.path.join(self.state_dir(environment_id), "docker")

        if first:
            self.prepare_app_folders(environment_id)
            for path in (home_dir, docker_dir):
                os.makedirs(path, exist_ok=True)
            chown_tree(home_dir)
            if set_names:
                try:
                    versions = self._skill_sets.apply_skill_sets(set_names, home_dir, self.common_skill_names())
                except OSError as error:
                    raise _failure(START_FAILED, "セットのスキルの配置") from error
                self._record_set_versions(environment_id, versions)
            try:
                self._docker.create_network(network, settings.subnet_for(subnet_index))
                self.connect_core(environment_id)
            except DockerError as error:
                raise _failure(START_FAILED, "ネットワークの作成") from error
            self._shares.add_share(environment_id)
        else:
            try:
                self._docker.remove_container(container)
                self._docker.create_network(network, settings.subnet_for(subnet_index))
                self.connect_core(environment_id)
            except DockerError as error:
                raise _failure(START_FAILED, "古いコンテナの削除とネットワークの用意") from error
            for volume in obsolete_volumes:
                try:
                    self._nas.remove_volume(volume)
                except NasError:
                    logger.error("使わなくなった NAS の保存領域を消せませんでした")

        self._place_common_skills(home_dir)
        self._write_permission_default(home_dir)

        mount_specs, nas_failed = prepare_nas_mount_specs(
            self._nas,
            settings.nas_configured,
            mounts,
            lambda mount_id: settings.nas_volume(environment_id, mount_id),
        )
        spec = self.build_container_spec(
            environment_id, internal_token, connection_values, mount_specs, environment_name=environment_name
        )
        try:
            self._docker.create_container(spec)
            self._docker.start_container(container)
        except DockerError as error:
            raise _failure(START_FAILED, "コンテナの作成と起動") from error

        client = self._claudecodeui(self.ui_url(environment_id))
        status = self._wait_for_ui(client)
        docker_failed = not self._nested_docker_started(container)
        if docker_failed:
            logger.error("環境 %d の入れ子の Docker を起動できませんでした", environment_id)
        if nas_failed:
            logger.error("環境 %d の NAS に接続できませんでした", environment_id)

        warnings: dict[str, Any] = {}
        if first:
            if repository_url:
                self.clone_repository(environment_id, environment_name, repository_url, connection_values)
            password = secrets.token_urlsafe(24)
            self._update(environment_id, ui_password=password)
            token = self._register_ui_user(environment_id, client, status, owner_username, password)
            self.write_ui_language(environment_id, client, token, ui_language)
            warnings["warning_project"] = not self.register_project(environment_id, environment_name, client, token)

        warnings.update(
            {
                "warning_nas": nas_failed,
                "warning_docker": docker_failed,
            }
        )
        return warnings

    def _record_set_versions(self, environment_id: int, versions: dict[str, str]) -> None:
        """環境に入れたセットの行の版を、セットごとに取り込んだコミットの識別子に書き換える（1 つのトランザクション）。"""
        try:
            with session_scope(self._sessions) as db:
                for set_name, version in versions.items():
                    db.execute(
                        update(EnvironmentSkillSet)
                        .where(
                            EnvironmentSkillSet.environment_id == environment_id,
                            EnvironmentSkillSet.set_name == set_name,
                        )
                        .values(set_version=version)
                    )
        except Exception as error:
            raise _failure(START_FAILED, "取り込んだセットの版の記録") from error

    def common_skill_names(self) -> list[str]:
        """基盤のイメージに入っている共通のスキルの名前（共通のスキルのフォルダの中のフォルダの名前）を返す。"""
        source = self._settings.common_skills_dir
        if not os.path.isdir(source):
            return []
        return sorted(name for name in os.listdir(source) if os.path.isdir(os.path.join(source, name)))

    def prepare_app_folders(self, environment_id: int) -> None:
        """作業フォルダの保存領域に、その環境の作業フォルダと worktree のフォルダを作る。

        ``環境の番号/app/`` と ``環境の番号/worktrees/`` を作り、持ち主を環境の利用者（1000）にする。中は空のまま。

        Args:
            environment_id: 環境の番号。
        """
        for path in (self._app_folder.host_app_dir(environment_id), self._app_folder.host_worktrees_dir(environment_id)):
            os.makedirs(path, exist_ok=True)
        chown_tree(self._app_folder.host_environment_dir(environment_id))

    def clone_repository(
        self, environment_id: int, environment_name: str, repository_url: str, connection: dict[str, Any]
    ) -> None:
        """環境の中で、環境の利用者として、リポジトリを作業フォルダへ clone する（最長 10 分）。

        URL が ``http://`` か ``https://`` でホストが接続設定の Git のホストと同じなら、アクセストークンを
        HTTP のヘッダーとして、その 1 回の ``git`` の実行の環境変数にだけ渡す。失敗したら、作業フォルダの中身を
        すべて消し（フォルダは残す）、理由を持つ用意の失敗のエラーにする。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            repository_url: clone するリポジトリの URL（検査済み）。
            connection: 持ち主の接続設定（カラムの名前と値）。

        Raises:
            DomainError: clone に失敗したとき（理由は「リポジトリを clone できませんでした: 」に続く文言）。
        """
        environment = build_git_token_environment(
            repository_url, connection.get("git_host"), connection.get("git_token")
        )
        logger.info("環境 %d の作業フォルダへ clone します: %s", environment_id, repository_url)
        result = self._app_folder.run_git(
            environment_id,
            environment_name,
            ["clone", "--", repository_url, self._app_folder.app_dir(environment_name)],
            environment=environment,
            timeout=CLONE_TIMEOUT_SECONDS,
            kill_after=CLONE_KILL_AFTER_SECONDS,
        )
        if result.exit_code == 0:
            logger.info("環境 %d の作業フォルダへ clone しました", environment_id)
            return
        reason = describe_clone_failure(result.exit_code, result.output)
        logger.error(
            "環境 %d のリポジトリを clone できませんでした（URL %s、終了コード %d）: %s",
            environment_id,
            repository_url,
            result.exit_code,
            reason,
        )
        self._clear_app_folder(environment_id)
        raise _failure(CLONE_FAILED + reason, "リポジトリの clone")

    def _clear_app_folder(self, environment_id: int) -> None:
        """作業フォルダの中身をすべて消す（フォルダは残す）。"""
        app_dir = self._app_folder.host_app_dir(environment_id)
        if not os.path.isdir(app_dir):
            return
        for name in os.listdir(app_dir):
            path = os.path.join(app_dir, name)
            try:
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
            except OSError:
                logger.error("環境 %d の作業フォルダの中身を消せませんでした", environment_id)

    def register_project(
        self, environment_id: int, environment_name: str, client: ClaudecodeuiClient, token: str
    ) -> bool:
        """作業フォルダを claudecodeui のプロジェクトとして登録する（表示の名前は環境の名前）。

        失敗したら動作ログに出すだけで続ける。

        Args:
            environment_id: 環境の番号（ログ用）。
            environment_name: 環境の名前。
            client: 環境の中の claudecodeui の連携ライブラリ。
            token: 画面のトークン。

        Returns:
            登録できたら True。
        """
        try:
            client.create_project(token, self._app_folder.app_dir(environment_name), environment_name)
        except ClaudecodeuiError as error:
            logger.error(
                "環境 %d の作業フォルダを claudecodeui のプロジェクトとして登録できませんでした: %s",
                environment_id,
                type(error).__name__,
            )
            return False
        return True

    def write_ui_language(
        self, environment_id: int, client: ClaudecodeuiClient, token: str, ui_language: str
    ) -> bool:
        """claudecodeui の利用者の設定の言語を書き換える。失敗したら動作ログに出すだけで続ける。

        Args:
            environment_id: 環境の番号（ログ用）。
            client: 環境の中の claudecodeui の連携ライブラリ。
            token: 画面のトークン。
            ui_language: 書き込む言語（claudecodeui の言語の値）。

        Returns:
            書き込めたら True。
        """
        try:
            client.update_user_preferences(token, {"userLanguage": ui_language})
        except ClaudecodeuiError as error:
            logger.error("環境 %d の画面の言語を書き込めませんでした: %s", environment_id, type(error).__name__)
            return False
        return True

    def read_ui_language(self, environment_id: int) -> str:
        """環境の画面（claudecodeui）の言語を読む。

        記録してあるパスワードで環境の claudecodeui にログインし、利用者の設定の言語を読む。

        Args:
            environment_id: 環境の番号。

        Returns:
            claudecodeui の言語の値。設定が無い、一覧に無い、読めなかったときは ``en``。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None or not environment.ui_password:
                return DEFAULT_UI_LANGUAGE
            username = environment.owner.username
            password = environment.ui_password
        client = self._claudecodeui(self.ui_url(environment_id))
        try:
            token = client.login(username, password)
            preferences = client.get_user_preferences(token)
        except ClaudecodeuiError as error:
            logger.error("環境 %d の画面の言語を読めませんでした: %s", environment_id, type(error).__name__)
            return DEFAULT_UI_LANGUAGE
        return normalize_ui_language(preferences.get("userLanguage"))

    def connect_core(self, environment_id: int) -> None:
        """Caddy と基盤を、環境専用のネットワークにつなぐ。すでにつながっていれば何もしない。"""
        network = self._settings.environment_network(environment_id)
        self._docker.connect_network(network, self._settings.container_name("caddy"))
        self._docker.connect_network(network, self._settings.container_name("applab"), aliases=[INTERNAL_ALIAS])

    def _place_common_skills(self, home_dir: str) -> None:
        """基盤のイメージに入っている共通のスキルを、スキルの置き方で、環境の利用者の ``~/.agents/skills/`` に置き、
        ``~/.claude/skills/`` からリンクする。置き換えるのは共通のスキルと同じ名前のものだけ。"""
        source = self._settings.common_skills_dir
        for name in self.common_skill_names():
            place_skill_for_agent_tools(os.path.join(source, name), name, home_dir)

    def _write_permission_default(self, home_dir: str) -> None:
        """利用者の Claude Code の設定の、権限の扱いの既定だけを書き換える。ほかの項目は残す。"""
        claude_dir = os.path.join(home_dir, ".claude")
        if not os.path.isdir(claude_dir):
            os.makedirs(claude_dir, exist_ok=True)
            try:
                os.chown(claude_dir, ENVIRONMENT_UID, ENVIRONMENT_UID)
            except PermissionError:
                pass
        path = os.path.join(claude_dir, "settings.json")
        content: dict[str, Any] = {}
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    content = loaded
            except (OSError, ValueError):
                content = {}
        permissions = content.get("permissions")
        if not isinstance(permissions, dict):
            permissions = {}
        permissions["defaultMode"] = self._settings.default_permission_mode
        content["permissions"] = permissions
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        try:
            os.chown(path, ENVIRONMENT_UID, ENVIRONMENT_UID)
        except PermissionError:
            pass

    def build_container_spec(
        self,
        environment_id: int,
        internal_token: str,
        connection: dict[str, Any],
        nas_mounts: Sequence[dict[str, Any]] = (),
        environment_name: Optional[str] = None,
    ) -> ContainerSpec:
        """環境のコンテナの指定を組み立てる。

        特権を与え、サーバーの Docker のソケットは渡さない。保存領域は、その環境のフォルダだけをマウントする
        （作業フォルダの保存領域の ``環境の番号/app`` を ``/workspace/<環境の名前>`` に、``環境の番号/worktrees`` を
        ``/workspace/<環境の名前>-worktrees`` に）。NAS の部署共通アカウントは渡さない。作業フォルダの場所
        （``APPLAB_APP_DIR``）と、本番の調査の中継の URL（``APPLAB_RELAY_URL``）を渡す。AI の接続方式が
        「接続先を指定」のときは、AI の接続先に加えて ``CLAUDE_CODE_AUTO_MODE_SERVER=0`` を渡し、自動モードの判定に
        Claude Code 自身の判定を使わせる。

        Args:
            environment_id: 環境の番号。
            internal_token: 環境の合言葉。
            connection: 持ち主の接続設定（カラムの名前と値）。
            nas_mounts: NAS のマウントの指定。
            environment_name: 環境の名前。空なら DB から読む。

        Returns:
            コンテナの作成の指定。
        """
        settings = self._settings
        with session_scope(self._sessions) as db:
            row = db.get(Environment, environment_id)
            subnet = settings.subnet_for(row.subnet_index) if row is not None else ""
            if environment_name is None:
                environment_name = row.name if row is not None else ""
        app_dir = self._app_folder.app_dir(environment_name)
        environment = {
            "APPLAB_ENV_SUBNET": subnet,
            "APPLAB_INTERNAL_URL": settings.internal_url,
            "APPLAB_ENV_TOKEN": internal_token,
            "APPLAB_PUBLIC_URL": settings.base_url,
            "APPLAB_RELAY_URL": f"tcp://{INTERNAL_ALIAS}:{RELAY_PORT}",
            "APPLAB_APP_DIR": app_dir,
        }
        if connection.get("ai_mode") == "endpoint":
            environment["ANTHROPIC_BASE_URL"] = connection.get("ai_base_url") or ""
            environment["ANTHROPIC_AUTH_TOKEN"] = connection.get("ai_key") or ""
            environment["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
            environment["CLAUDE_CODE_AUTO_MODE_SERVER"] = "0"
            if connection.get("ai_model"):
                # claudecodeui の会話は Claude Code に既定のモデル（Claude のモデル名に読み替わる）を渡すので、
                # 既定のモデルを差し替える 3 つも登録したモデル名にする
                for name in MODEL_ENVIRONMENT_VARIABLES:
                    environment[name] = connection["ai_model"]
        if connection.get("git_kind"):
            environment["GIT_KIND"] = connection["git_kind"]
            environment["GIT_HOST"] = connection.get("git_host") or ""
            environment["GIT_TOKEN"] = connection.get("git_token") or ""
            environment["GIT_USER_NAME"] = connection.get("git_user_name") or ""
            environment["GIT_USER_EMAIL"] = connection.get("git_user_email") or ""

        def volume(source: str, subpath: str, target: str) -> dict[str, Any]:
            return {"Type": "volume", "Source": source, "Target": target, "VolumeOptions": {"Subpath": subpath}}

        mounts = [
            volume(settings.workspaces_volume, f"{environment_id}/{APP_FOLDER_NAME}", app_dir),
            volume(
                settings.workspaces_volume,
                f"{environment_id}/{WORKTREES_FOLDER_NAME}",
                self._app_folder.worktrees_dir(environment_name),
            ),
            volume(settings.env_state_volume, f"{environment_id}/home", "/home/node"),
            volume(settings.env_state_volume, f"{environment_id}/docker", "/var/lib/docker"),
        ]
        mounts.extend(nas_mounts)
        return ContainerSpec(
            image=settings.environment_image,
            name=settings.environment_container(environment_id),
            environment=environment,
            mounts=mounts,
            network=settings.environment_network(environment_id),
            privileged=True,
            mem_limit=settings.environment_memory,
            nano_cpus=int(settings.environment_cpus * 1_000_000_000),
            restart_policy="unless-stopped",
            extra_hosts={"host.docker.internal": "host-gateway"},
            hostname=f"env-{environment_id}",
        )

    def _register_ui_user(
        self, environment_id: int, client: ClaudecodeuiClient, status: dict[str, Any], username: str, password: str
    ) -> str:
        """claudecodeui に環境の持ち主を登録し（登録が要らなければログインし）、初回の案内を完了にする。

        登録かログインか初回の案内の完了が失敗したら、UI_REGISTER_RETRY_SECONDS 秒待って、認証の状態の取得から
        1 回だけやり直す（1 回目の登録が claudecodeui の中では済んでいて応答だけが届かなかったときは、2 回目は
        登録が要らないと返るのでログインになる）。2 回目も失敗したら、環境を起動できなかったことにする。

        Returns:
            画面のトークン。
        """
        for attempt in range(1, UI_REGISTER_ATTEMPTS + 1):
            try:
                if attempt > 1:
                    status = client.get_auth_status()
                if status.get("needsSetup", True):
                    token = client.register_user(username, password)
                else:
                    token = client.login(username, password)
                client.complete_onboarding(token)
                return token
            except ClaudecodeuiError as error:
                if attempt == UI_REGISTER_ATTEMPTS:
                    raise _failure(START_FAILED, "claudecodeui への利用者の登録") from error
                logger.info(
                    "環境 %d の claudecodeui への利用者の登録に失敗したので、%d 秒待ってやり直します: %s",
                    environment_id,
                    UI_REGISTER_RETRY_SECONDS,
                    type(error.__cause__ or error).__name__,
                )
                self._sleep(UI_REGISTER_RETRY_SECONDS)
        raise AssertionError("ここには来ない")

    def _wait_for_ui(self, client: ClaudecodeuiClient) -> dict[str, Any]:
        """claudecodeui の起動を待つ（最長 120 秒）。"""
        deadline = self._clock() + UI_WAIT_SECONDS
        while True:
            try:
                return client.get_auth_status()
            except ClaudecodeuiError as error:
                if self._clock() >= deadline:
                    raise _failure(START_FAILED, "claudecodeui の起動待ち") from error
            self._sleep(2)

    def _nested_docker_started(self, container: str) -> bool:
        """環境の起動スクリプトが書いた、入れ子の Docker の起動の結果を読む。"""
        try:
            result = self._docker.exec_in_container(container, ["cat", DOCKER_STATUS_FILE])
        except DockerError:
            return False
        return result.exit_code == 0 and result.output.strip() == "ok"

    # ---- 停止、起動、確認、片付け ----

    def stop_container(self, environment_id: int) -> None:
        """環境のコンテナを止める。コンテナ、ネットワーク、フォルダは残す。"""
        self._docker.stop_container(self._settings.environment_container(environment_id), timeout=STOP_WAIT_SECONDS)

    def ensure_running(self, environment_id: int) -> bool:
        """環境のコンテナが動いていることを確かめ、止まっていれば起動する。

        Returns:
            動いている（起動できた）なら True。コンテナが無いか、起動できなければ False。
        """
        container = self._settings.environment_container(environment_id)
        try:
            state = self._docker.inspect_container(container)
            if state is None:
                return False
            if state != "running":
                self._docker.start_container(container)
            return True
        except DockerError:
            return False

    def check_unsaved_changes(self, environment_id: int) -> str:
        """環境のイメージに入れた確認用のスクリプトを、環境の利用者として、コンテナの中で実行する。

        引数に作業フォルダ（``/workspace/<環境の名前>``）と worktree のフォルダ
        （``/workspace/<環境の名前>-worktrees``）を付ける。

        Args:
            environment_id: 稼働中の環境の番号。

        Returns:
            ``unsaved``（Git に保管していない変更がある）、``clean``（無い）、``unknown``（調べられない）。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                return "unknown"
            name = environment.name
        command = [UNSAVED_CHECK_COMMAND, self._app_folder.app_dir(name), self._app_folder.worktrees_dir(name)]
        try:
            result = self._docker.exec_in_container(
                self._settings.environment_container(environment_id), command, user=ENVIRONMENT_USER
            )
        except DockerError:
            return "unknown"
        lines = [line.strip() for line in result.output.splitlines() if line.strip()]
        answer = lines[-1] if lines else ""
        return answer if result.exit_code == 0 and answer in ("unsaved", "clean") else "unknown"

    def teardown(self, environment_id: int, nas_volumes: Sequence[str]) -> None:
        """環境の資源を消す。どの手順も、対象が無ければ何もしない。

        コンテナ、NAS のマウントの保存領域、ネットワーク、SMB サーバーの共有、保存領域の中のフォルダの順に消す。

        Args:
            environment_id: 環境の番号。
            nas_volumes: その環境の NAS のマウントの保存領域の名前。
        """
        settings = self._settings
        network = settings.environment_network(environment_id)
        self._docker.remove_container(settings.environment_container(environment_id))
        for volume in nas_volumes:
            self._nas.remove_volume(volume)
        self._docker.disconnect_network(network, settings.container_name("caddy"))
        self._docker.disconnect_network(network, settings.container_name("applab"))
        self._docker.remove_network(network)
        self._shares.remove_share(environment_id)
        for path in (self._app_folder.host_environment_dir(environment_id), self.state_dir(environment_id)):
            if os.path.isdir(path):
                shutil.rmtree(path)
