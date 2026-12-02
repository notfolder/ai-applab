"""環境の状態遷移と排他の単体テスト。連携ライブラリは代役を使う。"""

import os

import pytest
from conftest import BUSY, NOT_OWNER, SET_NAME, DockerError, GitError

from applab.errors import DomainError
from applab.services import environments as environments_module


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


@pytest.fixture
def running(platform, owner):
    """稼働中の環境の番号。"""
    environment_id = platform.create_environment(owner)
    assert platform.row(environment_id)["state"] == "running"
    return environment_id


def state_of(platform, environment_id):
    row = platform.row(environment_id)
    return None if row is None else (row["state"], row["busy_operation"])


def assert_busy(call):
    with pytest.raises(DomainError) as caught:
        call()
    assert caught.value.status == 409
    assert caught.value.message == BUSY


# ---- 全遷移 ----


def test_作成を受け付けると作成中になり処理が終わると稼働中になる(platform, owner):
    platform.spawner.deferred = True
    view = platform.services.environments.create_environment(owner, "dev-env")
    assert view["state"] == "creating"
    assert view["busy"] is True
    assert state_of(platform, view["id"]) == ("creating", "create")
    assert platform.docker.containers == {}
    platform.spawner.run_all()
    assert state_of(platform, view["id"]) == ("running", None)
    assert platform.docker.containers[platform.container(view["id"])] == "running"


def test_作成の処理が失敗するとエラーになり操作の印は消える(platform, owner):
    platform.docker.failures["start_container"] = DockerError("起動できません")
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["busy_operation"]) == ("error", None)
    assert row["error_message"] == "環境を起動できませんでした"


def test_稼働中の環境を停止すると停止中になりコンテナとネットワークとフォルダは残る(platform, owner, running):
    platform.spawner.deferred = True
    view = platform.services.environments.stop_environment(owner, running)
    assert view["busy"] is True
    assert state_of(platform, running) == ("running", "stop")
    platform.spawner.run_all()
    assert state_of(platform, running) == ("stopped", None)
    assert platform.docker.containers[platform.container(running)] == "exited"
    assert platform.network(running) in platform.docker.networks
    assert os.path.isdir(os.path.join(platform.settings.workspaces_dir, str(running)))
    assert os.path.isdir(os.path.join(platform.settings.env_state_dir, str(running), "home"))


def test_停止中の環境を再開すると作成中を経て稼働中になる(platform, owner, running):
    platform.services.environments.stop_environment(owner, running)
    platform.spawner.deferred = True
    view = platform.services.environments.resume_environment(owner, running)
    assert view["state"] == "creating"
    assert state_of(platform, running) == ("creating", "resume")
    platform.spawner.run_all()
    assert state_of(platform, running) == ("running", None)
    assert platform.docker.containers[platform.container(running)] == "running"


def test_再開の処理が失敗するとエラーになる(platform, owner, running):
    platform.services.environments.stop_environment(owner, running)
    platform.docker.failures["create_container"] = DockerError("作れません")
    platform.services.environments.resume_environment(owner, running)
    row = platform.row(running)
    assert (row["state"], row["busy_operation"], row["error_message"]) == ("error", None, "環境を起動できませんでした")


def test_稼働中の環境を作り直すと作成中を経て稼働中になる(platform, running):
    platform.spawner.deferred = True
    platform.services.environments.recreate_environment(running)
    assert state_of(platform, running) == ("creating", "recreate")
    created_before = platform.docker.names().count("create_container")
    platform.spawner.run_all()
    assert state_of(platform, running) == ("running", None)
    assert platform.docker.names().count("create_container") == created_before + 1


def test_作り直しの前のDBの変更に失敗したら稼働中に戻して操作の印を消す(platform, running):
    def change(_db):
        raise RuntimeError("変更できません")

    with pytest.raises(RuntimeError):
        platform.services.environments.recreate_environment(running, change)
    assert state_of(platform, running) == ("running", None)


@pytest.mark.parametrize("state", ["running", "stopped", "error"])
def test_稼働中と停止中とエラーの環境は削除すると無くなる(platform, owner, running, state):
    if state == "stopped":
        platform.services.environments.stop_environment(owner, running)
    if state == "error":
        platform.set_row(running, state="error", error_message="環境を起動できませんでした")
    assert platform.row(running)["state"] == state
    platform.spawner.deferred = True
    platform.services.environments.delete_environment(owner, running, "dev-env")
    assert state_of(platform, running) == (state, "delete")
    platform.spawner.run_all()
    assert platform.row(running) is None
    assert platform.container(running) not in platform.docker.containers
    assert platform.network(running) not in platform.docker.networks


def test_作成に失敗してエラーになった環境も削除できる(platform, owner):
    platform.git.clone_error = GitError("取得できません")
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    assert platform.row(environment_id)["state"] == "error"
    platform.services.environments.delete_environment(owner, environment_id, "with-set")
    assert platform.row(environment_id) is None


# ---- 許されない遷移 ----


def prepare(platform, owner, environment_id, state):
    """環境を、指定の状態（操作は実行していない）にする。"""
    if state == "stopped":
        platform.services.environments.stop_environment(owner, environment_id)
    elif state != "running":
        platform.set_row(environment_id, state=state)
    assert state_of(platform, environment_id) == (state, None)


@pytest.mark.parametrize("state", ["stopped", "creating", "error"])
def test_稼働中でない環境は停止できない(platform, owner, running, state):
    prepare(platform, owner, running, state)
    assert_busy(lambda: platform.services.environments.stop_environment(owner, running))
    assert state_of(platform, running) == (state, None)


@pytest.mark.parametrize("state", ["running", "creating", "error"])
def test_停止中でない環境は再開できない(platform, owner, running, state):
    prepare(platform, owner, running, state)
    assert_busy(lambda: platform.services.environments.resume_environment(owner, running))
    assert state_of(platform, running) == (state, None)


@pytest.mark.parametrize("state", ["stopped", "creating", "error"])
def test_稼働中でない環境は作り直せない(platform, owner, running, state):
    prepare(platform, owner, running, state)
    assert_busy(lambda: platform.services.environments.recreate_environment(running))
    assert state_of(platform, running) == (state, None)


def test_作成中の環境は削除できない(platform, owner, running):
    prepare(platform, owner, running, "creating")
    assert_busy(lambda: platform.services.environments.delete_environment(owner, running, "dev-env"))
    assert state_of(platform, running) == ("creating", None)


def test_許されない遷移を求められてもDockerの操作を始めない(platform, owner, running):
    platform.services.environments.stop_environment(owner, running)
    before = list(platform.docker.calls)
    assert_busy(lambda: platform.services.environments.stop_environment(owner, running))
    assert platform.docker.calls == before
    assert platform.spawner.jobs == []


# ---- 排他 ----


def test_操作の開始は実行中の操作が空のときだけできる(platform, running):
    environments = platform.services.environments
    environments.begin_operation(running, "stop", ("running",))
    assert state_of(platform, running) == ("running", "stop")
    assert_busy(lambda: environments.begin_operation(running, "delete", ("running",)))
    assert state_of(platform, running) == ("running", "stop")
    environments.end_operation(running)
    assert state_of(platform, running) == ("running", None)
    environments.begin_operation(running, "delete", ("running",))
    assert state_of(platform, running) == ("running", "delete")


def test_操作の開始と同時に状態を変えられる(platform, running):
    platform.services.environments.begin_operation(running, "recreate", ("running",), new_state="creating")
    assert state_of(platform, running) == ("creating", "recreate")


def test_無い環境の操作は始められない(platform):
    assert_busy(lambda: platform.services.environments.begin_operation(999, "stop", ("running",)))


@pytest.mark.parametrize("operation", ["stop", "resume", "delete", "recreate"])
@pytest.mark.parametrize("busy_with", ["stop", "delete", "recreate"])
def test_ほかの操作を実行中の環境への操作は断る(platform, owner, running, operation, busy_with):
    environments = platform.services.environments
    if operation == "resume":
        environments.stop_environment(owner, running)
    state = platform.row(running)["state"]
    platform.set_row(running, busy_operation=busy_with)
    calls = {
        "stop": lambda: environments.stop_environment(owner, running),
        "resume": lambda: environments.resume_environment(owner, running),
        "delete": lambda: environments.delete_environment(owner, running, "dev-env"),
        "recreate": lambda: environments.recreate_environment(running),
    }
    before = list(platform.docker.calls)
    assert_busy(calls[operation])
    assert state_of(platform, running) == (state, busy_with)
    assert platform.docker.calls == before


def test_作成の処理の途中の環境への操作は断る(platform, owner):
    platform.spawner.deferred = True
    environment_id = platform.create_environment(owner)
    environments = platform.services.environments
    assert_busy(lambda: environments.stop_environment(owner, environment_id))
    assert_busy(lambda: environments.resume_environment(owner, environment_id))
    assert_busy(lambda: environments.delete_environment(owner, environment_id, "dev-env"))
    assert_busy(lambda: environments.recreate_environment(environment_id))
    assert state_of(platform, environment_id) == ("creating", "create")


def test_停止の処理に失敗しても操作の印は消え稼働中のまま残る(platform, owner, running):
    platform.docker.failures["stop_container"] = DockerError("止められません")
    platform.services.environments.stop_environment(owner, running)
    assert state_of(platform, running) == ("running", None)


# ---- 作成の受け付け ----


def test_作成すると持ち主の共有の権限が読み書きで付く(platform, owner):
    environment_id = platform.create_environment(owner)
    permissions = platform.services.shares.list_permissions(environment_id)
    assert permissions == [
        {"username": "taro", "display_name": "taro さん", "permission": "write", "is_owner": True}
    ]


def test_画面用のポートと区画は使われていない最も小さい番号を割り当てる(platform, owner):
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    third = platform.create_environment(owner, "env-3")
    rows = [platform.row(i) for i in (first, second, third)]
    assert [row["screen_port"] for row in rows] == [21000, 21001, 21002]
    assert [row["subnet_index"] for row in rows] == [0, 1, 2]
    platform.services.environments.delete_environment(owner, second, "env-2")
    fourth = platform.create_environment(owner, "env-4")
    assert platform.row(fourth)["screen_port"] == 21001
    assert platform.row(fourth)["subnet_index"] == 1


def test_合言葉は環境ごとに違う乱数(platform, owner):
    first = platform.row(platform.create_environment(owner, "env-1"))["internal_token"]
    second = platform.row(platform.create_environment(owner, "env-2"))["internal_token"]
    assert first != second
    assert len(first) >= 32


def test_一意制約に当たったら割り当てからやり直す(platform, owner, monkeypatch):
    existing = platform.row(platform.create_environment(owner, "env-1"))["internal_token"]
    original = environments_module.secrets.token_urlsafe
    pending = [existing, existing, "fresh-token-" + "x" * 30]
    monkeypatch.setattr(
        environments_module.secrets, "token_urlsafe", lambda size=32: pending.pop(0) if pending else original(size)
    )
    second = platform.create_environment(owner, "env-2")
    row = platform.row(second)
    assert row["internal_token"].startswith("fresh-token-")
    assert (row["state"], row["screen_port"], row["subnet_index"]) == ("running", 21001, 1)


def test_やり直しは3回までで_それでも重なれば断って行を残さない(platform, owner, monkeypatch):
    existing = platform.row(platform.create_environment(owner, "env-1"))["internal_token"]
    calls = []

    def same_token(_size=32):
        calls.append(1)
        return existing

    monkeypatch.setattr(environments_module.secrets, "token_urlsafe", same_token)
    with pytest.raises(DomainError):
        platform.services.environments.create_environment(owner, "env-2")
    assert len(calls) == 3
    assert [view["name"] for view in platform.services.environments.list_all()] == ["env-1"]
    assert platform.spawner.jobs == []


def test_受け付けを断ったときは行を残さず用意も始めない(platform, owner):
    platform.create_environment(owner, "env-1")
    before = list(platform.docker.calls)
    with pytest.raises(DomainError):
        platform.services.environments.create_environment(owner, "env-1")
    with pytest.raises(DomainError):
        platform.services.environments.create_environment(owner, "NG")
    assert len(platform.services.environments.list_all()) == 1
    assert platform.docker.calls == before


def test_作れる残りの数(platform, owner):
    environments = platform.services.environments
    assert environments.remaining_count(owner) == 3
    platform.create_environment(owner, "env-1")
    assert environments.remaining_count(owner) == 2
    platform.create_environment(owner, "env-2")
    platform.create_environment(owner, "env-3")
    assert environments.remaining_count(owner) == 0


@pytest.mark.parametrize("name", ["abc", "a" * 30, "dev-env-01", "123"])
def test_環境の名前の形式に合うもの(platform, name):
    assert platform.services.environments.validate_name(name) == name


@pytest.mark.parametrize("name", ["ab", "a" * 31, "Dev-env", "dev_env", "dev env", "開発", "", None, 123, "dev.env", "dev-env\n"])
def test_環境の名前の形式に合わないもの(platform, name):
    with pytest.raises(DomainError) as caught:
        platform.services.environments.validate_name(name)
    assert caught.value.status == 400
    assert caught.value.field == "name"


# ---- 持ち主の確認 ----


def test_持ち主だけが環境を読める(platform, owner, running):
    other = platform.add_user("jiro")
    admin = platform.add_user("boss", admin=True)
    environments = platform.services.environments
    assert environments.load_owned_environment(owner, running)["name"] == "dev-env"
    for user_id, environment_id in ((other, running), (admin, running), (owner, 999)):
        with pytest.raises(DomainError) as caught:
            environments.load_owned_environment(user_id, environment_id)
        assert (caught.value.status, caught.value.message) == (403, NOT_OWNER)


def test_作成で受け取った画面の言語を環境の用意の実行に渡す(platform, owner, monkeypatch):
    received = []
    original = platform.services.provisioner.run_provisioning

    def record(environment_id, first, obsolete_volumes=(), ui_language="en", repository_url="", set_names=()):
        received.append((first, ui_language))
        original(
            environment_id,
            first,
            obsolete_volumes,
            ui_language=ui_language,
            repository_url=repository_url,
            set_names=set_names,
        )

    monkeypatch.setattr(platform.services.provisioner, "run_provisioning", record)
    environments = platform.services.environments
    environments.create_environment(owner, "lang-ja", ui_language="ja")
    environments.create_environment(owner, "lang-none")
    assert received == [(True, "ja"), (True, "en")]


def test_応答を待つ指定の停止は2秒待ってからコンテナを止める(platform, owner, running):
    seen = {}
    platform.clock.on_sleep = lambda: seen.setdefault("state", platform.docker.containers[platform.container(running)])
    platform.services.environments.stop_environment(owner, running, reply_wait=True)
    assert platform.clock.sleeps == [2]
    assert seen["state"] == "running"
    assert state_of(platform, running) == ("stopped", None)


def test_応答を待つ指定の削除は2秒待ってからコンテナを消す(platform, owner, running):
    seen = {}
    platform.clock.on_sleep = lambda: seen.setdefault("exists", platform.container(running) in platform.docker.containers)
    platform.services.environments.delete_environment(owner, running, "dev-env", reply_wait=True)
    assert platform.clock.sleeps == [2]
    assert seen["exists"] is True
    assert platform.row(running) is None


def test_応答を待つ指定が無い停止と削除は待たない(platform, owner, running):
    environments = platform.services.environments
    other = platform.create_environment(owner, "other-env")
    environments.stop_environment(owner, running)
    environments.delete_environment(owner, other, "other-env")
    assert platform.clock.sleeps == []
    assert state_of(platform, running) == ("stopped", None)
    assert platform.row(other) is None


# ---- 削除の完了と失敗 ----


def test_削除で公開アプリと開ける人と共有の権限とNASのマウントの行も消える(platform, owner, running):
    from sqlalchemy import func, select

    from applab.database import session_scope
    from applab.models import AppViewer, NasMount, PublishedApp, SharePermission

    other = platform.add_user("jiro")
    app = platform.services.published_apps.register(running, "web-app", 3000)
    platform.services.published_apps.add_viewer(app["id"], "jiro")
    platform.services.shares.set_permission(running, "jiro", "read")
    platform.services.nas_mounts.add_mount(running, "team", "/mnt/nas/team", False)
    assert other
    platform.services.environments.delete_environment(owner, running, "dev-env")
    with session_scope(platform.services.sessions) as db:
        for model in (PublishedApp, AppViewer, SharePermission, NasMount):
            assert db.scalar(select(func.count()).select_from(model)) == 0


def test_削除の途中で失敗したらエラーにして行を残し_もう一度削除できる(platform, owner, running):
    platform.docker.failures["remove_network"] = DockerError("消せません")
    platform.services.environments.delete_environment(owner, running, "dev-env")
    row = platform.row(running)
    assert (row["state"], row["busy_operation"], row["error_message"]) == ("error", None, "環境を削除できませんでした")
    del platform.docker.failures["remove_network"]
    platform.services.environments.delete_environment(owner, running, "dev-env")
    assert platform.row(running) is None
    assert platform.network(running) not in platform.docker.networks


def test_SMBサーバーの片付けに失敗したら行を消さずエラーにする(platform, owner, running):
    def refuse(_container, command):
        if command[:3] == ["net", "conf", "listshares"]:
            raise DockerError("SMB サーバーに届きません")
        return None

    platform.docker.exec_hook = refuse
    platform.services.environments.delete_environment(owner, running, "dev-env")
    row = platform.row(running)
    assert (row["state"], row["error_message"]) == ("error", "環境を削除できませんでした")
    platform.docker.exec_hook = None
    platform.services.environments.delete_environment(owner, running, "dev-env")
    assert platform.row(running) is None


def test_確認の名前が違えば削除を始めない(platform, owner, running):
    for name in ("dev-en", "dev-env ", "", None):
        with pytest.raises(DomainError) as caught:
            platform.services.environments.delete_environment(owner, running, name)
        assert (caught.value.status, caught.value.message) == (400, "環境の名前が違います")
    assert state_of(platform, running) == ("running", None)


# ---- 利用者の無効化に伴う停止 ----


def test_無効化された利用者の稼働中の環境を1つずつ停止する(platform, owner):
    other = platform.add_user("jiro")
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    stopped = platform.create_environment(owner, "env-3")
    platform.services.environments.stop_environment(owner, stopped)
    others = platform.create_environment(other, "env-1")
    stops_before = platform.docker.names().count("stop_container")
    platform.services.environments.stop_environments_of_user(owner)
    assert [platform.row(i)["state"] for i in (first, second, stopped)] == ["stopped"] * 3
    assert platform.row(others)["state"] == "running"
    assert platform.docker.names().count("stop_container") == stops_before + 2


def test_操作を実行中の環境はその操作が終わるのを待ってから停止する(platform, owner):
    platform.spawner.deferred = True
    environment_id = platform.create_environment(owner)
    platform.spawner.deferred = False

    def finish_creation_after_three_waits():
        if len(platform.clock.sleeps) == 3:
            jobs, platform.spawner.jobs = platform.spawner.jobs, []
            for job in jobs:
                job()

    platform.clock.on_sleep = finish_creation_after_three_waits
    platform.services.environments.stop_environments_of_user(owner)
    assert len(platform.clock.sleeps) == 3
    assert state_of(platform, environment_id) == ("stopped", None)


def test_操作が終わるのを待つのは最長5分(platform, owner, running):
    platform.set_row(running, busy_operation="recreate")
    started = platform.clock.now
    platform.services.environments.stop_environments_of_user(owner)
    waited = platform.clock.now - started
    assert 5 * 60 <= waited <= 5 * 60 + 10
    assert state_of(platform, running) == ("running", "recreate")


# ---- 起動時の整合 ----


def test_起動時に実行中の操作が残っている環境はエラーにして操作の印を消す(platform, owner):
    ids = [platform.create_environment(owner, f"env-{index}") for index in range(3)]
    platform.set_row(ids[0], state="creating", busy_operation="create")
    platform.set_row(ids[1], busy_operation="delete")
    platform.services.environments.reconcile_on_startup()
    first, second, third = (platform.row(i) for i in ids)
    assert (first["state"], first["busy_operation"], first["error_message"]) == ("error", None, "環境を起動できませんでした")
    assert (second["state"], second["busy_operation"], second["error_message"]) == ("error", None, "環境を削除できませんでした")
    assert (third["state"], third["busy_operation"], third["error_message"]) == ("running", None, None)


def test_起動時に稼働中の環境のコンテナが止まっていれば起動する(platform, running):
    platform.docker.containers[platform.container(running)] = "exited"
    platform.services.environments.reconcile_on_startup()
    assert platform.docker.containers[platform.container(running)] == "running"
    assert state_of(platform, running) == ("running", None)


def test_起動時に稼働中の環境のコンテナが無ければエラーにする(platform, running):
    del platform.docker.containers[platform.container(running)]
    platform.services.environments.reconcile_on_startup()
    row = platform.row(running)
    assert (row["state"], row["error_message"]) == ("error", "環境を起動できませんでした")


def test_起動時に稼働中の環境のコンテナを起動できなければエラーにする(platform, running):
    platform.docker.containers[platform.container(running)] = "exited"
    platform.docker.failures["start_container"] = DockerError("起動できません")
    platform.services.environments.reconcile_on_startup()
    row = platform.row(running)
    assert (row["state"], row["error_message"]) == ("error", "環境を起動できませんでした")


def test_起動時に停止中の環境のコンテナは起動しない(platform, owner, running):
    platform.services.environments.stop_environment(owner, running)
    platform.services.environments.reconcile_on_startup()
    assert platform.docker.containers[platform.container(running)] == "exited"
    assert state_of(platform, running) == ("stopped", None)


def test_起動時にCaddyと基盤を各環境のネットワークにつなぎ直す(platform, owner):
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    platform.services.environments.stop_environment(owner, second)
    platform.docker.connections.clear()
    platform.services.environments.reconcile_on_startup()
    for environment_id in (first, second):
        assert platform.docker.connections[platform.network(environment_id)] == {
            "applab-caddy": [],
            "applab-applab": ["applab"],
        }


def test_起動時にネットワークにつなげなくてもほかの環境の整合を続ける(platform, owner):
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    platform.docker.containers[platform.container(second)] = "exited"
    platform.docker.failures["connect_network"] = DockerError("つなげません")
    platform.services.environments.reconcile_on_startup()
    assert platform.docker.containers[platform.container(second)] == "running"
    assert state_of(platform, first) == ("running", None)


def add_production(platform, environment_id, state="running"):
    from applab.database import session_scope
    from applab.models import ProductionEnvironment

    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(environment_id=environment_id, state=state, memory_gb=2, cpus=1, subnet_index=environment_id)
        db.add(production)
        db.flush()
        return production.id


def test_本番環境がある環境の削除は先に本番環境を削除してくださいで断る(platform, owner, running):
    add_production(platform, running)
    with pytest.raises(DomainError) as caught:
        platform.services.environments.delete_environment(owner, running, "dev-env")
    assert (caught.value.status, caught.value.message) == (400, "先に本番環境を削除してください")
    with pytest.raises(DomainError) as caught:
        platform.services.environments.delete_by_admin("taro", "dev-env")
    assert caught.value.message == "先に本番環境を削除してください"
    assert platform.row(running) is not None


def test_本番環境の確認は持ち主の確認のあと(platform, owner, running):
    add_production(platform, running)
    other = platform.add_user("jiro")
    with pytest.raises(DomainError) as caught:
        platform.services.environments.delete_environment(other, running, "dev-env")
    assert caught.value.status == 403


def test_一覧と詳細に本番環境の要約がある(platform, owner, running):
    environments = platform.services.environments
    assert environments.list_environments(owner)[0]["production"] is None
    production_id = add_production(platform, running)
    summary = environments.list_environments(owner)[0]["production"]
    assert summary == {"id": production_id, "state": "running", "monitoring_state": "unmonitored", "busy": False}
    assert environments.get_detail(owner, running)["production"]["state"] == "running"


# ---- リポジトリの URL ----


URL_FORM = "URL の形が正しくありません"


def creation_error(call):
    with pytest.raises(DomainError) as caught:
        call()
    return caught.value


def test_作成で受け取ったリポジトリのURLは前後の空白を取り除いて環境の用意の実行に渡す(platform, owner, monkeypatch):
    received = []
    original = platform.services.provisioner.run_provisioning

    def record(environment_id, first, obsolete_volumes=(), ui_language="en", repository_url="", set_names=()):
        received.append(repository_url)
        original(
            environment_id,
            first,
            obsolete_volumes,
            ui_language=ui_language,
            repository_url=repository_url,
            set_names=set_names,
        )

    monkeypatch.setattr(platform.services.provisioner, "run_provisioning", record)
    environments = platform.services.environments
    environments.create_environment(owner, "with-url", repository_url="  https://git.test/team/app.git ")
    environments.create_environment(owner, "no-url")
    environments.create_environment(owner, "blank-url", repository_url="   ")
    assert received == ["https://git.test/team/app.git", "", ""]


def test_リポジトリのURLは名前の形式のすぐあとに確かめる(platform, owner):
    environments = platform.services.environments
    error = creation_error(lambda: environments.create_environment(owner, "x", repository_url="-x"))
    assert (error.message, error.field) == ("名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "name")
    error = creation_error(
        lambda: environments.create_environment(owner, "new-env", ["no-such-set"], repository_url="-x")
    )
    assert (error.message, error.field) == (URL_FORM, "repository_url")


def test_リポジトリのURLは重複と上限より先に確かめる(make_platform):
    platform = make_platform(max_environments_per_user=1)
    owner = platform.add_user("taro")
    platform.create_environment(owner, "dev-env")
    environments = platform.services.environments
    error = creation_error(lambda: environments.create_environment(owner, "dev-env", repository_url="-x"))
    assert (error.message, error.field) == (URL_FORM, "repository_url")
    error = creation_error(lambda: environments.create_environment(owner, "other", repository_url="-x"))
    assert error.message == URL_FORM


def test_URLの誤りでは環境を作らない(platform, owner):
    environments = platform.services.environments
    before = len(platform.docker.calls)
    for url in ("https://exa mple.com/r.git", "https://user:token@example.com/r.git", "https://e.test/" + "a" * 490):
        creation_error(lambda url=url: environments.create_environment(owner, "bad-url", repository_url=url))
    assert environments.list_environments(owner) == []
    assert platform.docker.calls[before:] == []


def test_URLの誤りの文言(platform, owner):
    environments = platform.services.environments

    def message(url):
        return creation_error(lambda: environments.create_environment(owner, "bad-url", repository_url=url)).message

    assert message("-x") == URL_FORM
    assert message("https://exa mple.com/r.git") == URL_FORM
    assert message("https://user:token@example.com/r.git") == (
        "URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください"
    )
    assert message("https://e.test/" + "a" * 490) == "URL は 500 文字までにしてください"


def test_詳細の警告の並びとプロジェクトの登録の文言(platform, owner, running):
    platform.set_row(running, warning_nas=True, warning_docker=True, warning_project=True)
    detail = platform.services.environments.get_detail(owner, running)
    assert detail["warnings"] == [
        "NAS に接続できませんでした",
        "Docker を起動できませんでした",
        "claudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/dev-env を開いてください",
    ]


def test_cloneの失敗の理由は一覧と詳細のエラーの理由に出る(platform, owner):
    platform.docker.exec_hook = (
        lambda _c, command: platform_result(128, "fatal: repository 'x' not found\n") if "clone" in command else None
    )
    environment_id = platform.services.environments.create_environment(
        owner, "appx", repository_url="https://git.test/none.git"
    )["id"]
    expected = "リポジトリを clone できませんでした: リポジトリが見つかりません。URL と読む権限を確かめてください"
    listed = platform.services.environments.list_environments(owner)
    assert (listed[0]["state"], listed[0]["error_message"]) == ("error", expected)
    assert platform.services.environments.get_detail(owner, environment_id)["error_message"] == expected


def platform_result(code, output):
    from conftest import ExecResult

    return ExecResult(code, output)


# ---- セットを選んだ環境の作成、一覧と詳細のセットの名前、削除 ----


@pytest.fixture
def sets_platform(make_platform):
    platform = make_platform(
        skill_sets=[
            {"name": "first", "url": "http://git.test/first.git"},
            {"name": "second", "url": "http://git.test/second.git", "group": "G"},
            {"name": "third", "url": "http://git.test/third.git", "group": "G"},
        ]
    )
    platform.git.repositories = {
        "http://git.test/first.git": {"skills/f-a/SKILL.md": "f-a"},
        "http://git.test/second.git": {"skills/s-a/SKILL.md": "s-a"},
        "http://git.test/third.git": {"skills/t-a/SKILL.md": "t-a"},
    }
    return platform


def skill_set_rows(platform, environment_id):
    from sqlalchemy import select

    from applab.database import session_scope
    from applab.models import EnvironmentSkillSet

    with session_scope(platform.services.sessions) as db:
        rows = db.scalars(
            select(EnvironmentSkillSet).where(EnvironmentSkillSet.environment_id == environment_id)
        ).all()
        return sorted((row.set_name, row.set_version) for row in rows)


def test_作成で環境に入れたセットの行をpendingで足し_用意のあとに版を書く(sets_platform):
    platform = sets_platform
    owner = platform.add_user("taro")
    platform.spawner.deferred = True
    created = platform.services.environments.create_environment(owner, "with-sets", [" second", "first", "first"])
    assert created["set_names"] == ["first", "second"]
    assert skill_set_rows(platform, created["id"]) == [("first", "pending"), ("second", "pending")]
    platform.spawner.run_all()
    from conftest import COMMIT_A

    assert skill_set_rows(platform, created["id"]) == [("first", COMMIT_A), ("second", COMMIT_A)]


def test_作成で選んだセットの名前の一覧を設定ファイルの順で用意の実行に渡す(sets_platform, monkeypatch):
    platform = sets_platform
    owner = platform.add_user("taro")
    received = []
    monkeypatch.setattr(
        platform.services.provisioner,
        "run_provisioning",
        lambda environment_id, first, obsolete_volumes=(), **options: received.append(list(options["set_names"])),
    )
    platform.services.environments.create_environment(owner, "with-sets", ["third", "first"])
    platform.services.environments.create_environment(owner, "no-sets")
    platform.spawner.run_all()
    assert received == [["first", "third"], []]


def test_セットの選び方の検査はリポジトリのURLの検査のあと(sets_platform):
    platform = sets_platform
    owner = platform.add_user("taro")
    environments = platform.services.environments
    error = creation_error(lambda: environments.create_environment(owner, "new-env", ["nope"], repository_url="-x"))
    assert error.field == "repository_url"
    error = creation_error(lambda: environments.create_environment(owner, "new-env", ["nope"]))
    assert (error.message, error.field) == ("そのセットはありません: nope", "set_names")
    error = creation_error(lambda: environments.create_environment(owner, "new-env", ["third", "second"]))
    assert (error.message, error.field) == ("second と third は同時に選べません（グループ: G）", "set_names")
    error = creation_error(lambda: environments.create_environment(owner, "new-env", "first"))
    assert (error.message, error.field) == ("セットの指定が正しくありません", "set_names")
    assert environments.list_environments(owner) == []


def test_セットの選び方の誤りは重複と上限より先に断る(make_platform):
    platform = make_platform(max_environments_per_user=1)
    owner = platform.add_user("taro")
    platform.create_environment(owner, "dev-env")
    error = creation_error(lambda: platform.services.environments.create_environment(owner, "dev-env", ["nope"]))
    assert error.field == "set_names"


def test_一覧と詳細のセットの名前は設定ファイルの順で_消えたセットは後ろに名前の順(sets_platform):
    platform = sets_platform
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner, "with-sets", ["second", "first"])
    from applab.database import session_scope
    from applab.models import EnvironmentSkillSet

    with session_scope(platform.services.sessions) as db:
        db.add(EnvironmentSkillSet(environment_id=environment_id, set_name="z-gone", set_version="pending"))
        db.add(EnvironmentSkillSet(environment_id=environment_id, set_name="a-gone", set_version="pending"))
    environments = platform.services.environments
    expected = ["first", "second", "a-gone", "z-gone"]
    assert environments.list_environments(owner)[0]["set_names"] == expected
    detail = environments.get_detail(owner, environment_id)
    assert detail["set_names"] == expected
    assert "has_set_update" not in detail


def test_セットを選ばない環境のセットの名前は空の一覧で新しい版の印は偽(platform, owner, running):
    listed = platform.services.environments.list_environments(owner)[0]
    assert (listed["set_names"], listed["has_set_update"]) == ([], False)


def test_一覧の新しい版の印は入れたセットのどれかが新しければ真(sets_platform):
    from conftest import COMMIT_B

    platform = sets_platform
    owner = platform.add_user("taro")
    platform.create_environment(owner, "with-sets", ["first", "second"])
    platform.git.latest_by_url = {"http://git.test/second.git": COMMIT_B}
    assert platform.services.environments.list_environments(owner)[0]["has_set_update"] is True


def test_削除で環境に入れたセットの行も消える(sets_platform):
    platform = sets_platform
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner, "with-sets", ["first", "second"])
    assert len(skill_set_rows(platform, environment_id)) == 2
    platform.services.environments.delete_environment(owner, environment_id, "with-sets")
    platform.spawner.run_all()
    assert platform.row(environment_id) is None
    assert skill_set_rows(platform, environment_id) == []


def test_詳細の警告は3種類だけ(platform, owner, running):
    platform.set_row(running, warning_nas=False, warning_docker=False, warning_project=False)
    assert platform.services.environments.get_detail(owner, running)["warnings"] == []
