"""セットのリポジトリの連携ライブラリの単体テスト。git コマンドの呼び出しを差し替える。"""

import base64
import subprocess
from types import SimpleNamespace

import pytest
from git_repository_client import GitError, GitRepositoryClient

URL = "https://git.test/sets/base.git"
TOKEN = "git-token-secret-1122"
COMMIT = "0123456789abcdef0123456789abcdef01234567"


class Runner:
    """``subprocess.run`` の代役。呼ばれた引数を記録して、決めておいた結果を返す。"""

    def __init__(self, outputs=None, returncode=0, error=None, stderr=""):
        self.calls = []
        self.outputs = list(outputs or [])
        self.returncode = returncode
        self.error = error
        self.stderr = stderr

    def __call__(self, args, **kwargs):
        self.calls.append(SimpleNamespace(args=list(args), kwargs=kwargs, env=kwargs.get("env")))
        if self.error is not None:
            raise self.error
        stdout = self.outputs.pop(0) if self.outputs else ""
        return SimpleNamespace(returncode=self.returncode, stdout=stdout, stderr=self.stderr)


def test_セットの取得は履歴を1件だけにしてコミットの識別子を返す():
    runner = Runner(outputs=["", COMMIT + "\n"])
    result = GitRepositoryClient(runner=runner).clone_shallow(URL, "main", None, "/tmp/work/set")
    assert result == COMMIT
    clone = runner.calls[0].args
    assert clone[:2] == ["git", "clone"]
    assert clone[clone.index("--depth") + 1] == "1"
    assert clone[clone.index("--branch") + 1] == "main"
    assert clone[-3:] == ["--", URL, "/tmp/work/set"]
    assert runner.calls[1].args == ["git", "-C", "/tmp/work/set", "rev-parse", "HEAD"]


def test_ブランチが空ならリポジトリの既定を取得する():
    runner = Runner(outputs=["", COMMIT])
    GitRepositoryClient(runner=runner).clone_shallow(URL, None, None, "/tmp/work/set")
    assert "--branch" not in runner.calls[0].args
    assert runner.calls[0].args[-3:] == ["--", URL, "/tmp/work/set"]


def test_最新の版の確認はブランチの最新のコミットの識別子を返す():
    runner = Runner(outputs=[COMMIT + "\trefs/heads/main\n"])
    assert GitRepositoryClient(runner=runner).ls_remote(URL, "main", None) == COMMIT
    assert runner.calls[0].args == ["git", "ls-remote", "--", URL, "refs/heads/main"]


def test_最新の版の確認でブランチが空なら既定のブランチを見る():
    runner = Runner(outputs=[COMMIT + "\tHEAD\n"])
    assert GitRepositoryClient(runner=runner).ls_remote(URL, None, None) == COMMIT
    assert runner.calls[0].args == ["git", "ls-remote", "--", URL, "HEAD"]


@pytest.mark.parametrize(
    "url",
    [
        "ssh://git.test/sets/base.git",
        "git@git.test:sets/base.git",
        "file:///srv/git/base.git",
        "/srv/git/base.git",
        "ext::sh -c 'touch /tmp/x'",
        "--upload-pack=touch /tmp/x",
        "-c core.sshCommand=x",
        "ftp://git.test/base.git",
        "https://git.test/base.git --upload-pack=x",
        " https://git.test/base.git",
        "HTTPS",
        "",
        None,
    ],
)
def test_httpかhttpsで始まらないURLは断りコマンドを実行しない(url):
    runner = Runner(outputs=["", COMMIT])
    client = GitRepositoryClient(runner=runner)
    with pytest.raises(GitError):
        client.clone_shallow(url, "main", None, "/tmp/work/set")
    with pytest.raises(GitError):
        client.ls_remote(url, "main", None)
    with pytest.raises(GitError):
        GitRepositoryClient.validate_url(url)
    assert runner.calls == []


@pytest.mark.parametrize("url", ["http://git.test/a.git", "https://git.test/a.git"])
def test_httpとhttpsのURLは受け付ける(url):
    GitRepositoryClient.validate_url(url)


@pytest.mark.parametrize("branch", ["--upload-pack=x", "-b", "main branch", "a:b", "a..b~1", "a^b", "a*"])
def test_オプションに見えるブランチの名前は断りコマンドを実行しない(branch):
    runner = Runner(outputs=["", COMMIT])
    client = GitRepositoryClient(runner=runner)
    with pytest.raises(GitError):
        client.clone_shallow(URL, branch, None, "/tmp/work/set")
    with pytest.raises(GitError):
        client.ls_remote(URL, branch, None)
    assert runner.calls == []


def test_URLは引数の区切りの後ろに渡す():
    runner = Runner(outputs=["", COMMIT, COMMIT + "\tHEAD"])
    client = GitRepositoryClient(runner=runner)
    client.clone_shallow(URL, "main", TOKEN, "/tmp/work/set")
    client.ls_remote(URL, None, TOKEN)
    for call in (runner.calls[0], runner.calls[2]):
        assert call.args.index("--") < call.args.index(URL)
        assert all(not argument.startswith("-") for argument in call.args[call.args.index("--") + 1 :])


def test_渡す環境変数でプロトコルを限り認証を尋ねさせず設定ファイルを読ませない(monkeypatch):
    monkeypatch.setenv("GIT_ASKPASS", "/usr/bin/askpass")
    monkeypatch.setenv("HOME", "/root")
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh -i key")
    runner = Runner(outputs=["", COMMIT, COMMIT + "\tHEAD"])
    client = GitRepositoryClient(runner=runner)
    client.clone_shallow(URL, "main", None, "/tmp/work/set")
    client.ls_remote(URL, None, None)
    assert len(runner.calls) == 3
    for call in runner.calls:
        env = call.env
        assert env["GIT_ALLOW_PROTOCOL"] == "http:https"
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert env["GIT_CONFIG_GLOBAL"] == "/dev/null"
        assert env["GIT_CONFIG_SYSTEM"] == "/dev/null"
        assert env["HOME"] != "/root"
        assert "GIT_ASKPASS" not in env
        assert "GIT_SSH_COMMAND" not in env
        assert "GIT_CONFIG_COUNT" not in env
        assert "PATH" in env


def test_アクセストークンはURLにも引数にも入れずヘッダーとして環境変数で渡す():
    runner = Runner(outputs=["", COMMIT, COMMIT + "\tHEAD"])
    client = GitRepositoryClient(runner=runner)
    client.clone_shallow(URL, "main", TOKEN, "/tmp/work/set")
    client.ls_remote(URL, "main", TOKEN)
    for call in (runner.calls[0], runner.calls[2]):
        assert all(TOKEN not in argument for argument in call.args)
        assert call.env["GIT_CONFIG_COUNT"] == "1"
        assert call.env["GIT_CONFIG_KEY_0"] == "http.extraHeader"
        header = call.env["GIT_CONFIG_VALUE_0"]
        assert header.startswith("Authorization: Basic ")
        decoded = base64.b64decode(header.removeprefix("Authorization: Basic ")).decode("utf-8")
        assert decoded.split(":", 1)[1] == TOKEN


def test_取り込んだコミットを読むだけの呼び出しにはトークンを渡さない():
    runner = Runner(outputs=["", COMMIT])
    GitRepositoryClient(runner=runner).clone_shallow(URL, "main", TOKEN, "/tmp/work/set")
    assert all(TOKEN not in str(value) for value in runner.calls[1].env.values())
    assert "GIT_CONFIG_VALUE_0" not in runner.calls[1].env


def test_コマンドは端末を使わず制限時間を付けて実行する():
    runner = Runner(outputs=[COMMIT + "\tHEAD"])
    GitRepositoryClient(runner=runner, timeout=45).ls_remote(URL, None, None)
    kwargs = runner.calls[0].kwargs
    assert kwargs["timeout"] == 45
    assert kwargs["capture_output"] is True
    assert kwargs.get("shell", False) is False


def test_コマンドが失敗したら失敗にし文言にトークンと出力を入れない():
    runner = Runner(returncode=128, stderr=f"fatal: Authentication failed for {TOKEN}")
    client = GitRepositoryClient(runner=runner)
    with pytest.raises(GitError) as clone_error:
        client.clone_shallow(URL, "main", TOKEN, "/tmp/work/set")
    with pytest.raises(GitError) as remote_error:
        client.ls_remote(URL, "main", TOKEN)
    for error in (clone_error.value, remote_error.value):
        assert TOKEN not in str(error)
        assert base64.b64encode(f"oauth2:{TOKEN}".encode()).decode() not in str(error)


@pytest.mark.parametrize(
    "error",
    [subprocess.TimeoutExpired(cmd="git", timeout=60), FileNotFoundError("git"), PermissionError("git")],
)
def test_コマンドを実行できなければ失敗にする(error):
    client = GitRepositoryClient(runner=Runner(error=error))
    with pytest.raises(GitError):
        client.clone_shallow(URL, "main", None, "/tmp/work/set")
    with pytest.raises(GitError):
        client.ls_remote(URL, "main", None)


@pytest.mark.parametrize("output", ["", "HEAD\n", "0123\n", "g" * 40])
def test_取り込んだコミットの識別子が40文字の英数字でなければ失敗にする(output):
    with pytest.raises(GitError):
        GitRepositoryClient(runner=Runner(outputs=["", output])).clone_shallow(URL, "main", None, "/tmp/work/set")


@pytest.mark.parametrize("output", ["", "\n", "warning: redirect\n", "abc\trefs/heads/main\n"])
def test_最新の版を読めなければ失敗にする(output):
    with pytest.raises(GitError):
        GitRepositoryClient(runner=Runner(outputs=[output])).ls_remote(URL, "main", None)
