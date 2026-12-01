"""claudecodeui の連携ライブラリの単体テスト。通信は httpx の差し替えの仕組みで代える。"""

import json

import httpx
import pytest
from claudecodeui_client import ClaudecodeuiClient, ClaudecodeuiError

BASE = "http://applab-env-1:3001"


class Recorder:
    """受けた通信を記録して、決めておいた応答を返す。"""

    def __init__(self, status=200, body=None, text=None, error=None):
        self.requests = []
        self.status = status
        self.body = {} if body is None else body
        self.text = text
        self.error = error

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        if self.text is not None:
            return httpx.Response(self.status, text=self.text)
        return httpx.Response(self.status, json=self.body)

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]

    def json(self):
        return json.loads(self.last.content)


def client_with(recorder, base=BASE):
    return ClaudecodeuiClient(base, transport=httpx.MockTransport(recorder))


def test_認証の状態の取得():
    recorder = Recorder(body={"needsSetup": True, "isAuthenticated": False})
    assert client_with(recorder).get_auth_status() == {"needsSetup": True, "isAuthenticated": False}
    assert recorder.last.method == "GET"
    assert str(recorder.last.url) == BASE + "/api/auth/status"


def test_URLの末尾の斜線は重ねない():
    recorder = Recorder(body={"needsSetup": False})
    client_with(recorder, BASE + "/").get_auth_status()
    assert str(recorder.last.url) == BASE + "/api/auth/status"


def test_利用者の登録は画面のトークンを返す():
    recorder = Recorder(body={"success": True, "token": "screen-token"})
    assert client_with(recorder).register_user("taro", "ui-password") == "screen-token"
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/auth/register"
    assert recorder.json() == {"username": "taro", "password": "ui-password"}


def test_ログインは画面のトークンを返す():
    recorder = Recorder(body={"token": "screen-token"})
    assert client_with(recorder).login("taro", "ui-password") == "screen-token"
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/auth/login"
    assert recorder.json() == {"username": "taro", "password": "ui-password"}


@pytest.mark.parametrize("body", [{}, {"token": ""}, {"token": None}, {"token": 123}])
@pytest.mark.parametrize("method", ["register_user", "login"])
def test_応答に画面のトークンが無ければ失敗にする(method, body):
    with pytest.raises(ClaudecodeuiError):
        getattr(client_with(Recorder(body=body)), method)("taro", "ui-password")


def test_APIキーの作成は画面のトークンを付けて呼ぶ():
    recorder = Recorder(body={"success": True, "apiKey": {"id": 1, "keyName": "first", "apiKey": "ck_abc"}})
    assert client_with(recorder).create_api_key("screen-token", "first") == "ck_abc"
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/settings/api-keys"
    assert recorder.last.headers["authorization"] == "Bearer screen-token"
    assert recorder.json() == {"keyName": "first"}


def test_APIキーが文字列で返る形も読める():
    assert client_with(Recorder(body={"apiKey": "ck_plain"})).create_api_key("t", "first") == "ck_plain"


@pytest.mark.parametrize("body", [{}, {"apiKey": {}}, {"apiKey": ""}])
def test_応答にAPIキーが無ければ失敗にする(body):
    with pytest.raises(ClaudecodeuiError):
        client_with(Recorder(body=body)).create_api_key("t", "first")


def test_初回の案内の完了は画面のトークンを付けて呼ぶ():
    recorder = Recorder(body={"success": True})
    assert client_with(recorder).complete_onboarding("screen-token") is None
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/user/complete-onboarding"
    assert recorder.last.headers["authorization"] == "Bearer screen-token"


def test_会話の開始はAPIキーと作業フォルダと指示文と権限の扱いを送り識別子を受け取る():
    recorder = Recorder(body={"success": True, "sessionId": "session-1"})
    result = client_with(recorder).start_conversation("ck_abc", "/workspace", "要件を聞いてください")
    assert result == "session-1"
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/agent"
    assert recorder.last.headers["x-api-key"] == "ck_abc"
    assert "authorization" not in recorder.last.headers
    body = recorder.json()
    assert body["projectPath"] == "/workspace"
    assert body["message"] == "要件を聞いてください"
    assert body["permissionMode"] == "plan"
    assert body["stream"] is False


def test_会話の開始でモデルを指定するとモデルの名前を送り_指定しなければ送らない():
    recorder = Recorder(body={"success": True, "sessionId": "session-1"})
    client_with(recorder).start_conversation("ck_abc", "/workspace", "指示", model="model-x")
    assert recorder.json()["model"] == "model-x"
    client_with(recorder).start_conversation("ck_abc", "/workspace", "指示")
    assert "model" not in recorder.json()


def test_会話の開始は指定した秒数まで待つ():
    recorder = Recorder(body={"success": True, "sessionId": "session-1"})
    client_with(recorder).start_conversation("ck_abc", "/workspace", "指示", timeout=120)
    assert recorder.last.extensions["timeout"]["read"] == 120
    client_with(recorder).get_auth_status()
    assert recorder.last.extensions["timeout"]["read"] == 10


def test_会話の開始で権限の扱いを指定できる():
    recorder = Recorder(body={"success": True, "sessionId": "session-1"})
    client_with(recorder).start_conversation("ck_abc", "/workspace", "指示", permission_mode="default")
    assert recorder.json()["permissionMode"] == "default"


@pytest.mark.parametrize("body", [{"success": True}, {"success": False, "sessionId": "s"}, {"sessionId": ""}])
def test_会話の識別子が返らなければ失敗にする(body):
    with pytest.raises(ClaudecodeuiError):
        client_with(Recorder(body=body)).start_conversation("ck_abc", "/workspace", "指示")


def test_利用者の設定の取得は画面のトークンを付けて呼び設定を返す():
    recorder = Recorder(body={"success": True, "preferences": {"userLanguage": "ja", "theme": "dark"}})
    assert client_with(recorder).get_user_preferences("screen-token") == {"userLanguage": "ja", "theme": "dark"}
    assert recorder.last.method == "GET"
    assert recorder.last.url.path == "/api/user/preferences"
    assert recorder.last.headers["authorization"] == "Bearer screen-token"


def test_利用者の設定が無ければ空の辞書を返す():
    assert client_with(Recorder(body={"success": True})).get_user_preferences("t") == {}
    assert client_with(Recorder(body={"success": True, "preferences": None})).get_user_preferences("t") == {}


def test_利用者の設定が辞書でなければ失敗にする():
    with pytest.raises(ClaudecodeuiError):
        client_with(Recorder(body={"success": True, "preferences": "ja"})).get_user_preferences("t")


def test_利用者の設定の書き換えは渡した項目だけを送る():
    recorder = Recorder(body={"success": True, "preferences": {"userLanguage": "ja"}})
    assert client_with(recorder).update_user_preferences("screen-token", {"userLanguage": "ja"}) is None
    assert recorder.last.method == "PATCH"
    assert recorder.last.url.path == "/api/user/preferences"
    assert recorder.last.headers["authorization"] == "Bearer screen-token"
    assert recorder.json() == {"userLanguage": "ja"}


@pytest.mark.parametrize("body", [{}, {"success": False}, {"success": "true"}])
def test_利用者の設定の書き換えで成功が返らなければ失敗にする(body):
    with pytest.raises(ClaudecodeuiError):
        client_with(Recorder(body=body)).update_user_preferences("t", {"userLanguage": "ja"})


CALLS = [
    lambda c: c.get_auth_status(),
    lambda c: c.register_user("taro", "ui-password"),
    lambda c: c.login("taro", "ui-password"),
    lambda c: c.create_api_key("screen-token", "first"),
    lambda c: c.complete_onboarding("screen-token"),
    lambda c: c.start_conversation("ck_abc", "/workspace", "指示"),
    lambda c: c.get_user_preferences("screen-token"),
    lambda c: c.update_user_preferences("screen-token", {"userLanguage": "ja"}),
]


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("status", [400, 401, 404, 500, 503])
def test_相手がエラーを返したら失敗にする(call, status):
    with pytest.raises(ClaudecodeuiError):
        call(client_with(Recorder(status=status, body={"error": "失敗"})))


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize(
    "error", [httpx.ConnectError("接続できません"), httpx.ReadTimeout("時間切れ"), httpx.RemoteProtocolError("切断")]
)
def test_相手に届かなければ失敗にする(call, error):
    with pytest.raises(ClaudecodeuiError):
        call(client_with(Recorder(error=error)))


@pytest.mark.parametrize("call", CALLS)
def test_応答がJSONでなければ失敗にする(call):
    with pytest.raises(ClaudecodeuiError):
        call(client_with(Recorder(text="<html>起動中</html>")))


def test_失敗の文言にパスワードとトークンを入れない():
    client = client_with(Recorder(status=500, body={"error": "x"}))
    with pytest.raises(ClaudecodeuiError) as login_error:
        client.login("taro", "ui-password-secret")
    assert "ui-password-secret" not in str(login_error.value)
    with pytest.raises(ClaudecodeuiError) as key_error:
        client.create_api_key("screen-token-secret", "first")
    assert "screen-token-secret" not in str(key_error.value)
    with pytest.raises(ClaudecodeuiError) as agent_error:
        client.start_conversation("ck_secret_key", "/workspace", "指示")
    assert "ck_secret_key" not in str(agent_error.value)


# ---- プロジェクトの作成 ----


def test_プロジェクトの作成は本文とトークンを送り登録したプロジェクトを返す():
    project = {"projectId": "p-1", "path": "/workspace/appx", "displayName": "appx"}
    recorder = Recorder(body={"success": True, "project": project})
    assert client_with(recorder).create_project("screen-token", "/workspace/appx", "appx") == project
    assert recorder.last.method == "POST"
    assert recorder.last.url.path == "/api/projects/create-project"
    assert recorder.last.headers["Authorization"] == "Bearer screen-token"
    assert recorder.json() == {"path": "/workspace/appx", "customName": "appx"}


def test_同じ場所が登録済みの409はエラーにする():
    recorder = Recorder(status=409, body={"success": False, "error": "already exists"})
    with pytest.raises(ClaudecodeuiError):
        client_with(recorder).create_project("screen-token", "/workspace/appx", "appx")


@pytest.mark.parametrize(
    "body",
    [
        {"success": False, "project": {"projectId": "p-1"}},
        {"project": {"projectId": "p-1"}},
        {"success": True},
        {"success": True, "project": "p-1"},
    ],
)
def test_successが真でないか応答にプロジェクトが無ければエラーにする(body):
    with pytest.raises(ClaudecodeuiError):
        client_with(Recorder(body=body)).create_project("screen-token", "/workspace/appx", "appx")


def test_プロジェクトの作成でつながらなければエラーにする():
    recorder = Recorder(error=httpx.ConnectError("refused"))
    with pytest.raises(ClaudecodeuiError):
        client_with(recorder).create_project("screen-token", "/workspace/appx", "appx")


# ---- 会話の画面の場所 ----


def test_会話の画面の場所は_session_と識別子():
    assert ClaudecodeuiClient.conversation_page_path("f9cf775a-9427-4275-99e4-2bcb073ebe72") == (
        "/session/f9cf775a-9427-4275-99e4-2bcb073ebe72"
    )
    assert ClaudecodeuiClient.conversation_page_path("a_b.c~d") == "/session/a_b.c~d"


@pytest.mark.parametrize(
    ("session_id", "path"),
    [("a/b", "/session/a%2Fb"), ("a?b", "/session/a%3Fb"), ("a#b", "/session/a%23b"), ("a b", "/session/a%20b"), ("a%b", "/session/a%25b")],
)
def test_会話の画面の場所は記号を符号化する(session_id, path):
    assert ClaudecodeuiClient.conversation_page_path(session_id) == path


def test_会話の画面の場所は空の識別子をエラーにし_通信しない():
    recorder = Recorder()
    client = ClaudecodeuiClient(BASE, transport=httpx.MockTransport(recorder))
    with pytest.raises(ClaudecodeuiError):
        client.conversation_page_path("")
    assert recorder.requests == []
