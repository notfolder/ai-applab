"""セットの配置と、新しい版の確認（10 分の覚え書き）の単体テスト。"""

import os

import pytest
from conftest import COMMIT_A, COMMIT_B, SET_NAME, SET_TOKEN, SET_URL, FakeClock, FakeGit, GitError, make_settings

from applab.services.skill_sets import SkillSetService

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


# ---- 配置 ----


def test_claudeの中身を設定フォルダへ配置し_workspaceがあっても作業フォルダには何も置かない(service, settings, git, folders):
    home, workspace = folders
    assert "workspace/README.md" in git.files
    version, first_prompt = service.apply_skill_set(settings.find_skill_set(SET_NAME), home)
    assert version == COMMIT_A
    assert first_prompt == "要件を聞き取ってください"
    assert read(home, ".claude", "skills", "demo", "SKILL.md") == "デモのスキル"
    assert sorted(os.listdir(home)) == [".claude"]
    assert os.listdir(workspace) == []
    assert not os.path.exists(os.path.join(home, "workspace"))
    assert not os.path.exists(os.path.join(home, ".claude", "workspace"))


def test_取得には設定のURLとブランチとアクセストークンを渡す(service, settings, git, folders):
    service.apply_skill_set(settings.find_skill_set(SET_NAME), folders[0])
    url, branch, token, _destination = git.clone_calls[0]
    assert (url, branch, token) == (SET_URL, "main", SET_TOKEN)


def test_ブランチとトークンの指定が無いセットは既定のブランチをトークン無しで取得する(service, settings, git, folders):
    service.apply_skill_set(settings.find_skill_set("plain"), folders[0])
    url, branch, token, _destination = git.clone_calls[0]
    assert (url, branch, token) == ("http://git.test/sets/plain.git", None, None)


def test_取得先は一時フォルダで_配置のあとに残さない(service, settings, git, folders):
    service.apply_skill_set(settings.find_skill_set(SET_NAME), folders[0])
    destination = git.clone_calls[0][3]
    assert not destination.startswith(folders[0])
    assert not destination.startswith(folders[1])
    assert not os.path.exists(destination)


def test_claudeが無いセットは配置を飛ばし最初の指示文は読む(service, settings, git, folders):
    home, workspace = folders
    git.files = {path: text for path, text in git.files.items() if not path.startswith("claude/")}
    version, first_prompt = service.apply_skill_set(settings.find_skill_set(SET_NAME), home)
    assert (version, first_prompt) == (COMMIT_A, "要件を聞き取ってください")
    assert not os.path.exists(os.path.join(home, ".claude"))
    assert os.listdir(workspace) == []


def test_最初の指示文が無いか空なら無いと返す(service, settings, git, folders):
    entry = settings.find_skill_set(SET_NAME)
    del git.files["first-prompt.md"]
    assert service.apply_skill_set(entry, folders[0])[1] is None
    git.files["first-prompt.md"] = "  \n"
    assert service.apply_skill_set(entry, folders[0])[1] is None


def test_何も入っていないセットでも版を返す(service, settings, git, folders):
    git.files = {}
    assert service.apply_skill_set(settings.find_skill_set(SET_NAME), folders[0]) == (COMMIT_A, None)
    assert os.listdir(folders[0]) == []
    assert os.listdir(folders[1]) == []


def test_すでにあるファイルは残しセットのファイルを重ねる(service, settings, git, folders):
    home, _workspace = folders
    os.makedirs(os.path.join(home, ".claude", "skills", "mine"))
    with open(os.path.join(home, ".claude", "skills", "mine", "SKILL.md"), "w", encoding="utf-8") as handle:
        handle.write("自分のスキル")
    service.apply_skill_set(settings.find_skill_set(SET_NAME), home)
    assert read(home, ".claude", "skills", "mine", "SKILL.md") == "自分のスキル"
    assert read(home, ".claude", "skills", "demo", "SKILL.md") == "デモのスキル"


def test_取得に失敗したら失敗を伝え何も配置しない(service, settings, git, folders):
    git.clone_error = GitError("git コマンドが失敗しました（終了コード 128）")
    with pytest.raises(GitError):
        service.apply_skill_set(settings.find_skill_set(SET_NAME), folders[0])
    assert os.listdir(folders[0]) == []
    assert os.listdir(folders[1]) == []


def test_配置したファイルの所有者を環境の利用者にする(service, settings, git, folders, monkeypatch):
    home, _workspace = folders
    changed = {}
    monkeypatch.setattr(os, "chown", lambda path, uid, gid, **_options: changed.__setitem__(str(path), (uid, gid)))
    service.apply_skill_set(settings.find_skill_set(SET_NAME), home)
    for path in (
        os.path.join(home, ".claude"),
        os.path.join(home, ".claude", "skills"),
        os.path.join(home, ".claude", "skills", "demo", "SKILL.md"),
    ):
        assert changed[path] == (1000, 1000)


# ---- 新しい版の確認 ----


def test_取り込んだ版と最新の版が同じなら新しい版は無い(service, git):
    assert service.check_set_update(SET_NAME, COMMIT_A) is False
    assert git.ls_remote_calls == [(SET_URL, "main", SET_TOKEN)]


def test_取り込んだ版と最新の版が違えば新しい版がある(service, git):
    git.latest = COMMIT_B
    assert service.check_set_update(SET_NAME, COMMIT_A) is True


def test_セットを選んでいない環境は新しい版があるとしない(service, git):
    git.latest = COMMIT_B
    assert service.check_set_update(None, None) is False
    assert service.check_set_update("", "") is False
    assert git.ls_remote_calls == []


def test_セットが設定ファイルから消えていれば新しい版があるとしない(service, git):
    git.latest = COMMIT_B
    assert service.check_set_update("removed-set", COMMIT_A) is False
    assert git.ls_remote_calls == []


def test_最新の版を取得できなければ新しい版があるとしない(service, git):
    git.ls_remote_error = GitError("git コマンドが失敗しました（終了コード 128）")
    assert service.check_set_update(SET_NAME, COMMIT_A) is False


def test_取得の結果は10分間覚えておきその間は取得し直さない(service, git, clock):
    assert service.check_set_update(SET_NAME, COMMIT_A) is False
    git.latest = COMMIT_B
    clock.now += TEN_MINUTES - 1
    assert service.check_set_update(SET_NAME, COMMIT_A) is False
    assert len(git.ls_remote_calls) == 1
    clock.now += 1
    assert service.check_set_update(SET_NAME, COMMIT_A) is True
    assert len(git.ls_remote_calls) == 2


def test_覚えている間も環境ごとの版と比べる(service, git):
    git.latest = COMMIT_B
    assert service.check_set_update(SET_NAME, COMMIT_A) is True
    assert service.check_set_update(SET_NAME, COMMIT_B) is False
    assert len(git.ls_remote_calls) == 1


def test_取得の失敗も10分間覚えておく(service, git, clock):
    git.ls_remote_error = GitError("取得できません")
    assert service.check_set_update(SET_NAME, COMMIT_A) is False
    git.ls_remote_error = None
    git.latest = COMMIT_B
    clock.now += TEN_MINUTES - 1
    assert service.check_set_update(SET_NAME, COMMIT_A) is False
    assert len(git.ls_remote_calls) == 1
    clock.now += 1
    assert service.check_set_update(SET_NAME, COMMIT_A) is True
    assert len(git.ls_remote_calls) == 2


def test_覚え書きはセットごとに持つ(service, git, clock):
    git.latest = COMMIT_B
    assert service.check_set_update(SET_NAME, COMMIT_A) is True
    assert service.check_set_update("plain", COMMIT_A) is True
    assert [call[0] for call in git.ls_remote_calls] == [SET_URL, "http://git.test/sets/plain.git"]
    assert git.ls_remote_calls[1] == ("http://git.test/sets/plain.git", None, None)
    clock.now += 60
    service.check_set_update(SET_NAME, COMMIT_A)
    service.check_set_update("plain", COMMIT_A)
    assert len(git.ls_remote_calls) == 2
