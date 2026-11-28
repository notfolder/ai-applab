"""データクラス。DB の 7 つのテーブルを表す。"""

from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Text, UniqueConstraint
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
            "git_kind is null or (git_host is not null and git_token is not null"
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
        CheckConstraint("set_name is null or set_version is not null"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    set_name: Mapped[Optional[str]] = mapped_column(Text)
    set_version: Mapped[Optional[str]] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    busy_operation: Mapped[Optional[str]] = mapped_column(Text)
    warning_first_conversation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_nas: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warning_docker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    screen_port: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    subnet_index: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    internal_token: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    ui_password: Mapped[Optional[str]] = mapped_column(Text)

    owner: Mapped[User] = relationship(User)
    apps: Mapped[list["PublishedApp"]] = relationship(
        "PublishedApp", cascade="all, delete-orphan", passive_deletes=True, order_by="PublishedApp.id"
    )
    share_permissions: Mapped[list["SharePermission"]] = relationship(
        "SharePermission", cascade="all, delete-orphan", passive_deletes=True
    )
    nas_mounts: Mapped[list["NasMount"]] = relationship(
        "NasMount", cascade="all, delete-orphan", passive_deletes=True, order_by="NasMount.id"
    )


class PublishedApp(Base):
    """公開アプリ。"""

    __tablename__ = "published_apps"
    __table_args__ = (
        UniqueConstraint("environment_id", "name"),
        UniqueConstraint("environment_id", "internal_port"),
        CheckConstraint("visibility in ('all', 'specified')"),
        CheckConstraint("internal_port between 1024 and 65535"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("environments.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    internal_port: Mapped[int] = mapped_column(Integer, nullable=False)
    public_port: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    visibility: Mapped[str] = mapped_column(Text, nullable=False, default="specified")

    environment: Mapped[Environment] = relationship(Environment, back_populates="apps")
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
    """NAS のマウント。"""

    __tablename__ = "nas_mounts"
    __table_args__ = (UniqueConstraint("environment_id", "target_path"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("environments.id", ondelete="CASCADE"), nullable=False
    )
    nas_path: Mapped[str] = mapped_column(Text, nullable=False)
    target_path: Mapped[str] = mapped_column(Text, nullable=False)
    read_only: Mapped[bool] = mapped_column(Boolean, nullable=False)
