"""作業フォルダと worktree のフォルダの場所と、作業フォルダの git の実行（AppFolder）の単体テスト。"""

import pytest
from docker_client import DockerError, ExecResult

from applab.config import Settings
from applab.errors import DomainError
from applab.services.app_folder import (
    APP_FOLDER_NAME,
    NOT_REPOSITORY,
    WORKSPACE_ROOT,
    WORKTREES_FOLDER_NAME,
    AppFolder,
)


class FakeDocker:
    """Docker の連携ライブラリの代役。コンテナの中でのコマンドの実行を記録して答える。"""

    def __init__(self, answers=None, error=None):
        self.calls = []
        self.answers = answers or {}
        self.error = error

    def exec_in_container(self, name, command, user=None, environment=None):
        self.calls.append({"name": name, "command": list(command), "user": user, "environment": environment})
        if self.error is not None:
            raise self.error
        key = tuple(command[3:]) if command[:1] == ["git"] else tuple(command)
        return self.answers.get(key, ExecResult(0, ""))


@pytest.fixture
def settings(tmp_path):
    return Settings(workspaces_dir=str(tmp_path / "workspaces"), stack_name="applab")


def test_フォルダの名前の定数():
    assert (WORKSPACE_ROOT, APP_FOLDER_NAME, WORKTREES_FOLDER_NAME) == ("/workspace", "app", "worktrees")


def test_環境の中の作業フォルダとworktreeのフォルダの場所(settings):
    folder = AppFolder(settings, FakeDocker())
    assert folder.app_dir("appx") == "/workspace/appx"
    assert folder.worktrees_dir("appx") == "/workspace/appx-worktrees"


def test_基盤から見た場所(settings):
    folder = AppFolder(settings, FakeDocker())
    root = settings.workspaces_dir
    assert folder.host_environment_dir(7) == f"{root}/7"
    assert folder.host_app_dir(7) == f"{root}/7/app"
    assert folder.host_worktrees_dir(7) == f"{root}/7/worktrees"


def test_gitは環境の利用者でgit_Cの形で実行する(settings):
    docker = FakeDocker(answers={("status", "--porcelain"): ExecResult(0, " M a.txt\n")})
    folder = AppFolder(settings, docker)
    result = folder.run_git(3, "appx", ["status", "--porcelain"], environment={"A": "1"})
    assert result.output == " M a.txt\n"
    call = docker.calls[0]
    assert call["name"] == settings.environment_container(3)
    assert call["command"] == ["git", "-C", "/workspace/appx", "status", "--porcelain"]
    assert call["user"] == "node"
    assert call["environment"] == {"A": "1"}


def test_時間の上限があればtimeoutで包む(settings):
    docker = FakeDocker()
    folder = AppFolder(settings, docker)
    folder.run_git(3, "appx", ["fetch", "--prune", "origin"], timeout=60)
    folder.run_git(3, "appx", ["clone", "--", "u", "/workspace/appx"], timeout=600, kill_after=10)
    assert docker.calls[0]["command"] == ["timeout", "60", "git", "-C", "/workspace/appx", "fetch", "--prune", "origin"]
    assert docker.calls[1]["command"] == [
        "timeout", "--kill-after=10", "600", "git", "-C", "/workspace/appx", "clone", "--", "u", "/workspace/appx",
    ]


def test_Dockerに頼めなければ終了コードはマイナス1(settings):
    folder = AppFolder(settings, FakeDocker(error=DockerError("no such container")))
    result = folder.run_git(3, "appx", ["status"])
    assert result.exit_code == -1
    assert "no such container" not in result.output


def test_最上位なら通る(settings):
    docker = FakeDocker(
        answers={
            ("rev-parse", "--is-inside-work-tree"): ExecResult(0, "true\n"),
            ("rev-parse", "--show-toplevel"): ExecResult(0, "/workspace/appx\n"),
        }
    )
    AppFolder(settings, docker).require_repository(3, "appx")
    assert [c["command"][3:] for c in docker.calls] == [
        ["rev-parse", "--is-inside-work-tree"],
        ["rev-parse", "--show-toplevel"],
    ]


@pytest.mark.parametrize(
    ("inside", "top"),
    [
        (ExecResult(128, "fatal: not a git repository\n"), ExecResult(128, "")),
        (ExecResult(0, "false\n"), ExecResult(0, "/workspace/appx\n")),
        (ExecResult(0, "true\n"), ExecResult(0, "/workspace/appx/sub\n")),
        (ExecResult(0, "true\n"), ExecResult(0, "/workspace\n")),
        (ExecResult(0, "true\n"), ExecResult(128, "")),
    ],
)
def test_最上位でなければ作業フォルダがGitリポジトリではありません(settings, inside, top):
    docker = FakeDocker(
        answers={("rev-parse", "--is-inside-work-tree"): inside, ("rev-parse", "--show-toplevel"): top}
    )
    with pytest.raises(DomainError) as caught:
        AppFolder(settings, docker).require_repository(3, "appx", field="commit")
    assert caught.value.message == NOT_REPOSITORY
    assert caught.value.field == "commit"


def test_Dockerに頼めなければ作業フォルダがGitリポジトリではありません(settings):
    with pytest.raises(DomainError) as caught:
        AppFolder(settings, FakeDocker(error=DockerError("x"))).require_repository(3, "appx")
    assert caught.value.message == NOT_REPOSITORY
