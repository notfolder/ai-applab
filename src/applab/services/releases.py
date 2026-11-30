"""リリースの中身の取り出しと、本番環境の中の docker compose。

環境の作業フォルダの Git から指定のコミットの中身を取り出して本番環境の保存領域に置き、
本番環境のコンテナの中で docker compose を動かす。Docker の操作は連携ライブラリを通す。
"""

import logging
import os
import re
import shutil
import tarfile
from dataclasses import dataclass, field
from typing import Optional, Sequence

from docker_client import DockerClient, DockerError, ExecResult

from applab.config import Settings
from applab.errors import invalid

logger = logging.getLogger("applab.releases")

ENVIRONMENT_USER = "node"
WORKSPACE_PATH = "/workspace"
APP_PATH = "/srv/applab/app/current"
ENV_FILE_PATH = "/srv/applab/env/.env"
COMPOSE_PROJECT = "app"
COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
COMMIT_PATTERN = re.compile(r"^(?!-)[A-Za-z0-9._/~^-]{1,100}$")
FULL_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
SERVICE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RELEASE_TIMEOUT_SECONDS = 1800
CHANGE_TIMEOUT_SECONDS = 600

NOT_REPOSITORY = "作業フォルダが Git リポジトリではありません"
NO_COMMIT = "そのコミットはありません"
NO_ENV_EXAMPLE = ".env.example がありません"
NO_COMPOSE_FILE = "compose のファイルがありません"


class ReleaseError(Exception):
    """リリースの中身の取り出し、展開、置き換えに失敗したことを表す。"""


@dataclass
class ReleaseCheck:
    """リリースの前の確かめの結果。

    Attributes:
        commit: 40 文字のコミット。
        missing: 本番の ``.env`` に無い項目の名前（``.env.example`` に書かれた順）。
        uncommitted: コミットしていない変更があるか。
    """

    commit: str
    missing: list[str] = field(default_factory=list)
    uncommitted: bool = False


def parse_env_example_names(content: str) -> list[str]:
    """``.env.example`` の中身から項目の名前を書かれた順に取り出す。

    空の行と ``#`` で始まる行を読み飛ばし、``=`` を含む行の ``=`` より前（前後の空白を取り除いたもの）を
    名前とする。行頭の ``export `` は取り除く。
    """
    names: list[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        name = line.split("=", 1)[0].strip()
        if name and name not in names:
            names.append(name)
    return names


class ReleaseManager:
    """環境の作業フォルダの Git から版を取り出して本番環境に置き、本番環境の中で docker compose を動かす。

    Args:
        settings: 基盤の設定。
        docker: Docker の連携ライブラリ。
    """

    def __init__(self, settings: Settings, docker: DockerClient) -> None:
        self._settings = settings
        self._docker = docker

    # ---- 場所 ----

    def app_dir(self, production_id: int) -> str:
        """リリースした版の中身のフォルダ（基盤から見た場所）。"""
        return os.path.join(self._settings.prod_state_dir, str(production_id), "app")

    def has_current(self, production_id: int) -> bool:
        """今の版の中身のフォルダがあるか。"""
        return os.path.isdir(os.path.join(self.app_dir(production_id), "current"))

    # ---- リリースの前の確かめ ----

    def _git(self, environment_id: int, *args: str) -> ExecResult:
        return self._docker.exec_in_container(
            self._settings.environment_container(environment_id),
            ["git", "-C", WORKSPACE_PATH, *args],
            user=ENVIRONMENT_USER,
        )

    def check_release_source(self, environment_id: int, commit: Optional[str], dotenv_names: set[str]) -> ReleaseCheck:
        """環境の作業フォルダの Git で、リリースする版を確かめる。

        作業フォルダが Git リポジトリの最上位か、コミットがあるか、``.env.example`` と compose のファイルが
        あるかを順に確かめ、本番の ``.env`` に無い項目の名前と、コミットしていない変更があるかを返す。

        Args:
            environment_id: 稼働中の環境の番号。
            commit: リリースするコミット。空なら ``HEAD``。
            dotenv_names: 本番の ``.env`` の項目の名前。

        Returns:
            確かめの結果。

        Raises:
            DomainError: 作業フォルダが Git リポジトリでない、コミットが無い、``.env.example`` か
                compose のファイルが無いとき。
        """
        inside = self._git(environment_id, "rev-parse", "--is-inside-work-tree")
        top = self._git(environment_id, "rev-parse", "--show-toplevel")
        if (
            inside.exit_code != 0
            or inside.output.strip() != "true"
            or top.exit_code != 0
            or top.output.strip() != WORKSPACE_PATH
        ):
            raise invalid(NOT_REPOSITORY, "commit")
        reference = (commit or "").strip() or "HEAD"
        if not COMMIT_PATTERN.match(reference):
            raise invalid(NO_COMMIT, "commit")
        resolved = self._git(environment_id, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{reference}^{{commit}}")
        full = resolved.output.strip()
        if resolved.exit_code != 0 or not FULL_COMMIT_PATTERN.match(full):
            raise invalid(NO_COMMIT, "commit")
        listing = self._git(environment_id, "ls-tree", "--name-only", full)
        if listing.exit_code != 0:
            raise invalid(NO_COMMIT, "commit")
        names = {line.strip() for line in listing.output.splitlines() if line.strip()}
        if ".env.example" not in names:
            raise invalid(NO_ENV_EXAMPLE, "commit")
        if not names.intersection(COMPOSE_FILES):
            raise invalid(NO_COMPOSE_FILE, "commit")
        example = self._git(environment_id, "show", f"{full}:.env.example")
        if example.exit_code != 0:
            raise invalid(NO_ENV_EXAMPLE, "commit")
        missing = [name for name in parse_env_example_names(example.output) if name not in dotenv_names]
        status = self._git(environment_id, "status", "--porcelain")
        uncommitted = status.exit_code == 0 and bool(status.output.strip())
        return ReleaseCheck(commit=full, missing=missing, uncommitted=uncommitted)

    # ---- 中身を置く ----

    def place_release_content(self, environment_id: int, production_id: int, commit: str) -> None:
        """指定のコミットの中身を取り出し、本番環境の保存領域で今の版と前の版を入れ替える。

        ``git archive`` の出力を ``app/incoming.tar`` に書き出し、``tarfile`` の ``data`` の扱いで
        ``app/incoming/`` に展開して tar を消す。``app/previous/`` を消し、``app/current/`` を
        ``app/previous/`` に、``app/incoming/`` を ``app/current/`` に名前を変える。

        Args:
            environment_id: 環境の番号。
            production_id: 本番環境の番号。
            commit: 40 文字のコミット。

        Raises:
            ReleaseError: 取り出し、展開、入れ替えに失敗したとき。
        """
        if not FULL_COMMIT_PATTERN.match(commit):
            raise ReleaseError("コミットの形式が正しくありません")
        app_dir = self.app_dir(production_id)
        archive = os.path.join(app_dir, "incoming.tar")
        incoming = os.path.join(app_dir, "incoming")
        try:
            os.makedirs(app_dir, exist_ok=True)
            result = self._docker.exec_to_file(
                self._settings.environment_container(environment_id),
                ["git", "archive", "--format=tar", commit],
                archive,
                user=ENVIRONMENT_USER,
                workdir=WORKSPACE_PATH,
            )
        except (DockerError, OSError) as error:
            raise ReleaseError(f"中身を取り出せませんでした: {type(error).__name__}") from error
        if result.exit_code != 0:
            self._remove(archive)
            raise ReleaseError(f"中身を取り出せませんでした（終了コード {result.exit_code}）: {result.output.strip()}")
        try:
            if os.path.isdir(incoming):
                shutil.rmtree(incoming)
            os.makedirs(incoming)
            with tarfile.open(archive) as bundle:
                for member in bundle.getmembers():
                    if member.name.startswith(("/", "\\")) or os.path.isabs(member.name):
                        raise tarfile.AbsolutePathError(member)
                bundle.extractall(incoming, filter="data")
        except (tarfile.TarError, OSError) as error:
            self._remove(archive)
            if os.path.isdir(incoming):
                shutil.rmtree(incoming, ignore_errors=True)
            raise ReleaseError(f"中身を展開できませんでした: {error}") from error
        self._remove(archive)
        try:
            current = os.path.join(app_dir, "current")
            previous = os.path.join(app_dir, "previous")
            if os.path.isdir(previous):
                shutil.rmtree(previous)
            if os.path.isdir(current):
                os.rename(current, previous)
            os.rename(incoming, current)
        except OSError as error:
            raise ReleaseError(f"版のフォルダを入れ替えられませんでした: {error}") from error

    def restore_previous_folder(self, production_id: int) -> None:
        """``app/current/`` を消し、``app/previous/`` を ``app/current/`` に名前を変える。

        Raises:
            ReleaseError: 前の版のフォルダが無いか、入れ替えに失敗したとき。
        """
        app_dir = self.app_dir(production_id)
        current = os.path.join(app_dir, "current")
        previous = os.path.join(app_dir, "previous")
        if not os.path.isdir(previous):
            raise ReleaseError("前の版のフォルダがありません")
        try:
            if os.path.isdir(current):
                shutil.rmtree(current)
            os.rename(previous, current)
        except OSError as error:
            raise ReleaseError(f"版のフォルダを入れ替えられませんでした: {error}") from error

    @staticmethod
    def _remove(path: str) -> None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass

    # ---- 本番環境の中の docker compose ----

    @staticmethod
    def compose_command(action: str, service: Optional[str] = None) -> list[str]:
        """本番環境の中で実行する docker compose のコマンドを組み立てる。

        Args:
            action: ``release``（``up -d --build --remove-orphans``）、``up``（``up -d``）、
                ``restart``（``restart [サービスの名前]``）、``services``（``config --services``）のどれか。
            service: ``restart`` のときのサービスの名前。空ならすべて。

        Returns:
            コマンドと引数。
        """
        base = ["docker", "compose", "-p", COMPOSE_PROJECT, "--project-directory", APP_PATH, "--env-file", ENV_FILE_PATH]
        if action == "release":
            return ["timeout", str(RELEASE_TIMEOUT_SECONDS), *base, "up", "-d", "--build", "--remove-orphans"]
        if action == "up":
            return ["timeout", str(CHANGE_TIMEOUT_SECONDS), *base, "up", "-d"]
        if action == "restart":
            return ["timeout", str(CHANGE_TIMEOUT_SECONDS), *base, "restart", *([service] if service else [])]
        if action == "services":
            return [*base, "config", "--services"]
        raise ValueError(f"知らない操作です: {action}")

    def run_compose(self, production_id: int, action: str, service: Optional[str] = None) -> ExecResult:
        """本番環境のコンテナの中で docker compose を実行する。

        Args:
            production_id: 本番環境の番号。
            action: ``compose_command`` の操作の名前。
            service: ``restart`` のときのサービスの名前。

        Returns:
            終了コードと出力。Docker に頼めなかったときは終了コード -1。
        """
        command = self.compose_command(action, service)
        try:
            result = self._docker.exec_in_container(self._settings.production_container(production_id), command)
        except DockerError as error:
            result = ExecResult(exit_code=-1, output=f"Docker に頼めませんでした: {type(error).__name__}")
        if result.exit_code != 0 and action != "services":
            logger.error(
                "本番環境 %d の docker compose %s が失敗しました（終了コード %d）: %s",
                production_id,
                action,
                result.exit_code,
                result.output.strip()[-2000:],
            )
        return result

    def list_services(self, production_id: int) -> Sequence[str]:
        """今の版の compose のサービスの名前の一覧を返す。今の版が無いか、読めなければ空。"""
        if not self.has_current(production_id):
            return []
        result = self.run_compose(production_id, "services")
        if result.exit_code != 0:
            return []
        return [line.strip() for line in result.output.splitlines() if SERVICE_PATTERN.match(line.strip())]
