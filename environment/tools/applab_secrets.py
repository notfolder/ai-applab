"""``applab`` コマンドの秘密の読み取り。

コマンドを実行したフォルダが入っている Git リポジトリの本体の作業ツリー（worktree ではない側）の最上位の
``.env`` から、決まった名前の変数を読む。作業フォルダそのものをアプリの Git リポジトリにするので、作業フォルダの
中でも worktree の中でも、通常は作業フォルダの直下の ``.env`` を読む。
読む前に、Git リポジトリの中であること、``.env`` があること、``.env`` が Git の管理から外れていることを確かめる。
``.env`` は読むだけで書き換えない。標準ライブラリだけで書く。
"""

import os
import subprocess
from typing import Optional, Sequence

DOTENV_FILE = ".env"

AI_KEY = "APPLAB_AI_KEY"
GIT_TOKEN = "APPLAB_GIT_TOKEN"
CURRENT_PASSWORD = "APPLAB_CURRENT_PASSWORD"
NEW_PASSWORD = "APPLAB_NEW_PASSWORD"
TEMP_PASSWORD = "APPLAB_TEMP_PASSWORD"
SECRET_NAMES = (AI_KEY, GIT_TOKEN, CURRENT_PASSWORD, NEW_PASSWORD, TEMP_PASSWORD)
# 本番の秘密は APPLAB_PROD_<項目の名前>（例: 本番の項目 DB_PASSWORD は APPLAB_PROD_DB_PASSWORD）
PRODUCTION_PREFIX = "APPLAB_PROD_"

NOT_IN_REPOSITORY = "Git リポジトリの中で実行してください"
NO_DOTENV = ".env がありません"
NOT_IGNORED = ".env が Git の管理から外れていません。.gitignore に .env を足してください"
MISSING_VARIABLE = ".env に {name} がありません"


def _git(arguments: Sequence[str], cwd: str) -> Optional[subprocess.CompletedProcess]:
    try:
        return subprocess.run(
            ["git", *arguments], cwd=cwd, capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None


def parse_dotenv(text: str) -> dict[str, str]:
    """``.env`` の中身を読む。

    1 行に 1 つ ``名前=値``。空の行と ``#`` で始まる行は読み飛ばす。名前と値の前後の空白は取り除く。
    値の全体が ``"`` か ``'`` で囲まれていれば、囲みを取り除く。最初の ``=`` より後ろをすべて値とする。

    Args:
        text: ``.env`` の中身。

    Returns:
        変数の名前と値。
    """
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if name:
            values[name] = value
    return values


def _main_worktree_root(cwd: str) -> Optional[str]:
    """実行したフォルダが入っている Git リポジトリの、本体の作業ツリーの最上位のフォルダを返す。

    ``git rev-parse --show-toplevel`` が成功しなければ None。``git rev-parse --path-format=absolute
    --git-common-dir`` の答えが ``/.git`` で終わるときはその親のフォルダ、そうでないときは
    ``git rev-parse --show-toplevel`` の答えを返す。

    Args:
        cwd: コマンドを実行したフォルダ。

    Returns:
        本体の作業ツリーの最上位のフォルダ。Git リポジトリの中でなければ None。
    """
    top = _git(["rev-parse", "--show-toplevel"], cwd)
    if top is None or top.returncode != 0 or not top.stdout.strip():
        return None
    common = _git(["rev-parse", "--path-format=absolute", "--git-common-dir"], cwd)
    common_dir = common.stdout.strip() if common is not None and common.returncode == 0 else ""
    if common_dir.rstrip("/").endswith("/.git"):
        return os.path.dirname(common_dir.rstrip("/"))
    return top.stdout.strip()


def _read_dotenv_values(root: str) -> dict[str, str]:
    """最上位のフォルダの ``.env`` が Git の管理から外れていることを確かめてから、中身を読む。

    Args:
        root: 本体の作業ツリーの最上位のフォルダ（``.env`` があることは呼ぶ側が確かめる）。

    Returns:
        変数の名前と値。

    Raises:
        RuntimeError: ``.env`` が Git の管理から外れていないとき。
    """
    ignored = _git(["check-ignore", "-q", DOTENV_FILE], root)
    if ignored is None or ignored.returncode != 0:
        raise RuntimeError(NOT_IGNORED)
    with open(os.path.join(root, DOTENV_FILE), encoding="utf-8") as handle:
        return parse_dotenv(handle.read())


def read_dotenv_secrets(names: Sequence[str], cwd: Optional[str] = None) -> dict[str, str]:
    """Git リポジトリの本体の作業ツリーの最上位の ``.env`` から、操作に要る秘密を読む。

    次の順に確かめ、どこかで断ったら、その文言を持つ ``RuntimeError`` を出す。

    1. 実行したフォルダが Git リポジトリの中にある（本体の作業ツリーの最上位を求める。worktree の中で実行しても、
       本体の作業ツリーの ``.env`` を読む）
    2. 最上位のフォルダに ``.env`` がある
    3. ``.env`` が Git の管理から外れている（``git check-ignore -q .env`` が成功する）
    4. 要る変数があり、値が空でない（決まった変数の順に見て、最初に欠けたものを知らせる）

    Args:
        names: 要る変数の名前。
        cwd: コマンドを実行したフォルダ。省けば今のフォルダ。

    Returns:
        要る変数の名前と値。

    Raises:
        RuntimeError: 確かめた結果、読めないとき。
    """
    folder = cwd or os.getcwd()
    root = _main_worktree_root(folder)
    if root is None:
        raise RuntimeError(NOT_IN_REPOSITORY)
    if not os.path.isfile(os.path.join(root, DOTENV_FILE)):
        raise RuntimeError(NO_DOTENV)
    values = _read_dotenv_values(root)
    ordered = [name for name in SECRET_NAMES if name in names] + [name for name in names if name not in SECRET_NAMES]
    for name in ordered:
        if not values.get(name):
            raise RuntimeError(MISSING_VARIABLE.format(name=name))
    return {name: values[name] for name in names}


def read_optional_dotenv_secret(name: str, cwd: Optional[str] = None) -> Optional[str]:
    """任意の秘密を、Git リポジトリの本体の作業ツリーの最上位の ``.env`` から読む。

    次の順に確かめる。読めないときも断らずに None を返す。ただし ``.env`` があるのに Git の管理から外れて
    いなければ、必須の秘密の読み取りと同じ文言の ``RuntimeError`` を出す。

    1. 実行したフォルダが Git リポジトリの中にある。外なら None
    2. 最上位のフォルダに ``.env`` がある。無ければ None
    3. ``.env`` が Git の管理から外れている。外れていなければ断る
    4. 変数があり、値が空でない。無いか空なら None

    Args:
        name: 変数の名前。
        cwd: コマンドを実行したフォルダ。省けば今のフォルダ。

    Returns:
        秘密の値。無ければ None。

    Raises:
        RuntimeError: ``.env`` が Git の管理から外れていないとき。
    """
    folder = cwd or os.getcwd()
    root = _main_worktree_root(folder)
    if root is None:
        return None
    if not os.path.isfile(os.path.join(root, DOTENV_FILE)):
        return None
    value = _read_dotenv_values(root).get(name)
    return value or None


def production_secret_name(item_name: str) -> str:
    """本番の ``.env`` の項目の名前から、秘密を書く ``.env`` の変数の名前を作る。"""
    return PRODUCTION_PREFIX + item_name


def read_production_secret(item_name: str, cwd: Optional[str] = None) -> str:
    """本番の秘密を、Git リポジトリの本体の作業ツリーの最上位の ``.env`` の ``APPLAB_PROD_<項目の名前>`` から読む。

    確かめの順とエラーは ``read_dotenv_secrets`` と同じ。項目の名前の形式は基盤が確かめる。

    Args:
        item_name: 本番の ``.env`` の項目の名前。
        cwd: コマンドを実行したフォルダ。省けば今のフォルダ。

    Returns:
        秘密の値。

    Raises:
        RuntimeError: 読めないとき。
    """
    name = production_secret_name(item_name)
    return read_dotenv_secrets([name], cwd)[name]
