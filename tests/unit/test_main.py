"""基盤の入口の組み立て（業務の処理の一式）の単体テスト。"""

from conftest import FakeClaudecodeui, FakeClock, FakeDocker, FakeGit, FakeMail, FakeNas, FakeProbe, make_settings

from applab.main import build_services


def build(settings, **overrides):
    return build_services(
        settings,
        docker=FakeDocker(settings.container_name("samba")),
        git=FakeGit(),
        nas=FakeNas(),
        claudecodeui=FakeClaudecodeui(),
        clock=FakeClock(),
        probe=FakeProbe(),
        mail=FakeMail(),
        relay_port=0,
        **overrides,
    )


def test_差し替えが無ければ監視の間隔と送り直しの待ち時間は設定の値(tmp_path):
    settings = make_settings(tmp_path, monitor_interval_seconds=6, notification_retry_wait_seconds=7)
    services = build(settings)
    assert services.monitor._interval == 6
    assert services.notifier._retry_wait == 7


def test_既定の設定なら監視の間隔と送り直しの待ち時間は60秒(tmp_path):
    services = build(make_settings(tmp_path))
    assert services.monitor._interval == 60
    assert services.notifier._retry_wait == 60


def test_差し替えの指定は設定より優先する(tmp_path):
    settings = make_settings(tmp_path, monitor_interval_seconds=6, notification_retry_wait_seconds=7)
    services = build(settings, monitor_interval=3600, retry_wait=0)
    assert services.monitor._interval == 3600
    assert services.notifier._retry_wait == 0
