"""セットの配置と、新しい版の確認（10 分の覚え書き）の単体テスト。"""

import os

import pytest
from conftest import COMMIT_A, COMMIT_B, SET_NAME, SET_TOKEN, SET_URL, FakeClock, FakeGit, GitError, make_settings

from applab.services.skill_sets import (
    SkillSetService,
    find_duplicate_skill_name,
    place_skill_for_agent_tools,
    validate_skill_set_repository,
)

TEN_MINUTES = 10 * 60


@pytest.fixture
def git():
    return FakeGit()


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def settings(tmp_path):
    return make_settings(
        tmp_path,
        skill_sets=[
            {"name": SET_NAME, "description": "基本のセット", "url": SET_URL, "branch": "main", "token_env": "APPLAB_TEST_SET_TOKEN"},
            {"name": "plain", "url": "http://git.test/sets/plain.git"},
        ],
    )


@pytest.fixture
def service(settings, git, clock):
    return SkillSetService(settings, git, clock=clock)


@pytest.fixture
def folders(tmp_path):
    home = tmp_path / "home"
    workspace = tmp_path / "workspace"
    home.mkdir()
    workspace.mkdir()
    return str(home), str(workspace)


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as handle:
        return handle.read()


# ---- 一覧 ----


def test_作成画面に出すセットの一覧は名前と説明とグループ(service):
    assert service.list_sets() == [
        {"name": SET_NAME, "description": "基本のセット", "group": ""},
        {"name": "plain", "description": "", "group": ""},
    ]


# ---- セットの選び方の検査 ----


@pytest.fixture
def grouped(tmp_path, git, clock):
    settings = make_settings(
        tmp_path,
        skill_sets=[
            {"name": "free-a", "url": "http://git.test/free-a.git"},
            {"name": "isdd", "url": "http://git.test/isdd.git", "group": "AI開発フロー"},
            {"name": "ai-dlc", "url": "http://git.test/ai-dlc.git", "group": "AI開発フロー"},
            {"name": "x1", "url": "http://git.test/x1.git", "group": "X"},
            {"name": "foo", "url": "http://git.test/foo.git", "group": "AI開発フロー"},
            {"name": "x2", "url": "http://git.test/x2.git", "group": "X"},
            {"name": "free-b", "url": "http://git.test/free-b.git"},
        ],
    )
    return SkillSetService(settings, git, clock=clock)


def selection_error(service, value):
    from applab.errors import DomainError

    with pytest.raises(DomainError) as raised:
        service.validate_skill_set_selection(value)
    assert raised.value.field == "set_names"
    assert raised.value.status == 400
    return raised.value.message


def test_グループのあるセットの一覧はグループを返す(grouped):
    groups = {item["name"]: item["group"] for item in grouped.list_sets()}
    assert groups["isdd"] == "AI開発フロー" and groups["free-a"] == ""
    assert [item["name"] for item in grouped.list_sets()][:3] == ["free-a", "isdd", "ai-dlc"]


@pytest.mark.parametrize("value", [None, []])
def test_セットの指定が無いかnullなら空の一覧(grouped, value):
    assert grouped.validate_skill_set_selection(value) == []


@pytest.mark.parametrize("value", ["isdd", {"name": "isdd"}, 1, ["isdd", 1], [None]])
def test_配列でないか文字列でない要素があれば断る(grouped, value):
    assert selection_error(grouped, value) == "セットの指定が正しくありません"


def test_前後の空白と空の要素と同じ名前の繰り返しを除く(grouped):
    assert grouped.validate_skill_set_selection([" free-b ", "", "  ", "free-b", "free-a"]) == ["free-a", "free-b"]


def test_無いセットの名前は指定の順で最初の1つを出す(grouped):
    assert selection_error(grouped, ["free-a", "nope", "other"]) == "そのセットはありません: nope"


def test_同じグループの2つを断る(grouped):
    assert selection_error(grouped, ["ai-dlc", "isdd"]) == "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）"


def test_同じグループの3つは設定ファイルの順に並べる(grouped):
    assert (
        selection_error(grouped, ["foo", "ai-dlc", "isdd"])
        == "isdd と ai-dlc と foo は同時に選べません（グループ: AI開発フロー）"
    )


def test_反したグループが2つならグループの順に2行(grouped):
    assert selection_error(grouped, ["x2", "x1", "ai-dlc", "isdd"]) == (
        "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）\n"
        "x1 と x2 は同時に選べません（グループ: X）"
    )


def test_無いセットは同じグループより先に断る(grouped):
    assert selection_error(grouped, ["isdd", "ai-dlc", "nope"]) == "そのセットはありません: nope"


def test_グループの無いセットはいくつでも通り_設定ファイルの順で返す(grouped):
    assert grouped.validate_skill_set_selection(["free-b", "x2", "isdd", "free-a"]) == [
        "free-a",
        "isdd",
        "x2",
        "free-b",
    ]


# ---- セットのリポジトリの形の検査 ----


def make_repository(root, entries):
    """一時フォルダにリポジトリの形を作る。値が None ならフォルダ、文字列ならファイル、("link", 先) ならリンク。"""
    os.makedirs(os.path.join(root, ".git"), exist_ok=True)
    for relative, value in entries.items():
        path = os.path.join(root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if value is None:
            os.makedirs(path, exist_ok=True)
        elif isinstance(value, tuple):
            os.symlink(value[1], path)
        else:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(value)
    return str(root)


GOOD = {"skills/b/SKILL.md": "b", "skills/a/SKILL.md": "a", "README.md": "説明"}


def test_正しい形のリポジトリはスキルの名前を並べた順で返す(tmp_path):
    assert validate_skill_set_repository(make_repository(tmp_path / "r", GOOD), "s1") == ["a", "b"]


def test_READMEが無くても正しい形(tmp_path):
    root = make_repository(tmp_path / "r", {"skills/a/SKILL.md": "a"})
    assert validate_skill_set_repository(root, "s1") == ["a"]


@pytest.mark.parametrize(
    ("extra", "name"),
    [
        ({"CLAUDE.md": "x"}, "CLAUDE.md"),
        ({"claude/settings.json": "{}"}, "claude"),
        ({".gitignore": "x"}, ".gitignore"),
        ({"first-prompt.md": "x", "workspace/README.md": "x"}, "first-prompt.md"),
    ],
)
def test_直下にskillsとREADME以外があれば最初の1つの名前を出す(tmp_path, extra, name):
    root = make_repository(tmp_path / "r", {**GOOD, **extra})
    assert validate_skill_set_repository(root, "bad") == f"セット bad に skills/ 以外のファイルがあります: {name}"


def test_skillsが無ければスキルが無い(tmp_path):
    root = make_repository(tmp_path / "r", {"README.md": "x"})
    assert validate_skill_set_repository(root, "s1") == "セット s1 にスキルがありません"


def test_skillsがファイルならスキルが無い(tmp_path):
    root = make_repository(tmp_path / "r", {"skills": "x"})
    assert validate_skill_set_repository(root, "s1") == "セット s1 にスキルがありません"


def test_skillsがシンボリックリンクならスキルが無い(tmp_path):
    target = make_repository(tmp_path / "other", {"a/SKILL.md": "a"})
    root = make_repository(tmp_path / "r", {"skills": ("link", target)})
    assert validate_skill_set_repository(root, "s1") == "セット s1 にスキルがありません"


@pytest.mark.parametrize(
    ("entries", "name"),
    [
        ({"skills/note.txt": "x"}, "note.txt"),
        ({"skills/empty": None}, "empty"),
        ({"skills/c/other.md": "x"}, "c"),
    ],
)
def test_skillsにSKILLmdを持たないものがあれば最初の1つを出す(tmp_path, entries, name):
    root = make_repository(tmp_path / "r", {**GOOD, **entries})
    assert (
        validate_skill_set_repository(root, "s1")
        == f"セット s1 の skills/ に、SKILL.md を持たないものがあります: skills/{name}"
    )


def test_skillsの中のシンボリックリンクは断る(tmp_path):
    target = make_repository(tmp_path / "other", {"SKILL.md": "x"})
    root = make_repository(tmp_path / "r", {**GOOD, "skills/linked": ("link", target)})
    assert (
        validate_skill_set_repository(root, "s1")
        == "セット s1 の skills/ に、SKILL.md を持たないものがあります: skills/linked"
    )


def test_skillsが空ならスキルが無い(tmp_path):
    root = make_repository(tmp_path / "r", {"skills": None})
    assert validate_skill_set_repository(root, "s1") == "セット s1 にスキルがありません"


# ---- スキルの名前の重複の検査 ----


def test_セットどうしの重複は前のセットと後のセットの名前を出す():
    assert (
        find_duplicate_skill_name([("guide", ["g-a"]), ("other", ["o-a"]), ("dup", ["g-a"])], ["nas-mount"])
        == "セット guide と dup に同じ名前のスキル g-a があります"
    )


def test_共通のスキルとの重複():
    assert (
        find_duplicate_skill_name([("s1", ["s1-a"]), ("common-dup", ["nas-mount"])], ["nas-mount", "platform-settings"])
        == "セット common-dup と共通のスキルに同じ名前のスキル nas-mount があります"
    )


def test_両方の重複があればセットどうしの重複を先に出す():
    assert (
        find_duplicate_skill_name([("a", ["nas-mount"]), ("b", ["x"]), ("c", ["x"])], ["nas-mount"])
        == "セット b と c に同じ名前のスキル x があります"
    )


def test_重複が無ければNone():
    assert find_duplicate_skill_name([("a", ["a-1"]), ("b", ["b-1"])], ["nas-mount"]) is None
    assert find_duplicate_skill_name([], ["nas-mount"]) is None


# ---- スキルの置き方 ----


def make_skill(root, name="demo", files=None):
    folder = os.path.join(str(root), name)
    for relative, content in (files or {"SKILL.md": "デモのスキル"}).items():
        path = os.path.join(folder, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
    return folder


def test_agentsのskillsに中身を写しclaudeのskillsから絶対パスでリンクする(tmp_path, folders):
    home, _workspace = folders
    source = make_skill(tmp_path / "src", files={"SKILL.md": "デモのスキル", "refs/a.md": "参照"})
    place_skill_for_agent_tools(source, "demo", home)
    assert read(home, ".agents", "skills", "demo", "SKILL.md") == "デモのスキル"
    assert read(home, ".agents", "skills", "demo", "refs", "a.md") == "参照"
    link = os.path.join(home, ".claude", "skills", "demo")
    assert os.path.islink(link)
    assert os.readlink(link) == "/home/node/.agents/skills/demo"
    assert os.path.exists(source)


def test_前からあるフォルダとファイルとリンクを置き換え_リンク先は消さない(tmp_path, folders):
    home, _workspace = folders
    os.makedirs(os.path.join(home, ".agents", "skills", "demo"))
    with open(os.path.join(home, ".agents", "skills", "demo", "old.md"), "w", encoding="utf-8") as handle:
        handle.write("古い")
    outside = make_skill(tmp_path / "outside", "keep")
    os.makedirs(os.path.join(home, ".claude", "skills"))
    os.symlink(outside, os.path.join(home, ".claude", "skills", "demo"))
    with open(os.path.join(home, ".agents", "skills", "other"), "w", encoding="utf-8") as handle:
        handle.write("ファイル")
    place_skill_for_agent_tools(make_skill(tmp_path / "src"), "demo", home)
    place_skill_for_agent_tools(make_skill(tmp_path / "src2", "other"), "other", home)
    assert os.listdir(os.path.join(home, ".agents", "skills", "demo")) == ["SKILL.md"]
    assert os.readlink(os.path.join(home, ".claude", "skills", "demo")) == "/home/node/.agents/skills/demo"
    assert os.path.isdir(os.path.join(home, ".agents", "skills", "other"))
    assert os.path.exists(os.path.join(outside, "SKILL.md"))


def test_ほかのスキルには触らない(tmp_path, folders):
    home, _workspace = folders
    place_skill_for_agent_tools(make_skill(tmp_path / "a", "mine"), "mine", home)
    place_skill_for_agent_tools(make_skill(tmp_path / "b", "demo"), "demo", home)
    assert sorted(os.listdir(os.path.join(home, ".agents", "skills"))) == ["demo", "mine"]
    assert sorted(os.listdir(os.path.join(home, ".claude", "skills"))) == ["demo", "mine"]


def test_中のシンボリックリンクはリンクのまま写し_gitは写さない(tmp_path, folders):
    home, _workspace = folders
    source = make_skill(tmp_path / "src", files={"SKILL.md": "x", ".git/config": "x"})
    os.symlink("/etc/passwd", os.path.join(source, "passwd"))
    place_skill_for_agent_tools(source, "demo", home)
    copied = os.path.join(home, ".agents", "skills", "demo", "passwd")
    assert os.path.islink(copied) and os.readlink(copied) == "/etc/passwd"
    assert not os.path.exists(os.path.join(home, ".agents", "skills", "demo", ".git"))


def test_置いたものの持ち主を環境の利用者にする(tmp_path, folders, monkeypatch):
    home, _workspace = folders
    changed = {}
    monkeypatch.setattr(os, "chown", lambda path, uid, gid, **_options: changed.__setitem__(str(path), (uid, gid)))
    place_skill_for_agent_tools(make_skill(tmp_path / "src"), "demo", home)
    for path in (
        os.path.join(home, ".agents"),
        os.path.join(home, ".agents", "skills"),
        os.path.join(home, ".agents", "skills", "demo"),
        os.path.join(home, ".agents", "skills", "demo", "SKILL.md"),
        os.path.join(home, ".claude"),
        os.path.join(home, ".claude", "skills"),
        os.path.join(home, ".claude", "skills", "demo"),
    ):
        assert changed[path] == (1000, 1000)


# ---- 取得と検査と配置 ----


@pytest.fixture
def three(tmp_path, git, clock):
    settings = make_settings(
        tmp_path,
        skill_sets=[
            {"name": "first", "url": "http://git.test/first.git", "branch": "main", "token_env": "APPLAB_TEST_SET_TOKEN"},
            {"name": "second", "url": "http://git.test/second.git"},
            {"name": "third", "url": "http://git.test/third.git"},
        ],
    )
    git.repositories = {
        "http://git.test/first.git": {"skills/f-a/SKILL.md": "f-a", "skills/f-b/SKILL.md": "f-b", "README.md": "x"},
        "http://git.test/second.git": {"skills/s-a/SKILL.md": "s-a"},
        "http://git.test/third.git": {"skills/t-a/SKILL.md": "t-a"},
    }
    git.versions = {"http://git.test/first.git": COMMIT_A, "http://git.test/second.git": COMMIT_B}
    return SkillSetService(settings, git, clock=clock)


def apply_error(service, names, home, common=("nas-mount",)):
    from applab.errors import DomainError

    with pytest.raises(DomainError) as raised:
        service.apply_skill_sets(names, home, list(common))
    return raised.value.message


def test_設定ファイルの順に取得して全スキルを置きセットごとの版を返す(three, git, folders):
    home, workspace = folders
    versions = three.apply_skill_sets(["third", "first", "second"], home, ["nas-mount"])
    assert versions == {"first": COMMIT_A, "second": COMMIT_B, "third": COMMIT_A}
    assert [call[0] for call in git.clone_calls] == [
        "http://git.test/first.git",
        "http://git.test/second.git",
        "http://git.test/third.git",
    ]
    assert git.clone_calls[0][1:3] == ("main", SET_TOKEN)
    assert git.clone_calls[1][1:3] == (None, None)
    assert sorted(os.listdir(os.path.join(home, ".agents", "skills"))) == ["f-a", "f-b", "s-a", "t-a"]
    assert sorted(os.listdir(os.path.join(home, ".claude", "skills"))) == ["f-a", "f-b", "s-a", "t-a"]
    assert not os.path.exists(os.path.join(home, ".agents", "skills", "README.md"))
    assert os.listdir(workspace) == []


def test_2つ目の取得に失敗したら3つ目を取得せず何も置かない(three, git, folders):
    home, _workspace = folders
    git.clone_errors = {"http://git.test/second.git": GitError("git コマンドが失敗しました（終了コード 128）")}
    assert apply_error(three, ["first", "second", "third"], home) == "セットを取得できませんでした: second"
    assert [call[0] for call in git.clone_calls] == ["http://git.test/first.git", "http://git.test/second.git"]
    assert os.listdir(home) == []


def test_形の誤りがあれば何も置かない(three, git, folders):
    home, _workspace = folders
    git.repositories["http://git.test/third.git"] = {"skills/t-a/SKILL.md": "t-a", "CLAUDE.md": "x"}
    assert (
        apply_error(three, ["first", "third"], home) == "セット third に skills/ 以外のファイルがあります: CLAUDE.md"
    )
    assert os.listdir(home) == []


def test_名前の重複があれば何も置かない(three, git, folders):
    home, _workspace = folders
    git.repositories["http://git.test/third.git"] = {"skills/f-a/SKILL.md": "x"}
    assert apply_error(three, ["first", "third"], home) == "セット first と third に同じ名前のスキル f-a があります"
    git.repositories["http://git.test/third.git"] = {"skills/nas-mount/SKILL.md": "x"}
    assert (
        apply_error(three, ["third"], home) == "セット third と共通のスキルに同じ名前のスキル nas-mount があります"
    )
    assert os.listdir(home) == []


def test_一時フォルダは成功しても失敗しても残らない(three, git, folders):
    home, _workspace = folders
    three.apply_skill_sets(["first"], home, [])
    git.clone_errors = {"http://git.test/second.git": GitError("x")}
    apply_error(three, ["first", "second"], home)
    for call in git.clone_calls:
        assert not call[3].startswith(home)
        assert not os.path.exists(call[3])


def test_設定ファイルから消えたセットは取得できなかったことにする(three, git, folders):
    assert apply_error(three, ["first", "gone"], folders[0]) == "セットを取得できませんでした: gone"


# ---- セットの名前の並べ方 ----


def test_名前の並べ方は設定ファイルの順で_消えたセットは後ろに名前の順(three):
    assert three.order_set_names(["z-gone", "third", "a-gone", "first"]) == ["first", "third", "a-gone", "z-gone"]
    assert three.order_set_names([]) == []


# ---- 新しい版の確認 ----


def test_取り込んだ版と最新の版が同じなら新しい版は無い(service, git):
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is False
    assert git.ls_remote_calls == [(SET_URL, "main", SET_TOKEN)]


def test_入れたセットの1つだけが新しければ新しい版がある(service, git):
    git.latest_by_url = {"http://git.test/sets/plain.git": COMMIT_B}
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A), ("plain", COMMIT_A)]) is True


def test_1つが取得の失敗でもう1つが新しければ新しい版がある(service, git):
    git.ls_remote_errors = {SET_URL: GitError("x")}
    git.latest_by_url = {"http://git.test/sets/plain.git": COMMIT_B}
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A), ("plain", COMMIT_A)]) is True


def test_取得の失敗だけなら新しい版があるとしない(service, git):
    git.ls_remote_error = GitError("git コマンドが失敗しました（終了コード 128）")
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A), ("plain", COMMIT_A)]) is False


def test_セットを選んでいない環境は新しい版があるとしない(service, git):
    git.latest = COMMIT_B
    assert service.check_set_updates_of_environment([]) is False
    assert git.ls_remote_calls == []


def test_pendingと設定ファイルから消えたセットは飛ばす(service, git):
    git.latest = COMMIT_B
    assert service.check_set_updates_of_environment([(SET_NAME, "pending"), ("removed-set", COMMIT_A)]) is False
    assert git.ls_remote_calls == []


def test_取得の結果は10分間覚えておきその間は取得し直さない(service, git, clock):
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is False
    git.latest = COMMIT_B
    clock.now += TEN_MINUTES - 1
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is False
    assert len(git.ls_remote_calls) == 1
    clock.now += 1
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is True
    assert len(git.ls_remote_calls) == 2


def test_覚えている間も環境ごとの版と比べる(service, git):
    git.latest = COMMIT_B
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is True
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_B)]) is False
    assert len(git.ls_remote_calls) == 1


def test_取得の失敗も10分間覚えておく(service, git, clock):
    git.ls_remote_error = GitError("取得できません")
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is False
    git.ls_remote_error = None
    git.latest = COMMIT_B
    clock.now += TEN_MINUTES - 1
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is False
    assert len(git.ls_remote_calls) == 1
    clock.now += 1
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is True
    assert len(git.ls_remote_calls) == 2


def test_覚え書きはセットの名前ごとに持つ(service, git, clock):
    git.latest = COMMIT_B
    assert service.check_set_updates_of_environment([(SET_NAME, COMMIT_A)]) is True
    assert service.check_set_updates_of_environment([("plain", COMMIT_A)]) is True
    assert [call[0] for call in git.ls_remote_calls] == [SET_URL, "http://git.test/sets/plain.git"]
    clock.now += 60
    service.check_set_updates_of_environment([(SET_NAME, COMMIT_A), ("plain", COMMIT_A)])
    assert len(git.ls_remote_calls) == 2
