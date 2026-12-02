"""単体テストと結合テストに共通の代役と fixture。

連携ライブラリ（Docker、セットのリポジトリ、NAS、claudecodeui）は、同じメソッドを持つ代役に差し替える。
本物の Docker、ネットワーク、git、NAS、claudecodeui には接続しない。
"""

import os
import shutil
from types import SimpleNamespace
from typing import Any, Callable, Optional, Sequence

import pytest
from claudecodeui_client import ClaudecodeuiError
from docker_client import ContainerSpec, DockerError, ExecResult
from fastapi.testclient import TestClient
from git_repository_client import GitError
from nas_volume_client import NasError
from sqlalchemy import select

from applab.config import Settings
from applab.database import engine_of, session_scope
from applab.main import build_services, create_app
from applab.models import Environment

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin-pass-0001"
USER_PASSWORD = "user-pass-0001"
NAS_PASSWORD = "nas-secret-pass-7788"
SET_TOKEN = "set-token-secret-5566"
SET_TOKEN_ENV = "APPLAB_TEST_SET_TOKEN"
SET_NAME = "base-set"
SET_URL = "https://git.test/sets/base.git"
BASE_URL = "http://applab.test:8080"
COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
ORIGIN_URL = "https://git.test/team/app.git"
NOT_OWNER = "この環境を操作する権限がありません"
BUSY = "ほかの操作を実行中です"

# コンテナの /tmp は、SQLite がディスクへの書き込みの完了を待つたびに数秒かかることがある。
# 共有メモリの領域に十分な空きがあれば、pytest の一時フォルダ（tmp_path）をそこに置く。
_SHARED_MEMORY = "/dev/shm"
if (
    "PYTEST_DEBUG_TEMPROOT" not in os.environ
    and os.path.isdir(_SHARED_MEMORY)
    and os.access(_SHARED_MEMORY, os.W_OK)
    and shutil.disk_usage(_SHARED_MEMORY).free >= 1024**3
):
    os.environ["PYTEST_DEBUG_TEMPROOT"] = _SHARED_MEMORY


def assert_error(response: Any, status: int, message: str, field: Any = "<見ない>") -> None:
    """API の応答が、共通のエラーの形（種類、文言、入力欄の名前）で、期待した状態と文言であることを確かめる。"""
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "message", "field"}
    assert body["message"] == message
    if field != "<見ない>":
        assert body["field"] == field


def make_archive(files: dict[str, str]) -> bytes:
    """ファイルの名前と中身から tar のバイト列を作る（git archive の出力の代わり）。"""
    import io
    import tarfile

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as bundle:
        for name, content in files.items():
            data = content.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            bundle.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeProbe:
    """公開アプリへの接続の試しの代役。起動の確認と監視の答えを決めておける。"""

    def __init__(self) -> None:
        self.startup_answers: list[bool] = []
        self.ok = True
        self.calls: list[Any] = []

    def wait_for_startup(self, targets: Sequence[tuple[str, int]], wait_seconds: float) -> bool:
        self.calls.append(("startup", list(targets), wait_seconds))
        return self.startup_answers.pop(0) if self.startup_answers else self.ok

    async def probe_all(self, targets: Sequence[tuple[str, int]]) -> list[bool]:
        self.calls.append(("probe", list(targets)))
        return [self.ok for _ in targets]


class FakeMail:
    """メールの連携ライブラリの代役。送ったメールを覚える。"""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.error: Optional[Exception] = None

    def send_message(self, to: str, subject: str, body: str) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append((to, subject, body))


class FakeClock:
    """時計と待つ関数の代役。待つと、その秒数だけ時刻が進む。"""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []
        self.on_sleep: Optional[Callable[[], None]] = None

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds
        if self.on_sleep is not None:
            self.on_sleep()


class Spawner:
    """裏の処理を実行する関数の代役。すぐに実行するか、ためておいてあとで実行する。"""

    def __init__(self) -> None:
        self.deferred = False
        self.jobs: list[Callable[[], None]] = []

    def __call__(self, job: Callable[[], None]) -> None:
        if self.deferred:
            self.jobs.append(job)
        else:
            job()

    def run_all(self) -> None:
        while self.jobs:
            self.jobs.pop(0)()


class FakeDocker:
    """Docker の連携ライブラリの代役。コンテナ、ネットワーク、SMB サーバーの中の設定を辞書で持つ。"""

    def __init__(self, samba_container: str) -> None:
        self.samba_container = samba_container
        self.calls: list[tuple[Any, ...]] = []
        self.execs: list[SimpleNamespace] = []
        self.containers: dict[str, str] = {}
        self.specs: dict[str, ContainerSpec] = {}
        self.networks: dict[str, str] = {}
        self.connections: dict[str, dict[str, list[str]]] = {}
        self.shares: dict[str, dict[str, str]] = {}
        self.smb_users: dict[str, dict[str, Any]] = {}
        self.failures: dict[str, Exception] = {}
        self.exec_hook: Optional[Callable[[str, list[str]], Optional[ExecResult]]] = None
        self.docker_status = "ok"
        self.unsaved_output = "clean"
        self.resources: dict[str, tuple[str, int]] = {}
        self.exec_to_file_hook: Optional[Callable[[str, list[str], str], ExecResult]] = None
        self.git_answers: dict[str, Any] = {
            "repository": True,
            "toplevel": None,
            "commits": {
                "HEAD": COMMIT_A,
                "main": COMMIT_A,
                "refs/remotes/origin/main": COMMIT_A,
                COMMIT_A: COMMIT_A,
                COMMIT_B: COMMIT_B,
            },
            "tree": [".env.example", "compose.yaml"],
            "env_example": "",
            "status": "",
            "clone": ExecResult(0, ""),
            "origin": ORIGIN_URL,
            "fetch": ExecResult(0, ""),
            "set_head": ExecResult(0, ""),
            "default_branch": "main",
            "on_default_branch": {COMMIT_A},
        }
        self.compose_services = ["web"]
        self.compose_exit = 0
        self.compose_commands: list[list[str]] = []
        self.archive = make_archive({"compose.yaml": "services: {}\n"})

    def _enter(self, method: str, *args: Any) -> None:
        self.calls.append((method, *args))
        error = self.failures.get(method)
        if error is not None:
            raise error

    def names(self) -> list[str]:
        """呼ばれたメソッドの名前を、呼ばれた順に返す。"""
        return [call[0] for call in self.calls]

    def create_container(self, spec: ContainerSpec) -> str:
        self._enter("create_container", spec.name)
        if spec.name in self.containers:
            raise DockerError("同じ名前のコンテナがあります")
        self.containers[spec.name] = "created"
        self.specs[spec.name] = spec
        return "id-" + spec.name

    def start_container(self, name: str) -> None:
        self._enter("start_container", name)
        if name not in self.containers:
            raise DockerError("コンテナがありません")
        self.containers[name] = "running"

    def stop_container(self, name: str, timeout: int = 10) -> None:
        self._enter("stop_container", name, timeout)
        if name in self.containers:
            self.containers[name] = "exited"

    def remove_container(self, name: str) -> None:
        self._enter("remove_container", name)
        self.containers.pop(name, None)

    def inspect_container(self, name: str) -> Optional[str]:
        self._enter("inspect_container", name)
        return self.containers.get(name)

    def create_network(self, name: str, subnet: str) -> None:
        self._enter("create_network", name, subnet)
        self.networks.setdefault(name, subnet)

    def remove_network(self, name: str) -> None:
        self._enter("remove_network", name)
        self.networks.pop(name, None)
        self.connections.pop(name, None)

    def connect_network(self, network: str, container: str, aliases: Optional[Sequence[str]] = None) -> None:
        self._enter("connect_network", network, container)
        self.connections.setdefault(network, {})[container] = list(aliases or [])

    def disconnect_network(self, network: str, container: str) -> None:
        self._enter("disconnect_network", network, container)
        self.connections.get(network, {}).pop(container, None)

    def update_container_resources(self, name: str, mem_limit: str, nano_cpus: int) -> None:
        self._enter("update_container_resources", name, mem_limit, nano_cpus)
        if name not in self.containers:
            raise DockerError("コンテナがありません")
        self.resources[name] = (mem_limit, nano_cpus)

    def exec_to_file(
        self,
        name: str,
        command: Sequence[str],
        path: str,
        user: Optional[str] = None,
        workdir: Optional[str] = None,
    ) -> ExecResult:
        command = list(command)
        self._enter("exec_to_file", name, command)
        self.execs.append(SimpleNamespace(container=name, command=command, user=user, environment={}, workdir=workdir))
        if self.exec_to_file_hook is not None:
            return self.exec_to_file_hook(name, command, path)
        with open(path, "wb") as handle:
            handle.write(self.archive)
        return ExecResult(0, "")

    def exec_in_container(
        self,
        name: str,
        command: Sequence[str],
        user: Optional[str] = None,
        environment: Optional[dict[str, str]] = None,
    ) -> ExecResult:
        command = list(command)
        self._enter("exec_in_container", name, command)
        self.execs.append(
            SimpleNamespace(container=name, command=command, user=user, environment=dict(environment or {}))
        )
        if self.exec_hook is not None:
            hooked = self.exec_hook(name, command)
            if hooked is not None:
                return hooked
        if name == self.samba_container:
            return self._samba(command, dict(environment or {}))
        if name not in self.containers:
            raise DockerError("コンテナがありません")
        if self._strip_timeout(command)[:1] == ["git"]:
            return self._git(self._strip_timeout(command))
        if "compose" in command:
            if command[-2:] == ["config", "--services"]:
                return ExecResult(0, "".join(service + "\n" for service in self.compose_services))
            self.compose_commands.append(command)
            return ExecResult(self.compose_exit, "")
        if command[0] == "cat":
            return ExecResult(0, self.docker_status + "\n")
        return ExecResult(0, self.unsaved_output + "\n")

    @staticmethod
    def _strip_timeout(command: list[str]) -> list[str]:
        """``timeout [--kill-after=N] 秒数`` で包んだコマンドから、中のコマンドを取り出す。"""
        if command[:1] != ["timeout"]:
            return command
        rest = command[1:]
        while rest and rest[0].startswith("--"):
            rest = rest[1:]
        return rest[1:]

    def git_args(self) -> list[tuple[Optional[str], list[str]]]:
        """環境の中で実行した git の、作業の場所（``-C`` の値）と引数の一覧を返す。"""
        found = []
        for entry in self.execs:
            command = self._strip_timeout(entry.command)
            if command[:1] == ["git"]:
                if command[1:2] == ["-C"]:
                    found.append((command[2], command[3:]))
                else:
                    found.append((None, command[1:]))
        return found

    def _git(self, command: list[str]) -> ExecResult:
        """環境の中の git の代役。作業フォルダは Git リポジトリで、決めておいた答えを返す。"""
        workdir: Optional[str] = None
        args = command[1:]
        if args[:1] == ["-C"]:
            workdir, args = args[1], args[2:]
        answers = self.git_answers
        if args[:1] == ["clone"]:
            return answers["clone"]
        if args == ["rev-parse", "--is-inside-work-tree"]:
            return ExecResult(0, "true\n") if answers["repository"] else ExecResult(128, "fatal: not a git repository\n")
        if args == ["rev-parse", "--show-toplevel"]:
            top = answers["toplevel"] or workdir or "/workspace"
            return ExecResult(0, top + "\n") if answers["repository"] else ExecResult(128, "")
        if args == ["remote", "get-url", "origin"]:
            origin = answers["origin"]
            return ExecResult(0, origin + "\n") if origin else ExecResult(2, "error: No such remote 'origin'\n")
        if args[:2] == ["fetch", "--prune"]:
            return answers["fetch"]
        if args[:3] == ["remote", "set-head", "origin"]:
            return answers["set_head"]
        if args[:3] == ["symbolic-ref", "--quiet", "--short"]:
            branch = answers["default_branch"]
            return ExecResult(0, f"origin/{branch}\n") if branch else ExecResult(1, "")
        if args[:2] == ["merge-base", "--is-ancestor"]:
            return ExecResult(0, "") if args[2] in answers["on_default_branch"] else ExecResult(1, "")
        if args[:4] == ["rev-parse", "--verify", "--quiet", "--end-of-options"]:
            reference = args[4].removesuffix("^{commit}")
            commit = answers["commits"].get(reference)
            return ExecResult(0, commit + "\n") if commit else ExecResult(1, "")
        if args[:3] == ["rev-parse", "--verify", "--quiet"]:
            reference = args[3].removesuffix("^{commit}")
            commit = answers["commits"].get(reference)
            return ExecResult(0, commit + "\n") if commit else ExecResult(1, "")
        if args[:2] == ["ls-tree", "--name-only"]:
            return ExecResult(0, "".join(name + "\n" for name in answers["tree"]))
        if args[:1] == ["show"]:
            return ExecResult(0, answers["env_example"])
        if args == ["status", "--porcelain"]:
            return ExecResult(0, answers["status"])
        return ExecResult(0, "")

    def _samba(self, command: list[str], environment: dict[str, str]) -> ExecResult:
        if command[:2] == ["net", "conf"]:
            action, rest = command[2], command[3:]
            if action == "listshares":
                return ExecResult(0, "".join(name + "\n" for name in self.shares))
            if action == "addshare":
                if rest[0] in self.shares:
                    return ExecResult(1, "share exists")
                self.shares[rest[0]] = {"path": rest[1]}
                return ExecResult(0, "")
            if action == "delshare":
                return ExecResult(0, "") if self.shares.pop(rest[0], None) is not None else ExecResult(1, "no share")
            if action == "setparm":
                if rest[0] not in self.shares:
                    return ExecResult(1, "no share")
                self.shares[rest[0]][rest[1]] = rest[2]
                return ExecResult(0, "")
        if command[0] == "smbpasswd":
            username = command[-1]
            if username not in self.smb_users:
                return ExecResult(1, "no user")
            self.smb_users[username]["enabled"] = command[1] == "-e"
            return ExecResult(0, "")
        if command[0] == "sh":
            username = command[-1]
            entry = self.smb_users.setdefault(username, {"password": None, "enabled": True})
            if "SMB_PASSWORD" in environment:
                entry["password"] = environment["SMB_PASSWORD"]
                entry["enabled"] = True
            return ExecResult(0, "")
        return ExecResult(0, "")

    def samba_execs(self) -> list[SimpleNamespace]:
        """SMB サーバーのコンテナの中で実行したコマンドを返す。"""
        return [entry for entry in self.execs if entry.container == self.samba_container]


class FakeGit:
    """セットのリポジトリの連携ライブラリの代役。取得先のフォルダに、決めておいたファイルを書く。

    ``files`` と ``version`` と ``latest`` と ``clone_error`` と ``ls_remote_error`` はどの URL にも使う既定。
    ``repositories``、``versions``、``latest_by_url``、``clone_errors``、``ls_remote_errors`` に URL ごとの値を
    入れると、その URL ではそちらを使う。
    """

    def __init__(self) -> None:
        self.files: dict[str, str] = {
            "skills/demo/SKILL.md": "デモのスキル",
            "README.md": "セットの説明",
        }
        self.version = COMMIT_A
        self.latest = COMMIT_A
        self.clone_error: Optional[Exception] = None
        self.ls_remote_error: Optional[Exception] = None
        self.repositories: dict[str, dict[str, str]] = {}
        self.versions: dict[str, str] = {}
        self.latest_by_url: dict[str, str] = {}
        self.clone_errors: dict[str, Exception] = {}
        self.ls_remote_errors: dict[str, Exception] = {}
        self.clone_calls: list[tuple[Any, ...]] = []
        self.ls_remote_calls: list[tuple[Any, ...]] = []

    def clone_shallow(self, url: str, branch: Optional[str], token: Optional[str], destination: str) -> str:
        self.clone_calls.append((url, branch, token, destination))
        error = self.clone_errors.get(url) or self.clone_error
        if error is not None:
            raise error
        os.makedirs(os.path.join(destination, ".git"), exist_ok=True)
        for relative, content in self.repositories.get(url, self.files).items():
            path = os.path.join(destination, relative)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
        return self.versions.get(url, self.version)

    def ls_remote(self, url: str, branch: Optional[str], token: Optional[str]) -> str:
        self.ls_remote_calls.append((url, branch, token))
        error = self.ls_remote_errors.get(url) or self.ls_remote_error
        if error is not None:
            raise error
        return self.latest_by_url.get(url, self.latest)


class FakeNas:
    """NAS の連携ライブラリの代役。保存領域を辞書で持ち、接続できるかの答えを決めておける。"""

    def __init__(self) -> None:
        self.volumes: dict[str, str] = {}
        self.calls: list[tuple[Any, ...]] = []
        self.reachable = True
        self.create_error: Optional[Exception] = None
        self.remove_error: Optional[Exception] = None

    def create_volume(self, name: str, relative_path: str) -> None:
        self.calls.append(("create_volume", name, relative_path))
        if self.create_error is not None:
            raise self.create_error
        self.volumes[name] = relative_path

    def remove_volume(self, name: str) -> None:
        self.calls.append(("remove_volume", name))
        if self.remove_error is not None:
            raise self.remove_error
        self.volumes.pop(name, None)

    def probe_volume(self, name: str) -> bool:
        self.calls.append(("probe_volume", name))
        return self.reachable and name in self.volumes


class FakeClaudecodeui:
    """claudecodeui の連携ライブラリの代役。URL を受けて自分自身を返す関数としても使う。

    登録した利用者は、接続先の URL（環境）ごとに別に持つ。
    """

    def __init__(self) -> None:
        self.urls: list[str] = []
        self.models: list[Any] = []
        self.calls: list[tuple[Any, ...]] = []
        self.users_by_url: dict[str, dict[str, str]] = {}
        self.preferences_by_url: dict[str, dict[str, Any]] = {}
        self.down = False
        self.down_times = 0
        self.errors: dict[str, Exception] = {}
        self.ui_token = "ui-screen-token-3344"
        self.api_key = "ck_api_key_secret_9911"
        self.session_id = "session-0001"

    def __call__(self, url: str) -> "FakeClaudecodeui":
        self.urls.append(url)
        return self

    @property
    def users(self) -> dict[str, str]:
        """最後に接続した環境の claudecodeui に登録してある利用者とパスワード。"""
        return self.users_by_url.setdefault(self.urls[-1] if self.urls else "", {})

    def _enter(self, method: str, *args: Any) -> None:
        self.calls.append((method, *args))
        error = self.errors.get(method)
        if error is not None:
            raise error

    def names(self) -> list[str]:
        return [call[0] for call in self.calls]

    def get_auth_status(self) -> dict[str, Any]:
        self._enter("get_auth_status")
        if self.down:
            raise ClaudecodeuiError("claudecodeui に接続できません")
        if self.down_times > 0:
            self.down_times -= 1
            raise ClaudecodeuiError("claudecodeui に接続できません")
        return {"needsSetup": not self.users, "isAuthenticated": False}

    def register_user(self, username: str, password: str) -> str:
        self._enter("register_user", username, password)
        self.users[username] = password
        return self.ui_token

    def login(self, username: str, password: str) -> str:
        self._enter("login", username, password)
        if self.users.get(username) != password:
            raise ClaudecodeuiError("claudecodeui がエラーを返しました（401）")
        return self.ui_token

    def create_api_key(self, token: str, key_name: str) -> str:
        self._enter("create_api_key", token, key_name)
        return self.api_key

    def complete_onboarding(self, token: str) -> None:
        self._enter("complete_onboarding", token)

    def create_project(self, token: str, path: str, display_name: str) -> dict[str, Any]:
        self._enter("create_project", token, path, display_name)
        return {"projectId": "project-" + display_name, "path": path, "displayName": display_name}

    @property
    def preferences(self) -> dict[str, Any]:
        """最後に接続した環境の claudecodeui の利用者の設定。"""
        return self.preferences_by_url.setdefault(self.urls[-1] if self.urls else "", {})

    def get_user_preferences(self, token: str) -> dict[str, Any]:
        self._enter("get_user_preferences", token)
        return dict(self.preferences)

    def update_user_preferences(self, token: str, changes: dict[str, Any]) -> None:
        self._enter("update_user_preferences", token, changes)
        self.preferences.update(changes)

    def start_conversation(
        self,
        api_key: str,
        project_path: str,
        message: str,
        permission_mode: str = "plan",
        timeout: float = 120.0,
        model: Any = None,
    ) -> str:
        self.models.append(model)
        self._enter("start_conversation", api_key, project_path, message, permission_mode, timeout)
        return self.session_id


def make_settings(tmp_path: Any, **overrides: Any) -> Settings:
    """一時フォルダだけを使う設定を作る。設定ファイルは無い場所を指す。"""
    common_skills = tmp_path / "common-skills"
    (common_skills / "platform-guide").mkdir(parents=True, exist_ok=True)
    (common_skills / "platform-guide" / "SKILL.md").write_text("基盤の使い方", encoding="utf-8")
    values: dict[str, Any] = {
        "settings_file": str(tmp_path / "no-settings.yaml"),
        "data_dir": str(tmp_path / "data"),
        "workspaces_dir": str(tmp_path / "workspaces"),
        "env_state_dir": str(tmp_path / "env-state"),
        "prod_state_dir": str(tmp_path / "prod-state"),
        "common_skills_dir": str(common_skills),
        "frontend_dir": str(tmp_path / "frontend-dist"),
        "public_host": "applab.test",
        "public_port": 8080,
        "app_port_start": 20000,
        "app_port_end": 20009,
        "env_port_start": 21000,
        "env_port_end": 21009,
        "env_subnet_base": "10.210.0.0/16",
        "tls_enabled": False,
        "stack_name": "applab",
        "initial_admin_username": ADMIN_USERNAME,
        "initial_admin_password": ADMIN_PASSWORD,
        "nas_host": "nas.test",
        "nas_share": "department",
        "nas_username": "nas-common-user",
        "nas_password": NAS_PASSWORD,
        "nas_domain": "",
        "nas_app_folder": "apps",
        "smtp_host": "mail.test",
        "mail_from": "noreply@example.test",
        "announcements": ["12/5 はメンテナンスのため停止します"],
        "skill_sets": [
            {
                "name": SET_NAME,
                "description": "基本のセット",
                "url": SET_URL,
                "branch": "main",
                "token_env": SET_TOKEN_ENV,
            }
        ],
    }
    values.update(overrides)
    return Settings(**values)


class Platform:
    """代役を組み込んだ基盤の一式。テストから、代役と業務の処理と API のクライアントを取り出す。"""

    def __init__(self, tmp_path: Any, **settings_overrides: Any) -> None:
        self.settings = make_settings(tmp_path, **settings_overrides)
        self.docker = FakeDocker(self.settings.container_name("samba"))
        self.git = FakeGit()
        self.nas = FakeNas()
        self.ui = FakeClaudecodeui()
        self.clock = FakeClock()
        self.spawner = Spawner()
        self.probe = FakeProbe()
        self.mail = FakeMail()
        self.services = self.rebuild()
        self._app: Any = None
        self._main_client: Optional[TestClient] = None

    def rebuild(self) -> SimpleNamespace:
        """同じ保存領域と同じ代役で、業務の処理の一式を組み立て直す（基盤の再起動に当たる）。"""
        self.services = build_services(
            self.settings,
            docker=self.docker,
            git=self.git,
            nas=self.nas,
            claudecodeui=self.ui,
            spawn=self.spawner,
            sleep=self.clock.sleep,
            clock=self.clock,
            probe=self.probe,
            mail=self.mail,
            retry_wait=0,
            relay_port=0,
            monitor_interval=3600,
        )
        return self.services

    # ---- 業務の処理を直接呼ぶ ----

    def add_user(self, username: str, password: str = USER_PASSWORD, admin: bool = False, ai: bool = True) -> int:
        """利用者を登録し、既定では AI の接続方式も選んでおく。利用者の番号を返す。"""
        user = self.services.users.register(username, username + " さん", password, admin)
        if ai:
            self.services.connection_settings.save(user["id"], {"ai_mode": "subscription"})
        return int(user["id"])

    def create_environment(self, user_id: int, name: str = "dev-env", set_names: Any = None) -> int:
        """環境を作り、環境の番号を返す。セットの名前は 1 つなら文字列で渡してもよい。"""
        if isinstance(set_names, str):
            set_names = [set_names]
        return int(self.services.environments.create_environment(user_id, name, set_names)["id"])

    def row(self, environment_id: int) -> Optional[dict[str, Any]]:
        """環境の行を、カラムの名前と値の辞書で返す。無ければ None。"""
        with session_scope(self.services.sessions) as db:
            environment = db.scalar(select(Environment).where(Environment.id == environment_id))
            if environment is None:
                return None
            return {column.name: getattr(environment, column.name) for column in Environment.__table__.columns}

    def set_row(self, environment_id: int, **values: Any) -> None:
        """環境の行のカラムを直接書き換える（テストの前提を作るため）。"""
        with session_scope(self.services.sessions) as db:
            environment = db.get(Environment, environment_id)
            for key, value in values.items():
                setattr(environment, key, value)

    def container(self, environment_id: int) -> str:
        return self.settings.environment_container(environment_id)

    def network(self, environment_id: int) -> str:
        return self.settings.environment_network(environment_id)

    # ---- API を呼ぶ ----

    @property
    def app(self) -> Any:
        """FastAPI のアプリケーション。初めて使うときに起動時の初期化（最初の管理者の作成など）を行う。"""
        if self._app is None:
            self._app = create_app(services=self.services)
            self._main_client = TestClient(self._app)
            self._main_client.__enter__()
        return self._app

    def client(self) -> TestClient:
        """ログインしていないクライアントを返す。"""
        return TestClient(self.app)

    def login(self, username: str, password: str = USER_PASSWORD) -> TestClient:
        """ログインしたクライアントを返す。"""
        client = self.client()
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return client

    def admin(self) -> TestClient:
        """最初の管理者でログインしたクライアントを返す。"""
        return self.login(ADMIN_USERNAME, ADMIN_PASSWORD)

    def api_user(self, username: str, ai: bool = True) -> TestClient:
        """管理者が API で登録した利用者でログインしたクライアントを返す。"""
        response = self.admin().post(
            "/api/users", json={"username": username, "display_name": username + " さん", "password": USER_PASSWORD}
        )
        assert response.status_code == 200, response.text
        client = self.login(username)
        if ai:
            saved = client.put("/api/connection-settings", json={"ai_mode": "subscription"})
            assert saved.status_code == 200, saved.text
        return client

    def wait_for_mail(self, count: int = 1, seconds: float = 5.0) -> list[tuple[str, str, str]]:
        """通知のメールが count 通以上届くまで待つ（基盤のイベントループの上で送られるため）。"""
        import time as real_time

        deadline = real_time.monotonic() + seconds
        while len(self.mail.sent) < count and real_time.monotonic() < deadline:
            real_time.sleep(0.02)
        return self.mail.sent

    def close(self) -> None:
        if self._main_client is not None:
            self._main_client.__exit__(None, None, None)
        engine_of(self.services.sessions).dispose()


@pytest.fixture(autouse=True)
def _set_token_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """セットのアクセストークンを、設定が指す環境変数に入れておく。"""
    monkeypatch.setenv(SET_TOKEN_ENV, SET_TOKEN)
    monkeypatch.delenv("SETTINGS_FILE", raising=False)


@pytest.fixture
def make_platform(tmp_path: Any) -> Any:
    """設定の値を変えた基盤の一式を作る関数を返す。"""
    created: list[Platform] = []

    def factory(**settings_overrides: Any) -> Platform:
        platform = Platform(tmp_path, **settings_overrides)
        created.append(platform)
        return platform

    yield factory
    for platform in created:
        platform.close()


@pytest.fixture
def platform(make_platform: Any) -> Platform:
    """既定の設定の基盤の一式。"""
    result: Platform = make_platform()
    return result


__all__ = [
    "ADMIN_PASSWORD",
    "ADMIN_USERNAME",
    "BASE_URL",
    "BUSY",
    "COMMIT_A",
    "COMMIT_B",
    "ClaudecodeuiError",
    "DockerError",
    "ExecResult",
    "FakeClaudecodeui",
    "FakeClock",
    "FakeDocker",
    "FakeGit",
    "FakeMail",
    "FakeProbe",
    "FakeNas",
    "GitError",
    "NAS_PASSWORD",
    "NOT_OWNER",
    "ORIGIN_URL",
    "NasError",
    "Platform",
    "SET_NAME",
    "SET_TOKEN",
    "SET_TOKEN_ENV",
    "SET_URL",
    "Spawner",
    "USER_PASSWORD",
    "assert_error",
    "make_archive",
    "make_settings",
]
