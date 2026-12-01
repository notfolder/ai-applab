"""関門の判定 API（Caddy 専用）の結合テスト。公開アプリ、環境の画面、環境の画面に入るページ。

Caddy は、受けたポート番号を ``X-Applab-Port`` ヘッダーで、元のパスを ``X-Forwarded-Uri`` ヘッダーで渡す。
"""

import json
import re
import time
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from conftest import BASE_URL, NOT_OWNER, ClaudecodeuiError, DockerError

UPSTREAM = "X-Applab-Upstream"
IDENTITY = "X-Platform-Identity"
COOKIE = "applab_session"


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
    return response.json()


@pytest.fixture
def app(taro, env):
    response = taro.post(f"/api/environments/{env['id']}/apps", json={"name": "web-app", "port": 3000})
    assert response.status_code == 200
    return response.json()


def gate(client, path, port, uri=None, **headers):
    sent = {"X-Applab-Port": str(port), **headers}
    if uri is not None:
        sent["X-Forwarded-Uri"] = uri
    return client.get(path, headers=sent, follow_redirects=False)


def assert_login_redirect(response, original_url):
    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}" == BASE_URL
    assert parse_qs(location.query)["next"] == [original_url]
    assert UPSTREAM not in response.headers
    assert IDENTITY not in response.headers


def assert_refused(response, status, message):
    assert response.status_code == status
    assert response.text == message
    assert UPSTREAM not in response.headers
    assert IDENTITY not in response.headers


# ---- 公開アプリ ----


def test_開ける人なら200と送り先と署名付きの証明書の2つのヘッダーを返す(platform, taro, env, app):
    response = gate(taro, "/gate/app", app["public_port"])
    assert response.status_code == 200
    assert response.headers[UPSTREAM] == f"{platform.container(env['id'])}:3000"
    token = response.headers[IDENTITY]
    assert jwt.get_unverified_header(token)["alg"] == "RS256"
    key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(platform.services.signer.jwks()["keys"][0]))
    payload = jwt.decode(token, key, algorithms=["RS256"], issuer="applab")
    assert (payload["iss"], payload["sub"], payload["name"], payload["app"]) == ("applab", "taro", "taro さん", "web-app")
    assert payload["exp"] - payload["iat"] == 5 * 60
    assert abs(payload["iat"] - time.time()) < 60


def test_証明書には公開アプリごとの名前と開いた人が入る(platform, taro, jiro, env, app):
    second = taro.post(f"/api/environments/{env['id']}/apps", json={"name": "second-app", "port": 3001}).json()
    taro.post(f"/api/apps/{second['id']}/viewers", json={"username": "jiro"})
    response = gate(jiro, "/gate/app", second["public_port"])
    assert response.status_code == 200
    assert response.headers[UPSTREAM] == f"{platform.container(env['id'])}:3001"
    payload = jwt.decode(response.headers[IDENTITY], options={"verify_signature": False})
    assert (payload["sub"], payload["name"], payload["app"]) == ("jiro", "jiro さん", "second-app")


def test_ログインしていなければログイン画面へ案内し戻り先に元のURLを付ける(platform, app):
    response = gate(platform.client(), "/gate/app", app["public_port"], "/reports/1?month=11")
    assert_login_redirect(response, "http://applab.test:20000/reports/1?month=11")


def test_元のパスが分からなければ戻り先は公開アプリの先頭(platform, app):
    assert_login_redirect(gate(platform.client(), "/gate/app", app["public_port"]), "http://applab.test:20000/")


def test_クッキーが無効ならログイン画面へ案内する(platform, taro, app):
    client = platform.client()
    client.cookies.set(COOKIE, "broken.cookie.value")
    assert_login_redirect(gate(client, "/gate/app", app["public_port"], "/"), "http://applab.test:20000/")
    expired = platform.client()
    user_id = taro.get("/api/auth/me").json()["id"]
    expired.cookies.set(COOKIE, platform.services.session_manager.issue(user_id, now=time.time() - 13 * 60 * 60))
    assert_login_redirect(gate(expired, "/gate/app", app["public_port"], "/"), "http://applab.test:20000/")


def test_無効化された利用者はログイン中のクッキーでも通らない(platform, taro, jiro, app):
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    assert gate(jiro, "/gate/app", app["public_port"]).status_code == 200
    admin = platform.admin()
    jiro_id = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "jiro")
    assert admin.post(f"/api/users/{jiro_id}/disable").status_code == 200
    assert_login_redirect(gate(jiro, "/gate/app", app["public_port"], "/"), "http://applab.test:20000/")


def test_公開アプリの登録が無いポートは404(platform, taro, app):
    assert_refused(gate(taro, "/gate/app", 20005), 404, "このアプリは公開されていません")


def test_ポート番号が分からなければ404(platform, taro, app):
    assert_refused(taro.get("/gate/app", follow_redirects=False), 404, "このアプリは公開されていません")
    assert_refused(gate(taro, "/gate/app", "abc"), 404, "このアプリは公開されていません")


def test_取り下げた公開アプリのポートは404(platform, taro, app):
    assert taro.delete(f"/api/apps/{app['id']}").status_code == 200
    assert_refused(gate(taro, "/gate/app", app["public_port"]), 404, "このアプリは公開されていません")


def test_開ける人に入っていなければ403(platform, taro, jiro, app):
    assert_refused(gate(jiro, "/gate/app", app["public_port"]), 403, "このアプリを開く権限がありません")
    assert_refused(gate(platform.admin(), "/gate/app", app["public_port"]), 403, "このアプリを開く権限がありません")


def test_開ける人に足すと通り外すと通らない(platform, taro, jiro, app):
    assert taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"}).status_code == 200
    assert gate(jiro, "/gate/app", app["public_port"]).status_code == 200
    assert taro.delete(f"/api/apps/{app['id']}/viewers/jiro").status_code == 200
    assert_refused(gate(jiro, "/gate/app", app["public_port"]), 403, "このアプリを開く権限がありません")


def test_開ける人の範囲を登録者全員にするとログインしていれば通る(platform, taro, jiro, app):
    assert taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"}).status_code == 200
    assert gate(jiro, "/gate/app", app["public_port"]).status_code == 200
    assert gate(platform.admin(), "/gate/app", app["public_port"]).status_code == 200
    assert gate(platform.client(), "/gate/app", app["public_port"], "/").status_code == 302
    assert taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "specified"}).status_code == 200
    assert gate(jiro, "/gate/app", app["public_port"]).status_code == 403


def test_環境が停止中なら503(platform, taro, env, app):
    assert taro.post(f"/api/environments/{env['id']}/stop").status_code == 200
    assert_refused(gate(taro, "/gate/app", app["public_port"]), 503, "アプリは現在動いていません")
    assert taro.post(f"/api/environments/{env['id']}/resume").status_code == 200
    assert gate(taro, "/gate/app", app["public_port"]).status_code == 200


def test_環境が作成中かエラーなら503(platform, taro, env, app):
    taro.post(f"/api/environments/{env['id']}/stop")
    platform.spawner.deferred = True
    taro.post(f"/api/environments/{env['id']}/resume")
    assert_refused(gate(taro, "/gate/app", app["public_port"]), 503, "アプリは現在動いていません")
    platform.docker.failures["start_container"] = DockerError("起動できません")
    platform.spawner.run_all()
    assert platform.row(env["id"])["state"] == "error"
    assert_refused(gate(taro, "/gate/app", app["public_port"]), 503, "アプリは現在動いていません")


def test_利用者が付けた送り先と証明書のヘッダーは判定に使わない(platform, taro, jiro, env, app):
    forged = {UPSTREAM: "evil.test:80", IDENTITY: "forged-token"}
    refused = gate(jiro, "/gate/app", app["public_port"], **forged)
    assert_refused(refused, 403, "このアプリを開く権限がありません")
    passed = gate(taro, "/gate/app", app["public_port"], **forged)
    assert passed.headers[UPSTREAM] == f"{platform.container(env['id'])}:3000"
    assert passed.headers[IDENTITY] != "forged-token"


# ---- 環境の画面 ----


def test_持ち主なら200と送り先のヘッダーを返し証明書は付けない(platform, taro, env):
    response = gate(taro, "/gate/env", env["screen_port"])
    assert response.status_code == 200
    assert response.headers[UPSTREAM] == f"{platform.container(env['id'])}:3001"
    assert IDENTITY not in response.headers


def test_環境の画面もログインしていなければログイン画面へ案内する(platform, env):
    response = gate(platform.client(), "/gate/env", env["screen_port"], "/session/abc")
    assert_login_redirect(response, f"http://applab.test:{env['screen_port']}/session/abc")


def test_持ち主でなければ403(platform, taro, jiro, env):
    assert_refused(gate(jiro, "/gate/env", env["screen_port"]), 403, NOT_OWNER)
    assert_refused(gate(platform.admin(), "/gate/env", env["screen_port"]), 403, NOT_OWNER)


def test_公開アプリを開ける人でも環境の画面は持ち主だけ(platform, taro, jiro, env, app):
    taro.put(f"/api/apps/{app['id']}/visibility", json={"visibility": "all"})
    taro.put(f"/api/environments/{env['id']}/share-permissions/jiro", json={"permission": "write"})
    assert_refused(gate(jiro, "/gate/env", env["screen_port"]), 403, NOT_OWNER)


def test_自分の環境でもほかの人の環境のポートは403(platform, taro, jiro, env):
    other = jiro.post("/api/environments", json={"name": "dev-env"}).json()
    assert gate(jiro, "/gate/env", other["screen_port"]).status_code == 200
    assert_refused(gate(taro, "/gate/env", other["screen_port"]), 403, NOT_OWNER)
    assert gate(taro, "/gate/env", other["screen_port"]).headers.get(UPSTREAM) is None


def test_環境の無いポートは通さない(platform, taro, env):
    response = gate(taro, "/gate/env", 21009)
    assert response.status_code == 403
    assert UPSTREAM not in response.headers


def test_環境の画面は環境が稼働中でなければ503(platform, taro, env):
    assert taro.post(f"/api/environments/{env['id']}/stop").status_code == 200
    assert_refused(gate(taro, "/gate/env", env["screen_port"]), 503, "環境は現在動いていません")
    platform.spawner.deferred = True
    assert taro.post(f"/api/environments/{env['id']}/resume").status_code == 200
    assert_refused(gate(taro, "/gate/env", env["screen_port"]), 503, "環境は現在動いていません")
    platform.spawner.run_all()
    assert gate(taro, "/gate/env", env["screen_port"]).status_code == 200


def test_Originがその環境の画面のURLなら通す(platform, taro, env):
    origin = f"http://applab.test:{env['screen_port']}"
    assert gate(taro, "/gate/env", env["screen_port"], Origin=origin).status_code == 200
    assert gate(taro, "/gate/env", env["screen_port"]).status_code == 200


def test_Originがその環境の画面のURLと違えば403(platform, taro, env, app):
    second = taro.post("/api/environments", json={"name": "second-env"}).json()
    for origin in (
        f"http://applab.test:{app['public_port']}",
        f"http://applab.test:{second['screen_port']}",
        BASE_URL,
        f"https://applab.test:{env['screen_port']}",
        f"http://evil.test:{env['screen_port']}",
    ):
        response = gate(taro, "/gate/env", env["screen_port"], Origin=origin)
        assert response.status_code == 403, origin
        assert UPSTREAM not in response.headers


# ---- 環境の画面に入るページ ----


def test_入るページはclaudecodeuiのトークンをブラウザーの保存領域に入れて先頭へ移る(platform, taro, env):
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "localStorage.setItem" in response.text
    assert json.dumps(platform.ui.ui_token) in response.text
    assert re.search(r"location\.(replace|assign)\(\s*['\"]/['\"]\s*\)|location(\.href)?\s*=\s*['\"]/['\"]", response.text)


def location_of(text):
    """入るためのページの移り先（location.replace に渡した JSON の文字列）を取り出す。"""
    match = re.search(r"location\.replace\((\"(?:[^\"\\\\]|\\\\.)*\")\)", text)
    assert match, text
    return json.loads(match.group(1))


def test_入るページの移り先は1回目は最初の会話の画面で2回目からは先頭(platform, taro, env):
    platform.set_row(env["id"], first_conversation_id="f9cf775a-9427-4275-99e4-2bcb073ebe72")
    first = gate(taro, "/gate/env-enter", env["screen_port"])
    assert first.status_code == 200
    assert location_of(first.text) == "/session/f9cf775a-9427-4275-99e4-2bcb073ebe72"
    second = gate(taro, "/gate/env-enter", env["screen_port"])
    assert location_of(second.text) == "/"
    assert platform.row(env["id"])["first_conversation_opened"] is True


def test_最初の会話の識別子の無い環境の入るページの移り先は先頭(platform, taro, env):
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert location_of(response.text) == "/"
    assert platform.row(env["id"])["first_conversation_opened"] is False


def test_claudecodeuiにログインできなければ502で最初の会話を開いたと記録しない(platform, taro, env):
    platform.set_row(env["id"], first_conversation_id="conv-1")
    platform.ui.errors["login"] = ClaudecodeuiError("claudecodeui に接続できません")
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert response.status_code == 502
    assert platform.row(env["id"])["first_conversation_opened"] is False
    platform.ui.errors.pop("login")
    assert location_of(gate(taro, "/gate/env-enter", env["screen_port"]).text) == "/session/conv-1"


def test_入るページは記録してあるパスワードでその環境のclaudecodeuiにログインする(platform, taro, env):
    gate(taro, "/gate/env-enter", env["screen_port"])
    assert platform.ui.calls[-1] == ("login", "taro", platform.row(env["id"])["ui_password"])
    assert platform.ui.urls[-1] == f"http://{platform.container(env['id'])}:3001"


def test_入るページは入ったことを示すクッキーを有効時間1時間で付ける(platform, taro, env):
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    attributes = [part.strip().lower() for part in response.headers["set-cookie"].split(";")]
    assert attributes[0] == f"applab_entered_{env['screen_port']}=1"
    assert "max-age=3600" in attributes
    assert "path=/" in attributes


def test_入るページはブラウザーに保存させない(platform, taro, env):
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert "no-store" in response.headers["cache-control"]


def test_claudecodeuiにログインできなければ502(platform, taro, env):
    platform.ui.errors["login"] = ClaudecodeuiError("claudecodeui に接続できません")
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert response.status_code == 502
    assert response.text == "環境の画面を開けませんでした"
    assert "set-cookie" not in response.headers
    assert platform.ui.ui_token not in response.text


def test_claudecodeuiのパスワードが変わっていてログインできなければ502(platform, taro, env):
    platform.ui.users["taro"] = "changed-by-someone"
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert response.status_code == 502
    assert response.text == "環境の画面を開けませんでした"


def test_持ち主でなければ入るページは403でトークンを渡さない(platform, taro, jiro, env):
    logins = platform.ui.names().count("login")
    for client in (jiro, platform.admin()):
        response = gate(client, "/gate/env-enter", env["screen_port"])
        assert response.status_code == 403
        assert response.text == NOT_OWNER
        assert platform.ui.ui_token not in response.text
        assert "set-cookie" not in response.headers
    assert platform.ui.names().count("login") == logins


def test_ログインしていなければ入るページはトークンを渡さない(platform, env):
    logins = platform.ui.names().count("login")
    response = gate(platform.client(), "/gate/env-enter", env["screen_port"])
    assert response.status_code != 200
    assert platform.ui.ui_token not in response.text
    assert "set-cookie" not in response.headers
    assert platform.ui.names().count("login") == logins


def test_環境が稼働中でなければ入るページは503(platform, taro, env):
    taro.post(f"/api/environments/{env['id']}/stop")
    response = gate(taro, "/gate/env-enter", env["screen_port"])
    assert response.status_code == 503
    assert response.text == "環境は現在動いていません"
    assert platform.ui.ui_token not in response.text
