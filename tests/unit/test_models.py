"""データクラスと DB の制約（一意、参照、値の範囲）の単体テスト。"""

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from applab.database import create_session_factory, engine_of, session_scope
from applab.models import (
    AppViewer,
    ConnectionSettings,
    Environment,
    NasMount,
    PublishedApp,
    SharePermission,
    User,
)


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "applab.db"))
    yield factory
    engine_of(factory).dispose()


def add(sessions, *rows):
    """行を追加して確定し、主キーを返す。"""
    with session_scope(sessions) as db:
        for row in rows:
            db.add(row)
        db.flush()
        return [inspect(row).identity for row in rows]


def user(username="taro", **values):
    values = {"display_name": "太郎", "password_hash": "hash", "role": "user", **values}
    return User(username=username, **values)


def environment(owner_id, name="dev-env", port=21000, subnet=0, token="token-1", **values):
    values = {"state": "creating", **values}
    return Environment(
        owner_id=owner_id, name=name, screen_port=port, subnet_index=subnet, internal_token=token, **values
    )


@pytest.fixture
def owner(sessions):
    return add(sessions, user())[0][0]


@pytest.fixture
def env(sessions, owner):
    return add(sessions, environment(owner))[0][0]


def test_空のDBに7つのテーブルが作られる(sessions):
    assert set(inspect(engine_of(sessions)).get_table_names()) == {
        "users",
        "connection_settings",
        "environments",
        "published_apps",
        "app_viewers",
        "share_permissions",
        "nas_mounts",
    }


def test_利用者の既定は有効(sessions, owner):
    with session_scope(sessions) as db:
        assert db.get(User, owner).is_active is True


def test_ユーザー名は重複できない(sessions, owner):
    with pytest.raises(IntegrityError):
        add(sessions, user())


@pytest.mark.parametrize("missing", ["username", "display_name", "password_hash", "role"])
def test_利用者の必須の項目は空にできない(sessions, missing):
    values = {"username": "jiro", "display_name": "次郎", "password_hash": "hash", "role": "user"}
    values[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, User(**values))


def test_役割はadminかuserだけ(sessions):
    add(sessions, user("admin-1", role="admin"))
    with pytest.raises(IntegrityError):
        add(sessions, user("other", role="owner"))


def test_接続設定は利用者ごとに1組(sessions, owner):
    add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription"))
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription"))


def test_接続設定は登録済みの利用者にだけ付けられる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=999, ai_mode="subscription"))


def test_AIの接続方式はendpointかsubscriptionだけ(sessions, owner):
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="other"))
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode=None))


@pytest.mark.parametrize("values", [{"ai_key": "key"}, {"ai_base_url": "https://ai.test"}, {}])
def test_endpointのときは接続先とキーが要る(sessions, owner, values):
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="endpoint", **values))


def test_endpointで接続先とキーがあれば保存できる(sessions, owner):
    add(sessions, ConnectionSettings(user_id=owner, ai_mode="endpoint", ai_base_url="https://ai.test", ai_key="key"))
    with session_scope(sessions) as db:
        assert db.get(ConnectionSettings, owner).ai_key == "key"


def test_Gitの種類はgitlabかgithubか空(sessions, owner):
    git = {"git_host": "git.test", "git_token": "t", "git_user_name": "n", "git_user_email": "a@b.test"}
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription", git_kind="svn", **git))
    add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription", git_kind="gitlab", **git))


@pytest.mark.parametrize("missing", ["git_host", "git_token", "git_user_name", "git_user_email"])
def test_Gitの種類があるときはホストとトークンと名前とメールが要る(sessions, owner, missing):
    git = {"git_host": "git.test", "git_token": "t", "git_user_name": "n", "git_user_email": "a@b.test"}
    git[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription", git_kind="github", **git))


def test_環境の警告の既定は偽(sessions, env):
    with session_scope(sessions) as db:
        row = db.get(Environment, env)
        assert (row.warning_first_conversation, row.warning_nas, row.warning_docker) == (False, False, False)
        assert row.busy_operation is None and row.error_message is None and row.ui_password is None


def test_環境は登録済みの利用者にだけ持たせられる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, environment(999))


def test_環境の名前は同じ持ち主の中で重複できない(sessions, owner, env):
    with pytest.raises(IntegrityError):
        add(sessions, environment(owner, port=21001, subnet=1, token="token-2"))


def test_環境の名前は持ち主が違えば同じでもよい(sessions, env):
    other = add(sessions, user("jiro"))[0][0]
    add(sessions, environment(other, port=21001, subnet=1, token="token-2"))


@pytest.mark.parametrize(
    "values",
    [
        {"port": 21000, "subnet": 1, "token": "token-2"},
        {"port": 21001, "subnet": 0, "token": "token-2"},
        {"port": 21001, "subnet": 1, "token": "token-1"},
    ],
)
def test_画面用のポートと区画と合言葉は重複できない(sessions, owner, env, values):
    with pytest.raises(IntegrityError):
        add(sessions, environment(owner, name="second", **values))


def test_環境の状態は4つの値だけ(sessions, owner):
    for index, state in enumerate(["creating", "running", "stopped", "error"]):
        add(sessions, environment(owner, name=f"env-{index}", port=21000 + index, subnet=index, token=str(index), state=state))
    with pytest.raises(IntegrityError):
        add(sessions, environment(owner, name="bad", port=21999, subnet=99, token="bad", state="deleted"))


def test_セットを選んだ環境は取り込んだ版が要る(sessions, owner):
    with pytest.raises(IntegrityError):
        add(sessions, environment(owner, set_name="base-set", set_version=None))
    add(sessions, environment(owner, set_name="base-set", set_version="a" * 40))


@pytest.mark.parametrize("missing", ["owner_id", "name", "state", "screen_port", "subnet_index", "internal_token"])
def test_環境の必須の項目は空にできない(sessions, owner, missing):
    values = {
        "owner_id": owner,
        "name": "dev-env",
        "state": "creating",
        "screen_port": 21000,
        "subnet_index": 0,
        "internal_token": "token-1",
    }
    values[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, Environment(**values))


def app(environment_id, name="web-app", internal=3000, public=20000, **values):
    return PublishedApp(environment_id=environment_id, name=name, internal_port=internal, public_port=public, **values)


def test_公開アプリの開ける人の範囲の既定は指定した人だけ(sessions, env):
    app_id = add(sessions, app(env))[0][0]
    with session_scope(sessions) as db:
        assert db.get(PublishedApp, app_id).visibility == "specified"


def test_公開アプリは登録済みの環境にだけ付けられる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, app(999))


@pytest.mark.parametrize(
    "values",
    [
        {"name": "web-app", "internal": 3001, "public": 20001},
        {"name": "other", "internal": 3000, "public": 20001},
        {"name": "other", "internal": 3001, "public": 20000},
    ],
)
def test_公開アプリの名前とポートは重複できない(sessions, env, values):
    add(sessions, app(env))
    with pytest.raises(IntegrityError):
        add(sessions, app(env, **values))


def test_公開アプリの名前と中のポートは環境が違えば同じでもよい(sessions, owner, env):
    second = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    add(sessions, app(env), app(second, public=20001))


def test_公開用のポートは環境が違っても重複できない(sessions, owner, env):
    second = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    add(sessions, app(env))
    with pytest.raises(IntegrityError):
        add(sessions, app(second, name="other", internal=3001, public=20000))


@pytest.mark.parametrize("port", [1023, 65536, 0])
def test_公開アプリの中のポートは1024から65535(sessions, env, port):
    with pytest.raises(IntegrityError):
        add(sessions, app(env, internal=port))


def test_公開アプリの中のポートの境界は通る(sessions, env):
    add(sessions, app(env, name="low", internal=1024, public=20000), app(env, name="high", internal=65535, public=20001))


def test_開ける人の範囲はallかspecifiedだけ(sessions, env):
    add(sessions, app(env, visibility="all"))
    with pytest.raises(IntegrityError):
        add(sessions, app(env, name="other", internal=3001, public=20001, visibility="nobody"))


def test_開ける人は同じ人を2度は入れられない(sessions, owner, env):
    app_id = add(sessions, app(env))[0][0]
    add(sessions, AppViewer(app_id=app_id, user_id=owner))
    with pytest.raises(IntegrityError):
        add(sessions, AppViewer(app_id=app_id, user_id=owner))


def test_開ける人は登録済みのアプリと利用者だけ(sessions, owner, env):
    app_id = add(sessions, app(env))[0][0]
    with pytest.raises(IntegrityError):
        add(sessions, AppViewer(app_id=app_id, user_id=999))
    with pytest.raises(IntegrityError):
        add(sessions, AppViewer(app_id=999, user_id=owner))


def test_共有の権限は環境と利用者の組で1つ(sessions, owner, env):
    add(sessions, SharePermission(environment_id=env, user_id=owner, permission="write"))
    with pytest.raises(IntegrityError):
        add(sessions, SharePermission(environment_id=env, user_id=owner, permission="read"))


def test_共有の権限はreadかwriteだけ(sessions, owner, env):
    with pytest.raises(IntegrityError):
        add(sessions, SharePermission(environment_id=env, user_id=owner, permission="admin"))
    with pytest.raises(IntegrityError):
        add(sessions, SharePermission(environment_id=env, user_id=owner, permission=None))


def test_共有の権限は登録済みの環境と利用者だけ(sessions, owner, env):
    with pytest.raises(IntegrityError):
        add(sessions, SharePermission(environment_id=999, user_id=owner, permission="read"))
    with pytest.raises(IntegrityError):
        add(sessions, SharePermission(environment_id=env, user_id=999, permission="read"))


def test_NASのマウント先は同じ環境の中で重複できない(sessions, owner, env):
    add(sessions, NasMount(environment_id=env, nas_path="a", target_path="/mnt/nas/a", read_only=False))
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(environment_id=env, nas_path="b", target_path="/mnt/nas/a", read_only=True))
    second = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    add(sessions, NasMount(environment_id=second, nas_path="a", target_path="/mnt/nas/a", read_only=False))


@pytest.mark.parametrize("missing", ["nas_path", "target_path", "read_only"])
def test_NASのマウントの必須の項目は空にできない(sessions, env, missing):
    values = {"nas_path": "a", "target_path": "/mnt/nas/a", "read_only": False}
    values[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(environment_id=env, **values))


def test_NASのマウントは登録済みの環境にだけ付けられる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(environment_id=999, nas_path="a", target_path="/mnt/nas/a", read_only=False))
