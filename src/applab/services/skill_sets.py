"""セットの処理。セットを取得して環境の利用者の設定フォルダに配置し、新しい版があるかを答える。"""

import logging
import os
import re
import shutil
import tempfile
import time
from typing import Any, Callable, Optional

from git_repository_client import GitError, GitRepositoryClient

from applab.config import ENVIRONMENT_UID, Settings, SkillSetEntry
from applab.errors import invalid

logger = logging.getLogger("applab.skill_sets")

CACHE_SECONDS = 10 * 60
FIRST_PROMPT_FILE = "first-prompt.md"
COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")


def chown_tree(path: str, uid: int = ENVIRONMENT_UID) -> None:
    """フォルダとその中身の所有者を、環境の利用者にする。"""
    try:
        os.chown(path, uid, uid)
        for root, directories, files in os.walk(path):
            for name in directories + files:
                os.chown(os.path.join(root, name), uid, uid, follow_symlinks=False)
    except PermissionError:
        logger.info("所有者を変えられませんでした（権限が無い実行環境）")


class SkillSetService:
    """セットを取得して環境の利用者の設定フォルダに配置し、新しい版があるかを答える。"""

    def __init__(
        self, settings: Settings, git: GitRepositoryClient, clock: Callable[[], float] = time.monotonic
    ) -> None:
        """使う部品を受け取る。

        Args:
            settings: 基盤の設定。
            git: セットのリポジトリの連携ライブラリ。
            clock: 経過時間を測る時計。テストで差し替える。
        """
        self._settings = settings
        self._git = git
        self._clock = clock
        self._latest: dict[str, tuple[float, Optional[str]]] = {}

    def list_sets(self) -> list[dict[str, Any]]:
        """作成画面に出すセットの一覧（名前、説明、グループ）を、設定ファイルに書いた順に返す。

        Returns:
            セットごとの名前、説明（無ければ空）、グループ（無ければ空）。
        """
        return [
            {"name": entry.name, "description": entry.description, "group": entry.group or ""}
            for entry in self._settings.skill_sets
        ]

    def validate_skill_set_selection(self, set_names: Any) -> list[str]:
        """環境の作成で選んだセットの指定を確かめ、設定ファイルに書いた順に並べ直して返す。

        指定が無いか ``None`` なら、セットを選ばないものとして空の一覧を返す。前後の空白を取り除き、空の要素と、
        同じ名前の 2 回目からを除く。DB は読まない。

        Args:
            set_names: 選んだセットの名前の配列（依頼の値そのまま）。

        Returns:
            選んだセットの名前の一覧（設定ファイルに書いた順）。

        Raises:
            DomainError: 指定が配列でないか文字列でない要素があるとき、設定ファイルに無いセットの名前があるとき、
                同じグループのセットを 2 つ以上選んだとき（どれも入力欄 ``set_names`` の入力の誤り）。
        """
        if set_names is None:
            set_names = []
        if not isinstance(set_names, list) or not all(isinstance(name, str) for name in set_names):
            raise invalid("セットの指定が正しくありません", "set_names")
        chosen: list[str] = []
        for name in set_names:
            name = name.strip()
            if name and name not in chosen:
                chosen.append(name)
        for name in chosen:
            if self._settings.find_skill_set(name) is None:
                raise invalid(f"そのセットはありません: {name}", "set_names")
        ordered = [entry for entry in self._settings.skill_sets if entry.name in chosen]
        groups: dict[str, list[str]] = {}
        for entry in ordered:
            if entry.group:
                groups.setdefault(entry.group, []).append(entry.name)
        lines = [
            f"{' と '.join(names)} は同時に選べません（グループ: {group}）"
            for group, names in groups.items()
            if len(names) >= 2
        ]
        if lines:
            raise invalid("\n".join(lines), "set_names")
        return [entry.name for entry in ordered]

    def apply_skill_set(self, entry: SkillSetEntry, home_dir: str) -> tuple[str, Optional[str]]:
        """セットを基盤の一時フォルダに取得し、リポジトリの中の置き方に従って利用者の設定フォルダへ複製する。

        ``claude/`` の中身を利用者の設定フォルダ（``~/.claude/``）へ配置し、``first-prompt.md`` を最初の指示文として
        読む。どちらも無ければ飛ばす。リポジトリのほかのファイルとフォルダ（作業フォルダ用のフォルダを含む）は読まず、
        作業フォルダには何も置かない。

        Args:
            entry: セットの定義。
            home_dir: 環境の利用者のホームのフォルダ（基盤から見た場所）。

        Returns:
            取り込んだコミットの識別子と、最初の指示文（無ければ None）。

        Raises:
            GitError: セットを取得できなかったとき。
        """
        with tempfile.TemporaryDirectory(prefix="applab-set-") as temporary:
            checkout = os.path.join(temporary, "set")
            version = self._git.clone_shallow(entry.url, entry.branch or None, entry.token, checkout)
            claude_source = os.path.join(checkout, "claude")
            if os.path.isdir(claude_source):
                claude_target = os.path.join(home_dir, ".claude")
                shutil.copytree(claude_source, claude_target, symlinks=True, dirs_exist_ok=True)
                chown_tree(claude_target)
            first_prompt: Optional[str] = None
            prompt_file = os.path.join(checkout, FIRST_PROMPT_FILE)
            if os.path.isfile(prompt_file):
                with open(prompt_file, encoding="utf-8") as handle:
                    first_prompt = handle.read().strip() or None
            return version, first_prompt

    def check_set_update(self, set_name: Optional[str], set_version: Optional[str]) -> bool:
        """環境が取り込んだ版より新しい版が、セットのリポジトリにあるかを答える。

        取得の結果（失敗を含む）は 10 分間覚えておき、その間は取得し直さない。取得に失敗したとき、
        セットが設定ファイルから消えているとき、セットを選んでいない環境は、新しい版があるとしない。

        Args:
            set_name: 環境が選んだセットの名前。
            set_version: 環境が取り込んだコミットの識別子。

        Returns:
            新しい版があれば True。
        """
        if not set_name or not set_version or not COMMIT_PATTERN.fullmatch(set_version):
            # 取り込みが終わっていない（失敗した）環境は、比べる版が無い
            return False
        entry = self._settings.find_skill_set(set_name)
        if entry is None:
            return False
        now = self._clock()
        cached = self._latest.get(set_name)
        if cached is None or now - cached[0] >= CACHE_SECONDS:
            latest: Optional[str]
            try:
                latest = self._git.ls_remote(entry.url, entry.branch or None, entry.token)
            except GitError:
                logger.info("セットの最新の版を取得できませんでした: %s", set_name)
                latest = None
            cached = (now, latest)
            self._latest[set_name] = cached
        return cached[1] is not None and cached[1] != set_version
