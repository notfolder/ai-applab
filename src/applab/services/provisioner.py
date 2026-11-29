"""環境の資源の用意と片付け。

環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）と claudecodeui の初期設定を作り、消す。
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
from git_repository_client import GitError
from nas_volume_client import NasError, NasVolumeClient
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import ENVIRONMENT_UI_PORT, ENVIRONMENT_UID, INTERNAL_ALIAS, Settings
from applab.database import session_scope
from applab.errors import DomainError
from applab.models import ConnectionSettings, Environment
from applab.services.shares import ShareService
from applab.services.skill_sets import SkillSetService, chown_tree
from applab.services.ui_language import DEFAULT_UI_LANGUAGE, normalize_ui_language

logger = logging.getLogger("applab.provisioner")

SET_FAILED = "セットを取得できませんでした"
START_FAILED = "環境を起動できませんでした"
UI_WAIT_SECONDS = 120
FIRST_CONVERSATION_SECONDS = 120
FIRST_CONVERSATION_ATTEMPTS = 3
FIRST_CONVERSATION_RETRY_WAIT = 5
STOP_WAIT_SECONDS = 20
DOCKER_STATUS_FILE = "/run/applab/docker-status"
UNSAVED_CHECK_COMMAND = "applab-check-unsaved"
ENVIRONMENT_USER = "node"
WORKSPACE_PATH = "/workspace"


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

    # ---- 場所と名前 ----

    def workspace_dir(self, environment_id: int) -> str:
        """作業フォルダの場所（基盤から見た場所）。"""
        return os.path.join(self._settings.workspaces_dir, str(environment_id))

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
    ) -> None:
        """環境の用意を実行する（作成、再開、作り直しに共通）。

        終わったら状態を稼働中にする。セットの取得、コンテナの起動、claudecodeui の起動に失敗したら、
        状態をエラーにして理由を記録する。NAS、入れ子の Docker、最初の会話の失敗は警告にとどめる。
        初回の作成では、claudecodeui に利用者を登録したあと、最初の会話の前に画面の言語を書き込む
        （失敗しても動作ログに出すだけで続ける）。

        Args:
            environment_id: 環境の番号。
            first: 初回の作成なら True。再開と作り直しなら False。
            obsolete_volumes: 古いコンテナを消したあとに消す、使わなくなった NAS の保存領域の名前。
            ui_language: 環境の画面の言語（claudecodeui の言語の値）。初回の作成でだけ使う。
        """
        try:
            warnings = self._provision(environment_id, first, obsolete_volumes, ui_language)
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
        self, environment_id: int, first: bool, obsolete_volumes: Sequence[str], ui_language: str
    ) -> dict[str, bool]:
        settings = self._settings
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                raise _failure(START_FAILED, "環境の読み込み")
            owner_username = environment.owner.username
            set_name = environment.set_name
            subnet_index = environment.subnet_index
            had_first_warning = environment.warning_first_conversation
            connection = db.get(ConnectionSettings, environment.owner_id)
            connection_values = (
                {column.name: getattr(connection, column.name) for column in ConnectionSettings.__table__.columns}
                if connection is not None
                else {}
            )
            internal_token = environment.internal_token
            mounts = [(m.id, m.nas_path, m.target_path, m.read_only) for m in environment.nas_mounts]

        container = settings.environment_container(environment_id)
        network = settings.environment_network(environment_id)
        workspace_dir = self.workspace_dir(environment_id)
        home_dir = os.path.join(self.state_dir(environment_id), "home")
        docker_dir = os.path.join(self.state_dir(environment_id), "docker")
        first_prompt: Optional[str] = None

        if first:
            for path in (workspace_dir, home_dir, docker_dir):
                os.makedirs(path, exist_ok=True)
            chown_tree(workspace_dir)
            chown_tree(home_dir)
            if set_name:
                entry = settings.find_skill_set(set_name)
                if entry is None:
                    raise _failure(SET_FAILED, "セットの定義の確認")
                try:
                    version, first_prompt = self._skill_sets.apply_skill_set(entry, home_dir)
                except (GitError, OSError) as error:
                    raise _failure(SET_FAILED, "セットの取得と配置") from error
                self._update(environment_id, set_version=version)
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

        mount_specs, nas_failed = self._prepare_nas_mounts(environment_id, mounts)
        spec = self.build_container_spec(environment_id, internal_token, connection_values, mount_specs)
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

        first_conversation_failed = had_first_warning
        if first:
            first_conversation_failed = False
            password = secrets.token_urlsafe(24)
            self._update(environment_id, ui_password=password)
            try:
                if status.get("needsSetup", True):
                    token = client.register_user(owner_username, password)
                else:
                    token = client.login(owner_username, password)
                client.complete_onboarding(token)
            except ClaudecodeuiError as error:
                raise _failure(START_FAILED, "claudecodeui への利用者の登録") from error
            self.write_ui_language(environment_id, client, token, ui_language)
            if first_prompt:
                try:
                    model = connection_values.get("ai_model") if connection_values.get("ai_mode") == "endpoint" else None
                    self.start_first_conversation(client, token, first_prompt, model=model or None)
                except ClaudecodeuiError as error:
                    logger.error("環境 %d の最初の会話を開始できませんでした: %s", environment_id, type(error).__name__)
                    first_conversation_failed = True

        return {
            "warning_first_conversation": first_conversation_failed,
            "warning_nas": nas_failed,
            "warning_docker": docker_failed,
        }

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
        """基盤のイメージに入っている共通のスキルを、環境の利用者の設定フォルダへ複製する。"""
        source = self._settings.common_skills_dir
        target = os.path.join(home_dir, ".claude", "skills")
        os.makedirs(target, exist_ok=True)
        if os.path.isdir(source):
            shutil.copytree(source, target, dirs_exist_ok=True)
        chown_tree(os.path.join(home_dir, ".claude"))

    def _write_permission_default(self, home_dir: str) -> None:
        """利用者の設定の、権限の扱いの既定だけを書き換える。セットが置いたフックの設定は残す。"""
        path = os.path.join(home_dir, ".claude", "settings.json")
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

    def _prepare_nas_mounts(
        self, environment_id: int, mounts: Sequence[tuple[int, str, str, bool]]
    ) -> tuple[list[dict[str, Any]], bool]:
        """NAS のマウントごとに保存領域を作り直し、接続できるかを確かめる。

        接続できないマウント先は、書き込みできない空のフォルダにする。
        """
        specs: list[dict[str, Any]] = []
        failed = False
        for mount_id, nas_path, target_path, read_only in mounts:
            volume = self._settings.nas_volume(environment_id, mount_id)
            connected = False
            if self._settings.nas_configured:
                try:
                    self._nas.remove_volume(volume)
                    self._nas.create_volume(volume, nas_path)
                    connected = self._nas.probe_volume(volume)
                except NasError:
                    connected = False
            if connected:
                specs.append({"Type": "volume", "Source": volume, "Target": target_path, "ReadOnly": bool(read_only)})
            else:
                failed = True
                specs.append({"Type": "tmpfs", "Target": target_path, "ReadOnly": True})
        return specs, failed

    def build_container_spec(
        self,
        environment_id: int,
        internal_token: str,
        connection: dict[str, Any],
        nas_mounts: Sequence[dict[str, Any]] = (),
    ) -> ContainerSpec:
        """環境のコンテナの指定を組み立てる。

        特権を与え、サーバーの Docker のソケットは渡さない。保存領域は、その環境のフォルダだけをマウントする。
        NAS の部署共通アカウントは渡さない。

        Args:
            environment_id: 環境の番号。
            internal_token: 環境の合言葉。
            connection: 持ち主の接続設定（カラムの名前と値）。
            nas_mounts: NAS のマウントの指定。

        Returns:
            コンテナの作成の指定。
        """
        settings = self._settings
        with session_scope(self._sessions) as db:
            row = db.get(Environment, environment_id)
            subnet = settings.subnet_for(row.subnet_index) if row is not None else ""
        environment = {
            "APPLAB_ENV_SUBNET": subnet,
            "APPLAB_INTERNAL_URL": settings.internal_url,
            "APPLAB_ENV_TOKEN": internal_token,
            "APPLAB_PUBLIC_URL": settings.base_url,
        }
        if connection.get("ai_mode") == "endpoint":
            environment["ANTHROPIC_BASE_URL"] = connection.get("ai_base_url") or ""
            environment["ANTHROPIC_AUTH_TOKEN"] = connection.get("ai_key") or ""
            environment["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
            if connection.get("ai_model"):
                environment["ANTHROPIC_MODEL"] = connection["ai_model"]
        if connection.get("git_kind"):
            environment["GIT_KIND"] = connection["git_kind"]
            environment["GIT_HOST"] = connection.get("git_host") or ""
            environment["GIT_TOKEN"] = connection.get("git_token") or ""
            environment["GIT_USER_NAME"] = connection.get("git_user_name") or ""
            environment["GIT_USER_EMAIL"] = connection.get("git_user_email") or ""

        def volume(source: str, subpath: str, target: str) -> dict[str, Any]:
            return {"Type": "volume", "Source": source, "Target": target, "VolumeOptions": {"Subpath": subpath}}

        mounts = [
            volume(settings.workspaces_volume, str(environment_id), WORKSPACE_PATH),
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

    def start_first_conversation(
        self, client: ClaudecodeuiClient, token: str, prompt: str, model: Optional[str] = None
    ) -> str:
        """API キーを作り、計画だけの扱いで最初の会話を始める。失敗したら、最長 120 秒の範囲で 3 回まで試す。

        Args:
            client: 環境の中の claudecodeui の連携ライブラリ。
            token: 画面のトークン。
            prompt: 最初の指示文。
            model: 接続設定のモデルの名前。あれば、そのモデルで会話を始める。

        Returns:
            会話の識別子。
        """
        deadline = self._clock() + FIRST_CONVERSATION_SECONDS
        attempt = 0
        while True:
            attempt += 1
            remaining = max(1.0, deadline - self._clock())
            try:
                api_key = client.create_api_key(token, "applab-first-conversation")
                return client.start_conversation(
                    api_key, WORKSPACE_PATH, prompt, permission_mode="plan", timeout=remaining, model=model
                )
            except ClaudecodeuiError:
                # 起動した直後の claudecodeui は、会話の開始に一度失敗することがある。時間の範囲の中でやり直す
                if attempt >= FIRST_CONVERSATION_ATTEMPTS or self._clock() + FIRST_CONVERSATION_RETRY_WAIT >= deadline:
                    raise
            self._sleep(FIRST_CONVERSATION_RETRY_WAIT)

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
        """環境のイメージに入れた確認用のスクリプトを、コンテナの中で実行する。

        Args:
            environment_id: 稼働中の環境の番号。

        Returns:
            ``unsaved``（Git に保管していない変更がある）、``clean``（無い）、``unknown``（調べられない）。
        """
        try:
            result = self._docker.exec_in_container(
                self._settings.environment_container(environment_id), [UNSAVED_CHECK_COMMAND], user=ENVIRONMENT_USER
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
        for path in (self.workspace_dir(environment_id), self.state_dir(environment_id)):
            if os.path.isdir(path):
                shutil.rmtree(path)
