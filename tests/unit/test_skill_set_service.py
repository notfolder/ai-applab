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


def test_作成画面に出すセットの一覧は名前と説明(service):
    assert service.list_sets() == [
        {"name": SET_NAME, "description": "基本のセット"},
        {"name": "plain", "description": ""},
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
