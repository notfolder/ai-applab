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
