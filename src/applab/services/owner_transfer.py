"""環境の持ち主の変更。確かめ、持ち主と権限と共有を付け替え、新しい持ち主に知らせる。"""

import logging
import os
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import DomainError, invalid, share_failed
from applab.models import AppViewer, ConnectionSettings, Environment, SharePermission, User
from applab.services.app_folder import APP_FOLDER_NAME
from applab.services.environments import EnvironmentService
from applab.services.notifications import NotificationService
from applab.services.shares import ShareService

logger = logging.getLogger("applab.owner_transfer")

NO_ENVIRONMENT = "その環境はありません"
NO_USER = "その利用者は登録されていません"
SAME_NAME = "新しい持ち主に同じ名前の環境があります"
NO_GIT_AND_ADDRESS = "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません"
ADMIN_ONLY = "この操作は管理者だけができます"
TRANSFER_STATES = ("running", "stopped", "error")


def _not_found(message: str) -> DomainError:
    return DomainError("not_found", message, None, 404)


class OwnerTransferService:
    """環境の持ち主の変更を確かめ、持ち主と権限と共有を付け替え、新しい持ち主に知らせる。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
        environments: 環境の状態と操作。
        shares: SMB サーバーの操作。
        notifier: 通知のメールの処理。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        environments: EnvironmentService,
        shares: ShareService,
        notifier: NotificationService,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._environments = environments
        self._shares = shares
        self._notifier = notifier

    # ---- 確かめ ----

    def _check_new_owner(self, db: Session, environment: Environment, new_owner_username: Any) -> User:
        new_owner = (
            db.scalar(select(User).where(User.username == new_owner_username))
            if isinstance(new_owner_username, str)
            else None
        )
        if new_owner is None or not new_owner.is_active:
            raise invalid(NO_USER, "username")
        limit = self._settings.max_environments_per_user
        owned = int(
            db.scalar(select(func.count()).select_from(Environment).where(Environment.owner_id == new_owner.id)) or 0
        )
        if owned >= limit:
            raise invalid(f"環境は {limit} つまでです。不要な環境を削除してください", "username")
        same = db.scalar(
            select(Environment.id).where(Environment.owner_id == new_owner.id, Environment.name == environment.name)
        )
        if same is not None:
            raise invalid(SAME_NAME, "username")
        connection = db.get(ConnectionSettings, new_owner.id)
        if connection is None or not connection.git_kind or not connection.git_user_email:
            raise invalid(NO_GIT_AND_ADDRESS, "username")
        return new_owner

    # ---- 持ち主の変更 ----

    def transfer_environment_owner(
        self, admin_username: str, user_id: int, environment_id: int, new_owner_username: Any
    ) -> dict[str, Any]:
        """管理者が、利用者の環境の持ち主を変える。

        新しい持ち主を確かめ、環境の操作を始め、SMB 共有を元の名前で消し、持ち主と共有の権限を付け替えて
        開ける人に新しい持ち主を足し、SMB 共有を新しい名前で足す。作業フォルダの直下の ``.env`` から ``APPLAB_``
        で始まる行を消し、操作を終えてから、稼働中なら環境を作り直し、新しい持ち主に知らせる。

        Args:
            admin_username: 変える管理者のユーザー名（知らせに書く）。
            user_id: 今の持ち主の番号。
            environment_id: 環境の番号。
            new_owner_username: 新しい持ち主のユーザー名。

        Returns:
            受け付けた環境。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None or environment.owner_id != user_id:
                raise _not_found(NO_ENVIRONMENT)
            new_owner = self._check_new_owner(db, environment, new_owner_username)
            new_owner_id = new_owner.id
            old_owner_id = environment.owner_id
            old_share = ShareService.share_name(environment.owner.username, environment.name)
        self._environments.begin_operation(environment_id, "transfer", TRANSFER_STATES)
        try:
            self._shares.remove_share(environment_id, old_share)
        except Exception as error:
            self._environments.end_operation(environment_id)
            logger.error("環境 %d の SMB 共有を消せませんでした: %s", environment_id, type(error).__name__)
            raise share_failed() from None
        backup = self._reassign(environment_id, old_owner_id, new_owner_id)
        try:
            self._shares.add_share(environment_id)
        except Exception as error:
            logger.error("環境 %d の SMB 共有を足せませんでした: %s", environment_id, type(error).__name__)
            self._restore(environment_id, old_owner_id, new_owner_id, backup)
            try:
                self._shares.add_share(environment_id)
            except Exception:  # noqa: BLE001 - 元に戻す途中の失敗はログだけにする
                logger.error("環境 %d の SMB 共有を元の名前で足し直せませんでした", environment_id)
            self._environments.end_operation(environment_id)
            raise share_failed() from None
        try:
            self.remove_applab_variables_from_dotenv(environment_id)
        except OSError as error:
            logger.error("環境 %d の .env の APPLAB_ の行を消せませんでした: %s", environment_id, type(error).__name__)
        self._environments.end_operation(environment_id)
        logger.info("環境 %d の持ち主を変えました: 利用者 %d から %d", environment_id, old_owner_id, new_owner_id)
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            running = environment is not None and environment.state == "running"
        if running:
            try:
                self._environments.recreate_environment(environment_id)
            except DomainError as error:
                logger.error("環境 %d を作り直せませんでした: %s", environment_id, error.message)
        self._notifier.notify_owner_changed(environment_id, admin_username)
        return self._environments.load_owned_environment(new_owner_id, environment_id)

    def transfer_by_names(
        self, admin_username: str, current_owner_username: Any, environment_name: Any, new_owner_username: Any
    ) -> dict[str, Any]:
        """環境の中のコマンドから、今の持ち主のユーザー名と環境の名前で環境を指して持ち主を変える。

        Raises:
            DomainError: 今の持ち主が登録されていないとき、その利用者にその名前の環境が無いとき（404）。
        """
        with session_scope(self._sessions) as db:
            owner = (
                db.scalar(select(User).where(User.username == current_owner_username))
                if isinstance(current_owner_username, str)
                else None
            )
            if owner is None:
                raise _not_found(NO_USER)
            environment_id = db.scalar(
                select(Environment.id).where(Environment.owner_id == owner.id, Environment.name == environment_name)
            )
            if environment_id is None:
                raise _not_found(NO_ENVIRONMENT)
            owner_id = owner.id
        return self.transfer_environment_owner(admin_username, owner_id, int(environment_id), new_owner_username)

    def _reassign(self, environment_id: int, old_owner_id: int, new_owner_id: int) -> dict[str, Any]:
        """持ち主と共有の権限を付け替え、開ける人に新しい持ち主を足す。元に戻すための控えを返す。"""
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            assert environment is not None
            environment.owner_id = new_owner_id
            old_row = db.get(SharePermission, (environment_id, old_owner_id))
            backup: dict[str, Any] = {
                "old_permission": old_row.permission if old_row is not None else None,
                "new_permission": None,
                "viewers": [],
            }
            if old_row is not None:
                db.delete(old_row)
            new_row = db.get(SharePermission, (environment_id, new_owner_id))
            if new_row is None:
                db.add(SharePermission(environment_id=environment_id, user_id=new_owner_id, permission="write"))
            else:
                backup["new_permission"] = new_row.permission
                new_row.permission = "write"
            apps = list(environment.apps)
            if environment.production is not None:
                apps += list(environment.production.apps)
            for app in apps:
                if db.get(AppViewer, (app.id, new_owner_id)) is None:
                    db.add(AppViewer(app_id=app.id, user_id=new_owner_id))
                    backup["viewers"].append(app.id)
            db.flush()
        return backup

    def _restore(self, environment_id: int, old_owner_id: int, new_owner_id: int, backup: dict[str, Any]) -> None:
        """付け替えを取り消す。"""
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                return
            environment.owner_id = old_owner_id
            new_row = db.get(SharePermission, (environment_id, new_owner_id))
            if backup["new_permission"] is None:
                if new_row is not None:
                    db.delete(new_row)
            elif new_row is not None:
                new_row.permission = backup["new_permission"]
            if backup["old_permission"] is not None and db.get(SharePermission, (environment_id, old_owner_id)) is None:
                db.add(SharePermission(environment_id=environment_id, user_id=old_owner_id, permission=backup["old_permission"]))
            for app_id in backup["viewers"]:
                row = db.get(AppViewer, (app_id, new_owner_id))
                if row is not None:
                    db.delete(row)

    # ---- .env の APPLAB_ の行 ----

    def dotenv_path(self, environment_id: int) -> str:
        """作業フォルダの直下の ``.env`` の場所（基盤から見た場所。作業フォルダの保存領域の ``環境の番号/app/.env``）。"""
        return os.path.join(self._settings.workspaces_dir, str(environment_id), APP_FOLDER_NAME, ".env")

    def remove_applab_variables_from_dotenv(self, environment_id: int) -> Optional[int]:
        """作業フォルダの直下の ``.env`` から、名前が ``APPLAB_`` で始まる行だけを消して書き戻す。

        worktree の中の ``.env`` は読まない（``applab`` は作業フォルダの直下の ``.env`` だけを読むため）。停止中の
        環境でも行う。名前は ``=`` の前の前後の空白を取り除いたもの（行頭の ``export `` も取り除いて見る）。ファイルが無ければ
        何もしない。持ち主とファイルの権限はそのまま残す。

        Args:
            environment_id: 環境の番号。

        Returns:
            消した行の数。ファイルが無ければ None。
        """
        path = self.dotenv_path(environment_id)
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
            lines = handle.readlines()
        kept = []
        removed = 0
        for line in lines:
            stripped = line.strip()
            name = stripped.split("=", 1)[0].strip() if "=" in stripped else ""
            if name.startswith("export "):
                name = name[len("export "):].strip()
            if not stripped.startswith("#") and name.startswith("APPLAB_"):
                removed += 1
                continue
            kept.append(line)
        if removed == 0:
            return 0
        status = os.stat(path)
        temporary = path + ".applab-tmp"
        with open(temporary, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
            handle.writelines(kept)
        os.chmod(temporary, status.st_mode & 0o7777)
        try:
            os.chown(temporary, status.st_uid, status.st_gid)
        except PermissionError:
            pass
        os.replace(temporary, path)
        return removed

