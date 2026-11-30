"""本番環境の監視の単体テスト。1 回分の判定を直接呼び、接続の試しと通知を代役にする。"""

import asyncio
from datetime import datetime

import pytest

from applab.config import Settings
from applab.database import create_session_factory, engine_of, session_scope
from applab.models import Environment, ProductionEnvironment, PublishedApp, ReleasedVersion, User
from applab.services import notifications as n
from applab.services.monitoring import PURGE_INTERVAL_SECONDS, ProductionMonitor


class FakeProbe:
    def __init__(self):
        self.ok = True
        self.calls = []
        self.during = None

    async def probe_all(self, targets):
        self.calls.append(list(targets))
        if self.during is not None:
            self.during()
        return [self.ok for _ in targets]


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def notify(self, production_id, kind):
        self.sent.append((production_id, kind))


class FakeRecords:
    def __init__(self):
        self.purges = 0

    def purge_old(self):
        self.purges += 1
        return 0


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "applab.db"))
    yield factory
    engine_of(factory).dispose()


@pytest.fixture
def world(sessions, tmp_path):
    clock = {"now": 1000.0}
    probe = FakeProbe()
    notifier = FakeNotifier()
    records = FakeRecords()
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), stack_name="lab")
    monitor = ProductionMonitor(sessions, settings, probe, notifier, records, clock=lambda: clock["now"])
    with session_scope(sessions) as db:
        owner = User(username="taro", display_name="太郎", password_hash="h", role="user")
        db.add(owner)
        db.flush()
        owner_id = owner.id
    return {"sessions": sessions, "probe": probe, "notifier": notifier, "records": records, "monitor": monitor,
            "clock": clock, "owner": owner_id, "count": 0}


def add_production(world, state="running", busy=None, current=True, apps=1, monitoring="unmonitored", **values):
    world["count"] += 1
    index = world["count"]
    with session_scope(world["sessions"]) as db:
        environment = Environment(owner_id=world["owner"], name=f"env-{index}", state="running",
                                  screen_port=21000 + index, subnet_index=index, internal_token=f"t{index}")
        db.add(environment)
        db.flush()
        production = ProductionEnvironment(environment_id=environment.id, state=state, busy_operation=busy,
                                           monitoring_state=monitoring, memory_gb=2, cpus=1, subnet_index=index, **values)
        db.add(production)
        db.flush()
        if current:
            db.add(ReleasedVersion(production_id=production.id, kind="current", commit="a" * 40, released_at=datetime(2026, 11, 30)))
        for app_index in range(apps):
            db.add(PublishedApp(production_id=production.id, name=f"app-{app_index}", internal_port=3000 + app_index,
                                public_port=20000 + index * 10 + app_index))
        return production.id


def state(world, production_id):
    with session_scope(world["sessions"]) as db:
        p = db.get(ProductionEnvironment, production_id)
        return (p.monitoring_state, p.consecutive_failures, p.down_notified)


def round_(world):
    asyncio.run(world["monitor"].evaluate_monitoring_round())


def test_対象の判定(world):
    target = add_production(world)
    stopped = add_production(world, state="stopped", monitoring="up")
    busy = add_production(world, busy="restart", monitoring="down", consecutive_failures=2)
    no_version = add_production(world, current=False)
    no_apps = add_production(world, apps=0, monitoring="up")
    failed = add_production(world, state="startup_failed", monitoring="up")
    round_(world)
    assert world["probe"].calls == [[("lab-prod-%d" % target, 3000)]]
    assert state(world, target) == ("up", 0, False)
    for other in (stopped, busy, no_version, no_apps, failed):
        assert state(world, other)[:2] == ("unmonitored", 0)


def test_公開アプリのすべてへ試し1つでも失敗すれば失敗(world):
    target = add_production(world, apps=2, monitoring="up")
    world["probe"].ok = False
    round_(world)
    assert world["probe"].calls == [[("lab-prod-%d" % target, 3000), ("lab-prod-%d" % target, 3001)]]
    assert state(world, target) == ("up", 1, False)


def test_3回目の失敗で止まっているにして止まりましたを1通送る(world):
    target = add_production(world)
    world["probe"].ok = False
    round_(world)
    round_(world)
    assert state(world, target) == ("up", 2, False)
    assert world["notifier"].sent == []
    round_(world)
    assert state(world, target) == ("down", 3, True)
    assert world["notifier"].sent == [(target, n.DOWN)]
    round_(world)
    assert state(world, target) == ("down", 4, True)
    assert world["notifier"].sent == [(target, n.DOWN)]


def test_成功で戻りましたを1通送り印を消す(world):
    target = add_production(world, monitoring="down", consecutive_failures=5, down_notified=True)
    round_(world)
    assert state(world, target) == ("up", 0, False)
    assert world["notifier"].sent == [(target, n.RECOVERED)]
    round_(world)
    assert world["notifier"].sent == [(target, n.RECOVERED)]


def test_監視していないところから戻ったときも止まりましたを知らせていれば戻りましたを送る(world):
    target = add_production(world, monitoring="unmonitored", down_notified=True)
    round_(world)
    assert state(world, target) == ("up", 0, False)
    assert world["notifier"].sent == [(target, n.RECOVERED)]


def test_その間に操作が始まった本番環境の結果は捨てる(world):
    target = add_production(world, monitoring="up", consecutive_failures=2)
    world["probe"].ok = False

    def begin_operation():
        with session_scope(world["sessions"]) as db:
            p = db.get(ProductionEnvironment, target)
            p.busy_operation = "restart"
            p.state = "changing"
            p.monitoring_state = "unmonitored"
            p.consecutive_failures = 0

    world["probe"].during = begin_operation
    round_(world)
    assert state(world, target) == ("unmonitored", 0, False)
    assert world["notifier"].sent == []


def test_中継の記録の削除は起動の直後と24時間ごと(world):
    round_(world)
    assert world["records"].purges == 1
    world["clock"]["now"] += PURGE_INTERVAL_SECONDS - 1
    round_(world)
    assert world["records"].purges == 1
    world["clock"]["now"] += 1
    round_(world)
    assert world["records"].purges == 2


def test_例外が起きても止まらず次の回に続ける(world):
    target = add_production(world)
    calls = {"n": 0}

    async def flaky(targets):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return [True for _ in targets]

    world["probe"].probe_all = flaky
    monitor = ProductionMonitor(world["sessions"], world["monitor"]._settings, world["probe"], world["notifier"],
                                world["records"], interval=0.01)

    async def scenario():
        monitor.start()
        for _ in range(200):
            if calls["n"] >= 2:
                break
            await asyncio.sleep(0.01)
        await monitor.stop()

    asyncio.run(scenario())
    assert calls["n"] >= 2
    assert state(world, target)[0] == "up"
