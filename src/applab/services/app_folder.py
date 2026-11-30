"""環境の作業フォルダと worktree のフォルダの場所と、作業フォルダの ``git`` の実行。

作業フォルダは環境の中の ``/workspace/<環境の名前>``、worktree のフォルダは ``/workspace/<環境の名前>-worktrees``。
どちらも作業フォルダの保存領域の中の、環境の番号のフォルダの下の別々のフォルダ（``app``、``worktrees``）を
マウントしたもの。作業フォルダで ``git`` を実行する処理は、すべてこのモジュールを通す。
"""

import os
from typing import Optional, Sequence

from docker_client import DockerClient, DockerError, ExecResult

from applab.config import Settings
from applab.errors import invalid

#: 環境の中の、作業フォルダと worktree のフォルダの親のフォルダ（環境の利用者は書き込めない）。
WORKSPACE_ROOT = "/workspace"
#: 作業フォルダの保存領域の、環境の番号のフォルダの中の作業フォルダの名前。
APP_FOLDER_NAME = "app"
#: 作業フォルダの保存領域の、環境の番号のフォルダの中の worktree のフォルダの名前。
WORKTREES_FOLDER_NAME = "worktrees"
#: worktree のフォルダの名前に付ける後ろの部分（claudecodeui が ``<リポジトリ名>-worktrees`` に作るため）。
WORKTREES_SUFFIX = "-worktrees"
ENVIRONMENT_USER = "node"
NOT_REPOSITORY = "作業フォルダが Git リポジトリではありません"


class AppFolder:
    """環境の作業フォルダと worktree のフォルダの場所を決め、作業フォルダの ``git`` を環境の利用者として実行する。

    Args:
        settings: 基盤の設定。
        docker: Docker の連携ライブラリ。
    """

    def __init__(self, settings: Settings, docker: DockerClient) -> None:
        self._settings = settings
        self._docker = docker

    # ---- 場所 ----

    @staticmethod
    def app_dir(environment_name: str) -> str:
        """環境の中の作業フォルダの場所（``/workspace/<環境の名前>``）。"""
        return f"{WORKSPACE_ROOT}/{environment_name}"

    @staticmethod
    def worktrees_dir(environment_name: str) -> str:
        """環境の中の worktree のフォルダの場所（``/workspace/<環境の名前>-worktrees``）。"""
        return f"{WORKSPACE_ROOT}/{environment_name}{WORKTREES_SUFFIX}"

    def host_environment_dir(self, environment_id: int) -> str:
        """基盤から見た、作業フォルダの保存領域の中の環境の番号のフォルダ。"""
        return os.path.join(self._settings.workspaces_dir, str(environment_id))

    def host_app_dir(self, environment_id: int) -> str:
        """基盤から見た作業フォルダの場所（``/volumes/workspaces/環境の番号/app``）。"""
        return os.path.join(self.host_environment_dir(environment_id), APP_FOLDER_NAME)

    def host_worktrees_dir(self, environment_id: int) -> str:
        """基盤から見た worktree のフォルダの場所（``/volumes/workspaces/環境の番号/worktrees``）。"""
        return os.path.join(self.host_environment_dir(environment_id), WORKTREES_FOLDER_NAME)

    # ---- 作業フォルダの git の実行 ----

    def run_git(
        self,
        environment_id: int,
        environment_name: str,
        args: Sequence[str],
        environment: Optional[dict[str, str]] = None,
        timeout: Optional[int] = None,
        kill_after: Optional[int] = None,
    ) -> ExecResult:
        """環境のコンテナの中で、環境の利用者として ``git -C /workspace/<環境の名前> <引数>`` を実行する。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            args: ``git`` に渡す引数。
            environment: コマンドに渡す環境変数。
            timeout: 打ち切るまでの秒数。あれば ``timeout`` のコマンドで包む。
            kill_after: 打ち切ったあと強制的に止めるまでの秒数（``timeout --kill-after``）。

        Returns:
            終了コードと出力。Docker に頼めなかったときは終了コード -1。
        """
        command = ["git", "-C", self.app_dir(environment_name), *args]
        if timeout is not None:
            prefix = ["timeout"]
            if kill_after is not None:
                prefix.append(f"--kill-after={kill_after}")
            command = [*prefix, str(timeout), *command]
        try:
            return self._docker.exec_in_container(
                self._settings.environment_container(environment_id),
                command,
                user=ENVIRONMENT_USER,
                environment=environment,
            )
        except DockerError as error:
            return ExecResult(exit_code=-1, output=f"Docker に頼めませんでした: {type(error).__name__}")

    def require_repository(self, environment_id: int, environment_name: str, field: Optional[str] = None) -> None:
        """作業フォルダが Git リポジトリの最上位であることを確かめる。

        ``git rev-parse --is-inside-work-tree`` が ``true`` を返し、``git rev-parse --show-toplevel`` が
        ``/workspace/<環境の名前>`` を返すこと。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            field: エラーに付ける入力欄の名前。

        Raises:
            DomainError: 作業フォルダが Git リポジトリの最上位でないとき。
        """
        inside = self.run_git(environment_id, environment_name, ["rev-parse", "--is-inside-work-tree"])
        if inside.exit_code != 0 or inside.output.strip() != "true":
            raise invalid(NOT_REPOSITORY, field)
        top = self.run_git(environment_id, environment_name, ["rev-parse", "--show-toplevel"])
        if top.exit_code != 0 or top.output.strip() != self.app_dir(environment_name):
            raise invalid(NOT_REPOSITORY, field)
