"""DB への接続、テーブルの作成、既存の DB の形の移し替え。DB は SQLite のファイル 1 つ。"""

import logging
import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import MetaData, create_engine, event, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateTable

from applab.models import Base

logger = logging.getLogger("applab")

# 本番環境への参照を足したテーブル。旧い形の DB では作り直して移す
MIGRATED_TABLES = ("published_apps", "nas_mounts")


def create_session_factory(database_path: str) -> sessionmaker[Session]:
    """DB に接続し、無いテーブルを作り、旧い形のテーブルがあれば新しい形に移す。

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
    migrate_schema_for_production(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def migrate_schema_for_production(engine: Engine) -> list[str]:
    """公開アプリと NAS のマウントのテーブルに本番環境への参照が無ければ、テーブルを作り直して行を移す。

    SQLite の表の作り直しの手順で行う。新しい形のテーブルを別の名前で作り、行をすべて写し
    （本番環境への参照は空）、旧いテーブルを消して名前を変える。全体を 1 つのトランザクションで行い、
    外部キーの確かめは写す間だけ止めて、終わったら確かめ直す。失敗したら DB は書き換え前のまま。

    Args:
        engine: DB への接続。

    Returns:
        移したテーブルの名前。移すものが無ければ空。

    Raises:
        RuntimeError: 移したあとの外部キーの確かめに通らなかったとき。
    """
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    targets = [
        name
        for name in MIGRATED_TABLES
        if name in existing and "production_id" not in {column["name"] for column in inspector.get_columns(name)}
    ]
    if not targets:
        return []
    copies = MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(copies)
    statements: list[str] = []
    for name in targets:
        temporary = f"{name}_migrating"
        new_table = copies.tables[name].to_metadata(copies, name=temporary)
        columns = ", ".join(f'"{column["name"]}"' for column in inspector.get_columns(name))
        statements += [
            str(CreateTable(new_table).compile(dialect=engine.dialect)),
            f'INSERT INTO "{temporary}" ({columns}) SELECT {columns} FROM "{name}"',
            f'DROP TABLE "{name}"',
            f'ALTER TABLE "{temporary}" RENAME TO "{name}"',
        ]
    raw = engine.raw_connection()
    try:
        connection = raw.driver_connection
        previous_isolation = connection.isolation_level
        connection.isolation_level = None
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=OFF")
        try:
            cursor.execute("BEGIN")
            try:
                for statement in statements:
                    cursor.execute(statement)
                if cursor.execute("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("移し替えたあとの外部キーの確かめに通りませんでした")
                cursor.execute("COMMIT")
            except Exception:
                cursor.execute("ROLLBACK")
                raise
        finally:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
            connection.isolation_level = previous_isolation
    finally:
        raw.close()
    logger.info("DB の形を移し替えました: %s", ", ".join(targets))
    return targets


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
