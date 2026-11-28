"""DB への接続と、テーブルの作成。DB は SQLite のファイル 1 つ。"""

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from applab.models import Base


def create_session_factory(database_path: str) -> sessionmaker[Session]:
    """DB に接続し、ファイルが無ければ空のテーブルを作る。

    Args:
        database_path: SQLite のファイルの場所。

    Returns:
        セッションを作る関数。
    """
    directory = os.path.dirname(database_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(engine, "connect")
    def _configure(connection, _record) -> None:  # type: ignore[no-untyped-def]
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def engine_of(factory: sessionmaker[Session]) -> Engine:
    """セッションを作る関数から、接続を取り出す。"""
    engine = factory.kw["bind"]
    assert isinstance(engine, Engine)
    return engine


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """1 つのトランザクションの範囲を作る。正常に終われば確定し、例外なら取り消す。

    Args:
        factory: セッションを作る関数。

    Yields:
        セッション。
    """
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
