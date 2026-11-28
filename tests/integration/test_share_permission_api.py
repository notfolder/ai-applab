"""共有の権限 API の結合テスト。権限の追加と変更、削除。"""

import pytest
from conftest import NOT_OWNER, DockerError, ExecResult, assert_error

NOT_REGISTERED = "その利用者は登録されていません"
OWNER_FIXED = "持ち主の権限は変えられません"
SHARE = "taro-dev-env"


@pytest.fixture
def taro(platform):
    return platform.api_user("taro")


@pytest.fixture
def jiro(platform):
    return platform.api_user("jiro")


@pytest.fixture
def hanako(platform):
    return platform.api_user("hanako")


@pytest.fixture
def env(taro):
    response = taro.post("/api/environments", json={"name": "dev-env"})
    assert response.status_code == 200
    return response.json()["id"]


def put(client, environment_id, username, permission):
    return client.put(
        f"/api/environments/{environment_id}/share-permissions/{username}", json={"permission": permission}
    )


def remove(client, environment_id, username):
    return client.delete(f"/api/environments/{environment_id}/share-permissions/{username}")


def listed(client, environment_id):
    permissions = client.get(f"/api/environments/{environment_id}").json()["share"]["permissions"]
    return [(p["username"], p["permission"]) for p in permissions]


def smb(platform, parameter):
    return set(platform.docker.shares[SHARE][parameter].split())


# ---- 追加と変更 ----


def test_環境を作ると持ち主が読み書きの権限を持つ(platform, taro, env):
    assert listed(taro, env) == [("taro", "write")]
    assert smb(platform, "valid users") == {"taro"}
    assert smb(platform, "write list") == {"taro"}


@pytest.mark.parametrize("permission", ["read", "write"])
def test_権限を足すと更新後の権限の一覧を返す(platform, taro, jiro, env, permission):
    response = put(taro, env, "jiro", permission)
    assert response.status_code == 200
    assert [(p["username"], p["display_name"], p["permission"], p["is_owner"]) for p in response.json()["permissions"]] == [
        ("taro", "taro さん", "write", True),
        ("jiro", "jiro さん", permission, False),
    ]
    assert listed(taro, env) == [("taro", "write"), ("jiro", permission)]


def test_権限を足すとSMBサーバーの共有に反映される(platform, taro, jiro, hanako, env):
    assert put(taro, env, "jiro", "read").status_code == 200
    assert put(taro, env, "hanako", "write").status_code == 200
    assert smb(platform, "valid users") == {"taro", "jiro", "hanako"}
    assert smb(platform, "write list") == {"taro", "hanako"}
    assert smb(platform, "read list") == {"jiro"}


def test_権限を変えると一覧とSMBサーバーの共有が変わる(platform, taro, jiro, env):
    put(taro, env, "jiro", "read")
    response = put(taro, env, "jiro", "write")
    assert response.status_code == 200
    assert listed(taro, env) == [("taro", "write"), ("jiro", "write")]
    assert smb(platform, "write list") == {"taro", "jiro"}
    assert "jiro" not in smb(platform, "read list")
    put(taro, env, "jiro", "read")
    assert listed(taro, env) == [("taro", "write"), ("jiro", "read")]
    assert smb(platform, "write list") == {"taro"}


@pytest.mark.parametrize("permission", ["admin", "", None, "READ", "rw"])
def test_権限はreadかwriteだけ(platform, taro, jiro, env, permission):
    response = put(taro, env, "jiro", permission)
    assert response.status_code == 400
    assert set(response.json()) == {"code", "message", "field"}
    assert listed(taro, env) == [("taro", "write")]


def test_権限の指定が無ければ400(platform, taro, jiro, env):
    assert taro.put(f"/api/environments/{env}/share-permissions/jiro", json={}).status_code == 400
    assert taro.put(f"/api/environments/{env}/share-permissions/jiro").status_code == 400
    assert listed(taro, env) == [("taro", "write")]


@pytest.mark.parametrize("username", ["nobody-here", "JIRO"])
def test_登録されていないユーザー名の追加は400(platform, taro, jiro, env, username):
    assert_error(put(taro, env, username, "read"), 400, NOT_REGISTERED, "username")
    assert listed(taro, env) == [("taro", "write")]
    assert smb(platform, "valid users") == {"taro"}


def test_無効な利用者の追加は400(platform, taro, jiro, env):
    admin = platform.admin()
    jiro_id = jiro.get("/api/auth/me").json()["id"]
    assert admin.post(f"/api/users/{jiro_id}/disable").status_code == 200
    assert_error(put(taro, env, "jiro", "read"), 400, NOT_REGISTERED, "username")
    assert listed(taro, env) == [("taro", "write")]
    assert admin.post(f"/api/users/{jiro_id}/enable").status_code == 200
    assert put(taro, env, "jiro", "read").status_code == 200


@pytest.mark.parametrize("permission", ["read", "write"])
def test_持ち主の権限の変更は400(platform, taro, env, permission):
    assert_error(put(taro, env, "taro", permission), 400, OWNER_FIXED)
    assert listed(taro, env) == [("taro", "write")]
    assert smb(platform, "write list") == {"taro"}


# ---- 削除 ----


def test_権限を消すと更新後の権限の一覧を返しSMBサーバーの共有から外れる(platform, taro, jiro, hanako, env):
    put(taro, env, "jiro", "read")
    put(taro, env, "hanako", "write")
    response = remove(taro, env, "jiro")
    assert response.status_code == 200
    assert [(p["username"], p["permission"]) for p in response.json()["permissions"]] == [
        ("taro", "write"),
        ("hanako", "write"),
    ]
    assert listed(taro, env) == [("taro", "write"), ("hanako", "write")]
    assert smb(platform, "valid users") == {"taro", "hanako"}
    assert "jiro" not in smb(platform, "read list")


def test_持ち主の権限の削除は400(platform, taro, jiro, env):
    put(taro, env, "jiro", "read")
    assert_error(remove(taro, env, "taro"), 400, OWNER_FIXED)
    assert listed(taro, env) == [("taro", "write"), ("jiro", "read")]
    assert smb(platform, "valid users") == {"taro", "jiro"}


def test_登録されていないユーザー名の削除は400(platform, taro, env):
    assert_error(remove(taro, env, "nobody-here"), 400, NOT_REGISTERED, "username")
    assert listed(taro, env) == [("taro", "write")]


# ---- 持ち主だけの操作 ----


def test_持ち主でなければ権限の追加と変更と削除は403(platform, taro, jiro, hanako, env):
    put(taro, env, "jiro", "read")
    for client in (jiro, platform.admin()):
        assert_error(put(client, env, "hanako", "read"), 403, NOT_OWNER)
        assert_error(put(client, env, "jiro", "write"), 403, NOT_OWNER)
        assert_error(remove(client, env, "jiro"), 403, NOT_OWNER)
        assert_error(remove(client, env, "taro"), 403, NOT_OWNER)
    assert listed(taro, env) == [("taro", "write"), ("jiro", "read")]
    assert smb(platform, "valid users") == {"taro", "jiro"}


def test_読み書きの権限をもらっても持ち主でなければ権限は変えられない(platform, taro, jiro, hanako, env):
    put(taro, env, "jiro", "write")
    assert_error(put(jiro, env, "hanako", "write"), 403, NOT_OWNER)
    assert_error(jiro.get(f"/api/environments/{env}"), 403, NOT_OWNER)


def test_無い環境の権限の操作は403(platform, taro, jiro):
    assert_error(put(taro, 999, "jiro", "read"), 403, NOT_OWNER)
    assert_error(remove(taro, 999, "jiro"), 403, NOT_OWNER)


def test_権限は環境ごとに別(platform, taro, jiro, env):
    second = taro.post("/api/environments", json={"name": "second-env"}).json()["id"]
    put(taro, env, "jiro", "read")
    assert listed(taro, second) == [("taro", "write")]
    assert set(platform.docker.shares["taro-second-env"]["valid users"].split()) == {"taro"}


# ---- SMB サーバーの操作の失敗 ----


@pytest.mark.parametrize("kind", ["unreachable", "command-failed"])
def test_SMBサーバーの操作に失敗したら500でDBの変更を取り消す(platform, taro, jiro, hanako, env, kind):
    put(taro, env, "jiro", "read")
    if kind == "unreachable":
        platform.docker.failures["exec_in_container"] = DockerError("SMB サーバーに届きません")
    else:
        platform.docker.exec_hook = lambda _container, _command: ExecResult(1, "失敗")
    message = "SMB 共有の設定に失敗しました"
    assert_error(put(taro, env, "hanako", "write"), 500, message)
    assert_error(put(taro, env, "jiro", "write"), 500, message)
    assert_error(remove(taro, env, "jiro"), 500, message)
    platform.docker.failures.clear()
    platform.docker.exec_hook = None
    assert listed(taro, env) == [("taro", "write"), ("jiro", "read")]
    assert put(taro, env, "hanako", "write").status_code == 200
    assert listed(taro, env) == [("taro", "write"), ("jiro", "read"), ("hanako", "write")]
