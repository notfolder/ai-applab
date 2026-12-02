"""環境の中のコマンドからの依頼の処理（持ち主の割り出し、対象の選択、管理者の確認、接続設定の一部の変更）の単体テスト。"""

import pytest
from conftest import ClaudecodeuiError

from applab.errors import DomainError

WRONG_TOKEN = "環境の合言葉が違います"
NO_ENVIRONMENT = "その環境はありません"
NO_APP = "その公開アプリはありません"
NO_USER = "その利用者は登録されていません"
ADMIN_ONLY = "この操作は管理者だけができます"


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


@pytest.fixture
def running(platform, owner):
    return platform.create_environment(owner)


@pytest.fixture
def commands(platform):
    return platform.services.settings_command


@pytest.fixture
def caller(platform, commands, running):
    return commands.resolve_command_caller(platform.row(running)["internal_token"])


def raised(call):
    with pytest.raises(DomainError) as caught:
        call()
    return caught.value.status, caught.value.message


# ---- 持ち主の割り出し ----


def test_合言葉から呼び出した環境と持ち主を割り出す(platform, commands, owner, running):
    caller = commands.resolve_command_caller(platform.row(running)["internal_token"])
    assert caller == {
        "environment_id": running,
        "environment_name": "dev-env",
        "owner_id": owner,
        "owner_username": "taro",
        "owner_role": "user",
    }


@pytest.mark.parametrize("token", [None, "", "wrong-token"])
def test_合言葉が違えば401で断る(commands, running, token):
    assert raised(lambda: commands.resolve_command_caller(token)) == (401, WRONG_TOKEN)


def test_持ち主が無効なら401で断る(platform, commands, owner, running):
    admin = platform.add_user("boss", admin=True)
    platform.services.users.disable(admin, owner)
    assert raised(lambda: commands.resolve_command_caller(platform.row(running)["internal_token"])) == (
        401,
        WRONG_TOKEN,
    )


def test_削除した環境の合言葉は使えない(platform, commands, owner, running):
    token = platform.row(running)["internal_token"]
    platform.services.environments.delete_environment(owner, running, "dev-env")
    assert raised(lambda: commands.resolve_command_caller(token)) == (401, WRONG_TOKEN)


def test_管理者の環境なら役割は管理者(platform, commands):
    admin = platform.add_user("boss", admin=True)
    environment_id = platform.create_environment(admin, "admin-env")
    caller = commands.resolve_command_caller(platform.row(environment_id)["internal_token"])
    assert (caller["owner_username"], caller["owner_role"]) == ("boss", "admin")


# ---- 対象の環境の選択 ----


def test_名前が空なら呼び出した環境が対象(commands, caller, running):
    for name in (None, ""):
        assert commands.resolve_target_environment(caller, name) == {
            "environment_id": running,
            "name": "dev-env",
            "is_caller": True,
        }


def test_名前で持ち主のほかの環境を選べる(platform, commands, caller, owner):
    other = platform.create_environment(owner, "other-env")
    assert commands.resolve_target_environment(caller, "other-env") == {
        "environment_id": other,
        "name": "other-env",
        "is_caller": False,
    }


def test_自分の環境の名前を付けても呼び出した環境と分かる(commands, caller, running):
    assert commands.resolve_target_environment(caller, "dev-env")["is_caller"] is True


def test_ほかの人の環境は名前で指定しても無い扱い(platform, commands, caller):
    jiro = platform.add_user("jiro")
    platform.create_environment(jiro, "jiro-env")
    assert raised(lambda: commands.resolve_target_environment(caller, "jiro-env")) == (404, NO_ENVIRONMENT)
    assert raised(lambda: commands.resolve_target_environment(caller, "none-env")) == (404, NO_ENVIRONMENT)


# ---- 公開アプリと利用者の選び方 ----


def test_公開アプリを対象の環境の中から名前で探す(platform, commands, owner, running):
    app = platform.services.published_apps.register(running, "web-app", 8000)
    assert commands.find_app_id(running, "web-app") == app["id"]
    other = platform.create_environment(owner, "other-env")
    assert raised(lambda: commands.find_app_id(other, "web-app")) == (400, NO_APP)
    assert raised(lambda: commands.find_app_id(running, "none-app")) == (400, NO_APP)
    assert raised(lambda: commands.find_app_id(running, None)) == (400, NO_APP)


def test_利用者をユーザー名で探し_無ければ404(platform, commands):
    jiro = platform.add_user("jiro")
    assert commands.find_user_id("jiro") == jiro
    assert raised(lambda: commands.find_user_id("nobody")) == (404, NO_USER)
    assert raised(lambda: commands.find_user_id(None)) == (404, NO_USER)


# ---- 管理者の確認 ----


def test_持ち主が管理者でなければ403(commands, caller):
    assert raised(lambda: commands.require_admin_owner(caller)) == (403, ADMIN_ONLY)


def test_持ち主が管理者なら通る(platform, commands):
    admin = platform.add_user("boss", admin=True)
    environment_id = platform.create_environment(admin, "admin-env")
    caller = commands.resolve_command_caller(platform.row(environment_id)["internal_token"])
    assert commands.require_admin_owner(caller) is None


# ---- 接続設定の一部の変更 ----


def settings_row(platform, user_id):
    from applab.database import session_scope
    from applab.models import ConnectionSettings

    with session_scope(platform.services.sessions) as db:
        row = db.get(ConnectionSettings, user_id)
        return {column.name: getattr(row, column.name) for column in ConnectionSettings.__table__.columns}


GIT = {
    "git_kind": "gitlab",
    "git_host": "gitlab.test",
    "git_token": "glpat-token-1111",
    "git_user_name": "Taro",
    "git_user_email": "taro@example.com",
}


def test_AIの部分だけを置き換えGitの部分は残す(platform, commands, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT})
    result = commands.merge_connection_settings(
        owner, "ai", {"mode": "endpoint", "url": "https://ai.test/v1", "key": "sk-ai-key-2222", "model": "m-1"}
    )
    row = settings_row(platform, owner)
    assert (row["ai_mode"], row["ai_base_url"], row["ai_key"], row["ai_model"]) == (
        "endpoint",
        "https://ai.test/v1",
        "sk-ai-key-2222",
        "m-1",
    )
    assert {name: row[name] for name in GIT} == GIT
    assert result["ai_key_masked"] == "****2222"
    assert result["git_token_masked"] == "****1111"


def test_AIを月額契約にするとURLとキーとモデル名は消える(platform, commands, owner):
    commands.merge_connection_settings(owner, "ai", {"mode": "endpoint", "url": "https://ai.test/v1", "key": "sk-1234"})
    commands.merge_connection_settings(owner, "ai", {"mode": "subscription"})
    row = settings_row(platform, owner)
    assert (row["ai_mode"], row["ai_base_url"], row["ai_key"], row["ai_model"]) == ("subscription", None, None, None)


def test_AIのモデル名が空ならClaude_Codeの既定(platform, commands, owner):
    commands.merge_connection_settings(
        owner, "ai", {"mode": "endpoint", "url": "https://ai.test/v1", "key": "sk-1234", "model": "m-1"}
    )
    commands.merge_connection_settings(owner, "ai", {"mode": "endpoint", "url": "https://ai.test/v1", "key": "sk-1234"})
    assert settings_row(platform, owner)["ai_model"] is None


def test_Gitの部分だけを置き換えAIの部分は残す(platform, commands, owner):
    platform.services.connection_settings.save(
        owner, {"ai_mode": "endpoint", "ai_base_url": "https://ai.test/v1", "ai_key": "sk-ai-key-3333", "ai_model": "m-2"}
    )
    commands.merge_connection_settings(
        owner,
        "git",
        {"kind": "github", "token": "ghp-4444", "name": "Taro", "email": "taro@example.com"},
    )
    row = settings_row(platform, owner)
    assert (row["ai_mode"], row["ai_base_url"], row["ai_key"], row["ai_model"]) == (
        "endpoint",
        "https://ai.test/v1",
        "sk-ai-key-3333",
        "m-2",
    )
    assert (row["git_kind"], row["git_host"], row["git_token"]) == ("github", "github.com", "ghp-4444")


def test_GitHubでホスト名を受けたら断り_接続設定は変わらない(platform, commands, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT})
    before = settings_row(platform, owner)
    payload = {"kind": "github", "host": "github.com", "name": "Taro", "email": "taro@example.com"}
    assert raised(lambda: commands.merge_connection_settings(owner, "git", payload)) == (
        400,
        "GitHub ではホスト名を指定しません",
    )
    assert settings_row(platform, owner) == before


def test_Gitの変更はトークンが空でも保存でき_登録済みのトークンを残す(platform, commands, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription"})
    payload = {"kind": "gitlab", "host": "gitlab.test", "name": "T", "email": "t@example.com"}
    commands.merge_connection_settings(owner, "git", payload)
    assert settings_row(platform, owner)["git_token"] is None
    commands.merge_connection_settings(owner, "git", {**payload, "token": "glpat-5555"})
    commands.merge_connection_settings(owner, "git", payload)
    assert settings_row(platform, owner)["git_token"] == "glpat-5555"


def test_clear_tokenは保存の処理の消す指定に渡る(platform, commands, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT})
    payload = {"kind": "gitlab", "host": "gitlab.test", "name": "T", "email": "t@example.com", "clear_token": True}
    result = commands.merge_connection_settings(owner, "git", payload)
    assert settings_row(platform, owner)["git_token"] is None
    assert result["git_token_masked"] == ""


def test_AIの変更は登録済みのGitHubの接続設定をgithub_comにして残す(platform, commands, owner):
    from applab.database import session_scope
    from applab.models import ConnectionSettings

    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT, "git_kind": "github"})
    with session_scope(platform.services.sessions) as db:
        db.get(ConnectionSettings, owner).git_host = "git.example.test"
    commands.merge_connection_settings(owner, "ai", {"mode": "subscription"})
    row = settings_row(platform, owner)
    assert (row["git_kind"], row["git_host"], row["git_token"]) == ("github", "github.com", "glpat-token-1111")


def test_Gitの種類がnoneならGitの部分を空にする(platform, commands, owner):
    platform.services.connection_settings.save(owner, {"ai_mode": "subscription", **GIT})
    commands.merge_connection_settings(owner, "git", {"kind": "none"})
    row = settings_row(platform, owner)
    assert row["ai_mode"] == "subscription"
    assert all(row[name] is None for name in GIT)


def test_AIの接続方式が未登録ならGitの変更は接続設定と同じ文言で断る(platform, commands):
    user = platform.add_user("hanako", ai=False)
    payload = {"kind": "gitlab", "host": "gitlab.test", "token": "glpat-1", "name": "H", "email": "h@example.com"}
    assert raised(lambda: commands.merge_connection_settings(user, "git", payload)) == (
        400,
        "AI の接続方式を選んでください",
    )


@pytest.mark.parametrize(
    ("part", "payload", "message"),
    [
        ("ai", {"mode": "endpoint", "url": "https://ai.test/v1"}, "キーは 1〜500 文字で入力してください"),
        ("ai", {"mode": "endpoint", "url": "ftp://ai.test", "key": "sk-1"}, "接続先の URL は http:// か https:// で始まるものにしてください"),
        ("ai", {"mode": "other"}, "AI の接続方式を選んでください"),
        ("git", {"kind": "gitlab", "host": "gitlab.test", "token": "t" * 501, "name": "T", "email": "t@example.com"}, "アクセストークンは 1〜500 文字で入力してください"),
        ("git", {"kind": "gitlab", "host": "", "name": "T", "email": "t@example.com"}, "Git のホスト名を入力してください"),
        ("git", {"kind": "github", "host": "github.com", "name": "T", "email": "t@example.com"}, "GitHub ではホスト名を指定しません"),
        ("git", {"kind": "gitlab", "host": "gitlab.test", "token": "t", "clear_token": True, "name": "T", "email": "t@example.com"}, "アクセストークンを消すときは、新しいアクセストークンを入れないでください"),
        ("git", {"kind": "gitlab", "host": "gitlab.test", "token": "t", "name": "T", "email": "bad"}, "メールアドレスの形式が正しくありません"),
        ("git", {"kind": "bitbucket"}, "Git の種類は GitLab か GitHub を選んでください"),
        ("git", {}, "Git の種類は GitLab か GitHub を選んでください"),
        ("other", {}, "変える接続設定を選んでください"),
    ],
)
def test_接続設定の一部の変更の入力の誤り(platform, commands, owner, part, payload, message):
    before = settings_row(platform, owner)
    assert raised(lambda: commands.merge_connection_settings(owner, part, payload)) == (400, message)
    assert settings_row(platform, owner) == before


# ---- 環境の作成、停止、削除 ----


def test_コマンドで作る環境は呼び出した環境の画面と同じ言語(platform, commands, owner):
    source = platform.services.environments.create_environment(owner, "ja-env", ui_language="ja")["id"]
    caller = commands.resolve_command_caller(platform.row(source)["internal_token"])
    created = commands.create_environment(caller, "new-env", None)
    writes = [call for call in platform.ui.calls if call[0] == "update_user_preferences"]
    assert writes[-1][2] == {"userLanguage": "ja"}
    assert platform.row(created["id"])["owner_id"] == owner


def test_呼び出した環境の言語を読めなければ英語で作る(platform, commands, caller):
    platform.ui.errors["get_user_preferences"] = ClaudecodeuiError("x")
    commands.create_environment(caller, "new-env", None)
    writes = [call for call in platform.ui.calls if call[0] == "update_user_preferences"]
    assert writes[-1][2] == {"userLanguage": "en"}


def test_コマンドの作成も画面と同じ規則で断る(commands, caller):
    assert raised(lambda: commands.create_environment(caller, "dev-env", None)) == (400, "その名前の環境があります")
    assert raised(lambda: commands.create_environment(caller, "new-env", ["none-set"])) == (
        400,
        "そのセットはありません: none-set",
    )
    assert raised(lambda: commands.create_environment(caller, "new-env", "base-set")) == (
        400,
        "セットの指定が正しくありません",
    )
    assert raised(lambda: commands.create_environment(caller, "Bad Name", None))[0] == 400


def test_呼び出した環境の停止と削除は応答を待ってから行う(platform, commands, caller, running):
    target = commands.resolve_target_environment(caller, "")
    commands.stop_environment(caller, target)
    assert platform.clock.sleeps == [2]
    assert platform.row(running)["state"] == "stopped"
    commands.delete_environment(caller, target)
    assert platform.clock.sleeps == [2, 2]
    assert platform.row(running) is None


def test_ほかの環境の停止と削除は待たない(platform, commands, caller, owner):
    other = platform.create_environment(owner, "other-env")
    target = commands.resolve_target_environment(caller, "other-env")
    commands.stop_environment(caller, target)
    commands.delete_environment(caller, target)
    assert platform.clock.sleeps == []
    assert platform.row(other) is None
