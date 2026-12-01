"""利用者の管理 API の結合テスト。管理者による一覧、登録、無効化、有効化、パスワードの再設定。"""

import pytest
from conftest import ADMIN_USERNAME, USER_PASSWORD, assert_error

VALID = {"username": "taro", "display_name": "太郎", "password": USER_PASSWORD}


def login(platform, username, password):
    return platform.client().post("/api/auth/login", json={"username": username, "password": password})


def user_id_of(admin, username):
    return next(user["id"] for user in admin.get("/api/users").json() if user["username"] == username)


# ---- 一覧と登録 ----


def test_管理者は利用者の一覧を取得できる(platform):
    admin = platform.admin()
    platform.api_user("taro")
    users = admin.get("/api/users").json()
    assert [(u["username"], u["role"], u["is_active"]) for u in users] == [
        (ADMIN_USERNAME, "admin", True),
        ("taro", "user", True),
    ]
    assert all("password" not in key for user in users for key in user)


def test_管理者は利用者を登録でき_登録した利用者を返す(platform):
    admin = platform.admin()
    response = admin.post("/api/users", json=VALID)
    assert response.status_code == 200
    body = response.json()
    assert (body["username"], body["display_name"], body["role"], body["is_active"]) == ("taro", "太郎", "user", True)
    assert USER_PASSWORD not in response.text
    assert login(platform, "taro", USER_PASSWORD).status_code == 200


def test_登録した利用者はSMBサーバーにも同じユーザー名とパスワードで登録される(platform):
    platform.admin().post("/api/users", json=VALID)
    assert platform.docker.smb_users["taro"] == {"password": USER_PASSWORD, "enabled": True}


def test_管理者として登録できる(platform):
    admin = platform.admin()
    response = admin.post("/api/users", json={**VALID, "username": "boss", "is_admin": True})
    assert response.json()["role"] == "admin"
    boss = platform.login("boss")
    assert boss.get("/api/users").status_code == 200
    assert admin.post("/api/users", json={**VALID, "is_admin": False}).json()["role"] == "user"


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/users", None),
        ("POST", "/api/users", {"username": "jiro", "display_name": "次郎", "password": USER_PASSWORD}),
        ("POST", "/api/users/1/disable", None),
        ("POST", "/api/users/1/enable", None),
        ("POST", "/api/users/1/reset-password", {"password": "reset-pass-0003"}),
    ],
)
def test_管理者でなければ403で何も変わらない(platform, method, path, payload):
    taro = platform.api_user("taro")
    admin = platform.admin()
    before = admin.get("/api/users").json()
    response = taro.request(method, path, json=payload)
    assert response.status_code == 403
    assert set(response.json()) == {"code", "message", "field"}
    assert admin.get("/api/users").json() == before
    assert platform.admin().get("/api/auth/me").status_code == 200


def test_ユーザー名の重複は400(platform):
    admin = platform.admin()
    assert admin.post("/api/users", json=VALID).status_code == 200
    assert_error(
        admin.post("/api/users", json={**VALID, "display_name": "別の太郎"}), 400, "そのユーザー名は使われています", "username"
    )
    assert_error(
        admin.post("/api/users", json={**VALID, "username": ADMIN_USERNAME}), 400, "そのユーザー名は使われています", "username"
    )
    assert len(admin.get("/api/users").json()) == 2


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"username": "ab"}, "username"),
        ({"username": "a" * 31}, "username"),
        ({"username": "Taro"}, "username"),
        ({"username": "ta_ro"}, "username"),
        ({"username": "ta ro"}, "username"),
        ({"username": "太郎"}, "username"),
        ({"username": ""}, "username"),
        ({"username": None}, "username"),
        ({"display_name": ""}, "display_name"),
        ({"display_name": "あ" * 51}, "display_name"),
        ({"display_name": None}, "display_name"),
        ({"password": "1234567"}, "password"),
        ({"password": ""}, "password"),
        ({"password": None}, "password"),
    ],
)
def test_形式の違反は400と理由(platform, change, field):
    admin = platform.admin()
    response = admin.post("/api/users", json={**VALID, **change})
    assert response.status_code == 400
    body = response.json()
    assert body["field"] == field
    assert body["message"]
    assert len(admin.get("/api/users").json()) == 1
    assert "taro" not in platform.docker.smb_users


def test_仮のパスワードが8文字未満の理由(platform):
    response = platform.admin().post("/api/users", json={**VALID, "password": "short"})
    assert_error(response, 400, "パスワードは 8 文字以上にしてください", "password")


@pytest.mark.parametrize(
    "change",
    [{"username": "abc"}, {"username": "a" * 30}, {"username": "user-01"}, {"display_name": "あ" * 50}, {"password": "12345678"}],
)
def test_形式の境界は通る(platform, change):
    assert platform.admin().post("/api/users", json={**VALID, **change}).status_code == 200


def test_項目の無い登録は400(platform):
    admin = platform.admin()
    assert admin.post("/api/users", json={}).status_code == 400
    assert admin.post("/api/users").status_code == 400


# ---- 無効化と有効化 ----


def test_自分自身の無効化は400(platform):
    admin = platform.admin()
    me = admin.get("/api/auth/me").json()["id"]
    assert_error(admin.post(f"/api/users/{me}/disable"), 400, "自分自身は無効化できません")
    assert admin.get("/api/auth/me").status_code == 200
    assert admin.get("/api/users").json()[0]["is_active"] is True


def test_無効化するとログインできなくなりSMBサーバーの利用者も無効になる(platform):
    platform.api_user("taro")
    admin = platform.admin()
    response = admin.post(f"/api/users/{user_id_of(admin, 'taro')}/disable")
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert login(platform, "taro", USER_PASSWORD).status_code == 401
    assert platform.docker.smb_users["taro"]["enabled"] is False
    assert [u["is_active"] for u in admin.get("/api/users").json()] == [True, False]


def test_無効化するとその人の稼働中の環境が停止する(platform):
    taro = platform.api_user("taro")
    jiro = platform.api_user("jiro")
    first = taro.post("/api/environments", json={"name": "env-1"}).json()["id"]
    second = taro.post("/api/environments", json={"name": "env-2"}).json()["id"]
    others = jiro.post("/api/environments", json={"name": "env-1"}).json()["id"]
    admin = platform.admin()
    assert admin.post(f"/api/users/{user_id_of(admin, 'taro')}/disable").status_code == 200
    assert platform.row(first)["state"] == "stopped"
    assert platform.row(second)["state"] == "stopped"
    assert platform.docker.containers[platform.container(first)] == "exited"
    assert platform.row(others)["state"] == "running"
    assert jiro.get(f"/api/environments/{others}").json()["state"] == "running"


def test_有効化するとまたログインできSMBサーバーの利用者も有効になる(platform):
    platform.api_user("taro")
    admin = platform.admin()
    taro_id = user_id_of(admin, "taro")
    admin.post(f"/api/users/{taro_id}/disable")
    response = admin.post(f"/api/users/{taro_id}/enable")
    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert login(platform, "taro", USER_PASSWORD).status_code == 200
    assert platform.docker.smb_users["taro"]["enabled"] is True


def test_有効化しても停止した環境は停止中のまま残り持ち主が再開できる(platform):
    taro = platform.api_user("taro")
    environment_id = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    admin = platform.admin()
    taro_id = user_id_of(admin, "taro")
    admin.post(f"/api/users/{taro_id}/disable")
    admin.post(f"/api/users/{taro_id}/enable")
    taro = platform.login("taro")
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "stopped"
    assert taro.post(f"/api/environments/{environment_id}/resume").status_code == 200
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "running"


@pytest.mark.parametrize("action", ["disable", "enable", "reset-password"])
def test_居ない利用者への操作はエラーになる(platform, action):
    response = platform.admin().post(f"/api/users/999/{action}", json={"password": "reset-pass-0003"})
    assert 400 <= response.status_code < 500
    assert set(response.json()) == {"code", "message", "field"}


def test_SMBサーバーの操作に失敗したら登録を取り消して知らせる(platform):
    from conftest import ExecResult

    admin = platform.admin()
    platform.docker.exec_hook = lambda _container, _command: ExecResult(1, "失敗")
    assert_error(admin.post("/api/users", json=VALID), 500, "SMB 共有の設定に失敗しました")
    platform.docker.exec_hook = None
    assert len(admin.get("/api/users").json()) == 1
    assert admin.post("/api/users", json=VALID).status_code == 200


# ---- パスワードの再設定 ----


def test_管理者がパスワードを再設定すると新しいパスワードでログインできる(platform):
    platform.api_user("taro")
    admin = platform.admin()
    response = admin.post(f"/api/users/{user_id_of(admin, 'taro')}/reset-password", json={"password": "reset-pass-0003"})
    assert response.status_code == 200
    assert "reset-pass-0003" not in response.text
    assert login(platform, "taro", "reset-pass-0003").status_code == 200
    assert login(platform, "taro", USER_PASSWORD).status_code == 401
    assert platform.docker.smb_users["taro"]["password"] == "reset-pass-0003"


@pytest.mark.parametrize("password", ["1234567", "", None])
def test_再設定するパスワードが8文字未満なら400(platform, password):
    platform.api_user("taro")
    admin = platform.admin()
    response = admin.post(f"/api/users/{user_id_of(admin, 'taro')}/reset-password", json={"password": password})
    assert_error(response, 400, "パスワードは 8 文字以上にしてください", "password")
    assert login(platform, "taro", USER_PASSWORD).status_code == 200


# ---- 持ち主の変更（Git の接続先とメールアドレスの確かめ、作業フォルダの直下の .env） ----


GIT_SETTINGS = {
    "ai_mode": "subscription",
    "git_kind": "gitlab",
    "git_host": "git.test",
    "git_token": "token-0001",
    "git_user_name": "name",
    "git_user_email": "jiro@example.test",
}


def test_持ち主の変更は新しい持ち主のGitの接続先とメールアドレスを確かめ作業フォルダの直下のenvからAPPLABの行を消す(platform):
    import os

    admin = platform.admin()
    taro = platform.api_user("taro")
    environment_id = taro.post("/api/environments", json={"name": "stock"}).json()["id"]
    jiro = platform.api_user("jiro")
    taro_id = user_id_of(admin, "taro")
    url = f"/api/users/{taro_id}/environments/{environment_id}/transfer"
    message = "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません"
    assert_error(admin.post(url, json={"username": "jiro"}), 400, message, "username")
    dotenv = os.path.join(platform.settings.workspaces_dir, str(environment_id), "app", ".env")
    with open(dotenv, "w", encoding="utf-8") as handle:
        handle.write("APPLAB_AI_KEY=sk-taro-0001\nAPP_MODE=production\n")
    assert jiro.put("/api/connection-settings", json=GIT_SETTINGS).status_code == 200
    response = admin.post(url, json={"username": "jiro"})
    assert response.status_code == 200, response.text
    with open(dotenv, encoding="utf-8") as handle:
        assert handle.read() == "APP_MODE=production\n"
