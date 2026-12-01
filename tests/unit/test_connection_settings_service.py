"""接続設定の処理の単体テスト。伏せ字化と、保存の検証。"""

import pytest

from applab.database import session_scope
from applab.errors import DomainError
from applab.models import ConnectionSettings
from applab.services.connection_settings import ConnectionSettingsService

mask = ConnectionSettingsService.mask_secret


@pytest.mark.parametrize(
    ("value", "last"),
    [("sk-abcdefghijkl-9876", "9876"), ("12345", "2345"), ("glpat-" + "x" * 490 + "wxyz", "wxyz")],
)
def test_キーとトークンは末尾4文字だけを残して伏せる(value, last):
    masked = mask(value)
    assert masked.endswith(last)
    assert masked != value
    hidden = masked[: -len(last)]
    assert hidden
    assert not set(hidden) & set(value[:-4])
    assert value[:-4] not in masked


@pytest.mark.parametrize("value", ["1", "12", "123", "1234"])
def test_4文字以下なら伏せ字だけにする(value):
    masked = mask(value)
    assert masked
    assert not set(masked) & set("1234")


@pytest.mark.parametrize("value", [None, ""])
def test_登録が無ければ空を返す(value):
    assert mask(value) == ""


def test_伏せ字から元の長さは分からない():
    assert len(mask("a" * 10 + "wxyz")) == len(mask("a" * 400 + "wxyz"))


@pytest.fixture
def user_id(platform):
    return platform.add_user("taro", ai=False)


def stored(platform, user_id):
    with session_scope(platform.services.sessions) as db:
        row = db.get(ConnectionSettings, user_id)
        if row is None:
            return None
        return {column.name: getattr(row, column.name) for column in ConnectionSettings.__table__.columns}


def test_保存していなければ空の内容を返す(platform, user_id):
    view = platform.services.connection_settings.get(user_id)
    assert view["ai_mode"] == ""
    assert view["ai_key_masked"] == ""
    assert view["git_token_masked"] == ""
    assert stored(platform, user_id) is None


def test_キーとトークンは元の値のまま保存し_返すときは伏せる(platform, user_id):
    service = platform.services.connection_settings
    view = service.save(
        user_id,
        {
            "ai_mode": "endpoint",
            "ai_base_url": "https://ai.test/v1",
            "ai_key": "sk-ai-key-secret-1234",
            "git_kind": "github",
            "git_host": "github.test",
            "git_token": "ghp-token-secret-5678",
            "git_user_name": "Taro",
            "git_user_email": "taro@applab.test",
        },
    )
    row = stored(platform, user_id)
    assert row["ai_key"] == "sk-ai-key-secret-1234"
    assert row["git_token"] == "ghp-token-secret-5678"
    for result in (view, service.get(user_id)):
        assert "sk-ai-key-secret-1234" not in repr(result)
        assert "ghp-token-secret-5678" not in repr(result)
        assert result["ai_key_masked"].endswith("1234")
        assert result["git_token_masked"].endswith("5678")


def test_検証に失敗したら何も保存しない(platform, user_id):
    service = platform.services.connection_settings
    service.save(user_id, {"ai_mode": "subscription"})
    with pytest.raises(DomainError):
        service.save(user_id, {"ai_mode": "endpoint", "ai_base_url": "ftp://ai.test", "ai_key": "key"})
    assert stored(platform, user_id)["ai_mode"] == "subscription"
    assert stored(platform, user_id)["ai_base_url"] is None


def test_接続設定は利用者ごとに別(platform, user_id):
    other = platform.add_user("jiro", ai=False)
    service = platform.services.connection_settings
    service.save(user_id, {"ai_mode": "endpoint", "ai_base_url": "https://ai.test", "ai_key": "sk-taro-key-1111"})
    assert service.get(other)["ai_mode"] == ""
    service.save(other, {"ai_mode": "subscription"})
    assert service.get(user_id)["ai_mode"] == "endpoint"
    assert service.get(user_id)["ai_key_masked"].endswith("1111")


GIT = {
    "ai_mode": "subscription",
    "git_kind": "gitlab",
    "git_host": "git.test",
    "git_token": "token-0001",
    "git_user_name": "太郎",
    "git_user_email": "taro@example.test",
}


def test_本番環境があるあいだはメールアドレスを消せない(platform):
    from applab.models import ProductionEnvironment

    owner = platform.add_user("taro")
    service = platform.services.connection_settings
    service.save(owner, GIT)
    environment_id = platform.create_environment(owner)
    # 本番環境が無ければ消せる
    service.save(owner, {"ai_mode": "subscription"})
    service.save(owner, GIT)
    with session_scope(platform.services.sessions) as db:
        db.add(ProductionEnvironment(environment_id=environment_id, state="running", memory_gb=2, cpus=1, subnet_index=0))
    with pytest.raises(DomainError) as caught:
        service.save(owner, {"ai_mode": "subscription"})
    assert (caught.value.status, caught.value.message, caught.value.field) == (
        400,
        "本番環境があるあいだは、Git の接続先とメールアドレスを消せません",
        "git_user_email",
    )
    assert service.get(owner)["git_user_email"] == "taro@example.test"
    # メールアドレスを残す変更はできる
    service.save(owner, {**GIT, "git_user_email": "new@example.test"})
    assert service.get(owner)["git_user_email"] == "new@example.test"
    # Git のホストの変更は通す
    service.save(owner, {**GIT, "git_host": "gitlab.example.test:8443"})
    assert service.get(owner)["git_host"] == "gitlab.example.test:8443"
    # メールアドレスを空にする保存（Git の種類を残したまま）は断る
    with pytest.raises(DomainError) as caught:
        service.save(owner, {**GIT, "git_user_email": ""})
    assert caught.value.field == "git_user_email"


# ---- 接続設定の Git の値の読み取り ----


def row_of(**values):
    return ConnectionSettings(user_id=1, ai_mode="subscription", **values)


def test_Gitの値の読み取りは行が無ければすべて空():
    from applab.services.connection_settings import read_git_connection

    assert read_git_connection(None) == {"kind": "", "host": "", "token": "", "user_name": "", "user_email": ""}


def test_Gitの値の読み取りは種類が空ならすべて空():
    from applab.services.connection_settings import read_git_connection

    assert read_git_connection(row_of()) == {"kind": "", "host": "", "token": "", "user_name": "", "user_email": ""}


def test_Gitの値の読み取りは種類がGitHubなら行のホスト名にかかわらずgithub_com():
    from applab.services.connection_settings import read_git_connection

    row = row_of(git_kind="github", git_host="git.example.test", git_token="t-1", git_user_name="n", git_user_email="a@b.test")
    assert read_git_connection(row) == {
        "kind": "github",
        "host": "github.com",
        "token": "t-1",
        "user_name": "n",
        "user_email": "a@b.test",
    }


def test_Gitの値の読み取りは種類がGitLabなら行の値():
    from applab.services.connection_settings import read_git_connection

    row = row_of(git_kind="gitlab", git_host="gitlab.example.test", git_token="t-2", git_user_name="n", git_user_email="a@b.test")
    assert read_git_connection(row)["host"] == "gitlab.example.test"
    assert read_git_connection(row)["token"] == "t-2"


def test_Gitの値の読み取りはトークンが無ければ空():
    from applab.services.connection_settings import read_git_connection

    row = row_of(git_kind="gitlab", git_host="gitlab.example.test", git_user_name="n", git_user_email="a@b.test")
    assert read_git_connection(row)["token"] == ""


# ---- 接続設定の Git の部分の検証 ----

validate = ConnectionSettingsService.validate_git_connection
GITLAB = {
    "git_kind": "gitlab",
    "git_host": "gitlab.example.test",
    "git_token": "",
    "git_user_name": "太郎",
    "git_user_email": "taro@example.test",
}
CLEAR = "アクセストークンを消すときは、新しいアクセストークンを入れないでください"


def test_Gitの部分の検証は種類が空ならすべて空にする():
    stored_row = row_of(git_kind="gitlab", git_host="h.test", git_token="t", git_user_name="n", git_user_email="a@b.test")
    assert validate({"git_kind": "", "git_token": "x", "clear_git_token": True}, stored_row) == {
        "git_kind": None,
        "git_host": None,
        "git_token": None,
        "git_user_name": None,
        "git_user_email": None,
    }


@pytest.mark.parametrize(
    ("change", "message", "field"),
    [
        # 上から順に確かめ、最初に当たったもので断る
        ({"git_kind": "svn", "git_host": "", "git_user_email": "bad"}, "Git の種類は GitLab か GitHub を選んでください", "git_kind"),
        ({"git_host": "", "git_token": "t", "clear_git_token": True}, "Git のホスト名を入力してください", "git_host"),
        ({"git_token": "t" * 501, "clear_git_token": True, "git_user_name": ""}, CLEAR, "git_token"),
        ({"git_token": "t" * 501, "git_user_name": ""}, "アクセストークンは 1〜500 文字で入力してください", "git_token"),
        ({"git_user_name": "", "git_user_email": "bad"}, "名前は 1〜50 文字で入力してください", "git_user_name"),
        ({"git_user_email": "bad"}, "メールアドレスの形式が正しくありません", "git_user_email"),
    ],
)
def test_Gitの部分の検証の順と文言(change, message, field):
    with pytest.raises(DomainError) as caught:
        validate({**GITLAB, **change}, None)
    assert (caught.value.status, caught.value.message, caught.value.field) == (400, message, field)


def test_GitHubなら送られたホスト名を使わずgithub_comにする():
    result = validate({**GITLAB, "git_kind": "github", "git_host": "anything.example.test"}, None)
    assert result["git_host"] == "github.com"
    assert validate({**GITLAB, "git_kind": "github", "git_host": ""}, None)["git_host"] == "github.com"


def test_トークンが空なら登録済みを残し_登録済みが無ければトークンなし():
    stored_row = row_of(git_kind="gitlab", git_host="h.test", git_token="old-token", git_user_name="n", git_user_email="a@b.test")
    assert validate(GITLAB, stored_row)["git_token"] == "old-token"
    assert validate(GITLAB, None)["git_token"] is None
    assert validate({**GITLAB, "git_token": "new-token"}, stored_row)["git_token"] == "new-token"
    # 種類を変えても、トークンが空なら登録済みを残す
    assert validate({**GITLAB, "git_kind": "github"}, stored_row)["git_token"] == "old-token"


def test_消す指定なら登録済みのトークンを消す():
    stored_row = row_of(git_kind="gitlab", git_host="h.test", git_token="old-token", git_user_name="n", git_user_email="a@b.test")
    assert validate({**GITLAB, "clear_git_token": True}, stored_row)["git_token"] is None


def test_トークンが無い接続設定を保存でき_取得の伏せ字は空(platform, user_id):
    service = platform.services.connection_settings
    view = service.save(user_id, {"ai_mode": "subscription", **GITLAB})
    assert view["git_token_masked"] == ""
    assert stored(platform, user_id)["git_token"] is None
    assert service.get(user_id)["git_token_masked"] == ""


def test_消す指定と新しいトークンを同時に受けたら断り_接続設定は変わらない(platform, user_id):
    service = platform.services.connection_settings
    service.save(user_id, {"ai_mode": "subscription", **GITLAB, "git_token": "token-0001"})
    before = stored(platform, user_id)
    with pytest.raises(DomainError) as caught:
        service.save(
            user_id,
            {"ai_mode": "subscription", **GITLAB, "git_host": "other.test", "git_token": "token-0002", "clear_git_token": True},
        )
    assert (caught.value.message, caught.value.field) == (CLEAR, "git_token")
    assert stored(platform, user_id) == before


def test_GitHubの接続設定は保存でgithub_comを書き_取得もgithub_comを返す(platform, user_id):
    service = platform.services.connection_settings
    view = service.save(user_id, {"ai_mode": "subscription", **GITLAB, "git_kind": "github", "git_host": "x.test"})
    assert view["git_host"] == "github.com"
    assert stored(platform, user_id)["git_host"] == "github.com"
    # 旧い行に別のホスト名が残っていても、取得では github.com を返す
    with session_scope(platform.services.sessions) as db:
        db.get(ConnectionSettings, user_id).git_host = "git.example.test"
    assert service.get(user_id)["git_host"] == "github.com"


def test_本番環境があってもトークンだけを消す保存は通り_種類を空にする保存は断る(platform):
    from applab.models import ProductionEnvironment

    owner = platform.add_user("taro")
    service = platform.services.connection_settings
    service.save(owner, GIT)
    environment_id = platform.create_environment(owner)
    with session_scope(platform.services.sessions) as db:
        db.add(ProductionEnvironment(environment_id=environment_id, state="running", memory_gb=2, cpus=1, subnet_index=0))
    view = service.save(owner, {**GIT, "git_token": "", "clear_git_token": True})
    assert view["git_token_masked"] == ""
    assert stored(platform, owner)["git_token"] is None
    with pytest.raises(DomainError) as caught:
        service.save(owner, {**GIT, "git_kind": ""})
    assert caught.value.message == "本番環境があるあいだは、Git の接続先とメールアドレスを消せません"
