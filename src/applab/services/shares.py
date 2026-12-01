"""SMB サーバーの操作。SMB サーバーの利用者と共有を、基盤のデータに合わせて設定する。"""

import logging
from typing import Any, Optional, Sequence

from docker_client import DockerClient, DockerError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import invalid, share_failed
from applab.models import Environment, SharePermission, User
from applab.services.app_folder import APP_FOLDER_NAME

logger = logging.getLogger("applab.shares")

SET_PASSWORD_SCRIPT = (
    'id -- "$0" >/dev/null 2>&1 || useradd --badname -M -s /usr/sbin/nologin -- "$0" || exit 1; '
    'printf "%s\\n%s\\n" "$SMB_PASSWORD" "$SMB_PASSWORD" | smbpasswd -s -a "$0"'
)
ENSURE_USER_SCRIPT = 'id -- "$0" >/dev/null 2>&1 || useradd --badname -M -s /usr/sbin/nologin -- "$0"'
SHARE_ROOT = "/workspaces"
FORCE_USER = "node"


class ShareService:
    """SMB サーバーのコンテナの中で Samba の標準のコマンドを実行して、利用者と共有を設定する。"""

    def __init__(self, sessions: sessionmaker[Session], docker: DockerClient, settings: Settings) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            docker: Docker の連携ライブラリ。
            settings: 基盤の設定。
        """
        self._sessions = sessions
        self._docker = docker
        self._container = settings.container_name("samba")

    def _run(
        self, command: Sequence[str], environment: Optional[dict[str, str]] = None, check: bool = True
    ) -> bool:
        try:
            result = self._docker.exec_in_container(self._container, command, environment=environment)
        except DockerError as error:
            logger.error("SMB サーバーの操作に失敗しました: %s", type(error).__name__)
            if check:
                raise share_failed() from error
            return False
        if result.exit_code != 0:
            logger.error("SMB サーバーの操作に失敗しました: %s（終了コード %d）", command[0], result.exit_code)
            if check:
                raise share_failed()
            return False
        return True

    def set_user_password(self, username: str, password: str) -> None:
        """SMB サーバーに OS の利用者を作り（無いときだけ）、Samba のパスワードを設定する。

        パスワードは引数ではなく、実行するコマンドの環境変数で渡す。

        Args:
            username: ユーザー名。
            password: パスワード。
        """
        self._run(["sh", "-c", SET_PASSWORD_SCRIPT, username], environment={"SMB_PASSWORD": password})

    def disable_user(self, username: str) -> None:
        """SMB サーバーの利用者を無効にする。"""
        self._run(["smbpasswd", "-d", username])

    def enable_user(self, username: str) -> None:
        """SMB サーバーの利用者を有効にする。"""
        self._run(["smbpasswd", "-e", username])

    @staticmethod
    def share_name(owner_username: str, environment_name: str) -> str:
        """共有の名前（持ち主のユーザー名-環境の名前）を作る。"""
        return f"{owner_username}-{environment_name}"

    def _share_of(self, db: Session, environment_id: int) -> tuple[str, list[SharePermission]]:
        environment = db.get(Environment, environment_id)
        if environment is None:
            raise share_failed()
        rows = list(
            db.scalars(select(SharePermission).where(SharePermission.environment_id == environment_id))
        )
        return self.share_name(environment.owner.username, environment.name), rows

    def add_share(self, environment_id: int) -> None:
        """共有を足し、共有の権限の行から、接続できる利用者の一覧を設定する。

        共有の場所は、SMB サーバーの中の作業フォルダの保存領域の ``/workspaces/環境の番号/app``（作業フォルダだけ。
        worktree のフォルダは含めない）。

        Args:
            environment_id: 環境の番号。
        """
        with session_scope(self._sessions) as db:
            name, rows = self._share_of(db, environment_id)
            permissions = [(row.user.username, row.permission) for row in rows]
        self.remove_share(environment_id, name)
        path = f"{SHARE_ROOT}/{environment_id}/{APP_FOLDER_NAME}"
        self._run(["net", "conf", "addshare", name, path, "writeable=n", "guest_ok=n"])
        for parameter, value in (
            ("force user", FORCE_USER),
            ("force group", FORCE_USER),
            ("create mask", "0664"),
            ("directory mask", "0775"),
            ("browseable", "no"),
        ):
            self._run(["net", "conf", "setparm", name, parameter, value])
        self._apply(name, permissions)

    def remove_share(self, environment_id: int, share_name: Optional[str] = None) -> None:
        """共有を消す。無ければ何もしない。

        Args:
            environment_id: 環境の番号。
            share_name: 共有の名前。空なら環境から求める。
        """
        if share_name is None:
            with session_scope(self._sessions) as db:
                share_name, _rows = self._share_of(db, environment_id)
        listed = self._docker.exec_in_container(self._container, ["net", "conf", "listshares"])
        if listed.exit_code != 0:
            raise share_failed()
        if share_name in listed.output.split():
            self._run(["net", "conf", "delshare", share_name])

    def _apply(self, name: str, permissions: list[tuple[str, str]]) -> None:
        """接続できる利用者、読み取りだけの利用者、読み書きできる利用者の一覧を共有に設定する。"""
        everyone = [username for username, _permission in permissions]
        writers = [username for username, permission in permissions if permission == "write"]
        readers = [username for username, permission in permissions if permission == "read"]
        for parameter, users in (("valid users", everyone), ("write list", writers), ("read list", readers)):
            # 一覧が空のときに全員を許す設定にならないよう、居ない利用者の名前を入れる
            self._run(["net", "conf", "setparm", name, parameter, " ".join(users) if users else "nobody"])

    def apply_permissions(self, environment_id: int) -> None:
        """共有の権限の行を、SMB サーバーの共有に反映する。"""
        with session_scope(self._sessions) as db:
            name, rows = self._share_of(db, environment_id)
            permissions = [(row.user.username, row.permission) for row in rows]
        self._apply(name, permissions)

    def list_permissions(self, environment_id: int) -> list[dict[str, Any]]:
        """共有の権限の一覧を返す。"""
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                return []
            rows = db.scalars(
                select(SharePermission)
                .where(SharePermission.environment_id == environment_id)
                .order_by(SharePermission.user_id)
            )
            return [
                {
                    "username": row.user.username,
                    "display_name": row.user.display_name,
                    "permission": row.permission,
                    "is_owner": row.user_id == environment.owner_id,
                }
                for row in rows
            ]

    @staticmethod
    def _target_user(db: Session, username: Any) -> User:
        user = db.scalar(select(User).where(User.username == username)) if isinstance(username, str) else None
        if user is None or not user.is_active:
            raise invalid("その利用者は登録されていません", "username")
        return user

    def set_permission(self, environment_id: int, username: Any, permission: Any) -> list[dict[str, Any]]:
        """利用者の権限を足すか変えて、SMB サーバーに反映する。失敗したら DB の変更を取り消す。

        Args:
            environment_id: 環境の番号。
            username: 相手のユーザー名。
            permission: 権限（``read`` か ``write``）。

        Returns:
            更新後の権限の一覧。
        """
        if permission not in ("read", "write"):
            raise invalid("権限は読み取りだけか読み書きを選んでください", "permission")
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            user = self._target_user(db, username)
            if environment is None or user.id == environment.owner_id:
                raise invalid("持ち主の権限は変えられません", "username")
            row = db.get(SharePermission, (environment_id, user.id))
            if row is None:
                db.add(SharePermission(environment_id=environment_id, user_id=user.id, permission=permission))
            else:
                row.permission = permission
            db.flush()
            name, rows = self._share_of(db, environment_id)
            self._apply(name, [(r.user.username, r.permission) for r in rows])
        return self.list_permissions(environment_id)

    def remove_permission(self, environment_id: int, username: Any) -> list[dict[str, Any]]:
        """利用者の権限を消して、SMB サーバーに反映する。

        Args:
            environment_id: 環境の番号。
            username: 相手のユーザー名。

        Returns:
            更新後の権限の一覧。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            user = db.scalar(select(User).where(User.username == username)) if isinstance(username, str) else None
            if user is None:
                raise invalid("その利用者は登録されていません", "username")
            if environment is None or user.id == environment.owner_id:
                raise invalid("持ち主の権限は変えられません", "username")
            row = db.get(SharePermission, (environment_id, user.id))
            if row is not None:
                db.delete(row)
                db.flush()
                name, rows = self._share_of(db, environment_id)
                self._apply(name, [(r.user.username, r.permission) for r in rows])
        return self.list_permissions(environment_id)

    def reconcile_users(self) -> None:
        """SMB サーバーに、すべての有効な利用者の OS の利用者があることを確かめ、無ければ作る。"""
        with session_scope(self._sessions) as db:
            usernames = list(db.scalars(select(User.username).where(User.is_active.is_(True))))
        for username in usernames:
            self._run(["sh", "-c", ENSURE_USER_SCRIPT, username], check=False)
