"""公開アプリの処理の単体テスト。公開用のポートの割り当てと、登録の検証。"""

import pytest

from applab.database import session_scope
from applab.errors import DomainError


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


@pytest.fixture
def env(platform, owner):
    return platform.create_environment(owner)


def allocate(platform):
    with session_scope(platform.services.sessions) as db:
        return platform.services.published_apps.allocate_public_port(db)


def test_公開用のポートは範囲の中で使われていない最も小さい番号(platform, env):
    apps = platform.services.published_apps
    assert allocate(platform) == 20000
    first = apps.register(env, "app-1", 3000)
    second = apps.register(env, "app-2", 3001)
    third = apps.register(env, "app-3", 3002)
    assert [first["public_port"], second["public_port"], third["public_port"]] == [20000, 20001, 20002]
    assert allocate(platform) == 20003
    apps.unpublish(second["id"])
    assert allocate(platform) == 20001
    assert apps.register(env, "app-4", 3003)["public_port"] == 20001


def test_公開用のポートはすべての環境で通しで割り当てる(platform, owner, env):
    other = platform.create_environment(platform.add_user("jiro"), "other-env")
    apps = platform.services.published_apps
    assert apps.register(env, "web-app", 3000)["public_port"] == 20000
    assert apps.register(other, "web-app", 3000)["public_port"] == 20001


def test_公開用のポートの範囲は設定の値(make_platform):
    platform = make_platform(app_port_start=30005, app_port_end=30006)
    env = platform.create_environment(platform.add_user("taro"))
    apps = platform.services.published_apps
    assert apps.register(env, "app-1", 3000)["public_port"] == 30005
    assert apps.register(env, "app-2", 3001)["public_port"] == 30006
    with pytest.raises(DomainError) as caught:
        allocate(platform)
    assert (caught.value.status, caught.value.message) == (400, "公開用のポートに空きがありません")
    with pytest.raises(DomainError) as registered:
        apps.register(env, "app-3", 3002)
    assert (registered.value.status, registered.value.message) == (400, "公開用のポートに空きがありません")


def test_登録した公開アプリのURLは基盤のホスト名と公開用のポート(platform, env):
    app = platform.services.published_apps.register(env, "web-app", 3000)
    assert app["url"].rstrip("/") == "http://applab.test:20000"
    assert app["internal_port"] == 3000
    assert app["environment_id"] == env


def test_開ける人の範囲は指定した人だけ_開ける人は持ち主だけで始まる(platform, env):
    app = platform.services.published_apps.register(env, "web-app", 3000)
    assert app["visibility"] == "specified"
    assert app["viewers"] == [{"username": "taro", "display_name": "taro さん", "is_owner": True}]


@pytest.mark.parametrize("name", ["ab", "a" * 31, "Web-app", "web_app", "web app", "", None, 5, "web-app\n"])
def test_公開アプリの名前の形式に合わないものは断る(platform, env, name):
    with pytest.raises(DomainError) as caught:
        platform.services.published_apps.register(env, name, 3000)
    assert (caught.value.status, caught.value.field) == (400, "name")


@pytest.mark.parametrize("port", [1023, 65536, 0, -1, None, "abc", 3000.5, True, ""])
def test_ポート番号が1024から65535でなければ断る(platform, env, port):
    with pytest.raises(DomainError) as caught:
        platform.services.published_apps.register(env, "web-app", port)
    assert (caught.value.status, caught.value.field) == (400, "port")


@pytest.mark.parametrize(("name", "port"), [("abc", 1024), ("a" * 30, 65535)])
def test_名前とポート番号の境界は通る(platform, env, name, port):
    app = platform.services.published_apps.register(env, name, port)
    assert (app["name"], app["internal_port"]) == (name, port)


def test_同じ環境の中の名前とポート番号の重複は断り_別の環境なら通す(platform, owner, env):
    apps = platform.services.published_apps
    apps.register(env, "web-app", 3000)
    with pytest.raises(DomainError) as same_name:
        apps.register(env, "web-app", 3001)
    assert (same_name.value.status, same_name.value.field) == (400, "name")
    with pytest.raises(DomainError) as same_port:
        apps.register(env, "other-app", 3000)
    assert (same_port.value.status, same_port.value.field) == (400, "port")
    second = platform.create_environment(owner, "second-env")
    assert apps.register(second, "web-app", 3000)["public_port"] == 20001


def test_公開アプリの数の上限は設定の値(make_platform):
    platform = make_platform(max_published_apps_per_environment=2)
    env = platform.create_environment(platform.add_user("taro"))
    apps = platform.services.published_apps
    apps.register(env, "app-1", 3000)
    apps.register(env, "app-2", 3001)
    with pytest.raises(DomainError) as caught:
        apps.register(env, "app-3", 3002)
    assert (caught.value.status, caught.value.message) == (400, "公開アプリは 2 個までです")
    apps.unpublish(1)
    assert apps.register(env, "app-3", 3002)["name"] == "app-3"


def test_登録を断ったときは行を残さない(platform, env):
    apps = platform.services.published_apps
    apps.register(env, "web-app", 3000)
    with pytest.raises(DomainError):
        apps.register(env, "web-app", 3001)
    with session_scope(platform.services.sessions) as db:
        assert apps.count_for(db, env) == 1
    assert allocate(platform) == 20001


def colliding_allocator(platform, collisions):
    """同時の登録とポートが重なる状況を作る。決めた回数だけ、使用中のポートを割り当てようとする。"""
    apps = platform.services.published_apps
    original = apps.allocate_public_port
    calls = []

    def allocate_port(db):
        calls.append(1)
        return 20000 if len(calls) <= collisions else original(db)

    apps.allocate_public_port = allocate_port
    return calls


def test_同時の登録でポートが重なったら割り当てからやり直す(platform, env):
    apps = platform.services.published_apps
    apps.register(env, "app-1", 3000)
    calls = colliding_allocator(platform, 2)
    app = apps.register(env, "app-2", 3001)
    assert len(calls) == 3
    assert app["public_port"] == 20001
    assert [viewer["username"] for viewer in app["viewers"]] == ["taro"]


def test_やり直しは3回までで_それでも重なれば断って行を残さない(platform, env):
    apps = platform.services.published_apps
    apps.register(env, "app-1", 3000)
    calls = colliding_allocator(platform, 99)
    with pytest.raises(DomainError):
        apps.register(env, "app-2", 3001)
    assert len(calls) == 3
    with session_scope(platform.services.sessions) as db:
        assert apps.count_for(db, env) == 1


def add_production(platform, environment_id, state="running"):
    from applab.models import ProductionEnvironment

    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(environment_id=environment_id, state=state, memory_gb=2, cpus=1, subnet_index=environment_id)
        db.add(production)
        db.flush()
        return production.id


def test_本番環境の公開アプリは環境と同じ名前とポートでも登録でき_ポートは共通の範囲(platform, owner, env):
    apps = platform.services.published_apps
    production_id = add_production(platform, env)
    first = apps.register(env, "web-app", 3000)
    second = apps.register(env, "web-app", 3000, production_id=production_id)
    assert (first["public_port"], second["public_port"]) == (20000, 20001)
    assert (second["environment_id"], second["production_id"]) == (None, production_id)
    assert [viewer["username"] for viewer in second["viewers"]] == ["taro"]
    assert second["viewers"][0]["is_owner"] is True
    assert apps.environment_id_of(second["id"]) == env
    assert apps.is_production_app(second["id"]) is True
    assert apps.is_production_app(first["id"]) is False
    assert [app["name"] for app in apps.list_apps(env)] == ["web-app"]
    assert [app["production_id"] for app in apps.list_apps(env, production_id)] == [production_id]


def test_本番環境の公開アプリの数は本番環境ごとに数える(make_platform):
    platform = make_platform(max_published_apps_per_environment=2)
    owner = platform.add_user("taro")
    env = platform.create_environment(owner)
    production_id = add_production(platform, env)
    apps = platform.services.published_apps
    apps.register(env, "app-1", 3000)
    apps.register(env, "app-2", 3001)
    apps.register(env, "app-1", 3000, production_id=production_id)
    apps.register(env, "app-2", 3001, production_id=production_id)
    with pytest.raises(DomainError) as caught:
        apps.register(env, "app-3", 3002, production_id=production_id)
    assert caught.value.message == "公開アプリは 2 個までです"


def test_本番環境の公開アプリの名前とポートの重複は本番環境の中で断る(platform, owner, env):
    apps = platform.services.published_apps
    production_id = add_production(platform, env)
    apps.register(env, "web-app", 3000, production_id=production_id)
    with pytest.raises(DomainError) as caught:
        apps.register(env, "web-app", 3001, production_id=production_id)
    assert caught.value.message == "その名前の公開アプリがあります"
    with pytest.raises(DomainError) as caught:
        apps.register(env, "other", 3000, production_id=production_id)
    assert caught.value.message == "そのポート番号は登録済みです"


def test_本番環境の公開アプリの開ける人の操作(platform, owner, env):
    apps = platform.services.published_apps
    platform.add_user("jiro")
    production_id = add_production(platform, env)
    app = apps.register(env, "web-app", 3000, production_id=production_id)
    assert [v["username"] for v in apps.add_viewer(app["id"], "jiro")["viewers"]] == ["taro", "jiro"]
    assert apps.set_visibility(app["id"], "all")["visibility"] == "all"
    with pytest.raises(DomainError) as caught:
        apps.remove_viewer(app["id"], "taro")
    assert caught.value.message == "持ち主は外せません"
    assert [v["username"] for v in apps.remove_viewer(app["id"], "jiro")["viewers"]] == ["taro"]


def test_ほかの環境の本番環境には登録できない(platform, owner, env):
    other = platform.create_environment(owner, "other-env")
    production_id = add_production(platform, other)
    with pytest.raises(DomainError) as caught:
        platform.services.published_apps.register(env, "web-app", 3000, production_id=production_id)
    assert caught.value.status == 404
