"""ログにキー、トークン、パスワードが出ないことの単体テスト。

秘密の値を使う操作を一通り実行し、成功のときも失敗のときも、ログのどこにも値が出ないことを確かめる。
"""

import io
import logging
import os
from types import SimpleNamespace

import pytest
from conftest import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    NAS_PASSWORD,
    SET_NAME,
    SET_TOKEN,
    USER_PASSWORD,
    ClaudecodeuiError,
    DockerError,
    ExecResult,
    FakeClaudecodeui,
    FakeClock,
    FakeDocker,
    Spawner,
    make_settings,
)
from docker.errors import APIError
from fastapi.testclient import TestClient
from git_repository_client import GitRepositoryClient
from nas_volume_client import NasVolumeClient

from applab import cli
from applab.database import engine_of
from applab.main import build_services, configure_logging, create_app

AI_KEY = "sk-ai-key-secret-aa11bb22"
GIT_TOKEN = "glpat-git-token-secret-cc33"
NEW_PASSWORD = "changed-pass-secret-dd44"
RESET_PASSWORD = "reset-pass-secret-ee55"
COMMIT = "c" * 40


class GitRunner:
    """git コマンドの呼び出しの代役。失敗のときは、認証の情報が入った出力を返す。"""

    def __init__(self):
        self.fail = False
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((list(args), kwargs.get("env", {})))
        header = kwargs.get("env", {}).get("GIT_CONFIG_VALUE_0", "")
        if self.fail:
            return SimpleNamespace(returncode=128, stdout="", stderr=f"fatal: could not read {SET_TOKEN} {header}")
        if args[1] == "clone":
            destination = args[-1]
            os.makedirs(os.path.join(destination, "workspace"))
            with open(os.path.join(destination, "first-prompt.md"), "w", encoding="utf-8") as handle:
                handle.write("要件を聞き取ってください")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "rev-parse" in args:
            return SimpleNamespace(returncode=0, stdout=COMMIT + "\n", stderr="")
        return SimpleNamespace(returncode=0, stdout=COMMIT + "\tHEAD\n", stderr="")


class NasApi:
    """NAS の連携ライブラリが使う低水準の Docker の API クライアントの代役。"""

    def __init__(self):
        self.fail = False
        self.volume_options = []

    def create_volume(self, **kwargs):
        self.volume_options.append(kwargs["driver_opts"]["o"])
        if self.fail:
            raise APIError(f"failed to mount: {kwargs['driver_opts']['o']}")

    def remove_volume(self, name, **_kwargs):
        if self.fail:
            raise APIError(f"volume is in use: password={NAS_PASSWORD}")

    def create_host_config(self, **kwargs):
        return kwargs

    def create_container(self, **_kwargs):
        return {"Id": "probe-1"}

    def start(self, _container_id):
        if self.fail:
            raise APIError(f"mount error(13): Permission denied password={NAS_PASSWORD}")

    def wait(self, _container_id, **_kwargs):
        return {"StatusCode": 0}

    def remove_container(self, _container_id, **_kwargs):
        return None


@pytest.fixture
def world(tmp_path):
    settings = make_settings(tmp_path)
    docker = FakeDocker(settings.container_name("samba"))
    ui = FakeClaudecodeui()
    runner = GitRunner()
    nas_api = NasApi()
    nas = NasVolumeClient(
        host=settings.nas_host,
        share=settings.nas_share,
        username=settings.nas_username,
        password=settings.nas_password,
        domain=settings.nas_domain,
        app_folder=settings.nas_app_folder,
        probe_image=settings.environment_image,
        api=nas_api,
    )
    clock = FakeClock()
    services = build_services(
        settings,
        docker=docker,
        git=GitRepositoryClient(runner=runner),
        nas=nas,
        claudecodeui=ui,
        spawn=Spawner(),
        sleep=clock.sleep,
        clock=clock,
    )
    app = create_app(services=services)
    with TestClient(app) as main_client:
        yield SimpleNamespace(
            settings=settings, docker=docker, ui=ui, runner=runner, nas_api=nas_api, services=services, app=app,
            main_client=main_client,
        )
    engine_of(services.sessions).dispose()


def login(world, username, password):
    client = TestClient(world.app)
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return client


def scenario(world):
    """秘密の値を使う操作を一通り実行する。使った秘密の値を返す。"""
    services, docker, ui = world.services, world.docker, world.ui
    secrets = {ADMIN_PASSWORD, USER_PASSWORD, NEW_PASSWORD, RESET_PASSWORD, AI_KEY, GIT_TOKEN, SET_TOKEN, NAS_PASSWORD}
    secrets |= {ui.ui_token, ui.api_key}

    # ログイン（成功と失敗）、利用者の登録、パスワードの変更と再設定
    admin = login(world, ADMIN_USERNAME, ADMIN_PASSWORD)
    anonymous = TestClient(world.app)
    assert anonymous.post("/api/auth/login", json={"username": ADMIN_USERNAME, "password": "wrong-" + ADMIN_PASSWORD}).status_code == 401
    for username in ("taro", "jiro"):
        created = admin.post("/api/users", json={"username": username, "display_name": username, "password": USER_PASSWORD})
        assert created.status_code == 200
    taro = login(world, "taro", USER_PASSWORD)
    jiro = login(world, "jiro", USER_PASSWORD)
    assert taro.put("/api/auth/password", json={"current_password": "wrong-pass", "new_password": NEW_PASSWORD}).status_code == 400
    assert taro.put("/api/auth/password", json={"current_password": USER_PASSWORD, "new_password": NEW_PASSWORD}).status_code == 200
    jiro_id = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "jiro")
    assert admin.post(f"/api/users/{jiro_id}/reset-password", json={"password": RESET_PASSWORD}).status_code == 200
    assert taro.get("/api/users").status_code == 403

    # 接続設定（AI のキーと Git のアクセストークン）
    connection = {
        "ai_mode": "endpoint",
        "ai_base_url": "https://ai.test/v1",
        "ai_key": AI_KEY,
        "git_kind": "gitlab",
        "git_host": "gitlab.test",
        "git_token": GIT_TOKEN,
        "git_user_name": "Taro",
        "git_user_email": "taro@applab.test",
    }
    assert taro.put("/api/connection-settings", json=connection).status_code == 200
    assert taro.put("/api/connection-settings", json={**connection, "git_user_email": "not-mail"}).status_code == 400
    assert taro.get("/api/connection-settings").status_code == 200
    assert jiro.put("/api/connection-settings", json={"ai_mode": "subscription"}).status_code == 200

    # セットの最新の版の確認の失敗（結果は 10 分間覚えているので、最初の確認を失敗させる）
    world.runner.fail = True
    assert services.skill_sets.check_set_update(SET_NAME, "d" * 40) is False
    world.runner.fail = False

    # 環境の作成（セットのアクセストークン、claudecodeui のパスワードと API キー、最初の会話）
    created = taro.post("/api/environments", json={"name": "dev-env", "set_name": SET_NAME})
    assert created.status_code == 200
    environment_id = created.json()["id"]
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    row = _row(world, environment_id)
    secrets |= {row["internal_token"], row["ui_password"]}
    assert world.docker.specs[world.settings.environment_container(environment_id)].environment["GIT_TOKEN"] == GIT_TOKEN
    assert taro.get("/api/environments").status_code == 200
    assert jiro.get(f"/api/environments/{environment_id}").status_code == 403

    # NAS のマウント（部署共通アカウント、環境の合言葉）と作り直し
    headers = {"X-Applab-Env-Token": row["internal_token"]}
    added = anonymous.post("/internal/nas-mounts", json={"nas_path": "team", "target_path": "/mnt/nas/team"}, headers=headers)
    assert added.status_code == 200
    assert any(NAS_PASSWORD in options for options in world.nas_api.volume_options)
    assert anonymous.get("/internal/nas-mounts", headers={"X-Applab-Env-Token": "wrong-" + row["internal_token"]}).status_code == 401

    # 公開アプリと関門（ログインのクッキー、署名付きの証明書、画面のトークン）
    app = taro.post(f"/api/environments/{environment_id}/apps", json={"name": "web-app", "port": 3000}).json()
    cookie = taro.cookies.get("applab_session")
    secrets.add(cookie)
    gate_headers = {"X-Applab-Port": str(app["public_port"])}
    passed = taro.get("/gate/app", headers=gate_headers)
    assert passed.status_code == 200
    secrets.add(passed.headers["X-Platform-Identity"])
    assert jiro.get("/gate/app", headers=gate_headers).status_code == 403
    screen = {"X-Applab-Port": str(row["screen_port"])}
    assert taro.get("/gate/env", headers=screen).status_code == 200
    assert jiro.get("/gate/env", headers=screen).status_code == 403
    assert taro.get("/gate/env-enter", headers=screen).status_code == 200
    ui.errors["login"] = ClaudecodeuiError(f"claudecodeui がエラーを返しました（401）{row['ui_password']}")
    assert taro.get("/gate/env-enter", headers=screen).status_code == 502
    del ui.errors["login"]

    # 失敗の分岐: NAS、入れ子の Docker、最初の会話、セットの取得、SMB サーバー、コンテナ、削除
    world.nas_api.fail = True
    docker.docker_status = "failed"
    assert anonymous.post("/internal/nas-mounts", json={"nas_path": "more", "target_path": "/mnt/nas/more"}, headers=headers).status_code == 200
    assert taro.get(f"/api/environments/{environment_id}").json()["warnings"]
    assert anonymous.request("DELETE", "/internal/nas-mounts", params={"target_path": "/mnt/nas/more"}, headers=headers).status_code == 200
    world.nas_api.fail = False

    ui.errors["start_conversation"] = ClaudecodeuiError(f"時間切れ {ui.api_key}")
    second = taro.post("/api/environments", json={"name": "second-env", "set_name": SET_NAME}).json()
    secrets |= {_row(world, second["id"])["internal_token"], _row(world, second["id"])["ui_password"]}
    world.runner.fail = True
    third = taro.post("/api/environments", json={"name": "third-env", "set_name": SET_NAME}).json()
    assert _row(world, third["id"])["state"] == "error"
    world.runner.fail = False

    docker.exec_hook = lambda container, command: (
        ExecResult(1, f"smbpasswd failed for {NEW_PASSWORD}") if container == docker.samba_container else None
    )
    assert taro.put("/api/auth/password", json={"current_password": NEW_PASSWORD, "new_password": "another-" + NEW_PASSWORD}).status_code == 500
    assert taro.put(f"/api/environments/{environment_id}/share-permissions/jiro", json={"permission": "read"}).status_code == 500
    docker.exec_hook = None

    docker.failures["create_container"] = DockerError(f"invalid environment GIT_TOKEN={GIT_TOKEN} ANTHROPIC_AUTH_TOKEN={AI_KEY}")
    assert taro.post(f"/api/environments/{environment_id}/stop").status_code == 200
    assert taro.post(f"/api/environments/{environment_id}/resume").status_code == 200
    assert _row(world, environment_id)["state"] == "error"
    del docker.failures["create_container"]

    docker.failures["remove_network"] = DockerError(f"network has active endpoints {row['internal_token']}")
    assert taro.request("DELETE", f"/api/environments/{environment_id}", json={"name": "dev-env"}).status_code == 200
    assert _row(world, environment_id)["error_message"] == "環境を削除できませんでした"
    del docker.failures["remove_network"]

    # 管理用のコマンド、利用者の無効化、起動時の整合
    out, err = io.StringIO(), io.StringIO()
    assert cli.run(["list"], services, out=out, err=err) == 0
    assert cli.run(["stop", "taro", "second-env"], services, out=out, err=err) == 0
    assert cli.run(["delete", "taro", "dev-env"], services, out=out, err=err) == 0
    assert cli.run(["delete", "taro", "none-env"], services, out=out, err=err) == 1
    taro_id = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "taro")
    assert admin.post(f"/api/users/{taro_id}/disable").status_code == 200
    services.environments.reconcile_on_startup()
    services.shares.reconcile_users()
    secrets.discard(None)
    return secrets, out.getvalue() + err.getvalue()


def _row(world, environment_id):
    from sqlalchemy import select

    from applab.database import session_scope
    from applab.models import Environment

    with session_scope(world.services.sessions) as db:
        environment = db.scalar(select(Environment).where(Environment.id == environment_id))
        return {column.name: getattr(environment, column.name) for column in Environment.__table__.columns}


def test_ログにキーとトークンとパスワードが出ない(world, caplog):
    caplog.set_level(logging.DEBUG)
    secrets, command_output = scenario(world)
    assert len(secrets) >= 14
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    lines = [formatter.format(record) for record in caplog.records]
    text = "\n".join(lines) + "\n" + caplog.text
    applab_records = [record for record in caplog.records if record.name.startswith("applab")]
    assert len(applab_records) >= 20
    assert any(record.levelno == logging.ERROR for record in applab_records)
    assert any(record.levelno == logging.INFO for record in applab_records)
    for secret in secrets:
        assert secret not in text
        assert secret not in command_output


def test_失敗の分岐はエラーログに出て_権限の無い操作は動作ログに出る(world, caplog):
    caplog.set_level(logging.DEBUG)
    scenario(world)
    errors = "\n".join(r.getMessage() for r in caplog.records if r.levelno == logging.ERROR)
    for expected in (
        "セットを取得できませんでした",
        "入れ子の Docker を起動できませんでした",
        "NAS に接続できませんでした",
        "最初の会話を開始できませんでした",
        "SMB サーバーの操作に失敗しました",
        "環境を起動できませんでした",
        "削除できませんでした",
    ):
        assert expected in errors, expected
    information = "\n".join(r.getMessage() for r in caplog.records if r.levelno == logging.INFO)
    assert "権限の無い操作を断りました" in information
    assert "セットの最新の版を取得できませんでした" in information


def test_通信のURLを出すライブラリのログは警告以上だけにする():
    configure_logging()
    for name in ("httpx", "httpcore", "docker", "urllib3"):
        assert logging.getLogger(name).getEffectiveLevel() >= logging.WARNING


def test_入力の誤りと操作の重なりとログインの失敗はログに出さない(platform, caplog):
    admin = platform.admin()
    taro = platform.api_user("taro")
    environment_id = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    caplog.clear()
    caplog.set_level(logging.DEBUG)
    assert taro.post("/api/environments", json={"name": "NG"}).status_code == 400
    assert taro.post("/api/environments", json={"name": "dev-env"}).status_code == 400
    assert taro.post(f"/api/environments/{environment_id}/resume").status_code == 409
    assert platform.client().post("/api/auth/login", json={"username": "taro", "password": "wrong-pass"}).status_code == 401
    assert platform.client().get("/api/environments").status_code == 401
    assert admin.post("/api/users", json={"username": "taro", "display_name": "x", "password": USER_PASSWORD}).status_code == 400
    assert [record for record in caplog.records if record.name.startswith("applab")] == []
