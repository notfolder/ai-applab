"""環境の状態と操作。状態と排他を管理し、操作を受け付けて用意の実行に渡す。"""

import logging
import re
import secrets
import threading
import time
from typing import Any, Callable, Optional, Sequence

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import DomainError, busy, invalid, not_environment_owner
from applab.models import (
    ConnectionSettings,
    Environment,
    EnvironmentSkillSet,
    ProductionEnvironment,
    SharePermission,
    User,
)
from applab.services.app_folder import AppFolder
from applab.services.git_remote import validate_repository_url
from applab.services.provisioner import EnvironmentProvisioner
from applab.services.published_apps import app_view
from applab.services.shares import ShareService
from applab.services.skill_sets import SkillSetService
from applab.services.ui_language import DEFAULT_UI_LANGUAGE

logger = logging.getLogger("applab.environments")

NAME_PATTERN = re.compile(r"^[a-z0-9-]{3,30}$")
ALLOCATION_RETRIES = 3
DISABLE_WAIT_SECONDS = 5 * 60
RECREATE_DELAY_SECONDS = 2
REPLY_WAIT_SECONDS = 2
DELETE_FAILED = "環境を削除できませんでした"
START_FAILED = "環境を起動できませんでした"
WARNING_NAS = "NAS に接続できませんでした"
WARNING_DOCKER = "Docker を起動できませんでした"
WARNING_PROJECT = "claudecodeui にプロジェクトを登録できませんでした。環境の画面で {path} を開いてください"


def run_in_thread(job: Callable[[], None]) -> None:
    """時間のかかる処理を、基盤のプロセスの中の別スレッドで実行する。"""
    threading.Thread(target=job, daemon=True).start()


class EnvironmentService:
    """環境の状態と排他を管理し、操作を受け付けて用意の実行に渡す。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        provisioner: EnvironmentProvisioner,
        skill_sets: SkillSetService,
        spawn: Callable[[Callable[[], None]], None] = run_in_thread,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            settings: 基盤の設定。
            provisioner: 環境の資源の用意と片付け。
            skill_sets: セットの処理。
            spawn: 時間のかかる処理を裏で実行する関数。テストで差し替える。
            sleep: 待つ関数。テストで差し替える。
            clock: 経過時間を測る時計。テストで差し替える。
        """
        self._sessions = sessions
        self._settings = settings
        self._provisioner = provisioner
        self._skill_sets = skill_sets
        self.spawn = spawn
        self._sleep = sleep
        self._clock = clock

    # ---- 応答の形 ----

    def _view(self, environment: Environment) -> dict[str, Any]:
        production = environment.production
        return {
            "id": environment.id,
            "owner": environment.owner.username,
            "name": environment.name,
            "set_names": self._skill_sets.order_set_names([row.set_name for row in environment.skill_sets]),
            "state": environment.state,
            "error_message": environment.error_message,
            "busy": environment.busy_operation is not None,
            "app_count": len(environment.apps),
            "screen_port": environment.screen_port,
            "screen_url": self._settings.url_for_port(environment.screen_port) + "/",
            "production": (
                {
                    "id": production.id,
                    "state": production.state,
                    "monitoring_state": production.monitoring_state,
                    "busy": production.busy_operation is not None,
                }
                if production is not None
                else None
            ),
        }

    @staticmethod
    def validate_name(name: Any) -> str:
        """環境の名前が、半角の英小文字、数字、ハイフンで 3〜30 文字であることを確かめる。"""
        if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
            raise invalid("名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "name")
        return name

    # ---- 排他と持ち主の確認 ----

    def begin_operation(
        self, environment_id: int, operation: str, allowed_states: Sequence[str], new_state: Optional[str] = None
    ) -> None:
        """環境への操作を始める。「実行中の操作が空なら、操作の名前を書く」を 1 つの更新文で行う。

        Args:
            environment_id: 環境の番号。
            operation: 操作の名前。
            allowed_states: その操作ができる状態。
            new_state: 操作の開始と同時に変える状態。変えなければ None。

        Raises:
            DomainError: ほかの操作を実行中か、その状態でできない操作のとき（409）。
        """
        values: dict[str, Any] = {"busy_operation": operation}
        if new_state is not None:
            values["state"] = new_state
        with session_scope(self._sessions) as db:
            result = db.execute(
                update(Environment)
                .where(
                    Environment.id == environment_id,
                    Environment.busy_operation.is_(None),
                    Environment.state.in_(list(allowed_states)),
                )
                .values(**values)
            )
            if result.rowcount == 0:
                raise busy()
        logger.info("環境 %d の操作を始めます: %s", environment_id, operation)

    def end_operation(self, environment_id: int) -> None:
        """環境への操作を終える（実行中の操作の印を消す）。"""
        with session_scope(self._sessions) as db:
            db.execute(update(Environment).where(Environment.id == environment_id).values(busy_operation=None))
        logger.info("環境 %d の操作が終わりました", environment_id)

    def load_owned_environment(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """環境を読み、持ち主が呼び出した利用者であることを確かめる。

        Args:
            user_id: 呼び出した利用者の番号。
            environment_id: 環境の番号。

        Returns:
            環境。

        Raises:
            DomainError: 環境が無いか、持ち主でないとき（403）。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None or environment.owner_id != user_id:
                logger.info("権限の無い操作を断りました: 利用者 %d、環境 %d", user_id, environment_id)
                raise not_environment_owner()
            return self._view(environment)

    # ---- 作成 ----

    def remaining_count(self, user_id: int) -> int:
        """利用者が作れる環境の残りの数を返す。"""
        with session_scope(self._sessions) as db:
            count = db.scalar(select(func.count()).select_from(Environment).where(Environment.owner_id == user_id))
        return max(0, self._settings.max_environments_per_user - int(count or 0))

    def create_environment(
        self,
        user_id: int,
        name: Any,
        set_names: Any = None,
        ui_language: str = DEFAULT_UI_LANGUAGE,
        repository_url: Any = None,
    ) -> dict[str, Any]:
        """環境の作成を受け付ける。用意の処理（セットの取得と検査と配置、リポジトリの clone を含む）は裏で進む。

        名前の形式、リポジトリの URL、セットの指定（セットの選び方の検査）の順に確かめる（DB は読まない）。
        続けて、数の上限、名前の重複、画面用のポートとアドレスの区画の割り当て、環境と持ち主の共有の権限の行と、
        選んだセットごとの環境に入れたセットの行（版は ``pending``）の追加を 1 つのトランザクションで行う。
        ポートか区画が同時の作成と重なったら、割り当てからやり直す。環境の画面の言語とリポジトリの URL と
        選んだセットの名前の一覧は、環境の用意の実行に渡す。

        Args:
            user_id: 作る利用者の番号。
            name: 環境の名前。
            set_names: 選んだセットの名前の配列。無いか ``None`` ならセットを選ばない。
            ui_language: 環境の画面（claudecodeui）の言語。省けば ``en``。
            repository_url: 作業フォルダへ clone するリポジトリの URL。空なら clone しない。

        Returns:
            作成中の環境。
        """
        self.validate_name(name)
        repository = validate_repository_url(repository_url)
        chosen = self._skill_sets.validate_skill_set_selection(set_names)
        settings = self._settings
        limit = settings.max_environments_per_user
        view: Optional[dict[str, Any]] = None
        for _attempt in range(ALLOCATION_RETRIES):
            try:
                with session_scope(self._sessions) as db:
                    connection = db.get(ConnectionSettings, user_id)
                    if connection is None or not connection.ai_mode:
                        raise invalid("個人設定で AI の接続方式を選んでください", "name")
                    owned = list(db.scalars(select(Environment.name).where(Environment.owner_id == user_id)))
                    if name in owned:
                        raise invalid("その名前の環境があります", "name")
                    if len(owned) >= limit:
                        raise invalid(f"環境は {limit} つまでです。不要な環境を削除してください", "name")
                    used_ports = set(db.scalars(select(Environment.screen_port)))
                    port = next(
                        (p for p in range(settings.env_port_start, settings.env_port_end + 1) if p not in used_ports),
                        None,
                    )
                    used_subnets = set(db.scalars(select(Environment.subnet_index)))
                    subnet = next((i for i in range(settings.subnet_count) if i not in used_subnets), None)
                    if port is None or subnet is None:
                        raise invalid("環境の画面用のポートに空きがありません", "name")
                    environment = Environment(
                        owner_id=user_id,
                        name=name,
                        state="creating",
                        busy_operation="create",
                        screen_port=port,
                        subnet_index=subnet,
                        internal_token=secrets.token_urlsafe(32),
                    )
                    db.add(environment)
                    db.flush()
                    db.add(SharePermission(environment_id=environment.id, user_id=user_id, permission="write"))
                    for set_name in chosen:
                        db.add(EnvironmentSkillSet(environment_id=environment.id, set_name=set_name, set_version="pending"))
                    db.flush()
                    db.refresh(environment)
                    view = self._view(environment)
                break
            except IntegrityError:
                continue
        if view is None:
            raise busy()
        environment_id = int(view["id"])
        logger.info("環境 %d の作成を受け付けました", environment_id)
        self.spawn(
            lambda: self._provision(
                environment_id, first=True, ui_language=ui_language, repository_url=repository, set_names=chosen
            )
        )
        return view

    def _provision(
        self,
        environment_id: int,
        first: bool,
        obsolete_volumes: Sequence[str] = (),
        ui_language: str = DEFAULT_UI_LANGUAGE,
        repository_url: str = "",
        set_names: Sequence[str] = (),
    ) -> None:
        try:
            self._provisioner.run_provisioning(
                environment_id,
                first,
                obsolete_volumes,
                ui_language=ui_language,
                repository_url=repository_url,
                set_names=set_names,
            )
        finally:
            self.end_operation(environment_id)

    # ---- 一覧と詳細 ----

    def list_environments(self, user_id: int) -> list[dict[str, Any]]:
        """自分の環境の一覧を返す。環境に入れたセットのどれかに新しい版があるかの印を付ける。"""
        with session_scope(self._sessions) as db:
            rows = list(db.scalars(select(Environment).where(Environment.owner_id == user_id).order_by(Environment.id)))
            views = [(self._view(row), [(s.set_name, s.set_version) for s in row.skill_sets]) for row in rows]
        result = []
        for view, skill_sets in views:
            view["has_set_update"] = self._skill_sets.check_set_updates_of_environment(skill_sets)
            result.append(view)
        return result

    def list_all(self) -> list[dict[str, Any]]:
        """すべての利用者の環境の一覧を返す（管理用のコマンド用）。"""
        with session_scope(self._sessions) as db:
            return [self._view(row) for row in db.scalars(select(Environment).order_by(Environment.id))]

    def get_detail(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """環境の詳細（警告、公開アプリと開ける人、SMB 共有の接続先と権限、NAS のマウント）を返す。

        警告は、NAS の接続、入れ子の Docker、claudecodeui へのプロジェクトの登録の順に並べる。
        """
        self.load_owned_environment(user_id, environment_id)
        settings = self._settings
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                raise not_environment_owner()
            view = self._view(environment)
            warnings = []
            if environment.warning_nas:
                warnings.append(WARNING_NAS)
            if environment.warning_docker:
                warnings.append(WARNING_DOCKER)
            if environment.warning_project:
                warnings.append(WARNING_PROJECT.format(path=AppFolder.app_dir(environment.name)))
            share_name = ShareService.share_name(environment.owner.username, environment.name)
            view.update(
                {
                    "warnings": warnings,
                    "apps": [app_view(app, environment.owner_id, settings) for app in environment.apps],
                    "share": {
                        "name": share_name,
                        "path": f"\\\\{settings.public_host}\\{share_name}",
                        "permissions": [
                            {
                                "username": row.user.username,
                                "display_name": row.user.display_name,
                                "permission": row.permission,
                                "is_owner": row.user_id == environment.owner_id,
                            }
                            for row in sorted(environment.share_permissions, key=lambda r: r.user_id)
                        ],
                    },
                    "nas_mounts": [
                        {"nas_path": m.nas_path, "target_path": m.target_path, "read_only": m.read_only}
                        for m in environment.nas_mounts
                    ],
                    "max_apps": settings.max_published_apps_per_environment,
                }
            )
            return view

    def unsaved_changes(self, user_id: int, environment_id: int) -> str:
        """削除の前に、Git に保管していない変更があるかを調べる。稼働中でなければ調べられない。"""
        environment = self.load_owned_environment(user_id, environment_id)
        if environment["state"] != "running":
            return "unknown"
        return self._provisioner.check_unsaved_changes(environment_id)

    # ---- 停止、再開、作り直し、削除 ----

    def stop_environment(self, user_id: int, environment_id: int, reply_wait: bool = False) -> dict[str, Any]:
        """持ち主が環境を停止する（稼働中から停止中）。

        Args:
            user_id: 呼び出した利用者の番号。
            environment_id: 環境の番号。
            reply_wait: 応答を待つ指定。True なら、受け付けたあと 2 秒待ってからコンテナを止める
                （依頼したコマンドが対象の環境の中で動いているとき、応答が届く前に止めないため）。

        Returns:
            受け付けた環境。
        """
        self.load_owned_environment(user_id, environment_id)
        self._stop(environment_id, wait=False, reply_wait=reply_wait)
        return self.load_owned_environment(user_id, environment_id)

    def _stop(self, environment_id: int, wait: bool, reply_wait: bool = False) -> None:
        self.begin_operation(environment_id, "stop", ("running",))
        if wait:
            self._run_stop(environment_id)
        else:
            self.spawn(lambda: self._run_stop(environment_id, reply_wait))

    def _run_stop(self, environment_id: int, reply_wait: bool = False) -> None:
        try:
            if reply_wait:
                self._sleep(REPLY_WAIT_SECONDS)
            self._provisioner.stop_container(environment_id)
            with session_scope(self._sessions) as db:
                db.execute(update(Environment).where(Environment.id == environment_id).values(state="stopped"))
            logger.info("環境 %d を停止しました", environment_id)
        except Exception as error:
            logger.error("環境 %d を停止できませんでした: %s", environment_id, type(error).__name__)
        finally:
            self.end_operation(environment_id)

    def resume_environment(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """持ち主が環境を再開する（停止中から作成中。続けて環境の用意の実行）。"""
        self.load_owned_environment(user_id, environment_id)
        self.begin_operation(environment_id, "resume", ("stopped",), new_state="creating")
        self.spawn(lambda: self._provision(environment_id, first=False))
        return self.load_owned_environment(user_id, environment_id)

    def recreate_environment(
        self, environment_id: int, change: Optional[Callable[[Session], Sequence[str]]] = None
    ) -> None:
        """環境を作り直す（稼働中から作成中。続けて環境の用意の実行）。NAS のマウントの追加と解除から呼ぶ。

        Args:
            environment_id: 環境の番号。
            change: 操作を始めたあと、用意の前に DB に加える変更。使わなくなった NAS の保存領域の名前を返す。

        Raises:
            DomainError: ほかの操作を実行中か、稼働中でないとき（409）。
        """
        self.begin_operation(environment_id, "recreate", ("running",), new_state="creating")
        obsolete: Sequence[str] = ()
        try:
            if change is not None:
                with session_scope(self._sessions) as db:
                    obsolete = change(db)
        except Exception:
            with session_scope(self._sessions) as db:
                db.execute(
                    update(Environment)
                    .where(Environment.id == environment_id)
                    .values(state="running", busy_operation=None)
                )
            raise

        def job() -> None:
            # 依頼したコマンドに応答が届く前に、コマンドを実行しているコンテナを消さないようにする
            self._sleep(RECREATE_DELAY_SECONDS)
            self._provision(environment_id, first=False, obsolete_volumes=obsolete)

        self.spawn(job)

    def delete_environment(
        self, user_id: int, environment_id: int, confirm_name: Any, reply_wait: bool = False
    ) -> None:
        """持ち主が、名前を入力して環境を削除する。

        Args:
            user_id: 呼び出した利用者の番号。
            environment_id: 環境の番号。
            confirm_name: 確認のために入力された環境の名前。
            reply_wait: 応答を待つ指定。True なら、受け付けたあと 2 秒待ってからコンテナを消す
                （依頼したコマンドが対象の環境の中で動いているとき、応答が届く前に消さないため）。
        """
        environment = self.load_owned_environment(user_id, environment_id)
        self.require_no_production(environment_id)
        if confirm_name != environment["name"]:
            raise invalid("環境の名前が違います", "name")
        self._delete(environment_id, wait=False, reply_wait=reply_wait)

    def require_no_production(self, environment_id: int) -> None:
        """環境に本番環境が無いことを確かめる。

        Raises:
            DomainError: 本番環境があるとき（「先に本番環境を削除してください」）。
        """
        with session_scope(self._sessions) as db:
            exists = db.scalar(
                select(ProductionEnvironment.id).where(ProductionEnvironment.environment_id == environment_id)
            )
        if exists is not None:
            raise invalid("先に本番環境を削除してください", "name")

    def _delete(self, environment_id: int, wait: bool, reply_wait: bool = False) -> None:
        self.begin_operation(environment_id, "delete", ("running", "stopped", "error"))
        if wait:
            self._run_delete(environment_id)
        else:
            self.spawn(lambda: self._run_delete(environment_id, reply_wait))

    def _run_delete(self, environment_id: int, reply_wait: bool = False) -> None:
        try:
            if reply_wait:
                self._sleep(REPLY_WAIT_SECONDS)
            with session_scope(self._sessions) as db:
                environment = db.get(Environment, environment_id)
                volumes = (
                    [self._settings.nas_volume(environment_id, m.id) for m in environment.nas_mounts]
                    if environment is not None
                    else []
                )
            self._provisioner.teardown(environment_id, volumes)
            with session_scope(self._sessions) as db:
                db.execute(delete(Environment).where(Environment.id == environment_id))
            logger.info("環境 %d を削除しました", environment_id)
        except Exception as error:
            logger.error("環境 %d を削除できませんでした: %s", environment_id, type(error).__name__)
            with session_scope(self._sessions) as db:
                db.execute(
                    update(Environment)
                    .where(Environment.id == environment_id)
                    .values(state="error", error_message=DELETE_FAILED, busy_operation=None)
                )

    # ---- 管理用のコマンドから ----

    def _find_by_owner_and_name(self, owner_username: str, name: str) -> int:
        with session_scope(self._sessions) as db:
            environment_id = db.scalar(
                select(Environment.id)
                .join(User, User.id == Environment.owner_id)
                .where(User.username == owner_username, Environment.name == name)
            )
        if environment_id is None:
            raise DomainError("not_found", "その環境はありません", None, 404)
        return int(environment_id)

    def _state_of(self, environment_id: int) -> Optional[str]:
        with session_scope(self._sessions) as db:
            return db.scalar(select(Environment.state).where(Environment.id == environment_id))

    def stop_by_admin(self, owner_username: str, name: str) -> str:
        """サーバーを管理する人が、持ち主と名前を指定して環境を停止する。終わるまで待つ。

        Returns:
            停止のあとの状態。
        """
        environment_id = self._find_by_owner_and_name(owner_username, name)
        self._stop(environment_id, wait=True)
        return self._state_of(environment_id) or ""

    def delete_by_admin(self, owner_username: str, name: str) -> bool:
        """サーバーを管理する人が、持ち主と名前を指定して環境を削除する。終わるまで待つ。

        Returns:
            削除できたら True。
        """
        environment_id = self._find_by_owner_and_name(owner_username, name)
        self.require_no_production(environment_id)
        self._delete(environment_id, wait=True)
        return self._state_of(environment_id) is None

    # ---- 無効化と起動時 ----

    def stop_environments_of_user(self, user_id: int) -> None:
        """無効化された利用者の稼働中の環境を、1 つずつ停止する。

        操作を実行中の環境は、その操作が終わるのを待って（最長 5 分）から停止する。

        Args:
            user_id: 無効化された利用者の番号。
        """
        with session_scope(self._sessions) as db:
            ids = list(
                db.scalars(
                    select(Environment.id).where(
                        Environment.owner_id == user_id, Environment.state.in_(["running", "creating"])
                    )
                )
            )
        for environment_id in ids:
            deadline = self._clock() + DISABLE_WAIT_SECONDS
            while True:
                try:
                    self._stop(environment_id, wait=True)
                    break
                except DomainError:
                    if self._state_of(environment_id) not in ("running", "creating") or self._clock() >= deadline:
                        break
                    self._sleep(2)

    def reconcile_on_startup(self) -> None:
        """基盤の起動のとき、環境の状態と Docker の資源を合わせる。

        実行中の操作が残っている環境は、状態をエラーにして操作の印を消す。稼働中の環境のコンテナが
        止まっていれば起動し、できなければエラーにする。Caddy と基盤を各環境のネットワークにつなぎ直す。
        """
        with session_scope(self._sessions) as db:
            for environment in db.scalars(select(Environment).where(Environment.busy_operation.is_not(None))):
                logger.error("環境 %d は操作の途中で止まっていました", environment.id)
                environment.error_message = DELETE_FAILED if environment.busy_operation == "delete" else START_FAILED
                environment.state = "error"
                environment.busy_operation = None
        with session_scope(self._sessions) as db:
            environments = [(e.id, e.state) for e in db.scalars(select(Environment))]
        for environment_id, state in environments:
            try:
                self._provisioner.connect_core(environment_id)
            except Exception as error:
                logger.info("環境 %d のネットワークにつなげませんでした: %s", environment_id, type(error).__name__)
            if state == "running" and not self._provisioner.ensure_running(environment_id):
                logger.error("環境 %d のコンテナを起動できませんでした", environment_id)
                with session_scope(self._sessions) as db:
                    db.execute(
                        update(Environment)
                        .where(Environment.id == environment_id)
                        .values(state="error", error_message=START_FAILED)
                    )
