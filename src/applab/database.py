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
# アクセストークンを必須にしていた形の接続設定のテーブル。旧い形の DB では作り直して移す
CONNECTION_SETTINGS_TABLE = "connection_settings"
OLD_TOKEN_CONDITION = "git_token is not null"
# 環境のテーブルに足す列（列の名前と、列を足す文の型の部分）
ENVIRONMENT_ADDED_COLUMNS = (
    ("first_conversation_id", "TEXT"),
    ("first_conversation_opened", "BOOLEAN NOT NULL DEFAULT 0"),
)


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
    migrate_schema_on_startup(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _table_definition(engine: Engine, name: str) -> str:
    """SQLite に記録されたテーブルの作成文を、小文字にして空白を 1 つにまとめた文字列で返す。"""
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    if row is None or row[0] is None:
        return ""
    return " ".join(str(row[0]).lower().split())


def migrate_schema_on_startup(engine: Engine) -> list[str]:
    """旧い形の DB を、今の形に移し替える。移すものが無ければ何もしない。

    次の (1)〜(3) のうち当てはまるものを、1 つのトランザクションの中でこの順に行う。外部キーの確かめは
    写す間だけ止めて、終わったら確かめ直す。どれかが失敗したら全体を取り消し、DB は書き換え前のまま。

    (1) 公開アプリと NAS のマウントのテーブルに本番環境への参照が無ければ、SQLite の表の作り直しの手順
        （新しい形のテーブルを別の名前で作り、行をすべて写し、旧いテーブルを消して名前を変える）で移す。
    (2) 接続設定のテーブルの作成文の制約に、アクセストークンを必須にする条件があれば、(1) と同じ手順で
        新しい形のテーブルに作り直し、行をそのまま写す。
    (3) 環境のテーブルに最初の会話の識別子と、最初の会話を開いたかの列が無ければ足す（既存の行は空と偽）。

    Args:
        engine: DB への接続。

    Returns:
        移したもの（作り直したテーブルの名前と、「テーブル名.列名」の形の足した列の名前）。移すものが無ければ空。

    Raises:
        RuntimeError: 移したあとの外部キーの確かめに通らなかったとき。
    """
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    rebuilt = [
        name
        for name in MIGRATED_TABLES
        if name in existing and "production_id" not in {column["name"] for column in inspector.get_columns(name)}
    ]
    if CONNECTION_SETTINGS_TABLE in existing and OLD_TOKEN_CONDITION in _table_definition(
        engine, CONNECTION_SETTINGS_TABLE
    ):
        rebuilt.append(CONNECTION_SETTINGS_TABLE)
    added: list[tuple[str, str]] = []
    if "environments" in existing:
        environment_columns = {column["name"] for column in inspector.get_columns("environments")}
        added = [(name, kind) for name, kind in ENVIRONMENT_ADDED_COLUMNS if name not in environment_columns]
    if not rebuilt and not added:
        return []
    copies = MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(copies)
    statements: list[str] = []
    for name in rebuilt:
        temporary = f"{name}_migrating"
        new_table = copies.tables[name].to_metadata(copies, name=temporary)
        columns = ", ".join(f'"{column["name"]}"' for column in inspector.get_columns(name))
        statements += [
            str(CreateTable(new_table).compile(dialect=engine.dialect)),
            f'INSERT INTO "{temporary}" ({columns}) SELECT {columns} FROM "{name}"',
            f'DROP TABLE "{name}"',
            f'ALTER TABLE "{temporary}" RENAME TO "{name}"',
        ]
    for name, kind in added:
        statements.append(f'ALTER TABLE "environments" ADD COLUMN "{name}" {kind}')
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
    migrated = rebuilt + [f"environments.{name}" for name, _kind in added]
    logger.info("DB の形を移し替えました: %s", ", ".join(migrated))
    return migrated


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
