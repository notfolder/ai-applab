"""関門の判定の単体テスト。公開アプリと環境の画面への通信を通してよいかの判定。"""

import json
import time
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from conftest import NOT_OWNER, ClaudecodeuiError

from applab.errors import DomainError

UPSTREAM = "X-Applab-Upstream"
IDENTITY = "X-Platform-Identity"


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


@pytest.fixture
def guest(platform):
    return platform.add_user("jiro")


@pytest.fixture
def env(platform, owner):
    return platform.create_environment(owner)


@pytest.fixture
def app(platform, env):
    return platform.services.published_apps.register(env, "web-app", 3000)


def cookie_of(platform, user_id, **options):
    return platform.services.session_manager.issue(user_id, **options)


def assert_login_redirect(platform, decision, original_url):
    assert decision.status == 302
    assert decision.allowed is False
    location = urlparse(decision.headers["Location"])
    assert f"{location.scheme}://{location.netloc}" == platform.settings.base_url
    assert parse_qs(location.query)["next"] == [original_url]
    assert UPSTREAM not in decision.headers
    assert IDENTITY not in decision.headers


# ---- 公開アプリ ----


def test_開ける人に入っていれば通し送り先と署名付きの証明書を返す(platform, owner, env, app):
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, owner))
    assert decision.status == 200
    assert decision.allowed is True
    assert decision.headers[UPSTREAM] == f"{platform.container(env)}:3000"
    token = decision.headers[IDENTITY]
    key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(platform.services.signer.jwks()["keys"][0]))
    payload = jwt.decode(token, key, algorithms=["RS256"], issuer="applab")
    assert (payload["sub"], payload["name"], payload["app"]) == ("taro", "taro さん", "web-app")
    assert payload["exp"] - payload["iat"] == 5 * 60
    assert abs(payload["iat"] - time.time()) < 60


def test_証明書には開いた人の名前が入る(platform, owner, guest, app):
    platform.services.published_apps.add_viewer(app["id"], "jiro")
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest))
    payload = jwt.decode(decision.headers[IDENTITY], options={"verify_signature": False})
    assert (payload["sub"], payload["name"]) == ("jiro", "jiro さん")


@pytest.mark.parametrize("cookie", [None, "", "broken-cookie"])
def test_ログインしていなければログイン画面へ案内し戻り先に元のURLを付ける(platform, app, cookie):
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie, "/reports?id=1")
    assert_login_redirect(platform, decision, "http://applab.test:20000/reports?id=1")


def test_有効時間が過ぎたクッキーはログイン画面へ案内する(platform, owner, app):
    expired = cookie_of(platform, owner, now=time.time() - 13 * 60 * 60)
    decision = platform.services.gate.decide_app_access(app["public_port"], expired)
    assert_login_redirect(platform, decision, "http://applab.test:20000/")


def test_無効化された利用者はログイン画面へ案内する(platform, owner, guest, app):
    platform.services.published_apps.add_viewer(app["id"], "jiro")
    cookie = cookie_of(platform, guest)
    assert platform.services.gate.decide_app_access(app["public_port"], cookie).status == 200
    platform.services.users.disable(owner, guest)
    assert platform.services.gate.decide_app_access(app["public_port"], cookie).status == 302


def test_公開アプリの登録が無いポートは404(platform, owner, app):
    decision = platform.services.gate.decide_app_access(20005, cookie_of(platform, owner))
    assert (decision.status, decision.message) == (404, "このアプリは公開されていません")
    assert decision.headers == {}


def test_取り下げた公開アプリのポートは404(platform, owner, app):
    platform.services.published_apps.unpublish(app["id"])
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, owner))
    assert (decision.status, decision.message) == (404, "このアプリは公開されていません")


def test_開ける人に入っていなければ403(platform, guest, app):
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest))
    assert (decision.status, decision.message) == (403, "このアプリを開く権限がありません")
    assert decision.headers == {}


def test_管理者でも開ける人に入っていなければ403(platform, app):
    admin = platform.add_user("boss", admin=True)
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, admin))
    assert (decision.status, decision.message) == (403, "このアプリを開く権限がありません")


def test_開ける人に足せば通り外せば通らない(platform, guest, app):
    gate = platform.services.gate
    cookie = cookie_of(platform, guest)
    platform.services.published_apps.add_viewer(app["id"], "jiro")
    assert gate.decide_app_access(app["public_port"], cookie).status == 200
    platform.services.published_apps.remove_viewer(app["id"], "jiro")
    assert gate.decide_app_access(app["public_port"], cookie).status == 403


def test_開ける人の範囲が登録者全員ならログインしていれば通る(platform, guest, app):
    platform.services.published_apps.set_visibility(app["id"], "all")
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest))
    assert decision.status == 200
    assert platform.services.gate.decide_app_access(app["public_port"], None).status == 302
    platform.services.published_apps.set_visibility(app["id"], "specified")
    assert platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest)).status == 403


@pytest.mark.parametrize("state", ["stopped", "creating", "error"])
def test_環境が稼働中でなければ503(platform, owner, env, app, state):
    platform.set_row(env, state=state)
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, owner))
    assert (decision.status, decision.message) == (503, "アプリは現在動いていません")
    assert decision.headers == {}


def test_判定の順は_ログイン_登録_権限_稼働(platform, guest, env, app):
    platform.set_row(env, state="stopped")
    gate = platform.services.gate
    assert gate.decide_app_access(app["public_port"], cookie_of(platform, guest)).status == 403
    assert gate.decide_app_access(20005, None).status == 302


# ---- 環境の画面 ----


def test_持ち主なら通し送り先を環境のポート3001にして証明書は付けない(platform, owner, env):
    port = platform.row(env)["screen_port"]
    decision = platform.services.gate.decide_environment_access(port, cookie_of(platform, owner))
    assert decision.status == 200
    assert decision.headers == {UPSTREAM: f"{platform.container(env)}:3001"}


def test_環境の画面もログインしていなければログイン画面へ案内する(platform, env):
    port = platform.row(env)["screen_port"]
    decision = platform.services.gate.decide_environment_access(port, None, None, "/session/1")
    assert_login_redirect(platform, decision, f"http://applab.test:{port}/session/1")


def test_持ち主でなければ403(platform, guest, env):
    port = platform.row(env)["screen_port"]
    admin = platform.add_user("boss", admin=True)
    for user_id in (guest, admin):
        decision = platform.services.gate.decide_environment_access(port, cookie_of(platform, user_id))
        assert (decision.status, decision.message) == (403, NOT_OWNER)
        assert decision.headers == {}


def test_環境の無いポートは403(platform, owner, env):
    decision = platform.services.gate.decide_environment_access(21009, cookie_of(platform, owner))
    assert (decision.status, decision.message) == (403, NOT_OWNER)


@pytest.mark.parametrize("state", ["stopped", "creating", "error"])
def test_環境の画面は環境が稼働中でなければ503(platform, owner, env, state):
    platform.set_row(env, state=state)
    port = platform.row(env)["screen_port"]
    decision = platform.services.gate.decide_environment_access(port, cookie_of(platform, owner))
    assert (decision.status, decision.message) == (503, "環境は現在動いていません")
    assert decision.headers == {}


def test_Originがその環境の画面のURLなら通す(platform, owner, env):
    port = platform.row(env)["screen_port"]
    cookie = cookie_of(platform, owner)
    gate = platform.services.gate
    assert gate.decide_environment_access(port, cookie, f"http://applab.test:{port}").status == 200
    assert gate.decide_environment_access(port, cookie, None).status == 200


def test_Originがその環境の画面のURLと違えば403(platform, owner, env):
    port = platform.row(env)["screen_port"]
    second = platform.row(platform.create_environment(owner, "second-env"))["screen_port"]
    app = platform.services.published_apps.register(env, "web-app", 3000)
    cookie = cookie_of(platform, owner)
    for origin in (
        f"http://applab.test:{app['public_port']}",
        f"http://applab.test:{second}",
        "http://applab.test:8080",
        f"https://applab.test:{port}",
        f"http://evil.test:{port}",
        "null",
    ):
        decision = platform.services.gate.decide_environment_access(port, cookie, origin)
        assert decision.status == 403, origin
        assert decision.headers == {}


# ---- 環境の画面に入るページ ----


def test_記録してあるパスワードでclaudecodeuiにログインし画面のトークンを受け取る(platform, owner, env):
    row = platform.row(env)
    token, cookie_name, destination = platform.services.gate.prepare_enter_page(
        row["screen_port"], cookie_of(platform, owner)
    )
    assert token == platform.ui.ui_token
    assert destination == "/"
    assert str(row["screen_port"]) in cookie_name
    assert platform.ui.calls[-1] == ("login", "taro", row["ui_password"])
    assert platform.ui.urls[-1] == f"http://{platform.container(env)}:3001"


def test_入ったことを示すクッキーの名前は環境ごとに違う(platform, owner, env):
    second = platform.create_environment(owner, "second-env")
    gate = platform.services.gate
    cookie = cookie_of(platform, owner)
    first_name = gate.prepare_enter_page(platform.row(env)["screen_port"], cookie)[1]
    second_name = gate.prepare_enter_page(platform.row(second)["screen_port"], cookie)[1]
    assert first_name != second_name


def test_claudecodeuiにログインできなければ502(platform, owner, env):
    platform.ui.errors["login"] = ClaudecodeuiError("claudecodeui がエラーを返しました（401）")
    with pytest.raises(DomainError) as caught:
        platform.services.gate.prepare_enter_page(platform.row(env)["screen_port"], cookie_of(platform, owner))
    assert (caught.value.status, caught.value.message) == (502, "環境の画面を開けませんでした")


def test_入るページも判定を通らなければその状態で断りclaudecodeuiには触らない(platform, owner, guest, env):
    port = platform.row(env)["screen_port"]
    gate = platform.services.gate
    logins = platform.ui.names().count("login")
    with pytest.raises(DomainError) as not_owner:
        gate.prepare_enter_page(port, cookie_of(platform, guest))
    assert (not_owner.value.status, not_owner.value.message) == (403, NOT_OWNER)
    with pytest.raises(DomainError):
        gate.prepare_enter_page(port, None)
    platform.set_row(env, state="stopped")
    with pytest.raises(DomainError) as stopped:
        gate.prepare_enter_page(port, cookie_of(platform, owner))
    assert (stopped.value.status, stopped.value.message) == (503, "環境は現在動いていません")
    assert platform.ui.names().count("login") == logins


def add_production(platform, environment_id, state="running"):
    from applab.database import session_scope
    from applab.models import ProductionEnvironment

    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(environment_id=environment_id, state=state, memory_gb=2, cpus=1, subnet_index=0)
        db.add(production)
        db.flush()
        return production.id


def set_production_state(platform, production_id, state):
    from applab.database import session_scope
    from applab.models import ProductionEnvironment

    with session_scope(platform.services.sessions) as db:
        db.get(ProductionEnvironment, production_id).state = state


@pytest.mark.parametrize(
    "state,allowed",
    [
        ("running", True),
        ("releasing", True),
        ("rolling_back", True),
        ("changing", True),
        ("startup_failed", True),
        ("stopped", False),
        ("creating", False),
        ("error", False),
    ],
)
def test_本番環境の公開アプリは本番環境のコンテナへ送り状態で判定する(platform, owner, env, state, allowed):
    production_id = add_production(platform, env)
    app = platform.services.published_apps.register(env, "web-app", 3000, production_id=production_id)
    set_production_state(platform, production_id, state)
    platform.set_row(env, state="stopped")
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, owner))
    if allowed:
        assert decision.status == 200
        assert decision.headers[UPSTREAM] == f"applab-prod-{production_id}:3000"
        assert IDENTITY in decision.headers
    else:
        assert (decision.status, decision.message) == (503, "アプリは現在動いていません")


def test_本番環境の公開アプリの開ける人の判定は既存のとおり(platform, owner, guest, env):
    production_id = add_production(platform, env)
    app = platform.services.published_apps.register(env, "web-app", 3000, production_id=production_id)
    decision = platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest))
    assert (decision.status, decision.message) == (403, "このアプリを開く権限がありません")
    platform.services.published_apps.add_viewer(app["id"], "jiro")
    assert platform.services.gate.decide_app_access(app["public_port"], cookie_of(platform, guest)).status == 200


def test_最初の会話の識別子があり開いていなければ会話の画面の場所を返して開いたと記録する(platform, owner, env):
    platform.set_row(env, first_conversation_id="f9cf775a-9427-4275-99e4-2bcb073ebe72")
    port = platform.row(env)["screen_port"]
    gate = platform.services.gate
    destination = gate.prepare_enter_page(port, cookie_of(platform, owner))[2]
    assert destination == "/session/f9cf775a-9427-4275-99e4-2bcb073ebe72"
    assert platform.row(env)["first_conversation_opened"] is True
    # 2 回目は先頭へ移り、記録はそのまま
    assert gate.prepare_enter_page(port, cookie_of(platform, owner))[2] == "/"
    assert gate.prepare_enter_page(port, cookie_of(platform, owner))[2] == "/"
    assert platform.row(env)["first_conversation_opened"] is True
    assert platform.row(env)["first_conversation_id"] == "f9cf775a-9427-4275-99e4-2bcb073ebe72"


def test_最初の会話の識別子が無ければ先頭へ移り記録しない(platform, owner, env):
    port = platform.row(env)["screen_port"]
    assert platform.services.gate.prepare_enter_page(port, cookie_of(platform, owner))[2] == "/"
    assert platform.row(env)["first_conversation_opened"] is False


def test_会話の画面の場所は識別子を符号化する(platform, owner, env):
    platform.set_row(env, first_conversation_id="a/b?c")
    port = platform.row(env)["screen_port"]
    assert platform.services.gate.prepare_enter_page(port, cookie_of(platform, owner))[2] == "/session/a%2Fb%3Fc"


def test_claudecodeuiにログインできなければ最初の会話を開いたと記録しない(platform, owner, env):
    platform.set_row(env, first_conversation_id="conv-1")
    platform.ui.errors["login"] = ClaudecodeuiError("claudecodeui がエラーを返しました（401）")
    with pytest.raises(DomainError) as caught:
        platform.services.gate.prepare_enter_page(platform.row(env)["screen_port"], cookie_of(platform, owner))
    assert caught.value.status == 502
    assert platform.row(env)["first_conversation_opened"] is False


def test_記録の更新文が失敗したら502(platform, owner, env, monkeypatch):
    import applab.services.gate as gate_module

    platform.set_row(env, first_conversation_id="conv-1")

    def broken(*_args, **_kwargs):
        raise RuntimeError("更新できません")

    monkeypatch.setattr(gate_module, "update", broken)
    with pytest.raises(DomainError) as caught:
        platform.services.gate.prepare_enter_page(platform.row(env)["screen_port"], cookie_of(platform, owner))
    assert (caught.value.status, caught.value.message) == (502, "環境の画面を開けませんでした")
    assert platform.row(env)["first_conversation_opened"] is False


def test_同じ環境に続けて入っても会話の画面の場所を返すのは1回だけ(platform, owner, env):
    platform.set_row(env, first_conversation_id="conv-1")
    port = platform.row(env)["screen_port"]
    gate = platform.services.gate
    destinations = [gate.prepare_enter_page(port, cookie_of(platform, owner))[2] for _ in range(5)]
    assert destinations.count("/session/conv-1") == 1
    assert destinations[0] == "/session/conv-1"
