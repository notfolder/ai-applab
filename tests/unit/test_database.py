"""DB への接続、テーブルの作成、トランザクション、一緒に削除の単体テスト。"""

import os

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from applab.database import create_session_factory, engine_of, session_scope
from applab.models import AppViewer, Environment, NasMount, PublishedApp, SharePermission, User


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "data" / "applab.db"))
    yield factory
    engine_of(factory).dispose()


def count(sessions, model):
    with session_scope(sessions) as db:
        return db.scalar(select(func.count()).select_from(model))


def populate(sessions):
    """利用者 2 人、環境 2 つ、それぞれに公開アプリ、開ける人、共有の権限、NAS のマウントを作る。"""
    with session_scope(sessions) as db:
        owner = User(username="taro", display_name="太郎", password_hash="h", role="user")
        guest = User(username="jiro", display_name="次郎", password_hash="h", role="user")
        db.add_all([owner, guest])
        db.flush()
        ids = []
        for index in range(2):
            environment = Environment(
                owner_id=owner.id,
                name=f"env-{index}",
                state="running",
                screen_port=21000 + index,
                subnet_index=index,
                internal_token=f"token-{index}",
            )
            db.add(environment)
            db.flush()
            app = PublishedApp(environment_id=environment.id, name="web", internal_port=3000, public_port=20000 + index)
            db.add(app)
            db.flush()
            db.add_all(
                [
                    AppViewer(app_id=app.id, user_id=owner.id),
                    AppViewer(app_id=app.id, user_id=guest.id),
                    SharePermission(environment_id=environment.id, user_id=owner.id, permission="write"),
                    SharePermission(environment_id=environment.id, user_id=guest.id, permission="read"),
                    NasMount(environment_id=environment.id, nas_path="a", target_path="/mnt/nas/a", read_only=True),
                ]
            )
            ids.append((environment.id, app.id))
        return owner.id, guest.id, ids


def test_フォルダとファイルが無ければ作る(tmp_path):
    path = tmp_path / "new" / "folder" / "applab.db"
    factory = create_session_factory(str(path))
    try:
        assert os.path.isfile(path)
        assert isinstance(engine_of(factory), Engine)
        assert count(factory, User) == 0
    finally:
        engine_of(factory).dispose()


def test_もう一度接続しても中身は残る(tmp_path):
    path = str(tmp_path / "applab.db")
    first = create_session_factory(path)
    with session_scope(first) as db:
        db.add(User(username="taro", display_name="太郎", password_hash="h", role="user"))
    engine_of(first).dispose()
    second = create_session_factory(path)
    try:
        assert count(second, User) == 1
    finally:
        engine_of(second).dispose()


def test_参照の確認が接続ごとに有効になっている(sessions):
    with session_scope(sessions) as db:
        assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_正常に終われば確定する(sessions):
    with session_scope(sessions) as db:
        db.add(User(username="taro", display_name="太郎", password_hash="h", role="user"))
    assert count(sessions, User) == 1


def test_例外なら取り消して例外をそのまま出す(sessions):
    with pytest.raises(RuntimeError):
        with session_scope(sessions) as db:
            db.add(User(username="taro", display_name="太郎", password_hash="h", role="user"))
            db.flush()
            raise RuntimeError("中止")
    assert count(sessions, User) == 0


def test_一意制約の違反は同じトランザクションの変更ごと取り消す(sessions):
    with session_scope(sessions) as db:
        db.add(User(username="taro", display_name="太郎", password_hash="h", role="user"))
    with pytest.raises(IntegrityError):
        with session_scope(sessions) as db:
            db.add(User(username="jiro", display_name="次郎", password_hash="h", role="user"))
            db.flush()
            db.add(User(username="taro", display_name="重複", password_hash="h", role="user"))
    assert count(sessions, User) == 1


def test_環境の削除で公開アプリと開ける人と共有の権限とNASのマウントが一緒に消える(sessions):
    _owner, _guest, ((first_env, _first_app), (_second_env, _second_app)) = populate(sessions)
    with session_scope(sessions) as db:
        db.execute(delete(Environment).where(Environment.id == first_env))
    assert count(sessions, Environment) == 1
    assert count(sessions, PublishedApp) == 1
    assert count(sessions, AppViewer) == 2
    assert count(sessions, SharePermission) == 2
    assert count(sessions, NasMount) == 1
    assert count(sessions, User) == 2


def test_ORMで環境を消しても一緒に消える(sessions):
    _owner, _guest, ((first_env, _a), _second) = populate(sessions)
    with session_scope(sessions) as db:
        db.delete(db.get(Environment, first_env))
    assert count(sessions, PublishedApp) == 1
    assert count(sessions, AppViewer) == 2
    assert count(sessions, SharePermission) == 2
    assert count(sessions, NasMount) == 1


def test_公開アプリの削除で開ける人が一緒に消える(sessions):
    _owner, _guest, ((_env, first_app), _second) = populate(sessions)
    with session_scope(sessions) as db:
        db.execute(delete(PublishedApp).where(PublishedApp.id == first_app))
    assert count(sessions, PublishedApp) == 1
    assert count(sessions, AppViewer) == 2
    assert count(sessions, Environment) == 2


def test_環境を持つ利用者の行は消せない(sessions):
    owner, _guest, _ids = populate(sessions)
    with pytest.raises(IntegrityError):
        with session_scope(sessions) as db:
            db.execute(delete(User).where(User.id == owner))
    assert count(sessions, User) == 2


OLD_PUBLISHED_APPS = """CREATE TABLE published_apps (
    id INTEGER NOT NULL, environment_id INTEGER NOT NULL, name TEXT NOT NULL, internal_port INTEGER NOT NULL,
    public_port INTEGER NOT NULL, visibility TEXT NOT NULL,
    PRIMARY KEY (id), UNIQUE (environment_id, name), UNIQUE (environment_id, internal_port),
    CHECK (visibility in ('all', 'specified')), CHECK (internal_port between 1024 and 65535),
    FOREIGN KEY(environment_id) REFERENCES environments (id) ON DELETE CASCADE, UNIQUE (public_port))"""
OLD_NAS_MOUNTS = """CREATE TABLE nas_mounts (
    id INTEGER NOT NULL, environment_id INTEGER NOT NULL, nas_path TEXT NOT NULL, target_path TEXT NOT NULL,
    read_only BOOLEAN NOT NULL, PRIMARY KEY (id), UNIQUE (environment_id, target_path),
    FOREIGN KEY(environment_id) REFERENCES environments (id) ON DELETE CASCADE)"""


OLD_CONNECTION_SETTINGS = """CREATE TABLE connection_settings (
    user_id INTEGER NOT NULL, ai_mode TEXT NOT NULL, ai_base_url TEXT, ai_key TEXT, ai_model TEXT,
    git_kind TEXT, git_host TEXT, git_token TEXT, git_user_name TEXT, git_user_email TEXT,
    PRIMARY KEY (user_id),
    CHECK (ai_mode in ('endpoint', 'subscription')),
    CHECK (ai_mode != 'endpoint' or (ai_base_url is not null and ai_key is not null)),
    CHECK (git_kind is null or git_kind in ('gitlab', 'github')),
    CHECK (git_kind is null or (git_host is not null and git_token is not null
        and git_user_name is not null and git_user_email is not null)),
    FOREIGN KEY(user_id) REFERENCES users (id))"""


def make_old_database(path):
    """旧い形の DB を作る。

    公開アプリと NAS のマウントに本番環境への参照が無く、本番環境のテーブルも無い。接続設定はアクセストークンを
    必須にする制約の形で、種類が GitHub で利用者が入れたホスト名とトークンのある行と、種類が GitLab の行がある。
    環境のテーブルに最初の会話の 2 つの列が無い。
    """
    factory = create_session_factory(path)
    owner, guest, ids = populate(factory)
    engine = engine_of(factory)
    with engine.begin() as connection:
        rows = {
            name: [dict(row._mapping) for row in connection.execute(text(f"SELECT * FROM {name}"))]
            for name in ("published_apps", "nas_mounts", "app_viewers")
        }
    raw = engine.raw_connection()
    connection = raw.driver_connection
    connection.isolation_level = None
    connection.execute("PRAGMA foreign_keys=OFF")
    for name in ("published_apps", "nas_mounts", "production_environments", "released_versions",
                 "production_dotenv_items", "relay_records"):
        connection.execute(f"DROP TABLE {name}")
    connection.execute(OLD_PUBLISHED_APPS)
    connection.execute(OLD_NAS_MOUNTS)
    for row in rows["published_apps"]:
        connection.execute(
            "INSERT INTO published_apps VALUES (?, ?, ?, ?, ?, ?)",
            (row["id"], row["environment_id"], row["name"], row["internal_port"], row["public_port"], row["visibility"]),
        )
    for row in rows["nas_mounts"]:
        connection.execute(
            "INSERT INTO nas_mounts VALUES (?, ?, ?, ?, ?)",
            (row["id"], row["environment_id"], row["nas_path"], row["target_path"], row["read_only"]),
        )
    connection.execute("DROP TABLE connection_settings")
    connection.execute(OLD_CONNECTION_SETTINGS)
    connection.execute(
        "INSERT INTO connection_settings VALUES (?, 'subscription', NULL, NULL, NULL, 'github', ?, ?, ?, ?)",
        (owner, "git.example.test", "token-github", "太郎", "taro@example.test"),
    )
    connection.execute(
        "INSERT INTO connection_settings VALUES (?, 'subscription', NULL, NULL, NULL, 'gitlab', ?, ?, ?, ?)",
        (guest, "gitlab.example.test", "token-gitlab", "次郎", "jiro@example.test"),
    )
    connection.execute("ALTER TABLE environments DROP COLUMN first_conversation_opened")
    connection.execute("ALTER TABLE environments DROP COLUMN first_conversation_id")
    connection.execute("PRAGMA foreign_keys=ON")
    raw.close()
    engine.dispose()
    return owner, guest, ids


def columns_of(factory, name):
    from sqlalchemy import inspect as sa_inspect

    return {column["name"] for column in sa_inspect(engine_of(factory)).get_columns(name)}


def test_旧い形のDBは起動のときに新しい形に移し_行が残る(tmp_path):
    from applab.models import ProductionEnvironment

    path = str(tmp_path / "applab.db")
    owner, _guest, ((first_env, first_app), _second) = make_old_database(path)
    factory = create_session_factory(path)
    try:
        assert "production_id" in columns_of(factory, "published_apps")
        assert "production_id" in columns_of(factory, "nas_mounts")
        assert count(factory, PublishedApp) == 2
        assert count(factory, NasMount) == 2
        assert count(factory, AppViewer) == 4
        with session_scope(factory) as db:
            app = db.get(PublishedApp, first_app)
            assert (app.environment_id, app.production_id, app.name, app.public_port) == (first_env, None, "web", 20000)
            assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1
        with session_scope(factory) as db:
            production = ProductionEnvironment(
                environment_id=first_env, state="creating", memory_gb=2, cpus=1, subnet_index=0
            )
            db.add(production)
            db.flush()
            db.add(PublishedApp(production_id=production.id, name="web", internal_port=3000, public_port=20005))
            db.add(NasMount(production_id=production.id, nas_path="a", target_path="/mnt/nas/a", read_only=True))
        assert count(factory, PublishedApp) == 3
        with pytest.raises(IntegrityError):
            with session_scope(factory) as db:
                db.add(PublishedApp(name="none", internal_port=3000, public_port=20006))
        # 移したテーブルでも、環境の削除で公開アプリと開ける人が一緒に消える
        with session_scope(factory) as db:
            db.execute(delete(PublishedApp).where(PublishedApp.id == first_app))
        assert count(factory, AppViewer) == 2
    finally:
        engine_of(factory).dispose()


def test_旧い形の接続設定と環境は起動のときに移し_行と値が残る(tmp_path):
    from applab.models import ConnectionSettings

    path = str(tmp_path / "applab.db")
    owner, guest, ((first_env, _app), (second_env, _app2)) = make_old_database(path)
    factory = create_session_factory(path)
    try:
        assert {"first_conversation_id", "first_conversation_opened"} <= columns_of(factory, "environments")
        with session_scope(factory) as db:
            github = db.get(ConnectionSettings, owner)
            assert (github.git_kind, github.git_host, github.git_token) == ("github", "git.example.test", "token-github")
            assert (github.git_user_name, github.git_user_email) == ("太郎", "taro@example.test")
            gitlab = db.get(ConnectionSettings, guest)
            assert (gitlab.git_kind, gitlab.git_host, gitlab.git_token) == ("gitlab", "gitlab.example.test", "token-gitlab")
            for environment_id in (first_env, second_env):
                environment = db.get(Environment, environment_id)
                assert environment.first_conversation_id is None
                assert environment.first_conversation_opened is False
                assert environment.name.startswith("env-")
        # トークンの無い接続設定を保存できる
        with session_scope(factory) as db:
            db.get(ConnectionSettings, guest).git_token = None
        with session_scope(factory) as db:
            assert db.get(ConnectionSettings, guest).git_token is None
        # 種類があって名前の無い行は、移したあとも制約で断られる
        with pytest.raises(IntegrityError):
            with session_scope(factory) as db:
                db.get(ConnectionSettings, owner).git_user_name = None
    finally:
        engine_of(factory).dispose()


def test_旧い形のDBの移し替えは移したものの名前を返し_ログに出す(tmp_path, caplog):
    import logging

    from applab.database import migrate_schema_on_startup
    from sqlalchemy import create_engine

    path = str(tmp_path / "applab.db")
    make_old_database(path)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with caplog.at_level(logging.INFO, logger="applab"):
            migrated = migrate_schema_on_startup(engine)
        assert migrated == [
            "published_apps",
            "nas_mounts",
            "connection_settings",
            "environments.first_conversation_id",
            "environments.first_conversation_opened",
        ]
        assert any("DB の形を移し替えました: " in record.getMessage() for record in caplog.records)
        assert migrate_schema_on_startup(engine) == []
    finally:
        engine.dispose()


def test_2回目の起動では移し替えをしない(tmp_path):
    from applab.database import migrate_schema_on_startup

    path = str(tmp_path / "applab.db")
    make_old_database(path)
    first = create_session_factory(path)
    engine_of(first).dispose()
    second = create_session_factory(path)
    try:
        assert migrate_schema_on_startup(engine_of(second)) == []
        assert count(second, PublishedApp) == 2
    finally:
        engine_of(second).dispose()


def test_新しいDBでは移し替えをしない(sessions):
    from applab.database import migrate_schema_on_startup

    assert migrate_schema_on_startup(engine_of(sessions)) == []


def test_移し替えに失敗したらDBは書き換え前のまま(tmp_path, monkeypatch):
    from sqlalchemy import create_engine

    import applab.database as database

    path = str(tmp_path / "applab.db")
    make_old_database(path)
    engine = create_engine(f"sqlite:///{path}")
    original = database.CreateTable

    class Broken:
        def __init__(self, table):
            self.table = table

        def compile(self, dialect):
            if self.table.name.startswith("nas_mounts"):
                return "CREATE TABLE broken ("
            return original(self.table).compile(dialect=dialect)

    monkeypatch.setattr(database, "CreateTable", Broken)
    with pytest.raises(Exception):
        database.migrate_schema_on_startup(engine)
    from sqlalchemy import inspect as sa_inspect

    inspector = sa_inspect(engine)
    assert "production_id" not in {column["name"] for column in inspector.get_columns("published_apps")}
    assert "published_apps_migrating" not in inspector.get_table_names()
    assert "first_conversation_id" not in {column["name"] for column in inspector.get_columns("environments")}
    with engine.begin() as connection:
        assert connection.execute(text("SELECT count(*) FROM published_apps")).scalar() == 2
        definition = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE name = 'connection_settings'")
        ).scalar()
        assert "git_token is not null" in " ".join(definition.lower().split())
    engine.dispose()


def test_接続設定と環境の移し替えの途中で失敗してもDBは書き換え前のまま(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy import inspect as sa_inspect

    import applab.database as database

    path = str(tmp_path / "applab.db")
    make_old_database(path)
    engine = create_engine(f"sqlite:///{path}")
    monkeypatch.setattr(
        database,
        "ENVIRONMENT_ADDED_COLUMNS",
        (("first_conversation_id", "TEXT"), ("first_conversation_opened", "BROKEN NOT NULL")),
    )
    with pytest.raises(Exception):
        database.migrate_schema_on_startup(engine)
    inspector = sa_inspect(engine)
    assert "production_id" not in {column["name"] for column in inspector.get_columns("published_apps")}
    assert "first_conversation_id" not in {column["name"] for column in inspector.get_columns("environments")}
    with engine.begin() as connection:
        definition = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE name = 'connection_settings'")
        ).scalar()
        assert "git_token is not null" in " ".join(definition.lower().split())
        assert connection.execute(text("SELECT count(*) FROM connection_settings")).scalar() == 2
    engine.dispose()
