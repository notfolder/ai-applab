"""データクラス。DB の 12 のテーブルを表す。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, relationship

Base = declarative_base()


class User(Base):
    """利用者。"""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role in ('admin', 'user')"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ConnectionSettings(Base):
    """接続設定。利用者ごとに 1 組。"""

    __tablename__ = "connection_settings"
    __table_args__ = (
        CheckConstraint("ai_mode in ('endpoint', 'subscription')"),
        CheckConstraint("ai_mode != 'endpoint' or (ai_base_url is not null and ai_key is not null)"),
        CheckConstraint("git_kind is null or git_kind in ('gitlab', 'github')"),
        CheckConstraint(
            "git_kind is null or (git_host is not null"
            " and git_user_name is not null and git_user_email is not null)"
        ),
    )

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    ai_mode: Mapped[str] = mapped_column(Text, nullable=False)
    ai_base_url: Mapped[Optional[str]] = mapped_column(Text)
    ai_key: Mapped[Optional[str]] = mapped_column(Text)
    ai_model: Mapped[Optional[str]] = mapped_column(Text)
    git_kind: Mapped[Optional[str]] = mapped_column(Text)
    git_host: Mapped[Optional[str]] = mapped_column(Text)
    git_token: Mapped[Optional[str]] = mapped_column(Text)
    git_user_name: Mapped[Optional[str]] = mapped_column(Text)
    git_user_email: Mapped[Optional[str]] = mapped_column(Text)


class Environment(Base):
    """環境。"""

    __tablename__ = "environments"
    __table_args__ = (
        UniqueConstraint("owner_id", "name"),
        CheckConstraint("state in ('creating', 'running', 'stopped', 'error')"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    busy_operation: Mapped[Optional[str]] = mapped_column(Text)
    warning_nas: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_docker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_project: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    screen_port: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    subnet_index: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    internal_token: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    ui_password: Mapped[Optional[str]] = mapped_column(Text)

    owner: Mapped[User] = relationship(User)
    skill_sets: Mapped[list["EnvironmentSkillSet"]] = relationship(
        "EnvironmentSkillSet", cascade="all, delete-orphan", passive_deletes=True, order_by="EnvironmentSkillSet.id"
    )
    apps: Mapped[list["PublishedApp"]] = relationship(
        "PublishedApp", cascade="all, delete-orphan", passive_deletes=True, order_by="PublishedApp.id"
    )
    share_permissions: Mapped[list["SharePermission"]] = relationship(
        "SharePermission", cascade="all, delete-orphan", passive_deletes=True
    )
    nas_mounts: Mapped[list["NasMount"]] = relationship(
        "NasMount", cascade="all, delete-orphan", passive_deletes=True, order_by="NasMount.id"
    )
    production: Mapped[Optional["ProductionEnvironment"]] = relationship(
        "ProductionEnvironment", back_populates="environment", uselist=False
    )


class EnvironmentSkillSet(Base):
    """環境に入れたセット。環境と選んだセットの組ごとに 1 行。"""

    __tablename__ = "environment_skill_sets"
    __table_args__ = (UniqueConstraint("environment_id", "set_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("environments.id", ondelete="CASCADE"), nullable=False
    )
    set_name: Mapped[str] = mapped_column(Text, nullable=False)
    set_version: Mapped[str] = mapped_column(Text, nullable=False)


PRODUCTION_STATES = (
    "creating",
    "running",
    "releasing",
    "rolling_back",
    "changing",
    "stopped",
    "startup_failed",
    "error",
)
MONITORING_STATES = ("unmonitored", "up", "down")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} in ({', '.join(repr(value) for value in values)})"


class ProductionEnvironment(Base):
    """本番環境。環境 1 つにつき 1 つまで。持ち主は組になる環境の持ち主。"""

    __tablename__ = "production_environments"
    __table_args__ = (
        CheckConstraint(_in("state", PRODUCTION_STATES)),
        CheckConstraint(_in("monitoring_state", MONITORING_STATES)),
        CheckConstraint("consecutive_failures >= 0"),
        CheckConstraint("memory_gb >= 1"),
        CheckConstraint("cpus >= 1"),
        CheckConstraint("startup_wait_minutes between 1 and 30"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[int] = mapped_column(Integer, ForeignKey("environments.id"), nullable=False, unique=True)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    monitoring_state: Mapped[str] = mapped_column(Text, nullable=False, default="unmonitored")
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    down_notified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    memory_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    cpus: Mapped[int] = mapped_column(Integer, nullable=False)
    startup_wait_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    last_result: Mapped[Optional[str]] = mapped_column(Text)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    busy_operation: Mapped[Optional[str]] = mapped_column(Text)
    warning_nas: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_docker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_mail: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    subnet_index: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    previous_dotenv: Mapped[Optional[str]] = mapped_column(Text)

    environment: Mapped[Environment] = relationship(Environment, back_populates="production")
    apps: Mapped[list["PublishedApp"]] = relationship(
        "PublishedApp",
        back_populates="production",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PublishedApp.id",
    )
    nas_mounts: Mapped[list["NasMount"]] = relationship(
        "NasMount", cascade="all, delete-orphan", passive_deletes=True, order_by="NasMount.id"
    )
    versions: Mapped[list["ReleasedVersion"]] = relationship(
        "ReleasedVersion", cascade="all, delete-orphan", passive_deletes=True
    )
    dotenv_items: Mapped[list["ProductionDotenvItem"]] = relationship(
        "ProductionDotenvItem", cascade="all, delete-orphan", passive_deletes=True, order_by="ProductionDotenvItem.name"
    )


class ReleasedVersion(Base):
    """リリースした版（今の版と前の版）。"""

    __tablename__ = "released_versions"
    __table_args__ = (
        UniqueConstraint("production_id", "kind"),
        CheckConstraint("kind in ('current', 'previous')"),
        CheckConstraint("length(\"commit\") = 40 and \"commit\" not glob '*[^0-9a-f]*'"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_environments.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    commit: Mapped[str] = mapped_column(Text, nullable=False)
    released_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProductionDotenvItem(Base):
    """本番の ``.env`` の項目。"""

    __tablename__ = "production_dotenv_items"
    __table_args__ = (UniqueConstraint("production_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_environments.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False)


class RelayRecord(Base):
    """本番の調査の中継の記録。"""

    __tablename__ = "relay_records"
    __table_args__ = (
        Index("ix_relay_records_production_recorded", "production_id", "recorded_at"),
        CheckConstraint("length(operation) between 1 and 100"),
        CheckConstraint("command is null or length(command) <= 4000"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("production_environments.id", ondelete="CASCADE"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    command: Mapped[Optional[str]] = mapped_column(Text)
    refused: Mapped[bool] = mapped_column(Boolean, nullable=False)


ONE_OWNER = "(environment_id is null) != (production_id is null)"


class PublishedApp(Base):
    """公開アプリ。環境か本番環境のどちらか一方に属する。"""

    __tablename__ = "published_apps"
    __table_args__ = (
        UniqueConstraint("environment_id", "name"),
        UniqueConstraint("environment_id", "internal_port"),
        UniqueConstraint("production_id", "name"),
        UniqueConstraint("production_id", "internal_port"),
        CheckConstraint("visibility in ('all', 'specified')"),
        CheckConstraint("internal_port between 1024 and 65535"),
        CheckConstraint(ONE_OWNER),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("environments.id", ondelete="CASCADE"))
    production_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("production_environments.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    internal_port: Mapped[int] = mapped_column(Integer, nullable=False)
    public_port: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    visibility: Mapped[str] = mapped_column(Text, nullable=False, default="specified")

    environment: Mapped[Optional[Environment]] = relationship(Environment, back_populates="apps")
    production: Mapped[Optional[ProductionEnvironment]] = relationship(ProductionEnvironment, back_populates="apps")
    viewers: Mapped[list["AppViewer"]] = relationship(
        "AppViewer", cascade="all, delete-orphan", passive_deletes=True
    )


class AppViewer(Base):
    """開ける人の指定。"""

    __tablename__ = "app_viewers"

    app_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("published_apps.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)

    user: Mapped[User] = relationship(User)


class SharePermission(Base):
    """共有の権限。"""

    __tablename__ = "share_permissions"
    __table_args__ = (CheckConstraint("permission in ('read', 'write')"),)

    environment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("environments.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    permission: Mapped[str] = mapped_column(Text, nullable=False)

    user: Mapped[User] = relationship(User)


class NasMount(Base):
    """NAS のマウント。環境か本番環境のどちらか一方に属する。"""

    __tablename__ = "nas_mounts"
    __table_args__ = (
        UniqueConstraint("environment_id", "target_path"),
        UniqueConstraint("production_id", "target_path"),
        CheckConstraint(ONE_OWNER),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("environments.id", ondelete="CASCADE"))
    production_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("production_environments.id", ondelete="CASCADE")
    )
    nas_path: Mapped[str] = mapped_column(Text, nullable=False)
    target_path: Mapped[str] = mapped_column(Text, nullable=False)
    read_only: Mapped[bool] = mapped_column(Boolean, nullable=False)
