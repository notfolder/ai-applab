"""設定の読み込み。``config/settings.yaml`` と環境変数から読んで、型の付いた値として持つ。"""

import ipaddress
import os
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict, YamlConfigSettingsSource

ENVIRONMENT_UID = 1000
ENVIRONMENT_UI_PORT = 3001
INTERNAL_ALIAS = "applab"
INTERNAL_PORT = 8000
RELAY_PORT = 2375


class SkillSetEntry(BaseModel):
    """セットの定義（設定ファイルの ``skill_sets`` の 1 件）。

    Attributes:
        name: 作成画面に出す名前。
        description: 作成画面に出す説明。
        url: リポジトリの URL。
        branch: 取り込むブランチ。空ならリポジトリの既定。
        token_env: アクセストークンを入れた環境変数の名前。
        group: グループの名前。同じグループのセットは 1 つの環境に 1 つだけ選べる。無ければ None。
    """

    name: str = Field(min_length=1, max_length=30)
    description: str = Field(default="", max_length=200)
    url: str
    branch: str = Field(default="", max_length=100)
    token_env: str = ""
    group: Optional[str] = Field(default=None, min_length=1, max_length=30)

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        if not (value.startswith("http://") or value.startswith("https://")):
            raise ValueError("セットの URL は http:// か https:// で始まるものにしてください")
        return value

    @property
    def token(self) -> Optional[str]:
        """アクセストークンの値。環境変数に無ければ None。"""
        return (os.environ.get(self.token_env) or None) if self.token_env else None


class Settings(BaseSettings):
    """基盤の設定。設定ファイルの項目と、環境変数（``.env``）の項目を持つ。"""

    model_config = SettingsConfigDict(extra="ignore")

    # 設定ファイル（config/settings.yaml）
    skill_sets: list[SkillSetEntry] = []
    announcements: list[str] = []
    max_environments_per_user: int = Field(default=3, ge=0)
    environment_memory: str = "4g"
    environment_cpus: float = Field(default=2, gt=0)
    max_published_apps_per_environment: int = Field(default=5, ge=0)
    default_permission_mode: str = "auto"
    production_memory_default: int = Field(default=2, ge=1)
    production_cpus_default: int = Field(default=1, ge=1)
    production_memory_max: int = Field(default=4, ge=1)
    production_cpus_max: int = Field(default=2, ge=1)
    # テストだけで変える秒数（本番では既定の 60 のまま使う）
    monitor_interval_seconds: int = Field(default=60, ge=1, le=60, strict=True)
    notification_retry_wait_seconds: int = Field(default=60, ge=1, le=60, strict=True)
    startup_wait_unit_seconds: int = Field(default=60, ge=1, le=60, strict=True)

    # 環境変数（.env）
    public_host: str = "localhost"
    public_port: int = 8080
    app_port_start: int = 20000
    app_port_end: int = 20999
    env_port_start: int = 21000
    env_port_end: int = 21299
    smb_port: int = 445
    env_subnet_base: str = "10.210.0.0/16"
    prod_subnet_base: str = "10.211.0.0/16"
    tls_enabled: bool = False
    initial_admin_username: str = ""
    initial_admin_password: str = ""
    nas_host: str = ""
    nas_share: str = ""
    nas_username: str = ""
    nas_password: str = ""
    nas_domain: str = ""
    nas_app_folder: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    mail_from: str = ""
    smtp_ca_file: str = ""
    smtp_tls_verify: bool = True

    # コンテナの構成（compose.yaml が渡す）
    stack_name: str = "applab"
    environment_image: str = "applab-environment:latest"
    production_image: str = "applab-production:latest"
    workspaces_volume: str = "applab-workspaces"
    env_state_volume: str = "applab-env-state"
    prod_state_volume: str = "applab-prod-state"
    data_dir: str = "/data"
    workspaces_dir: str = "/volumes/workspaces"
    env_state_dir: str = "/volumes/env-state"
    prod_state_dir: str = "/volumes/prod-state"
    common_skills_dir: str = "/app/common-skills"
    frontend_dir: str = "/app/frontend-dist"
    settings_file: str = "/config/settings.yaml"

    @field_validator("tls_enabled", mode="before")
    @classmethod
    def _empty_is_false(cls, value: object) -> object:
        return False if value in ("", None) else value

    @field_validator("smtp_tls_verify", mode="before")
    @classmethod
    def _empty_is_true(cls, value: object) -> object:
        return True if value in ("", None) else value

    @field_validator("smtp_port", mode="before")
    @classmethod
    def _empty_port_is_default(cls, value: object) -> object:
        return 587 if value in ("", None) else value

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        names = [entry.name for entry in self.skill_sets]
        if len(names) != len(set(names)):
            raise ValueError("セットの名前が重複しています")
        if self.app_port_start > self.app_port_end or self.env_port_start > self.env_port_end:
            raise ValueError("ポートの範囲の指定が正しくありません")
        ipaddress.ip_network(self.env_subnet_base)
        ipaddress.ip_network(self.prod_subnet_base)
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """読み込む順を決める。引数、環境変数、設定ファイルの順に優先する。"""
        yaml_file = init_settings.init_kwargs.get("settings_file") or os.environ.get(
            "SETTINGS_FILE", "/config/settings.yaml"
        )
        return (init_settings, env_settings, YamlConfigSettingsSource(settings_cls, yaml_file=yaml_file))

    @classmethod
    def load(cls, settings_file: Optional[str] = None) -> "Settings":
        """設定ファイルと環境変数から設定を読む。

        Args:
            settings_file: 設定ファイルの場所。空なら環境変数 ``SETTINGS_FILE`` か既定の場所。

        Returns:
            読み込んだ設定。設定ファイルが無ければ既定値になる。
        """
        if settings_file:
            return cls(settings_file=settings_file)
        return cls()

    def find_skill_set(self, name: str) -> Optional[SkillSetEntry]:
        """名前でセットの定義を探す。

        Args:
            name: セットの名前。

        Returns:
            セットの定義。無ければ None。
        """
        for entry in self.skill_sets:
            if entry.name == name:
                return entry
        return None

    @property
    def scheme(self) -> str:
        """利用者に見せる URL の方式。"""
        return "https" if self.tls_enabled else "http"

    def url_for_port(self, port: int) -> str:
        """基盤のホスト名と、指定のポートの URL を作る。"""
        return f"{self.scheme}://{self.public_host}:{port}"

    @property
    def base_url(self) -> str:
        """基盤の画面の URL。"""
        return self.url_for_port(self.public_port)

    @property
    def internal_url(self) -> str:
        """環境の中から基盤に届く URL（環境専用のネットワークの中）。"""
        return f"http://{INTERNAL_ALIAS}:{INTERNAL_PORT}"

    @property
    def nas_configured(self) -> bool:
        """NAS の接続先とアプリ用フォルダが設定されているかどうか。"""
        return bool(self.nas_host and self.nas_share and self.nas_app_folder.strip("/"))

    @property
    def subnet_count(self) -> int:
        """環境専用のネットワークに割り当てられる区画（16 個ずつ）の数。"""
        return max(0, int(ipaddress.ip_network(self.env_subnet_base).num_addresses // 16))

    def subnet_for(self, index: int) -> str:
        """区画の番号から、環境専用のネットワークのアドレスの範囲を作る。"""
        base = ipaddress.ip_network(self.env_subnet_base)
        return f"{base.network_address + index * 16}/28"

    @property
    def prod_subnet_count(self) -> int:
        """本番環境専用のネットワークに割り当てられる区画（16 個ずつ）の数。"""
        return max(0, int(ipaddress.ip_network(self.prod_subnet_base).num_addresses // 16))

    def prod_subnet_for(self, index: int) -> str:
        """区画の番号から、本番環境専用のネットワークのアドレスの範囲を作る。"""
        base = ipaddress.ip_network(self.prod_subnet_base)
        return f"{base.network_address + index * 16}/28"

    @property
    def mail_configured(self) -> bool:
        """通知のメールを送るためのメールサーバーと送信元が設定されているかどうか。"""
        return bool(self.smtp_host and self.mail_from)

    def container_name(self, role: str) -> str:
        """基盤のコンテナ（``caddy``、``applab``、``samba``）の名前。"""
        return f"{self.stack_name}-{role}"

    def environment_container(self, environment_id: int) -> str:
        """環境のコンテナの名前。"""
        return f"{self.stack_name}-env-{environment_id}"

    def environment_network(self, environment_id: int) -> str:
        """環境専用のネットワークの名前。"""
        return f"{self.stack_name}-envnet-{environment_id}"

    def nas_volume(self, environment_id: int, mount_id: int) -> str:
        """NAS のマウントの保存領域の名前。"""
        return f"{self.stack_name}-nas-{environment_id}-{mount_id}"

    def production_container(self, production_id: int) -> str:
        """本番環境のコンテナの名前。"""
        return f"{self.stack_name}-prod-{production_id}"

    def production_network(self, production_id: int) -> str:
        """本番環境専用のネットワークの名前。"""
        return f"{self.stack_name}-prod-{production_id}-net"

    def production_nas_volume(self, production_id: int, mount_id: int) -> str:
        """本番環境の NAS のマウントの保存領域の名前。"""
        return f"{self.stack_name}-prod-{production_id}-nas-{mount_id}"
