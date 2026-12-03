"""セットの処理。

セットの選び方を確かめ、選んだセットを取得してリポジトリの形とスキルの名前の重複を確かめてから、環境の利用者の
スキルの置き場所（``~/.agents/skills/`` と、そこを指す ``~/.claude/skills/`` のリンク）に置き、環境に入れたセットに
新しい版があるかを答える。
"""

import logging
import os
import re
import shutil
import tempfile
import time
from typing import Any, Callable, Optional, Sequence, Union

from git_repository_client import GitError, GitRepositoryClient

from applab.config import ENVIRONMENT_UID, Settings, SkillSetEntry
from applab.errors import DomainError, invalid

logger = logging.getLogger("applab.skill_sets")

CACHE_SECONDS = 10 * 60
COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
SKILLS_FOLDER = "skills"
README_FILE = "README.md"
SKILL_FILE = "SKILL.md"
ENVIRONMENT_HOME = "/home/node"
SET_FETCH_FAILED = "セットを取得できませんでした: "


def chown_tree(path: str, uid: int = ENVIRONMENT_UID) -> None:
    """フォルダとその中身の所有者を、環境の利用者にする。"""
    try:
        os.chown(path, uid, uid)
        for root, directories, files in os.walk(path):
            for name in directories + files:
                os.chown(os.path.join(root, name), uid, uid, follow_symlinks=False)
    except PermissionError:
        logger.info("所有者を変えられませんでした（権限が無い実行環境）")


def _chown_one(path: str, uid: int = ENVIRONMENT_UID) -> None:
    """1 つのフォルダ、ファイル、リンクの所有者を、環境の利用者にする（リンク先は変えない）。"""
    try:
        os.chown(path, uid, uid, follow_symlinks=False)
    except PermissionError:
        logger.info("所有者を変えられませんでした（権限が無い実行環境）")


def validate_skill_set_repository(checkout_dir: str, set_name: str) -> Union[list[str], str]:
    """取得したセットのリポジトリの形を確かめる。

    直下は ``skills/``、``README.md``、``.git`` だけ、``skills/`` の直下は ``SKILL.md`` を持つフォルダだけで、
    フォルダが 1 つ以上あることを、この順に確かめ、最初に当たったもので止める。名前は文字列の順に並べて見る。
    ``SKILL.md`` の中身は読まない。

    Args:
        checkout_dir: 取得したリポジトリのフォルダ。
        set_name: セットの名前（文言に使う）。

    Returns:
        正しい形なら、スキルの名前の一覧（並べた順）。誤りがあれば、最初に見つけた誤りの文言。
    """
    for name in sorted(os.listdir(checkout_dir)):
        if name not in (".git", SKILLS_FOLDER, README_FILE):
            return f"セット {set_name} に skills/ 以外のファイルがあります: {name}"
    skills_dir = os.path.join(checkout_dir, SKILLS_FOLDER)
    if os.path.islink(skills_dir) or not os.path.isdir(skills_dir):
        return f"セット {set_name} にスキルがありません"
    names = sorted(os.listdir(skills_dir))
    for name in names:
        path = os.path.join(skills_dir, name)
        if os.path.islink(path) or not os.path.isdir(path) or not os.path.isfile(os.path.join(path, SKILL_FILE)):
            return f"セット {set_name} の skills/ に、SKILL.md を持たないものがあります: skills/{name}"
    if not names:
        return f"セット {set_name} にスキルがありません"
    return names


def find_duplicate_skill_name(
    skill_sets: Sequence[tuple[str, Sequence[str]]], common_skill_names: Sequence[str]
) -> Optional[str]:
    """スキルの名前の重複を、選んだセットどうし、共通のスキルとの順に確かめる。

    Args:
        skill_sets: セットの名前とスキルの名前の一覧の組（設定ファイルの順）。
        common_skill_names: 共通のスキルの名前の一覧。

    Returns:
        最初に見つけた重複の文言。重複が無ければ None。
    """
    owners: dict[str, str] = {}
    for set_name, skill_names in skill_sets:
        for skill_name in skill_names:
            if skill_name in owners:
                return f"セット {owners[skill_name]} と {set_name} に同じ名前のスキル {skill_name} があります"
        for skill_name in skill_names:
            owners.setdefault(skill_name, set_name)
    common = set(common_skill_names)
    for set_name, skill_names in skill_sets:
        for skill_name in skill_names:
            if skill_name in common:
                return f"セット {set_name} と共通のスキルに同じ名前のスキル {skill_name} があります"
    return None


def _remove_existing(path: str) -> None:
    """フォルダ、ファイル、リンクのどれでも消す。リンクはリンクそのものだけを消し、リンク先は消さない。"""
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


def place_skill_for_agent_tools(source_dir: str, skill_name: str, home_dir: str) -> None:
    """1 つのスキルを、環境の利用者の ``~/.agents/skills/<名前>/`` に置き、``~/.claude/skills/<名前>`` からリンクする。

    同じ名前のものが両方の置き場所にあれば、先に消す。フォルダの中のシンボリックリンクはリンクのまま複製し、
    ``.git`` は複製しない。リンク先は環境の中の絶対パス。作ったものの持ち主は環境の利用者にする。

    Args:
        source_dir: 置く元のスキルのフォルダ。
        skill_name: スキルの名前（フォルダの名前。``/`` を含まない）。
        home_dir: 環境の利用者のホームのフォルダ（基盤から見た場所）。
    """
    agents_skills = os.path.join(home_dir, ".agents", "skills")
    claude_skills = os.path.join(home_dir, ".claude", "skills")
    for folder in (agents_skills, claude_skills):
        os.makedirs(folder, exist_ok=True)
        _chown_one(os.path.dirname(folder))
        _chown_one(folder)
    agents_target = os.path.join(agents_skills, skill_name)
    claude_target = os.path.join(claude_skills, skill_name)
    _remove_existing(agents_target)
    _remove_existing(claude_target)
    shutil.copytree(source_dir, agents_target, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    chown_tree(agents_target)
    os.symlink(f"{ENVIRONMENT_HOME}/.agents/skills/{skill_name}", claude_target)
    _chown_one(claude_target)


def _provisioning_failure(message: str) -> DomainError:
    """環境の用意の失敗（利用者に見せる文言を持つ）を作る。"""
    error = DomainError("provisioning_failed", message, None, 500)
    error.step = "セットの取得と検査と配置"  # type: ignore[attr-defined]
    return error


class SkillSetService:
    """セットの選び方を確かめ、選んだセットを取得して検査してから環境の利用者のスキルの置き場所に置き、新しい版があるかを答える。"""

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

    def order_set_names(self, set_names: Sequence[str]) -> list[str]:
        """環境に入れたセットの名前を、表示の順に並べる。

        設定ファイルにあるセットを設定ファイルに書いた順に並べ、そのあとに設定ファイルから消えたセットを名前の順に
        並べる。

        Args:
            set_names: セットの名前の一覧。

        Returns:
            並べた名前の一覧。
        """
        known = [entry.name for entry in self._settings.skill_sets if entry.name in set_names]
        return known + sorted(name for name in set(set_names) if name not in known)

    def apply_skill_sets(
        self, set_names: Sequence[str], home_dir: str, common_skill_names: Sequence[str]
    ) -> dict[str, str]:
        """選んだセットをすべて取得し、形と名前の重複を確かめてから、スキルを環境の利用者のホームに置く。

        取得は設定ファイルの順に 1 つずつ行い、失敗したらそこで止める。続けて、セットごとのリポジトリの形の検査、
        スキルの名前の重複の検査を行う。どれかに当たったら、環境に何も置かずに用意の失敗にする。一時フォルダは
        どの場合も最後に消す。作業フォルダには何も置かない。

        Args:
            set_names: 選んだセットの名前の一覧。
            home_dir: 環境の利用者のホームのフォルダ（基盤から見た場所）。
            common_skill_names: 共通のスキルの名前の一覧。

        Returns:
            セットの名前ごとの、取り込んだコミットの識別子。

        Raises:
            DomainError: 取得の失敗、リポジトリの形の誤り、スキルの名前の重複のとき（文言を持つ用意の失敗）。
        """
        ordered = self.order_set_names(set_names)
        with tempfile.TemporaryDirectory(prefix="applab-sets-") as temporary:
            fetched: list[tuple[str, str, str]] = []
            for index, name in enumerate(ordered):
                entry = self._settings.find_skill_set(name)
                checkout = os.path.join(temporary, str(index))
                if entry is None:
                    logger.error("セットの定義が設定ファイルにありません: %s", name)
                    raise _provisioning_failure(SET_FETCH_FAILED + name)
                try:
                    version = self._git.clone_shallow(entry.url, entry.branch or None, entry.token, checkout)
                except (GitError, OSError) as error:
                    logger.error("セットを取得できませんでした: %s（%s）", name, error)
                    raise _provisioning_failure(SET_FETCH_FAILED + name) from error
                fetched.append((name, checkout, version))
            layouts: list[tuple[str, list[str]]] = []
            for name, checkout, _version in fetched:
                result = validate_skill_set_repository(checkout, name)
                if isinstance(result, str):
                    logger.info("セットのリポジトリの形の誤り: %s", result)
                    raise _provisioning_failure(result)
                layouts.append((name, result))
            duplicate = find_duplicate_skill_name(layouts, common_skill_names)
            if duplicate is not None:
                logger.info("スキルの名前の重複: %s", duplicate)
                raise _provisioning_failure(duplicate)
            for (name, checkout, _version), (_name, skill_names) in zip(fetched, layouts):
                for skill_name in skill_names:
                    place_skill_for_agent_tools(os.path.join(checkout, SKILLS_FOLDER, skill_name), skill_name, home_dir)
            return {name: version for name, _checkout, version in fetched}

    def check_set_updates_of_environment(self, skill_sets: Sequence[tuple[str, str]]) -> bool:
        """環境に入れたセットのどれかに、取り込んだ版より新しい版があるかを答える。

        版が ``pending`` のもの（取り込みが終わっていないか失敗した）と、設定ファイルから消えたものは飛ばす。
        最新の版の取得の結果（失敗を含む）は、セットの名前ごとに 10 分間覚えておき、その間は取得し直さない。
        取得に失敗したセットは新しい版があるとしない。

        Args:
            skill_sets: 環境に入れたセットの名前と、取り込んだコミットの識別子の組の一覧。

        Returns:
            1 つでも新しい版があれば True。
        """
        for set_name, set_version in skill_sets:
            if not set_version or not COMMIT_PATTERN.fullmatch(set_version):
                continue
            entry = self._settings.find_skill_set(set_name)
            if entry is None:
                continue
            latest = self._latest_version(entry)
            if latest is not None and latest != set_version:
                return True
        return False

    def _latest_version(self, entry: SkillSetEntry) -> Optional[str]:
        now = self._clock()
        cached = self._latest.get(entry.name)
        if cached is None or now - cached[0] >= CACHE_SECONDS:
            latest: Optional[str]
            try:
                latest = self._git.ls_remote(entry.url, entry.branch or None, entry.token)
            except GitError:
                logger.info("セットの最新の版を取得できませんでした: %s", entry.name)
                latest = None
            cached = (now, latest)
            self._latest[entry.name] = cached
        return cached[1]
