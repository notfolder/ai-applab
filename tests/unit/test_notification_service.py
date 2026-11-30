"""通知のメールの処理の単体テスト。メールの連携ライブラリを代役にし、待ち時間を短くする。"""

import asyncio
from datetime import datetime

import pytest
from mail_client import MailError

from applab.config import Settings
from applab.database import create_session_factory, engine_of, session_scope
from applab.models import ConnectionSettings, Environment, ProductionEnvironment, PublishedApp, User
from applab.services import notifications as n
from applab.services.notifications import NotificationService

NOW = datetime(2026, 11, 30, 9, 5)


class FakeMail:
    """メールの連携ライブラリの代役。決めた回数だけ失敗する。"""

    def __init__(self, failures=0):
        self.failures = failures
        self.sent = []
        self.attempts = 0

    def send_message(self, to, subject, body):
        self.attempts += 1
        if self.failures > 0:
            self.failures -= 1
            raise MailError("451 4.3.0 Try again later")
        self.sent.append((to, subject, body))


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "applab.db"))
    yield factory
    engine_of(factory).dispose()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        settings_file=str(tmp_path / "none.yaml"),
        public_host="applab.test",
        public_port=8080,
        smtp_host="mail.test",
        mail_from="noreply@example.test",
    )


def populate(sessions, email="owner@example.test"):
    with session_scope(sessions) as db:
        owner = User(username="taro", display_name="太郎", password_hash="h", role="user")
        db.add(owner)
        db.flush()
        if email is not None:
            db.add(
                ConnectionSettings(
                    user_id=owner.id,
                    ai_mode="subscription",
                    git_kind="gitlab",
                    git_host="git.test",
                    git_token="t",
                    git_user_name="太郎",
                    git_user_email=email,
                )
            )
        environment = Environment(
            owner_id=owner.id, name="在庫管理", state="running", screen_port=21000, subnet_index=0, internal_token="tk"
        )
        db.add(environment)
        db.flush()
        production = ProductionEnvironment(environment_id=environment.id, state="running", memory_gb=2, cpus=1, subnet_index=0)
        db.add(production)
        db.flush()
        db.add_all(
            [
                PublishedApp(production_id=production.id, name="web", internal_port=3000, public_port=20010),
                PublishedApp(production_id=production.id, name="api", internal_port=3001, public_port=20011),
            ]
        )
        return environment.id, production.id


def service(sessions, settings, mail, retry_wait=0.0):
    return NotificationService(sessions, settings, mail_client=mail, retry_wait=retry_wait, clock=lambda: NOW)


def warning(sessions, production_id):
    with session_scope(sessions) as db:
        return db.get(ProductionEnvironment, production_id).warning_mail


@pytest.mark.parametrize(
    "kind", [n.DOWN, n.RECOVERED, n.ROLLED_BACK, n.DOTENV_REVERTED, n.STARTUP_FAILED]
)
def test_本番環境の知らせの件名と本文(sessions, settings, kind):
    environment_id, production_id = populate(sessions)
    message = service(sessions, settings, FakeMail()).build_message(production_id, kind)
    assert message.to == "owner@example.test"
    assert message.subject == f"[applab] 在庫管理（本番）: {kind}"
    lines = message.body.splitlines()
    assert lines[:6] == [
        "日時: 2026-11-30 09:05",
        "本番環境: 在庫管理（本番）",
        f"知らせ: {kind}",
        "公開アプリ:",
        "web http://applab.test:20010",
        "api http://applab.test:20011",
    ]
    assert lines[6] == f"本番環境の詳細画面: http://applab.test:8080/environments/{environment_id}/production"
    if kind == n.ROLLED_BACK:
        assert lines[7:] == ["本番のデータは戻っていません"]
    else:
        assert lines[7:] == []
    assert message.production_id == production_id


def test_6つの知らせの種類の文言():
    assert [n.DOWN, n.RECOVERED, n.ROLLED_BACK, n.DOTENV_REVERTED, n.STARTUP_FAILED, n.OWNER_CHANGED] == [
        "止まりました",
        "戻りました",
        "起動しなかったので前の版に戻しました",
        "起動しなかったので本番の .env を前に戻しました",
        "起動しませんでした",
        "持ち主になりました",
    ]


def test_持ち主の変更の知らせは今の持ち主に送り変えた管理者を書く(sessions, settings):
    environment_id, _production_id = populate(sessions)
    message = service(sessions, settings, FakeMail()).build_owner_message(environment_id, "admin")
    assert message.to == "owner@example.test"
    assert message.subject == "[applab] 在庫管理（本番）: 持ち主になりました"
    assert message.body.splitlines() == [
        "日時: 2026-11-30 09:05",
        "環境: 在庫管理",
        "知らせ: 持ち主になりました",
        "変えた管理者: admin",
    ]
    assert message.production_id is None


def test_送れたら警告を消す(sessions, settings):
    _environment_id, production_id = populate(sessions)
    with session_scope(sessions) as db:
        db.get(ProductionEnvironment, production_id).warning_mail = True
    mail = FakeMail()
    notifier = service(sessions, settings, mail)
    message = notifier.build_message(production_id, n.DOWN)
    assert asyncio.run(notifier.send_with_retry(message)) is True
    assert mail.sent[0][0] == "owner@example.test"
    assert warning(sessions, production_id) is False


def test_送れなければ3回まで送り直し_4回目も送れなければ警告を立てる(sessions, settings):
    _environment_id, production_id = populate(sessions)
    mail = FakeMail(failures=10)
    notifier = service(sessions, settings, mail)
    message = notifier.build_message(production_id, n.DOWN)
    assert asyncio.run(notifier.send_with_retry(message)) is False
    assert mail.attempts == 4
    assert warning(sessions, production_id) is True


def test_送り直しで送れたら警告を立てない(sessions, settings):
    _environment_id, production_id = populate(sessions)
    mail = FakeMail(failures=3)
    notifier = service(sessions, settings, mail)
    assert asyncio.run(notifier.send_with_retry(notifier.build_message(production_id, n.DOWN))) is True
    assert mail.attempts == 4
    assert warning(sessions, production_id) is False


def test_送り直しの前に待つ(sessions, settings, monkeypatch):
    _environment_id, production_id = populate(sessions)
    waits = []
    real_sleep = asyncio.sleep

    async def fake_sleep(seconds):
        waits.append(seconds)
        await real_sleep(0)

    monkeypatch.setattr(n.asyncio, "sleep", fake_sleep)
    notifier = service(sessions, settings, FakeMail(failures=10), retry_wait=60)
    asyncio.run(notifier.send_with_retry(notifier.build_message(production_id, n.DOWN)))
    assert waits == [60, 60, 60]


def test_宛先が無ければ送り直さずに警告を立てる(sessions, settings):
    _environment_id, production_id = populate(sessions, email=None)
    mail = FakeMail()
    notifier = service(sessions, settings, mail)
    assert asyncio.run(notifier.send_with_retry(notifier.build_message(production_id, n.DOWN))) is False
    assert mail.attempts == 0
    assert warning(sessions, production_id) is True


def test_メールサーバーの設定が無ければ送り直さずに警告を立てる(sessions, tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), smtp_host="")
    _environment_id, production_id = populate(sessions)
    mail = FakeMail()
    notifier = service(sessions, settings, mail)
    assert asyncio.run(notifier.send_with_retry(notifier.build_message(production_id, n.DOWN))) is False
    assert mail.attempts == 0
    assert warning(sessions, production_id) is True


def test_持ち主の変更の知らせを送れなくても本番環境の警告は変えない(sessions, settings):
    environment_id, production_id = populate(sessions)
    notifier = service(sessions, settings, FakeMail(failures=10))
    assert asyncio.run(notifier.send_with_retry(notifier.build_owner_message(environment_id, "admin"))) is False
    assert warning(sessions, production_id) is False


def test_別スレッドからイベントループに送信を頼める(sessions, settings):
    _environment_id, production_id = populate(sessions)
    mail = FakeMail()
    notifier = service(sessions, settings, mail)

    async def scenario():
        notifier.attach_loop(asyncio.get_running_loop())
        await asyncio.to_thread(notifier.notify, production_id, n.STARTUP_FAILED)
        for _ in range(100):
            if mail.sent:
                break
            await asyncio.sleep(0.01)

    asyncio.run(scenario())
    assert mail.sent[0][1] == "[applab] 在庫管理（本番）: 起動しませんでした"


def test_イベントループの中からも送信を頼める(sessions, settings):
    _environment_id, production_id = populate(sessions)
    mail = FakeMail()
    notifier = service(sessions, settings, mail)

    async def scenario():
        notifier.attach_loop(asyncio.get_running_loop())
        notifier.notify(production_id, n.RECOVERED)
        await notifier.drain()

    asyncio.run(scenario())
    assert mail.sent[0][1].endswith("戻りました")


def test_本番環境が無ければ何も送らない(sessions, settings):
    mail = FakeMail()
    notifier = service(sessions, settings, mail)
    assert notifier.build_message(999, n.DOWN) is None
    notifier.notify(999, n.DOWN)
    assert mail.attempts == 0
