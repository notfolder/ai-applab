"""環境の用意の実行（作成、再開、作り直しに共通）の分岐の単体テスト。連携ライブラリは代役を使う。"""

import json
import os

import pytest
from conftest import (
    COMMIT_A,
    NAS_PASSWORD,
    SET_NAME,
    SET_TOKEN,
    SET_URL,
    ClaudecodeuiError,
    DockerError,
    ExecResult,
    GitError,
    NasError,
)

START_FAILED = "環境を起動できませんでした"
SET_FAILED = f"セットを取得できませんでした: {SET_NAME}"


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


def home_of(platform, environment_id):
    return os.path.join(platform.settings.env_state_dir, str(environment_id), "home")


def workspace_of(platform, environment_id):
    """作業フォルダの保存領域の中の、環境の番号のフォルダ（基盤から見た場所）。"""
    return os.path.join(platform.settings.workspaces_dir, str(environment_id))


def app_of(platform, environment_id):
    """作業フォルダ（基盤から見た場所）。"""
    return os.path.join(workspace_of(platform, environment_id), "app")


def worktrees_of(platform, environment_id):
    """worktree のフォルダ（基盤から見た場所）。"""
    return os.path.join(workspace_of(platform, environment_id), "worktrees")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def warnings_of(platform, environment_id):
    row = platform.row(environment_id)
    return (row["warning_nas"], row["warning_docker"])


def set_rows(platform, environment_id):
    from sqlalchemy import select

    from applab.database import session_scope
    from applab.models import EnvironmentSkillSet

    with session_scope(platform.services.sessions) as db:
        rows = db.scalars(select(EnvironmentSkillSet).where(EnvironmentSkillSet.environment_id == environment_id))
        return sorted((row.set_name, row.set_version) for row in rows)


def add_mount(platform, environment_id, name="team", read_only=False):
    """NAS のマウントを足す（環境の作り直しが続けて実行される）。"""
    platform.services.nas_mounts.add_mount(environment_id, name, f"/mnt/nas/{name}", read_only)


# ---- 初回の作成（セットを選ばない） ----


def test_初回の作成で保存領域にその環境のフォルダを作る(platform, owner):
    environment_id = platform.create_environment(owner)
    assert os.path.isdir(app_of(platform, environment_id))
    assert os.path.isdir(worktrees_of(platform, environment_id))
    assert os.listdir(app_of(platform, environment_id)) == []
    assert os.listdir(worktrees_of(platform, environment_id)) == []
    assert os.path.isdir(home_of(platform, environment_id))
    assert os.path.isdir(os.path.join(platform.settings.env_state_dir, str(environment_id), "docker"))


def test_環境専用のネットワークを作りCaddyと基盤をつなぐ(platform, owner):
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    assert platform.docker.networks[platform.network(first)] == "10.210.0.0/28"
    assert platform.docker.networks[platform.network(second)] == "10.210.0.16/28"
    assert platform.docker.connections[platform.network(first)] == {"applab-caddy": [], "applab-applab": ["applab"]}


def test_SMBサーバーに持ち主のユーザー名と環境の名前の共有を足す(platform, owner):
    environment_id = platform.create_environment(owner, "dev-env")
    share = platform.docker.shares["taro-dev-env"]
    assert share["path"] == f"/workspaces/{environment_id}/app"
    assert share["valid users"] == "taro"
    assert share["write list"] == "taro"
    assert share["force user"] == "node"


def test_共通のスキルをagentsのskillsに置きclaudeのskillsからリンクする(platform, owner):
    environment_id = platform.create_environment(owner)
    home = home_of(platform, environment_id)
    assert read(os.path.join(home, ".agents", "skills", "platform-guide", "SKILL.md")) == "基盤の使い方"
    link = os.path.join(home, ".claude", "skills", "platform-guide")
    assert os.path.islink(link)
    assert os.readlink(link) == "/home/node/.agents/skills/platform-guide"
    assert not os.path.exists(os.path.join(home, ".claude", "CLAUDE.md"))


def test_権限の扱いの既定を設定の値で書く(platform, owner):
    environment_id = platform.create_environment(owner)
    settings = json.loads(read(os.path.join(home_of(platform, environment_id), ".claude", "settings.json")))
    assert settings == {"permissions": {"defaultMode": "auto"}}


def test_権限の扱いの既定は設定で変えられる(make_platform):
    platform = make_platform(default_permission_mode="plan")
    environment_id = platform.create_environment(platform.add_user("taro"))
    settings = json.loads(read(os.path.join(home_of(platform, environment_id), ".claude", "settings.json")))
    assert settings["permissions"]["defaultMode"] == "plan"


def test_コンテナは特権を与え上限と再起動の方針を付けて起動する(platform, owner):
    environment_id = platform.create_environment(owner)
    spec = platform.docker.specs[platform.container(environment_id)]
    assert spec.image == platform.settings.environment_image
    assert spec.name == platform.container(environment_id)
    assert spec.privileged is True
    assert spec.mem_limit == "4g"
    assert spec.nano_cpus == 2_000_000_000
    assert spec.restart_policy == "unless-stopped"
    assert spec.network == platform.network(environment_id)
    assert platform.docker.containers[spec.name] == "running"


def test_メモリとCPUの上限は設定の値(make_platform):
    platform = make_platform(environment_memory="8g", environment_cpus=1.5)
    environment_id = platform.create_environment(platform.add_user("taro"))
    spec = platform.docker.specs[platform.container(environment_id)]
    assert (spec.mem_limit, spec.nano_cpus) == ("8g", 1_500_000_000)


def test_コンテナにはその環境のフォルダだけをマウントしDockerのソケットは渡さない(platform, owner):
    platform.create_environment(owner, "env-1")
    environment_id = platform.create_environment(owner, "env-2")
    mounts = platform.docker.specs[platform.container(environment_id)].mounts
    by_target = {mount["Target"]: mount for mount in mounts}
    assert set(by_target) == {"/workspace/env-2", "/workspace/env-2-worktrees", "/home/node", "/var/lib/docker"}
    assert by_target["/workspace/env-2"]["Source"] == platform.settings.workspaces_volume
    assert by_target["/workspace/env-2"]["VolumeOptions"]["Subpath"] == f"{environment_id}/app"
    assert by_target["/workspace/env-2-worktrees"]["Source"] == platform.settings.workspaces_volume
    assert by_target["/workspace/env-2-worktrees"]["VolumeOptions"]["Subpath"] == f"{environment_id}/worktrees"
    assert by_target["/home/node"]["Source"] == platform.settings.env_state_volume
    assert by_target["/home/node"]["VolumeOptions"]["Subpath"] == f"{environment_id}/home"
    assert by_target["/var/lib/docker"]["Source"] == platform.settings.env_state_volume
    assert by_target["/var/lib/docker"]["VolumeOptions"]["Subpath"] == f"{environment_id}/docker"
    assert "docker.sock" not in repr(mounts)
    assert all(mount["Type"] == "volume" for mount in mounts)


def test_環境変数で基盤のURLと合言葉を渡す(platform, owner):
    environment_id = platform.create_environment(owner)
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert environment["APPLAB_INTERNAL_URL"] == "http://applab:8000"
    assert environment["APPLAB_ENV_TOKEN"] == platform.row(environment_id)["internal_token"]
    assert environment["APPLAB_PUBLIC_URL"] == "http://applab.test:8080"
    assert environment["APPLAB_RELAY_URL"] == "tcp://applab:2375"
    assert environment["APPLAB_APP_DIR"] == "/workspace/dev-env"
    subnet_index = platform.row(environment_id)["subnet_index"]
    assert environment["APPLAB_ENV_SUBNET"] == platform.settings.subnet_for(subnet_index)


def test_月額契約の接続方式ではAIの接続先も自動モードの判定の環境変数も渡さない(platform, owner):
    environment_id = platform.create_environment(owner)
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert not [name for name in environment if name.startswith("ANTHROPIC_")]
    assert "CLAUDE_CODE_AUTO_MODE_SERVER" not in environment
    assert not [name for name in environment if name.startswith("GIT_")]


def test_接続先を指定の接続方式ではAIの接続先とGitの設定を渡す(platform):
    owner = platform.add_user("taro", ai=False)
    platform.services.connection_settings.save(
        owner,
        {
            "ai_mode": "endpoint",
            "ai_base_url": "https://ai.test/v1",
            "ai_key": "sk-ai-key-0001",
            "ai_model": "model-x",
            "git_kind": "gitlab",
            "git_host": "gitlab.test",
            "git_token": "glpat-token-0001",
            "git_user_name": "Taro",
            "git_user_email": "taro@applab.test",
        },
    )
    environment_id = platform.create_environment(owner)
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert environment["ANTHROPIC_BASE_URL"] == "https://ai.test/v1"
    assert environment["ANTHROPIC_AUTH_TOKEN"] == "sk-ai-key-0001"
    assert environment["ANTHROPIC_MODEL"] == "model-x"
    assert environment["ANTHROPIC_DEFAULT_OPUS_MODEL"] == "model-x"
    assert environment["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "model-x"
    assert environment["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "model-x"
    assert environment["CLAUDE_CODE_AUTO_MODE_SERVER"] == "0"
    assert environment["GIT_KIND"] == "gitlab"
    assert environment["GIT_HOST"] == "gitlab.test"
    assert environment["GIT_TOKEN"] == "glpat-token-0001"
    assert environment["GIT_USER_NAME"] == "Taro"
    assert environment["GIT_USER_EMAIL"] == "taro@applab.test"


def test_接続先を指定してもモデル名が無ければ既定のモデルを差し替える環境変数を渡さない(platform):
    owner = platform.add_user("taro", ai=False)
    platform.services.connection_settings.save(
        owner, {"ai_mode": "endpoint", "ai_base_url": "https://ai.test/v1", "ai_key": "sk-ai-key-0001"}
    )
    environment_id = platform.create_environment(owner)
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert environment["ANTHROPIC_BASE_URL"] == "https://ai.test/v1"
    for name in (
        "ANTHROPIC_MODEL",
        "ANTHROPIC_DEFAULT_OPUS_MODEL",
        "ANTHROPIC_DEFAULT_SONNET_MODEL",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    ):
        assert name not in environment, name


def test_NASの部署共通アカウントは環境の環境変数にもマウントにも入れない(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id)
    spec = platform.docker.specs[platform.container(environment_id)]
    text = repr(spec.environment) + repr(spec.mounts)
    assert NAS_PASSWORD not in text
    assert platform.settings.nas_username not in text


def test_初回の作成でclaudecodeuiに利用者を登録し初回の案内を完了にする(platform, owner):
    environment_id = platform.create_environment(owner)
    assert platform.ui.urls[0] == f"http://{platform.container(environment_id)}:3001"
    assert platform.ui.names() == [
        "get_auth_status",
        "register_user",
        "complete_onboarding",
        "update_user_preferences",
        "create_project",
    ]
    registered = platform.ui.calls[1]
    password = platform.row(environment_id)["ui_password"]
    assert registered == ("register_user", "taro", password)
    assert len(password) >= 16
    assert platform.ui.calls[2] == ("complete_onboarding", platform.ui.ui_token)


def test_初回の作成で利用者の登録のあとプロジェクトの登録の前に画面の言語を書き込む(platform, owner):
    environment_id = platform.services.environments.create_environment(
        owner, "lang-env", [SET_NAME], ui_language="ja"
    )["id"]
    names = platform.ui.names()
    assert names.index("complete_onboarding") < names.index("update_user_preferences") < names.index("create_project")
    written = platform.ui.calls[names.index("update_user_preferences")]
    assert written == ("update_user_preferences", platform.ui.ui_token, {"userLanguage": "ja"})
    assert platform.row(environment_id)["state"] == "running"


def test_言語を省いた作成では英語を書き込む(platform, owner):
    platform.create_environment(owner)
    assert ("update_user_preferences", platform.ui.ui_token, {"userLanguage": "en"}) in platform.ui.calls


def test_画面の言語を書き込めなくても警告を立てずに稼働中にする(platform, owner):
    platform.ui.errors["update_user_preferences"] = ClaudecodeuiError("claudecodeui がエラーを返しました（500）")
    environment_id = platform.services.environments.create_environment(
        owner, "lang-env", [SET_NAME], ui_language="ja"
    )["id"]
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("running", None)
    assert warnings_of(platform, environment_id) == (False, False)
    assert "create_project" in platform.ui.names()


def test_再開と作り直しでは画面の言語を書き込まない(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.services.environments.stop_environment(owner, environment_id)
    before = len(platform.ui.calls)
    platform.services.environments.resume_environment(owner, environment_id)
    add_mount(platform, environment_id)
    assert platform.row(environment_id)["state"] == "running"
    assert "update_user_preferences" not in [call[0] for call in platform.ui.calls[before:]]


def test_環境の画面の言語を記録してあるパスワードでログインして読む(platform, owner):
    environment_id = platform.services.environments.create_environment(owner, "lang-env", ui_language="ja")["id"]
    before = len(platform.ui.calls)
    assert platform.services.provisioner.read_ui_language(environment_id) == "ja"
    password = platform.row(environment_id)["ui_password"]
    assert platform.ui.calls[before] == ("login", "taro", password)
    assert platform.ui.calls[before + 1] == ("get_user_preferences", platform.ui.ui_token)
    assert platform.ui.urls[-1] == f"http://{platform.container(environment_id)}:3001"


def test_環境の画面の言語が無いか一覧に無ければ英語と読む(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.ui.preferences.clear()
    assert platform.services.provisioner.read_ui_language(environment_id) == "en"
    platform.ui.preferences["userLanguage"] = "th"
    assert platform.services.provisioner.read_ui_language(environment_id) == "en"
    platform.ui.preferences["userLanguage"] = "zh-TW"
    assert platform.services.provisioner.read_ui_language(environment_id) == "zh-TW"


@pytest.mark.parametrize("method", ["login", "get_user_preferences"])
def test_環境の画面の言語を読めなければ英語と読む(platform, owner, method):
    environment_id = platform.services.environments.create_environment(owner, "lang-env", ui_language="ja")["id"]
    platform.ui.errors[method] = ClaudecodeuiError("claudecodeui に接続できません")
    assert platform.services.provisioner.read_ui_language(environment_id) == "en"


def test_無い環境の画面の言語は英語と読む(platform):
    assert platform.services.provisioner.read_ui_language(999) == "en"


def test_claudecodeuiのパスワードは環境ごとに違う乱数(platform, owner):
    first = platform.row(platform.create_environment(owner, "env-1"))["ui_password"]
    second = platform.row(platform.create_environment(owner, "env-2"))["ui_password"]
    assert first != second


def test_セットを選ばなければセットの処理を呼ばない(platform, owner, monkeypatch):
    called = []
    monkeypatch.setattr(platform.services.skill_sets, "apply_skill_sets", lambda *args: called.append(args))
    environment_id = platform.create_environment(owner)
    assert called == []
    assert platform.git.clone_calls == []
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("running", None)
    assert set_rows(platform, environment_id) == []
    assert warnings_of(platform, environment_id) == (False, False)


def test_用意の手順はネットワーク_共有_コンテナ_claudecodeuiの順(platform, owner):
    platform.create_environment(owner)
    names = platform.docker.names()
    assert names.index("create_network") < names.index("connect_network") < names.index("create_container")
    assert names.index("create_container") < names.index("start_container")
    share_added = next(
        index for index, call in enumerate(platform.docker.calls)
        if call[0] == "exec_in_container" and call[2][:3] == ["net", "conf", "addshare"]
    )
    assert names.index("connect_network") < share_added < names.index("create_container")


# ---- セットの取得と検査と配置 ----


def test_セットを選ぶとセットの処理に取得と検査と配置を頼み版を記録する(platform, owner, monkeypatch):
    received = []
    original = platform.services.skill_sets.apply_skill_sets

    def record(set_names, home_dir, common_skill_names):
        received.append((list(set_names), home_dir, list(common_skill_names)))
        return original(set_names, home_dir, common_skill_names)

    monkeypatch.setattr(platform.services.skill_sets, "apply_skill_sets", record)
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    assert received == [([SET_NAME], home_of(platform, environment_id), ["platform-guide"])]
    url, branch, token, _destination = platform.git.clone_calls[0]
    assert (url, branch, token) == (SET_URL, "main", SET_TOKEN)
    assert platform.row(environment_id)["state"] == "running"
    assert set_rows(platform, environment_id) == [(SET_NAME, COMMIT_A)]


def test_セットのスキルをagentsのskillsに置きclaudeのskillsからリンクし作業フォルダは空のまま(platform, owner):
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    home = home_of(platform, environment_id)
    assert read(os.path.join(home, ".agents", "skills", "demo", "SKILL.md")) == "デモのスキル"
    assert os.readlink(os.path.join(home, ".claude", "skills", "demo")) == "/home/node/.agents/skills/demo"
    assert os.readlink(os.path.join(home, ".claude", "skills", "platform-guide")) == (
        "/home/node/.agents/skills/platform-guide"
    )
    assert os.listdir(app_of(platform, environment_id)) == []
    assert not os.path.exists(os.path.join(home, "README.md"))
    assert not os.path.exists(os.path.join(home, ".agents", "skills", "README.md"))


def test_権限の扱いの既定だけを書き換えほかの項目は残す(platform, owner):
    environment_id = platform.create_environment(owner)
    path = os.path.join(home_of(platform, environment_id), ".claude", "settings.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"hooks": {"Stop": [{"command": "echo done"}]}, "permissions": {"allow": ["Read"]}}, handle)
    platform.services.environments.stop_environment(owner, environment_id)
    platform.services.environments.resume_environment(owner, environment_id)
    settings = json.loads(read(path))
    assert settings["hooks"] == {"Stop": [{"command": "echo done"}]}
    assert settings["permissions"] == {"allow": ["Read"], "defaultMode": "auto"}


def test_セットの取得に失敗したらエラーにして理由を記録しコンテナを作らない(platform, owner):
    platform.git.clone_error = GitError("git コマンドが失敗しました（終了コード 128）")
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"], row["busy_operation"]) == ("error", SET_FAILED, None)
    assert "create_container" not in platform.docker.names()
    assert "create_network" not in platform.docker.names()
    assert platform.ui.calls == []
    assert set_rows(platform, environment_id) == [(SET_NAME, "pending")]


def test_セットの形の誤りと名前の重複でもエラーにして理由を記録しコンテナを作らない(platform, owner):
    platform.git.files = {"skills/demo/SKILL.md": "x", "CLAUDE.md": "x"}
    first = platform.create_environment(owner, "bad-set", SET_NAME)
    assert platform.row(first)["error_message"] == f"セット {SET_NAME} に skills/ 以外のファイルがあります: CLAUDE.md"
    platform.git.files = {"skills/platform-guide/SKILL.md": "x"}
    second = platform.create_environment(owner, "dup-set", SET_NAME)
    assert platform.row(second)["error_message"] == (
        f"セット {SET_NAME} と共通のスキルに同じ名前のスキル platform-guide があります"
    )
    assert platform.row(second)["state"] == "error"
    assert "create_container" not in platform.docker.names()
    assert not os.path.exists(os.path.join(home_of(platform, second), ".agents"))


def test_セットが設定ファイルから消えていたら取得の失敗にする(platform, owner):
    platform.spawner.deferred = True
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    platform.settings.skill_sets.clear()
    platform.spawner.run_all()
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("error", SET_FAILED)


def test_会話を始めない(platform, owner):
    platform.create_environment(owner, "with-set", SET_NAME)
    assert not hasattr(platform.ui, "start_conversation")
    assert not hasattr(platform.ui, "create_api_key")
    assert platform.ui.names() == [
        "get_auth_status",
        "register_user",
        "complete_onboarding",
        "update_user_preferences",
        "create_project",
    ]


# ---- コンテナと claudecodeui の起動 ----


@pytest.mark.parametrize("method", ["create_network", "connect_network", "create_container", "start_container"])
def test_ネットワークかコンテナを用意できなければエラーにして理由を記録する(platform, owner, method):
    platform.docker.failures[method] = DockerError("Docker の操作に失敗しました")
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"], row["busy_operation"]) == ("error", START_FAILED, None)
    assert platform.ui.calls == []


def test_claudecodeuiの起動を待って続ける(platform, owner):
    platform.ui.down_times = 5
    environment_id = platform.create_environment(owner)
    assert platform.row(environment_id)["state"] == "running"
    assert platform.ui.names().count("get_auth_status") == 6
    assert sum(platform.clock.sleeps) < 120


def test_claudecodeuiが120秒たっても起動しなければエラーにする(platform, owner):
    platform.ui.down = True
    started = platform.clock.now
    environment_id = platform.create_environment(owner)
    waited = platform.clock.now - started
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"], row["busy_operation"]) == ("error", START_FAILED, None)
    assert 120 <= waited <= 130
    assert "register_user" not in platform.ui.names()


def test_claudecodeuiに利用者を登録できなければエラーにする(platform, owner):
    platform.ui.errors["register_user"] = ClaudecodeuiError("claudecodeui がエラーを返しました（500）")
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("error", START_FAILED)


def test_claudecodeuiの利用者の登録が2回とも失敗したら5秒待ったあとにエラーにする(platform, owner):
    platform.ui.errors["register_user"] = ClaudecodeuiError("claudecodeui に接続できません（ReadTimeout）")
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("error", START_FAILED)
    assert platform.ui.names().count("register_user") == 2
    assert 5 in platform.clock.sleeps


def test_claudecodeuiの利用者の登録の応答が届かず登録が済んでいればやり直しでログインして続ける(platform, owner):
    ui = platform.ui
    original = ui.register_user
    replies_lost = [True]

    def register_without_reply(username: str, password: str) -> str:
        token = original(username, password)
        if replies_lost.pop() if replies_lost else False:
            raise ClaudecodeuiError("claudecodeui に接続できません（ReadTimeout）")
        return token

    ui.register_user = register_without_reply
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("running", None)
    names = ui.names()
    assert names[:5] == ["get_auth_status", "register_user", "get_auth_status", "login", "complete_onboarding"]
    assert ("login", "taro", row["ui_password"]) in ui.calls
    assert 5 in platform.clock.sleeps


def test_claudecodeuiの利用者の登録が1回目に失敗してもやり直しの登録が成功すれば続ける(platform, owner):
    ui = platform.ui
    original = ui.register_user
    failures = [ClaudecodeuiError("claudecodeui がエラーを返しました（500）")]

    def register_failing_once(username: str, password: str) -> str:
        if failures:
            ui.calls.append(("register_user", username, password))
            raise failures.pop()
        return original(username, password)

    ui.register_user = register_failing_once
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("running", None)
    assert ui.names()[:5] == ["get_auth_status", "register_user", "get_auth_status", "register_user", "complete_onboarding"]
    assert "create_project" in ui.names()


def test_claudecodeuiの初回の案内の完了が1回目に失敗してもやり直して続ける(platform, owner):
    ui = platform.ui
    original = ui.complete_onboarding
    failures = [ClaudecodeuiError("claudecodeui に接続できません（ReadTimeout）")]

    def complete_failing_once(token: str) -> None:
        original(token)
        if failures:
            raise failures.pop()

    ui.complete_onboarding = complete_failing_once
    environment_id = platform.create_environment(owner)
    assert platform.row(environment_id)["state"] == "running"
    assert ui.names()[:5] == ["get_auth_status", "register_user", "complete_onboarding", "get_auth_status", "login"]


def test_想定していない失敗でも作成中のまま残さない(platform, owner):
    platform.docker.failures["create_container"] = RuntimeError("想定していない失敗")
    environment_id = platform.create_environment(owner)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"], row["busy_operation"]) == ("error", START_FAILED, None)


# ---- 警告にとどめる失敗 ----


@pytest.mark.parametrize("status", ["failed", "", "starting"])
def test_入れ子のDockerを起動できなくても警告を立てて稼働中にする(platform, owner, status):
    platform.docker.docker_status = status
    environment_id = platform.create_environment(owner)
    assert platform.row(environment_id)["state"] == "running"
    assert warnings_of(platform, environment_id) == (False, True)


def test_入れ子のDockerの結果を読めなくても警告を立てて稼働中にする(platform, owner):
    def hook(container, command):
        if command[0] == "cat":
            return ExecResult(1, "cat: No such file or directory")
        return None

    platform.docker.exec_hook = hook
    environment_id = platform.create_environment(owner)
    assert platform.row(environment_id)["state"] == "running"
    assert warnings_of(platform, environment_id) == (False, True)


def test_入れ子のDockerの結果はコンテナの中のコマンドの実行で読む(platform, owner):
    environment_id = platform.create_environment(owner)
    reads = [e for e in platform.docker.execs if e.container == platform.container(environment_id)]
    assert len(reads) == 1
    assert reads[0].command[0] == "cat"
    assert warnings_of(platform, environment_id) == (False, False)


def test_入れ子のDockerの警告は次の用意で起動できれば消える(platform, owner):
    platform.docker.docker_status = "failed"
    environment_id = platform.create_environment(owner)
    assert warnings_of(platform, environment_id) == (False, True)
    platform.docker.docker_status = "ok"
    platform.services.environments.stop_environment(owner, environment_id)
    platform.services.environments.resume_environment(owner, environment_id)
    assert warnings_of(platform, environment_id) == (False, False)


def test_NASのマウントごとに保存領域を作り直し接続を確かめてからマウントする(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id, "team", read_only=True)
    volume = platform.settings.nas_volume(environment_id, 1)
    assert platform.nas.calls == [
        ("remove_volume", volume),
        ("create_volume", volume, "team"),
        ("probe_volume", volume),
    ]
    mounts = platform.docker.specs[platform.container(environment_id)].mounts
    nas_mount = next(mount for mount in mounts if mount["Target"] == "/mnt/nas/team")
    assert (nas_mount["Type"], nas_mount["Source"], nas_mount["ReadOnly"]) == ("volume", volume, True)
    assert platform.row(environment_id)["state"] == "running"
    assert warnings_of(platform, environment_id) == (False, False)


def test_読み書きのNASのマウントは書き込める形でマウントする(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id, "team", read_only=False)
    mounts = platform.docker.specs[platform.container(environment_id)].mounts
    nas_mount = next(mount for mount in mounts if mount["Target"] == "/mnt/nas/team")
    assert nas_mount["ReadOnly"] is False


def test_NASに接続できなければ警告を立て_マウント先を書き込みできない空のフォルダにして稼働中にする(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.nas.reachable = False
    add_mount(platform, environment_id, "team")
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"]) == ("running", None)
    assert warnings_of(platform, environment_id) == (True, False)
    mounts = platform.docker.specs[platform.container(environment_id)].mounts
    nas_mount = next(mount for mount in mounts if mount["Target"] == "/mnt/nas/team")
    assert nas_mount["Type"] != "volume"
    assert "Source" not in nas_mount
    assert nas_mount["ReadOnly"] is True


def test_NASの保存領域を作れなくても警告を立てて稼働中にする(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.nas.create_error = NasError("NAS の保存領域を作れませんでした")
    add_mount(platform, environment_id, "team")
    assert platform.row(environment_id)["state"] == "running"
    assert warnings_of(platform, environment_id) == (True, False)


def test_1件でも接続できなければNASの警告を立て_接続できたものはマウントする(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id, "good")
    assert warnings_of(platform, environment_id) == (False, False)
    good_volume = platform.settings.nas_volume(environment_id, 1)
    original = platform.nas.probe_volume
    platform.nas.probe_volume = lambda name: original(name) and name == good_volume
    add_mount(platform, environment_id, "bad")
    assert warnings_of(platform, environment_id) == (True, False)
    by_target = {m["Target"]: m for m in platform.docker.specs[platform.container(environment_id)].mounts}
    assert by_target["/mnt/nas/good"]["Type"] == "volume"
    assert by_target["/mnt/nas/bad"]["Type"] != "volume"


def test_NASの警告は次の用意で接続できれば消える(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.nas.reachable = False
    add_mount(platform, environment_id, "team")
    assert warnings_of(platform, environment_id) == (True, False)
    platform.nas.reachable = True
    platform.services.environments.stop_environment(owner, environment_id)
    platform.services.environments.resume_environment(owner, environment_id)
    assert warnings_of(platform, environment_id) == (False, False)
    mounts = platform.docker.specs[platform.container(environment_id)].mounts
    assert next(m for m in mounts if m["Target"] == "/mnt/nas/team")["Type"] == "volume"


def test_警告は同時に立つ(platform, owner):
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    platform.docker.docker_status = "failed"
    platform.nas.reachable = False
    add_mount(platform, environment_id, "team")
    assert platform.row(environment_id)["state"] == "running"
    assert warnings_of(platform, environment_id) == (True, True)


# ---- 再開と作り直し ----


def resumed(platform, owner, environment_id):
    platform.services.environments.stop_environment(owner, environment_id)
    platform.services.environments.resume_environment(owner, environment_id)
    assert platform.row(environment_id)["state"] == "running"


def test_再開は古いコンテナを消して作り直す(platform, owner):
    environment_id = platform.create_environment(owner)
    before = len(platform.docker.calls)
    resumed(platform, owner, environment_id)
    names = [call[0] for call in platform.docker.calls[before:]]
    assert names.index("stop_container") < names.index("remove_container") < names.index("create_container")
    assert names.index("create_container") < names.index("start_container")
    assert platform.docker.containers[platform.container(environment_id)] == "running"


def test_再開ではセットの取得も利用者の登録も行わない(platform, owner):
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    password = platform.row(environment_id)["ui_password"]
    ui_calls = len(platform.ui.calls)
    resumed(platform, owner, environment_id)
    assert len(platform.git.clone_calls) == 1
    assert [call[0] for call in platform.ui.calls[ui_calls:]] == ["get_auth_status"]
    assert platform.row(environment_id)["ui_password"] == password
    assert set_rows(platform, environment_id) == [(SET_NAME, COMMIT_A)]


def test_再開は接続設定の変更を反映する(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.services.connection_settings.save(
        owner, {"ai_mode": "endpoint", "ai_base_url": "https://ai.test/v1", "ai_key": "sk-ai-key-0002"}
    )
    resumed(platform, owner, environment_id)
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert environment["ANTHROPIC_BASE_URL"] == "https://ai.test/v1"
    assert environment["ANTHROPIC_AUTH_TOKEN"] == "sk-ai-key-0002"


def test_再開のたびに共通のスキルを配置し直し権限の扱いの既定を書く(platform, owner):
    environment_id = platform.create_environment(owner)
    skill = os.path.join(home_of(platform, environment_id), ".agents", "skills", "platform-guide", "SKILL.md")
    settings_path = os.path.join(home_of(platform, environment_id), ".claude", "settings.json")
    with open(settings_path, "w", encoding="utf-8") as handle:
        json.dump({"permissions": {"defaultMode": "plan", "deny": ["Bash(rm:*)"]}, "model": "x"}, handle)
    source = os.path.join(platform.settings.common_skills_dir, "platform-guide", "SKILL.md")
    with open(source, "w", encoding="utf-8") as handle:
        handle.write("基盤の使い方（更新後）")
    resumed(platform, owner, environment_id)
    assert read(skill) == "基盤の使い方（更新後）"
    assert json.loads(read(settings_path)) == {
        "permissions": {"defaultMode": "auto", "deny": ["Bash(rm:*)"]},
        "model": "x",
    }


def test_利用者の設定が壊れていたら空から始める(platform, owner):
    environment_id = platform.create_environment(owner)
    settings_path = os.path.join(home_of(platform, environment_id), ".claude", "settings.json")
    with open(settings_path, "w", encoding="utf-8") as handle:
        handle.write("{ 壊れた JSON")
    resumed(platform, owner, environment_id)
    assert json.loads(read(settings_path)) == {"permissions": {"defaultMode": "auto"}}


def test_再開しても作業フォルダの中身は残る(platform, owner):
    environment_id = platform.create_environment(owner)
    note = os.path.join(app_of(platform, environment_id), "note.txt")
    with open(note, "w", encoding="utf-8") as handle:
        handle.write("作業の記録")
    resumed(platform, owner, environment_id)
    assert read(note) == "作業の記録"


def test_作り直しは依頼したコマンドに応答が届くのを待ってから古いコンテナを消す(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.spawner.deferred = True
    platform.services.environments.recreate_environment(environment_id)
    removed_before = platform.docker.names().count("remove_container")
    assert platform.clock.sleeps == []
    platform.spawner.run_all()
    assert len(platform.clock.sleeps) == 1 and platform.clock.sleeps[0] > 0
    assert platform.docker.names().count("remove_container") == removed_before + 1
    assert platform.row(environment_id)["state"] == "running"


def test_解除したNASのマウントの保存領域は古いコンテナを消したあとに消す(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id, "team")
    volume = platform.settings.nas_volume(environment_id, 1)
    assert volume in platform.nas.volumes
    events = []
    original_remove_container = platform.docker.remove_container
    original_remove_volume = platform.nas.remove_volume
    platform.docker.remove_container = lambda name: (events.append("container"), original_remove_container(name))[1]
    platform.nas.remove_volume = lambda name: (events.append("volume"), original_remove_volume(name))[1]
    platform.services.nas_mounts.remove_mount(environment_id, "/mnt/nas/team")
    assert events == ["container", "volume"]
    assert volume not in platform.nas.volumes
    targets = [m["Target"] for m in platform.docker.specs[platform.container(environment_id)].mounts]
    assert "/mnt/nas/team" not in targets
    assert platform.row(environment_id)["state"] == "running"


# ---- 停止、削除の前の確認、片付け ----


def test_停止は待つ秒数を指定してコンテナを止める(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.services.environments.stop_environment(owner, environment_id)
    stop = next(call for call in platform.docker.calls if call[0] == "stop_container")
    assert stop[1] == platform.container(environment_id)
    assert stop[2] > 0
    assert "remove_container" not in platform.docker.names()
    assert "remove_network" not in platform.docker.names()


@pytest.mark.parametrize("answer", ["unsaved", "clean"])
def test_削除の前の確認は確認用のスクリプトをコンテナの中で環境の利用者で実行する(platform, owner, answer):
    environment_id = platform.create_environment(owner)
    platform.docker.unsaved_output = answer
    assert platform.services.provisioner.check_unsaved_changes(environment_id) == answer
    executed = platform.docker.execs[-1]
    assert executed.container == platform.container(environment_id)
    assert executed.user == "node"
    assert executed.command == ["applab-check-unsaved", "/workspace/dev-env", "/workspace/dev-env-worktrees"]


@pytest.mark.parametrize(
    "result",
    [ExecResult(1, "unsaved\n"), ExecResult(0, "わからない\n"), ExecResult(0, ""), ExecResult(-1, "clean\n")],
)
def test_確認用のスクリプトの結果を読めなければ調べられないと返す(platform, owner, result):
    environment_id = platform.create_environment(owner)
    platform.docker.exec_hook = lambda _container, _command: result
    assert platform.services.provisioner.check_unsaved_changes(environment_id) == "unknown"


def test_確認用のスクリプトを実行できなければ調べられないと返す(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.docker.failures["exec_in_container"] = DockerError("実行できません")
    assert platform.services.provisioner.check_unsaved_changes(environment_id) == "unknown"


def test_稼働中でない環境は確認用のスクリプトを実行せず調べられないと返す(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.services.environments.stop_environment(owner, environment_id)
    executed = len(platform.docker.execs)
    assert platform.services.environments.unsaved_changes(owner, environment_id) == "unknown"
    assert len(platform.docker.execs) == executed


def test_片付けはコンテナ_NASの保存領域_ネットワーク_共有_フォルダの順に消す(platform, owner):
    environment_id = platform.create_environment(owner)
    add_mount(platform, environment_id, "team")
    volume = platform.settings.nas_volume(environment_id, 1)
    events = []
    docker, nas = platform.docker, platform.nas
    for target, method, label in (
        (docker, "remove_container", "container"),
        (nas, "remove_volume", "volume"),
        (docker, "disconnect_network", "disconnect"),
        (docker, "remove_network", "network"),
    ):
        original = getattr(target, method)
        setattr(target, method, lambda *args, _o=original, _l=label: (events.append(_l), _o(*args))[1])
    docker.exec_hook = lambda _c, command: events.append("share") if command[:3] == ["net", "conf", "delshare"] else None
    workspace = workspace_of(platform, environment_id)
    state = os.path.join(platform.settings.env_state_dir, str(environment_id))
    original_remove_network = docker.remove_network
    seen = {}

    def remove_network(name):
        seen["folders_at_network_removal"] = os.path.isdir(workspace) and os.path.isdir(state)
        return original_remove_network(name)

    docker.remove_network = remove_network
    platform.services.environments.delete_environment(owner, environment_id, "dev-env")
    assert events == ["container", "volume", "disconnect", "disconnect", "network", "share"]
    assert seen["folders_at_network_removal"] is True
    assert not os.path.exists(workspace)
    assert not os.path.exists(state)
    assert platform.row(environment_id) is None
    assert volume not in nas.volumes
    assert "taro-dev-env" not in docker.shares
    assert platform.container(environment_id) not in docker.containers
    assert platform.network(environment_id) not in docker.networks


def test_片付けはほかの環境の資源を消さない(platform, owner):
    first = platform.create_environment(owner, "env-1")
    second = platform.create_environment(owner, "env-2")
    platform.services.environments.delete_environment(owner, first, "env-1")
    assert platform.docker.containers[platform.container(second)] == "running"
    assert platform.network(second) in platform.docker.networks
    assert "taro-env-2" in platform.docker.shares
    assert os.path.isdir(workspace_of(platform, second))
    assert os.path.isdir(home_of(platform, second))


def test_片付けは対象が無くても失敗しない(platform, owner):
    environment_id = platform.create_environment(owner)
    platform.docker.containers.clear()
    platform.docker.networks.clear()
    platform.docker.connections.clear()
    platform.docker.shares.clear()
    import shutil

    shutil.rmtree(workspace_of(platform, environment_id))
    shutil.rmtree(os.path.join(platform.settings.env_state_dir, str(environment_id)))
    platform.services.environments.delete_environment(owner, environment_id, "dev-env")
    assert platform.row(environment_id) is None


# ---- 作業フォルダ、リポジトリの clone、プロジェクトの登録 ----


GIT_SETTINGS = {
    "git_kind": "gitlab",
    "git_host": "git.test:8443",
    "git_token": "glpat-clone-token-7777",
    "git_user_name": "Taro",
    "git_user_email": "taro@applab.test",
}


def with_git(platform, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT_SETTINGS})


def create_with_repository(platform, owner, url, name="appx", set_name=None):
    """環境の作成を受け付け、リポジトリの URL を付けて環境の用意を実行する。"""
    platform.spawner.deferred = True
    environment_id = platform.create_environment(owner, name, set_name)
    platform.spawner.jobs.clear()
    platform.spawner.deferred = False
    platform.services.provisioner.run_provisioning(environment_id, True, repository_url=url)
    platform.services.environments.end_operation(environment_id)
    return environment_id


def clone_calls(platform):
    return [entry for entry in platform.docker.execs if "clone" in entry.command]


def test_作業フォルダとworktreeのフォルダの持ち主を環境の利用者にする(platform, owner, monkeypatch):
    owned = []
    monkeypatch.setattr("applab.services.provisioner.chown_tree", lambda path: owned.append(path))
    environment_id = platform.create_environment(owner)
    assert workspace_of(platform, environment_id) in owned


def test_リポジトリのURLがあれば環境の中で環境の利用者として作業フォルダへcloneする(platform, owner):
    with_git(platform, owner)
    url = "https://GIT.test/team/app.git"
    environment_id = create_with_repository(platform, owner, url)
    calls = clone_calls(platform)
    assert len(calls) == 1
    call = calls[0]
    assert call.container == platform.container(environment_id)
    assert call.user == "node"
    assert call.command == [
        "timeout", "--kill-after=10", "600",
        "git", "-C", "/workspace/appx", "clone", "--", url, "/workspace/appx",
    ]
    import base64

    header = "Authorization: Basic " + base64.b64encode(b"oauth2:glpat-clone-token-7777").decode()
    assert call.environment == {
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "http:https:ssh",
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.extraHeader",
        "GIT_CONFIG_VALUE_0": header,
    }
    assert platform.row(environment_id)["state"] == "running"


@pytest.mark.parametrize(
    "url", ["https://other.test/team/app.git", "git@git.test:team/app.git", "ssh://git@git.test/team/app.git"]
)
def test_違うホストやSSHのURLではトークンを渡さずにcloneする(platform, owner, url):
    with_git(platform, owner)
    create_with_repository(platform, owner, url)
    environment = clone_calls(platform)[0].environment
    assert not [name for name in environment if name.startswith("GIT_CONFIG")]
    assert "glpat-clone-token-7777" not in repr(environment)


def test_Gitの接続先が無ければトークンを渡さずにcloneする(platform, owner):
    create_with_repository(platform, owner, "https://git.test/team/app.git")
    environment = clone_calls(platform)[0].environment
    assert not [name for name in environment if name.startswith("GIT_CONFIG")]


def test_cloneはclaudecodeuiの起動を待ったあと利用者の登録の前に行う(platform, owner):
    order = []
    original = platform.docker.exec_in_container

    def recording(name, command, user=None, environment=None):
        if "clone" in command:
            order.append(("clone", len(platform.ui.calls)))
        return original(name, command, user, environment)

    platform.docker.exec_in_container = recording
    create_with_repository(platform, owner, "https://git.test/team/app.git")
    (_, ui_calls_before_clone), = order
    assert platform.ui.names()[:ui_calls_before_clone] == ["get_auth_status"]
    assert "register_user" in platform.ui.names()


def test_URLが無ければcloneしない(platform, owner):
    platform.create_environment(owner)
    assert clone_calls(platform) == []


@pytest.mark.parametrize(
    ("result", "reason"),
    [
        (
            ExecResult(128, "fatal: repository 'https://git.test/none.git/' not found\n"),
            "リポジトリが見つかりません。URL と読む権限を確かめてください",
        ),
        (
            ExecResult(128, "fatal: Authentication failed for 'https://git.test/p.git/'\n"),
            "認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください",
        ),
        (ExecResult(124, ""), "10 分以内に終わりませんでした"),
    ],
)
def test_cloneに失敗したら中身を消してエラーにし理由を記録する(platform, owner, result, reason):
    def hook(_container, command):
        if "clone" in command:
            # 途中まで clone したものが残った状態を作る
            app = app_of(platform, 1)
            os.makedirs(os.path.join(app, ".git", "objects"), exist_ok=True)
            with open(os.path.join(app, "partial.txt"), "w", encoding="utf-8") as handle:
                handle.write("途中")
            return result
        return None

    platform.docker.exec_hook = hook
    environment_id = create_with_repository(platform, owner, "https://git.test/none.git")
    assert environment_id == 1
    row = platform.row(environment_id)
    assert (row["state"], row["busy_operation"]) == ("error", None)
    assert row["error_message"] == "リポジトリを clone できませんでした: " + reason
    assert os.path.isdir(app_of(platform, environment_id))
    assert os.listdir(app_of(platform, environment_id)) == []
    assert "register_user" not in platform.ui.names()


def test_cloneの失敗のログにトークンを出さない(platform, owner, caplog):
    with_git(platform, owner)
    platform.docker.exec_hook = lambda _c, command: ExecResult(128, "fatal: x\n") if "clone" in command else None
    create_with_repository(platform, owner, "https://git.test/team/app.git")
    assert "glpat-clone-token-7777" not in caplog.text
    assert "Authorization" not in caplog.text
    assert "https://git.test/team/app.git" in caplog.text


def test_作業フォルダを表示の名前を環境の名前にしてプロジェクトとして登録する(platform, owner):
    environment_id = platform.create_environment(owner, "appz")
    assert ("create_project", platform.ui.ui_token, "/workspace/appz", "appz") in platform.ui.calls
    assert platform.row(environment_id)["warning_project"] is False


def test_プロジェクトの登録は画面の言語のあと(platform, owner):
    platform.create_environment(owner, "with-set", SET_NAME)
    names = platform.ui.names()
    assert names.index("update_user_preferences") < names.index("create_project")


def test_プロジェクトを登録できなくても警告を立てて稼働中にする(platform, owner, caplog):
    platform.ui.errors["create_project"] = ClaudecodeuiError("claudecodeui がエラーを返しました（409）")
    environment_id = platform.create_environment(owner, "with-set", SET_NAME)
    row = platform.row(environment_id)
    assert (row["state"], row["error_message"], row["warning_project"]) == ("running", None, True)
    assert "ClaudecodeuiError" in caplog.text


def test_再開と作り直しではcloneもプロジェクトの登録もせず警告は前の値を残す(platform, owner):
    platform.ui.errors["create_project"] = ClaudecodeuiError("claudecodeui がエラーを返しました（500）")
    environment_id = create_with_repository(platform, owner, "https://git.test/team/app.git")
    assert platform.row(environment_id)["warning_project"] is True
    del platform.ui.errors["create_project"]
    clones = len(clone_calls(platform))
    before = len(platform.ui.calls)
    resumed(platform, owner, environment_id)
    add_mount(platform, environment_id)
    assert len(clone_calls(platform)) == clones
    assert "create_project" not in [call[0] for call in platform.ui.calls[before:]]
    assert platform.row(environment_id)["warning_project"] is True


# ---- 接続設定の Git の値の読み取り ----


def test_種類がGitHubなら行に別のホスト名があってもコンテナのGIT_HOSTはgithub_comでcloneのトークンはgithub_comだけ(platform, owner):
    from applab.database import session_scope
    from applab.models import ConnectionSettings

    platform.services.connection_settings.save(
        owner, {"ai_mode": "subscription", **GIT_SETTINGS, "git_kind": "github", "git_host": ""}
    )
    with session_scope(platform.services.sessions) as db:
        db.get(ConnectionSettings, owner).git_host = "git.test:8443"
    first = create_with_repository(platform, owner, "https://github.com/team/app.git", name="appg")
    environment = platform.docker.specs[platform.container(first)].environment
    assert (environment["GIT_KIND"], environment["GIT_HOST"]) == ("github", "github.com")
    assert [name for name in clone_calls(platform)[0].environment if name.startswith("GIT_CONFIG")]
    create_with_repository(platform, owner, "https://git.test:8443/team/app.git", name="appo")
    other = clone_calls(platform)[1].environment
    assert not [name for name in other if name.startswith("GIT_CONFIG")]
    assert "glpat-clone-token-7777" not in repr(other)


def test_トークンが無ければコンテナのGIT_TOKENは空でcloneにヘッダーを付けない(platform, owner):
    platform.services.connection_settings.save(
        owner, {"ai_mode": "subscription", **GIT_SETTINGS, "git_token": ""}
    )
    environment_id = create_with_repository(platform, owner, "https://git.test:8443/team/app.git")
    environment = platform.docker.specs[platform.container(environment_id)].environment
    assert environment["GIT_HOST"] == "git.test:8443"
    assert environment["GIT_TOKEN"] == ""
    assert not [name for name in clone_calls(platform)[0].environment if name.startswith("GIT_CONFIG")]
    assert platform.row(environment_id)["state"] == "running"
