"""セットのリポジトリの連携ライブラリ。git コマンドの呼び出しを 1 つずつメソッドにする薄い包み。"""

import base64
import os
import re
import subprocess
from typing import Any, Callable, Optional

COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")


class GitError(Exception):
    """git コマンドの呼び出しに失敗したことを表す。"""


class GitRepositoryClient:
    """セットのリポジトリから、履歴を 1 件だけ取得し、ブランチの最新の版を確かめる。"""

    def __init__(self, runner: Optional[Callable[..., Any]] = None, timeout: int = 60) -> None:
        """git コマンドの呼び出し方を用意する。

        Args:
            runner: コマンドを実行する関数（``subprocess.run`` と同じ引数）。テストで差し替えるときに渡す。
            timeout: コマンド 1 回の制限時間（秒）。
        """
        self._runner = runner or subprocess.run
        self._timeout = timeout

    @staticmethod
    def validate_url(url: str) -> None:
        """URL が ``http://`` か ``https://`` で始まることを確かめる。

        Args:
            url: リポジトリの URL。

        Raises:
            GitError: それ以外の URL のとき。
        """
        if not isinstance(url, str) or not re.match(r"^https?://[^\s]+$", url):
            raise GitError("リポジトリの URL は http:// か https:// で始まるものにしてください")

    @staticmethod
    def _validate_branch(branch: Optional[str]) -> None:
        if branch and (branch.startswith("-") or re.search(r"[\s~^:?*\[\\]", branch)):
            raise GitError("ブランチの名前が正しくありません")

    def _environment(self, token: Optional[str]) -> dict[str, str]:
        """git に渡す環境変数を作る。許すプロトコルを限り、認証を尋ねさせず、設定ファイルを読ませない。"""
        env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": "/nonexistent",
            "GIT_ALLOW_PROTOCOL": "http:https",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "LC_ALL": "C",
        }
        if token:
            # アクセストークンは URL に埋めず、HTTP のヘッダーとして環境変数経由の設定で渡す
            basic = base64.b64encode(f"oauth2:{token}".encode("utf-8")).decode("ascii")
            env["GIT_CONFIG_COUNT"] = "1"
            env["GIT_CONFIG_KEY_0"] = "http.extraHeader"
            env["GIT_CONFIG_VALUE_0"] = f"Authorization: Basic {basic}"
        return env

    def _run(self, args: list[str], token: Optional[str]) -> str:
        try:
            completed = self._runner(
                args,
                env=self._environment(token),
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise GitError("git コマンドを実行できませんでした") from error
        if completed.returncode != 0:
            raise GitError("git コマンドが失敗しました（終了コード %d）" % completed.returncode)
        return str(completed.stdout or "")

    def clone_shallow(self, url: str, branch: Optional[str], token: Optional[str], destination: str) -> str:
        """セットを取得する（履歴は最新の 1 件だけ）。

        Args:
            url: リポジトリの URL。
            branch: 取り込むブランチ。空ならリポジトリの既定。
            token: アクセストークン。無ければ None。
            destination: 取得先のフォルダ。

        Returns:
            取り込んだコミットの識別子（英数字 40 文字）。
        """
        self.validate_url(url)
        self._validate_branch(branch)
        args = ["git", "clone", "--quiet", "--depth", "1", "--single-branch"]
        if branch:
            args += ["--branch", branch]
        args += ["--", url, destination]
        self._run(args, token)
        commit = self._run(["git", "-C", destination, "rev-parse", "HEAD"], None).strip()
        if not COMMIT_PATTERN.match(commit):
            raise GitError("取り込んだコミットの識別子を読めませんでした")
        return commit

    def ls_remote(self, url: str, branch: Optional[str], token: Optional[str]) -> str:
        """ブランチの最新のコミットの識別子を確かめる。

        Args:
            url: リポジトリの URL。
            branch: 確かめるブランチ。空ならリポジトリの既定。
            token: アクセストークン。無ければ None。

        Returns:
            最新のコミットの識別子（英数字 40 文字）。
        """
        self.validate_url(url)
        self._validate_branch(branch)
        ref = f"refs/heads/{branch}" if branch else "HEAD"
        output = self._run(["git", "ls-remote", "--", url, ref], token)
        for line in output.splitlines():
            commit = line.split("\t")[0].strip()
            if COMMIT_PATTERN.match(commit):
                return commit
        raise GitError("ブランチの最新の版を読めませんでした")
