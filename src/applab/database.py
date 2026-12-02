"""DB への接続、テーブルの作成、旧い形の DB の確かめ。DB は SQLite のファイル 1 つ。"""

import logging
import os
import sqlite3
from contextlib import closing, contextmanager
from typing import Iterator
from urllib.parse import quote

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from applab.models import Base

logger = logging.getLogger("applab")

OLD_SCHEMA_MESSAGE = (
    "DB の形が旧い形です。README の『セットを組み合わせる変更のための作り直し』の手順で"
    "基盤のデータを消してから起動してください"
)


def create_session_factory(database_path: str) -> sessionmaker[Session]:
    """DB に接続し、旧い形の DB でないことを確かめてから、無いテーブルを作る。

    Args:
        database_path: SQLite のファイルの場所。

    Returns:
        セッションを作る関数。

    Raises:
        RuntimeError: 旧い形の DB だったとき（DB は書き換えない）。
    """
    directory = os.path.dirname(database_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    reject_old_schema_on_startup(database_path)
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


def reject_old_schema_on_startup(database_path: str) -> None:
    """DB が旧い形（環境のテーブルにセットの名前の列がある形）なら、作り直しを案内する例外にする。

    DB のファイルを読み取り専用で開いて読むだけで、書き換えない。ファイルが無ければ何もしない。

    Args:
        database_path: SQLite のファイルの場所。

    Raises:
        RuntimeError: 旧い形の DB だったとき。
    """
    if not os.path.exists(database_path):
        return
    with closing(sqlite3.connect(f"file:{quote(database_path)}?mode=ro", uri=True)) as connection:
        columns = {row[1] for row in connection.execute('PRAGMA table_info("environments")')}
    if "set_name" in columns:
        logger.error(OLD_SCHEMA_MESSAGE)
        raise RuntimeError(OLD_SCHEMA_MESSAGE)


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
