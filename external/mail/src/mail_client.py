"""社内のメール中継サーバーの連携ライブラリ。SMTP（STARTTLS と SMTP AUTH）でメールを 1 通送る。

業務ロジック（宛先の決め方、送り直し）は持たない。標準ライブラリ ``smtplib`` の薄い包み。
"""

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

TIMEOUT_SECONDS = 30


class MailError(Exception):
    """メールを送れなかったときの例外。メールサーバーの応答か例外の内容を持つ（パスワードは含めない）。"""


@dataclass(frozen=True)
class MailServerSettings:
    """メールサーバーの設定。

    Attributes:
        host: メールサーバーのホスト名。
        port: ポート番号。
        username: 送信専用のアカウントのユーザー名。空なら認証しない。
        password: 送信専用のアカウントのパスワード。
        sender: 送信元のアドレス。
        ca_file: STARTTLS の証明書を確かめる発行元のファイル。空ならシステムの既定の証明書。
        tls_verify: STARTTLS の証明書を確かめるか。
    """

    host: str
    port: int
    username: str
    password: str
    sender: str
    ca_file: str = ""
    tls_verify: bool = True


class MailClient:
    """SMTP でメールを 1 通送る。

    Args:
        settings: メールサーバーの設定。
        smtp_factory: SMTP の接続を作る関数。テストで差し替える。
    """

    def __init__(self, settings: MailServerSettings, smtp_factory=smtplib.SMTP) -> None:  # type: ignore[no-untyped-def]
        self._settings = settings
        self._smtp_factory = smtp_factory

    def tls_context(self) -> ssl.SSLContext:
        """STARTTLS で使う証明書の確かめ方を作る。"""
        if not self._settings.tls_verify:
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            return context
        if self._settings.ca_file:
            return ssl.create_default_context(cafile=self._settings.ca_file)
        return ssl.create_default_context()

    def send_message(self, to: str, subject: str, body: str) -> None:
        """メールを 1 通送る。EHLO、STARTTLS、EHLO、AUTH、MAIL FROM、RCPT TO、DATA、QUIT の順に行う。

        Args:
            to: 宛先のメールアドレス。
            subject: 件名（UTF-8）。
            body: 本文（テキスト、UTF-8）。

        Raises:
            MailError: つながらない、STARTTLS ができない、認証に失敗した、応答が 4xx か 5xx のとき。
        """
        settings = self._settings
        message = EmailMessage()
        message["From"] = settings.sender
        message["To"] = to
        message["Subject"] = subject
        message["Date"] = formatdate(localtime=True)
        message["Message-ID"] = make_msgid()
        message.set_content(body, charset="utf-8")
        try:
            context = self.tls_context()
            smtp = self._smtp_factory(settings.host, settings.port, timeout=TIMEOUT_SECONDS)
        except (OSError, smtplib.SMTPException, ssl.SSLError) as error:
            raise MailError(f"メールサーバーに接続できませんでした: {_describe(error)}") from None
        try:
            smtp.ehlo()
            if not smtp.has_extn("starttls"):
                raise MailError("メールサーバーが STARTTLS に対応していません")
            smtp.starttls(context=context)
            smtp.ehlo()
            if settings.username:
                smtp.login(settings.username, settings.password)
            refused = smtp.send_message(message, from_addr=settings.sender, to_addrs=[to])
            if refused:
                raise MailError(f"宛先を受け付けませんでした: {_describe_refused(refused)}")
        except MailError:
            _close(smtp)
            raise
        except smtplib.SMTPAuthenticationError as error:
            _close(smtp)
            raise MailError(f"認証に失敗しました: {_describe(error)}") from None
        except (OSError, smtplib.SMTPException, ssl.SSLError) as error:
            _close(smtp)
            raise MailError(f"メールを送れませんでした: {_describe(error)}") from None
        try:
            smtp.quit()
        except (OSError, smtplib.SMTPException):
            _close(smtp)


def _describe(error: BaseException) -> str:
    if isinstance(error, smtplib.SMTPResponseException):
        text = error.smtp_error.decode("utf-8", "replace") if isinstance(error.smtp_error, bytes) else str(error.smtp_error)
        return f"{error.smtp_code} {text}"
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return _describe_refused(error.recipients)
    return f"{type(error).__name__}: {error}"


def _describe_refused(refused: dict) -> str:  # type: ignore[type-arg]
    parts = []
    for address, (code, text) in refused.items():
        reply = text.decode("utf-8", "replace") if isinstance(text, bytes) else str(text)
        parts.append(f"{address} {code} {reply}")
    return ", ".join(parts)


def _close(smtp) -> None:  # type: ignore[no-untyped-def]
    try:
        smtp.close()
    except Exception:  # noqa: BLE001 - 後始末の失敗は無視する
        pass
