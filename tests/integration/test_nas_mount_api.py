"""NAS のマウント API（画面からの環境と本番環境の NAS のマウントの追加と解除）の結合テスト。"""

import pytest
from conftest import BUSY, NOT_OWNER, assert_error

OUTSIDE = "アプリ用フォルダの外は指定できません"
BAD_TARGET = "マウント先は /mnt/nas/ の下にしてください"
GIT_SETTINGS = {
    "ai_mode": "subscription",
    "git_kind": "gitlab",
    "git_host": "git.test",
    "git_token": "token-0001",
    "git_user_name": "name",
    "git_user_email": "taro@example.test",
}


@pytest.fixture
def taro(platform):
    client = platform.api_user("taro")
    client.put("/api/connection-settings", json=GIT_SETTINGS)
    return client


@pytest.fixture
def env(taro):
    return taro.post("/api/environments", json={"name": "stock"}).json()["id"]


def env_url(environment_id):
    return f"/api/environments/{environment_id}/nas-mounts"


def prod_url(environment_id):
    return f"/api/environments/{environment_id}/production/nas-mounts"


BODY = {"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}


def test_環境のNASのマウントの追加と解除は環境を作り直す(platform, taro, env):
    assert taro.post(env_url(env), json=BODY).json() == {"accepted": True}
    detail = taro.get(f"/api/environments/{env}").json()
    assert detail["nas_mounts"] == [{"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}]
    spec = platform.docker.specs[platform.container(env)]
    assert any(mount["Target"] == "/mnt/nas/team" for mount in spec.mounts)
    assert taro.request("DELETE", env_url(env), params={"target_path": "/mnt/nas/team"}).json() == {"accepted": True}
    assert taro.get(f"/api/environments/{env}").json()["nas_mounts"] == []


def test_環境のNASのマウントのエラー(platform, taro, env):
    assert_error(taro.post(env_url(env), json={**BODY, "nas_path": "../x"}), 400, OUTSIDE)
    assert_error(taro.post(env_url(env), json={**BODY, "target_path": "/srv/x"}), 400, BAD_TARGET)
    assert_error(taro.request("DELETE", env_url(env), params={"target_path": "/mnt/nas/none"}), 400, "そのマウントはありません")
    platform.set_row(env, busy_operation="stop")
    assert_error(taro.post(env_url(env), json=BODY), 409, BUSY)
    other = platform.api_user("jiro")
    assert_error(other.post(env_url(env), json=BODY), 403, NOT_OWNER)
    assert_error(other.request("DELETE", env_url(env), params={"target_path": "/mnt/nas/team"}), 403, NOT_OWNER)


def test_本番環境が無ければ404(platform, taro, env):
    assert_error(taro.post(prod_url(env), json=BODY), 404, "本番環境はありません")
    assert_error(taro.request("DELETE", prod_url(env), params={"target_path": "/mnt/nas/team"}), 404, "本番環境はありません")


def test_本番環境のNASのマウントの追加と解除は本番環境を作り直す(platform, taro, env):
    production = taro.post(f"/api/environments/{env}/production").json()
    assert taro.post(prod_url(env), json=BODY).json() == {"accepted": True}
    detail = taro.get(f"/api/environments/{env}/production").json()
    assert detail["nas_mounts"] == [{"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": True}]
    assert detail["state"] == "running"
    spec = platform.docker.specs[platform.settings.production_container(production["id"])]
    assert any(mount["Target"] == "/mnt/nas/team" for mount in spec.mounts)
    assert taro.get(f"/api/environments/{env}").json()["nas_mounts"] == []
    assert_error(taro.post(prod_url(env), json={**BODY, "nas_path": "/abs"}), 400, OUTSIDE)
    assert_error(taro.post(prod_url(env), json=BODY), 400, "そのマウント先は使われています")
    assert taro.request("DELETE", prod_url(env), params={"target_path": "/mnt/nas/team"}).status_code == 200
    assert taro.get(f"/api/environments/{env}/production").json()["nas_mounts"] == []


def test_本番環境が稼働中でなければ409で持ち主でなければ403(platform, taro, env):
    production = taro.post(f"/api/environments/{env}/production").json()
    platform.services.productions._update(production["id"], state="stopped")
    assert_error(taro.post(prod_url(env), json=BODY), 409, BUSY)
    other = platform.api_user("jiro")
    assert_error(other.post(prod_url(env), json=BODY), 403, NOT_OWNER)
