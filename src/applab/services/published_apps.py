"""公開アプリの処理。環境と本番環境の公開アプリの登録、取り下げ、開ける人の管理。"""

import re
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import DomainError, busy, invalid
from applab.models import AppViewer, Environment, ProductionEnvironment, PublishedApp, User

NAME_PATTERN = re.compile(r"^[a-z0-9-]{3,30}$")
ALLOCATION_RETRIES = 3


def owner_of(app: PublishedApp) -> int:
    """公開アプリの持ち主（環境か、本番環境の組になる環境の持ち主）の番号を返す。"""
    if app.environment is not None:
        return app.environment.owner_id
    assert app.production is not None
    return app.production.environment.owner_id


def app_view(app: PublishedApp, owner_id: int, settings: Settings) -> dict[str, Any]:
    """公開アプリを、API の応答の形にする。"""
    return {
        "id": app.id,
        "environment_id": app.environment_id,
        "production_id": app.production_id,
        "name": app.name,
        "internal_port": app.internal_port,
        "public_port": app.public_port,
        "url": settings.url_for_port(app.public_port) + "/",
        "visibility": app.visibility,
        "viewers": [
            {
                "username": viewer.user.username,
                "display_name": viewer.user.display_name,
                "is_owner": viewer.user_id == owner_id,
            }
            for viewer in sorted(app.viewers, key=lambda v: v.user_id)
        ],
    }


class PublishedAppService:
    """環境と本番環境の公開アプリの登録、取り下げ、開ける人の管理を行う。"""

    def __init__(self, sessions: sessionmaker[Session], settings: Settings) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            settings: 基盤の設定。
        """
        self._sessions = sessions
        self._settings = settings

    def allocate_public_port(self, db: Session) -> int:
        """公開用のポートの範囲の中で、使われていない最も小さい番号を選ぶ。

        Args:
            db: セッション。

        Returns:
            割り当てるポート番号。

        Raises:
            DomainError: 空きが無いとき。
        """
        used = set(db.scalars(select(PublishedApp.public_port)))
        for port in range(self._settings.app_port_start, self._settings.app_port_end + 1):
            if port not in used:
                return port
        raise invalid("公開用のポートに空きがありません", "port")

    def environment_id_of(self, app_id: int) -> int:
        """公開アプリがどの環境のものか（本番環境の公開アプリは、組になる環境）を返す。持ち主の確認に使う。

        Raises:
            DomainError: 公開アプリが無いとき（持ち主でないときと同じ 403）。
        """
        with session_scope(self._sessions) as db:
            app = db.get(PublishedApp, app_id)
            if app is None:
                raise DomainError("forbidden", "この環境を操作する権限がありません", None, 403)
            if app.environment_id is not None:
                return app.environment_id
            assert app.production is not None
            return app.production.environment_id

    def is_production_app(self, app_id: int) -> bool:
        """公開アプリが本番環境のものかを返す。無ければ False。"""
        with session_scope(self._sessions) as db:
            app = db.get(PublishedApp, app_id)
            return app is not None and app.production_id is not None

    def list_apps(self, environment_id: int, production_id: Optional[int] = None) -> list[dict[str, Any]]:
        """環境か本番環境の公開アプリの一覧を返す。"""
        with session_scope(self._sessions) as db:
            column = PublishedApp.production_id if production_id is not None else PublishedApp.environment_id
            key = production_id if production_id is not None else environment_id
            apps = list(db.scalars(select(PublishedApp).where(column == key).order_by(PublishedApp.id)))
            return [app_view(app, owner_of(app), self._settings) for app in apps]

    def register(
        self, environment_id: int, name: Any, port: Any, production_id: Optional[int] = None
    ) -> dict[str, Any]:
        """公開アプリを登録して URL を発行する。開ける人は持ち主だけで始まる。

        環境と本番環境は別に数え、名前とポート番号の重複もそれぞれの中で確かめる。公開用のポートは共通の範囲から
        割り当てる。

        Args:
            environment_id: 環境の番号（持ち主の確認は済んでいること）。
            name: 名前（半角の英小文字、数字、ハイフンで 3〜30 文字）。
            port: 環境か本番環境の中でアプリが待ち受けるポート番号（1024〜65535）。
            production_id: 本番環境の公開アプリにするときの本番環境の番号。

        Returns:
            登録した公開アプリ。
        """
        if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
            raise invalid("名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "name")
        if isinstance(port, str) and port.strip().isdigit():
            port = int(port.strip())
        if not isinstance(port, int) or isinstance(port, bool) or not 1024 <= port <= 65535:
            raise invalid("ポート番号は 1024〜65535 にしてください", "port")
        limit = self._settings.max_published_apps_per_environment
        for _attempt in range(ALLOCATION_RETRIES):
            try:
                with session_scope(self._sessions) as db:
                    environment = db.get(Environment, environment_id)
                    if environment is None:
                        raise invalid("その環境はありません")
                    if production_id is not None:
                        production = db.get(ProductionEnvironment, production_id)
                        if production is None or production.environment_id != environment_id:
                            raise DomainError("not_found", "本番環境はありません", None, 404)
                        condition = PublishedApp.production_id == production_id
                    else:
                        condition = PublishedApp.environment_id == environment_id
                    apps = list(db.scalars(select(PublishedApp).where(condition)))
                    if any(app.name == name for app in apps):
                        raise invalid("その名前の公開アプリがあります", "name")
                    if any(app.internal_port == port for app in apps):
                        raise invalid("そのポート番号は登録済みです", "port")
                    if len(apps) >= limit:
                        raise invalid(f"公開アプリは {limit} 個までです", "name")
                    app = PublishedApp(
                        environment_id=None if production_id is not None else environment_id,
                        production_id=production_id,
                        name=name,
                        internal_port=port,
                        public_port=self.allocate_public_port(db),
                        visibility="specified",
                    )
                    db.add(app)
                    db.flush()
                    db.add(AppViewer(app_id=app.id, user_id=environment.owner_id))
                    db.flush()
                    db.refresh(app)
                    return app_view(app, environment.owner_id, self._settings)
            except IntegrityError:
                # 同時の登録でポートが重なったら、割り当てからやり直す
                continue
        raise busy()

    def unpublish(self, app_id: int) -> None:
        """公開を取り下げる。"""
        with session_scope(self._sessions) as db:
            app = db.get(PublishedApp, app_id)
            if app is not None:
                db.delete(app)

    def _load(self, db: Session, app_id: int) -> PublishedApp:
        app = db.get(PublishedApp, app_id)
        if app is None:
            raise invalid("その公開アプリはありません")
        return app

    def set_visibility(self, app_id: int, visibility: Any) -> dict[str, Any]:
        """開ける人の範囲を切り替える。

        Args:
            app_id: 公開アプリの番号。
            visibility: ``all``（登録者全員）か ``specified``（指定した人だけ）。
        """
        if visibility not in ("all", "specified"):
            raise invalid("開ける人の範囲を選んでください", "visibility")
        with session_scope(self._sessions) as db:
            app = self._load(db, app_id)
            app.visibility = visibility
            db.flush()
            return app_view(app, owner_of(app), self._settings)

    def add_viewer(self, app_id: int, username: Any) -> dict[str, Any]:
        """開ける人を足す。登録されていないか無効なユーザー名は断る。"""
        with session_scope(self._sessions) as db:
            app = self._load(db, app_id)
            user = db.scalar(select(User).where(User.username == username)) if isinstance(username, str) else None
            if user is None or not user.is_active:
                raise invalid("その利用者は登録されていません", "username")
            if db.get(AppViewer, (app_id, user.id)) is None:
                db.add(AppViewer(app_id=app_id, user_id=user.id))
                db.flush()
                db.refresh(app)
            return app_view(app, owner_of(app), self._settings)

    def remove_viewer(self, app_id: int, username: Any) -> dict[str, Any]:
        """開ける人を外す。持ち主は外せない。"""
        with session_scope(self._sessions) as db:
            app = self._load(db, app_id)
            user = db.scalar(select(User).where(User.username == username)) if isinstance(username, str) else None
            if user is None:
                raise invalid("その利用者は登録されていません", "username")
            if user.id == owner_of(app):
                raise invalid("持ち主は外せません", "username")
            row = db.get(AppViewer, (app_id, user.id))
            if row is not None:
                db.delete(row)
                db.flush()
                db.refresh(app)
            return app_view(app, owner_of(app), self._settings)

    def count_for(self, db: Session, environment_id: int) -> int:
        """環境の公開アプリの数を返す。"""
        return int(
            db.scalar(
                select(func.count()).select_from(PublishedApp).where(PublishedApp.environment_id == environment_id)
            )
            or 0
        )
