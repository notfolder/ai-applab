"""関門の判定。環境と本番環境の公開アプリと、環境の画面への通信を通してよいかを判定する。"""

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import quote

from claudecodeui_client import ClaudecodeuiClient, ClaudecodeuiError
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import ENVIRONMENT_UI_PORT, Settings
from applab.database import session_scope
from applab.errors import DomainError
from applab.models import AppViewer, Environment, PublishedApp, User
from applab.security import IDENTITY_HEADER, IdentitySigner, SessionManager

logger = logging.getLogger("applab.gate")

UPSTREAM_HEADER = "X-Applab-Upstream"
# 本番の公開アプリを通してよい本番環境の状態
PRODUCTION_SERVING_STATES = ("running", "releasing", "rolling_back", "changing", "startup_failed")
ENTERED_SECONDS = 60 * 60


@dataclass
class GateDecision:
    """関門の判定の結果。

    Attributes:
        status: HTTP の状態（通してよいとき 200）。
        message: 断るときに利用者に見せる文言。
        headers: 応答に付けるヘッダー（送り先、署名付きの証明書、ログイン画面への案内）。
    """

    status: int
    message: str = ""
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        """通してよいかどうか。"""
        return self.status == 200


class GateService:
    """環境と本番環境の公開アプリと、環境の画面への通信を通してよいかを判定する。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        session_manager: SessionManager,
        signer: IdentitySigner,
        claudecodeui: Callable[[str], ClaudecodeuiClient],
    ) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            settings: 基盤の設定。
            session_manager: ログインのクッキーの検証。
            signer: 署名付きの証明書の発行。
            claudecodeui: 接続先の URL から claudecodeui の連携ライブラリを作る関数。
        """
        self._sessions = sessions
        self._settings = settings
        self._session_manager = session_manager
        self._signer = signer
        self._claudecodeui = claudecodeui

    def _login_redirect(self, port: int, uri: str) -> GateDecision:
        """ログイン画面への案内（302）を作る。戻り先に元の URL を付ける。"""
        path = uri if uri.startswith("/") else "/"
        original = self._settings.url_for_port(port) + path
        location = f"{self._settings.base_url}/login?next={quote(original, safe='')}"
        return GateDecision(302, "ログインしてください", {"Location": location})

    def _current_user(self, db: Session, cookie: Optional[str]) -> Optional[User]:
        user_id = self._session_manager.verify(cookie)
        if user_id is None:
            return None
        user = db.get(User, user_id)
        return user if user is not None and user.is_active else None

    def decide_app_access(self, port: int, cookie: Optional[str], uri: str = "/") -> GateDecision:
        """公開アプリ（環境か本番環境）への通信を通してよいかを判定する。

        本番環境の公開アプリは、送り先を本番環境のコンテナの名前と中のポート番号にし、本番環境の状態が
        稼働中、リリース中、前の版に戻し中、変更中、起動しませんでしたのどれかでなければ 503 にする。

        Args:
            port: Caddy が通信を受けたポート番号。
            cookie: 利用者のログインのクッキーの値。
            uri: 元の通信のパス（ログイン画面からの戻り先に使う）。

        Returns:
            通してよいとき 200 と、送り先と署名付きの証明書のヘッダー。断るとき、その状態と文言。
        """
        with session_scope(self._sessions) as db:
            user = self._current_user(db, cookie)
            if user is None:
                return self._login_redirect(port, uri)
            app = db.scalar(select(PublishedApp).where(PublishedApp.public_port == port))
            if app is None:
                return GateDecision(404, "このアプリは公開されていません")
            if app.visibility != "all" and db.get(AppViewer, (app.id, user.id)) is None:
                logger.info("権限の無い操作を断りました: 利用者 %d、公開アプリ %d", user.id, app.id)
                return GateDecision(403, "このアプリを開く権限がありません")
            if app.production is not None:
                if app.production.state not in PRODUCTION_SERVING_STATES:
                    return GateDecision(503, "アプリは現在動いていません")
                upstream = f"{self._settings.production_container(app.production.id)}:{app.internal_port}"
            else:
                environment = app.environment
                if environment is None or environment.state != "running":
                    return GateDecision(503, "アプリは現在動いていません")
                upstream = f"{self._settings.environment_container(environment.id)}:{app.internal_port}"
            token = self._signer.issue_identity_token(user.username, user.display_name, app.name)
            return GateDecision(200, "", {UPSTREAM_HEADER: upstream, IDENTITY_HEADER: token})

    def decide_environment_access(
        self, port: int, cookie: Optional[str], origin: Optional[str] = None, uri: str = "/"
    ) -> GateDecision:
        """環境の画面への通信を通してよいかを判定する。開けるのは持ち主だけ。

        Args:
            port: Caddy が通信を受けたポート番号。
            cookie: 利用者のログインのクッキーの値。
            origin: 通信の ``Origin`` ヘッダー。
            uri: 元の通信のパス。

        Returns:
            通してよいとき 200 と送り先のヘッダー。断るとき、その状態と文言。
        """
        with session_scope(self._sessions) as db:
            user = self._current_user(db, cookie)
            if user is None:
                return self._login_redirect(port, uri)
            environment = db.scalar(select(Environment).where(Environment.screen_port == port))
            if environment is None or environment.owner_id != user.id:
                logger.info("権限の無い操作を断りました: 利用者 %d、環境の画面用のポート %d", user.id, port)
                return GateDecision(403, "この環境を操作する権限がありません")
            if origin and origin.rstrip("/") != self._settings.url_for_port(port):
                return GateDecision(403, "この環境を操作する権限がありません")
            if environment.state != "running":
                return GateDecision(503, "環境は現在動いていません")
            upstream = f"{self._settings.environment_container(environment.id)}:{ENVIRONMENT_UI_PORT}"
            return GateDecision(200, "", {UPSTREAM_HEADER: upstream})

    def prepare_enter_page(self, port: int, cookie: Optional[str]) -> tuple[str, str, str]:
        """環境の画面に入るページを用意する。claudecodeui にログインして画面のトークンを取得し、移り先を決める。

        ログインのあと、その環境の行に「最初の会話の識別子があり、まだ開いていなければ開いたにする」の条件付きの
        更新文を 1 回実行する。更新できた行が 1 件なら移り先は最初の会話の画面、0 件なら claudecodeui の先頭。

        Args:
            port: Caddy が通信を受けたポート番号。
            cookie: 利用者のログインのクッキーの値。

        Returns:
            画面のトークン、「入った」ことを示すクッキーの名前、移り先（`/` で始まる同じ環境の画面の中のパス）。

        Raises:
            DomainError: 判定を通らないとき（その状態と文言）。claudecodeui にログインできないときと、
                最初の会話を開いたかの記録に失敗したとき（502）。
        """
        decision = self.decide_environment_access(port, cookie)
        if not decision.allowed:
            raise DomainError("gate", decision.message, None, decision.status)
        with session_scope(self._sessions) as db:
            environment = db.scalar(select(Environment).where(Environment.screen_port == port))
            if environment is None or not environment.ui_password:
                raise DomainError("gate", "環境の画面を開けませんでした", None, 502)
            environment_id = environment.id
            username = environment.owner.username
            password = environment.ui_password
            url = f"http://{decision.headers[UPSTREAM_HEADER]}"
        try:
            token = self._claudecodeui(url).login(username, password)
        except ClaudecodeuiError as error:
            logger.error("環境の画面に入れませんでした: %s", type(error).__name__)
            raise DomainError("gate", "環境の画面を開けませんでした", None, 502) from error
        try:
            with session_scope(self._sessions) as db:
                result = db.execute(
                    update(Environment)
                    .where(
                        Environment.id == environment_id,
                        Environment.first_conversation_id.is_not(None),
                        Environment.first_conversation_opened.is_(False),
                    )
                    .values(first_conversation_opened=True)
                    .returning(Environment.first_conversation_id)
                )
                opened = result.scalar_one_or_none()
        except Exception as error:
            logger.error(
                "最初の会話を開いたかを記録できませんでした: 環境 %s %s", environment_id, type(error).__name__
            )
            raise DomainError("gate", "環境の画面を開けませんでした", None, 502) from error
        destination = ClaudecodeuiClient.conversation_page_path(opened) if opened else "/"
        return token, f"applab_entered_{port}", destination
