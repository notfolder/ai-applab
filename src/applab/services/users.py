"""利用者の処理。登録、認証、無効化、有効化、パスワードの変更。"""

import logging
import re
from typing import Any, Callable, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from applab.database import session_scope
from applab.errors import DomainError, invalid, unauthenticated
from applab.models import Environment, ProductionEnvironment, User
from applab.security import PasswordHasher
from applab.services.environments import EnvironmentService
from applab.services.shares import ShareService

logger = logging.getLogger("applab.users")

NAME_PATTERN = re.compile(r"^[a-z0-9-]{3,30}$")
LOGIN_FAILED = "ユーザー名またはパスワードが違います"


def user_view(user: User) -> dict[str, Any]:
    """利用者を、API の応答の形にする。"""
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
    }


class UserService:
    """利用者の登録、認証、無効化、有効化、パスワードの変更を行う。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        hasher: PasswordHasher,
        shares: ShareService,
        environments: EnvironmentService,
        spawn: Optional[Callable[[Callable[[], None]], None]] = None,
        productions: Any = None,
    ) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            hasher: パスワードのハッシュ化と照合。
            shares: SMB サーバーの操作。
            environments: 環境の状態と操作。
            spawn: 時間のかかる処理を裏で実行する関数。空なら環境の処理と同じ方法を使う。
            productions: 本番環境の状態と操作（無効化で本番環境も停止する）。
        """
        self._sessions = sessions
        self._hasher = hasher
        self._shares = shares
        self._environments = environments
        self._spawn = spawn or environments.spawn
        self._productions = productions

    @staticmethod
    def validate_password(password: Any, field: str = "password") -> str:
        """パスワードが 8 文字以上であることを確かめる。"""
        if not isinstance(password, str) or len(password) < 8:
            raise invalid("パスワードは 8 文字以上にしてください", field)
        return password

    def authenticate(self, username: Any, password: Any) -> dict[str, Any]:
        """ユーザー名とパスワードで利用者を確かめる。

        Args:
            username: ユーザー名。
            password: パスワード。

        Returns:
            利用者。

        Raises:
            DomainError: ユーザー名が無い、パスワードが違う、無効化されているとき（どれも同じ文言の 401）。
        """
        if not isinstance(username, str) or not isinstance(password, str):
            raise unauthenticated(LOGIN_FAILED)
        with session_scope(self._sessions) as db:
            user = db.scalar(select(User).where(User.username == username))
            if user is None or not user.is_active or not self._hasher.verify(user.password_hash, password):
                raise unauthenticated(LOGIN_FAILED)
            return user_view(user)

    def get_active(self, user_id: Optional[int]) -> Optional[dict[str, Any]]:
        """番号で有効な利用者を読む。居ないか無効なら None。"""
        if user_id is None:
            return None
        with session_scope(self._sessions) as db:
            user = db.get(User, user_id)
            return user_view(user) if user is not None and user.is_active else None

    def list_users(self) -> list[dict[str, Any]]:
        """利用者の一覧を、本番環境を持つかを付けて返す。"""
        with session_scope(self._sessions) as db:
            owners = set(
                db.scalars(
                    select(Environment.owner_id).join(
                        ProductionEnvironment, ProductionEnvironment.environment_id == Environment.id
                    )
                )
            )
            views = []
            for user in db.scalars(select(User).order_by(User.id)):
                view = user_view(user)
                view["has_production"] = user.id in owners
                views.append(view)
            return views

    def list_environments_of(self, user_id: int) -> list[dict[str, Any]]:
        """利用者の環境の一覧（番号、名前、本番環境の有無）を返す（持ち主の変更の画面用）。"""
        with session_scope(self._sessions) as db:
            self._require(db, user_id)
            return [
                {"id": environment.id, "name": environment.name, "has_production": environment.production is not None}
                for environment in db.scalars(
                    select(Environment).where(Environment.owner_id == user_id).order_by(Environment.id)
                )
            ]

    def register(self, username: Any, display_name: Any, password: Any, is_admin: Any = False) -> dict[str, Any]:
        """利用者を登録し、SMB サーバーにも同じユーザー名とパスワードを設定する。

        Args:
            username: ユーザー名（半角の英小文字、数字、ハイフンで 3〜30 文字）。
            display_name: 表示名（1〜50 文字）。
            password: 仮のパスワード（8 文字以上）。
            is_admin: 管理者かどうか。

        Returns:
            登録した利用者。
        """
        if not isinstance(username, str) or not NAME_PATTERN.fullmatch(username):
            raise invalid("ユーザー名は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "username")
        if not isinstance(display_name, str) or not 1 <= len(display_name.strip()) <= 50:
            raise invalid("表示名は 1〜50 文字にしてください", "display_name")
        self.validate_password(password)
        with session_scope(self._sessions) as db:
            if db.scalar(select(User).where(User.username == username)) is not None:
                raise invalid("そのユーザー名は使われています", "username")
            user = User(
                username=username,
                display_name=display_name.strip(),
                password_hash=self._hasher.hash(password),
                role="admin" if is_admin is True else "user",
                is_active=True,
            )
            db.add(user)
            db.flush()
            self._shares.set_user_password(username, password)
            return user_view(user)

    def disable(self, acting_user_id: int, user_id: int) -> dict[str, Any]:
        """利用者を無効にし、SMB サーバーの利用者も無効にして、その人の稼働中の環境と本番環境を停止する。

        Args:
            acting_user_id: 操作している管理者の番号。
            user_id: 無効にする利用者の番号。

        Returns:
            更新後の利用者。
        """
        if acting_user_id == user_id:
            raise invalid("自分自身は無効化できません")
        with session_scope(self._sessions) as db:
            user = self._require(db, user_id)
            user.is_active = False
            db.flush()
            self._shares.disable_user(user.username)
            view = user_view(user)
        productions = self._productions

        def stop_all() -> None:
            self._environments.stop_environments_of_user(user_id)
            if productions is not None:
                productions.stop_productions_of_user(user_id)

        self._spawn(stop_all)
        return view

    def enable(self, user_id: int) -> dict[str, Any]:
        """利用者を有効にし、SMB サーバーの利用者も有効にする。"""
        with session_scope(self._sessions) as db:
            user = self._require(db, user_id)
            user.is_active = True
            db.flush()
            self._shares.enable_user(user.username)
            return user_view(user)

    def reset_password(self, user_id: int, password: Any) -> dict[str, Any]:
        """管理者が利用者のパスワードを再設定する。SMB サーバーのパスワードも同じ値に変える。"""
        self.validate_password(password)
        with session_scope(self._sessions) as db:
            user = self._require(db, user_id)
            user.password_hash = self._hasher.hash(password)
            db.flush()
            self._shares.set_user_password(user.username, password)
            if not user.is_active:
                self._shares.disable_user(user.username)
            return user_view(user)

    def change_password(self, user_id: int, current_password: Any, new_password: Any) -> None:
        """本人がパスワードを変える。SMB サーバーのパスワードも同じ値に変える。

        Args:
            user_id: 利用者の番号。
            current_password: 今のパスワード。
            new_password: 新しいパスワード（8 文字以上）。
        """
        with session_scope(self._sessions) as db:
            user = self._require(db, user_id)
            if not isinstance(current_password, str) or not self._hasher.verify(user.password_hash, current_password):
                raise invalid("今のパスワードが違います", "current_password")
            self.validate_password(new_password, "new_password")
            user.password_hash = self._hasher.hash(new_password)
            db.flush()
            self._shares.set_user_password(user.username, new_password)

    def ensure_initial_admin(self, username: str, password: str) -> bool:
        """利用者が 1 人も居なければ、設定のユーザー名とパスワードで管理者を作る。

        Args:
            username: 最初の管理者のユーザー名。
            password: 最初の管理者のパスワード。

        Returns:
            作ったら True。
        """
        with session_scope(self._sessions) as db:
            if db.scalar(select(func.count()).select_from(User)):
                return False
            if not username or not password:
                logger.error("最初の管理者のユーザー名とパスワードが設定されていません")
                return False
            db.add(
                User(
                    username=username,
                    display_name=username,
                    password_hash=self._hasher.hash(password),
                    role="admin",
                    is_active=True,
                )
            )
        try:
            self._shares.set_user_password(username, password)
        except DomainError:
            logger.error("最初の管理者を SMB サーバーに登録できませんでした")
        logger.info("最初の管理者を作りました")
        return True

    @staticmethod
    def _require(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if user is None:
            raise DomainError("not_found", "その利用者は登録されていません", None, 404)
        return user
