"""環境の中の ``applab`` コマンドの単体テスト。引数、出力、終了コード。基盤への通信は差し替える。

秘密の読み取りは、一時フォルダに作った Git リポジトリで行う。
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

import pytest

# 環境の中のコマンドのフォルダ。基盤のパッケージ applab と名前が重なるので、別の名前で読み込む
TOOLS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "environment", "tools")
if TOOLS_DIR not in sys.path:
    sys.path.append(TOOLS_DIR)
TOOL_PATH = os.path.join(TOOLS_DIR, "applab.py")
_spec = importlib.util.spec_from_file_location("applab_tool", TOOL_PATH)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

ACCEPTED = "依頼を受け付けました"
UNREACHABLE = "基盤に接続できません"
SELF = {"environment": "dev-env", "username": "taro", "role": "user"}


class Platform:
    """``call_platform`` の代役。呼ばれた内容を記録して、(メソッド, パス) ごとに決めておいた応答を返す。"""

    def __init__(self, responses=None, error=None):
        self.calls = []
        self.responses = {("GET", "/internal/self"): SELF, **(responses or {})}
        self.error = error

    def __call__(self, method, path, payload=None, query=None):
        self.calls.append((method, path, payload, query))
        if self.error is not None and (method, path) != ("GET", "/internal/self"):
            raise RuntimeError(self.error)
        return self.responses.get((method, path), {})

    def requests(self):
        """自分の環境の確認を除いた、基盤への依頼。"""
        return [call for call in self.calls if call[:2] != ("GET", "/internal/self")]


@pytest.fixture
def platform(monkeypatch):
    fake = Platform()
    monkeypatch.setattr(tool, "call_platform", fake)
    return fake


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = tool.main(list(argv), out=out, err=err)
    return code, out.getvalue().splitlines(), err.getvalue().splitlines()


@pytest.fixture
def repository(tmp_path, monkeypatch):
    """``.gitignore`` に ``.env`` を書いた Git リポジトリを作り、そこで実行する。``.env`` を書く関数を返す。"""
    folder = tmp_path / "workspace"
    folder.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    (folder / ".gitignore").write_text(".env\n", encoding="utf-8")
    monkeypatch.chdir(folder)

    def write_env(text):
        (folder / ".env").write_text(text, encoding="utf-8")

    return write_env


# ---- 公開アプリ ----


APP = {
    "name": "web-app",
    "internal_port": 8000,
    "url": "http://applab.test:20000/",
    "visibility": "specified",
    "viewers": [{"username": "taro"}, {"username": "jiro"}],
}


def test_app_listは1行に1件をタブで区切って出す(platform):
    platform.responses[("GET", "/internal/apps")] = [APP, {**APP, "name": "api", "internal_port": 9000, "visibility": "all"}]
    assert run("app", "list") == (
        0,
        ["web-app\t8000\thttp://applab.test:20000/\t指定した人だけ", "api\t9000\thttp://applab.test:20000/\t登録者全員"],
        [],
    )
    assert platform.calls == [("GET", "/internal/apps", None, None)]


def test_app_listは0件なら1行で知らせる(platform):
    platform.responses[("GET", "/internal/apps")] = []
    assert run("app", "list") == (0, ["公開アプリはありません"], [])


def test_envを付けると対象の環境の名前をクエリで送る(platform):
    platform.responses[("GET", "/internal/apps")] = []
    run("app", "list", "--env", "other-env")
    assert platform.calls[-1] == ("GET", "/internal/apps", None, {"env": "other-env"})


def test_app_addは名前とポート番号を送りURLを出す(platform):
    platform.responses[("POST", "/internal/apps")] = APP
    assert run("app", "add", "web-app", "8000") == (0, ["公開アプリを登録しました\thttp://applab.test:20000/"], [])
    assert platform.calls == [("POST", "/internal/apps", {"name": "web-app", "port": 8000}, None)]


def test_app_addのポート番号が数でなくても基盤に検査を任せる(platform):
    platform.error = "ポート番号は 1024〜65535 にしてください"
    assert run("app", "add", "web-app", "abc") == (1, [], ["ポート番号は 1024〜65535 にしてください"])
    assert platform.calls[-1][2] == {"name": "web-app", "port": "abc"}


def test_app_remove(platform):
    assert run("app", "remove", "web-app", "--env", "x-env") == (0, ["公開アプリを取り下げました"], [])
    assert platform.calls == [("DELETE", "/internal/apps/web-app", None, {"env": "x-env"})]


# ---- 開ける人 ----


def test_viewer_listは1行目に範囲_2行目からユーザー名(platform):
    platform.responses[("GET", "/internal/apps")] = [APP]
    assert run("viewer", "list", "web-app") == (0, ["指定した人だけ", "taro", "jiro"], [])


def test_viewer_listで公開アプリが無ければ断る(platform):
    platform.responses[("GET", "/internal/apps")] = [APP]
    assert run("viewer", "list", "none-app") == (1, [], ["その公開アプリはありません"])


def test_viewer_addとremove(platform):
    assert run("viewer", "add", "web-app", "jiro") == (0, ["開ける人に足しました"], [])
    assert run("viewer", "remove", "web-app", "jiro") == (0, ["開ける人から外しました"], [])
    assert platform.calls == [
        ("POST", "/internal/apps/web-app/viewers", {"username": "jiro"}, None),
        ("DELETE", "/internal/apps/web-app/viewers/jiro", None, None),
    ]


@pytest.mark.parametrize(("word", "sent"), [("all", "all"), ("selected", "specified")])
def test_viewer_scopeは範囲の語を基盤の値にして送る(platform, word, sent):
    assert run("viewer", "scope", "web-app", word) == (0, ["開ける人の範囲を変えました"], [])
    assert platform.calls == [("PUT", "/internal/apps/web-app/visibility", {"visibility": sent}, None)]


# ---- SMB 共有の権限 ----


def test_share_showは1行目に接続先_2行目から権限(platform):
    platform.responses[("GET", "/internal/share")] = {
        "path": "\\\\applab.test\\taro-dev-env",
        "permissions": [{"username": "taro", "permission": "write"}, {"username": "jiro", "permission": "read"}],
    }
    assert run("share", "show") == (0, ["\\\\applab.test\\taro-dev-env", "taro\t読み書き", "jiro\t読み取りだけ"], [])


@pytest.mark.parametrize(("word", "sent"), [("read", "read"), ("readwrite", "write")])
def test_share_setは権限の語を基盤の値にして送る(platform, word, sent):
    assert run("share", "set", "jiro", word) == (0, ["共有の権限を変えました"], [])
    assert platform.calls == [("PUT", "/internal/share/jiro", {"permission": sent}, None)]


def test_share_remove(platform):
    assert run("share", "remove", "jiro") == (0, ["共有の権限を外しました"], [])
    assert platform.calls == [("DELETE", "/internal/share/jiro", None, None)]


# ---- 環境 ----


def test_env_listは名前_セット_状態_公開アプリの数_新しい版の知らせ(platform):
    platform.responses[("GET", "/internal/environments")] = [
        {"name": "dev-env", "set_names": [], "state": "running", "app_count": 1, "has_set_update": False},
        {"name": "set-env", "set_names": ["isdd", "guide"], "state": "stopped", "app_count": 0, "has_set_update": True},
        {"name": "new-env", "set_names": [], "state": "creating", "app_count": 0},
        {"name": "bad-env", "state": "error", "app_count": 0},
    ]
    assert run("env", "list") == (
        0,
        [
            "dev-env\t-\t稼働中\t1\t本番環境なし",
            "set-env\tisdd, guide\t停止中\t0\t本番環境なし\tセットに新しい版があります",
            "new-env\t-\t作成中\t0\t本番環境なし",
            "bad-env\t-\tエラー\t0\t本番環境なし",
        ],
        [],
    )


def test_env_showは1行に1項目(platform):
    platform.responses[("GET", "/internal/environment")] = {
        "state": "running",
        "set_names": ["isdd", "guide"],
        "screen_url": "http://applab.test:21000/",
        "apps": [APP],
        "share": {"path": "\\\\applab.test\\taro-dev-env"},
        "nas_mounts": [{"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True}],
        "warnings": ["NAS に接続できませんでした"],
    }
    assert run("env", "show", "--env", "dev-env") == (
        0,
        [
            "状態\t稼働中",
            "セット\tisdd, guide",
            "環境の画面\thttp://applab.test:21000/",
            "公開アプリ\tweb-app\thttp://applab.test:20000/",
            "SMB 共有\t\\\\applab.test\\taro-dev-env",
            "NAS のマウント\tteam/data\t/mnt/nas/data\t読み取りだけ",
            "本番環境\t本番環境なし",
            "警告\tNAS に接続できませんでした",
        ],
        [],
    )


def test_env_createは名前とセットの名前の配列を送る(platform):
    assert run("env", "create", "new-env", "--set", "isdd") == (0, [ACCEPTED], [])
    assert run("env", "create", "multi-env", "--set", "guide", "--set", "isdd", "--set", "guide") == (0, [ACCEPTED], [])
    assert run("env", "create", "plain-env") == (0, [ACCEPTED], [])
    assert platform.calls == [
        ("POST", "/internal/environments", {"name": "new-env", "set_names": ["isdd"]}, None),
        ("POST", "/internal/environments", {"name": "multi-env", "set_names": ["guide", "isdd", "guide"]}, None),
        ("POST", "/internal/environments", {"name": "plain-env", "set_names": []}, None),
    ]


@pytest.mark.parametrize(
    "argv",
    [["env", "create", "new-env", "--set"], ["env", "create", "new-env", "--set", "--set", "isdd"]],
)
def test_env_createの値の無いsetは使い方(platform, argv):
    code, out, err = run(*argv)
    assert (code, out) == (1, [])
    assert "\n".join(err) == tool.USAGE.rstrip("\n")
    assert platform.calls == []


def test_env_createで基盤が断ったら文言を標準エラー出力に出して終了コード1(monkeypatch):
    message = "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）"
    monkeypatch.setattr(tool, "call_platform", Platform(error=message))
    assert run("env", "create", "new-env", "--set", "isdd", "--set", "ai-dlc") == (1, [], [message])
    monkeypatch.setattr(tool, "call_platform", Platform(error="そのセットはありません: foo"))
    assert run("env", "create", "new-env", "--set", "foo") == (1, [], ["そのセットはありません: foo"])


@pytest.mark.parametrize("argv", [["env", "stop"], ["env", "stop", "--env", "dev-env"]])
def test_自分の環境の停止は先に会話の中断を知らせる(platform, argv):
    assert run(*argv) == (0, ["環境を停止します。会話が中断します", ACCEPTED], [])
    assert platform.requests()[-1][:2] == ("POST", "/internal/environment/stop")


def test_ほかの環境の停止は中断を知らせない(platform):
    assert run("env", "stop", "--env", "other-env") == (0, [ACCEPTED], [])
    assert platform.requests() == [("POST", "/internal/environment/stop", None, {"env": "other-env"})]


def test_env_resumeは環境の指定が要る(platform):
    assert run("env", "resume", "--env", "other-env") == (0, [ACCEPTED], [])
    assert platform.calls == [("POST", "/internal/environment/resume", None, {"env": "other-env"})]
    code, out, err = run("env", "resume")
    assert (code, out) == (1, [])
    assert err[0] == "使い方:"


@pytest.mark.parametrize(
    ("status", "notices"),
    [
        ("unsaved", ["Git に保管していない変更があります。削除すると戻せません"]),
        ("unknown", ["Git に保管していない変更があるかを確認できません"]),
        ("clean", []),
    ],
)
def test_yesの無い削除は知らせを出して何もせず終了コード1(platform, status, notices):
    platform.responses[("GET", "/internal/environment/unsaved-changes")] = {"status": status}
    assert run("env", "delete", "--env", "other-env") == (
        1,
        [],
        notices + ["削除すると戻せません。削除するときは --yes を付けて実行し直してください"],
    )
    assert [call[0] for call in platform.calls] == ["GET"]


def test_yesを付けた自分の環境の削除は先に会話の中断を知らせる(platform):
    assert run("env", "delete", "--yes") == (0, ["環境を削除します。会話が中断します", ACCEPTED], [])
    assert platform.requests() == [("DELETE", "/internal/environment", None, None)]


def test_yesを付けたほかの環境の削除(platform):
    assert run("env", "delete", "--env", "other-env", "--yes") == (0, [ACCEPTED], [])
    assert platform.requests() == [("DELETE", "/internal/environment", None, {"env": "other-env"})]


# ---- NAS のマウント ----


def test_nas_list(platform):
    platform.responses[("GET", "/internal/nas-mounts")] = [
        {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True},
        {"nas_path": "team/out", "target_path": "/mnt/nas/out", "read_only": False},
    ]
    assert run("nas", "list") == (0, ["team/data\t/mnt/nas/data\t読み取りだけ", "team/out\t/mnt/nas/out\t読み書き"], [])
    platform.responses[("GET", "/internal/nas-mounts")] = []
    assert run("nas", "list") == (0, ["マウントはありません"], [])


def test_自分の環境へのnas_addは先に作り直しを知らせる(platform):
    assert run("nas", "add", "team/data", "/mnt/nas/data", "--read-only") == (
        0,
        ["環境を作り直します。会話が中断します", ACCEPTED],
        [],
    )
    assert platform.requests() == [
        ("POST", "/internal/nas-mounts", {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True}, None)
    ]


def test_ほかの環境へのnas_addとremoveは作り直しを知らせない(platform):
    assert run("nas", "add", "team/data", "/mnt/nas/data", "--env", "other-env") == (0, [ACCEPTED], [])
    assert run("nas", "remove", "/mnt/nas/data", "--env", "other-env") == (0, [ACCEPTED], [])
    assert platform.requests() == [
        (
            "POST",
            "/internal/nas-mounts",
            {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": False},
            {"env": "other-env"},
        ),
        ("DELETE", "/internal/nas-mounts", None, {"env": "other-env", "target_path": "/mnt/nas/data"}),
    ]


def test_自分の環境へのnas_remove(platform):
    assert run("nas", "remove", "/mnt/nas/data") == (0, ["環境を作り直します。会話が中断します", ACCEPTED], [])
    assert platform.requests() == [("DELETE", "/internal/nas-mounts", None, {"target_path": "/mnt/nas/data"})]


def test_NASの依頼が断られたら知らせのあと理由を出して終了コード1(platform):
    platform.error = "アプリ用フォルダの外は指定できません"
    assert run("nas", "add", "../x", "/mnt/nas/x") == (
        1,
        ["環境を作り直します。会話が中断します"],
        ["アプリ用フォルダの外は指定できません"],
    )


# ---- セット ----


def test_set_listは名前と説明とグループをタブで区切る(platform):
    platform.responses[("GET", "/internal/skill-sets")] = {
        "skill_sets": [
            {"name": "isdd", "description": "isdd で作る", "group": "AI開発フロー"},
            {"name": "guide", "description": "", "group": ""},
            {"name": "old", "description": "説明"},
        ]
    }
    assert run("set", "list") == (0, ["isdd\tisdd で作る\tAI開発フロー", "guide\t\t", "old\t説明\t"], [])
    platform.responses[("GET", "/internal/skill-sets")] = {"skill_sets": []}
    assert run("set", "list") == (0, ["セットはありません"], [])


# ---- 接続設定とパスワード ----


def test_settings_showは項目名とタブと値_無い項目は未登録(platform):
    platform.responses[("GET", "/internal/connection-settings")] = {
        "ai_mode": "endpoint",
        "ai_base_url": "https://ai.test/v1",
        "ai_key_masked": "****1234",
        "ai_model": "",
        "git_kind": "gitlab",
        "git_host": "gitlab.test",
        "git_token_masked": "****abcd",
        "git_user_name": "Taro",
        "git_user_email": "",
    }
    assert run("settings", "show") == (
        0,
        [
            "AI の接続方式\t接続先を指定",
            "AI の接続先の URL\thttps://ai.test/v1",
            "AI のキー\t****1234",
            "AI のモデル名\t未登録",
            "Git の種類\tGitLab",
            "Git のホスト名\tgitlab.test",
            "Git のアクセストークン\t****abcd",
            "コミットに載せる名前\tTaro",
            "メールアドレス\t未登録",
        ],
        [],
    )
    platform.responses[("GET", "/internal/connection-settings")] = {"ai_mode": "subscription", "git_kind": "github"}
    lines = run("settings", "show")[1]
    assert lines[0] == "AI の接続方式\t月額契約にログイン"
    assert lines[4] == "Git の種類\tGitHub"
    platform.responses[("GET", "/internal/connection-settings")] = {"ai_mode": ""}
    assert run("settings", "show")[1][0] == "AI の接続方式\t未登録"


def test_settings_aiの接続先の指定はキーをenvから読んで本文で送る(platform, repository):
    repository("APPLAB_AI_KEY=sk-ai-key-secret-1234\n")
    code, out, err = run("settings", "ai", "--mode", "endpoint", "--url", "https://ai.test/v1", "--model", "m-1")
    assert (code, out, err) == (0, ["接続設定を変えました。環境を停止して再開すると反映されます"], [])
    assert platform.calls == [
        (
            "PUT",
            "/internal/connection-settings/ai",
            {"mode": "endpoint", "url": "https://ai.test/v1", "model": "m-1", "key": "sk-ai-key-secret-1234"},
            None,
        )
    ]
    assert "sk-ai-key-secret-1234" not in "\n".join(out + err)


def test_settings_aiの月額契約は秘密を読まない(platform, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run("settings", "ai", "--mode", "subscription")[0] == 0
    assert platform.calls == [("PUT", "/internal/connection-settings/ai", {"mode": "subscription"}, None)]


def test_settings_gitはトークンをenvから読んで送る(platform, repository):
    repository("APPLAB_GIT_TOKEN=glpat-secret-9876\n")
    argv = ["settings", "git", "--kind", "gitlab", "--host", "gitlab.test", "--name", "Taro", "--email", "t@example.com"]
    assert run(*argv) == (0, ["接続設定を変えました。環境を停止して再開すると反映されます"], [])
    assert platform.calls[-1][2] == {
        "kind": "gitlab",
        "host": "gitlab.test",
        "name": "Taro",
        "email": "t@example.com",
        "token": "glpat-secret-9876",
        "clear_token": False,
    }


def test_settings_gitのGitHubはhostなしで通り_本文のhostは空(platform, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    argv = ["settings", "git", "--kind", "github", "--name", "Taro", "--email", "t@example.com"]
    assert run(*argv) == (0, ["接続設定を変えました。環境を停止して再開すると反映されます"], [])
    assert platform.calls[-1][:2] == ("PUT", "/internal/connection-settings/git")
    assert platform.calls[-1][2] == {
        "kind": "github",
        "host": "",
        "name": "Taro",
        "email": "t@example.com",
        "token": "",
        "clear_token": False,
    }


def test_settings_gitのGitHubにhostを付けたら基盤に送り_基盤の文言を出す(platform, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    platform.error = "GitHub ではホスト名を指定しません"
    argv = ["settings", "git", "--kind", "github", "--host", "github.com", "--name", "Taro", "--email", "t@example.com"]
    assert run(*argv) == (1, [], ["GitHub ではホスト名を指定しません"])
    assert platform.calls[-1][2]["host"] == "github.com"


def test_settings_gitのclear_tokenで本文のclear_tokenが真(platform, repository):
    repository("OTHER=1\n")
    argv = ["settings", "git", "--kind", "gitlab", "--host", "gitlab.test", "--name", "T", "--email", "t@example.com", "--clear-token"]
    assert run(*argv)[0] == 0
    assert platform.calls[-1][2]["clear_token"] is True
    assert platform.calls[-1][2]["token"] == ""


def test_settings_gitのclear_tokenとenvのトークンは両方を基盤に送る(platform, repository):
    repository("APPLAB_GIT_TOKEN=glpat-secret-9876\n")
    platform.error = "アクセストークンを消すときは、新しいアクセストークンを入れないでください"
    argv = ["settings", "git", "--kind", "github", "--name", "T", "--email", "t@example.com", "--clear-token"]
    assert run(*argv) == (1, [], ["アクセストークンを消すときは、新しいアクセストークンを入れないでください"])
    assert (platform.calls[-1][2]["token"], platform.calls[-1][2]["clear_token"]) == ("glpat-secret-9876", True)


def test_settings_gitはenvがGitの管理から外れていなければ基盤に依頼せずに断る(platform, tmp_path, monkeypatch):
    folder = tmp_path / "workspace"
    folder.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    (folder / ".env").write_text("APPLAB_GIT_TOKEN=t\n", encoding="utf-8")
    monkeypatch.chdir(folder)
    argv = ["settings", "git", "--kind", "github", "--name", "T", "--email", "t@example.com"]
    assert run(*argv) == (1, [], [".env が Git の管理から外れていません。.gitignore に .env を足してください"])
    assert platform.calls == []


def test_settings_showはトークンが無いとき未登録(platform):
    platform.responses[("GET", "/internal/connection-settings")] = {
        "ai_mode": "subscription",
        "git_kind": "github",
        "git_host": "github.com",
        "git_token_masked": "",
    }
    lines = run("settings", "show")[1]
    assert lines[5] == "Git のホスト名\tgithub.com"
    assert lines[6] == "Git のアクセストークン\t未登録"


def test_settings_gitのnoneは秘密を読まずに外す(platform, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run("settings", "git", "--kind", "none")[0] == 0
    assert platform.calls == [("PUT", "/internal/connection-settings/git", {"kind": "none"}, None)]


def test_passwordは今と新しいパスワードをenvから読み_出力に出さない(platform, repository):
    repository("APPLAB_CURRENT_PASSWORD=old-pass-0001\nAPPLAB_NEW_PASSWORD=new-pass-0002\n")
    code, out, err = run("password")
    assert (code, out, err) == (0, ["パスワードを変えました"], [])
    assert platform.calls == [
        ("PUT", "/internal/password", {"current_password": "old-pass-0001", "new_password": "new-pass-0002"}, None)
    ]


# ---- 秘密の読み取りの失敗 ----


def test_Gitリポジトリの外では秘密を読まず基盤に依頼しない(platform, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("APPLAB_AI_KEY=sk-1\n", encoding="utf-8")
    assert run("settings", "ai", "--mode", "endpoint", "--url", "https://ai.test/v1") == (
        1,
        [],
        ["Git リポジトリの中で実行してください"],
    )
    assert platform.calls == []


def test_秘密の読み取りの4つの文言を順番どおりに出す(platform, tmp_path, monkeypatch):
    folder = tmp_path / "workspace"
    folder.mkdir()
    monkeypatch.chdir(folder)
    argv = ["settings", "ai", "--mode", "endpoint", "--url", "https://ai.test/v1"]
    assert run(*argv)[2] == ["Git リポジトリの中で実行してください"]
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    assert run(*argv)[2] == [".env がありません"]
    (folder / ".env").write_text("OTHER=1\n", encoding="utf-8")
    assert run(*argv)[2] == [".env が Git の管理から外れていません。.gitignore に .env を足してください"]
    (folder / ".gitignore").write_text(".env\n", encoding="utf-8")
    assert run(*argv) == (1, [], [".env に APPLAB_AI_KEY がありません"])
    (folder / ".env").write_text("APPLAB_AI_KEY=\n", encoding="utf-8")
    assert run(*argv)[2] == [".env に APPLAB_AI_KEY がありません"]
    assert platform.calls == []


def test_passwordで変数が欠けたら決まった順で最初のものを知らせる(platform, repository):
    repository("APPLAB_NEW_PASSWORD=new-pass-0002\n")
    assert run("password") == (1, [], [".env に APPLAB_CURRENT_PASSWORD がありません"])
    assert platform.calls == []


# ---- 利用者の管理 ----


def test_user_list(platform):
    platform.responses[("GET", "/internal/users")] = [
        {"username": "admin", "display_name": "管理者さん", "role": "admin", "is_active": True},
        {"username": "jiro", "display_name": "次郎", "role": "user", "is_active": False},
    ]
    assert run("user", "list") == (0, ["admin\t管理者さん\t管理者\t有効", "jiro\t次郎\t利用者\t無効"], [])


def test_user_addは仮のパスワードをenvから読み_出力に出さない(platform, repository):
    repository("APPLAB_TEMP_PASSWORD=temp-pass-0003\n")
    code, out, err = run("user", "add", "dave", "デイブ", "--admin")
    assert (code, out, err) == (0, ["利用者を登録しました"], [])
    assert platform.calls == [
        (
            "POST",
            "/internal/users",
            {"username": "dave", "display_name": "デイブ", "password": "temp-pass-0003", "is_admin": True},
            None,
        )
    ]
    run("user", "add", "erin", "エリン")
    assert platform.calls[-1][2]["is_admin"] is False


def test_yesの無い無効化は知らせを出して何もせず終了コード1(platform):
    assert run("user", "disable", "dave") == (
        1,
        [],
        ["無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください"],
    )
    # --yes が無ければ、本番環境を持つかを見るために利用者の一覧だけを読む
    assert platform.calls == [("GET", "/internal/users", None, None)]
    platform.calls.clear()
    assert run("user", "disable", "dave", "--yes") == (0, ["利用者を無効化しました"], [])
    assert platform.calls == [("POST", "/internal/users/dave/disable", None, None)]


def test_user_enableとreset_password(platform, repository):
    repository("APPLAB_TEMP_PASSWORD=temp-pass-0004\n")
    assert run("user", "enable", "dave") == (0, ["利用者を有効化しました"], [])
    code, out, err = run("user", "reset-password", "dave")
    assert (code, out, err) == (0, ["パスワードを再設定しました"], [])
    assert platform.calls == [
        ("POST", "/internal/users/dave/enable", None, None),
        ("POST", "/internal/users/dave/reset-password", {"password": "temp-pass-0004"}, None),
    ]


def test_管理者でなければ基盤の文言を出して終了コード1(platform):
    platform.error = "この操作は管理者だけができます"
    assert run("user", "list") == (1, [], ["この操作は管理者だけができます"])


# ---- 引数の誤り ----


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["app"],
        ["app", "unknown"],
        ["app", "add", "web-app"],
        ["app", "add", "web-app", "8000", "extra"],
        ["app", "list", "--unknown"],
        ["app", "list", "--env"],
        ["app", "list", "--yes"],
        ["viewer", "scope", "web-app", "everyone"],
        ["share", "set", "jiro", "write"],
        ["env", "list", "--env", "x"],
        ["env", "create"],
        ["env", "stop", "extra"],
        ["nas", "add", "team"],
        ["nas", "remove"],
        ["set", "show"],
        ["settings", "ai"],
        ["settings", "ai", "--mode", "endpoint"],
        ["settings", "ai", "--mode", "other"],
        ["settings", "ai", "--mode", "subscription", "--url", "https://ai.test"],
        ["settings", "git", "--kind", "gitlab", "--host", "h"],
        ["settings", "git", "--kind", "bitbucket"],
        ["settings", "git", "--kind", "none", "--host", "h"],
        ["settings", "git", "--kind", "none", "--clear-token"],
        ["settings", "git", "--kind", "none", "--name", "n"],
        ["settings", "git", "--kind", "github", "--name", "n"],
        ["settings", "git", "--kind", "gitlab", "--name", "n", "--email", "e@example.com"],
        ["env", "list", "--clear-token"],
        ["password", "extra"],
        ["user", "add", "dave"],
        ["user", "disable"],
        ["user", "unknown", "x"],
        ["unknown", "list"],
    ],
)
def test_引数の数と形が合わなければ使い方を標準エラー出力に出して終了コード1(platform, argv):
    code, out, err = run(*argv)
    assert (code, out) == (1, [])
    assert err[0] == "使い方:"
    assert any(line.strip().startswith("applab app list") for line in err)
    assert platform.calls == []


# ---- 基盤との通信 ----


def test_基盤に届かなければ文言を出して終了コード1(platform):
    platform.error = UNREACHABLE
    assert run("env", "list") == (1, [], [UNREACHABLE])


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_基盤のURLと合言葉を環境変数から読み_JSONで送る(monkeypatch):
    seen = {}

    def urlopen(request, timeout):
        seen.update(
            url=request.full_url,
            method=request.get_method(),
            token=request.get_header("X-applab-env-token"),
            body=request.data,
            timeout=timeout,
        )
        return FakeResponse(b'{"ok": true}')

    monkeypatch.setenv("APPLAB_INTERNAL_URL", "http://applab:8000/")
    monkeypatch.setenv("APPLAB_ENV_TOKEN", "env-token-1")
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    result = tool.call_platform("POST", "/internal/apps", {"name": "web-app"}, {"env": "dev-env"})
    assert result == {"ok": True}
    assert seen["url"] == "http://applab:8000/internal/apps?env=dev-env"
    assert seen["method"] == "POST"
    assert seen["token"] == "env-token-1"
    assert json.loads(seen["body"]) == {"name": "web-app"}
    assert seen["timeout"] == 30


def test_APIのエラーは応答の文言にする(monkeypatch):
    monkeypatch.setenv("APPLAB_INTERNAL_URL", "http://applab:8000")

    def urlopen(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url, 404, "Not Found", {}, io.BytesIO('{"message": "その環境はありません"}'.encode())
        )

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError) as caught:
        tool.call_platform("GET", "/internal/environment", query={"env": "x"})
    assert str(caught.value) == "その環境はありません"


@pytest.mark.parametrize("error", [urllib.error.URLError("refused"), TimeoutError("timed out"), OSError("down")])
def test_つながらなければ基盤に接続できません(monkeypatch, error):
    monkeypatch.setenv("APPLAB_INTERNAL_URL", "http://applab:8000")

    def urlopen(request, timeout):
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError) as caught:
        tool.call_platform("GET", "/internal/environments")
    assert str(caught.value) == UNREACHABLE


def test_基盤のURLが無ければ基盤に接続できません(monkeypatch):
    monkeypatch.delenv("APPLAB_INTERNAL_URL", raising=False)
    with pytest.raises(RuntimeError) as caught:
        tool.call_platform("GET", "/internal/environments")
    assert str(caught.value) == UNREACHABLE


def test_自分の環境の確認に失敗したら依頼しない(monkeypatch):
    fake = Platform(error=UNREACHABLE)

    def failing(method, path, payload=None, query=None):
        fake.calls.append((method, path, payload, query))
        raise RuntimeError(UNREACHABLE)

    monkeypatch.setattr(tool, "call_platform", failing)
    assert run("env", "stop", "--env", "other-env") == (1, [], [UNREACHABLE])
    assert fake.calls == [("GET", "/internal/self", None, None)]


# ---- 本番環境（applab prod） ----

DETAIL = {
    "state": "running",
    "monitoring_state": "up",
    "current": {"commit": "a" * 40, "released_at": "2026-11-30 10:00:00"},
    "previous": {"commit": "b" * 40, "released_at": "2026-11-29 09:00:00"},
    "last_result": "リリースしました",
    "apps": [{"name": "web", "url": "http://applab.test:20010/"}],
    "limits": {"memory_gb": 2, "cpus": 1, "memory_max": 4, "cpus_max": 2},
    "startup_wait_minutes": 2,
    "nas_mounts": [{"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}],
    "warnings": ["通知のメールを送れませんでした"],
    "default_branch": {"name": "main"},
}


@pytest.mark.parametrize(
    "argv,call",
    [
        (["prod", "create"], ("POST", "/internal/production", None, None)),
        (["prod", "stop", "--env", "other"], ("POST", "/internal/production/stop", None, {"env": "other"})),
        (["prod", "resume"], ("POST", "/internal/production/resume", None, None)),
        (["prod", "rollback", "--yes"], ("POST", "/internal/production/rollback", None, None)),
        (["prod", "delete", "--yes"], ("DELETE", "/internal/production", None, None)),
        (["prod", "restart"], ("POST", "/internal/production/restart", {"service": ""}, None)),
        (["prod", "restart", "web"], ("POST", "/internal/production/restart", {"service": "web"}, None)),
        (["prod", "env", "set", "WORKERS", "4"], ("PUT", "/internal/production/dotenv/WORKERS", {"value": "4", "is_secret": False}, None)),
        (["prod", "env", "unset", "WORKERS"], ("DELETE", "/internal/production/dotenv/WORKERS", None, None)),
        (["prod", "limit", "--memory", "3"], ("PUT", "/internal/production/limits", {"memory": 3, "cpus": None}, None)),
        (["prod", "limit", "--cpus", "2", "--memory", "4"], ("PUT", "/internal/production/limits", {"memory": 4, "cpus": 2}, None)),
    ],
)
def test_prodの操作は呼ぶAPIと依頼を受け付けました(platform, argv, call):
    code, out, err = run(*argv)
    assert (code, out, err) == (0, [ACCEPTED], [])
    assert platform.requests() == [call]


def test_prod_releaseはコミットしていない変更の印を知らせる(platform):
    platform.responses[("POST", "/internal/production/release")] = {"uncommitted": True}
    code, out, _err = run("prod", "release", "--commit", "v1.0")
    assert (code, out) == (0, ["コミットしていない変更は含めていません", ACCEPTED])
    assert platform.requests() == [("POST", "/internal/production/release", {"commit": "v1.0"}, None)]
    platform.responses[("POST", "/internal/production/release")] = {"uncommitted": False}
    assert run("prod", "release")[1] == [ACCEPTED]


def test_prod_showは1行に1項目(platform):
    platform.responses[("GET", "/internal/production")] = DETAIL
    code, out, _err = run("prod", "show")
    assert code == 0
    assert out == [
        "状態\t稼働中",
        "監視\t動いている",
        "今の版\t" + "a" * 40 + "\t2026-11-30 10:00:00",
        "前の版\t" + "b" * 40 + "\t2026-11-29 09:00:00",
        "最後の結果\tリリースしました",
        "リモートの既定のブランチ\tmain",
        "公開アプリ\tweb\thttp://applab.test:20010/",
        "上限\tメモリ 2GB（最大 4GB）、CPU 1 個（最大 2 個）",
        "起動を待つ時間\t2 分",
        "NAS のマウント\tteam\t/mnt/nas/team\t読み取りだけ",
        "警告\t通知のメールを送れませんでした",
    ]


def test_prod_showの無しと状態の名前(platform):
    platform.responses[("GET", "/internal/production")] = {
        **DETAIL, "state": "startup_failed", "monitoring_state": "unmonitored", "current": None, "previous": None,
        "last_result": None, "apps": [], "nas_mounts": [], "warnings": [],
    }
    out = run("prod", "show")[1]
    assert out[:5] == ["状態\t起動しませんでした", "監視\t監視していない", "今の版\t無し", "前の版\t無し", "最後の結果\t無し"]


def test_prod_rollbackはyesが無ければ知らせて終了コード1(platform):
    platform.responses[("GET", "/internal/production")] = DETAIL
    code, out, err = run("prod", "rollback")
    assert (code, out) == (1, [])
    assert err == ["前の版（bbbbbbb）に戻します。データは戻りません。戻すときは --yes を付けて実行し直してください"]
    platform.responses[("GET", "/internal/production")] = {**DETAIL, "previous": None}
    code, out, err = run("prod", "rollback")
    assert (code, err) == (1, ["戻せる前の版がありません"])
    assert all(call[0] == "GET" for call in platform.requests())


def test_prod_deleteはyesが無ければ知らせて終了コード1(platform):
    code, out, err = run("prod", "delete")
    assert (code, out) == (1, [])
    assert err == ["本番のデータも消えます。戻せません。削除するときは --yes を付けて実行し直してください"]
    assert platform.requests() == [("GET", "/internal/production", None, None)]


def test_prod_deleteは本番環境が無ければその文言(platform):
    platform.error = "本番環境はありません"
    code, _out, err = run("prod", "delete")
    assert (code, err) == (1, ["本番環境はありません"])


def test_prod_env_listと0件(platform):
    platform.responses[("GET", "/internal/production/dotenv")] = [
        {"name": "DB_PASSWORD", "value": "****1234", "is_secret": True},
        {"name": "WORKERS", "value": "4", "is_secret": False},
    ]
    assert run("prod", "env", "list")[1] == ["DB_PASSWORD\t****1234", "WORKERS\t4"]
    platform.responses[("GET", "/internal/production/dotenv")] = []
    assert run("prod", "env", "list")[1] == ["項目はありません"]


def test_prod_env_secretはenvのAPPLAB_PRODの変数から読み引数に出さない(platform, repository):
    repository("APPLAB_PROD_DB_PASSWORD=very-secret-value\n")
    code, out, _err = run("prod", "env", "secret", "DB_PASSWORD")
    assert (code, out) == (0, [ACCEPTED])
    assert platform.requests() == [
        ("PUT", "/internal/production/dotenv/DB_PASSWORD", {"value": "very-secret-value", "is_secret": True}, None)
    ]


def test_prod_env_secretは変数が無ければ断る(platform, repository):
    repository("OTHER=1\n")
    code, _out, err = run("prod", "env", "secret", "DB_PASSWORD")
    assert (code, err) == (1, [".env に APPLAB_PROD_DB_PASSWORD がありません"])
    assert platform.requests() == []


def test_prod_wait(platform):
    code, out, _err = run("prod", "wait", "10")
    assert (code, out) == (0, ["起動を待つ時間を変えました"])
    assert platform.requests() == [("PUT", "/internal/production/startup-wait", {"minutes": 10}, None)]


def test_prod_audit(platform):
    platform.responses[("GET", "/internal/production/relay-records")] = [
        {"recorded_at": "2026-11-30 10:00:01", "operation": "stop", "command": "", "refused": True},
        {"recorded_at": "2026-11-30 10:00:00", "operation": "exec", "command": "ls -la", "refused": False},
    ]
    assert run("prod", "audit")[1] == ["2026-11-30 10:00:01\tstop\t\t断った", "2026-11-30 10:00:00\texec\tls -la"]
    platform.responses[("GET", "/internal/production/relay-records")] = []
    assert run("prod", "audit")[1] == ["記録はありません"]


@pytest.mark.parametrize(
    "argv",
    [["prod"], ["prod", "nope"], ["prod", "limit"], ["prod", "wait"], ["prod", "env"], ["prod", "env", "set", "A"],
     ["prod", "restart", "a", "b"], ["prod", "show", "--prod"]],
)
def test_prodの使い方の誤り(platform, argv):
    code, _out, err = run(*argv)
    assert code == 1
    assert err[0] == "使い方:"


def test_prodの基盤のエラーはその文言(platform):
    platform.error = "ほかの操作を実行中です"
    assert run("prod", "stop")[2] == ["ほかの操作を実行中です"]


# ---- --prod ----


def test_prodを付けた公開アプリと開ける人はprod1を付ける(platform):
    platform.responses[("GET", "/internal/apps")] = [APP]
    assert run("app", "list", "--prod")[0] == 0
    assert run("app", "add", "web-app", "3000", "--prod")[0] == 0
    assert run("viewer", "add", "web-app", "jiro", "--prod")[0] == 0
    assert run("viewer", "list", "web-app", "--prod")[0] == 0
    queries = [call[3] for call in platform.requests()]
    assert queries == [{"prod": "1"}] * 4


def test_prodを付けたNASのマウントは本番環境を作り直す知らせ(platform):
    code, out, _err = run("nas", "add", "team", "/mnt/nas/team", "--prod")
    assert (code, out) == (0, ["本番環境を作り直します。本番のアプリが止まります", ACCEPTED])
    code, out, _err = run("nas", "remove", "/mnt/nas/team", "--prod", "--env", "other")
    assert out == ["本番環境を作り直します。本番のアプリが止まります", ACCEPTED]
    assert platform.requests()[-1][3] == {"env": "other", "prod": "1", "target_path": "/mnt/nas/team"}
    code, out, _err = run("nas", "add", "team", "/mnt/nas/team")
    assert out == ["環境を作り直します。会話が中断します", ACCEPTED]


# ---- env list / env show / user ----


def test_env_listとshowに本番環境の状態(platform):
    platform.responses[("GET", "/internal/environments")] = [
        {"name": "stock", "set_names": [], "state": "running", "app_count": 1, "production": {"state": "running"}},
        {"name": "other", "set_names": ["isdd"], "state": "stopped", "app_count": 0, "production": None, "has_set_update": True},
    ]
    assert run("env", "list")[1] == ["stock\t-\t稼働中\t1\t稼働中", "other\tisdd\t停止中\t0\t本番環境なし\tセットに新しい版があります"]
    platform.responses[("GET", "/internal/environment")] = {
        "state": "running", "screen_url": "u", "apps": [], "share": {"path": "p"}, "nas_mounts": [],
        "production": {"state": "releasing"}, "warnings": ["NAS に接続できませんでした"],
    }
    out = run("env", "show")[1]
    assert out[-2:] == ["本番環境\tリリース中", "警告\tNAS に接続できませんでした"]
    platform.responses[("GET", "/internal/environment")]["production"] = None
    assert "本番環境\t本番環境なし" in run("env", "show")[1]


def test_user_disableは本番環境を持つ利用者なら知らせる(platform):
    platform.responses[("GET", "/internal/users")] = [
        {"username": "taro", "has_production": True},
        {"username": "jiro", "has_production": False},
    ]
    code, _out, err = run("user", "disable", "taro")
    assert code == 1
    assert err == [
        "無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください",
        "この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください",
    ]
    assert len(run("user", "disable", "jiro")[2]) == 1


def test_user_transfer(platform):
    code, out, _err = run("user", "transfer", "taro", "stock", "jiro")
    assert (code, out) == (0, [ACCEPTED])
    assert platform.requests() == [("POST", "/internal/users/taro/environments/stock/transfer", {"new_owner": "jiro"}, None)]
    assert run("user", "transfer", "taro", "stock")[0] == 1


# ---- リポジトリの URL、エラーの行、既定のブランチの行 ----


def test_env_createはrepositoryの値をリポジトリのURLとして送り付けなければ送らない(platform):
    url = "https://git.test/team/app.git"
    assert run("env", "create", "appy", "--repository", url) == (0, [ACCEPTED], [])
    assert run("env", "create", "appz", "--set", "isdd", "--repository", url) == (0, [ACCEPTED], [])
    assert run("env", "create", "plain") == (0, [ACCEPTED], [])
    assert platform.calls == [
        ("POST", "/internal/environments", {"name": "appy", "set_names": [], "repository_url": url}, None),
        ("POST", "/internal/environments", {"name": "appz", "set_names": ["isdd"], "repository_url": url}, None),
        ("POST", "/internal/environments", {"name": "plain", "set_names": []}, None),
    ]


def test_env_createのURLの誤りは基盤の文言を標準エラー出力に出して終了コード1(monkeypatch):
    monkeypatch.setattr(tool, "call_platform", Platform(error="URL の形が正しくありません"))
    assert run("env", "create", "appy", "--repository", "-x") == (1, [], ["URL の形が正しくありません"])


def test_env_showはエラーの理由とプロジェクトの登録の警告を出す(platform):
    platform.responses[("GET", "/internal/environment")] = {
        "state": "error",
        "error_message": "リポジトリを clone できませんでした: リポジトリが見つかりません。URL と読む権限を確かめてください",
        "set_names": [],
        "screen_url": "http://applab.test:21000/",
        "apps": [],
        "share": {"path": "\\\\applab.test\\taro-appx"},
        "nas_mounts": [],
        "warnings": ["claudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/appx を開いてください"],
    }
    out = run("env", "show")[1]
    assert out[:2] == [
        "状態\tエラー",
        "エラー\tリポジトリを clone できませんでした: リポジトリが見つかりません。URL と読む権限を確かめてください",
    ]
    assert out[-1] == "警告\tclaudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/appx を開いてください"


def test_env_showはエラーの理由が無ければエラーの行を出さない(platform):
    platform.responses[("GET", "/internal/environment")] = {"state": "running", "error_message": None}
    assert not [line for line in run("env", "show")[1] if line.startswith("エラー")]


@pytest.mark.parametrize(
    ("branch", "line"),
    [
        ({"name": "release"}, "リモートの既定のブランチ\trelease"),
        ({"name": None, "message": "環境が停止中のため分かりません"}, "リモートの既定のブランチ\t環境が停止中のため分かりません"),
        ({"name": None, "message": "分かりません"}, "リモートの既定のブランチ\t分かりません"),
    ],
)
def test_prod_showはリモートの既定のブランチの行を最後の結果のあとに出す(platform, branch, line):
    platform.responses[("GET", "/internal/production")] = {**DETAIL, "default_branch": branch}
    out = run("prod", "show")[1]
    assert out[4:6] == ["最後の結果\tリリースしました", line]


def test_使い方にsetの繰り返しとrepositoryがある():
    assert "applab env create <名前> [--set <セット>]... [--repository <URL>]" in tool.USAGE
