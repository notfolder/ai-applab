"""メールの連携ライブラリの単体テスト。smtplib.SMTP を代役に差し替える。"""

import smtplib
import ssl
from email import message_from_bytes
from email.header import decode_header, make_header

import pytest
from mail_client import TIMEOUT_SECONDS, MailClient, MailError, MailServerSettings

PASSWORD = "smtp-password-secret-9911"


def server(**values):
    defaults = {
        "host": "mail.test",
        "port": 587,
        "username": "notify",
        "password": PASSWORD,
        "sender": "noreply@example.test",
    }
    return MailServerSettings(**{**defaults, **values})


class FakeSmtp:
    """smtplib.SMTP の代役。呼ばれた順を記録し、指定の段階で例外を出す。"""

    instances = []

    def __init__(self, host, port, timeout=None, fail_at=None, error=None, extensions=("starttls",), refused=None):
        self.calls = [("connect", host, port, timeout)]
        self.fail_at = fail_at
        self.error = error
        self.extensions = extensions
        self.refused = refused or {}
        self.context = None
        self.sent = None
        FakeSmtp.instances.append(self)

    def _step(self, name):
        self.calls.append((name,))
        if self.fail_at == name:
            raise self.error

    def ehlo(self):
        self._step("ehlo")

    def has_extn(self, name):
        return name in self.extensions

    def starttls(self, context=None):
        self.context = context
        self._step("starttls")

    def login(self, username, password):
        self.calls.append(("login", username, password))
        if self.fail_at == "login":
            raise self.error

    def send_message(self, message, from_addr=None, to_addrs=None):
        self.sent = (message, from_addr, to_addrs)
        self._step("send")
        return self.refused

    def quit(self):
        self._step("quit")

    def close(self):
        self.calls.append(("close",))


def factory(**behaviour):
    FakeSmtp.instances = []

    def make(host, port, timeout=None):
        return FakeSmtp(host, port, timeout=timeout, **behaviour)

    return make


def names(smtp):
    return [call[0] for call in smtp.calls]


def test_EHLOとSTARTTLSとEHLOとAUTHと送信とQUITの順に呼ぶ():
    client = MailClient(server(), smtp_factory=factory())
    client.send_message("owner@example.test", "件名", "本文")
    smtp = FakeSmtp.instances[0]
    assert smtp.calls[0] == ("connect", "mail.test", 587, TIMEOUT_SECONDS)
    assert TIMEOUT_SECONDS == 30
    assert names(smtp) == ["connect", "ehlo", "starttls", "ehlo", "login", "send", "quit"]
    assert ("login", "notify", PASSWORD) in smtp.calls
    _message, from_addr, to_addrs = smtp.sent
    assert from_addr == "noreply@example.test"
    assert to_addrs == ["owner@example.test"]


def test_日本語の件名と本文をUTF8で送る():
    client = MailClient(server(), smtp_factory=factory())
    subject = "[applab] 在庫管理（本番）: 止まりました"
    body = "日時: 2026-11-30 10:00\n本番環境: 在庫管理（本番）\n知らせ: 止まりました\n"
    client.send_message("owner@example.test", subject, body)
    message = FakeSmtp.instances[0].sent[0]
    parsed = message_from_bytes(message.as_bytes())
    assert str(make_header(decode_header(parsed["Subject"]))) == subject
    assert parsed["From"] == "noreply@example.test"
    assert parsed["To"] == "owner@example.test"
    assert parsed.get_content_type() == "text/plain"
    assert parsed.get_content_charset() == "utf-8"
    assert parsed.get_payload(decode=True).decode("utf-8") == body


def test_ユーザー名が空なら認証しない():
    client = MailClient(server(username="", password=""), smtp_factory=factory())
    client.send_message("owner@example.test", "s", "b")
    assert "login" not in names(FakeSmtp.instances[0])


def test_認証の失敗は送信の失敗の例外にし_パスワードを含めない():
    error = smtplib.SMTPAuthenticationError(535, b"5.7.8 Authentication failed")
    client = MailClient(server(), smtp_factory=factory(fail_at="login", error=error))
    with pytest.raises(MailError) as caught:
        client.send_message("owner@example.test", "s", "b")
    assert "535" in str(caught.value)
    assert PASSWORD not in str(caught.value)
    assert names(FakeSmtp.instances[0])[-1] == "close"


@pytest.mark.parametrize(
    "error,code",
    [
        (smtplib.SMTPDataError(451, b"4.3.0 Try again later"), "451"),
        (smtplib.SMTPDataError(554, b"5.7.1 Rejected"), "554"),
        (smtplib.SMTPSenderRefused(550, b"5.1.0 Sender rejected", "noreply@example.test"), "550"),
        (smtplib.SMTPRecipientsRefused({"owner@example.test": (550, b"5.1.1 No such user")}), "550"),
    ],
)
def test_4xxと5xxの応答は送信の失敗の例外にする(error, code):
    client = MailClient(server(), smtp_factory=factory(fail_at="send", error=error))
    with pytest.raises(MailError) as caught:
        client.send_message("owner@example.test", "s", "b")
    assert code in str(caught.value)


def test_一部の宛先を断られたら送信の失敗の例外にする():
    refused = {"owner@example.test": (450, b"4.2.0 Mailbox busy")}
    client = MailClient(server(), smtp_factory=factory(refused=refused))
    with pytest.raises(MailError) as caught:
        client.send_message("owner@example.test", "s", "b")
    assert "450" in str(caught.value)


def test_つながらないときは送信の失敗の例外にする():
    def refuse(host, port, timeout=None):
        raise ConnectionRefusedError(111, "Connection refused")

    with pytest.raises(MailError) as caught:
        MailClient(server(), smtp_factory=refuse).send_message("owner@example.test", "s", "b")
    assert "接続できませんでした" in str(caught.value)


def test_時間切れは送信の失敗の例外にする():
    client = MailClient(server(), smtp_factory=factory(fail_at="ehlo", error=TimeoutError("timed out")))
    with pytest.raises(MailError):
        client.send_message("owner@example.test", "s", "b")


def test_STARTTLSに対応していなければ送信の失敗の例外にする():
    client = MailClient(server(), smtp_factory=factory(extensions=()))
    with pytest.raises(MailError) as caught:
        client.send_message("owner@example.test", "s", "b")
    assert "STARTTLS" in str(caught.value)
    assert "login" not in names(FakeSmtp.instances[0])


def test_STARTTLSの失敗は送信の失敗の例外にする():
    error = ssl.SSLCertVerificationError("certificate verify failed")
    client = MailClient(server(), smtp_factory=factory(fail_at="starttls", error=error))
    with pytest.raises(MailError):
        client.send_message("owner@example.test", "s", "b")
    assert "login" not in names(FakeSmtp.instances[0])


def test_証明書は既定でシステムの証明書で確かめる():
    client = MailClient(server(), smtp_factory=factory())
    client.send_message("owner@example.test", "s", "b")
    context = FakeSmtp.instances[0].context
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_発行元のファイルがあればその証明書で確かめる(monkeypatch):
    seen = {}
    original = ssl.create_default_context

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return original()

    monkeypatch.setattr(ssl, "create_default_context", spy)
    client = MailClient(server(ca_file="/run/secrets/ca.pem"), smtp_factory=factory())
    client.send_message("owner@example.test", "s", "b")
    assert seen == {"cafile": "/run/secrets/ca.pem"}
    assert FakeSmtp.instances[0].context.verify_mode == ssl.CERT_REQUIRED


def test_確かめない設定のときだけ証明書を確かめない():
    client = MailClient(server(tls_verify=False, ca_file="/run/secrets/ca.pem"), smtp_factory=factory())
    client.send_message("owner@example.test", "s", "b")
    context = FakeSmtp.instances[0].context
    assert context.verify_mode == ssl.CERT_NONE
    assert context.check_hostname is False


def test_送り直しはしない():
    error = smtplib.SMTPDataError(451, b"4.3.0 Try again later")
    client = MailClient(server(), smtp_factory=factory(fail_at="send", error=error))
    with pytest.raises(MailError):
        client.send_message("owner@example.test", "s", "b")
    assert len(FakeSmtp.instances) == 1
