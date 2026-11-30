"""リモートの既定のブランチへの push 済みの確かめ（RemoteBranchChecker）の単体テスト。コンテナの中のコマンドの実行は代役にする。"""

import base64
import logging

import pytest
from docker_client import ExecResult

from applab.config import Settings
from applab.errors import DomainError
from applab.services.app_folder import AppFolder
from applab.services.remote_branch import (
    CANNOT_CONNECT,
    NO_COMMIT,
    NO_DEFAULT_BRANCH,
    NO_ORIGIN,
    NOT_PUSHED,
    WRONG_HOST,
    RemoteBranchChecker,
)

FULL = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"
HOST = "git.test"
TOKEN = "glpat-check-token-1234"


class FakeDocker:
    """環境の中の git の代役。引数ごとの答えを持ち、呼ばれた git を記録する。"""

    def __init__(self):
        self.calls = []
        self.answers = {
            ("rev-parse", "--is-inside-work-tree"): ExecResult(0, "true\n"),
            ("rev-parse", "--show-toplevel"): ExecResult(0, "/workspace/appx\n"),
            ("remote", "get-url", "origin"): ExecResult(0, "https://git.test/team/app.git\n"),
            ("fetch", "--prune", "origin"): ExecResult(0, ""),
            ("remote", "set-head", "origin", "--auto"): ExecResult(0, "origin/HEAD set to main\n"),
            ("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"): ExecResult(0, "origin/main\n"),
            ("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"): ExecResult(0, FULL + "\n"),
        }
        self.commits = {"refs/remotes/origin/main": FULL, "feature-a": OTHER, FULL: FULL, "v1.0": FULL}
        self.on_default = {FULL}

    def exec_in_container(self, name, command, user=None, environment=None):
        command = list(command)
        inner = command
        if inner[:1] == ["timeout"]:
            inner = inner[2:]
        assert inner[:3] == ["git", "-C", "/workspace/appx"]
        args = tuple(inner[3:])
        self.calls.append({"command": command, "args": args, "user": user, "environment": environment})
        if args[:4] == ("rev-parse", "--verify", "--quiet", "--end-of-options"):
            commit = self.commits.get(args[4].removesuffix("^{commit}"))
            return ExecResult(0, commit + "\n") if commit else ExecResult(1, "")
        if args[:2] == ("merge-base", "--is-ancestor"):
            return ExecResult(0, "") if args[2] in self.on_default else ExecResult(1, "")
        return self.answers.get(args, ExecResult(0, ""))

    def args(self):
        return [call["args"] for call in self.calls]


@pytest.fixture
def docker():
    return FakeDocker()


@pytest.fixture
def checker(docker, tmp_path):
    return RemoteBranchChecker(AppFolder(Settings(workspaces_dir=str(tmp_path)), docker))


def refused(call):
    with pytest.raises(DomainError) as caught:
        call()
    assert caught.value.status == 400
    return caught.value.message


def check(checker, require_commit=True, host=HOST, token=TOKEN):
    return checker.check_pushed(4, "appx", host, token, require_commit)


# ---- push 済みの確かめ ----


def test_すべて通れば既定のブランチの名前を返す(checker, docker):
    assert check(checker) == "main"
    assert docker.args() == [
        ("rev-parse", "--is-inside-work-tree"),
        ("rev-parse", "--show-toplevel"),
        ("remote", "get-url", "origin"),
        ("fetch", "--prune", "origin"),
        ("remote", "set-head", "origin", "--auto"),
        ("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"),
        ("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"),
    ]
    assert all(call["user"] == "node" for call in docker.calls)


def test_リリースでは8を確かめない(checker, docker):
    docker.answers[("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}")] = ExecResult(1, "")
    assert check(checker, require_commit=False) == "main"
    assert ("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}") not in docker.args()


def test_3作業フォルダがGitリポジトリでなければ断りリモートに接続しない(checker, docker):
    docker.answers[("rev-parse", "--is-inside-work-tree")] = ExecResult(128, "fatal: not a git repository\n")
    assert refused(lambda: check(checker)) == "作業フォルダが Git リポジトリではありません"
    assert ("fetch", "--prune", "origin") not in docker.args()


@pytest.mark.parametrize("answer", [ExecResult(2, "error: No such remote 'origin'\n"), ExecResult(0, "\n")])
def test_4originが無ければ断る(checker, docker, answer):
    docker.answers[("remote", "get-url", "origin")] = answer
    assert refused(lambda: check(checker)) == NO_ORIGIN


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("https://other.test/team/app.git", HOST),
        ("git@other.test:team/app.git", HOST),
        ("/tmp/local.git", HOST),
        ("https://git.test/team/app.git", None),
        ("https://git.test/team/app.git", ""),
    ],
)
def test_5originのホストが接続設定のGitのホストと違えば断る(checker, docker, url, host):
    docker.answers[("remote", "get-url", "origin")] = ExecResult(0, url + "\n")
    assert refused(lambda: check(checker, host=host)) == WRONG_HOST
    assert ("fetch", "--prune", "origin") not in docker.args()


def test_5ホストは大文字と小文字とポートを区別しない(checker, docker):
    docker.answers[("remote", "get-url", "origin")] = ExecResult(0, "ssh://git@GIT.test:2222/team/app.git\n")
    assert check(checker, host="git.test:8443") == "main"


def test_6取り込めなければ接続できないと断りログに最後の行を出す(checker, docker, caplog):
    caplog.set_level(logging.INFO, logger="applab.remote_branch")
    docker.answers[("fetch", "--prune", "origin")] = ExecResult(128, "fatal: unable to access 'https://git.test/': x\n")
    assert refused(lambda: check(checker)) == CANNOT_CONNECT
    assert "fatal: unable to access" in caplog.text
    assert TOKEN not in caplog.text


@pytest.mark.parametrize(
    "answers",
    [
        {("remote", "set-head", "origin", "--auto"): ExecResult(1, "error: Cannot determine remote HEAD\n")},
        {("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"): ExecResult(1, "")},
        {("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"): ExecResult(0, "main\n")},
        {("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"): ExecResult(0, "origin/\n")},
    ],
)
def test_7既定のブランチが分からなければ断る(checker, docker, answers):
    docker.answers.update(answers)
    assert refused(lambda: check(checker)) == NO_DEFAULT_BRANCH


def test_8既定のブランチにコミットが無ければ断る(checker, docker):
    docker.answers[("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}")] = ExecResult(1, "")
    assert refused(lambda: check(checker)) == NOT_PUSHED


def test_既定のブランチの名前はoriginを取り除いたもの(checker, docker):
    docker.answers[("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")] = ExecResult(0, "origin/release\n")
    docker.answers[("rev-parse", "--verify", "--quiet", "refs/remotes/origin/release^{commit}")] = ExecResult(0, FULL)
    assert check(checker) == "release"


def test_取り込みはHTTPSならトークンのヘッダーと端末で尋ねない設定を付け60秒で打ち切る(checker, docker):
    check(checker)
    fetch = next(call for call in docker.calls if call["args"][:1] == ("fetch",))
    head = next(call for call in docker.calls if call["args"][:2] == ("remote", "set-head"))
    expected = "Authorization: Basic " + base64.b64encode(f"oauth2:{TOKEN}".encode()).decode()
    for call in (fetch, head):
        assert call["command"][:2] == ["timeout", "60"]
        assert call["environment"]["GIT_CONFIG_VALUE_0"] == expected
        assert call["environment"]["GIT_TERMINAL_PROMPT"] == "0"
        assert call["environment"]["GIT_ALLOW_PROTOCOL"] == "http:https:ssh"
        assert call["environment"]["GIT_SSH_COMMAND"] == "ssh -o BatchMode=yes"
    for call in docker.calls:
        assert TOKEN not in " ".join(call["command"])


def test_SSHのoriginではトークンを渡さない(checker, docker):
    docker.answers[("remote", "get-url", "origin")] = ExecResult(0, "git@git.test:team/app.git\n")
    check(checker)
    fetch = next(call for call in docker.calls if call["args"][:1] == ("fetch",))
    assert not [name for name in fetch["environment"] if name.startswith("GIT_CONFIG")]


# ---- 既定のブランチの上のコミットの解決 ----


def test_コミットが空なら既定のブランチの先頭にする(checker, docker):
    assert checker.resolve_commit(4, "appx", "", "main") == FULL
    assert checker.resolve_commit(4, "appx", None, "main") == FULL
    assert ("rev-parse", "--verify", "--quiet", "--end-of-options", "refs/remotes/origin/main^{commit}") in docker.args()
    assert ("merge-base", "--is-ancestor", FULL, "refs/remotes/origin/main") in docker.args()


def test_指定のコミットを40文字に直す(checker):
    assert checker.resolve_commit(4, "appx", " v1.0 ", "main") == FULL


@pytest.mark.parametrize("commit", ["-x", "a b", "x" * 101, "abc;rm", "@{-1}"])
def test_形式の違反はそのコミットはありません(checker, docker, commit):
    with pytest.raises(DomainError) as caught:
        checker.resolve_commit(4, "appx", commit, "main")
    assert (caught.value.message, caught.value.field) == (NO_COMMIT, "commit")
    assert docker.calls == []


def test_解決できなければそのコミットはありません(checker):
    assert refused(lambda: checker.resolve_commit(4, "appx", "no-such", "main")) == NO_COMMIT


def test_既定のブランチに含まれなければ断る(checker):
    message = refused(lambda: checker.resolve_commit(4, "appx", "feature-a", "main"))
    assert message == "そのコミットはリモートの既定のブランチ（main）にありません"


# ---- 既定のブランチの名前の読み取り ----


def test_稼働中なら手元の記録から既定のブランチの名前を読む(checker, docker):
    assert checker.read_default_branch_name(4, "appx", "running") == {"name": "main"}
    assert docker.args() == [("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")]


def test_停止中は環境が停止中のため分かりません(checker, docker):
    assert checker.read_default_branch_name(4, "appx", "stopped") == {
        "name": None,
        "message": "環境が停止中のため分かりません",
    }
    assert docker.calls == []


@pytest.mark.parametrize("state", ["creating", "error"])
def test_作成中とエラーは分かりません(checker, docker, state):
    assert checker.read_default_branch_name(4, "appx", state) == {"name": None, "message": "分かりません"}
    assert docker.calls == []


@pytest.mark.parametrize("answer", [ExecResult(1, ""), ExecResult(128, "fatal: not a git repository\n"), ExecResult(-1, "")])
def test_記録が無いか実行に失敗したら分かりません(checker, docker, answer):
    docker.answers[("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")] = answer
    assert checker.read_default_branch_name(4, "appx", "running") == {"name": None, "message": "分かりません"}
