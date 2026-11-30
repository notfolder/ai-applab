"""本番環境の状態と操作。状態と排他を管理し、操作を受け付けて実行に渡す。

時間のかかる操作（作成、リリース、前の版に戻す、再起動、停止、再開、削除、本番の ``.env`` と上限の変更、
NAS のマウントによる作り直し）は、受け付けたあと別スレッドで実行する。
"""

import logging
import threading
import time
from datetime import datetime
from typing import Any, Callable, Optional, Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import DomainError, busy, invalid, not_environment_owner
from applab.models import ConnectionSettings, Environment, ProductionEnvironment, ReleasedVersion
from applab.services import notifications
from applab.services.app_probe import AppProbe
from applab.services.notifications import NotificationService
from applab.services.production_dotenv import ProductionDotenvService
from applab.services.production_provisioner import ProductionProvisioner
from applab.services.published_apps import app_view
from applab.services.releases import ReleaseError, ReleaseManager
from applab.services.remote_branch import RemoteBranchChecker

logger = logging.getLogger("applab.production")

ALLOCATION_RETRIES = 3
DISABLE_WAIT_SECONDS = 5 * 60
OPERATING_STATES = ("running", "startup_failed")
NOT_FOUND = "本番環境はありません"
ALREADY_EXISTS = "本番環境は既にあります"
NO_GIT_AND_ADDRESS = "接続設定に Git の接続先とメールアドレスを登録してください"
NO_APPS = "先に本番の公開アプリを登録してください"
ENVIRONMENT_NOT_RUNNING = "環境を再開してからリリースしてください"
ENVIRONMENT_NOT_RUNNING_FOR_CREATE = "環境を再開してから本番環境を作ってください"
NO_PREVIOUS = "戻せる前の版がありません"
NO_SERVICE = "そのサービスはありません"
WRONG_NAME = "環境の名前が違います"
WAIT_RANGE = "1 から 30 までの分で指定してください"
CREATE_FAILED = "本番環境を作れませんでした"
DELETE_FAILED = "本番環境を削除できませんでした"
RELEASED = "リリースしました"
ROLLED_BACK_BY_OWNER = "前の版に戻しました"
DOTENV_CHANGED = "本番の .env を変えました"
WARNING_NAS = "NAS に接続できませんでした"
WARNING_DOCKER = "Docker を起動できませんでした"
WARNING_MAIL = "通知のメールを送れませんでした"


def run_in_thread(job: Callable[[], None]) -> None:
    """時間のかかる処理を、基盤のプロセスの中の別スレッドで実行する。"""
    threading.Thread(target=job, daemon=True).start()


def not_found() -> DomainError:
    """本番環境が無いエラー（404）を作る。"""
    return DomainError("not_found", NOT_FOUND, None, 404)


def _version_view(version: Optional[ReleasedVersion]) -> Optional[dict[str, str]]:
    if version is None:
        return None
    return {"commit": version.commit, "released_at": version.released_at.strftime("%Y-%m-%d %H:%M:%S")}


class ProductionService:
    """本番環境の状態と排他を管理し、操作を受け付けて実行に渡す。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
        provisioner: 本番環境の資源の用意と片付け。
        releases: リリースの中身と docker compose の処理。
        dotenv: 本番の ``.env`` の項目の処理。
        probe: 公開アプリへの接続の試し。
        notifier: 通知のメールの処理。
        relay_records: 中継の記録の処理。空なら詳細の中継の記録は空。
        remote_branches: push 済みの確かめ。
        spawn: 時間のかかる処理を裏で実行する関数。テストで差し替える。
        sleep: 待つ関数。テストで差し替える。
        clock: 経過時間を測る時計。テストで差し替える。
        now: 日時を返す関数。テストで差し替える。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        provisioner: ProductionProvisioner,
        releases: ReleaseManager,
        dotenv: ProductionDotenvService,
        probe: AppProbe,
        notifier: NotificationService,
        relay_records: Any = None,
        remote_branches: Optional[RemoteBranchChecker] = None,
        spawn: Callable[[Callable[[], None]], None] = run_in_thread,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._provisioner = provisioner
        self._releases = releases
        self._dotenv = dotenv
        self._probe = probe
        self._notifier = notifier
        self.relay_records = relay_records
        self._remote_branches = remote_branches
        self.spawn = spawn
        self._sleep = sleep
        self._clock = clock
        self._now = now

    # ---- 持ち主の確認と応答の形 ----

    def load_owned_production(self, user_id: int, environment_id: int) -> int:
        """組になる環境の持ち主が呼び出した利用者であることを確かめ、本番環境の番号を返す。

        Raises:
            DomainError: 環境が無いか持ち主でないとき（403）、本番環境が無いとき（404）。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None or environment.owner_id != user_id:
                logger.info("権限の無い操作を断りました: 利用者 %d、環境 %d", user_id, environment_id)
                raise not_environment_owner()
            if environment.production is None:
                raise not_found()
            return environment.production.id

    def production_id_of(self, environment_id: int) -> Optional[int]:
        """環境の本番環境の番号を返す。無ければ None。"""
        with session_scope(self._sessions) as db:
            return db.scalar(
                select(ProductionEnvironment.id).where(ProductionEnvironment.environment_id == environment_id)
            )

    @staticmethod
    def summary_of(production: Optional[ProductionEnvironment]) -> Optional[dict[str, Any]]:
        """本番環境の要約（有無、状態、監視の状態）を返す。無ければ None。"""
        if production is None:
            return None
        return {
            "id": production.id,
            "environment_id": production.environment_id,
            "state": production.state,
            "monitoring_state": production.monitoring_state,
            "busy": production.busy_operation is not None,
            "error_message": production.error_message,
        }

    def _summary(self, production_id: int) -> dict[str, Any]:
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                raise not_found()
            summary = self.summary_of(production)
            assert summary is not None
            return summary

    @property
    def remote_branches(self) -> RemoteBranchChecker:
        """push 済みの確かめ。組み立てで渡されていなければ使えない。"""
        if self._remote_branches is None:
            raise RuntimeError("push 済みの確かめが組み立てで渡されていません")
        return self._remote_branches

    def get_detail(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """本番環境の詳細（状態、監視、警告、版、最後の結果、リモートの既定のブランチの名前、公開アプリ、上限、
        起動を待つ時間、NAS のマウント、本番の ``.env`` の項目、中継の記録）を返す。

        リモートの既定のブランチの名前は、組になる環境が稼働中なら作業フォルダのリポジトリの手元の記録から読む
        （リモートには接続しない）。"""
        production_id = self.load_owned_production(user_id, environment_id)
        settings = self._settings
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                raise not_found()
            environment = production.environment
            owner_id = environment.owner_id
            environment_name = environment.name
            environment_state = environment.state
            versions = {version.kind: version for version in production.versions}
            warnings = []
            if production.warning_nas:
                warnings.append(WARNING_NAS)
            if production.warning_docker:
                warnings.append(WARNING_DOCKER)
            if production.warning_mail:
                warnings.append(WARNING_MAIL)
            view = dict(self.summary_of(production) or {})
            view.update(
                {
                    "environment_name": environment.name,
                    "warnings": warnings,
                    "current": _version_view(versions.get("current")),
                    "previous": _version_view(versions.get("previous")),
                    "last_result": production.last_result,
                    "apps": [app_view(app, owner_id, settings) for app in production.apps],
                    "max_apps": settings.max_published_apps_per_environment,
                    "limits": {
                        "memory_gb": production.memory_gb,
                        "cpus": production.cpus,
                        "memory_max": settings.production_memory_max,
                        "cpus_max": settings.production_cpus_max,
                    },
                    "startup_wait_minutes": production.startup_wait_minutes,
                    "nas_mounts": [
                        {"nas_path": m.nas_path, "target_path": m.target_path, "read_only": m.read_only}
                        for m in production.nas_mounts
                    ],
                    "dotenv": self._dotenv.list_items(db, production_id),
                }
            )
        view["default_branch"] = self.remote_branches.read_default_branch_name(
            environment_id, environment_name, environment_state
        )
        view["relay_records"] = self.relay_records.list_records(production_id) if self.relay_records else []
        return view

    def list_dotenv(self, user_id: int, environment_id: int) -> list[dict[str, Any]]:
        """本番の ``.env`` の項目の一覧（秘密は伏せ字）を返す。"""
        production_id = self.load_owned_production(user_id, environment_id)
        with session_scope(self._sessions) as db:
            return self._dotenv.list_items(db, production_id)

    def list_relay_records(self, user_id: int, environment_id: int) -> list[dict[str, Any]]:
        """中継の記録（直近 90 日、新しい順）を返す。"""
        production_id = self.load_owned_production(user_id, environment_id)
        return self.relay_records.list_records(production_id) if self.relay_records else []

    # ---- 排他 ----

    def begin_production_operation(
        self,
        production_id: int,
        operation: str,
        allowed_states: Sequence[str],
        new_state: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> None:
        """本番環境への操作を始める。

        「実行中の操作が空で、状態がその操作を許す状態なら、操作の名前と操作中の状態を書き、監視の状態を
        ``unmonitored``、続けて失敗した回数を 0 にする」を 1 つの更新文で行う。

        Args:
            production_id: 本番環境の番号。
            operation: 操作の名前。
            allowed_states: その操作ができる状態。
            new_state: 操作の開始と同時に変える状態。変えなければ None。
            db: 使うセッション（呼び出す側のトランザクションに含めるとき）。

        Raises:
            DomainError: ほかの操作を実行中か、その状態でできない操作のとき（409）。
        """
        if db is None:
            with session_scope(self._sessions) as session:
                self.begin_production_operation(production_id, operation, allowed_states, new_state, session)
            return
        values: dict[str, Any] = {"busy_operation": operation, "monitoring_state": "unmonitored", "consecutive_failures": 0}
        if new_state is not None:
            values["state"] = new_state
        result = db.execute(
            update(ProductionEnvironment)
            .where(
                ProductionEnvironment.id == production_id,
                ProductionEnvironment.busy_operation.is_(None),
                ProductionEnvironment.state.in_(list(allowed_states)),
            )
            .values(**values)
        )
        if result.rowcount == 0:
            raise busy()
        logger.info("本番環境 %d の操作を始めます: %s", production_id, operation)

    def _update(self, production_id: int, **values: Any) -> None:
        with session_scope(self._sessions) as db:
            db.execute(update(ProductionEnvironment).where(ProductionEnvironment.id == production_id).values(**values))

    def _state_of(self, production_id: int) -> Optional[str]:
        with session_scope(self._sessions) as db:
            return db.scalar(select(ProductionEnvironment.state).where(ProductionEnvironment.id == production_id))

    def _has_version(self, production_id: int, kind: str) -> bool:
        with session_scope(self._sessions) as db:
            return (
                db.scalar(
                    select(ReleasedVersion.id).where(
                        ReleasedVersion.production_id == production_id, ReleasedVersion.kind == kind
                    )
                )
                is not None
            )

    # ---- 作成 ----

    def create_production(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """本番環境の作成を受け付ける。用意の処理は裏で進む。

        最初の読み取りで、持ち主の確認、本番環境が無いこと、持ち主の接続設定に Git の接続先（種類、ホスト名、
        アクセストークン）とメールアドレスがあること、組になる環境が稼働中であること、削除中でないことを確かめる。
        続けて、トランザクションの外で、環境の中の ``git`` による push 済みの確かめ（作業フォルダの最上位、
        ``origin``、ホスト、取り込み、既定のブランチ、既定のブランチのコミット）を行う。最後に、トランザクションで、
        削除中でないことの確認、アドレスの区画の割り当て、本番環境の行の追加（状態は作成中、実行中の操作は
        ``create``）を行う。

        Returns:
            作成中の本番環境の要約。
        """
        settings = self._settings
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None or environment.owner_id != user_id:
                raise not_environment_owner()
            if environment.production is not None:
                raise invalid(ALREADY_EXISTS)
            connection = db.get(ConnectionSettings, environment.owner_id)
            if (
                connection is None
                or not connection.git_kind
                or not connection.git_host
                or not connection.git_token
                or not connection.git_user_email
            ):
                raise invalid(NO_GIT_AND_ADDRESS)
            if environment.state != "running":
                raise invalid(ENVIRONMENT_NOT_RUNNING_FOR_CREATE)
            if environment.busy_operation == "delete":
                raise busy()
            environment_name = environment.name
            git_host, git_token = connection.git_host, connection.git_token
        self.remote_branches.check_pushed(environment_id, environment_name, git_host, git_token, require_commit=True)
        summary: Optional[dict[str, Any]] = None
        for _attempt in range(ALLOCATION_RETRIES):
            try:
                with session_scope(self._sessions) as db:
                    environment = db.get(Environment, environment_id)
                    if environment is None or environment.owner_id != user_id:
                        raise not_environment_owner()
                    if environment.production is not None:
                        raise invalid(ALREADY_EXISTS)
                    if environment.busy_operation == "delete":
                        raise busy()
                    used = set(db.scalars(select(ProductionEnvironment.subnet_index)))
                    subnet = next((i for i in range(settings.prod_subnet_count) if i not in used), None)
                    if subnet is None:
                        raise busy()
                    production = ProductionEnvironment(
                        environment_id=environment_id,
                        state="creating",
                        busy_operation="create",
                        memory_gb=settings.production_memory_default,
                        cpus=settings.production_cpus_default,
                        subnet_index=subnet,
                    )
                    db.add(production)
                    db.flush()
                    summary = self.summary_of(production)
                break
            except IntegrityError:
                if self.production_id_of(environment_id) is not None:
                    raise invalid(ALREADY_EXISTS) from None
                continue
        if summary is None:
            raise busy()
        production_id = int(summary["id"])
        logger.info("本番環境 %d の作成を受け付けました", production_id)
        self.spawn(lambda: self._run_create(production_id))
        return summary

    def _run_create(self, production_id: int) -> None:
        try:
            self._dotenv.write_file(production_id)
        except OSError:
            pass
        if not self._provisioner.run_provisioning(production_id, first=True):
            logger.error("本番環境 %d を作れませんでした", production_id)

    # ---- リリース ----

    def release_production(self, user_id: int, environment_id: int, commit: Any = None) -> dict[str, Any]:
        """リリースを受け付ける。確かめに通れば、版を付け替えて裏で実行する。

        受け付けの前に、組になる環境が稼働中であること、作業フォルダが Git リポジトリの最上位であること、
        リモートの最新の取り込みと既定のブランチの取り直し、コミットの解決とリモートの既定のブランチに含まれる
        こと、本番の公開アプリがあること、コミットの中身の ``.env.example`` と compose のファイル、本番の
        ``.env`` の項目を順に確かめ、最初に当たったもので断る。

        Args:
            user_id: 呼び出した利用者の番号。
            environment_id: 組になる環境の番号。
            commit: リリースするコミット。空ならリモートの既定のブランチの最新。

        Returns:
            受け付けた本番環境の要約と、コミットしていない変更があったかの印（``uncommitted``）。
        """
        production_id = self.load_owned_production(user_id, environment_id)
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                raise not_found()
            environment = production.environment
            if environment.state != "running":
                raise invalid(ENVIRONMENT_NOT_RUNNING)
            environment_name = environment.name
            connection = db.get(ConnectionSettings, environment.owner_id)
            git_host = connection.git_host if connection is not None else None
            git_token = connection.git_token if connection is not None else None
        branch = self.remote_branches.check_pushed(
            environment_id, environment_name, git_host, git_token, require_commit=False, field="commit"
        )
        full_commit = self.remote_branches.resolve_commit(environment_id, environment_name, commit, branch)
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                raise not_found()
            if not production.apps:
                raise invalid(NO_APPS)
            names = self._dotenv.names(db, production_id)
        check = self._releases.check_release_source(environment_id, environment_name, full_commit, names)
        if check.missing:
            raise invalid("本番の .env に次の項目がありません: " + ", ".join(check.missing))
        with session_scope(self._sessions) as db:
            self.begin_production_operation(production_id, "release", OPERATING_STATES, "releasing", db)
            db.execute(
                delete(ReleasedVersion).where(
                    ReleasedVersion.production_id == production_id, ReleasedVersion.kind == "previous"
                )
            )
            db.execute(
                update(ReleasedVersion)
                .where(ReleasedVersion.production_id == production_id, ReleasedVersion.kind == "current")
                .values(kind="previous")
            )
            db.add(ReleasedVersion(production_id=production_id, kind="current", commit=check.commit, released_at=self._now()))
        logger.info("本番環境 %d のリリースを受け付けました: %s", production_id, check.commit)
        self.spawn(lambda: self._run_release(production_id, environment_id, environment_name, check.commit))
        summary = self._summary(production_id)
        summary["uncommitted"] = check.uncommitted
        return summary

    def _run_release(self, production_id: int, environment_id: int, environment_name: str, commit: str) -> None:
        try:
            started = True
            try:
                self._releases.place_release_content(environment_id, environment_name, production_id, commit)
                self._dotenv.write_file(production_id)
            except (ReleaseError, OSError) as error:
                logger.error("本番環境 %d のリリースの中身を置けませんでした: %s", production_id, error)
                started = False
            if started and self._releases.run_compose(production_id, "release").exit_code != 0:
                started = False
            self.finish_with_startup_check(
                production_id, on_failure="rollback", success_result=RELEASED, record_result=True, started=started
            )
        except Exception as error:  # 想定していないエラーでも、操作中のまま残さない
            self._fail_unexpectedly(production_id, error)

    # ---- 前の版に戻す ----

    def rollback_production(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """持ち主の依頼で、前の版に戻すことを受け付ける。"""
        production_id = self.load_owned_production(user_id, environment_id)
        if not self._has_version(production_id, "previous"):
            raise invalid(NO_PREVIOUS)
        self.begin_production_operation(production_id, "rollback", ("running",), "rolling_back")
        self.spawn(lambda: self._run_rollback(production_id, automatic=False))
        return self._summary(production_id)

    def _run_rollback(self, production_id: int, automatic: bool) -> None:
        try:
            self._update(production_id, state="rolling_back")
            with session_scope(self._sessions) as db:
                db.execute(
                    delete(ReleasedVersion).where(
                        ReleasedVersion.production_id == production_id, ReleasedVersion.kind == "current"
                    )
                )
                db.execute(
                    update(ReleasedVersion)
                    .where(ReleasedVersion.production_id == production_id, ReleasedVersion.kind == "previous")
                    .values(kind="current")
                )
            started = True
            try:
                self._releases.restore_previous_folder(production_id)
                self._dotenv.write_file(production_id)
            except (ReleaseError, OSError) as error:
                logger.error("本番環境 %d を前の版に戻せませんでした: %s", production_id, error)
                started = False
            if started and self._releases.run_compose(production_id, "release").exit_code != 0:
                started = False
            self.finish_with_startup_check(
                production_id,
                on_failure="startup_failed",
                success_result=notifications.ROLLED_BACK if automatic else ROLLED_BACK_BY_OWNER,
                success_notice=notifications.ROLLED_BACK if automatic else None,
                record_result=True,
                started=started,
            )
        except Exception as error:
            self._fail_unexpectedly(production_id, error)

    # ---- 変更中の操作 ----

    def _begin_change(self, production_id: int, operation: str, db: Session, allow_stopped: bool) -> bool:
        """変更中の操作を始める。停止中で保存だけにするときは True を返す。"""
        state = db.scalar(select(ProductionEnvironment.state).where(ProductionEnvironment.id == production_id))
        if allow_stopped and state == "stopped":
            self.begin_production_operation(production_id, operation, ("stopped",), None, db)
            return True
        self.begin_production_operation(production_id, operation, OPERATING_STATES, "changing", db)
        return False

    def restart_production(self, user_id: int, environment_id: int, service: Any = None) -> dict[str, Any]:
        """再起動を受け付ける。サービスの名前があれば、そのサービスだけを再起動する。"""
        production_id = self.load_owned_production(user_id, environment_id)
        name = service.strip() if isinstance(service, str) else ""
        if name and name not in self._releases.list_services(production_id):
            raise invalid(NO_SERVICE, "service")
        with session_scope(self._sessions) as db:
            self._begin_change(production_id, "restart", db, allow_stopped=False)
        self.spawn(lambda: self._run_restart(production_id, name or None))
        return self._summary(production_id)

    def _run_restart(self, production_id: int, service: Optional[str]) -> None:
        try:
            started = True
            if self._has_version(production_id, "current"):
                started = self._releases.run_compose(production_id, "restart", service).exit_code == 0
            self.finish_with_startup_check(production_id, on_failure="startup_failed", started=started)
        except Exception as error:
            self._fail_unexpectedly(production_id, error)

    def set_dotenv_item(
        self, user_id: int, environment_id: int, name: Any, value: Any, is_secret: bool = False
    ) -> dict[str, Any]:
        """本番の ``.env`` の項目の追加と変更を受け付ける。

        変える前の項目を写しに保存してから項目を変える。停止中なら保存だけにして状態を変えない。
        """
        production_id = self.load_owned_production(user_id, environment_id)
        name, value = self._dotenv.validate_item(name, value)
        return self._change_dotenv(production_id, lambda db: self._dotenv.set_item(db, production_id, name, value, bool(is_secret)))

    def delete_dotenv_item(self, user_id: int, environment_id: int, name: Any) -> dict[str, Any]:
        """本番の ``.env`` の項目の削除を受け付ける。"""
        production_id = self.load_owned_production(user_id, environment_id)
        with session_scope(self._sessions) as db:
            self._dotenv.require_item(db, production_id, name if isinstance(name, str) else "")
        return self._change_dotenv(production_id, lambda db: self._dotenv.delete_item(db, production_id, name))

    def _change_dotenv(self, production_id: int, change: Callable[[Session], None]) -> dict[str, Any]:
        with session_scope(self._sessions) as db:
            saved_only = self._begin_change(production_id, "dotenv", db, allow_stopped=True)
            production = db.get(ProductionEnvironment, production_id)
            assert production is not None
            self._dotenv.save_snapshot(db, production)
            change(db)
        if saved_only:
            try:
                self._dotenv.write_file(production_id)
            finally:
                self._update(production_id, busy_operation=None)
            logger.info("停止中の本番環境 %d の本番の .env を保存しました", production_id)
        else:
            self.spawn(lambda: self._run_dotenv_change(production_id))
        return self._summary(production_id)

    def _run_dotenv_change(self, production_id: int) -> None:
        try:
            started = self._apply_dotenv(production_id)
            self.finish_with_startup_check(
                production_id, on_failure="dotenv_revert", success_result=DOTENV_CHANGED, record_result=True, started=started
            )
        except Exception as error:
            self._fail_unexpectedly(production_id, error)

    def _apply_dotenv(self, production_id: int) -> bool:
        try:
            self._dotenv.write_file(production_id)
        except OSError as error:
            logger.error("本番環境 %d の .env のファイルを書けませんでした: %s", production_id, type(error).__name__)
            return False
        if self._has_version(production_id, "current"):
            return self._releases.run_compose(production_id, "up").exit_code == 0
        return True

    def _revert_dotenv(self, production_id: int) -> None:
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            restored = production is not None and self._dotenv.restore_snapshot(db, production)
        if not restored:
            self._end_startup_failed(production_id, record_result=True)
            return
        logger.info("本番環境 %d の本番の .env を前に戻します", production_id)
        started = self._apply_dotenv(production_id)
        self.finish_with_startup_check(
            production_id,
            on_failure="startup_failed",
            success_result=notifications.DOTENV_REVERTED,
            success_notice=notifications.DOTENV_REVERTED,
            record_result=True,
            started=started,
        )

    def set_limits(self, user_id: int, environment_id: int, memory: Any = None, cpus: Any = None) -> dict[str, Any]:
        """本番環境の上限（メモリは GB の整数、CPU は個数の整数）の変更を受け付ける。片方は省ける。

        停止中なら保存だけにし、次の再開でコンテナの指定から反映する。
        """
        production_id = self.load_owned_production(user_id, environment_id)
        settings = self._settings
        message = f"上限は最大でメモリ {settings.production_memory_max}GB、CPU {settings.production_cpus_max} 個です"

        def parse(value: Any, maximum: int) -> Optional[int]:
            if value is None or value == "":
                return None
            if isinstance(value, str) and value.strip().isdigit():
                value = int(value.strip())
            if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= maximum:
                raise invalid(message, "memory")
            return value

        memory_gb = parse(memory, settings.production_memory_max)
        cpu_count = parse(cpus, settings.production_cpus_max)
        if memory_gb is None and cpu_count is None:
            raise invalid(message, "memory")
        with session_scope(self._sessions) as db:
            saved_only = self._begin_change(production_id, "limits", db, allow_stopped=True)
            production = db.get(ProductionEnvironment, production_id)
            assert production is not None
            if memory_gb is not None:
                production.memory_gb = memory_gb
            if cpu_count is not None:
                production.cpus = cpu_count
            values = (production.memory_gb, production.cpus)
        if saved_only:
            self._update(production_id, busy_operation=None)
            logger.info("停止中の本番環境 %d の上限を保存しました", production_id)
        else:
            self.spawn(lambda: self._run_limits(production_id, *values))
        return self._summary(production_id)

    def _run_limits(self, production_id: int, memory_gb: int, cpus: int) -> None:
        try:
            started = True
            try:
                self._provisioner.update_limits(production_id, memory_gb, cpus)
            except Exception as error:
                logger.error("本番環境 %d の上限を変えられませんでした: %s", production_id, type(error).__name__)
                started = False
            self.finish_with_startup_check(production_id, on_failure="startup_failed", started=started)
        except Exception as error:
            self._fail_unexpectedly(production_id, error)

    def set_startup_wait(self, user_id: int, environment_id: int, minutes: Any) -> dict[str, Any]:
        """起動を待つ時間（1〜30 分）を変える。実行中の操作とも重ねてよい。"""
        production_id = self.load_owned_production(user_id, environment_id)
        if isinstance(minutes, str) and minutes.strip().isdigit():
            minutes = int(minutes.strip())
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= 30:
            raise invalid(WAIT_RANGE, "minutes")
        self._update(production_id, startup_wait_minutes=minutes)
        return self._summary(production_id)

    def recreate_for_nas(self, production_id: int, change: Optional[Callable[[Session], Sequence[str]]] = None) -> None:
        """NAS のマウントの追加と解除のあと、本番環境を作り直す（稼働中から変更中）。

        Args:
            production_id: 本番環境の番号。
            change: 操作を始めたあと、同じトランザクションで DB に加える変更。使わなくなった NAS の保存領域の
                名前を返す。

        Raises:
            DomainError: ほかの操作を実行中か、稼働中でないとき（409）。
        """
        obsolete: Sequence[str] = ()
        with session_scope(self._sessions) as db:
            self.begin_production_operation(production_id, "nas", ("running",), "changing", db)
            if change is not None:
                obsolete = change(db)
        self.spawn(lambda: self._run_recreate(production_id, obsolete))

    def _run_recreate(self, production_id: int, obsolete: Sequence[str]) -> None:
        try:
            started = self._provisioner.run_provisioning(production_id, first=False, obsolete_volumes=obsolete)
            self.finish_with_startup_check(production_id, on_failure="startup_failed", started=started)
        except Exception as error:
            self._fail_unexpectedly(production_id, error)

    # ---- 起動の確認と操作の終わり ----

    def finish_with_startup_check(
        self,
        production_id: int,
        on_failure: str,
        success_result: Optional[str] = None,
        success_notice: Optional[str] = None,
        record_result: bool = False,
        started: bool = True,
    ) -> bool:
        """起動を確かめて操作を終える。

        今の版が無ければ確かめずに稼働中にする。起動を待つ時間のあいだ公開アプリのすべてへ接続を試し、
        起動したら稼働中、実行中の操作を空、公開アプリがあれば監視の状態を ``up`` にし、「止まりました」を
        知らせたままなら「戻りました」を送る。起動しなかったら ``on_failure`` に従う。

        Args:
            production_id: 本番環境の番号。
            on_failure: 起動しなかったときの次の処理。``rollback``（前の版があれば戻す）、
                ``dotenv_revert``（本番の ``.env`` を写しに戻して確かめ直す）、``startup_failed``。
            success_result: 起動したときの最後の結果の文言。空なら変えない。
            success_notice: 起動したときに送る知らせの種類。空なら送らない。
            record_result: 起動しなかったときに最後の結果を「起動しませんでした」にするか。
            started: 呼んだ操作の手順（中身の展開や docker compose）が成功したか。False なら確かめずに
                起動しなかったものとする。

        Returns:
            起動したら True。
        """
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                return False
            has_current = any(version.kind == "current" for version in production.versions)
            targets = [
                (self._settings.production_container(production_id), app.internal_port) for app in production.apps
            ]
            wait_seconds = production.startup_wait_minutes * 60
        if started and has_current and targets:
            started = self._probe.wait_for_startup(targets, wait_seconds)
        logger.info("本番環境 %d の起動の確認: %s", production_id, "起動した" if started else "起動しなかった")
        if started:
            recovered = False
            with session_scope(self._sessions) as db:
                production = db.get(ProductionEnvironment, production_id)
                if production is None:
                    return False
                production.state = "running"
                production.busy_operation = None
                production.error_message = None
                if success_result is not None:
                    production.last_result = success_result
                if production.apps:
                    production.monitoring_state = "up"
                    production.consecutive_failures = 0
                    if production.down_notified:
                        production.down_notified = False
                        recovered = True
            logger.info("本番環境 %d の操作が終わりました", production_id)
            if success_notice is not None:
                self._notifier.notify(production_id, success_notice)
            if recovered:
                self._notifier.notify(production_id, notifications.RECOVERED)
            return True
        if on_failure == "rollback" and self._has_version(production_id, "previous"):
            logger.info("本番環境 %d は起動しなかったので前の版に戻します", production_id)
            self._run_rollback(production_id, automatic=True)
            return False
        if on_failure == "dotenv_revert":
            self._revert_dotenv(production_id)
            return False
        self._end_startup_failed(production_id, record_result)
        return False

    def _end_startup_failed(self, production_id: int, record_result: bool) -> None:
        values: dict[str, Any] = {"state": "startup_failed", "busy_operation": None}
        if record_result:
            values["last_result"] = notifications.STARTUP_FAILED
        self._update(production_id, **values)
        logger.info("本番環境 %d は起動しませんでした", production_id)
        self._notifier.notify(production_id, notifications.STARTUP_FAILED)

    def _fail_unexpectedly(self, production_id: int, error: Exception) -> None:
        logger.error("本番環境 %d の操作に失敗しました: %s", production_id, type(error).__name__)
        try:
            self._update(production_id, state="startup_failed", busy_operation=None)
        except Exception:  # noqa: BLE001 - 後始末の失敗はログだけにする
            logger.error("本番環境 %d の状態を書けませんでした", production_id)

    # ---- 停止、再開、削除 ----

    def stop_production(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """本番環境の停止を受け付ける。"""
        production_id = self.load_owned_production(user_id, environment_id)
        self.begin_production_operation(production_id, "stop", OPERATING_STATES)
        self.spawn(lambda: self._run_stop(production_id))
        return self._summary(production_id)

    def _run_stop(self, production_id: int) -> None:
        try:
            self._provisioner.stop_container(production_id)
            self._update(production_id, state="stopped", monitoring_state="unmonitored", consecutive_failures=0)
            logger.info("本番環境 %d を停止しました", production_id)
        except Exception as error:
            logger.error("本番環境 %d を停止できませんでした: %s", production_id, type(error).__name__)
        finally:
            self._update(production_id, busy_operation=None)

    def resume_production(self, user_id: int, environment_id: int) -> dict[str, Any]:
        """本番環境の再開を受け付ける。"""
        production_id = self.load_owned_production(user_id, environment_id)
        self.begin_production_operation(production_id, "resume", ("stopped",))
        self.spawn(lambda: self._run_resume(production_id))
        return self._summary(production_id)

    def _run_resume(self, production_id: int) -> None:
        try:
            ok = self._provisioner.run_provisioning(production_id, first=False)
        except Exception as error:
            logger.error("本番環境 %d を再開できませんでした: %s", production_id, type(error).__name__)
            ok = False
        if ok:
            self._update(production_id, state="running", busy_operation=None)
            logger.info("本番環境 %d を再開しました", production_id)
        else:
            self._update(production_id, state="startup_failed", busy_operation=None)
            logger.error("本番環境 %d を再開できませんでした", production_id)

    def delete_production(
        self, user_id: int, environment_id: int, confirm_name: Any = None, require_name: bool = True
    ) -> None:
        """本番環境の削除を受け付ける。

        Args:
            user_id: 呼び出した利用者の番号。
            environment_id: 組になる環境の番号。
            confirm_name: 確認のために入力された環境の名前。
            require_name: 名前を確かめるか（環境の中のコマンドからは確かめない）。
        """
        production_id = self.load_owned_production(user_id, environment_id)
        if require_name:
            with session_scope(self._sessions) as db:
                environment = db.get(Environment, environment_id)
                if environment is None or confirm_name != environment.name:
                    raise invalid(WRONG_NAME, "name")
        self.begin_production_operation(production_id, "delete", ("running", "stopped", "startup_failed", "error"))
        self.spawn(lambda: self._run_delete(production_id))

    def _run_delete(self, production_id: int) -> None:
        try:
            with session_scope(self._sessions) as db:
                production = db.get(ProductionEnvironment, production_id)
                volumes = (
                    [self._settings.production_nas_volume(production_id, m.id) for m in production.nas_mounts]
                    if production is not None
                    else []
                )
            self._provisioner.teardown(production_id, volumes)
            with session_scope(self._sessions) as db:
                db.execute(delete(ProductionEnvironment).where(ProductionEnvironment.id == production_id))
            logger.info("本番環境 %d を削除しました", production_id)
        except Exception as error:
            logger.error("本番環境 %d を削除できませんでした: %s", production_id, type(error).__name__)
            self._update(production_id, state="error", error_message=DELETE_FAILED, busy_operation=None)

    # ---- 無効化と起動時 ----

    def stop_productions_of_user(self, user_id: int) -> None:
        """無効化された利用者の本番環境を、1 つずつ停止する。

        操作を実行中の本番環境は、その操作が終わるのを待って（最長 5 分）から停止する。
        """
        with session_scope(self._sessions) as db:
            ids = list(
                db.scalars(
                    select(ProductionEnvironment.id)
                    .join(Environment, Environment.id == ProductionEnvironment.environment_id)
                    .where(Environment.owner_id == user_id)
                )
            )
        for production_id in ids:
            deadline = self._clock() + DISABLE_WAIT_SECONDS
            while True:
                if self._state_of(production_id) not in (*OPERATING_STATES, "creating", "releasing", "rolling_back", "changing"):
                    break
                try:
                    self.begin_production_operation(production_id, "stop", OPERATING_STATES)
                except DomainError:
                    if self._clock() >= deadline:
                        break
                    self._sleep(2)
                    continue
                self._run_stop(production_id)
                break

    def reconcile_productions_on_startup(self) -> None:
        """基盤の起動のとき、本番環境の状態と Docker の資源を合わせる。

        実行中の操作が残っている本番環境は、作成か削除ならエラー、それ以外なら起動しませんでしたにして、
        操作の印を消す。稼働中か起動しませんでしたの本番環境のコンテナが無いか止まっていれば、用意の実行を
        再開として呼び、できなければ起動しませんでしたにする。Caddy と基盤を各本番環境のネットワークにつなぎ直す。
        """
        with session_scope(self._sessions) as db:
            for production in db.scalars(
                select(ProductionEnvironment).where(ProductionEnvironment.busy_operation.is_not(None))
            ):
                logger.error("本番環境 %d は操作の途中で止まっていました: %s", production.id, production.busy_operation)
                if production.busy_operation in ("create", "delete"):
                    production.state = "error"
                    production.error_message = CREATE_FAILED if production.busy_operation == "create" else DELETE_FAILED
                else:
                    production.state = "startup_failed"
                production.busy_operation = None
                production.monitoring_state = "unmonitored"
                production.consecutive_failures = 0
        with session_scope(self._sessions) as db:
            productions = [(p.id, p.state) for p in db.scalars(select(ProductionEnvironment))]
        for production_id, state in productions:
            try:
                self._provisioner.connect_core(production_id)
            except Exception as error:
                logger.info("本番環境 %d のネットワークにつなげませんでした: %s", production_id, type(error).__name__)
            if state in OPERATING_STATES and not self._provisioner.container_running(production_id):
                if not self._provisioner.run_provisioning(production_id, first=False):
                    logger.error("本番環境 %d のコンテナを起動できませんでした", production_id)
                    self._update(production_id, state="startup_failed")
