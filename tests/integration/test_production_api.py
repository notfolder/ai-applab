"""本番環境 API と、本番環境に広げた公開アプリ API、環境 API、接続設定 API、利用者の管理 API の結合テスト。

インターフェース仕様の [追加] の行のエラー（持ち主でない 403、本番環境が無い 404、409、各 400）を確かめる。
"""

import pytest
from conftest import BUSY, NOT_OWNER, assert_error

GIT_SETTINGS = {
    "ai_mode": "subscription",
    "git_kind": "gitlab",
    "git_host": "git.test",
    "git_token": "token-0001",
    "git_user_name": "name",
    "git_user_email": "taro@example.test",
}
NO_PRODUCTION = "本番環境はありません"


@pytest.fixture
def taro(platform):
    client = platform.api_user("taro")
    assert client.put("/api/connection-settings", json=GIT_SETTINGS).status_code == 200
    return client


@pytest.fixture
def env(taro):
    return taro.post("/api/environments", json={"name": "stock"}).json()["id"]


def base(environment_id):
    return f"/api/environments/{environment_id}/production"


@pytest.fixture
def prod(taro, env):
    response = taro.post(base(env))
    assert response.status_code == 200, response.text
    return response.json()


CALLS = [
    ("GET", "", None),
    ("DELETE", "", {"name": "stock"}),
    ("POST", "/release", {"commit": ""}),
    ("POST", "/rollback", None),
    ("POST", "/restart", {"service": ""}),
    ("POST", "/stop", None),
    ("POST", "/resume", None),
    ("PUT", "/dotenv/A", {"value": "1"}),
    ("DELETE", "/dotenv/A", None),
    ("PUT", "/limits", {"memory": 2}),
    ("PUT", "/startup-wait", {"minutes": 3}),
    ("POST", "/apps", {"name": "web-app", "port": 3000}),
    ("POST", "/nas-mounts", {"nas_path": "team", "target_path": "/mnt/nas/team"}),
    ("DELETE", "/nas-mounts?target_path=/mnt/nas/team", None),
]


@pytest.mark.parametrize("method,suffix,body", CALLS)
def test_作成のほかは本番環境が無ければ404(platform, taro, env, method, suffix, body):
    assert_error(taro.request(method, base(env) + suffix, json=body), 404, NO_PRODUCTION)


@pytest.mark.parametrize("method,suffix,body", [("POST", "", None)] + CALLS)
def test_持ち主でなければ403(platform, taro, env, prod, method, suffix, body):
    other = platform.api_user("jiro")
    assert_error(other.request(method, base(env) + suffix, json=body), 403, NOT_OWNER)
    assert_error(platform.admin().request(method, base(env) + suffix, json=body), 403, NOT_OWNER)


@pytest.mark.parametrize("method,suffix,body", [("POST", "", None)] + CALLS)
def test_ログインしていなければ401(platform, env, method, suffix, body):
    assert platform.client().request(method, base(env) + suffix, json=body).status_code == 401


def test_作成の断り(platform, taro, env, prod):
    assert_error(taro.post(base(env)), 400, "本番環境は既にあります")
    other = taro.post("/api/environments", json={"name": "other"}).json()["id"]
    platform.set_row(other, busy_operation="delete")
    assert_error(taro.post(base(other)), 409, BUSY)
    jiro = platform.api_user("jiro")
    jiro_env = jiro.post("/api/environments", json={"name": "j-env"}).json()["id"]
    assert_error(jiro.post(base(jiro_env)), 400, "接続設定に Git の接続先とメールアドレスを登録してください")


def test_作成と詳細(platform, taro, env, prod):
    assert (prod["state"], prod["environment_id"]) == ("creating", env)
    detail = taro.get(base(env)).json()
    assert detail["state"] == "running"
    assert detail["monitoring_state"] == "unmonitored"
    for key in ("warnings", "current", "previous", "last_result", "apps", "limits", "startup_wait_minutes",
                "nas_mounts", "dotenv", "relay_records", "default_branch"):
        assert key in detail
    assert detail["default_branch"] == {"name": "main"}
    listed = taro.get("/api/environments").json()[0]["production"]
    assert (listed["state"], listed["monitoring_state"]) == ("running", "unmonitored")


def test_リリースの確かめのエラー(platform, taro, env, prod):
    assert_error(taro.post(base(env) + "/release", json={}), 400, "先に本番の公開アプリを登録してください")
    assert taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000}).status_code == 200
    platform.set_row(env, state="stopped")
    assert_error(taro.post(base(env) + "/release", json={}), 400, "環境を再開してからリリースしてください")
    platform.set_row(env, state="running")
    platform.docker.git_answers["repository"] = False
    assert_error(taro.post(base(env) + "/release", json={}), 400, "作業フォルダが Git リポジトリではありません")
    platform.docker.git_answers["repository"] = True
    assert_error(taro.post(base(env) + "/release", json={"commit": "-x"}), 400, "そのコミットはありません")
    assert_error(taro.post(base(env) + "/release", json={"commit": "nothing"}), 400, "そのコミットはありません")
    platform.docker.git_answers["tree"] = ["compose.yaml"]
    assert_error(taro.post(base(env) + "/release", json={}), 400, ".env.example がありません")
    platform.docker.git_answers["tree"] = [".env.example"]
    assert_error(taro.post(base(env) + "/release", json={}), 400, "compose のファイルがありません")
    platform.docker.git_answers["tree"] = [".env.example", "docker-compose.yml"]
    platform.docker.git_answers["env_example"] = "B=\nA=\n"
    assert_error(taro.post(base(env) + "/release", json={}), 400, "本番の .env に次の項目がありません: B, A")


def test_リリースと前の版に戻すと停止と再開と削除(platform, taro, env, prod):
    taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000})
    first = taro.post(base(env) + "/release", json={"commit": ""})
    assert first.status_code == 200, first.text
    assert first.json()["uncommitted"] is False
    taro.post(base(env) + "/release", json={"commit": "main"})
    detail = taro.get(base(env)).json()
    assert (detail["state"], detail["last_result"]) == ("running", "リリースしました")
    assert detail["previous"]["commit"] == detail["current"]["commit"]
    assert taro.post(base(env) + "/rollback").status_code == 200
    assert_error(taro.post(base(env) + "/rollback"), 400, "戻せる前の版がありません")
    assert taro.post(base(env) + "/stop").json()["id"] == prod["id"]
    assert taro.get(base(env)).json()["state"] == "stopped"
    assert_error(taro.post(base(env) + "/release", json={}), 409, BUSY)
    assert_error(taro.post(base(env) + "/restart", json={}), 409, BUSY)
    assert taro.post(base(env) + "/resume").status_code == 200
    assert taro.get(base(env)).json()["state"] == "running"
    assert_error(taro.request("DELETE", base(env), json={"name": "wrong"}), 400, "環境の名前が違います")
    assert taro.request("DELETE", base(env), json={"name": "stock"}).status_code == 200
    assert_error(taro.get(base(env)), 404, NO_PRODUCTION)


def test_本番のenvと上限と起動を待つ時間(platform, taro, env, prod):
    assert taro.put(base(env) + "/dotenv/DB_PASSWORD", json={"value": "secret-value-9876", "is_secret": True}).status_code == 200
    assert taro.put(base(env) + "/dotenv/WORKERS", json={"value": "4"}).status_code == 200
    assert taro.get(base(env)).json()["dotenv"] == [
        {"name": "DB_PASSWORD", "value": "****9876", "is_secret": True},
        {"name": "WORKERS", "value": "4", "is_secret": False},
    ]
    assert_error(taro.put(base(env) + "/dotenv/lower", json={"value": "1"}), 400, "項目の名前は半角の英大文字、数字、下線にしてください")
    assert_error(taro.put(base(env) + "/dotenv/A", json={"value": "x\ny"}), 400, "値に改行は使えません")
    assert_error(taro.put(base(env) + "/dotenv/A", json={"value": "x" * 4001}), 400, "値は 4000 文字までです")
    assert_error(taro.delete(base(env) + "/dotenv/NONE"), 400, "その項目はありません")
    assert taro.delete(base(env) + "/dotenv/WORKERS").status_code == 200
    assert taro.put(base(env) + "/limits", json={"memory": 4, "cpus": 2}).status_code == 200
    assert taro.get(base(env)).json()["limits"]["memory_gb"] == 4
    for body in ({"memory": 5}, {"cpus": 0}, {"memory": "x"}, {}):
        assert_error(taro.put(base(env) + "/limits", json=body), 400, "上限は最大でメモリ 4GB、CPU 2 個です")
    assert taro.put(base(env) + "/startup-wait", json={"minutes": 10}).json()["id"] == prod["id"]
    assert taro.get(base(env)).json()["startup_wait_minutes"] == 10
    for value in (0, 31, "abc"):
        assert_error(taro.put(base(env) + "/startup-wait", json={"minutes": value}), 400, "1 から 30 までの分で指定してください")


def test_再起動のサービスの名前(platform, taro, env, prod):
    assert_error(taro.post(base(env) + "/restart", json={"service": "web"}), 400, "そのサービスはありません")
    taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000})
    taro.post(base(env) + "/release", json={})
    assert_error(taro.post(base(env) + "/restart", json={"service": "db"}), 400, "そのサービスはありません")
    assert taro.post(base(env) + "/restart", json={"service": "web"}).status_code == 200


def test_ほかの操作を実行中なら409(platform, taro, env, prod):
    platform.services.productions._update(prod["id"], busy_operation="release", state="releasing")
    for method, suffix, body in [("POST", "/stop", None), ("PUT", "/dotenv/A", {"value": "1"}), ("PUT", "/limits", {"memory": 2})]:
        assert_error(taro.request(method, base(env) + suffix, json=body), 409, BUSY)
    # 起動を待つ時間と公開アプリは実行中の操作と重ねてよい
    assert taro.put(base(env) + "/startup-wait", json={"minutes": 3}).status_code == 200
    assert taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000}).status_code == 200


# ---- 公開アプリ API（本番環境） ----


def test_本番環境の公開アプリの登録と番号で操作するAPIの持ち主の確認(platform, taro, env, prod):
    app = taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000})
    assert app.status_code == 200
    app = app.json()
    assert app["production_id"] == prod["id"]
    env_app = taro.post(f"/api/environments/{env}/apps", json={"name": "web-app", "port": 3000}).json()
    assert env_app["public_port"] != app["public_port"]
    platform.api_user("jiro")
    assert taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"}).status_code == 200
    assert taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}).status_code == 200
    other = platform.login("jiro")
    assert_error(other.delete(f"/api/apps/{app['id']}"), 403, NOT_OWNER)
    assert_error(other.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}), 403, NOT_OWNER)
    assert taro.delete(f"/api/apps/{app['id']}/viewers/jiro").status_code == 200
    assert taro.delete(f"/api/apps/{app['id']}").status_code == 200


# ---- 環境 API、接続設定 API ----


def test_本番環境がある環境の削除は断る(platform, taro, env, prod):
    assert_error(taro.request("DELETE", f"/api/environments/{env}", json={"name": "stock"}), 400, "先に本番環境を削除してください")


def test_本番環境があるあいだはGitの接続先とメールアドレスを消せない(platform, taro, env, prod):
    message = "本番環境があるあいだは、Git の接続先とメールアドレスを消せません"
    response = taro.put("/api/connection-settings", json={"ai_mode": "subscription"})
    assert_error(response, 400, message, "git_user_email")
    response = taro.put("/api/connection-settings", json={**GIT_SETTINGS, "git_kind": ""})
    assert_error(response, 400, message, "git_user_email")
    response = taro.put("/api/connection-settings", json={**GIT_SETTINGS, "git_host": "gitlab.example.test"})
    assert response.status_code == 200, response.text
    assert response.json()["git_host"] == "gitlab.example.test"


# ---- 利用者の管理 API（持ち主の変更） ----


def test_利用者の一覧と利用者の環境の一覧(platform, taro, env, prod):
    admin = platform.admin()
    users = {user["username"]: user for user in admin.get("/api/users").json()}
    assert users["taro"]["has_production"] is True
    environments = admin.get(f"/api/users/{users['taro']['id']}/environments").json()
    assert environments == [{"id": env, "name": "stock", "has_production": True}]
    assert_error(admin.get("/api/users/999/environments"), 404, "その利用者は登録されていません")
    assert taro.get(f"/api/users/{users['taro']['id']}/environments").status_code == 403


def test_持ち主の変更のエラーと成功(platform, taro, env, prod):
    admin = platform.admin()
    users = {user["username"]: user for user in admin.get("/api/users").json()}
    taro_id = users["taro"]["id"]
    url = f"/api/users/{taro_id}/environments/{env}/transfer"
    assert taro.post(url, json={"username": "jiro"}).status_code == 403
    assert_error(admin.post(f"/api/users/{taro_id}/environments/999/transfer", json={"username": "jiro"}), 404, "その環境はありません")
    assert_error(admin.post(url, json={"username": "nobody"}), 400, "その利用者は登録されていません")
    jiro = platform.api_user("jiro")
    assert_error(admin.post(url, json={"username": "jiro"}), 400, "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません")
    jiro.put("/api/connection-settings", json={**GIT_SETTINGS, "git_user_email": "jiro@example.test"})
    jiro.post("/api/environments", json={"name": "stock"})
    assert_error(admin.post(url, json={"username": "jiro"}), 400, "新しい持ち主に同じ名前の環境があります")
    jiro_stock = next(e["id"] for e in jiro.get("/api/environments").json() if e["name"] == "stock")
    jiro.request("DELETE", f"/api/environments/{jiro_stock}", json={"name": "stock"})
    for name in ("j-1", "j-2", "j-3"):
        jiro.post("/api/environments", json={"name": name})
    assert_error(admin.post(url, json={"username": "jiro"}), 400, "環境は 3 つまでです。不要な環境を削除してください")
    j3 = next(e["id"] for e in jiro.get("/api/environments").json() if e["name"] == "j-3")
    jiro.request("DELETE", f"/api/environments/{j3}", json={"name": "j-3"})
    platform.set_row(env, busy_operation="stop")
    assert_error(admin.post(url, json={"username": "jiro"}), 409, BUSY)
    platform.set_row(env, busy_operation=None)
    result = admin.post(url, json={"username": "jiro"})
    assert result.status_code == 200, result.text
    assert result.json()["owner"] == "jiro"
    assert jiro.get(base(env)).status_code == 200
    assert_error(taro.get(base(env)), 403, NOT_OWNER)
    assert ("jiro@example.test", "[applab] stock（本番）: 持ち主になりました") == platform.wait_for_mail()[-1][:2]


# ---- push 済みの確かめ ----


def test_本番環境の作成の確かめの順とエラー仕様(platform, taro, env):
    answers = platform.docker.git_answers
    platform.set_row(env, state="stopped")
    assert_error(taro.post(base(env)), 400, "環境を再開してから本番環境を作ってください")
    platform.set_row(env, state="running")
    answers["repository"] = False
    assert_error(taro.post(base(env)), 400, "作業フォルダが Git リポジトリではありません")
    answers["repository"] = True
    answers["origin"] = ""
    assert_error(
        taro.post(base(env)),
        400,
        "リモートのリポジトリ（origin）がありません。接続設定の Git のホストにリポジトリを作り、push してください",
    )
    answers["origin"] = "git@other.test:team/app.git"
    assert_error(taro.post(base(env)), 400, "リモートのリポジトリが、接続設定の Git のホストと違います")
    answers["origin"] = "https://GIT.test/team/app.git"
    from conftest import ExecResult

    answers["fetch"] = ExecResult(128, "fatal: unable to access\n")
    assert_error(taro.post(base(env)), 400, "リモートのリポジトリに接続できませんでした")
    answers["fetch"] = ExecResult(0, "")
    answers["set_head"] = ExecResult(1, "error: Cannot determine remote HEAD\n")
    assert_error(taro.post(base(env)), 400, "リモートの既定のブランチが分かりません。リモートのリポジトリに push してください")
    answers["set_head"] = ExecResult(0, "")
    del answers["commits"]["refs/remotes/origin/main"]
    assert_error(taro.post(base(env)), 400, "リモートの既定のブランチに push されていないため、本番環境を作れません")
    assert_error(taro.get(base(env)), 404, NO_PRODUCTION)
    answers["commits"]["refs/remotes/origin/main"] = "a" * 40
    assert taro.post(base(env)).status_code == 200


def test_リリースの確かめのpush済みのエラー仕様(platform, taro, env, prod):
    from conftest import ExecResult

    answers = platform.docker.git_answers
    assert taro.post(base(env) + "/apps", json={"name": "web-app", "port": 3000}).status_code == 200
    answers["origin"] = "https://other.test/team/app.git"
    assert_error(taro.post(base(env) + "/release", json={}), 400, "リモートのリポジトリが、接続設定の Git のホストと違います")
    answers["origin"] = "https://git.test/team/app.git"
    answers["fetch"] = ExecResult(128, "fatal: x\n")
    assert_error(taro.post(base(env) + "/release", json={}), 400, "リモートのリポジトリに接続できませんでした")
    answers["fetch"] = ExecResult(0, "")
    answers["commits"]["feature-a"] = "c" * 40
    assert_error(
        taro.post(base(env) + "/release", json={"commit": "feature-a"}),
        400,
        "そのコミットはリモートの既定のブランチ（main）にありません",
    )
    response = taro.post(base(env) + "/release", json={"commit": ""})
    assert response.status_code == 200, response.text
    assert taro.get(base(env)).json()["current"]["commit"] == "a" * 40


def test_詳細の既定のブランチの名前は環境が停止中なら分からない(platform, taro, env, prod):
    platform.set_row(env, state="stopped")
    assert taro.get(base(env)).json()["default_branch"] == {"name": None, "message": "環境が停止中のため分かりません"}
