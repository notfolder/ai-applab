"""本番環境の状態と操作の単体テスト。接続の試し、通知、リリースの中身の処理は代役を使う。"""

import json
from datetime import datetime
from types import SimpleNamespace

import pytest
from conftest import BUSY, NOT_OWNER, DockerError, ExecResult

from applab.database import session_scope
from applab.errors import DomainError
from applab.models import ConnectionSettings, NasMount, ProductionEnvironment, PublishedApp, ReleasedVersion
from applab.services import notifications as n
from applab.services.production import ProductionService
from applab.services.production_dotenv import ProductionDotenvService
from applab.services.app_folder import AppFolder
from applab.services.production_provisioner import ProductionProvisioner
from applab.services.releases import ReleaseCheck, ReleaseError
from applab.services.remote_branch import RemoteBranchChecker

COMMIT_1 = "1" * 40
COMMIT_2 = "2" * 40
COMMIT_3 = "3" * 40


class FakeProbe:
    """接続の試しの代役。起動の確認の答えを順に返す。"""

    def __init__(self):
        self.answers = []
        self.calls = []

    def wait_for_startup(self, targets, wait_seconds):
        self.calls.append((list(targets), wait_seconds))
        return self.answers.pop(0) if self.answers else True


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def notify(self, production_id, kind):
        self.sent.append((production_id, kind))


class FakeReleases:
    """リリースの中身と docker compose の処理の代役。"""

    def __init__(self):
        self.calls = []
        self.check = ReleaseCheck(commit=COMMIT_1)
        self.check_error = None
        self.place_error = None
        self.compose_exit = {}
        self.services = ["web", "db"]
        self.current = False

    def check_release_source(self, environment_id, environment_name, commit, names):
        self.calls.append(("check", environment_id, environment_name, commit, set(names)))
        if self.check_error is not None:
            raise self.check_error
        return self.check

    def place_release_content(self, environment_id, environment_name, production_id, commit):
        self.calls.append(("place", commit, environment_name))
        if self.place_error is not None:
            raise self.place_error
        self.current = True

    def restore_previous_folder(self, production_id):
        self.calls.append(("restore",))

    def run_compose(self, production_id, action, service=None):
        self.calls.append(("compose", action, service))
        return SimpleNamespace(exit_code=self.compose_exit.get(action, 0), output="")

    def list_services(self, production_id):
        return self.services


@pytest.fixture
def ctx(platform):
    owner = platform.add_user("taro")
    platform.services.connection_settings.save(
        owner,
        {
            "ai_mode": "subscription",
            "git_kind": "gitlab",
            "git_host": "git.test",
            "git_token": "token-0001",
            "git_user_name": "太郎",
            "git_user_email": "taro@example.test",
        },
    )
    environment_id = platform.create_environment(owner, "stock")
    answers = platform.docker.git_answers
    answers["commits"].update({COMMIT_1: COMMIT_1, COMMIT_2: COMMIT_2, COMMIT_3: COMMIT_3})
    answers["on_default_branch"].update({COMMIT_1, COMMIT_2, COMMIT_3})
    probe = FakeProbe()
    notifier = FakeNotifier()
    releases = FakeReleases()
    sessions = platform.services.sessions
    provisioner = ProductionProvisioner(
        sessions, platform.settings, platform.docker, platform.nas, sleep=platform.clock.sleep, clock=platform.clock
    )
    service = ProductionService(
        sessions,
        platform.settings,
        provisioner,
        releases,
        ProductionDotenvService(sessions, platform.settings),
        probe,
        notifier,
        remote_branches=RemoteBranchChecker(AppFolder(platform.settings, platform.docker)),
        spawn=platform.spawner,
        sleep=platform.clock.sleep,
        clock=platform.clock,
        now=lambda: datetime(2026, 11, 30, 10, 0, 0),
    )
    return SimpleNamespace(
        platform=platform,
        owner=owner,
        environment_id=environment_id,
        probe=probe,
        notifier=notifier,
        releases=releases,
        service=service,
        sessions=sessions,
    )


def create(ctx):
    summary = ctx.service.create_production(ctx.owner, ctx.environment_id)
    return summary["id"]


def add_app(ctx, production_id, name="web", port=3000, public=20005):
    with session_scope(ctx.sessions) as db:
        db.add(PublishedApp(production_id=production_id, name=name, internal_port=port, public_port=public))


def row(ctx, production_id):
    with session_scope(ctx.sessions) as db:
        production = db.get(ProductionEnvironment, production_id)
        if production is None:
            return None
        return {column.name: getattr(production, column.name) for column in ProductionEnvironment.__table__.columns}


def set_row(ctx, production_id, **values):
    with session_scope(ctx.sessions) as db:
        production = db.get(ProductionEnvironment, production_id)
        for key, value in values.items():
            setattr(production, key, value)


def versions(ctx, production_id):
    with session_scope(ctx.sessions) as db:
        return {
            v.kind: v.commit for v in db.query(ReleasedVersion).filter(ReleasedVersion.production_id == production_id)
        }


def error_of(callable_):
    with pytest.raises(DomainError) as caught:
        callable_()
    return caught.value


@pytest.fixture
def running(ctx):
    """稼働中で公開アプリが 1 つある本番環境。"""
    production_id = create(ctx)
    add_app(ctx, production_id)
    return production_id


def release(ctx, commit=COMMIT_1):
    ctx.releases.check = ReleaseCheck(commit=commit)
    return ctx.service.release_production(ctx.owner, ctx.environment_id, commit)


# ---- 作成 ----


def test_作成は作成中で受け付けて裏で稼働中にする(ctx):
    ctx.platform.spawner.deferred = True
    summary = ctx.service.create_production(ctx.owner, ctx.environment_id)
    assert (summary["state"], summary["busy"]) == ("creating", True)
    values = row(ctx, summary["id"])
    assert (values["memory_gb"], values["cpus"], values["busy_operation"]) == (2, 1, "create")
    ctx.platform.spawner.run_all()
    values = row(ctx, summary["id"])
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == ("running", None, "unmonitored")


def test_作成の断り(ctx):
    create(ctx)
    assert error_of(lambda: ctx.service.create_production(ctx.owner, ctx.environment_id)).message == "本番環境は既にあります"
    other = ctx.platform.add_user("jiro")
    assert error_of(lambda: ctx.service.create_production(other, ctx.environment_id)).message == NOT_OWNER


def test_Gitの接続先とメールアドレスが無ければ作れない(ctx):
    with session_scope(ctx.sessions) as db:
        connection = db.get(ConnectionSettings, ctx.owner)
        connection.git_kind = None
        connection.git_host = None
        connection.git_token = None
        connection.git_user_name = None
        connection.git_user_email = None
    error = error_of(lambda: ctx.service.create_production(ctx.owner, ctx.environment_id))
    assert (error.status, error.message) == (400, "接続設定に Git の接続先とメールアドレスを登録してください")


def test_環境を削除中なら作れない(ctx):
    ctx.platform.set_row(ctx.environment_id, busy_operation="delete")
    error = error_of(lambda: ctx.service.create_production(ctx.owner, ctx.environment_id))
    assert (error.status, error.message) == (409, BUSY)


def test_作成に失敗したらエラー(ctx):
    ctx.platform.docker.failures["start_container"] = DockerError("boom")
    production_id = create(ctx)
    values = row(ctx, production_id)
    assert (values["state"], values["error_message"]) == ("error", "本番環境を作れませんでした")


def test_本番環境が無ければ操作は404(ctx):
    error = error_of(lambda: ctx.service.get_detail(ctx.owner, ctx.environment_id))
    assert (error.status, error.message) == (404, "本番環境はありません")
    error = error_of(lambda: ctx.service.stop_production(ctx.owner, ctx.environment_id))
    assert error.status == 404


# ---- 操作ごとに許す状態 ----

OPERATIONS = {
    "release": lambda ctx: release(ctx),
    "restart": lambda ctx: ctx.service.restart_production(ctx.owner, ctx.environment_id),
    "rollback": lambda ctx: ctx.service.rollback_production(ctx.owner, ctx.environment_id),
    "stop": lambda ctx: ctx.service.stop_production(ctx.owner, ctx.environment_id),
    "resume": lambda ctx: ctx.service.resume_production(ctx.owner, ctx.environment_id),
    "delete": lambda ctx: ctx.service.delete_production(ctx.owner, ctx.environment_id, "stock"),
    "dotenv": lambda ctx: ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "A", "1"),
    "limits": lambda ctx: ctx.service.set_limits(ctx.owner, ctx.environment_id, 3, None),
}
ALLOWED = {
    "release": {"running", "startup_failed"},
    "restart": {"running", "startup_failed"},
    "rollback": {"running"},
    "stop": {"running", "startup_failed"},
    "resume": {"stopped"},
    "delete": {"running", "stopped", "startup_failed", "error"},
    "dotenv": {"running", "startup_failed", "stopped"},
    "limits": {"running", "startup_failed", "stopped"},
}
STATES = ["creating", "running", "releasing", "rolling_back", "changing", "stopped", "startup_failed", "error"]


@pytest.mark.parametrize("operation", list(OPERATIONS))
@pytest.mark.parametrize("state", STATES)
def test_操作ごとに許す状態(ctx, running, operation, state):
    with session_scope(ctx.sessions) as db:
        db.add(ReleasedVersion(production_id=running, kind="previous", commit=COMMIT_2, released_at=datetime(2026, 11, 1)))
    set_row(ctx, running, state=state)
    ctx.platform.spawner.deferred = True
    if state in ALLOWED[operation]:
        OPERATIONS[operation](ctx)
        # 停止中の本番の .env と上限の変更は、保存だけで受け付けの中で終わる
        saved_only = state == "stopped" and operation in ("dotenv", "limits")
        assert (row(ctx, running)["busy_operation"] is None) is saved_only
    else:
        error = error_of(lambda: OPERATIONS[operation](ctx))
        assert (error.status, error.message) == (409, BUSY)


@pytest.mark.parametrize("operation", list(OPERATIONS))
def test_ほかの操作を実行中なら断る(ctx, running, operation):
    with session_scope(ctx.sessions) as db:
        db.add(ReleasedVersion(production_id=running, kind="previous", commit=COMMIT_2, released_at=datetime(2026, 11, 1)))
    set_row(ctx, running, busy_operation="restart")
    error = error_of(lambda: OPERATIONS[operation](ctx))
    assert (error.status, error.message) == (409, BUSY)


def test_操作の開始で監視をやめ失敗の回数を0にする(ctx, running):
    set_row(ctx, running, monitoring_state="down", consecutive_failures=5)
    ctx.platform.spawner.deferred = True
    ctx.service.restart_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["monitoring_state"], values["consecutive_failures"]) == ("changing", "unmonitored", 0)


# ---- リリース ----


def test_リリースの確かめの順(ctx):
    production_id = create(ctx)
    answers = ctx.platform.docker.git_answers
    # 1 → 2 → 3 の (4)〜(7) → 4 → 5 → 6 → 7〜9 の順に、最初に当たったものだけを出す
    ctx.platform.set_row(ctx.environment_id, state="stopped")
    answers["repository"] = False
    answers["on_default_branch"].discard(COMMIT_1)
    ctx.releases.check_error = DomainError("invalid", ".env.example がありません")
    assert error_of(lambda: release(ctx)).message == "環境を再開してからリリースしてください"
    ctx.platform.set_row(ctx.environment_id, state="running")
    assert error_of(lambda: release(ctx)).message == "作業フォルダが Git リポジトリではありません"
    answers["repository"] = True
    answers["fetch"] = ExecResult(128, "fatal: unable to access\n")
    assert error_of(lambda: release(ctx)).message == "リモートのリポジトリに接続できませんでした"
    answers["fetch"] = ExecResult(0, "")
    assert error_of(lambda: release(ctx, "no-such")).message == "そのコミットはありません"
    assert error_of(lambda: release(ctx)).message == "そのコミットはリモートの既定のブランチ（main）にありません"
    answers["on_default_branch"].add(COMMIT_1)
    assert error_of(lambda: release(ctx)).message == "先に本番の公開アプリを登録してください"
    add_app(ctx, production_id)
    assert error_of(lambda: release(ctx)).message == ".env.example がありません"
    ctx.releases.check_error = None
    ctx.releases.check = ReleaseCheck(commit=COMMIT_1, missing=["DB_PASSWORD", "API_KEY"])
    error = error_of(lambda: ctx.service.release_production(ctx.owner, ctx.environment_id, ""))
    assert (error.status, error.message) == (400, "本番の .env に次の項目がありません: DB_PASSWORD, API_KEY")
    assert versions(ctx, production_id) == {}


def test_リリースは本番の_envの名前を渡して確かめる(ctx, running):
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "DB_PASSWORD", "x", True)
    release(ctx)
    check = next(call for call in ctx.releases.calls if call[0] == "check")
    assert check[1:] == (ctx.environment_id, "stock", COMMIT_1, {"DB_PASSWORD"})
    place = next(call for call in ctx.releases.calls if call[0] == "place")
    assert place == ("place", COMMIT_1, "stock")


def test_リリースが起動したら稼働中で監視を始め前の版は1つ(ctx, running):
    result = release(ctx, COMMIT_1)
    assert result["uncommitted"] is False
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == ("running", None, "up")
    assert values["last_result"] == "リリースしました"
    assert versions(ctx, running) == {"current": COMMIT_1}
    release(ctx, COMMIT_2)
    assert versions(ctx, running) == {"current": COMMIT_2, "previous": COMMIT_1}
    release(ctx, COMMIT_3)
    assert versions(ctx, running) == {"current": COMMIT_3, "previous": COMMIT_2}
    assert [call[0:2] for call in ctx.releases.calls if call[0] == "compose"] == [("compose", "release")] * 3
    target, wait = ctx.probe.calls[0]
    assert target == [(ctx.platform.settings.production_container(running), 3000)]
    assert wait == 120


def test_リリースのコミットしていない変更の印(ctx, running):
    ctx.releases.check = ReleaseCheck(commit=COMMIT_1, uncommitted=True)
    assert ctx.service.release_production(ctx.owner, ctx.environment_id, "")["uncommitted"] is True


def test_起動しなかったら前の版に戻して知らせる(ctx, running):
    release(ctx, COMMIT_1)
    ctx.probe.answers = [False, True]
    ctx.releases.check = ReleaseCheck(commit=COMMIT_2)
    ctx.service.release_production(ctx.owner, ctx.environment_id, COMMIT_2)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"]) == ("running", None)
    assert values["last_result"] == "起動しなかったので前の版に戻しました"
    assert versions(ctx, running) == {"current": COMMIT_1}
    assert ("restore",) in ctx.releases.calls
    assert ctx.notifier.sent == [(running, n.ROLLED_BACK)]


def test_前の版が無くて起動しなかったら起動しませんでした(ctx, running):
    ctx.probe.answers = [False]
    release(ctx)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["last_result"]) == ("startup_failed", None, "起動しませんでした")
    assert values["monitoring_state"] == "unmonitored"
    assert ctx.notifier.sent == [(running, n.STARTUP_FAILED)]


def test_前の版でも起動しなかったら起動しませんでした(ctx, running):
    release(ctx, COMMIT_1)
    ctx.probe.answers = [False, False]
    release(ctx, COMMIT_2)
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("startup_failed", "起動しませんでした")
    assert ctx.notifier.sent == [(running, n.STARTUP_FAILED)]


@pytest.mark.parametrize("failure", ["place", "compose"])
def test_中身を置けないかcomposeが失敗したら起動しなかったものとする(ctx, running, failure):
    if failure == "place":
        ctx.releases.place_error = ReleaseError("boom")
    else:
        ctx.releases.compose_exit["release"] = 1
    release(ctx)
    assert row(ctx, running)["state"] == "startup_failed"
    assert ctx.probe.calls == []


def test_起動しませんでしたからリリースし直せる(ctx, running):
    ctx.probe.answers = [False]
    release(ctx, COMMIT_1)
    release(ctx, COMMIT_2)
    assert row(ctx, running)["state"] == "running"


# ---- 前の版に戻す ----


def test_前の版が無ければ戻せない(ctx, running):
    error = error_of(lambda: ctx.service.rollback_production(ctx.owner, ctx.environment_id))
    assert (error.status, error.message) == (400, "戻せる前の版がありません")


def test_持ち主の依頼で前の版に戻すと前の版は無くなる(ctx, running):
    release(ctx, COMMIT_1)
    release(ctx, COMMIT_2)
    ctx.service.rollback_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("running", "前の版に戻しました")
    assert versions(ctx, running) == {"current": COMMIT_1}
    assert ctx.notifier.sent == []
    error = error_of(lambda: ctx.service.rollback_production(ctx.owner, ctx.environment_id))
    assert error.message == "戻せる前の版がありません"


def test_戻しても起動しなければ起動しませんでした(ctx, running):
    release(ctx, COMMIT_1)
    release(ctx, COMMIT_2)
    ctx.probe.answers = [False]
    ctx.service.rollback_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("startup_failed", "起動しませんでした")
    assert ctx.notifier.sent == [(running, n.STARTUP_FAILED)]


# ---- 変更中の操作 ----


def test_本番のenvの変更は写しを残して反映し確かめる(ctx, running):
    release(ctx)
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "WORKERS", "4")
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("running", "本番の .env を変えました")
    assert json.loads(values["previous_dotenv"]) == []
    assert ("compose", "up", None) in ctx.releases.calls
    path = ctx.service._dotenv.env_dir(running) + "/.env"
    assert open(path).read() == "WORKERS='4'\n"


def test_本番のenvの変更で起動しなければ写しに戻して知らせる(ctx, running):
    release(ctx)
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "WORKERS", "4")
    ctx.probe.answers = [False, True]
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "WORKERS", "999")
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("running", "起動しなかったので本番の .env を前に戻しました")
    assert ctx.service.list_dotenv(ctx.owner, ctx.environment_id) == [{"name": "WORKERS", "value": "4", "is_secret": False}]
    assert open(ctx.service._dotenv.env_dir(running) + "/.env").read() == "WORKERS='4'\n"
    assert ctx.notifier.sent == [(running, n.DOTENV_REVERTED)]


def test_写しに戻しても起動しなければ起動しませんでした(ctx, running):
    release(ctx)
    ctx.probe.answers = [False, False]
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "WORKERS", "999")
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("startup_failed", "起動しませんでした")
    assert ctx.notifier.sent == [(running, n.STARTUP_FAILED)]


def test_本番のenvの削除と無い項目(ctx, running):
    error = error_of(lambda: ctx.service.delete_dotenv_item(ctx.owner, ctx.environment_id, "NOPE"))
    assert (error.status, error.message) == (400, "その項目はありません")
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "A", "1")
    ctx.service.delete_dotenv_item(ctx.owner, ctx.environment_id, "A")
    assert ctx.service.list_dotenv(ctx.owner, ctx.environment_id) == []


def test_本番のenvの名前と値の検証(ctx, running):
    assert error_of(lambda: ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "lower", "1")).message == (
        "項目の名前は半角の英大文字、数字、下線にしてください"
    )
    assert row(ctx, running)["busy_operation"] is None


def test_今の版が無ければ本番のenvの変更は確かめずに稼働中(ctx, running):
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "A", "1")
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("running", "本番の .env を変えました")
    assert ctx.probe.calls == []
    assert not any(call[:2] == ("compose", "up") for call in ctx.releases.calls)


def test_停止中のenvと上限の変更は保存だけ(ctx, running):
    set_row(ctx, running, state="stopped")
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "A", "1")
    ctx.service.set_limits(ctx.owner, ctx.environment_id, 4, 2)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["memory_gb"], values["cpus"]) == ("stopped", None, 4, 2)
    assert open(ctx.service._dotenv.env_dir(running) + "/.env").read() == "A='1'\n"
    assert ctx.platform.docker.resources == {}
    assert ctx.probe.calls == []


def test_上限の変更は動いているコンテナを変えて確かめる(ctx, running):
    release(ctx)
    ctx.service.set_limits(ctx.owner, ctx.environment_id, None, 2)
    values = row(ctx, running)
    assert (values["state"], values["memory_gb"], values["cpus"]) == ("running", 2, 2)
    assert ctx.platform.docker.resources[ctx.platform.settings.production_container(running)] == ("2g", 2_000_000_000)
    ctx.probe.answers = [False]
    ctx.service.set_limits(ctx.owner, ctx.environment_id, 4, None)
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("startup_failed", "リリースしました")
    assert ctx.notifier.sent == [(running, n.STARTUP_FAILED)]


@pytest.mark.parametrize("memory,cpus", [(0, None), (5, None), (None, 3), ("x", None), (None, None), (1.5, None), (True, None)])
def test_上限の範囲の外は断る(ctx, running, memory, cpus):
    error = error_of(lambda: ctx.service.set_limits(ctx.owner, ctx.environment_id, memory, cpus))
    assert (error.status, error.message) == (400, "上限は最大でメモリ 4GB、CPU 2 個です")


def test_再起動はサービスの名前を確かめる(ctx, running):
    release(ctx)
    error = error_of(lambda: ctx.service.restart_production(ctx.owner, ctx.environment_id, "nope"))
    assert (error.status, error.message) == (400, "そのサービスはありません")
    ctx.service.restart_production(ctx.owner, ctx.environment_id, "web")
    assert ("compose", "restart", "web") in ctx.releases.calls
    ctx.service.restart_production(ctx.owner, ctx.environment_id, "")
    assert ("compose", "restart", None) in ctx.releases.calls
    assert row(ctx, running)["state"] == "running"


def test_再起動で起動しなければ起動しませんでしたで最後の結果は変えない(ctx, running):
    release(ctx)
    ctx.probe.answers = [False]
    ctx.service.restart_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["last_result"]) == ("startup_failed", "リリースしました")


def test_起動を待つ時間(ctx, running):
    set_row(ctx, running, busy_operation="release", state="releasing")
    ctx.service.set_startup_wait(ctx.owner, ctx.environment_id, 30)
    assert row(ctx, running)["startup_wait_minutes"] == 30
    for value in (0, 31, "x", 2.5):
        error = error_of(lambda: ctx.service.set_startup_wait(ctx.owner, ctx.environment_id, value))
        assert error.message == "1 から 30 までの分で指定してください"


def test_NASのマウントによる作り直し(ctx, running):
    release(ctx)

    def change(db):
        db.add(NasMount(production_id=running, nas_path="team", target_path="/mnt/nas/team", read_only=True))
        return []

    ctx.service.recreate_for_nas(running, change)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"]) == ("running", None)
    spec = ctx.platform.docker.specs[ctx.platform.settings.production_container(running)]
    assert any(m["Target"] == "/mnt/nas/team" for m in spec.mounts)
    set_row(ctx, running, state="startup_failed")
    assert error_of(lambda: ctx.service.recreate_for_nas(running)).status == 409


# ---- 監視の状態と戻りました ----


def test_止まりましたを知らせたあと起動の確認に通れば戻りましたを1回送る(ctx, running):
    release(ctx)
    set_row(ctx, running, monitoring_state="down", down_notified=True, consecutive_failures=3)
    ctx.service.restart_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["monitoring_state"], values["down_notified"], values["consecutive_failures"]) == ("up", False, 0)
    assert ctx.notifier.sent == [(running, n.RECOVERED)]
    ctx.service.restart_production(ctx.owner, ctx.environment_id)
    assert ctx.notifier.sent == [(running, n.RECOVERED)]


def test_起動しなかったときは止まりましたの印を残す(ctx, running):
    release(ctx)
    set_row(ctx, running, monitoring_state="down", down_notified=True)
    ctx.probe.answers = [False]
    ctx.service.restart_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["monitoring_state"], values["down_notified"]) == ("unmonitored", True)


# ---- 停止、再開、削除 ----


def test_停止と再開(ctx, running):
    release(ctx)
    ctx.service.stop_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == ("stopped", None, "unmonitored")
    container = ctx.platform.settings.production_container(running)
    assert ctx.platform.docker.containers[container] == "exited"
    ctx.probe.calls.clear()
    ctx.service.resume_production(ctx.owner, ctx.environment_id)
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == ("running", None, "unmonitored")
    assert ctx.platform.docker.containers[container] == "running"
    assert ctx.probe.calls == []


def test_再開の処理が失敗したら起動しませんでした(ctx, running):
    ctx.service.stop_production(ctx.owner, ctx.environment_id)
    ctx.platform.docker.failures["create_container"] = DockerError("boom")
    ctx.service.resume_production(ctx.owner, ctx.environment_id)
    assert row(ctx, running)["state"] == "startup_failed"


def test_削除は名前を確かめ資源と行を消す(ctx, running):
    release(ctx)
    assert error_of(lambda: ctx.service.delete_production(ctx.owner, ctx.environment_id, "other")).message == "環境の名前が違います"
    ctx.service.delete_production(ctx.owner, ctx.environment_id, "stock")
    assert row(ctx, running) is None
    assert ctx.platform.settings.production_container(running) not in ctx.platform.docker.containers
    with session_scope(ctx.sessions) as db:
        assert db.query(PublishedApp).filter(PublishedApp.production_id == running).count() == 0


def test_コマンドからの削除は名前を求めない(ctx, running):
    ctx.service.delete_production(ctx.owner, ctx.environment_id, require_name=False)
    assert row(ctx, running) is None


def test_削除の途中で失敗したらエラーでもう一度消せる(ctx, running):
    ctx.platform.docker.failures["remove_network"] = DockerError("boom")
    ctx.service.delete_production(ctx.owner, ctx.environment_id, "stock")
    values = row(ctx, running)
    assert (values["state"], values["error_message"], values["busy_operation"]) == ("error", "本番環境を削除できませんでした", None)
    del ctx.platform.docker.failures["remove_network"]
    ctx.service.delete_production(ctx.owner, ctx.environment_id, "stock")
    assert row(ctx, running) is None


def test_利用者の本番環境の停止は操作が終わるのを待つ(ctx, running):
    release(ctx)
    set_row(ctx, running, busy_operation="restart", state="changing")

    def finish():
        set_row(ctx, running, busy_operation=None, state="running")

    ctx.platform.clock.on_sleep = finish
    ctx.service.stop_productions_of_user(ctx.owner)
    assert row(ctx, running)["state"] == "stopped"


def test_利用者の本番環境の停止は停止中なら何もしない(ctx, running):
    set_row(ctx, running, state="stopped")
    ctx.service.stop_productions_of_user(ctx.owner)
    assert row(ctx, running)["state"] == "stopped"


# ---- 詳細と起動時の整合 ----


def test_詳細の項目(ctx, running):
    release(ctx)
    ctx.service.set_dotenv_item(ctx.owner, ctx.environment_id, "DB_PASSWORD", "secret-value-1234", True)
    set_row(ctx, running, warning_mail=True, warning_nas=True)
    detail = ctx.service.get_detail(ctx.owner, ctx.environment_id)
    assert detail["state"] == "running"
    assert detail["monitoring_state"] == "up"
    assert detail["environment_name"] == "stock"
    assert detail["current"] == {"commit": COMMIT_1, "released_at": "2026-11-30 10:00:00"}
    assert detail["previous"] is None
    assert detail["last_result"] == "本番の .env を変えました"
    assert detail["apps"][0]["name"] == "web"
    assert detail["limits"] == {"memory_gb": 2, "cpus": 1, "memory_max": 4, "cpus_max": 2}
    assert detail["startup_wait_minutes"] == 2
    assert detail["dotenv"] == [{"name": "DB_PASSWORD", "value": "****1234", "is_secret": True}]
    assert detail["warnings"] == ["NAS に接続できませんでした", "通知のメールを送れませんでした"]
    assert detail["relay_records"] == []
    assert detail["default_branch"] == {"name": "main"}


def test_持ち主でなければ詳細を見られない(ctx, running):
    other = ctx.platform.add_user("jiro")
    error = error_of(lambda: ctx.service.get_detail(other, ctx.environment_id))
    assert (error.status, error.message) == (403, NOT_OWNER)


@pytest.mark.parametrize(
    "operation,state,expected",
    [
        ("create", "creating", "error"),
        ("delete", "running", "error"),
        ("release", "releasing", "startup_failed"),
        ("dotenv", "changing", "startup_failed"),
        ("restart", "changing", "startup_failed"),
        ("rollback", "rolling_back", "startup_failed"),
        ("stop", "running", "startup_failed"),
    ],
)
def test_起動時の整合で中断した操作を片付ける(ctx, running, operation, state, expected):
    set_row(ctx, running, busy_operation=operation, state=state, monitoring_state="up")
    ctx.service.reconcile_productions_on_startup()
    values = row(ctx, running)
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == (expected, None, "unmonitored")


def test_起動時の整合で止まっているコンテナを用意し直しネットワークにつなぎ直す(ctx, running):
    container = ctx.platform.settings.production_container(running)
    network = ctx.platform.settings.production_network(running)
    ctx.platform.docker.containers.pop(container)
    ctx.platform.docker.connections[network] = {}
    ctx.service.reconcile_productions_on_startup()
    assert ctx.platform.docker.containers[container] == "running"
    assert set(ctx.platform.docker.connections[network]) == {"applab-caddy", "applab-applab"}
    assert row(ctx, running)["state"] == "running"
    ctx.platform.docker.containers.pop(container)
    ctx.platform.docker.failures["create_container"] = DockerError("boom")
    ctx.service.reconcile_productions_on_startup()
    assert row(ctx, running)["state"] == "startup_failed"


# ---- push 済みの確かめ ----


def git_args(ctx):
    return [args for _workdir, args in ctx.platform.docker.git_args()]


def test_作成の確かめの順(ctx):
    answers = ctx.platform.docker.git_answers
    answers["repository"] = False
    ctx.platform.set_row(ctx.environment_id, state="stopped")
    assert error_of(lambda: create(ctx)).message == "環境を再開してから本番環境を作ってください"
    ctx.platform.set_row(ctx.environment_id, state="running", busy_operation="delete")
    error = error_of(lambda: create(ctx))
    assert (error.status, error.message) == (409, BUSY)
    ctx.platform.set_row(ctx.environment_id, busy_operation=None)
    assert error_of(lambda: create(ctx)).message == "作業フォルダが Git リポジトリではありません"
    answers["repository"] = True
    answers["origin"] = ""
    assert error_of(lambda: create(ctx)).message == (
        "リモートのリポジトリ（origin）がありません。接続設定の Git のホストにリポジトリを作り、push してください"
    )
    answers["origin"] = "https://other.test/team/app.git"
    assert error_of(lambda: create(ctx)).message == "リモートのリポジトリが、接続設定の Git のホストと違います"
    answers["origin"] = "https://git.test/team/app.git"
    answers["fetch"] = ExecResult(128, "fatal: x\n")
    assert error_of(lambda: create(ctx)).message == "リモートのリポジトリに接続できませんでした"
    answers["fetch"] = ExecResult(0, "")
    answers["default_branch"] = None
    assert error_of(lambda: create(ctx)).message == "リモートの既定のブランチが分かりません。リモートのリポジトリに push してください"
    answers["default_branch"] = "main"
    del answers["commits"]["refs/remotes/origin/main"]
    assert error_of(lambda: create(ctx)).message == "リモートの既定のブランチに push されていないため、本番環境を作れません"
    assert ctx.service.production_id_of(ctx.environment_id) is None
    answers["commits"]["refs/remotes/origin/main"] = "a" * 40
    create(ctx)
    assert ctx.service.production_id_of(ctx.environment_id) is not None


def test_本番環境は既にありますは接続設定と環境の状態より先(ctx):
    create(ctx)
    ctx.platform.set_row(ctx.environment_id, state="stopped")
    with session_scope(ctx.sessions) as db:
        db.get(ConnectionSettings, ctx.owner).git_user_email = None
        db.get(ConnectionSettings, ctx.owner).git_kind = None
    assert error_of(lambda: create(ctx)).message == "本番環境は既にあります"


def test_作成のpush済みの確かめは取り込みと既定のブランチの取り直しを行う(ctx):
    create(ctx)
    args = git_args(ctx)
    assert ["fetch", "--prune", "origin"] in args
    assert ["remote", "set-head", "origin", "--auto"] in args
    assert ["rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"] in args
    workdirs = {workdir for workdir, _args in ctx.platform.docker.git_args()}
    assert workdirs == {"/workspace/stock"}


def test_push済みの確かめのあいだに作られていたら本番環境は既にあります(ctx, monkeypatch):
    original = ctx.service.remote_branches.check_pushed

    def racing(*args, **kwargs):
        result = original(*args, **kwargs)
        with session_scope(ctx.sessions) as db:
            db.add(
                ProductionEnvironment(
                    environment_id=ctx.environment_id, state="creating", subnet_index=9, memory_gb=2, cpus=1
                )
            )
        return result

    monkeypatch.setattr(ctx.service.remote_branches, "check_pushed", racing)
    assert error_of(lambda: create(ctx)).message == "本番環境は既にあります"


def test_リリースは既定のブランチの最新を空のコミットのときに使う(ctx, running):
    ctx.releases.check = ReleaseCheck(commit="a" * 40)
    ctx.service.release_production(ctx.owner, ctx.environment_id, "")
    assert ["rev-parse", "--verify", "--quiet", "--end-of-options", "refs/remotes/origin/main^{commit}"] in git_args(ctx)
    check = next(call for call in ctx.releases.calls if call[0] == "check")
    assert check[3] == "a" * 40


def test_リリースでは既定のブランチのコミットの有無を確かめない(ctx, running):
    before = len(git_args(ctx))
    release(ctx)
    assert ["rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"] not in git_args(ctx)[before:]


def test_前の版に戻すときはpush済みを確かめない(ctx, running):
    release(ctx, COMMIT_1)
    release(ctx, COMMIT_2)
    ctx.platform.docker.git_answers["fetch"] = ExecResult(128, "fatal: unable to access\n")
    before = len(git_args(ctx))
    ctx.service.rollback_production(ctx.owner, ctx.environment_id)
    assert git_args(ctx)[before:] == []
    assert versions(ctx, running) == {"current": COMMIT_1}


def test_詳細の既定のブランチの名前(ctx, running):
    ctx.platform.docker.git_answers["default_branch"] = "release"
    assert ctx.service.get_detail(ctx.owner, ctx.environment_id)["default_branch"] == {"name": "release"}
    ctx.platform.docker.git_answers["default_branch"] = None
    assert ctx.service.get_detail(ctx.owner, ctx.environment_id)["default_branch"] == {
        "name": None,
        "message": "分かりません",
    }
    ctx.platform.set_row(ctx.environment_id, state="stopped")
    assert ctx.service.get_detail(ctx.owner, ctx.environment_id)["default_branch"] == {
        "name": None,
        "message": "環境が停止中のため分かりません",
    }


# ---- アクセストークンを問わない作成と、接続設定の Git の値の読み取り ----


def spy_check_pushed(ctx, monkeypatch, call_original=True):
    """RemoteBranchChecker の push 済みの確かめに渡されたホスト名とトークンを記録する。"""
    seen = []
    original = ctx.service.remote_branches.check_pushed

    def spy(environment_id, environment_name, git_host, git_token, *args, **kwargs):
        seen.append((git_host, git_token))
        if not call_original:
            return "main"
        return original(environment_id, environment_name, git_host, git_token, *args, **kwargs)

    monkeypatch.setattr(ctx.service.remote_branches, "check_pushed", spy)
    return seen


def test_トークンの無い接続設定でも本番環境を作れ_確かめにトークンは空で渡す(ctx, monkeypatch):
    with session_scope(ctx.sessions) as db:
        db.get(ConnectionSettings, ctx.owner).git_token = None
    seen = spy_check_pushed(ctx, monkeypatch)
    create(ctx)
    assert seen == [("git.test", "")]


def test_Gitの種類が無ければトークンがあっても作れない(ctx):
    with session_scope(ctx.sessions) as db:
        connection = db.get(ConnectionSettings, ctx.owner)
        connection.git_kind = None
    error = error_of(lambda: create(ctx))
    assert (error.status, error.message) == (400, "接続設定に Git の接続先とメールアドレスを登録してください")


def test_種類がGitHubなら作成とリリースの確かめにgithub_comとトークンを渡す(ctx, monkeypatch):
    with session_scope(ctx.sessions) as db:
        connection = db.get(ConnectionSettings, ctx.owner)
        connection.git_kind = "github"
        connection.git_host = "git.example.test"
    seen = spy_check_pushed(ctx, monkeypatch, call_original=False)
    production_id = create(ctx)
    add_app(ctx, production_id)
    release(ctx)
    assert seen == [("github.com", "token-0001"), ("github.com", "token-0001")]


def test_起動の確認で待つ秒数は起動を待つ時間に設定の単位を掛けたもの(ctx, running):
    ctx.platform.settings.startup_wait_unit_seconds = 30
    release(ctx, COMMIT_1)
    _target, wait = ctx.probe.calls[0]
    assert wait == 2 * 30
    ctx.service.set_startup_wait(ctx.owner, ctx.environment_id, 5)
    ctx.probe.calls.clear()
    release(ctx, COMMIT_2)
    _target, wait = ctx.probe.calls[0]
    assert wait == 5 * 30
