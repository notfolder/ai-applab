"""環境の中の ``nas-mount`` コマンドの単体テスト。引数、出力、終了コード。基盤への通信は差し替える。"""

import io
import json
import urllib.error
import urllib.request

import nas_mount
import pytest

NOTICE = "環境を作り直します。会話が中断します"
ACCEPTED = "依頼を受け付けました"
UNREACHABLE = "基盤に接続できません"


class Platform:
    """``call_platform`` の代役。呼ばれた内容を記録して、決めておいた応答を返すか失敗する。"""

    def __init__(self, result=None, error=None):
        self.calls = []
        self.result = result
        self.error = error

    def __call__(self, method, payload=None, query=None):
        self.calls.append((method, payload, query))
        if self.error is not None:
            raise RuntimeError(self.error)
        return self.result


def run(monkeypatch, argv, result=None, error=None):
    platform = Platform(result, error)
    monkeypatch.setattr(nas_mount, "call_platform", platform)
    out, err = io.StringIO(), io.StringIO()
    code = nas_mount.main(argv, out=out, err=err)
    return code, out.getvalue(), err.getvalue(), platform.calls


# ---- add ----


def test_addはまず作り直しを知らせ_受け付けられたら1行出して終了コード0(monkeypatch):
    code, out, err, calls = run(monkeypatch, ["add", "team/data", "/mnt/nas/data"], {"accepted": True})
    assert code == 0
    assert out.splitlines() == [NOTICE, ACCEPTED]
    assert err == ""
    assert calls == [("POST", {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": False}, None)]


@pytest.mark.parametrize(
    "argv",
    [
        ["add", "team/data", "/mnt/nas/data", "--read-only"],
        ["add", "--read-only", "team/data", "/mnt/nas/data"],
        ["add", "team/data", "--read-only", "/mnt/nas/data"],
    ],
)
def test_addに読み取りだけの指定を付けられる(monkeypatch, argv):
    code, out, _err, calls = run(monkeypatch, argv, {"accepted": True})
    assert code == 0
    assert out.splitlines() == [NOTICE, ACCEPTED]
    assert calls == [("POST", {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True}, None)]


def test_addをAPIが断ったら文言を標準エラー出力に出して終了コード1(monkeypatch):
    code, out, err, _calls = run(
        monkeypatch, ["add", "../secret", "/mnt/nas/data"], error="アプリ用フォルダの外は指定できません"
    )
    assert code == 1
    assert err.splitlines() == ["アプリ用フォルダの外は指定できません"]
    assert ACCEPTED not in out
    assert out.splitlines() == [NOTICE]


# ---- remove ----


def test_removeはまず作り直しを知らせ_受け付けられたら1行出して終了コード0(monkeypatch):
    code, out, err, calls = run(monkeypatch, ["remove", "/mnt/nas/data"], {"accepted": True})
    assert code == 0
    assert out.splitlines() == [NOTICE, ACCEPTED]
    assert err == ""
    assert calls == [("DELETE", None, {"target_path": "/mnt/nas/data"})]


def test_removeをAPIが断ったら文言を標準エラー出力に出して終了コード1(monkeypatch):
    code, out, err, _calls = run(monkeypatch, ["remove", "/mnt/nas/none"], error="そのマウントはありません")
    assert code == 1
    assert err.splitlines() == ["そのマウントはありません"]
    assert ACCEPTED not in out


# ---- list ----


def test_listは1行に1件をタブで区切って出す(monkeypatch):
    mounts = [
        {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True},
        {"nas_path": "team/out", "target_path": "/mnt/nas/out", "read_only": False},
    ]
    code, out, err, calls = run(monkeypatch, ["list"], mounts)
    assert code == 0
    assert out.splitlines() == ["team/data\t/mnt/nas/data\t読み取りだけ", "team/out\t/mnt/nas/out\t読み書き"]
    assert err == ""
    assert calls == [("GET", None, None)]


def test_listは0件ならマウントはありませんと出す(monkeypatch):
    code, out, err, _calls = run(monkeypatch, ["list"], [])
    assert code == 0
    assert out.splitlines() == ["マウントはありません"]
    assert err == ""


def test_listは作り直しの知らせを出さない(monkeypatch):
    _code, out, _err, _calls = run(monkeypatch, ["list"], [])
    assert NOTICE not in out


def test_listをAPIが断ったら文言を標準エラー出力に出して終了コード1(monkeypatch):
    code, out, err, _calls = run(monkeypatch, ["list"], error="環境の合言葉が違います")
    assert code == 1
    assert out == ""
    assert err.splitlines() == ["環境の合言葉が違います"]


@pytest.mark.parametrize("argv", [["list"], ["add", "team", "/mnt/nas/team"], ["remove", "/mnt/nas/team"]])
def test_基盤に届かなければ基盤に接続できませんを標準エラー出力に出して終了コード1(monkeypatch, argv):
    code, out, err, _calls = run(monkeypatch, argv, error=UNREACHABLE)
    assert code == 1
    assert err.splitlines() == [UNREACHABLE]
    assert ACCEPTED not in out


# ---- 引数の数 ----


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["add"],
        ["add", "team"],
        ["add", "team", "/mnt/nas/team", "extra"],
        ["remove"],
        ["remove", "/mnt/nas/a", "/mnt/nas/b"],
        ["list", "extra"],
        ["mount", "team", "/mnt/nas/team"],
        ["--read-only"],
    ],
)
def test_引数の数が合わなければ使い方を表示し基盤を呼ばない(monkeypatch, argv):
    code, out, err, calls = run(monkeypatch, argv, {"accepted": True})
    shown = out + err
    assert "nas-mount add <NAS 側のフォルダ> <マウント先> [--read-only]" in shown
    assert "nas-mount remove <マウント先>" in shown
    assert "nas-mount list" in shown
    assert calls == []
    assert code != 0
    assert NOTICE not in shown
    assert ACCEPTED not in shown


# ---- 基盤への通信 ----


class Response:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_arguments):
        return False


@pytest.fixture
def urlopen(monkeypatch):
    """``urllib.request.urlopen`` の代役。受けた通信を記録する。"""
    monkeypatch.setenv("APPLAB_INTERNAL_URL", "http://applab:8000")
    monkeypatch.setenv("APPLAB_ENV_TOKEN", "env-token-secret-0001")
    state = {"requests": [], "result": b"[]"}

    def fake(request, timeout=None):
        state["requests"].append(request)
        if isinstance(state["result"], Exception):
            raise state["result"]
        return Response(state["result"])

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    return state


def http_error(status, body):
    return urllib.error.HTTPError("http://applab:8000/internal/nas-mounts", status, "error", {}, io.BytesIO(body))


def test_一覧の依頼は基盤の内部のURLへ合言葉をヘッダーに付けて送る(urlopen):
    urlopen["result"] = json.dumps([{"nas_path": "a", "target_path": "/mnt/nas/a", "read_only": False}]).encode()
    assert nas_mount.call_platform("GET") == [{"nas_path": "a", "target_path": "/mnt/nas/a", "read_only": False}]
    request = urlopen["requests"][0]
    assert request.full_url == "http://applab:8000/internal/nas-mounts"
    assert request.get_method() == "GET"
    assert request.get_header("X-applab-env-token") == "env-token-secret-0001"
    assert request.data is None


def test_追加の依頼はJSONで送る(urlopen):
    urlopen["result"] = b'{"accepted": true}'
    payload = {"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}
    assert nas_mount.call_platform("POST", payload) == {"accepted": True}
    request = urlopen["requests"][0]
    assert request.get_method() == "POST"
    assert json.loads(request.data) == payload
    assert request.get_header("Content-type") == "application/json"
    assert request.get_header("X-applab-env-token") == "env-token-secret-0001"


def test_解除の依頼はマウント先をURLの項目で送る(urlopen):
    urlopen["result"] = b'{"accepted": true}'
    nas_mount.call_platform("DELETE", query={"target_path": "/mnt/nas/team a"})
    request = urlopen["requests"][0]
    assert request.get_method() == "DELETE"
    assert request.full_url == "http://applab:8000/internal/nas-mounts?target_path=%2Fmnt%2Fnas%2Fteam+a"


def test_内部のURLの末尾の斜線は重ねない(urlopen, monkeypatch):
    monkeypatch.setenv("APPLAB_INTERNAL_URL", "http://applab:8000/")
    nas_mount.call_platform("GET")
    assert urlopen["requests"][0].full_url == "http://applab:8000/internal/nas-mounts"


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (400, "マウントは 5 件までです"),
        (401, "環境の合言葉が違います"),
        (409, "ほかの操作を実行中です"),
    ],
)
def test_APIがエラーを返したらその文言を伝える(urlopen, status, message):
    body = json.dumps({"code": "invalid", "message": message, "field": None}).encode("utf-8")
    urlopen["result"] = http_error(status, body)
    with pytest.raises(RuntimeError) as caught:
        nas_mount.call_platform("POST", {"nas_path": "a", "target_path": "/mnt/nas/a", "read_only": False})
    assert str(caught.value) == message


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.URLError("Name or service not known"),
        ConnectionRefusedError("接続を断られました"),
        TimeoutError("時間切れ"),
    ],
)
def test_基盤に届かなければ基盤に接続できませんと伝える(urlopen, error):
    urlopen["result"] = error
    with pytest.raises(RuntimeError) as caught:
        nas_mount.call_platform("GET")
    assert str(caught.value) == UNREACHABLE


def test_コマンドから通信まで通して_APIのエラーの文言を標準エラー出力に出す(urlopen):
    body = json.dumps({"code": "invalid", "message": "そのマウント先は使われています", "field": "target_path"}).encode()
    urlopen["result"] = http_error(400, body)
    out, err = io.StringIO(), io.StringIO()
    assert nas_mount.main(["add", "team", "/mnt/nas/team"], out=out, err=err) == 1
    assert out.getvalue().splitlines() == [NOTICE]
    assert err.getvalue().splitlines() == ["そのマウント先は使われています"]


def test_コマンドから通信まで通して_一覧を出す(urlopen):
    urlopen["result"] = json.dumps(
        [{"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}]
    ).encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    assert nas_mount.main(["list"], out=out, err=err) == 0
    assert out.getvalue() == "team\t/mnt/nas/team\t読み取りだけ\n"
    assert err.getvalue() == ""


def test_コマンドから通信まで通して_基盤に届かない(urlopen):
    urlopen["result"] = urllib.error.URLError("接続できません")
    out, err = io.StringIO(), io.StringIO()
    assert nas_mount.main(["remove", "/mnt/nas/team"], out=out, err=err) == 1
    assert err.getvalue().splitlines() == [UNREACHABLE]


def test_合言葉を出力に出さない(urlopen):
    urlopen["result"] = urllib.error.URLError("接続できません")
    out, err = io.StringIO(), io.StringIO()
    nas_mount.main(["add", "team", "/mnt/nas/team"], out=out, err=err)
    assert "env-token-secret-0001" not in out.getvalue() + err.getvalue()
