"""通知のメール。中身を作り、送り直しを含めて送り、送れたかを本番環境の警告に反映する。"""

import asyncio
import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from mail_client import MailClient, MailError, MailServerSettings
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.models import ConnectionSettings, Environment, ProductionEnvironment

logger = logging.getLogger("applab.notifications")

RETRY_WAIT_SECONDS = 60
RETRY_TIMES = 3

DOWN = "止まりました"
RECOVERED = "戻りました"
ROLLED_BACK = "起動しなかったので前の版に戻しました"
DOTENV_REVERTED = "起動しなかったので本番の .env を前に戻しました"
STARTUP_FAILED = "起動しませんでした"
OWNER_CHANGED = "持ち主になりました"
DATA_NOT_RESTORED = "本番のデータは戻っていません"
TEST_SUBJECT = "[applab] 通知のメールの確認"


@dataclass(frozen=True)
class NotificationMessage:
    """送る通知のメール 1 通。

    Attributes:
        to: 宛先。無ければ空。
        subject: 件名。
        body: 本文。
        production_id: 警告を反映する本番環境の番号。持ち主の変更の知らせは None。
    """

    to: str
    subject: str
    body: str
    production_id: Optional[int]


def _subject(environment_name: str, kind: str) -> str:
    return f"[applab] {environment_name}（本番）: {kind}"


class NotificationService:
    """通知のメールの中身を作り、送り直しを含めて送る。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
        mail_client: メールの連携ライブラリ。空なら設定から作る。
        retry_wait: 送り直すまでに待つ秒数。テストで短くする。
        clock: 基盤の時刻を返す関数。テストで差し替える。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        mail_client: Optional[MailClient] = None,
        retry_wait: float = RETRY_WAIT_SECONDS,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._mail = mail_client or MailClient(
            MailServerSettings(
                host=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=settings.smtp_password,
                sender=settings.mail_from,
                ca_file=settings.smtp_ca_file,
                tls_verify=settings.smtp_tls_verify,
            )
        )
        self._retry_wait = retry_wait
        self._clock = clock
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._tasks: set[asyncio.Future] = set()  # type: ignore[type-arg]

    # ---- イベントループ ----

    def attach_loop(self, loop: Optional[asyncio.AbstractEventLoop]) -> None:
        """送る処理を頼むイベントループを覚える（lifespan で呼ぶ）。None なら忘れる。"""
        self._loop = loop

    # ---- 中身の組み立て ----

    def build_message(self, production_id: int, kind: str) -> Optional[NotificationMessage]:
        """本番環境の知らせの通知のメールを組み立てる。

        Args:
            production_id: 本番環境の番号。
            kind: 知らせの種類（「止まりました」など）。

        Returns:
            通知のメール。本番環境が無ければ None。
        """
        settings = self._settings
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                return None
            environment = production.environment
            connection = db.get(ConnectionSettings, environment.owner_id)
            to = (connection.git_user_email or "") if connection is not None else ""
            name = environment.name
            environment_id = environment.id
            apps = [(app.name, settings.url_for_port(app.public_port)) for app in production.apps]
        lines = [
            f"日時: {self._clock().strftime('%Y-%m-%d %H:%M')}",
            f"本番環境: {name}（本番）",
            f"知らせ: {kind}",
            "公開アプリ:",
        ]
        lines += [f"{app_name} {url}" for app_name, url in apps]
        lines.append(f"本番環境の詳細画面: {settings.base_url}/environments/{environment_id}/production")
        if kind == ROLLED_BACK:
            lines.append(DATA_NOT_RESTORED)
        return NotificationMessage(to, _subject(name, kind), "\n".join(lines) + "\n", production_id)

    def build_owner_message(self, environment_id: int, admin_username: str) -> Optional[NotificationMessage]:
        """持ち主の変更の知らせを、今の持ち主（新しい持ち主）宛てに組み立てる。

        Args:
            environment_id: 環境の番号。
            admin_username: 持ち主を変えた管理者のユーザー名。

        Returns:
            通知のメール。環境が無ければ None。
        """
        with session_scope(self._sessions) as db:
            environment = db.get(Environment, environment_id)
            if environment is None:
                return None
            connection = db.get(ConnectionSettings, environment.owner_id)
            to = (connection.git_user_email or "") if connection is not None else ""
            name = environment.name
        body = "\n".join(
            [
                f"日時: {self._clock().strftime('%Y-%m-%d %H:%M')}",
                f"環境: {name}",
                f"知らせ: {OWNER_CHANGED}",
                f"変えた管理者: {admin_username}",
            ]
        )
        return NotificationMessage(to, _subject(name, OWNER_CHANGED), body + "\n", None)

    # ---- 確認のメール ----

    def send_test_message(self, to: str) -> None:
        """基盤の ``.env`` のメールサーバーの設定で、確認のメールを 1 通送る（送り直さない）。

        Args:
            to: 宛先のメールアドレス。

        Raises:
            MailError: 送れなかったとき（メールサーバーの応答か例外の内容）。
        """
        if not self._settings.smtp_host:
            raise MailError("メールサーバーが設定されていません（SMTP_HOST が空です）")
        body = "\n".join(
            [
                f"日時: {self._clock().strftime('%Y-%m-%d %H:%M')}",
                "基盤から通知のメールを送れることを確かめるためのメールです。",
            ]
        )
        self._mail.send_message(to, TEST_SUBJECT, body + "\n")

    # ---- 送信の依頼 ----

    def notify(self, production_id: int, kind: str) -> None:
        """本番環境の知らせを送るよう頼む。イベントループの中からも、別スレッドからも呼べる。"""
        message = self.build_message(production_id, kind)
        if message is not None:
            self.submit(message)

    def notify_owner_changed(self, environment_id: int, admin_username: str) -> None:
        """持ち主の変更の知らせを、新しい持ち主に送るよう頼む。"""
        message = self.build_owner_message(environment_id, admin_username)
        if message is not None:
            self.submit(message)

    def submit(self, message: NotificationMessage) -> None:
        """送り直しつきの送信を、覚えたイベントループの 1 つの仕事として始める。

        イベントループを覚えていなければ（管理用のコマンドやテスト）、呼んだスレッドでそのまま送る。
        """
        loop = self._loop
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if loop is None or loop.is_closed():
            if running is None:
                asyncio.run(self.send_with_retry(message))
            else:
                threading.Thread(target=lambda: asyncio.run(self.send_with_retry(message)), daemon=True).start()
            return
        if running is loop:
            task = loop.create_task(self.send_with_retry(message))
        else:
            task = asyncio.run_coroutine_threadsafe(self.send_with_retry(message), loop)  # type: ignore[assignment]
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def send_with_retry(self, message: NotificationMessage) -> bool:
        """通知のメールを送る。送れなければ間をあけて 3 回まで送り直す。

        送れたら本番環境の通知のメールの警告を消し、送れなければ警告を立てる。宛先かメールサーバーの設定が
        無ければ、送り直さずに送れなかったものとして扱う。

        Args:
            message: 送る通知のメール。

        Returns:
            送れたら True。
        """
        if not message.to or not self._settings.smtp_host:
            reason = "宛先のメールアドレスがありません" if not message.to else "メールサーバーが設定されていません"
            await asyncio.to_thread(self._give_up, message, reason)
            return False
        last_error = ""
        for attempt in range(RETRY_TIMES + 1):
            try:
                await asyncio.to_thread(self._mail.send_message, message.to, message.subject, message.body)
            except MailError as error:
                last_error = str(error)
                logger.error("通知のメールを送れませんでした（%d 回目）: %s %s", attempt + 1, message.subject, last_error)
                if attempt < RETRY_TIMES:
                    await asyncio.sleep(self._retry_wait)
                continue
            logger.info("通知のメールを送りました: %s", message.subject)
            if message.production_id is not None:
                await asyncio.to_thread(self._set_warning, message.production_id, False)
            return True
        await asyncio.to_thread(self._give_up, message, last_error)
        return False

    def _give_up(self, message: NotificationMessage, reason: str) -> None:
        logger.error(
            "通知のメールを送れませんでした: 本番環境 %s、件名 %s、%s",
            message.production_id if message.production_id is not None else "なし",
            message.subject,
            reason,
        )
        if message.production_id is not None:
            self._set_warning(message.production_id, True)

    def _set_warning(self, production_id: int, value: bool) -> None:
        with session_scope(self._sessions) as db:
            db.execute(
                update(ProductionEnvironment)
                .where(ProductionEnvironment.id == production_id)
                .values(warning_mail=value)
            )

    async def drain(self) -> None:
        """始めた送信の仕事が終わるのを待つ（テストと停止のときに使う）。"""
        pending = [task for task in list(self._tasks) if isinstance(task, asyncio.Task)]
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

