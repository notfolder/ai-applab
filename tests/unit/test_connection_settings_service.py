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
