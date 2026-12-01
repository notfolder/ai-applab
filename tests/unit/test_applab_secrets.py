"""``applab`` の秘密の読み取り（Git リポジトリの最上位の ``.env``）の単体テスト。一時フォルダに Git リポジトリを作る。"""

import os
import subprocess
import sys

import pytest

# 環境の中のコマンドのフォルダ。基盤のパッケージ applab を読み込んだあとに足す（同じ名前の applab.py があるため）
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "environment", "tools"))
import applab_secrets  # noqa: E402

NOT_IN_REPOSITORY = "Git リポジトリの中で実行してください"
NO_DOTENV = ".env がありません"
NOT_IGNORED = ".env が Git の管理から外れていません。.gitignore に .env を足してください"


def git(folder, *arguments):
    subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path):
    """Git リポジトリにした作業フォルダ。"""
    folder = tmp_path / "workspace"
    folder.mkdir()
    git(folder, "init", "-q")
    return folder


def write(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")


def read(names, folder):
    return applab_secrets.read_dotenv_secrets(names, cwd=str(folder))


def failure(names, folder):
    with pytest.raises(RuntimeError) as caught:
        read(names, folder)
    return str(caught.value)


# ---- 確かめる順番と文言 ----


def test_Gitリポジトリの外なら断る(tmp_path):
    folder = tmp_path / "plain"
    folder.mkdir()
    write(folder, ".env", "APPLAB_AI_KEY=sk-1234\n")
    assert failure(["APPLAB_AI_KEY"], folder) == NOT_IN_REPOSITORY


def test_最上位のフォルダにenvが無ければ断る(repository):
    assert failure(["APPLAB_AI_KEY"], repository) == NO_DOTENV


def test_envがGitの管理から外れていなければ断る(repository):
    write(repository, ".env", "APPLAB_AI_KEY=sk-1234\n")
    assert failure(["APPLAB_AI_KEY"], repository) == NOT_IGNORED


def test_envを無視する指定があってもGitで管理していれば外れていない扱い(repository):
    write(repository, ".env", "APPLAB_AI_KEY=sk-1234\n")
    git(repository, "add", ".env")
    write(repository, ".gitignore", ".env\n")
    assert failure(["APPLAB_AI_KEY"], repository) == NOT_IGNORED


def test_変数が無ければその名前を出して断る(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "OTHER=1\n")
    assert failure(["APPLAB_GIT_TOKEN"], repository) == ".env に APPLAB_GIT_TOKEN がありません"


def test_値が空なら無い扱いで断る(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_GIT_TOKEN=\nAPPLAB_AI_KEY=  \n")
    assert failure(["APPLAB_GIT_TOKEN"], repository) == ".env に APPLAB_GIT_TOKEN がありません"
    assert failure(["APPLAB_AI_KEY"], repository) == ".env に APPLAB_AI_KEY がありません"


def test_欠けた変数は決まった順に見て最初のものを知らせる(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "")
    names = ["APPLAB_NEW_PASSWORD", "APPLAB_CURRENT_PASSWORD"]
    assert failure(names, repository) == ".env に APPLAB_CURRENT_PASSWORD がありません"
    write(repository, ".env", "APPLAB_CURRENT_PASSWORD=old-pass-0001\n")
    assert failure(names, repository) == ".env に APPLAB_NEW_PASSWORD がありません"


def test_確かめる順番は_リポジトリ_ファイル_管理_変数(tmp_path, repository):
    # ファイルが無いことは、Git の管理より先に知らせる
    assert failure(["APPLAB_AI_KEY"], repository) == NO_DOTENV
    # 管理から外れていないことは、変数の欠けより先に知らせる
    write(repository, ".env", "")
    assert failure(["APPLAB_AI_KEY"], repository) == NOT_IGNORED


# ---- 読み取り ----


def test_最上位のenvを下のフォルダからでも読む(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_AI_KEY=sk-ai-key-1234\n")
    sub = repository / "app" / "src"
    sub.mkdir(parents=True)
    write(sub, ".env", "APPLAB_AI_KEY=other\n")
    assert read(["APPLAB_AI_KEY"], sub) == {"APPLAB_AI_KEY": "sk-ai-key-1234"}


def test_読むだけで書き換えない(repository):
    write(repository, ".gitignore", ".env\n")
    text = "# 秘密\nAPPLAB_TEMP_PASSWORD=temp-pass-0001\n"
    write(repository, ".env", text)
    before = os.stat(repository / ".env").st_mtime_ns
    read(["APPLAB_TEMP_PASSWORD"], repository)
    assert (repository / ".env").read_text(encoding="utf-8") == text
    assert os.stat(repository / ".env").st_mtime_ns == before


def test_要る変数だけを返す(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_AI_KEY=sk-1\nAPPLAB_GIT_TOKEN=glpat-2\n")
    assert read(["APPLAB_GIT_TOKEN"], repository) == {"APPLAB_GIT_TOKEN": "glpat-2"}


# ---- .env の形式 ----


def test_空の行とシャープで始まる行は読み飛ばす():
    text = "\n# APPLAB_AI_KEY=commented\n   \n  # 説明\nAPPLAB_AI_KEY=sk-1\n"
    assert applab_secrets.parse_dotenv(text) == {"APPLAB_AI_KEY": "sk-1"}


def test_名前と値の前後の空白は取り除く():
    assert applab_secrets.parse_dotenv("  APPLAB_AI_KEY  =   sk-1  \n") == {"APPLAB_AI_KEY": "sk-1"}


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ('APPLAB_AI_KEY="sk 1"', "sk 1"),
        ("APPLAB_AI_KEY='sk-1'", "sk-1"),
        ('APPLAB_AI_KEY="sk-1', '"sk-1'),
        ("APPLAB_AI_KEY='sk-1\"", "'sk-1\""),
        ('APPLAB_AI_KEY=""', ""),
    ],
)
def test_値の全体が引用符で囲まれていれば囲みを取り除く(line, value):
    assert applab_secrets.parse_dotenv(line) == {"APPLAB_AI_KEY": value}


def test_最初のイコールより後ろをすべて値とする():
    assert applab_secrets.parse_dotenv("APPLAB_NEW_PASSWORD=a=b==c\n") == {"APPLAB_NEW_PASSWORD": "a=b==c"}


def test_イコールの無い行と名前の無い行は読まない():
    assert applab_secrets.parse_dotenv("APPLAB_AI_KEY\n=value\nOK=1\n") == {"OK": "1"}


def test_引用符で囲んだ空の値は無い扱いで断る(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", 'APPLAB_AI_KEY=""\n')
    assert failure(["APPLAB_AI_KEY"], repository) == ".env に APPLAB_AI_KEY がありません"


def test_本番の秘密はAPPLAB_PRODの変数から読む(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_PROD_DB_PASSWORD='p@ss $word'\nAPPLAB_AI_KEY=k\n")
    assert applab_secrets.production_secret_name("DB_PASSWORD") == "APPLAB_PROD_DB_PASSWORD"
    assert applab_secrets.read_production_secret("DB_PASSWORD", cwd=str(repository)) == "p@ss $word"


def test_本番の秘密の変数が無ければその名前を出して断る(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_PROD_OTHER=1\n")
    with pytest.raises(RuntimeError) as caught:
        applab_secrets.read_production_secret("DB_PASSWORD", cwd=str(repository))
    assert str(caught.value) == ".env に APPLAB_PROD_DB_PASSWORD がありません"


def test_本番の秘密も読む前にGitとenvを確かめる(repository):
    with pytest.raises(RuntimeError) as caught:
        applab_secrets.read_production_secret("DB_PASSWORD", cwd=str(repository))
    assert str(caught.value) == NO_DOTENV


# ---- worktree の中で実行したとき ----


def committed(folder):
    """.gitignore に .env を書いてコミットした作業フォルダにする。"""
    write(folder, ".gitignore", ".env\n")
    git(folder, "add", ".gitignore")
    git(folder, "-c", "user.name=t", "-c", "user.email=t@t.test", "commit", "-q", "-m", "init")


def test_worktreeの中で実行しても本体の作業ツリーの最上位のenvを読む(repository, tmp_path):
    committed(repository)
    write(repository, ".env", "APPLAB_AI_KEY=sk-main-1111\n")
    worktree = tmp_path / "workspace-worktrees" / "feature-a"
    git(repository, "worktree", "add", "-q", "-b", "feature-a", str(worktree))
    write(worktree, ".env", "APPLAB_AI_KEY=sk-worktree-2222\n")
    assert read(["APPLAB_AI_KEY"], worktree) == {"APPLAB_AI_KEY": "sk-main-1111"}
    nested = worktree / "src"
    nested.mkdir()
    assert read(["APPLAB_AI_KEY"], nested) == {"APPLAB_AI_KEY": "sk-main-1111"}


def test_worktreeの中で実行して本体の作業ツリーにenvが無ければ断る(repository, tmp_path):
    committed(repository)
    worktree = tmp_path / "workspace-worktrees" / "feature-b"
    git(repository, "worktree", "add", "-q", "-b", "feature-b", str(worktree))
    write(worktree, ".env", "APPLAB_AI_KEY=sk-worktree-2222\n")
    assert failure(["APPLAB_AI_KEY"], worktree) == NO_DOTENV


def test_本番の秘密もworktreeの中から本体の作業ツリーのenvを読む(repository, tmp_path):
    committed(repository)
    write(repository, ".env", "APPLAB_PROD_DB_PASSWORD=prod-secret-3333\n")
    worktree = tmp_path / "workspace-worktrees" / "feature-c"
    git(repository, "worktree", "add", "-q", "-b", "feature-c", str(worktree))
    assert applab_secrets.read_production_secret("DB_PASSWORD", cwd=str(worktree)) == "prod-secret-3333"


# ---- 任意の秘密の読み取り ----


def test_任意の秘密はGitリポジトリの外なら無い(tmp_path):
    (tmp_path / ".env").write_text("APPLAB_GIT_TOKEN=t\n", encoding="utf-8")
    assert applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(tmp_path)) is None


def test_任意の秘密はenvが無ければ無い(repository):
    assert applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(repository)) is None


def test_任意の秘密もenvがGitの管理から外れていなければ断る(tmp_path):
    folder = tmp_path / "plain"
    folder.mkdir()
    git(folder, "init", "-q")
    write(folder, ".env", "APPLAB_GIT_TOKEN=t\n")
    with pytest.raises(RuntimeError) as caught:
        applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(folder))
    assert str(caught.value) == ".env が Git の管理から外れていません。.gitignore に .env を足してください"


def test_任意の秘密は変数が無ければ無い(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "OTHER=1\n")
    assert applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(repository)) is None


def test_任意の秘密は値が空なら無い(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_GIT_TOKEN=\n")
    assert applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(repository)) is None


def test_任意の秘密は値があればその値(repository):
    write(repository, ".gitignore", ".env\n")
    write(repository, ".env", "APPLAB_GIT_TOKEN=glpat-9876\n")
    assert applab_secrets.read_optional_dotenv_secret("APPLAB_GIT_TOKEN", str(repository)) == "glpat-9876"
