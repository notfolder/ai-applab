"""リモートの既定のブランチへの push 済みの確かめ。

作業フォルダのリポジトリのリモート ``origin`` が接続設定の Git のホストにあることを確かめ、環境の中の ``git`` で
リモートの最新を取り込んでリモートの既定のブランチを取り直し、push 済みかを確かめる。``git`` はすべて
AppFolder を通して、環境の中で環境の利用者として実行する。
"""

import logging
import re
from typing import Any, Optional

from applab.errors import invalid
from applab.services.app_folder import AppFolder
from applab.services.git_remote import build_git_token_environment, match_git_host

logger = logging.getLogger("applab.remote_branch")

FETCH_TIMEOUT_SECONDS = 60
COMMIT_PATTERN = re.compile(r"^(?!-)[A-Za-z0-9._/~^-]{1,100}$")
FULL_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
NO_ORIGIN = "リモートのリポジトリ（origin）がありません。接続設定の Git のホストにリポジトリを作り、push してください"
WRONG_HOST = "リモートのリポジトリが、接続設定の Git のホストと違います"
CANNOT_CONNECT = "リモートのリポジトリに接続できませんでした"
NO_DEFAULT_BRANCH = "リモートの既定のブランチが分かりません。リモートのリポジトリに push してください"
NOT_PUSHED = "リモートの既定のブランチに push されていないため、本番環境を作れません"
NO_COMMIT = "そのコミットはありません"
NOT_ON_DEFAULT_BRANCH = "そのコミットはリモートの既定のブランチ（{branch}）にありません"
BRANCH_UNKNOWN_STOPPED = "環境が停止中のため分かりません"
BRANCH_UNKNOWN = "分かりません"


def _last_line(output: str) -> str:
    lines = [line.strip() for line in (output or "").splitlines() if line.strip()]
    return lines[-1][:500] if lines else ""


class RemoteBranchChecker:
    """作業フォルダのリポジトリが、接続設定の Git のホストにあるリモートの既定のブランチに push 済みかを確かめる。

    Args:
        app_folder: 作業フォルダの場所と ``git`` の実行。
    """

    def __init__(self, app_folder: AppFolder) -> None:
        self._app_folder = app_folder

    def check_pushed(
        self,
        environment_id: int,
        environment_name: str,
        git_host: Optional[str],
        git_token: Optional[str],
        require_commit: bool,
        field: Optional[str] = None,
    ) -> str:
        """push 済みかを確かめ、リモートの既定のブランチの名前を返す。

        作業フォルダが Git リポジトリの最上位であること（(3)）、リモートの最新の取り込みと既定のブランチの取り直し
        （(4)〜(7)）を順に確かめ、``require_commit`` が真ならリモートの既定のブランチに 1 つ以上コミットがあること
        （(8)）も確かめる。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            git_host: 持ち主の接続設定の Git のホスト名。
            git_token: 持ち主の接続設定のアクセストークン。
            require_commit: (8) を確かめるか（本番環境の作成で真、リリースで偽）。
            field: エラーに付ける入力欄の名前。

        Returns:
            リモートの既定のブランチの名前。

        Raises:
            DomainError: どれかの確かめに通らないとき（最初に当たった理由の文言）。
        """
        self._app_folder.require_repository(environment_id, environment_name, field)
        branch = self.fetch_remote_default_branch(environment_id, environment_name, git_host, git_token, field)
        if require_commit:
            result = self._app_folder.run_git(
                environment_id,
                environment_name,
                ["rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}^{{commit}}"],
            )
            if result.exit_code != 0 or not FULL_COMMIT_PATTERN.match(result.output.strip()):
                raise invalid(NOT_PUSHED, field)
        return branch

    def fetch_remote_default_branch(
        self,
        environment_id: int,
        environment_name: str,
        git_host: Optional[str],
        git_token: Optional[str],
        field: Optional[str] = None,
    ) -> str:
        """リモートの最新を取り込み、リモートの既定のブランチを取り直して、その名前を返す。

        ``origin`` の URL があること（(4)）、そのホストが接続設定の Git のホストと同じこと（(5)）、
        ``git fetch --prune origin`` が成功すること（(6)）、``git remote set-head origin --auto`` のあとに
        ``refs/remotes/origin/HEAD`` が ``origin/<ブランチ名>`` を指すこと（(7)）を順に確かめる。(6) と (7) の
        ``git`` には、認証を端末で尋ねさせない環境変数と、``origin`` が HTTP か HTTPS ならアクセストークンの
        ヘッダーを渡す。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            git_host: 持ち主の接続設定の Git のホスト名。
            git_token: 持ち主の接続設定のアクセストークン。
            field: エラーに付ける入力欄の名前。

        Returns:
            リモートの既定のブランチの名前。

        Raises:
            DomainError: どれかの確かめに通らないとき。
        """
        run = self._app_folder.run_git
        origin = run(environment_id, environment_name, ["remote", "get-url", "origin"])
        url = origin.output.strip() if origin.exit_code == 0 else ""
        if not url:
            raise invalid(NO_ORIGIN, field)
        if not match_git_host(url, git_host):
            raise invalid(WRONG_HOST, field)
        environment = build_git_token_environment(url, git_host, git_token)
        fetched = run(
            environment_id,
            environment_name,
            ["fetch", "--prune", "origin"],
            environment=environment,
            timeout=FETCH_TIMEOUT_SECONDS,
        )
        if fetched.exit_code != 0:
            logger.info(
                "環境 %d のリモートのリポジトリに接続できませんでした（終了コード %d）: %s",
                environment_id,
                fetched.exit_code,
                _last_line(fetched.output),
            )
            raise invalid(CANNOT_CONNECT, field)
        head = run(
            environment_id,
            environment_name,
            ["remote", "set-head", "origin", "--auto"],
            environment=environment,
            timeout=FETCH_TIMEOUT_SECONDS,
        )
        if head.exit_code != 0:
            raise invalid(NO_DEFAULT_BRANCH, field)
        branch = self._symbolic_default_branch(environment_id, environment_name)
        if branch is None:
            raise invalid(NO_DEFAULT_BRANCH, field)
        return branch

    def _symbolic_default_branch(self, environment_id: int, environment_name: str) -> Optional[str]:
        """手元の記録 ``refs/remotes/origin/HEAD`` から既定のブランチの名前を読む。無ければ None。"""
        result = self._app_folder.run_git(
            environment_id, environment_name, ["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"]
        )
        text = result.output.strip()
        if result.exit_code != 0 or not text.startswith("origin/") or len(text) == len("origin/"):
            return None
        return text[len("origin/"):]

    def resolve_commit(
        self, environment_id: int, environment_name: str, commit: Any, default_branch: str
    ) -> str:
        """リリースするコミットを 40 文字のコミットに直し、リモートの既定のブランチに含まれることを確かめる。

        コミットが空ならリモートの既定のブランチの先頭（``refs/remotes/origin/<既定のブランチ>``）にする。空でなければ
        形式（英数字と ``.``、``_``、``/``、``-``、``~``、``^`` で 1〜100 文字、先頭は ``-`` 以外）を確かめる。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            commit: リリースするコミット。空ならリモートの既定のブランチの最新。
            default_branch: リモートの既定のブランチの名前。

        Returns:
            40 文字のコミット。

        Raises:
            DomainError: 形式の違反か解決の失敗（「そのコミットはありません」）、既定のブランチに含まれないとき。
        """
        text = commit.strip() if isinstance(commit, str) else ""
        remote_branch = f"refs/remotes/origin/{default_branch}"
        if text and not COMMIT_PATTERN.match(text):
            raise invalid(NO_COMMIT, "commit")
        reference = text or remote_branch
        run = self._app_folder.run_git
        resolved = run(
            environment_id,
            environment_name,
            ["rev-parse", "--verify", "--quiet", "--end-of-options", f"{reference}^{{commit}}"],
        )
        full = resolved.output.strip()
        if resolved.exit_code != 0 or not FULL_COMMIT_PATTERN.match(full):
            raise invalid(NO_COMMIT, "commit")
        contained = run(environment_id, environment_name, ["merge-base", "--is-ancestor", full, remote_branch])
        if contained.exit_code != 0:
            raise invalid(NOT_ON_DEFAULT_BRANCH.format(branch=default_branch), "commit")
        return full

    def read_default_branch_name(
        self, environment_id: int, environment_name: str, environment_state: str
    ) -> dict[str, Optional[str]]:
        """本番環境の詳細に出すリモートの既定のブランチの名前を、手元の記録から読む（リモートには接続しない）。

        Args:
            environment_id: 環境の番号。
            environment_name: 環境の名前。
            environment_state: 組になる環境の状態。

        Returns:
            ``{"name": 既定のブランチの名前}``。分からなければ ``{"name": None, "message": 文言}``
            （環境が停止中なら「環境が停止中のため分かりません」、ほかは「分かりません」）。
        """
        if environment_state == "stopped":
            return {"name": None, "message": BRANCH_UNKNOWN_STOPPED}
        if environment_state != "running":
            return {"name": None, "message": BRANCH_UNKNOWN}
        branch = self._symbolic_default_branch(environment_id, environment_name)
        if branch is None:
            return {"name": None, "message": BRANCH_UNKNOWN}
        return {"name": branch}
