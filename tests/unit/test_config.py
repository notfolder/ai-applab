"""設定の読み込みの単体テスト。"""

import pytest
from pydantic import ValidationError

from applab.config import Settings, SkillSetEntry

YAML = """
skill_sets:
  - name: isdd
    description: 要件定義から始める開発方式
    url: https://git.test/team/isdd-set.git
    branch: main
    token_env: CONFIG_TEST_TOKEN
  - name: plain
    url: http://git.test/team/plain.git
announcements:
  - 12/5 は停止します
max_environments_per_user: 2
environment_memory: 8g
environment_cpus: 1.5
max_published_apps_per_environment: 4
default_permission_mode: plan
unknown_item: 無視される
"""

ENV_NAMES = (
    "PUBLIC_HOST",
    "PUBLIC_PORT",
    "APP_PORT_START",
    "APP_PORT_END",
    "ENV_PORT_START",
    "ENV_PORT_END",
    "TLS_ENABLED",
    "MAX_ENVIRONMENTS_PER_USER",
    "NAS_HOST",
    "NAS_SHARE",
    "NAS_APP_FOLDER",
    "ENV_SUBNET_BASE",
    "STACK_NAME",
    "PROD_SUBNET_BASE",
    "PRODUCTION_IMAGE",
    "PROD_STATE_VOLUME",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "MAIL_FROM",
    "SMTP_CA_FILE",
    "SMTP_TLS_VERIFY",
    "PRODUCTION_MEMORY_MAX",
)


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch):
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def yaml_file(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(YAML, encoding="utf-8")
    return str(path)


def test_設定ファイルの項目を型の付いた値として読む(yaml_file):
    settings = Settings.load(yaml_file)
    assert [entry.name for entry in settings.skill_sets] == ["isdd", "plain"]
    assert settings.skill_sets[0].description == "要件定義から始める開発方式"
    assert settings.skill_sets[0].branch == "main"
    assert settings.skill_sets[1].branch == ""
    assert settings.announcements == ["12/5 は停止します"]
    assert settings.max_environments_per_user == 2
    assert settings.environment_memory == "8g"
    assert settings.environment_cpus == 1.5
    assert settings.max_published_apps_per_environment == 4
    assert settings.default_permission_mode == "plan"


def test_設定ファイルが無ければ既定値になる(tmp_path):
    settings = Settings.load(str(tmp_path / "none.yaml"))
    assert settings.skill_sets == []
    assert settings.announcements == []
    assert settings.max_environments_per_user == 3
    assert settings.environment_memory == "4g"
    assert settings.environment_cpus == 2
    assert settings.max_published_apps_per_environment == 5
    assert settings.default_permission_mode == "auto"


def test_環境変数SETTINGS_FILEの場所から読む(yaml_file, monkeypatch):
    monkeypatch.setenv("SETTINGS_FILE", yaml_file)
    assert Settings.load().max_environments_per_user == 2


def test_環境変数の項目を読む(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLIC_HOST", "applab.test")
    monkeypatch.setenv("PUBLIC_PORT", "9090")
    monkeypatch.setenv("APP_PORT_START", "30000")
    monkeypatch.setenv("APP_PORT_END", "30009")
    monkeypatch.setenv("ENV_PORT_START", "31000")
    monkeypatch.setenv("ENV_PORT_END", "31009")
    monkeypatch.setenv("NAS_HOST", "nas.test")
    monkeypatch.setenv("NAS_SHARE", "share")
    monkeypatch.setenv("NAS_APP_FOLDER", "apps")
    settings = Settings.load(str(tmp_path / "none.yaml"))
    assert settings.public_host == "applab.test"
    assert settings.public_port == 9090
    assert (settings.app_port_start, settings.app_port_end) == (30000, 30009)
    assert (settings.env_port_start, settings.env_port_end) == (31000, 31009)
    assert settings.nas_configured is True
    assert settings.base_url == "http://applab.test:9090"


def test_環境変数は設定ファイルより優先する(yaml_file, monkeypatch):
    monkeypatch.setenv("MAX_ENVIRONMENTS_PER_USER", "7")
    assert Settings.load(yaml_file).max_environments_per_user == 7


def test_TLSの指定が空なら無効で_指定すればURLがhttpsになる(tmp_path, monkeypatch):
    missing = str(tmp_path / "none.yaml")
    monkeypatch.setenv("TLS_ENABLED", "")
    plain = Settings.load(missing)
    assert plain.tls_enabled is False
    assert plain.scheme == "http"
    monkeypatch.setenv("TLS_ENABLED", "true")
    monkeypatch.setenv("PUBLIC_HOST", "applab.test")
    secure = Settings.load(missing)
    assert secure.tls_enabled is True
    assert secure.url_for_port(20001) == "https://applab.test:20001"


def test_セットの名前の重複は読み込みで断る(tmp_path):
    path = tmp_path / "dup.yaml"
    path.write_text(
        "skill_sets:\n"
        "  - {name: same, url: 'https://git.test/a.git'}\n"
        "  - {name: same, url: 'https://git.test/b.git'}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        Settings.load(str(path))


@pytest.mark.parametrize("url", ["ssh://git.test/a.git", "git@git.test:a.git", "file:///srv/a.git", ""])
def test_セットのURLはhttpかhttpsで始まるものだけ(url):
    with pytest.raises(ValidationError):
        SkillSetEntry(name="x", url=url)


@pytest.mark.parametrize(
    "values",
    [
        {"name": "", "url": "https://git.test/a.git"},
        {"name": "n" * 31, "url": "https://git.test/a.git"},
        {"name": "ok", "url": "https://git.test/a.git", "description": "d" * 201},
        {"name": "ok", "url": "https://git.test/a.git", "branch": "b" * 101},
        {"url": "https://git.test/a.git"},
        {"name": "ok"},
    ],
)
def test_セットの定義の必須と長さを確かめる(values):
    with pytest.raises(ValidationError):
        SkillSetEntry(**values)


def test_セットの定義の長さの上限ちょうどは通る():
    entry = SkillSetEntry(name="n" * 30, url="http://git.test/a.git", description="d" * 200, branch="b" * 100)
    assert entry.name == "n" * 30


def test_ポートの範囲が逆なら断る(tmp_path):
    missing = str(tmp_path / "none.yaml")
    with pytest.raises(ValidationError):
        Settings(settings_file=missing, app_port_start=20010, app_port_end=20000)
    with pytest.raises(ValidationError):
        Settings(settings_file=missing, env_port_start=21010, env_port_end=21000)


def test_アドレスの範囲が正しくなければ断る(tmp_path):
    with pytest.raises(ValueError):
        Settings(settings_file=str(tmp_path / "none.yaml"), env_subnet_base="not-a-network")


def test_上限に負の数は指定できない(tmp_path):
    with pytest.raises(ValidationError):
        Settings(settings_file=str(tmp_path / "none.yaml"), max_environments_per_user=-1)


def test_セットを名前で探す(yaml_file):
    settings = Settings.load(yaml_file)
    assert settings.find_skill_set("plain").url == "http://git.test/team/plain.git"
    assert settings.find_skill_set("none") is None


def test_セットのアクセストークンは環境変数から読む(yaml_file, monkeypatch):
    settings = Settings.load(yaml_file)
    monkeypatch.delenv("CONFIG_TEST_TOKEN", raising=False)
    assert settings.find_skill_set("isdd").token is None
    monkeypatch.setenv("CONFIG_TEST_TOKEN", "token-value-1")
    assert settings.find_skill_set("isdd").token == "token-value-1"
    assert settings.find_skill_set("plain").token is None


def test_環境専用のネットワークの区画は重ならない(tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), env_subnet_base="10.210.0.0/24")
    assert settings.subnet_count == 16
    assert settings.subnet_for(0) == "10.210.0.0/28"
    assert settings.subnet_for(1) == "10.210.0.16/28"
    assert settings.subnet_for(15) == "10.210.0.240/28"


def test_コンテナとネットワークと保存領域の名前(tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), stack_name="lab")
    assert settings.container_name("samba") == "lab-samba"
    assert settings.environment_container(7) == "lab-env-7"
    assert settings.environment_network(7) == "lab-envnet-7"
    assert settings.nas_volume(7, 3) == "lab-nas-7-3"
    assert settings.environment_container(7) != settings.environment_container(8)


def test_NASはホストと共有とアプリ用フォルダがそろって設定済みになる(tmp_path):
    missing = str(tmp_path / "none.yaml")
    assert Settings(settings_file=missing).nas_configured is False
    assert Settings(settings_file=missing, nas_host="nas.test", nas_share="s", nas_app_folder="/").nas_configured is False
    assert Settings(settings_file=missing, nas_host="nas.test", nas_share="s", nas_app_folder="apps").nas_configured


def test_本番環境とメールの項目の既定値(tmp_path):
    settings = Settings.load(str(tmp_path / "none.yaml"))
    assert (settings.production_memory_default, settings.production_cpus_default) == (2, 1)
    assert (settings.production_memory_max, settings.production_cpus_max) == (4, 2)
    assert (settings.app_port_start, settings.app_port_end) == (20000, 20999)
    assert settings.prod_subnet_base == "10.211.0.0/16"
    assert settings.production_image == "applab-production:latest"
    assert settings.prod_state_volume == "applab-prod-state"
    assert settings.smtp_host == ""
    assert settings.smtp_port == 587
    assert (settings.smtp_username, settings.smtp_password, settings.mail_from) == ("", "", "")
    assert settings.smtp_ca_file == ""
    assert settings.smtp_tls_verify is True
    assert settings.mail_configured is False


def test_本番環境の上限は設定ファイルから読む(tmp_path, monkeypatch):
    path = tmp_path / "settings.yaml"
    path.write_text(
        "production_memory_default: 3\nproduction_cpus_default: 2\nproduction_memory_max: 8\nproduction_cpus_max: 4\n",
        encoding="utf-8",
    )
    settings = Settings.load(str(path))
    assert (settings.production_memory_default, settings.production_cpus_default) == (3, 2)
    assert (settings.production_memory_max, settings.production_cpus_max) == (8, 4)
    monkeypatch.setenv("PRODUCTION_MEMORY_MAX", "16")
    assert Settings.load(str(path)).production_memory_max == 16


def test_本番環境の上限は1以上(tmp_path):
    with pytest.raises(ValidationError):
        Settings(settings_file=str(tmp_path / "none.yaml"), production_memory_max=0)


def test_本番環境とメールの項目を環境変数から読む(tmp_path, monkeypatch):
    monkeypatch.setenv("PROD_SUBNET_BASE", "10.99.0.0/24")
    monkeypatch.setenv("PRODUCTION_IMAGE", "lab-production:latest")
    monkeypatch.setenv("PROD_STATE_VOLUME", "lab-prod-state")
    monkeypatch.setenv("SMTP_HOST", "mail.test")
    monkeypatch.setenv("SMTP_PORT", "1025")
    monkeypatch.setenv("SMTP_USERNAME", "sender")
    monkeypatch.setenv("SMTP_PASSWORD", "secret-value")
    monkeypatch.setenv("MAIL_FROM", "applab@example.test")
    monkeypatch.setenv("SMTP_CA_FILE", "/run/ca.pem")
    settings = Settings.load(str(tmp_path / "none.yaml"))
    assert settings.prod_subnet_base == "10.99.0.0/24"
    assert settings.production_image == "lab-production:latest"
    assert settings.prod_state_volume == "lab-prod-state"
    assert (settings.smtp_host, settings.smtp_port) == ("mail.test", 1025)
    assert (settings.smtp_username, settings.smtp_password) == ("sender", "secret-value")
    assert settings.mail_from == "applab@example.test"
    assert settings.smtp_ca_file == "/run/ca.pem"
    assert settings.mail_configured is True
    assert settings.prod_subnet_count == 16
    assert settings.prod_subnet_for(1) == "10.99.0.16/28"


@pytest.mark.parametrize("value,expected", [("false", False), ("False", False), ("0", False), ("true", True), ("", True)])
def test_SMTP_TLS_VERIFYの読み取り(tmp_path, monkeypatch, value, expected):
    monkeypatch.setenv("SMTP_TLS_VERIFY", value)
    assert Settings.load(str(tmp_path / "none.yaml")).smtp_tls_verify is expected


def test_SMTP_PORTが空なら既定の587(tmp_path, monkeypatch):
    monkeypatch.setenv("SMTP_PORT", "")
    assert Settings.load(str(tmp_path / "none.yaml")).smtp_port == 587


def test_本番環境のアドレスの範囲が正しくなければ断る(tmp_path):
    with pytest.raises(ValueError):
        Settings(settings_file=str(tmp_path / "none.yaml"), prod_subnet_base="not-a-network")


def test_本番環境のコンテナとネットワークと保存領域の名前(tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), stack_name="lab")
    assert settings.production_container(4) == "lab-prod-4"
    assert settings.production_network(4) == "lab-prod-4-net"
    assert settings.production_nas_volume(4, 2) == "lab-prod-4-nas-2"


def test_テストだけで変える3つの秒数の既定は60(tmp_path):
    settings = Settings.load(str(tmp_path / "none.yaml"))
    assert settings.monitor_interval_seconds == 60
    assert settings.notification_retry_wait_seconds == 60
    assert settings.startup_wait_unit_seconds == 60


def test_3つの秒数は設定ファイルから読む(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(
        "monitor_interval_seconds: 6\nnotification_retry_wait_seconds: 1\nstartup_wait_unit_seconds: 60\n",
        encoding="utf-8",
    )
    settings = Settings.load(str(path))
    assert settings.monitor_interval_seconds == 6
    assert settings.notification_retry_wait_seconds == 1
    assert settings.startup_wait_unit_seconds == 60


@pytest.mark.parametrize(
    "name", ["monitor_interval_seconds", "notification_retry_wait_seconds", "startup_wait_unit_seconds"]
)
@pytest.mark.parametrize("value", ["0", "61", "-1", "1.5", "'30'", "abc", "true"])
def test_3つの秒数は1から60の整数だけ(tmp_path, name, value):
    path = tmp_path / "settings.yaml"
    path.write_text(f"{name}: {value}\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        Settings.load(str(path))


def test_セットのグループは無くてもよく_1文字と30文字は通る():
    assert SkillSetEntry(name="a", url="http://git.test/a.git").group is None
    assert SkillSetEntry(name="a", url="http://git.test/a.git", group="A").group == "A"
    assert SkillSetEntry(name="a", url="http://git.test/a.git", group="開" * 30).group == "開" * 30


@pytest.mark.parametrize("group", ["", "g" * 31])
def test_セットのグループが0文字か31文字以上なら読み込みで断る(tmp_path, group):
    path = tmp_path / "settings.yaml"
    path.write_text(
        f"skill_sets:\n  - name: a\n    url: http://git.test/a.git\n    group: '{group}'\n", encoding="utf-8"
    )
    with pytest.raises(ValidationError):
        Settings(settings_file=str(path))


def test_セットのグループを設定ファイルから読む(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(
        "skill_sets:\n  - name: isdd\n    url: http://git.test/a.git\n    group: AI開発フロー\n"
        "  - name: plain\n    url: http://git.test/b.git\n",
        encoding="utf-8",
    )
    settings = Settings(settings_file=str(path))
    assert [entry.group for entry in settings.skill_sets] == ["AI開発フロー", None]
