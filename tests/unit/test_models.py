"""データクラスと DB の制約（一意、参照、値の範囲）の単体テスト。"""

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from applab.database import create_session_factory, engine_of, session_scope
from datetime import datetime

from applab.models import (
    AppViewer,
    ConnectionSettings,
    Environment,
    EnvironmentSkillSet,
    NasMount,
    ProductionDotenvItem,
    ProductionEnvironment,
    PublishedApp,
    RelayRecord,
    ReleasedVersion,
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


def test_空のDBに12のテーブルが作られる(sessions):
    assert set(inspect(engine_of(sessions)).get_table_names()) == {
        "users",
        "connection_settings",
        "environments",
        "environment_skill_sets",
        "production_environments",
        "released_versions",
        "production_dotenv_items",
        "relay_records",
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


@pytest.mark.parametrize("missing", ["git_host", "git_user_name", "git_user_email"])
def test_Gitの種類があるときはホストと名前とメールが要る(sessions, owner, missing):
    git = {"git_host": "git.test", "git_token": "t", "git_user_name": "n", "git_user_email": "a@b.test"}
    git[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription", git_kind="github", **git))


def test_GitLabでトークンの無い接続設定を保存できる(sessions, owner):
    git = {"git_host": "git.test", "git_user_name": "n", "git_user_email": "a@b.test"}
    add(sessions, ConnectionSettings(user_id=owner, ai_mode="subscription", git_kind="gitlab", **git))
    with session_scope(sessions) as db:
        row = db.get(ConnectionSettings, owner)
        assert row.git_kind == "gitlab" and row.git_token is None


def test_環境の警告の既定は偽(sessions, env):
    with session_scope(sessions) as db:
        row = db.get(Environment, env)
        assert (row.warning_nas, row.warning_docker) == (False, False)
        assert row.warning_project is False
        assert row.busy_operation is None and row.error_message is None and row.ui_password is None


def test_環境はセットと最初の会話の列を持たない(sessions, env):
    columns = {column["name"] for column in inspect(engine_of(sessions)).get_columns("environments")}
    assert not columns & {
        "set_name",
        "set_version",
        "warning_first_conversation",
        "first_conversation_id",
        "first_conversation_opened",
    }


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


def test_環境に入れたセットは環境とセットの名前の組で1つ(sessions, owner, env):
    add(sessions, EnvironmentSkillSet(environment_id=env, set_name="s1", set_version="pending"))
    add(sessions, EnvironmentSkillSet(environment_id=env, set_name="s2", set_version="a" * 40))
    with pytest.raises(IntegrityError):
        add(sessions, EnvironmentSkillSet(environment_id=env, set_name="s1", set_version="pending"))
    other = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    add(sessions, EnvironmentSkillSet(environment_id=other, set_name="s1", set_version="pending"))


@pytest.mark.parametrize("missing", ["environment_id", "set_name", "set_version"])
def test_環境に入れたセットの必須の項目は空にできない(sessions, env, missing):
    values = {"environment_id": env, "set_name": "s1", "set_version": "pending"}
    values[missing] = None
    with pytest.raises(IntegrityError):
        add(sessions, EnvironmentSkillSet(**values))


def test_環境に入れたセットは登録済みの環境にだけ付けられる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, EnvironmentSkillSet(environment_id=999, set_name="s1", set_version="pending"))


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


def production(environment_id, subnet=0, **values):
    values = {"state": "creating", "memory_gb": 2, "cpus": 1, **values}
    return ProductionEnvironment(environment_id=environment_id, subnet_index=subnet, **values)


@pytest.fixture
def prod(sessions, env):
    return add(sessions, production(env))[0][0]


COMMIT_A = "a" * 40
COMMIT_B = "0123456789abcdef0123456789abcdef01234567"


def test_本番環境の既定値(sessions, prod):
    with session_scope(sessions) as db:
        row = db.get(ProductionEnvironment, prod)
        assert row.monitoring_state == "unmonitored"
        assert row.consecutive_failures == 0
        assert row.down_notified is False
        assert row.startup_wait_minutes == 2
        assert (row.warning_nas, row.warning_docker, row.warning_mail) == (False, False, False)
        assert row.busy_operation is None and row.previous_dotenv is None


def test_本番環境は環境1つにつき1つまで(sessions, env, prod):
    with pytest.raises(IntegrityError):
        add(sessions, production(env, subnet=1))


def test_本番環境の区画は重複できない(sessions, owner, prod):
    second = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    with pytest.raises(IntegrityError):
        add(sessions, production(second, subnet=0))
    add(sessions, production(second, subnet=1))


def test_本番環境は登録済みの環境にだけ作れる(sessions):
    with pytest.raises(IntegrityError):
        add(sessions, production(999))


@pytest.mark.parametrize(
    "state", ["creating", "running", "releasing", "rolling_back", "changing", "stopped", "startup_failed", "error"]
)
def test_本番環境の状態は8つの値(sessions, env, state):
    add(sessions, production(env, state=state))


@pytest.mark.parametrize(
    "values",
    [
        {"state": "deleting"},
        {"monitoring_state": "unknown"},
        {"consecutive_failures": -1},
        {"memory_gb": 0},
        {"cpus": 0},
        {"startup_wait_minutes": 0},
        {"startup_wait_minutes": 31},
    ],
)
def test_本番環境の値の範囲(sessions, env, values):
    with pytest.raises(IntegrityError):
        add(sessions, production(env, **values))


def test_起動を待つ時間の境界は通る(sessions, owner, env):
    add(sessions, production(env, startup_wait_minutes=30))
    second = add(sessions, environment(owner, name="second", port=21001, subnet=1, token="token-2"))[0][0]
    add(sessions, production(second, subnet=1, startup_wait_minutes=1))


def version(production_id, kind="current", commit=COMMIT_A):
    return ReleasedVersion(production_id=production_id, kind=kind, commit=commit, released_at=datetime(2026, 11, 30))


def test_リリースした版は区分ごとに1つ(sessions, prod):
    add(sessions, version(prod), version(prod, "previous", COMMIT_B))
    with pytest.raises(IntegrityError):
        add(sessions, version(prod, "current", COMMIT_B))


@pytest.mark.parametrize("values", [{"kind": "older"}, {"commit": "a" * 39}, {"commit": "A" * 40}, {"commit": "g" * 40}])
def test_リリースした版の区分とコミットの形(sessions, prod, values):
    with pytest.raises(IntegrityError):
        add(sessions, version(prod, **values))


def test_本番のenvの項目の名前は本番環境の中で1つ(sessions, owner, prod):
    add(sessions, ProductionDotenvItem(production_id=prod, name="DB_PASSWORD", value="x", is_secret=True))
    with pytest.raises(IntegrityError):
        add(sessions, ProductionDotenvItem(production_id=prod, name="DB_PASSWORD", value="y", is_secret=False))


def test_中継の記録の操作の種類とコマンドの長さ(sessions, prod):
    now = datetime(2026, 11, 30)
    add(sessions, RelayRecord(production_id=prod, recorded_at=now, operation="exec", command="ls", refused=False))
    with pytest.raises(IntegrityError):
        add(sessions, RelayRecord(production_id=prod, recorded_at=now, operation="", refused=False))
    # exec の作成の本文に Cmd が無ければ、空の文字列で記録する
    add(sessions, RelayRecord(production_id=prod, recorded_at=now, operation="exec", command="", refused=False))
    with pytest.raises(IntegrityError):
        add(sessions, RelayRecord(production_id=prod, recorded_at=now, operation="exec", command="c" * 4001, refused=False))


def test_公開アプリは本番環境にも登録でき_環境と同じ名前でもよい(sessions, env, prod):
    add(sessions, app(env), PublishedApp(production_id=prod, name="web-app", internal_port=3000, public_port=20001))


def test_本番環境の公開アプリの名前と中のポートは本番環境の中で重複できない(sessions, prod):
    add(sessions, PublishedApp(production_id=prod, name="web-app", internal_port=3000, public_port=20001))
    with pytest.raises(IntegrityError):
        add(sessions, PublishedApp(production_id=prod, name="web-app", internal_port=3001, public_port=20002))
    with pytest.raises(IntegrityError):
        add(sessions, PublishedApp(production_id=prod, name="other", internal_port=3000, public_port=20002))


def test_公開アプリは環境と本番環境のどちらか一方に属する(sessions, env, prod):
    with pytest.raises(IntegrityError):
        add(sessions, PublishedApp(environment_id=env, production_id=prod, name="both", internal_port=3000, public_port=20001))
    with pytest.raises(IntegrityError):
        add(sessions, PublishedApp(name="none", internal_port=3000, public_port=20001))


def test_NASのマウントは環境と本番環境のどちらか一方に属する(sessions, env, prod):
    add(sessions, NasMount(production_id=prod, nas_path="a", target_path="/mnt/nas/a", read_only=False))
    add(sessions, NasMount(environment_id=env, nas_path="a", target_path="/mnt/nas/a", read_only=False))
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(production_id=prod, nas_path="b", target_path="/mnt/nas/a", read_only=True))
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(environment_id=env, production_id=prod, nas_path="c", target_path="/mnt/nas/c", read_only=True))
    with pytest.raises(IntegrityError):
        add(sessions, NasMount(nas_path="d", target_path="/mnt/nas/d", read_only=True))


def test_本番環境を消すと版と項目と記録と公開アプリとNASのマウントも消える(sessions, env, prod):
    add(
        sessions,
        version(prod),
        ProductionDotenvItem(production_id=prod, name="A", value="1", is_secret=False),
        RelayRecord(production_id=prod, recorded_at=datetime(2026, 11, 30), operation="logs", refused=False),
        PublishedApp(production_id=prod, name="web-app", internal_port=3000, public_port=20001),
        NasMount(production_id=prod, nas_path="a", target_path="/mnt/nas/a", read_only=False),
    )
    with session_scope(sessions) as db:
        db.delete(db.get(ProductionEnvironment, prod))
    with session_scope(sessions) as db:
        for model in (ReleasedVersion, ProductionDotenvItem, RelayRecord, PublishedApp, NasMount):
            assert db.query(model).count() == 0
        assert db.get(Environment, env) is not None
