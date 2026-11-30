"""リリースの中身と docker compose の処理の単体テスト。Docker の連携ライブラリを代役にする。"""

import io
import os
import tarfile

import pytest
from docker_client import DockerError, ExecResult

from applab.config import Settings
from applab.errors import DomainError
from applab.services.releases import ReleaseError, ReleaseManager, parse_env_example_names

FULL = "0123456789abcdef0123456789abcdef01234567"


def make_tar(entries):
    """(名前, 中身 or 種類) の一覧から tar のバイト列を作る。"""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as bundle:
        for name, content in entries:
            info = tarfile.TarInfo(name)
            if isinstance(content, tuple) and content[0] == "symlink":
                info.type = tarfile.SYMTYPE
                info.linkname = content[1]
                bundle.addfile(info)
            elif isinstance(content, tuple) and content[0] == "device":
                info.type = tarfile.CHRTYPE
                bundle.addfile(info)
            else:
                data = content.encode()
                info.size = len(data)
                bundle.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeDocker:
    """Docker の連携ライブラリの代役。環境の中の git と、本番環境の中の docker compose に答える。"""

    def __init__(self):
        self.execs = []
        self.inside = ExecResult(0, "true\n")
        self.toplevel = ExecResult(0, "/workspace\n")
        self.resolve = ExecResult(0, FULL + "\n")
        self.tree = ExecResult(0, ".env.example\ncompose.yaml\nsrc\n")
        self.example = ExecResult(0, "# 本番で要る項目\nDB_PASSWORD=\nexport API_WORKERS=4\n\n WEB_MEMORY = 1g\nDB_PASSWORD=dup\n")
        self.status = ExecResult(0, "")
        self.archive = make_tar([("compose.yaml", "services: {}\n"), ("src/app.py", "print('hi')\n")])
        self.archive_result = ExecResult(0, "")
        self.compose = ExecResult(0, "")

    def exec_in_container(self, name, command, user=None, environment=None):
        self.execs.append((name, list(command), user))
        if command[:3] == ["git", "-C", "/workspace"]:
            args = command[3:]
            if args == ["rev-parse", "--is-inside-work-tree"]:
                return self.inside
            if args == ["rev-parse", "--show-toplevel"]:
                return self.toplevel
            if args[:4] == ["rev-parse", "--verify", "--quiet", "--end-of-options"]:
                return self.resolve
            if args[:2] == ["ls-tree", "--name-only"]:
                return self.tree
            if args[0] == "show":
                return self.example
            if args == ["status", "--porcelain"]:
                return self.status
        if "compose" in command:
            return self.compose
        raise AssertionError(f"想定していないコマンド: {command}")

    def exec_to_file(self, name, command, path, user=None, workdir=None):
        self.execs.append((name, list(command), user, workdir))
        with open(path, "wb") as handle:
            handle.write(self.archive)
        return self.archive_result


@pytest.fixture
def docker():
    return FakeDocker()


@pytest.fixture
def manager(docker, tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), prod_state_dir=str(tmp_path / "prod"), stack_name="lab")
    return ReleaseManager(settings, docker)


def message(callable_):
    with pytest.raises(DomainError) as caught:
        callable_()
    assert caught.value.status == 400
    return caught.value.message


def test_envexampleの名前の取り出し():
    assert parse_env_example_names("# c\nA=\nexport B=2\n\n C = 3\nnot-a-pair\nA=again\n") == ["A", "B", "C"]


def test_確かめに通れば40文字のコミットと足りない項目と変更の印を返す(manager, docker):
    docker.status = ExecResult(0, " M src/app.py\n?? new.txt\n")
    check = manager.check_release_source(5, "", {"WEB_MEMORY"})
    assert check.commit == FULL
    assert check.missing == ["DB_PASSWORD", "API_WORKERS"]
    assert check.uncommitted is True
    git_calls = [entry for entry in docker.execs if entry[1][0] == "git"]
    assert all(entry[0] == "lab-env-5" and entry[2] == "node" for entry in git_calls)
    resolve = next(entry[1] for entry in git_calls if "--verify" in entry[1])
    assert resolve[-2:] == ["--end-of-options", "HEAD^{commit}"]
    assert [entry[1][3] for entry in git_calls] == ["rev-parse", "rev-parse", "rev-parse", "ls-tree", "show", "status"]


def test_項目がそろい変更が無ければ足りない項目も印も無い(manager):
    check = manager.check_release_source(5, "main", {"DB_PASSWORD", "API_WORKERS", "WEB_MEMORY", "EXTRA"})
    assert (check.missing, check.uncommitted) == ([], False)


def test_指定のコミットを確かめる(manager, docker):
    manager.check_release_source(5, "v1.0^", {"DB_PASSWORD", "API_WORKERS", "WEB_MEMORY"})
    resolve = next(entry[1] for entry in docker.execs if "--verify" in entry[1])
    assert resolve[-1] == "v1.0^^{commit}"


@pytest.mark.parametrize(
    "field,value",
    [
        ("inside", ExecResult(128, "fatal: not a git repository\n")),
        ("inside", ExecResult(0, "false\n")),
        ("toplevel", ExecResult(0, "/workspace/sub\n")),
    ],
)
def test_作業フォルダがGitリポジトリの最上位でなければ断る(manager, docker, field, value):
    setattr(docker, field, value)
    assert message(lambda: manager.check_release_source(5, "", set())) == "作業フォルダが Git リポジトリではありません"


@pytest.mark.parametrize("commit", ["-rf", "a b", "x" * 101, "a;b", "$(id)", "ａ"])
def test_コミットの形式の違反はそのコミットはありませんにする(manager, docker, commit):
    assert message(lambda: manager.check_release_source(5, commit, set())) == "そのコミットはありません"
    assert not any("--verify" in entry[1] for entry in docker.execs)


@pytest.mark.parametrize("result", [ExecResult(1, ""), ExecResult(0, "not-a-commit\n")])
def test_コミットが無ければ断る(manager, docker, result):
    docker.resolve = result
    assert message(lambda: manager.check_release_source(5, "nope", set())) == "そのコミットはありません"


def test_envexampleが無ければ断る(manager, docker):
    docker.tree = ExecResult(0, "compose.yaml\n")
    assert message(lambda: manager.check_release_source(5, "", set())) == ".env.example がありません"


@pytest.mark.parametrize("name", ["compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"])
def test_composeのファイルは既定の4つの名前のどれか(manager, docker, name):
    docker.tree = ExecResult(0, f".env.example\n{name}\n")
    manager.check_release_source(5, "", {"DB_PASSWORD", "API_WORKERS", "WEB_MEMORY"})


def test_composeのファイルが無ければ断る(manager, docker):
    docker.tree = ExecResult(0, ".env.example\nsrc\napp/compose.yaml\n")
    assert message(lambda: manager.check_release_source(5, "", set())) == "compose のファイルがありません"


def test_確かめの順はGitとコミットとenvexampleとcomposeのファイル(manager, docker):
    docker.tree = ExecResult(0, "src\n")
    assert message(lambda: manager.check_release_source(5, "", set())) == ".env.example がありません"
    docker.resolve = ExecResult(1, "")
    assert message(lambda: manager.check_release_source(5, "", set())) == "そのコミットはありません"
    docker.inside = ExecResult(128, "")
    assert message(lambda: manager.check_release_source(5, "", set())) == "作業フォルダが Git リポジトリではありません"


def test_中身を置き今の版と前の版を入れ替える(manager, docker, tmp_path):
    app = tmp_path / "prod" / "3" / "app"
    manager.place_release_content(5, 3, FULL)
    assert (app / "current" / "compose.yaml").read_text() == "services: {}\n"
    assert not (app / "incoming.tar").exists()
    assert not (app / "incoming").exists()
    assert docker.execs[-1] == ("lab-env-5", ["git", "archive", "--format=tar", FULL], "node", "/workspace")
    docker.archive = make_tar([("compose.yaml", "services: {v2: {}}\n")])
    manager.place_release_content(5, 3, "f" * 40)
    assert (app / "current" / "compose.yaml").read_text() == "services: {v2: {}}\n"
    assert (app / "previous" / "compose.yaml").read_text() == "services: {}\n"
    assert not (app / "current" / "src").exists()
    docker.archive = make_tar([("compose.yaml", "v3\n")])
    manager.place_release_content(5, 3, "e" * 40)
    assert (app / "previous" / "compose.yaml").read_text() == "services: {v2: {}}\n"
    assert sorted(os.listdir(app)) == ["current", "previous"]


@pytest.mark.parametrize(
    "entries",
    [
        [("../escape.txt", "x")],
        [("/etc/passwd", "x")],
        [("link", ("symlink", "/etc/passwd"))],
        [("link", ("symlink", "../../outside"))],
        [("dev", ("device", ""))],
    ],
)
def test_絶対パスとドットドットと外を指すリンクと装置のファイルを含むtarは断る(manager, docker, tmp_path, entries):
    app = tmp_path / "prod" / "3" / "app"
    docker.archive = make_tar([("compose.yaml", "ok\n")])
    manager.place_release_content(5, 3, FULL)
    docker.archive = make_tar([("compose.yaml", "bad\n"), *entries])
    with pytest.raises(ReleaseError):
        manager.place_release_content(5, 3, "f" * 40)
    assert (app / "current" / "compose.yaml").read_text() == "ok\n"
    assert not (app / "incoming").exists()
    assert not (app / "incoming.tar").exists()
    assert not (tmp_path / "prod" / "3" / "escape.txt").exists()


def test_取り出しが失敗したら置かない(manager, docker, tmp_path):
    docker.archive_result = ExecResult(128, "fatal: bad object")
    with pytest.raises(ReleaseError):
        manager.place_release_content(5, 3, FULL)
    assert not (tmp_path / "prod" / "3" / "app" / "current").exists()


def test_前の版のフォルダに戻す(manager, docker, tmp_path):
    app = tmp_path / "prod" / "3" / "app"
    manager.place_release_content(5, 3, FULL)
    docker.archive = make_tar([("compose.yaml", "v2\n")])
    manager.place_release_content(5, 3, "f" * 40)
    manager.restore_previous_folder(3)
    assert (app / "current" / "compose.yaml").read_text() == "services: {}\n"
    assert not (app / "previous").exists()
    with pytest.raises(ReleaseError):
        manager.restore_previous_folder(3)


def test_composeのコマンドの組み立て():
    base = ["docker", "compose", "-p", "app", "--project-directory", "/srv/applab/app/current", "--env-file", "/srv/applab/env/.env"]
    assert ReleaseManager.compose_command("release") == ["timeout", "1800", *base, "up", "-d", "--build", "--remove-orphans"]
    assert ReleaseManager.compose_command("up") == ["timeout", "600", *base, "up", "-d"]
    assert ReleaseManager.compose_command("restart") == ["timeout", "600", *base, "restart"]
    assert ReleaseManager.compose_command("restart", "web") == ["timeout", "600", *base, "restart", "web"]
    assert ReleaseManager.compose_command("services") == [*base, "config", "--services"]


def test_composeは本番環境のコンテナの中で実行する(manager, docker):
    docker.compose = ExecResult(1, "error")
    assert manager.run_compose(3, "up").exit_code == 1
    assert docker.execs[-1][0] == "lab-prod-3"


def test_Dockerに頼めなければ失敗の終了コードにする(manager, docker):
    def broken(*args, **kwargs):
        raise DockerError("boom")

    docker.exec_in_container = broken
    assert manager.run_compose(3, "release").exit_code == -1


def test_サービスの一覧は今の版のcomposeから読む(manager, docker, tmp_path):
    assert manager.list_services(3) == []
    manager.place_release_content(5, 3, FULL)
    docker.compose = ExecResult(0, 'WARN[0000] The "X" variable is not set. Defaulting to a blank string.\nweb\ndb\n')
    assert manager.list_services(3) == ["web", "db"]
    docker.compose = ExecResult(1, "error")
    assert manager.list_services(3) == []
