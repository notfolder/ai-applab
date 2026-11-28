"""公開アプリ API の結合テスト。登録、取り下げ、開ける人の範囲の切り替え、開ける人の追加と削除。"""

import pytest
from conftest import NOT_OWNER, assert_error

NOT_REGISTERED = "その利用者は登録されていません"


@pytest.fixture
def taro(platform):
    return platform.api_user("taro")


@pytest.fixture
def jiro(platform):
    return platform.api_user("jiro")


@pytest.fixture
def env(taro):
    response = taro.post("/api/environments", json={"name": "dev-env"})
    assert response.status_code == 200
    return response.json()["id"]


def register(client, environment_id, name="web-app", port=3000):
    return client.post(f"/api/environments/{environment_id}/apps", json={"name": name, "port": port})


@pytest.fixture
def app(taro, env):
    response = register(taro, env)
    assert response.status_code == 200, response.text
    return response.json()


def apps_of(client, environment_id):
    return client.get(f"/api/environments/{environment_id}").json()["apps"]


def viewers(app):
    return [viewer["username"] for viewer in app["viewers"]]


# ---- 登録 ----


def test_登録すると公開アプリとURLを返す(platform, taro, env):
    response = register(taro, env)
    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["internal_port"], body["public_port"]) == ("web-app", 3000, 20000)
    assert body["url"].rstrip("/") == "http://applab.test:20000"
    assert [a["id"] for a in apps_of(taro, env)] == [body["id"]]


def test_開ける人の範囲は指定した人だけ_開ける人は持ち主だけで始まる(platform, taro, env):
    body = register(taro, env).json()
    assert body["visibility"] == "specified"
    assert [(v["username"], v["is_owner"]) for v in body["viewers"]] == [("taro", True)]


def test_公開用のポートは登録のたびに別の番号(platform, taro, env):
    ports = [register(taro, env, f"app-{index}", 3000 + index).json()["public_port"] for index in range(3)]
    assert ports == [20000, 20001, 20002]


@pytest.mark.parametrize(
    "name", ["ab", "a" * 31, "Web-app", "web_app", "web app", "アプリ", "", None, "web.app", 123]
)
def test_名前の形式の違反は400と理由(platform, taro, env, name):
    response = register(taro, env, name, 3000)
    assert response.status_code == 400
    body = response.json()
    assert set(body) == {"code", "message", "field"}
    assert body["field"] == "name"
    assert body["message"]
    assert apps_of(taro, env) == []


@pytest.mark.parametrize("port", [1023, 65536, 0, -3000, None, "abc", "", 3000.5])
def test_ポート番号の形式の違反は400と理由(platform, taro, env, port):
    response = register(taro, env, "web-app", port)
    assert response.status_code == 400
    assert response.json()["field"] == "port"
    assert response.json()["message"]
    assert apps_of(taro, env) == []


@pytest.mark.parametrize(("name", "port"), [("abc", 1024), ("a" * 30, 65535)])
def test_形式の境界は通る(platform, taro, env, name, port):
    assert register(taro, env, name, port).status_code == 200


def test_項目の無い登録は400(platform, taro, env):
    assert taro.post(f"/api/environments/{env}/apps", json={}).status_code == 400
    assert taro.post(f"/api/environments/{env}/apps").status_code == 400


def test_同じ環境の中の名前の重複は400と理由(platform, taro, env, app):
    response = register(taro, env, "web-app", 3001)
    assert response.status_code == 400
    assert response.json()["field"] == "name"
    assert response.json()["message"]
    assert len(apps_of(taro, env)) == 1


def test_同じ環境の中のポート番号の重複は400と理由(platform, taro, env, app):
    response = register(taro, env, "other-app", 3000)
    assert response.status_code == 400
    assert response.json()["field"] == "port"
    assert response.json()["message"]
    assert len(apps_of(taro, env)) == 1


def test_環境が違えば同じ名前とポート番号で登録できる(platform, taro, env, app):
    second = taro.post("/api/environments", json={"name": "second-env"}).json()["id"]
    response = register(taro, second, "web-app", 3000)
    assert response.status_code == 200
    assert response.json()["public_port"] != app["public_port"]


def test_数の上限を超える登録は400(platform, taro, env):
    for index in range(5):
        assert register(taro, env, f"app-{index}", 3000 + index).status_code == 200
    assert_error(register(taro, env, "app-5", 3005), 400, "公開アプリは 5 個までです")
    assert len(apps_of(taro, env)) == 5


def test_数の上限の文言の数は設定の値で_取り下げればまた登録できる(make_platform):
    platform = make_platform(max_published_apps_per_environment=2)
    taro = platform.api_user("taro")
    env = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    first = register(taro, env, "app-0", 3000).json()
    assert register(taro, env, "app-1", 3001).status_code == 200
    assert_error(register(taro, env, "app-2", 3002), 400, "公開アプリは 2 個までです")
    assert taro.delete(f"/api/apps/{first['id']}").status_code == 200
    assert register(taro, env, "app-2", 3002).status_code == 200


def test_数の上限は環境ごとに数える(make_platform):
    platform = make_platform(max_published_apps_per_environment=1)
    taro = platform.api_user("taro")
    first = taro.post("/api/environments", json={"name": "env-a"}).json()["id"]
    second = taro.post("/api/environments", json={"name": "env-b"}).json()["id"]
    assert register(taro, first).status_code == 200
    assert register(taro, second).status_code == 200
    assert register(taro, second, "app-2", 3001).status_code == 400


def test_公開用のポートの空きが無ければ400(make_platform):
    platform = make_platform(app_port_start=20000, app_port_end=20001)
    taro = platform.api_user("taro")
    jiro = platform.api_user("jiro")
    first = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    second = jiro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    assert register(taro, first, "app-0", 3000).status_code == 200
    other = register(jiro, second, "app-0", 3000).json()
    assert_error(register(taro, first, "app-1", 3001), 400, "公開用のポートに空きがありません")
    assert len(apps_of(taro, first)) == 1
    assert jiro.delete(f"/api/apps/{other['id']}").status_code == 200
    assert register(taro, first, "app-1", 3001).json()["public_port"] == 20001


def test_持ち主でなければ登録は403(platform, taro, jiro, env):
    assert_error(register(jiro, env), 403, NOT_OWNER)
    assert_error(register(platform.admin(), env), 403, NOT_OWNER)
    assert_error(register(taro, 999), 403, NOT_OWNER)
    assert apps_of(taro, env) == []


# ---- 取り下げ ----


def test_取り下げると公開アプリが無くなりURLは通らなくなる(platform, taro, env, app):
    port = {"X-Applab-Port": str(app["public_port"])}
    assert taro.get("/gate/app", headers=port).status_code == 200
    assert taro.delete(f"/api/apps/{app['id']}").status_code == 200
    assert apps_of(taro, env) == []
    assert taro.get("/gate/app", headers=port).status_code == 404


def test_持ち主でなければ取り下げは403(platform, taro, jiro, env, app):
    assert_error(jiro.delete(f"/api/apps/{app['id']}"), 403, NOT_OWNER)
    assert_error(platform.admin().delete(f"/api/apps/{app['id']}"), 403, NOT_OWNER)
    assert len(apps_of(taro, env)) == 1


def test_開ける人に入っていても持ち主でなければ取り下げは403(platform, taro, jiro, env, app):
    assert taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"}).status_code == 200
    assert_error(jiro.delete(f"/api/apps/{app['id']}"), 403, NOT_OWNER)
    assert_error(jiro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}), 403, NOT_OWNER)


def test_無い公開アプリへの操作は403(platform, taro, env):
    assert taro.delete("/api/apps/999").status_code == 403
    assert taro.put("/api/apps/999/visibility", json={"visibility": "all"}).status_code == 403
    assert taro.post("/api/apps/999/viewers", json={"username": "taro"}).status_code == 403
    assert taro.delete("/api/apps/999/viewers/taro").status_code == 403


# ---- 開ける人の範囲 ----


def test_開ける人の範囲を切り替えると更新後の公開アプリを返す(platform, taro, env, app):
    response = taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"})
    assert response.status_code == 200
    assert (response.json()["id"], response.json()["visibility"]) == (app["id"], "all")
    assert apps_of(taro, env)[0]["visibility"] == "all"
    back = taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "specified"})
    assert back.json()["visibility"] == "specified"
    assert viewers(back.json()) == ["taro"]


@pytest.mark.parametrize("visibility", ["everyone", "", None, "ALL", 1])
def test_開ける人の範囲はallかspecifiedだけ(platform, taro, env, app, visibility):
    response = taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": visibility})
    assert response.status_code == 400
    assert response.json()["message"]
    assert apps_of(taro, env)[0]["visibility"] == "specified"


def test_持ち主でなければ開ける人の範囲の切り替えは403(platform, taro, jiro, env, app):
    assert_error(jiro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}), 403, NOT_OWNER)
    assert_error(platform.admin().put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}), 403, NOT_OWNER)
    assert apps_of(taro, env)[0]["visibility"] == "specified"


# ---- 開ける人 ----


def test_開ける人を足すと更新後の公開アプリを返す(platform, taro, jiro, env, app):
    response = taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    assert response.status_code == 200
    assert [(v["username"], v["display_name"], v["is_owner"]) for v in response.json()["viewers"]] == [
        ("taro", "taro さん", True),
        ("jiro", "jiro さん", False),
    ]
    assert viewers(apps_of(taro, env)[0]) == ["taro", "jiro"]


def test_同じ人を2度足しても1人のまま(platform, taro, jiro, env, app):
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    response = taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    assert response.status_code == 200
    assert viewers(response.json()) == ["taro", "jiro"]


@pytest.mark.parametrize("username", ["nobody-here", "", None, "JIRO"])
def test_登録されていないユーザー名を足すと400(platform, taro, jiro, env, app, username):
    response = taro.post(f"/api/apps/{app['id']}/viewers", json={"username": username})
    assert_error(response, 400, NOT_REGISTERED, "username")
    assert viewers(apps_of(taro, env)[0]) == ["taro"]


def test_無効な利用者を足すと400(platform, taro, jiro, env, app):
    admin = platform.admin()
    jiro_id = jiro.get("/api/auth/me").json()["id"]
    assert admin.post(f"/api/users/{jiro_id}/disable").status_code == 200
    assert_error(taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"}), 400, NOT_REGISTERED)
    assert admin.post(f"/api/users/{jiro_id}/enable").status_code == 200
    assert taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"}).status_code == 200


def test_開ける人を外すと更新後の公開アプリを返す(platform, taro, jiro, env, app):
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    response = taro.delete(f"/api/apps/{app['id']}/viewers/jiro")
    assert response.status_code == 200
    assert viewers(response.json()) == ["taro"]
    assert viewers(apps_of(taro, env)[0]) == ["taro"]


def test_登録されていないユーザー名を外そうとすると400(platform, taro, env, app):
    assert_error(taro.delete(f"/api/apps/{app['id']}/viewers/nobody-here"), 400, NOT_REGISTERED)


def test_持ち主を外そうとすると400(platform, taro, jiro, env, app):
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    assert_error(taro.delete(f"/api/apps/{app['id']}/viewers/taro"), 400, "持ち主は外せません")
    assert viewers(apps_of(taro, env)[0]) == ["taro", "jiro"]


def test_持ち主でなければ開ける人の追加と削除は403(platform, taro, jiro, env, app):
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    platform.api_user("hanako")
    for client in (jiro, platform.admin()):
        assert_error(client.post(f"/api/apps/{app['id']}/viewers", json={"username": "hanako"}), 403, NOT_OWNER)
        assert_error(client.delete(f"/api/apps/{app['id']}/viewers/jiro"), 403, NOT_OWNER)
        assert_error(client.delete(f"/api/apps/{app['id']}/viewers/taro"), 403, NOT_OWNER)
    assert viewers(apps_of(taro, env)[0]) == ["taro", "jiro"]


def test_開ける人の指定は公開アプリごとに別(platform, taro, jiro, env, app):
    second = register(taro, env, "second-app", 3001).json()
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    by_name = {a["name"]: a for a in apps_of(taro, env)}
    assert viewers(by_name["web-app"]) == ["taro", "jiro"]
    assert viewers(by_name["second-app"]) == ["taro"]
    assert second["visibility"] == "specified"
