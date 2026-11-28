"""認証 API の結合テスト。ログイン、ログアウト、自分の情報の取得、自分のパスワードの変更、Origin の確認。"""

import time

import pytest
from conftest import ADMIN_PASSWORD, ADMIN_USERNAME, BASE_URL, USER_PASSWORD, assert_error

LOGIN_FAILED = "ユーザー名またはパスワードが違います"
COOKIE = "applab_session"


def login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


# ---- ログイン ----


def test_ログインに成功すると自分の情報とログインのクッキーを返す(platform):
    platform.api_user("taro")
    response = login(platform.client(), "taro", USER_PASSWORD)
    assert response.status_code == 200
    assert response.json() == {"username": "taro", "display_name": "taro さん", "role": "user"}
    assert response.cookies.get(COOKIE)


def test_最初の管理者は設定のユーザー名とパスワードでログインできる(platform):
    response = login(platform.client(), ADMIN_USERNAME, ADMIN_PASSWORD)
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_クッキーは有効時間12時間でスクリプトから読めず別のサイトからの通信に付かない(platform):
    response = login(platform.client(), ADMIN_USERNAME, ADMIN_PASSWORD)
    attributes = [part.strip().lower() for part in response.headers["set-cookie"].split(";")]
    assert attributes[0].startswith(COOKIE + "=")
    assert "max-age=43200" in attributes
    assert "httponly" in attributes
    assert "samesite=lax" in attributes
    assert "path=/" in attributes
    assert "secure" not in attributes


def test_本番のHTTPSではクッキーをHTTPSだけで送る指定を付ける(make_platform):
    platform = make_platform(tls_enabled=True)
    response = login(platform.client(), ADMIN_USERNAME, ADMIN_PASSWORD)
    assert response.status_code == 200
    attributes = [part.strip().lower() for part in response.headers["set-cookie"].split(";")]
    assert "secure" in attributes
    assert "httponly" in attributes


def test_クッキーの値には利用者の番号と12時間後の有効期限が入っている(platform):
    client = platform.admin()
    cookie = client.cookies.get(COOKIE)
    assert platform.services.session_manager.verify(cookie) == client.get("/api/auth/me").json()["id"]
    import jwt

    payload = jwt.decode(cookie, options={"verify_signature": False})
    assert payload["exp"] - payload["iat"] == 12 * 60 * 60
    assert abs(payload["iat"] - time.time()) < 60


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "nobody", "password": USER_PASSWORD},
        {"username": "taro", "password": "wrong-password"},
        {"username": "taro", "password": ""},
        {"username": "", "password": USER_PASSWORD},
        {"username": "taro"},
        {"password": USER_PASSWORD},
        {},
        {"username": "TARO", "password": USER_PASSWORD},
        {"username": "taro", "password": 12345678},
    ],
)
def test_ユーザー名が無いかパスワードが違えば401(platform, payload):
    platform.api_user("taro")
    client = platform.client()
    response = client.post("/api/auth/login", json=payload)
    assert_error(response, 401, LOGIN_FAILED)
    assert COOKIE not in response.cookies
    assert "set-cookie" not in response.headers
    assert client.get("/api/auth/me").status_code == 401


def test_無効化されている利用者は正しいパスワードでも同じ401(platform):
    platform.api_user("taro")
    admin = platform.admin()
    taro_id = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "taro")
    assert admin.post(f"/api/users/{taro_id}/disable").status_code == 200
    assert_error(login(platform.client(), "taro", USER_PASSWORD), 401, LOGIN_FAILED)
    assert admin.post(f"/api/users/{taro_id}/enable").status_code == 200
    assert login(platform.client(), "taro", USER_PASSWORD).status_code == 200


def test_回数によるロックはしない(platform):
    platform.api_user("taro")
    client = platform.client()
    for _attempt in range(10):
        assert_error(login(client, "taro", "wrong-password"), 401, LOGIN_FAILED)
    assert login(client, "taro", USER_PASSWORD).status_code == 200


# ---- 自分の情報とログインの確認 ----


def test_自分の情報の取得(platform):
    taro = platform.api_user("taro")
    body = taro.get("/api/auth/me").json()
    assert (body["username"], body["display_name"], body["role"]) == ("taro", "taro さん", "user")
    admin = platform.admin().get("/api/auth/me").json()
    assert (admin["username"], admin["role"]) == (ADMIN_USERNAME, "admin")


PROTECTED = [
    ("GET", "/api/auth/me"),
    ("PUT", "/api/auth/password"),
    ("GET", "/api/users"),
    ("POST", "/api/users"),
    ("POST", "/api/users/1/disable"),
    ("POST", "/api/users/1/enable"),
    ("POST", "/api/users/1/reset-password"),
    ("GET", "/api/connection-settings"),
    ("PUT", "/api/connection-settings"),
    ("GET", "/api/announcements"),
    ("GET", "/api/skill-sets"),
    ("GET", "/api/environments"),
    ("POST", "/api/environments"),
    ("GET", "/api/environments/1"),
    ("POST", "/api/environments/1/stop"),
    ("POST", "/api/environments/1/resume"),
    ("GET", "/api/environments/1/unsaved-changes"),
    ("DELETE", "/api/environments/1"),
    ("POST", "/api/environments/1/apps"),
    ("DELETE", "/api/apps/1"),
    ("PUT", "/api/apps/1/visibility"),
    ("POST", "/api/apps/1/viewers"),
    ("DELETE", "/api/apps/1/viewers/taro"),
    ("PUT", "/api/environments/1/share-permissions/taro"),
    ("DELETE", "/api/environments/1/share-permissions/taro"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_ログインが要るAPIはクッキーが無ければ401(platform, method, path):
    response = platform.client().request(method, path, json={})
    assert_error(response, 401, "ログインしてください", None)


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_ログインが要るAPIはクッキーが無効なら401(platform, method, path):
    client = platform.client()
    client.cookies.set(COOKIE, "broken.cookie.value")
    assert client.request(method, path, json={}).status_code == 401


def test_有効時間が過ぎたクッキーは401(platform):
    admin = platform.admin()
    user_id = admin.get("/api/auth/me").json()["id"]
    manager = platform.services.session_manager
    client = platform.client()
    client.cookies.set(COOKIE, manager.issue(user_id, now=time.time() - 12 * 60 * 60 - 60))
    assert_error(client.get("/api/auth/me"), 401, "ログインしてください")
    client.cookies.set(COOKIE, manager.issue(user_id, now=time.time() - 12 * 60 * 60 + 60))
    assert client.get("/api/auth/me").status_code == 200


def test_別の鍵で署名したクッキーは401(platform):
    from applab.security import SessionManager

    client = platform.client()
    client.cookies.set(COOKIE, SessionManager(b"another-secret-another-secret-00").issue(1))
    assert client.get("/api/auth/me").status_code == 401


def test_無効化された利用者はその時点からログイン中のクッキーでも通らない(platform):
    taro = platform.api_user("taro")
    admin = platform.admin()
    assert taro.get("/api/environments").status_code == 200
    taro_id = taro.get("/api/auth/me").json()["id"]
    assert admin.post(f"/api/users/{taro_id}/disable").status_code == 200
    assert taro.get("/api/environments").status_code == 401
    assert taro.get("/api/auth/me").status_code == 401
    assert admin.post(f"/api/users/{taro_id}/enable").status_code == 200
    assert taro.get("/api/auth/me").status_code == 200


# ---- ログアウト ----


def test_ログアウトするとクッキーが消えログインが要るAPIを呼べなくなる(platform):
    taro = platform.api_user("taro")
    response = taro.post("/api/auth/logout")
    assert response.status_code == 200
    assert COOKIE + "=" in response.headers["set-cookie"]
    assert not taro.cookies.get(COOKIE)
    assert taro.get("/api/auth/me").status_code == 401


def test_ログインしていなくてもログアウトは成功する(platform):
    assert platform.client().post("/api/auth/logout").status_code == 200


# ---- パスワードの変更 ----


def change(client, current, new):
    return client.put("/api/auth/password", json={"current_password": current, "new_password": new})


def test_パスワードを変えると新しいパスワードでログインでき古いパスワードは使えない(platform):
    taro = platform.api_user("taro")
    assert change(taro, USER_PASSWORD, "changed-pass-0002").status_code == 200
    assert login(platform.client(), "taro", "changed-pass-0002").status_code == 200
    assert_error(login(platform.client(), "taro", USER_PASSWORD), 401, LOGIN_FAILED)


def test_パスワードを変えるとSMBサーバーのパスワードも同じ値に変わる(platform):
    taro = platform.api_user("taro")
    assert platform.docker.smb_users["taro"]["password"] == USER_PASSWORD
    assert change(taro, USER_PASSWORD, "changed-pass-0002").status_code == 200
    assert platform.docker.smb_users["taro"]["password"] == "changed-pass-0002"
    assert all("changed-pass-0002" not in " ".join(entry.command) for entry in platform.docker.samba_execs())


@pytest.mark.parametrize("current", ["wrong-password", "", None])
def test_今のパスワードが違えば400(platform, current):
    taro = platform.api_user("taro")
    assert_error(change(taro, current, "changed-pass-0002"), 400, "今のパスワードが違います", "current_password")
    assert login(platform.client(), "taro", USER_PASSWORD).status_code == 200
    assert platform.docker.smb_users["taro"]["password"] == USER_PASSWORD


@pytest.mark.parametrize("new", ["1234567", "", None])
def test_新しいパスワードが8文字未満なら400(platform, new):
    taro = platform.api_user("taro")
    assert_error(change(taro, USER_PASSWORD, new), 400, "パスワードは 8 文字以上にしてください", "new_password")
    assert login(platform.client(), "taro", USER_PASSWORD).status_code == 200
    assert platform.docker.smb_users["taro"]["password"] == USER_PASSWORD


def test_新しいパスワードはちょうど8文字なら通る(platform):
    taro = platform.api_user("taro")
    assert change(taro, USER_PASSWORD, "12345678").status_code == 200
    assert login(platform.client(), "taro", "12345678").status_code == 200


def test_パスワードの変更は本人のものだけに効く(platform):
    taro = platform.api_user("taro")
    platform.api_user("jiro")
    assert change(taro, USER_PASSWORD, "changed-pass-0002").status_code == 200
    assert login(platform.client(), "jiro", USER_PASSWORD).status_code == 200
    assert platform.docker.smb_users["jiro"]["password"] == USER_PASSWORD


# ---- Origin ヘッダーの確認 ----


STATE_CHANGING = [(method, path) for method, path in PROTECTED if method != "GET"] + [
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
]


@pytest.mark.parametrize(("method", "path"), STATE_CHANGING)
@pytest.mark.parametrize("origin", ["http://applab.test:20000", "http://applab.test:21000", "http://evil.test:8080"])
def test_状態を変えるAPIはOriginが基盤のURLと違えば403(platform, method, path, origin):
    admin = platform.admin()
    response = admin.request(method, path, json={}, headers={"Origin": origin})
    assert response.status_code == 403
    assert set(response.json()) == {"code", "message", "field"}


def test_Originが基盤のURLと違えば正しいパスワードでもログインできない(platform):
    client = platform.client()
    response = client.post(
        "/api/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
        headers={"Origin": "http://applab.test:20000"},
    )
    assert response.status_code == 403
    assert "set-cookie" not in response.headers
    assert client.get("/api/auth/me").status_code == 401


def test_Originが基盤のURLと違えば操作は実行されない(platform):
    taro = platform.api_user("taro")
    foreign = {"Origin": "http://applab.test:20000"}
    assert taro.post("/api/environments", json={"name": "dev-env"}, headers=foreign).status_code == 403
    assert taro.get("/api/environments").json() == []
    assert change_with(taro, foreign).status_code == 403
    assert login(platform.client(), "taro", USER_PASSWORD).status_code == 200
    saved = taro.put("/api/connection-settings", json={"ai_mode": "endpoint"}, headers=foreign)
    assert saved.status_code == 403
    assert taro.get("/api/connection-settings").json()["ai_mode"] == "subscription"


def change_with(client, headers):
    return client.put(
        "/api/auth/password",
        json={"current_password": USER_PASSWORD, "new_password": "changed-pass-0002"},
        headers=headers,
    )


@pytest.mark.parametrize("origin", [BASE_URL, BASE_URL + "/"])
def test_Originが基盤のURLなら通す(platform, origin):
    client = platform.client()
    response = client.post(
        "/api/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}, headers={"Origin": origin}
    )
    assert response.status_code == 200
    created = client.post(
        "/api/users",
        json={"username": "taro", "display_name": "太郎", "password": USER_PASSWORD},
        headers={"Origin": origin},
    )
    assert created.status_code == 200


def test_Originが無い通信は通す(platform):
    taro = platform.api_user("taro")
    assert taro.post("/api/environments", json={"name": "dev-env"}).status_code == 200


def test_状態を変えないAPIはOriginを見ない(platform):
    taro = platform.api_user("taro")
    foreign = {"Origin": "http://applab.test:20000"}
    for path in ("/api/auth/me", "/api/environments", "/api/connection-settings", "/api/skill-sets", "/api/announcements"):
        assert taro.get(path, headers=foreign).status_code == 200


def test_HTTPSの基盤ではhttpsのURLだけを自分のURLとして通す(make_platform):
    platform = make_platform(tls_enabled=True)
    payload = {"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    client = platform.client()
    assert client.post("/api/auth/login", json=payload, headers={"Origin": BASE_URL}).status_code == 403
    secure = client.post("/api/auth/login", json=payload, headers={"Origin": "https://applab.test:8080"})
    assert secure.status_code == 200
