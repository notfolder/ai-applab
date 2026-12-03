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


OLD_ENVIRONMENTS = """CREATE TABLE environments (
    id INTEGER NOT NULL, owner_id INTEGER NOT NULL, name TEXT NOT NULL, set_name TEXT, set_version TEXT,
    state TEXT NOT NULL, error_message TEXT, busy_operation TEXT,
    warning_first_conversation BOOLEAN NOT NULL, warning_nas BOOLEAN NOT NULL, warning_docker BOOLEAN NOT NULL,
    warning_project BOOLEAN NOT NULL, screen_port INTEGER NOT NULL, subnet_index INTEGER NOT NULL,
    internal_token TEXT NOT NULL, ui_password TEXT, first_conversation_id TEXT,
    first_conversation_opened BOOLEAN NOT NULL DEFAULT 0,
    PRIMARY KEY (id), UNIQUE (owner_id, name), UNIQUE (screen_port), UNIQUE (subnet_index), UNIQUE (internal_token))"""


def make_old_database(path):
    """この変更より前の形の DB を作る。環境のテーブルにセットの名前の列があり、環境に入れたセットのテーブルは無い。"""
    import sqlite3

    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT NOT NULL, display_name TEXT NOT NULL,"
        " password_hash TEXT NOT NULL, role TEXT NOT NULL, is_active BOOLEAN NOT NULL)"
    )
    connection.execute(OLD_ENVIRONMENTS)
    connection.execute("INSERT INTO users VALUES (1, 'taro', '太郎', 'h', 'user', 1)")
    connection.execute(
        "INSERT INTO environments VALUES (1, 1, 'old-env', 'isdd', 'pending', 'running', NULL, NULL,"
        " 0, 0, 0, 0, 21000, 0, 'token-1', NULL, NULL, 0)"
    )
    connection.commit()
    connection.close()


def file_digest(path):
    import hashlib

    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def table_names(factory):
    from sqlalchemy import inspect as sa_inspect

    return set(sa_inspect(engine_of(factory)).get_table_names())


def columns_of(factory, name):
    from sqlalchemy import inspect as sa_inspect

    return {column["name"] for column in sa_inspect(engine_of(factory)).get_columns(name)}


def test_新しいDBに環境に入れたセットのテーブルがあり_環境にセットと最初の会話の列が無い(sessions):
    assert "environment_skill_sets" in table_names(sessions)
    assert columns_of(sessions, "environment_skill_sets") == {"id", "environment_id", "set_name", "set_version"}
    environment_columns = columns_of(sessions, "environments")
    for removed in (
        "set_name",
        "set_version",
        "warning_first_conversation",
        "first_conversation_id",
        "first_conversation_opened",
    ):
        assert removed not in environment_columns


def test_旧い形のDBでは起動を止め_DBのファイルを書き換えない(tmp_path, caplog):
    path = str(tmp_path / "applab.db")
    make_old_database(path)
    before = file_digest(path)
    with caplog.at_level("ERROR", logger="applab"):
        with pytest.raises(RuntimeError) as raised:
            create_session_factory(path)
    message = (
        "DB の形が旧い形です。README の『セットを組み合わせる変更のための作り直し』の手順で"
        "基盤のデータを消してから起動してください"
    )
    assert str(raised.value) == message
    assert message in caplog.text
    assert file_digest(path) == before
    import sqlite3

    connection = sqlite3.connect(path)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    connection.close()
    assert tables == {"users", "environments"}


def test_新しい形のDBはもう一度起動しても通る(tmp_path):
    path = str(tmp_path / "applab.db")
    engine_of(create_session_factory(path)).dispose()
    factory = create_session_factory(path)
    assert "environment_skill_sets" in table_names(factory)
    engine_of(factory).dispose()


def test_環境の削除で環境に入れたセットが一緒に消える(sessions):
    from applab.models import EnvironmentSkillSet

    _owner, _guest, ((first_env, _a), (second_env, _b)) = populate(sessions)
    with session_scope(sessions) as db:
        db.add_all(
            [
                EnvironmentSkillSet(environment_id=first_env, set_name="s1", set_version="pending"),
                EnvironmentSkillSet(environment_id=first_env, set_name="s2", set_version="pending"),
                EnvironmentSkillSet(environment_id=second_env, set_name="s1", set_version="pending"),
            ]
        )
    with session_scope(sessions) as db:
        db.execute(delete(Environment).where(Environment.id == first_env))
    assert count(sessions, EnvironmentSkillSet) == 1
    with session_scope(sessions) as db:
        db.delete(db.get(Environment, second_env))
    assert count(sessions, EnvironmentSkillSet) == 0
