"""環境の中のコマンド専用の API の結合テスト。

合言葉による持ち主の割り出し、対象の環境の選択、各 API の正常系と、インターフェース仕様のエラーの全行
（401、404「その環境はありません」、400「その公開アプリはありません」、403「この操作は管理者だけができます」、
404「その利用者は登録されていません」、画面の API と同じエラー）を確かめる。
"""

import importlib.util
import io
import os
import subprocess
import sys

import pytest
from conftest import ADMIN_PASSWORD, ADMIN_USERNAME, BUSY, USER_PASSWORD, DockerError, assert_error

URL = "/internal/nas-mounts"
OUTSIDE = "アプリ用フォルダの外は指定できません"
BAD_TARGET = "マウント先は /mnt/nas/ の下にしてください"


@pytest.fixture
def taro(platform):
    return platform.api_user("taro")


@pytest.fixture
def env(platform, taro):
    """稼働中の環境の番号と、その環境の合言葉を付けたヘッダー。"""
    environment_id = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    return environment_id, {"X-Applab-Env-Token": platform.row(environment_id)["internal_token"]}


@pytest.fixture
def inside(platform):
    """環境の中からの通信（ログインのクッキーを持たない）。"""
    return platform.client()


def add(client, headers, nas_path="team/data", target_path="/mnt/nas/data", **extra):
    return client.post(URL, json={"nas_path": nas_path, "target_path": target_path, **extra}, headers=headers)


def remove(client, headers, target_path):
    return client.request("DELETE", URL, params={"target_path": target_path}, headers=headers)


def mounts(client, headers):
    response = client.get(URL, headers=headers)
    assert response.status_code == 200
    return response.json()


def nas_targets(platform, environment_id):
    spec = platform.docker.specs[platform.container(environment_id)]
    return {mount["Target"]: mount for mount in spec.mounts if mount["Target"].startswith("/mnt/nas/")}


# ---- NAS のマウント（合言葉） ----


@pytest.mark.parametrize("token", [None, "", "wrong-token", "Bearer x"])
def test_合言葉が違えば一覧も追加も解除も401(platform, inside, env, token):
    environment_id, _headers = env
    headers = {} if token is None else {"X-Applab-Env-Token": token}
    for response in (
        inside.get(URL, headers=headers),
        add(inside, headers),
        remove(inside, headers, "/mnt/nas/data"),
    ):
        assert response.status_code == 401
        assert set(response.json()) == {"code", "message", "field"}
    assert platform.row(environment_id)["state"] == "running"
    assert platform.nas.calls == []


def test_ログインのクッキーがあっても合言葉が無ければ401(platform, taro, env):
    assert taro.get(URL).status_code == 401
    assert add(taro, {}).status_code == 401
    assert platform.admin().get(URL).status_code == 401


def test_合言葉でその環境だけを操作できる(platform, taro, inside, env):
    environment_id, headers = env
    second = taro.post("/api/environments", json={"name": "second-env"}).json()["id"]
    second_headers = {"X-Applab-Env-Token": platform.row(second)["internal_token"]}
    assert add(inside, headers).status_code == 200
    assert mounts(inside, second_headers) == []
    assert_error(remove(inside, second_headers, "/mnt/nas/data"), 400, "そのマウントはありません")
    assert add(inside, second_headers).status_code == 200
    assert len(mounts(inside, headers)) == 1
    assert set(nas_targets(platform, environment_id)) == {"/mnt/nas/data"}
    assert set(nas_targets(platform, second)) == {"/mnt/nas/data"}
    assert remove(inside, headers, "/mnt/nas/data").status_code == 200
    assert len(mounts(inside, second_headers)) == 1


def test_削除した環境の合言葉は使えない(platform, taro, inside, env):
    environment_id, headers = env
    assert taro.request("DELETE", f"/api/environments/{environment_id}", json={"name": "dev-env"}).status_code == 200
    assert inside.get(URL, headers=headers).status_code == 401


# ---- NAS のマウント（一覧と追加） ----


def test_一覧は登録済みのマウントを返す(platform, inside, env):
    _environment_id, headers = env
    assert mounts(inside, headers) == []
    assert add(inside, headers, "team/data", "/mnt/nas/data", read_only=True).status_code == 200
    assert add(inside, headers, "team/out", "/mnt/nas/out").status_code == 200
    assert mounts(inside, headers) == [
        {"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True},
        {"nas_path": "team/out", "target_path": "/mnt/nas/out", "read_only": False},
    ]


def test_追加を受け付けると環境を作り直してマウントする(platform, taro, inside, env):
    environment_id, headers = env
    created = platform.docker.names().count("create_container")
    response = add(inside, headers, "team/data", "/mnt/nas/data", read_only=True)
    assert response.status_code == 200
    assert response.json()["accepted"] is True
    assert platform.docker.names().count("create_container") == created + 1
    volume = platform.settings.nas_volume(environment_id, 1)
    assert platform.nas.volumes[volume] == "team/data"
    target = nas_targets(platform, environment_id)["/mnt/nas/data"]
    assert (target["Type"], target["Source"], target["ReadOnly"]) == ("volume", volume, True)
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    assert detail["nas_mounts"] == [{"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True}]


def test_追加の受け付けは作り直しを待たずに応答する(platform, taro, inside, env):
    environment_id, headers = env
    platform.spawner.deferred = True
    assert add(inside, headers).status_code == 200
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "creating"
    assert platform.docker.containers[platform.container(environment_id)] == "running"
    platform.spawner.run_all()
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "running"
    assert "/mnt/nas/data" in nas_targets(platform, environment_id)


def test_読み取りだけの指定が無ければ読み書きでマウントする(platform, inside, env):
    environment_id, headers = env
    assert add(inside, headers).status_code == 200
    assert mounts(inside, headers)[0]["read_only"] is False
    assert nas_targets(platform, environment_id)["/mnt/nas/data"]["ReadOnly"] is False


@pytest.mark.parametrize(
    "nas_path",
    ["/team", "/", "..", ".", "../other", "team/..", "team/../../secret", "team/./data", "./team", "", "x" * 201, None, 5],
)
def test_NAS側のフォルダがアプリ用フォルダの外を指しうるなら400(platform, inside, env, nas_path):
    environment_id, headers = env
    assert_error(add(inside, headers, nas_path, "/mnt/nas/data"), 400, OUTSIDE)
    assert mounts(inside, headers) == []
    assert platform.nas.calls == []
    assert platform.row(environment_id)["state"] == "running"


@pytest.mark.parametrize(
    "target_path",
    [
        "/mnt/other/data",
        "/mnt/nas",
        "/mnt/nasx/data",
        "mnt/nas/data",
        "/workspace/data",
        "/etc",
        "/mnt/nas/../../etc",
        "/mnt/nas/data/..",
        "/mnt/nas/da ta",
        "/mnt/nas/データ",
        "/mnt/nas/data;x",
        "/mnt/nas/data\n",
        "/mnt/nas/" + "y" * 192,
        "",
        None,
        5,
    ],
)
def test_マウント先がmnt_nasの下でないか使えない文字を含むなら400(platform, inside, env, target_path):
    environment_id, headers = env
    assert_error(add(inside, headers, "team/data", target_path), 400, BAD_TARGET)
    assert mounts(inside, headers) == []
    assert platform.nas.calls == []
    assert platform.row(environment_id)["state"] == "running"


@pytest.mark.parametrize(
    ("nas_path", "target_path"),
    [("x" * 200, "/mnt/nas/long"), ("team", "/mnt/nas/" + "y" * 191), ("チーム/資料", "/mnt/nas/a.b_c-d/e")],
)
def test_検証の境界は通る(platform, inside, env, nas_path, target_path):
    _environment_id, headers = env
    assert add(inside, headers, nas_path, target_path).status_code == 200
    assert mounts(inside, headers) == [{"nas_path": nas_path, "target_path": target_path, "read_only": False}]


def test_項目の無い追加は400(platform, inside, env):
    _environment_id, headers = env
    assert inside.post(URL, json={}, headers=headers).status_code == 400
    assert inside.post(URL, headers=headers).status_code == 400
    assert_error(inside.post(URL, json={"nas_path": "team"}, headers=headers), 400, BAD_TARGET)
    assert_error(inside.post(URL, json={"target_path": "/mnt/nas/data"}, headers=headers), 400, OUTSIDE)


def test_同じマウント先があれば400(platform, inside, env):
    environment_id, headers = env
    assert add(inside, headers, "team/data", "/mnt/nas/data").status_code == 200
    created = platform.docker.names().count("create_container")
    assert_error(add(inside, headers, "team/other", "/mnt/nas/data"), 400, "そのマウント先は使われています")
    assert len(mounts(inside, headers)) == 1
    assert platform.docker.names().count("create_container") == created
    assert add(inside, headers, "team/data", "/mnt/nas/other").status_code == 200


def test_6件目は400(platform, inside, env):
    environment_id, headers = env
    for index in range(5):
        assert add(inside, headers, f"team/{index}", f"/mnt/nas/m{index}").status_code == 200
    created = platform.docker.names().count("create_container")
    assert_error(add(inside, headers, "team/5", "/mnt/nas/m5"), 400, "マウントは 5 件までです")
    assert len(mounts(inside, headers)) == 5
    assert platform.docker.names().count("create_container") == created
    assert len(nas_targets(platform, environment_id)) == 5
    assert remove(inside, headers, "/mnt/nas/m0").status_code == 200
    assert add(inside, headers, "team/5", "/mnt/nas/m5").status_code == 200


# ---- NAS のマウント（解除） ----


def test_解除を受け付けると環境を作り直してマウントを外す(platform, taro, inside, env):
    environment_id, headers = env
    add(inside, headers, "team/data", "/mnt/nas/data")
    add(inside, headers, "team/out", "/mnt/nas/out")
    volume = platform.settings.nas_volume(environment_id, 1)
    assert volume in platform.nas.volumes
    response = remove(inside, headers, "/mnt/nas/data")
    assert response.status_code == 200
    assert response.json()["accepted"] is True
    assert mounts(inside, headers) == [{"nas_path": "team/out", "target_path": "/mnt/nas/out", "read_only": False}]
    assert set(nas_targets(platform, environment_id)) == {"/mnt/nas/out"}
    assert volume not in platform.nas.volumes
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "running"


@pytest.mark.parametrize("target_path", ["/mnt/nas/none", "/mnt/nas", "", "team/data"])
def test_解除でそのマウントが無ければ400(platform, inside, env, target_path):
    environment_id, headers = env
    add(inside, headers, "team/data", "/mnt/nas/data")
    created = platform.docker.names().count("create_container")
    assert_error(remove(inside, headers, target_path), 400, "そのマウントはありません")
    assert len(mounts(inside, headers)) == 1
    assert platform.docker.names().count("create_container") == created


def test_マウント先を指定しない解除は400(platform, inside, env):
    _environment_id, headers = env
    assert_error(inside.request("DELETE", URL, headers=headers), 400, "そのマウントはありません")


# ---- NAS のマウント（操作の重なりと状態） ----


def test_環境が稼働中でなければ追加も解除も409(platform, taro, inside, env):
    environment_id, headers = env
    add(inside, headers, "team/data", "/mnt/nas/data")
    assert taro.post(f"/api/environments/{environment_id}/stop").status_code == 200
    assert_error(add(inside, headers, "team/out", "/mnt/nas/out"), 409, BUSY)
    assert_error(remove(inside, headers, "/mnt/nas/data"), 409, BUSY)
    assert mounts(inside, headers) == [{"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": False}]
    assert platform.row(environment_id)["state"] == "stopped"


def test_ほかの操作を実行中なら追加も解除も409(platform, inside, env):
    environment_id, headers = env
    add(inside, headers, "team/data", "/mnt/nas/data")
    platform.spawner.deferred = True
    assert add(inside, headers, "team/out", "/mnt/nas/out").status_code == 200
    assert_error(add(inside, headers, "team/more", "/mnt/nas/more"), 409, BUSY)
    assert_error(remove(inside, headers, "/mnt/nas/data"), 409, BUSY)
    platform.spawner.run_all()
    assert [m["target_path"] for m in mounts(inside, headers)] == ["/mnt/nas/data", "/mnt/nas/out"]
    assert platform.row(environment_id)["state"] == "running"


def test_作り直しの途中でも一覧は取得できる(platform, inside, env):
    _environment_id, headers = env
    platform.spawner.deferred = True
    assert add(inside, headers).status_code == 200
    assert len(mounts(inside, headers)) == 1


def test_作り直しに失敗したら環境はエラーになる(platform, taro, inside, env):
    environment_id, headers = env
    platform.docker.failures["create_container"] = DockerError("作れません")
    assert add(inside, headers).status_code == 200
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert (detail["state"], detail["error_message"]) == ("error", "環境を起動できませんでした")


def test_NASに接続できなくても追加は受け付け_環境は警告付きで稼働中になる(platform, taro, inside, env):
    environment_id, headers = env
    platform.nas.reachable = False
    assert add(inside, headers).status_code == 200
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    assert detail["warnings"] == ["NAS に接続できませんでした"]
    target = nas_targets(platform, environment_id)["/mnt/nas/data"]
    assert target["Type"] != "volume"
    assert target["ReadOnly"] is True




# ---- 共通の部品 ----

WRONG_TOKEN = "環境の合言葉が違います"
NO_ENVIRONMENT = "その環境はありません"
NO_APP = "その公開アプリはありません"
NO_USER = "その利用者は登録されていません"
ADMIN_ONLY = "この操作は管理者だけができます"


@pytest.fixture
def jiro(platform):
    return platform.api_user("jiro")


def token_of(platform, environment_id):
    return {"X-Applab-Env-Token": platform.row(environment_id)["internal_token"]}


def create_env(client, name):
    response = client.post("/api/environments", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()["id"]


@pytest.fixture
def admin_env(platform):
    """最初の管理者の稼働中の環境の番号と合言葉のヘッダー。"""
    admin = platform.admin()
    assert admin.put("/api/connection-settings", json={"ai_mode": "subscription"}).status_code == 200
    environment_id = create_env(admin, "admin-env")
    return environment_id, token_of(platform, environment_id)


ALL_APIS = [
    ("GET", "/internal/self"),
    ("GET", "/internal/skill-sets"),
    ("GET", "/internal/environments"),
    ("POST", "/internal/environments"),
    ("GET", "/internal/environment"),
    ("POST", "/internal/environment/stop"),
    ("POST", "/internal/environment/resume"),
    ("GET", "/internal/environment/unsaved-changes"),
    ("DELETE", "/internal/environment"),
    ("GET", "/internal/apps"),
    ("POST", "/internal/apps"),
    ("DELETE", "/internal/apps/web-app"),
    ("PUT", "/internal/apps/web-app/visibility"),
    ("POST", "/internal/apps/web-app/viewers"),
    ("DELETE", "/internal/apps/web-app/viewers/jiro"),
    ("GET", "/internal/share"),
    ("PUT", "/internal/share/jiro"),
    ("DELETE", "/internal/share/jiro"),
    ("GET", "/internal/nas-mounts"),
    ("POST", "/internal/nas-mounts"),
    ("DELETE", "/internal/nas-mounts"),
    ("GET", "/internal/connection-settings"),
    ("PUT", "/internal/connection-settings/ai"),
    ("PUT", "/internal/connection-settings/git"),
    ("PUT", "/internal/password"),
    ("GET", "/internal/users"),
    ("POST", "/internal/users"),
    ("POST", "/internal/users/jiro/disable"),
    ("POST", "/internal/users/jiro/enable"),
    ("POST", "/internal/users/jiro/reset-password"),
]

ENV_APIS = [
    ("GET", "/internal/environment"),
    ("POST", "/internal/environment/stop"),
    ("POST", "/internal/environment/resume"),
    ("GET", "/internal/environment/unsaved-changes"),
    ("DELETE", "/internal/environment"),
    ("GET", "/internal/apps"),
    ("POST", "/internal/apps"),
    ("DELETE", "/internal/apps/web-app"),
    ("PUT", "/internal/apps/web-app/visibility"),
    ("POST", "/internal/apps/web-app/viewers"),
    ("DELETE", "/internal/apps/web-app/viewers/jiro"),
    ("GET", "/internal/share"),
    ("PUT", "/internal/share/jiro"),
    ("DELETE", "/internal/share/jiro"),
    ("GET", "/internal/nas-mounts"),
    ("POST", "/internal/nas-mounts"),
    ("DELETE", "/internal/nas-mounts"),
]


# ---- 共通のエラー ----


@pytest.mark.parametrize(("method", "path"), ALL_APIS)
@pytest.mark.parametrize("token", [None, "", "wrong-token"])
def test_どのAPIも合言葉が違えば401(platform, inside, env, method, path, token):
    environment_id, _headers = env
    headers = {} if token is None else {"X-Applab-Env-Token": token}
    assert_error(inside.request(method, path, json={}, headers=headers), 401, WRONG_TOKEN)
    assert platform.row(environment_id)["state"] == "running"


def test_持ち主が無効なら合言葉が合っていても401(platform, taro, inside, env):
    environment_id, headers = env
    platform.spawner.deferred = True
    taro_id = platform.row(environment_id)["owner_id"]
    assert platform.admin().post(f"/api/users/{taro_id}/disable").status_code == 200
    assert_error(inside.get("/internal/self", headers=headers), 401, WRONG_TOKEN)
    assert_error(inside.get("/internal/environments", headers=headers), 401, WRONG_TOKEN)


@pytest.mark.parametrize(("method", "path"), ENV_APIS)
def test_持ち主の環境に無い名前なら404その環境はありません(platform, inside, env, jiro, method, path):
    environment_id, headers = env
    create_env(jiro, "jiro-env")
    for name in ("none-env", "jiro-env"):
        response = inside.request(method, path, params={"env": name}, json={}, headers=headers)
        assert_error(response, 404, NO_ENVIRONMENT)
    assert platform.row(environment_id)["state"] == "running"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("DELETE", "/internal/apps/none-app"),
        ("PUT", "/internal/apps/none-app/visibility"),
        ("POST", "/internal/apps/none-app/viewers"),
        ("DELETE", "/internal/apps/none-app/viewers/jiro"),
    ],
)
def test_公開アプリの名前が対象の環境に無ければ400その公開アプリはありません(platform, taro, inside, env, jiro, method, path):
    _environment_id, headers = env
    other = create_env(taro, "other-env")
    platform.services.published_apps.register(other, "none-app", 8000)
    assert_error(inside.request(method, path, json={"visibility": "all", "username": "jiro"}, headers=headers), 400, NO_APP)


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/internal/users"), ("POST", "/internal/users"), ("POST", "/internal/users/jiro/disable"),
     ("POST", "/internal/users/jiro/enable"), ("POST", "/internal/users/jiro/reset-password")],
)
def test_持ち主が管理者でなければ利用者の管理は403(platform, inside, env, jiro, method, path):
    _environment_id, headers = env
    body = {"username": "dave", "display_name": "デイブ", "password": "temp-pass-0001"}
    assert_error(inside.request(method, path, json=body, headers=headers), 403, ADMIN_ONLY)
    users = platform.admin().get("/api/users").json()
    assert "dave" not in [user["username"] for user in users]
    assert all(user["is_active"] for user in users)


@pytest.mark.parametrize("action", ["disable", "enable", "reset-password"])
def test_利用者の管理の相手が登録されていなければ404(platform, inside, admin_env, action):
    _environment_id, headers = admin_env
    response = inside.post(f"/internal/users/nobody/{action}", json={"password": "temp-pass-0001"}, headers=headers)
    assert_error(response, 404, NO_USER)


# ---- 呼び出した環境とセット ----


def test_selfは合言葉の環境の名前と持ち主のユーザー名と役割(platform, inside, env, admin_env):
    _environment_id, headers = env
    assert inside.get("/internal/self", headers=headers).json() == {
        "environment": "dev-env",
        "username": "taro",
        "role": "user",
    }
    assert inside.get("/internal/self", headers=admin_env[1]).json()["role"] == "admin"


def test_セットの一覧は名前と説明とグループと残りの数(platform, inside, env):
    _environment_id, headers = env
    body = inside.get("/internal/skill-sets", headers=headers).json()
    assert body["skill_sets"] == [{"name": "base-set", "description": "基本のセット", "group": ""}]
    assert (body["remaining"], body["max"]) == (2, 3)


# ---- 環境 ----


def test_環境の一覧は持ち主の環境だけで画面のAPIと同じ項目(platform, taro, inside, env, jiro):
    _environment_id, headers = env
    create_env(jiro, "jiro-env")
    body = inside.get("/internal/environments", headers=headers).json()
    assert body == taro.get("/api/environments").json()
    assert [row["name"] for row in body] == ["dev-env"]


def test_コマンドで環境を作ると持ち主の環境になり呼び出した環境と同じ言語(platform, taro, inside):
    source = taro.post("/api/environments", json={"name": "ja-env"}, headers={"Accept-Language": "ja-JP"}).json()["id"]
    headers = token_of(platform, source)
    response = inside.post(
        "/internal/environments", json={"name": "new-env", "set_names": ["base-set"]}, headers=headers
    )
    assert response.status_code == 200, response.text
    created = response.json()
    assert (created["name"], created["set_names"], created["owner"]) == ("new-env", ["base-set"], "taro")
    writes = [call[2] for call in platform.ui.calls if call[0] == "update_user_preferences"]
    assert writes == [{"userLanguage": "ja"}, {"userLanguage": "ja"}]
    assert [row["name"] for row in taro.get("/api/environments").json()] == ["ja-env", "new-env"]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"name": "dev-env"}, "その名前の環境があります"),
        ({"name": "Bad_Name"}, "名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください"),
        ({"name": "new-env", "set_names": ["none-set"]}, "そのセットはありません: none-set"),
        ({"name": "new-env", "set_names": "base-set"}, "セットの指定が正しくありません"),
        ({"name": "new-env", "set_names": ["base-set", 2]}, "セットの指定が正しくありません"),
    ],
)
def test_コマンドの環境の作成は画面と同じ文言で断る(platform, inside, env, payload, message):
    _environment_id, headers = env
    assert_error(inside.post("/internal/environments", json=payload, headers=headers), 400, message)


@pytest.mark.parametrize("payload", [{}, {"set_names": None}, {"set_names": []}])
def test_コマンドの環境の作成はセットの指定が無くても空でもよい(platform, inside, env, payload):
    _environment_id, headers = env
    response = inside.post("/internal/environments", json={"name": "new-env", **payload}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["set_names"] == []


def test_コマンドの環境の作成で同じグループのセットは1行と2行の文言で断る(make_platform):
    platform = make_platform(
        skill_sets=[
            {"name": "isdd", "url": "http://git.test/isdd.git", "group": "AI開発フロー"},
            {"name": "ai-dlc", "url": "http://git.test/ai-dlc.git", "group": "AI開発フロー"},
            {"name": "x1", "url": "http://git.test/x1.git", "group": "X"},
            {"name": "x2", "url": "http://git.test/x2.git", "group": "X"},
        ]
    )
    taro = platform.api_user("taro")
    source = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    headers = token_of(platform, source)
    inside = platform.client()
    response = inside.post(
        "/internal/environments", json={"name": "new-env", "set_names": ["ai-dlc", "isdd"]}, headers=headers
    )
    assert_error(response, 400, "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）", "set_names")
    response = inside.post(
        "/internal/environments", json={"name": "new-env", "set_names": ["x2", "isdd", "ai-dlc", "x1"]}, headers=headers
    )
    assert_error(
        response,
        400,
        "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）\nx1 と x2 は同時に選べません（グループ: X）",
        "set_names",
    )
    groups = [item["group"] for item in inside.get("/internal/skill-sets", headers=headers).json()["skill_sets"]]
    assert groups == ["AI開発フロー", "AI開発フロー", "X", "X"]


def test_環境の数の上限は画面と同じ(platform, taro, inside, env):
    _environment_id, headers = env
    create_env(taro, "env-2")
    create_env(taro, "env-3")
    response = inside.post("/internal/environments", json={"name": "env-4"}, headers=headers)
    assert_error(response, 400, "環境は 3 つまでです。不要な環境を削除してください")


def test_環境の詳細は画面のAPIと同じ項目(platform, taro, inside, env):
    environment_id, headers = env
    other = create_env(taro, "other-env")
    assert inside.get("/internal/environment", headers=headers).json() == taro.get(
        f"/api/environments/{environment_id}"
    ).json()
    assert inside.get("/internal/environment", params={"env": "other-env"}, headers=headers).json()["id"] == other


def test_ほかの環境の停止と再開と削除(platform, taro, inside, env):
    _environment_id, headers = env
    other = create_env(taro, "other-env")
    query = {"env": "other-env"}
    response = inside.post("/internal/environment/stop", params=query, headers=headers)
    assert response.status_code == 200
    assert response.json()["is_caller"] is False
    assert platform.row(other)["state"] == "stopped"
    assert inside.post("/internal/environment/resume", params=query, headers=headers).status_code == 200
    assert platform.row(other)["state"] == "running"
    status = inside.get("/internal/environment/unsaved-changes", params=query, headers=headers).json()
    assert status["status"] in ("unsaved", "clean", "unknown")
    assert inside.request("DELETE", "/internal/environment", params=query, headers=headers).status_code == 200
    assert platform.row(other) is None
    assert platform.clock.sleeps == []


def test_呼び出した環境の停止は応答を返してから止める(platform, inside, env):
    environment_id, headers = env
    platform.spawner.deferred = True
    response = inside.post("/internal/environment/stop", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_caller"] is True
    assert platform.docker.containers[platform.container(environment_id)] == "running"
    platform.spawner.run_all()
    assert platform.clock.sleeps == [2]
    assert platform.row(environment_id)["state"] == "stopped"


def test_呼び出した環境の削除は応答を返してから消す(platform, inside, env):
    environment_id, headers = env
    platform.spawner.deferred = True
    response = inside.request("DELETE", "/internal/environment", headers=headers)
    assert response.json() == {"is_caller": True}
    assert platform.container(environment_id) in platform.docker.containers
    platform.spawner.run_all()
    assert platform.clock.sleeps == [2]
    assert platform.row(environment_id) is None


def test_ほかの操作を実行中なら停止は409(platform, taro, inside, env):
    _environment_id, headers = env
    create_env(taro, "other-env")
    platform.spawner.deferred = True
    query = {"env": "other-env"}
    assert inside.post("/internal/environment/stop", params=query, headers=headers).status_code == 200
    assert_error(inside.post("/internal/environment/stop", params=query, headers=headers), 409, BUSY)


def test_稼働中の環境の再開は409(platform, inside, env):
    _environment_id, headers = env
    assert_error(inside.post("/internal/environment/resume", headers=headers), 409, BUSY)


def test_Gitに保管していない変更の確認(platform, inside, env):
    _environment_id, headers = env
    platform.docker.unsaved_answer = "unsaved"
    body = inside.get("/internal/environment/unsaved-changes", headers=headers).json()
    assert body["is_caller"] is True
    assert body["status"] in ("unsaved", "clean", "unknown")


# ---- 公開アプリと開ける人 ----


def test_公開アプリの登録と一覧と取り下げ(platform, taro, inside, env, jiro):
    environment_id, headers = env
    assert inside.get("/internal/apps", headers=headers).json() == []
    response = inside.post("/internal/apps", json={"name": "web-app", "port": 8000}, headers=headers)
    assert response.status_code == 200, response.text
    app = response.json()
    assert app["url"].startswith("http://applab.test:")
    apps = inside.get("/internal/apps", headers=headers).json()
    assert apps == taro.get(f"/api/environments/{environment_id}").json()["apps"]
    assert (apps[0]["name"], apps[0]["internal_port"], apps[0]["visibility"]) == ("web-app", 8000, "specified")
    assert inside.request("DELETE", "/internal/apps/web-app", headers=headers).status_code == 200
    assert inside.get("/internal/apps", headers=headers).json() == []


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"name": "web-app", "port": 80}, "ポート番号は 1024〜65535 にしてください"),
        ({"name": "Web App", "port": 8000}, "名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください"),
        ({"name": "web-app", "port": 9000}, "その名前の公開アプリがあります"),
    ],
)
def test_公開アプリの登録は画面と同じ文言で断る(platform, inside, env, payload, message):
    _environment_id, headers = env
    assert inside.post("/internal/apps", json={"name": "web-app", "port": 8000}, headers=headers).status_code == 200
    assert_error(inside.post("/internal/apps", json=payload, headers=headers), 400, message)


def test_ほかの環境の公開アプリを名前で操作できる(platform, taro, inside, env):
    _environment_id, headers = env
    other = create_env(taro, "other-env")
    query = {"env": "other-env"}
    assert inside.post("/internal/apps", params=query, json={"name": "web-app", "port": 8000}, headers=headers).status_code == 200
    assert inside.get("/internal/apps", headers=headers).json() == []
    assert [app["name"] for app in inside.get("/internal/apps", params=query, headers=headers).json()] == ["web-app"]
    assert platform.services.environments.get_detail(platform.row(other)["owner_id"], other)["apps"][0]["name"] == "web-app"


def test_開ける人の追加と削除と範囲の切り替え(platform, inside, env, jiro):
    _environment_id, headers = env
    inside.post("/internal/apps", json={"name": "web-app", "port": 8000}, headers=headers)
    response = inside.post("/internal/apps/web-app/viewers", json={"username": "jiro"}, headers=headers)
    assert [viewer["username"] for viewer in response.json()["viewers"]] == ["taro", "jiro"]
    response = inside.put("/internal/apps/web-app/visibility", json={"visibility": "all"}, headers=headers)
    assert response.json()["visibility"] == "all"
    response = inside.request("DELETE", "/internal/apps/web-app/viewers/jiro", headers=headers)
    assert [viewer["username"] for viewer in response.json()["viewers"]] == ["taro"]


def test_開ける人の操作は画面と同じ文言で断る(platform, inside, env):
    _environment_id, headers = env
    inside.post("/internal/apps", json={"name": "web-app", "port": 8000}, headers=headers)
    assert_error(
        inside.post("/internal/apps/web-app/viewers", json={"username": "nobody"}, headers=headers), 400, NO_USER
    )
    assert_error(inside.request("DELETE", "/internal/apps/web-app/viewers/taro", headers=headers), 400, "持ち主は外せません")
    assert_error(
        inside.put("/internal/apps/web-app/visibility", json={"visibility": "x"}, headers=headers),
        400,
        "開ける人の範囲を選んでください",
    )


# ---- SMB 共有の権限 ----


def test_SMB共有の接続先と権限の表示と変更(platform, taro, inside, env, jiro):
    environment_id, headers = env
    share = inside.get("/internal/share", headers=headers).json()
    assert share == taro.get(f"/api/environments/{environment_id}").json()["share"]
    assert share["path"] == "\\\\applab.test\\taro-dev-env"
    response = inside.put("/internal/share/jiro", json={"permission": "read"}, headers=headers)
    assert response.status_code == 200
    assert {row["username"]: row["permission"] for row in response.json()["permissions"]} == {"taro": "write", "jiro": "read"}
    response = inside.request("DELETE", "/internal/share/jiro", headers=headers)
    assert [row["username"] for row in response.json()["permissions"]] == ["taro"]


def test_SMB共有の権限は画面と同じ文言で断る(platform, inside, env):
    _environment_id, headers = env
    assert_error(inside.put("/internal/share/nobody", json={"permission": "read"}, headers=headers), 400, NO_USER)
    assert_error(inside.put("/internal/share/taro", json={"permission": "read"}, headers=headers), 400, "持ち主の権限は変えられません")
    assert_error(inside.request("DELETE", "/internal/share/taro", headers=headers), 400, "持ち主の権限は変えられません")


# ---- 接続設定とパスワード ----


def test_接続設定の表示は伏せ字(platform, taro, inside, env):
    _environment_id, headers = env
    taro.put(
        "/api/connection-settings",
        json={"ai_mode": "endpoint", "ai_base_url": "https://ai.test/v1", "ai_key": "sk-ai-key-secret-1234"},
    )
    body = inside.get("/internal/connection-settings", headers=headers).json()
    assert body == taro.get("/api/connection-settings").json()
    assert body["ai_key_masked"] == "****1234"
    assert "sk-ai-key-secret" not in repr(body)


def test_AIの接続方式の変更はGitの部分を残す(platform, taro, inside, env):
    _environment_id, headers = env
    taro.put(
        "/api/connection-settings",
        json={
            "ai_mode": "subscription",
            "git_kind": "gitlab",
            "git_host": "gitlab.test",
            "git_token": "glpat-token-1111",
            "git_user_name": "Taro",
            "git_user_email": "taro@example.com",
        },
    )
    response = inside.put(
        "/internal/connection-settings/ai",
        json={"mode": "endpoint", "url": "https://ai.test/v1", "key": "sk-ai-key-2222"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = taro.get("/api/connection-settings").json()
    assert (body["ai_mode"], body["ai_key_masked"]) == ("endpoint", "****2222")
    assert (body["git_kind"], body["git_host"], body["git_token_masked"]) == ("gitlab", "gitlab.test", "****1111")


def test_Gitの接続先の変更とnone(platform, taro, inside, env):
    _environment_id, headers = env
    payload = {"kind": "github", "token": "ghp-3333", "name": "Taro", "email": "taro@example.com"}
    assert inside.put("/internal/connection-settings/git", json=payload, headers=headers).status_code == 200
    body = taro.get("/api/connection-settings").json()
    assert (body["ai_mode"], body["git_kind"], body["git_token_masked"]) == ("subscription", "github", "****3333")
    assert inside.put("/internal/connection-settings/git", json={"kind": "none"}, headers=headers).status_code == 200
    assert taro.get("/api/connection-settings").json()["git_kind"] == ""


@pytest.mark.parametrize(
    ("path", "payload", "message"),
    [
        ("ai", {"mode": "endpoint", "url": "ftp://x", "key": "sk-1"}, "接続先の URL は http:// か https:// で始まるものにしてください"),
        ("ai", {"mode": "endpoint", "url": "https://ai.test/v1"}, "キーは 1〜500 文字で入力してください"),
        ("ai", {"mode": "endpoint", "url": "https://ai.test/v1", "key": "k" * 501}, "キーは 1〜500 文字で入力してください"),
        ("git", {"kind": "gitlab", "host": "gitlab.test", "token": "t", "name": "T", "email": "bad"}, "メールアドレスの形式が正しくありません"),
        ("git", {"kind": "gitlab", "host": "bad host", "token": "t", "name": "T", "email": "t@example.com"}, "Git のホスト名を入力してください"),
        ("git", {"kind": "bitbucket"}, "Git の種類は GitLab か GitHub を選んでください"),
        ("git", {"kind": "github", "host": "github.com", "name": "T", "email": "t@example.com"}, "GitHub ではホスト名を指定しません"),
        ("git", {"kind": "gitlab", "host": "gitlab.test", "token": "t", "clear_token": True, "name": "T", "email": "t@example.com"}, "アクセストークンを消すときは、新しいアクセストークンを入れないでください"),
    ],
)
def test_接続設定の変更は画面と同じ文言で断る(platform, taro, inside, env, path, payload, message):
    _environment_id, headers = env
    before = taro.get("/api/connection-settings").json()
    assert_error(inside.put(f"/internal/connection-settings/{path}", json=payload, headers=headers), 400, message)
    assert taro.get("/api/connection-settings").json() == before


def test_Gitの接続先の変更はGitHubでホスト名なし_トークンなしで登録でき_トークンを消せる(platform, taro, inside, env):
    _environment_id, headers = env
    payload = {"kind": "github", "name": "Taro", "email": "taro@example.com"}
    assert inside.put("/internal/connection-settings/git", json=payload, headers=headers).status_code == 200
    body = taro.get("/api/connection-settings").json()
    assert (body["git_kind"], body["git_host"], body["git_token_masked"]) == ("github", "github.com", "")
    payload = {"kind": "gitlab", "host": "gitlab.test", "token": "glpat-7777", "name": "Taro", "email": "taro@example.com"}
    assert inside.put("/internal/connection-settings/git", json=payload, headers=headers).status_code == 200
    assert inside.put("/internal/connection-settings/git", json={**payload, "token": ""}, headers=headers).status_code == 200
    assert taro.get("/api/connection-settings").json()["git_token_masked"] == "****7777"
    response = inside.put("/internal/connection-settings/git", json={**payload, "token": "", "clear_token": True}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["git_token_masked"] == ""


def test_AIの接続方式が未登録ならGitの変更は断る(platform, inside):
    hanako = platform.api_user("hanako")
    environment_id = create_env(hanako, "dev-env")
    from applab.database import session_scope
    from applab.models import ConnectionSettings

    with session_scope(platform.services.sessions) as db:
        db.delete(db.get(ConnectionSettings, platform.row(environment_id)["owner_id"]))
    payload = {"kind": "github", "token": "ghp-1", "name": "H", "email": "h@example.com"}
    response = inside.put("/internal/connection-settings/git", json=payload, headers=token_of(platform, environment_id))
    assert_error(response, 400, "AI の接続方式を選んでください")


def test_パスワードの変更で新しいパスワードでログインできる(platform, inside, env):
    _environment_id, headers = env
    payload = {"current_password": USER_PASSWORD, "new_password": "new-pass-0002"}
    assert inside.put("/internal/password", json=payload, headers=headers).status_code == 200
    assert platform.client().post("/api/auth/login", json={"username": "taro", "password": "new-pass-0002"}).status_code == 200


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"current_password": "wrong-pass", "new_password": "new-pass-0002"}, "今のパスワードが違います"),
        ({"current_password": USER_PASSWORD, "new_password": "short"}, "パスワードは 8 文字以上にしてください"),
    ],
)
def test_パスワードの変更は画面と同じ文言で断る(platform, inside, env, payload, message):
    _environment_id, headers = env
    assert_error(inside.put("/internal/password", json=payload, headers=headers), 400, message)


# ---- 利用者の管理 ----


def test_管理者の環境から利用者を管理できる(platform, inside, admin_env, jiro):
    _environment_id, headers = admin_env
    users = inside.get("/internal/users", headers=headers).json()
    assert users == platform.admin().get("/api/users").json()
    response = inside.post(
        "/internal/users",
        json={"username": "dave", "display_name": "デイブ", "password": "temp-pass-0001", "is_admin": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert platform.client().post("/api/auth/login", json={"username": "dave", "password": "temp-pass-0001"}).status_code == 200
    assert inside.post("/internal/users/dave/disable", headers=headers).json()["is_active"] is False
    assert platform.client().post("/api/auth/login", json={"username": "dave", "password": "temp-pass-0001"}).status_code == 401
    assert inside.post("/internal/users/dave/enable", headers=headers).json()["is_active"] is True
    response = inside.post("/internal/users/dave/reset-password", json={"password": "temp-pass-0002"}, headers=headers)
    assert response.status_code == 200
    assert platform.client().post("/api/auth/login", json={"username": "dave", "password": "temp-pass-0002"}).status_code == 200


def test_利用者の管理は画面と同じ文言で断る(platform, inside, admin_env):
    _environment_id, headers = admin_env
    body = {"username": "admin", "display_name": "重複", "password": "temp-pass-0001"}
    assert_error(inside.post("/internal/users", json=body, headers=headers), 400, "そのユーザー名は使われています")
    assert_error(inside.post(f"/internal/users/{ADMIN_USERNAME}/disable", headers=headers), 400, "自分自身は無効化できません")
    response = inside.post(f"/internal/users/{ADMIN_USERNAME}/reset-password", json={"password": "x"}, headers=headers)
    assert_error(response, 400, "パスワードは 8 文字以上にしてください")
    assert platform.client().post(
        "/api/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    ).status_code == 200


# ---- 環境の中のコマンドから API まで ----


def load_tool():
    tools = os.path.join(os.path.dirname(__file__), "..", "..", "environment", "tools")
    if tools not in sys.path:
        sys.path.append(tools)
    spec = importlib.util.spec_from_file_location("applab_tool_integration", os.path.join(tools, "applab.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def command(platform, inside, env, monkeypatch, tmp_path):
    """``applab`` コマンドを、通信の部分だけ結合テスト用のクライアントに差し替えて実行する関数。"""
    _environment_id, headers = env
    tool = load_tool()

    def call_platform(method, path, payload=None, query=None):
        response = inside.request(method, path, json=payload, params=query, headers=headers)
        if response.status_code >= 400:
            raise RuntimeError(response.json().get("message") or "基盤に接続できません")
        return response.json()

    monkeypatch.setattr(tool, "call_platform", call_platform)
    folder = tmp_path / "workspace"
    folder.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    (folder / ".gitignore").write_text(".env\n", encoding="utf-8")
    monkeypatch.chdir(folder)

    def run(*argv, dotenv=None):
        if dotenv is not None:
            (folder / ".env").write_text(dotenv, encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        code = tool.main(list(argv), out=out, err=err)
        return code, out.getvalue().splitlines(), err.getvalue().splitlines()

    return run


def test_コマンドでNASのマウントを追加して一覧に出し解除できる(platform, env, command):
    environment_id, _headers = env
    assert command("nas", "list") == (0, ["マウントはありません"], [])
    assert command("nas", "add", "team/data", "/mnt/nas/data", "--read-only") == (
        0,
        ["環境を作り直します。会話が中断します", "依頼を受け付けました"],
        [],
    )
    assert command("nas", "list") == (0, ["team/data\t/mnt/nas/data\t読み取りだけ"], [])
    assert nas_targets(platform, environment_id)["/mnt/nas/data"]["ReadOnly"] is True
    assert command("nas", "remove", "/mnt/nas/data") == (
        0,
        ["環境を作り直します。会話が中断します", "依頼を受け付けました"],
        [],
    )
    assert command("nas", "add", "../secret", "/mnt/nas/secret")[2] == [OUTSIDE]


def test_コマンドで公開アプリと開ける人と共有の権限を設定できる(platform, taro, env, command, jiro):
    environment_id, _headers = env
    assert command("app", "list") == (0, ["公開アプリはありません"], [])
    code, out, err = command("app", "add", "web-app", "8000")
    assert (code, err) == (0, [])
    assert out[0].startswith("公開アプリを登録しました\thttp://applab.test:")
    assert command("app", "add", "web-app", "8001") == (1, [], ["その名前の公開アプリがあります"])
    assert command("app", "add", "web-two", "80") == (1, [], ["ポート番号は 1024〜65535 にしてください"])
    assert command("viewer", "add", "web-app", "jiro") == (0, ["開ける人に足しました"], [])
    assert command("viewer", "list", "web-app") == (0, ["指定した人だけ", "taro", "jiro"], [])
    assert command("viewer", "scope", "web-app", "all") == (0, ["開ける人の範囲を変えました"], [])
    assert command("share", "set", "jiro", "read") == (0, ["共有の権限を変えました"], [])
    assert command("share", "show") == (0, ["\\\\applab.test\\taro-dev-env", "taro\t読み書き", "jiro\t読み取りだけ"], [])
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["apps"][0]["visibility"] == "all"
    assert command("app", "remove", "web-app") == (0, ["公開アプリを取り下げました"], [])
    assert command("app", "remove", "web-app") == (1, [], [NO_APP])


def test_コマンドで環境を操作できる(platform, taro, env, command, jiro):
    environment_id, _headers = env
    create_env(jiro, "jiro-env")
    assert command("set", "list") == (0, ["base-set\t基本のセット\t"], [])
    assert command("env", "create", "new-env", "--set", "base-set") == (0, ["依頼を受け付けました"], [])
    assert command("env", "list")[1] == ["dev-env\t-\t稼働中\t0\t本番環境なし", "new-env\tbase-set\t稼働中\t0\t本番環境なし"]
    assert command("env", "stop", "--env", "new-env") == (0, ["依頼を受け付けました"], [])
    assert command("env", "resume", "--env", "new-env") == (0, ["依頼を受け付けました"], [])
    assert command("env", "delete", "--env", "new-env")[0] == 1
    assert command("env", "delete", "--env", "new-env", "--yes") == (0, ["依頼を受け付けました"], [])
    assert command("env", "show", "--env", "jiro-env") == (1, [], [NO_ENVIRONMENT])
    assert command("env", "show")[1][0] == "状態\t稼働中"
    assert command("env", "stop") == (0, ["環境を停止します。会話が中断します", "依頼を受け付けました"], [])
    assert platform.row(environment_id)["state"] == "stopped"


def test_コマンドで接続設定とパスワードを変えられ出力に秘密が出ない(platform, taro, env, command):
    code, out, err = command(
        "settings", "ai", "--mode", "endpoint", "--url", "https://ai.test/v1", dotenv="APPLAB_AI_KEY=sk-ai-key-9999\n"
    )
    assert (code, out, err) == (0, ["接続設定を変えました。環境を停止して再開すると反映されます"], [])
    code, out, _err = command("settings", "show")
    assert "AI のキー\t****9999" in out
    assert "sk-ai-key-9999" not in "\n".join(out)
    dotenv = f"APPLAB_CURRENT_PASSWORD={USER_PASSWORD}\nAPPLAB_NEW_PASSWORD=new-pass-0003\n"
    code, out, err = command("password", dotenv=dotenv)
    assert (code, out, err) == (0, ["パスワードを変えました"], [])
    assert "new-pass-0003" not in "\n".join(out + err)
    assert platform.client().post("/api/auth/login", json={"username": "taro", "password": "new-pass-0003"}).status_code == 200


def test_一般の利用者の環境からのコマンドの利用者の管理は断られる(platform, command):
    assert command("user", "list") == (1, [], [ADMIN_ONLY])


# ---- 本番環境（環境の中のコマンド専用の API） ----

GIT_SETTINGS = {
    "ai_mode": "subscription",
    "git_kind": "gitlab",
    "git_host": "git.test",
    "git_token": "token-0001",
    "git_user_name": "太郎",
    "git_user_email": "taro@example.test",
}
NO_PRODUCTION = "本番環境はありません"


@pytest.fixture
def prod_env(platform, taro, env):
    """メールアドレスを登録した持ち主の環境（本番環境はまだ無い）。"""
    assert taro.put("/api/connection-settings", json=GIT_SETTINGS).status_code == 200
    return env


def create_prod(inside, headers, **params):
    response = inside.post("/internal/production", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


PRODUCTION_CALLS = [
    ("GET", "/internal/production", None),
    ("DELETE", "/internal/production", None),
    ("POST", "/internal/production/release", {"commit": ""}),
    ("POST", "/internal/production/rollback", None),
    ("POST", "/internal/production/restart", {"service": ""}),
    ("POST", "/internal/production/stop", None),
    ("POST", "/internal/production/resume", None),
    ("GET", "/internal/production/dotenv", None),
    ("PUT", "/internal/production/dotenv/A", {"value": "1"}),
    ("DELETE", "/internal/production/dotenv/A", None),
    ("PUT", "/internal/production/limits", {"memory": 2}),
    ("PUT", "/internal/production/startup-wait", {"minutes": 3}),
    ("GET", "/internal/production/relay-records", None),
    ("GET", "/internal/apps?prod=1", None),
    ("POST", "/internal/apps?prod=1", {"name": "web-app", "port": 3000}),
    ("GET", "/internal/nas-mounts?prod=1", None),
    ("POST", "/internal/nas-mounts?prod=1", {"nas_path": "team", "target_path": "/mnt/nas/team"}),
]


@pytest.mark.parametrize("method,url,body", PRODUCTION_CALLS)
def test_本番環境が無ければ作成のほかは404(platform, inside, prod_env, method, url, body):
    _environment_id, headers = prod_env
    response = inside.request(method, url, headers=headers, json=body)
    assert_error(response, 404, NO_PRODUCTION)


@pytest.mark.parametrize("method,url,body", [("POST", "/internal/production", None)] + PRODUCTION_CALLS)
def test_本番環境のAPIも合言葉が違えば401(platform, inside, prod_env, method, url, body):
    response = inside.request(method, url, headers={"X-Applab-Env-Token": "wrong"}, json=body)
    assert response.status_code == 401


def test_本番環境の作成と詳細と環境の名前での指定(platform, taro, inside, prod_env):
    environment_id, headers = prod_env
    other_id = taro.post("/api/environments", json={"name": "other-env"}).json()["id"]
    created = create_prod(inside, headers, env="other-env")
    assert created["environment_id"] == other_id
    detail = inside.get("/internal/production", headers=headers, params={"env": "other-env"}).json()
    assert detail["state"] == "running"
    assert detail["environment_name"] == "other-env"
    assert detail["limits"] == {"memory_gb": 2, "cpus": 1, "memory_max": 4, "cpus_max": 2}
    assert_error(inside.get("/internal/production", headers=headers), 404, NO_PRODUCTION)
    assert_error(inside.post("/internal/production", headers=headers, params={"env": "nothing"}), 404, "その環境はありません")
    assert_error(inside.post("/internal/production", headers=headers, params={"env": "other-env"}), 400, "本番環境は既にあります")
    assert environment_id


def test_本番環境の作成はGitの接続先とメールアドレスが無ければ断る(platform, inside, env):
    _environment_id, headers = env
    assert_error(
        inside.post("/internal/production", headers=headers), 400, "接続設定に Git の接続先とメールアドレスを登録してください"
    )


def test_本番環境の作成はpush済みでなければ画面と同じ文言で断る(platform, inside, prod_env):
    _environment_id, headers = prod_env
    del platform.docker.git_answers["commits"]["refs/remotes/origin/main"]
    assert_error(
        inside.post("/internal/production", headers=headers),
        400,
        "リモートの既定のブランチに push されていないため、本番環境を作れません",
    )
    platform.docker.git_answers["commits"]["refs/remotes/origin/main"] = "a" * 40
    create_prod(inside, headers)


def test_本番環境の詳細はリモートの既定のブランチの名前を返す(platform, inside, prod_env):
    _environment_id, headers = prod_env
    create_prod(inside, headers)
    detail = inside.get("/internal/production", headers=headers).json()
    assert detail["default_branch"] == {"name": "main"}


def test_本番環境のAPIのエラーは画面と同じ文言(platform, inside, prod_env):
    environment_id, headers = prod_env
    create_prod(inside, headers)
    assert_error(
        inside.post("/internal/production/release", headers=headers, json={"commit": ""}),
        400,
        "先に本番の公開アプリを登録してください",
    )
    assert inside.post("/internal/apps", headers=headers, params={"prod": "1"}, json={"name": "web-app", "port": 3000}).status_code == 200
    platform.docker.git_answers["repository"] = False
    assert_error(
        inside.post("/internal/production/release", headers=headers, json={"commit": ""}),
        400,
        "作業フォルダが Git リポジトリではありません",
    )
    platform.docker.git_answers["repository"] = True
    assert_error(
        inside.post("/internal/production/release", headers=headers, json={"commit": "nope"}), 400, "そのコミットはありません"
    )
    platform.docker.git_answers["tree"] = ["compose.yaml"]
    assert_error(inside.post("/internal/production/release", headers=headers, json={}), 400, ".env.example がありません")
    platform.docker.git_answers["tree"] = [".env.example"]
    assert_error(inside.post("/internal/production/release", headers=headers, json={}), 400, "compose のファイルがありません")
    platform.docker.git_answers["tree"] = [".env.example", "compose.yaml"]
    platform.docker.git_answers["env_example"] = "DB_PASSWORD=\nAPI_KEY=\n"
    assert_error(
        inside.post("/internal/production/release", headers=headers, json={}),
        400,
        "本番の .env に次の項目がありません: DB_PASSWORD, API_KEY",
    )
    assert_error(inside.post("/internal/production/rollback", headers=headers), 400, "戻せる前の版がありません")
    assert_error(
        inside.post("/internal/production/restart", headers=headers, json={"service": "web"}), 400, "そのサービスはありません"
    )
    assert_error(
        inside.put("/internal/production/dotenv/bad-name", headers=headers, json={"value": "1"}),
        400,
        "項目の名前は半角の英大文字、数字、下線にしてください",
    )
    assert_error(
        inside.put("/internal/production/dotenv/A", headers=headers, json={"value": "a\nb"}), 400, "値に改行は使えません"
    )
    assert_error(
        inside.put("/internal/production/dotenv/A", headers=headers, json={"value": "v" * 4001}), 400, "値は 4000 文字までです"
    )
    assert_error(inside.delete("/internal/production/dotenv/NOPE", headers=headers), 400, "その項目はありません")
    assert_error(
        inside.put("/internal/production/limits", headers=headers, json={"memory": 9}), 400, "上限は最大でメモリ 4GB、CPU 2 個です"
    )
    assert_error(
        inside.put("/internal/production/startup-wait", headers=headers, json={"minutes": 31}),
        400,
        "1 から 30 までの分で指定してください",
    )
    platform.services.productions._update(platform.services.productions.production_id_of(environment_id), busy_operation="restart")
    assert_error(inside.post("/internal/production/stop", headers=headers), 409, BUSY)


def test_リリースから前の版に戻すまで(platform, inside, prod_env):
    environment_id, headers = prod_env
    create_prod(inside, headers)
    inside.post("/internal/apps", headers=headers, params={"prod": "1"}, json={"name": "web-app", "port": 3000})
    inside.put("/internal/production/dotenv/DB_PASSWORD", headers=headers, json={"value": "secret-value-1234", "is_secret": True})
    platform.docker.git_answers["env_example"] = "DB_PASSWORD=\n"
    platform.docker.git_answers["status"] = "?? new.txt\n"
    released = inside.post("/internal/production/release", headers=headers, json={"commit": ""}).json()
    assert released["uncommitted"] is True
    platform.docker.git_answers["status"] = ""
    second = inside.post("/internal/production/release", headers=headers, json={"commit": "main"}).json()
    assert second["uncommitted"] is False
    detail = inside.get("/internal/production", headers=headers).json()
    assert (detail["state"], detail["last_result"], detail["monitoring_state"]) == ("running", "リリースしました", "up")
    assert detail["previous"] is not None
    assert detail["dotenv"] == [{"name": "DB_PASSWORD", "value": "****1234", "is_secret": True}]
    assert inside.get("/internal/production/dotenv", headers=headers).json() == detail["dotenv"]
    assert inside.post("/internal/production/rollback", headers=headers).status_code == 200
    detail = inside.get("/internal/production", headers=headers).json()
    assert (detail["last_result"], detail["previous"]) == ("前の版に戻しました", None)
    assert inside.get("/internal/production/relay-records", headers=headers).json() == []
    assert inside.put("/internal/production/startup-wait", headers=headers, json={"minutes": 5}).json()["id"]
    assert inside.delete("/internal/production", headers=headers).json() == {"accepted": True}
    assert_error(inside.get("/internal/production", headers=headers), 404, NO_PRODUCTION)


def test_prodの公開アプリと開ける人とNASのマウント(platform, inside, prod_env):
    environment_id, headers = prod_env
    platform.api_user("jiro")
    create_prod(inside, headers)
    prod = {"prod": "1"}
    app = inside.post("/internal/apps", headers=headers, params=prod, json={"name": "web-app", "port": 3000}).json()
    assert app["production_id"] is not None
    assert inside.get("/internal/apps", headers=headers).json() == []
    assert [a["name"] for a in inside.get("/internal/apps", headers=headers, params=prod).json()] == ["web-app"]
    viewers = inside.post("/internal/apps/web-app/viewers", headers=headers, params=prod, json={"username": "jiro"}).json()
    assert [v["username"] for v in viewers["viewers"]] == ["taro", "jiro"]
    assert inside.put("/internal/apps/web-app/visibility", headers=headers, params=prod, json={"visibility": "all"}).json()["visibility"] == "all"
    assert_error(inside.delete("/internal/apps/web-app/viewers/jiro", headers=headers), 400, "その公開アプリはありません")
    assert inside.delete("/internal/apps/web-app/viewers/jiro", headers=headers, params=prod).status_code == 200
    accepted = inside.post(URL, headers=headers, params=prod, json={"nas_path": "team", "target_path": "/mnt/nas/team"}).json()
    assert accepted == {"accepted": True, "is_caller": False}
    assert inside.get(URL, headers=headers, params=prod).json() == [{"nas_path": "team", "target_path": "/mnt/nas/team", "read_only": False}]
    assert inside.get(URL, headers=headers).json() == []
    production_id = platform.services.productions.production_id_of(environment_id)
    spec = platform.docker.specs[platform.settings.production_container(production_id)]
    assert any(mount["Target"] == "/mnt/nas/team" for mount in spec.mounts)
    assert_error(inside.post(URL, headers=headers, params=prod, json={"nas_path": "../x", "target_path": "/mnt/nas/x"}), 400, OUTSIDE)
    assert inside.request("DELETE", URL, headers=headers, params={**prod, "target_path": "/mnt/nas/team"}).status_code == 200
    assert inside.delete("/internal/apps/web-app", headers=headers, params=prod).status_code == 200


def test_利用者の一覧に本番環境を持つかがある(platform, inside, prod_env):
    _environment_id, headers = prod_env
    admin = platform.admin()
    admin_env = admin.post("/api/environments", json={"name": "admin-env"})
    if admin_env.status_code != 200:
        admin.put("/api/connection-settings", json={"ai_mode": "subscription"})
        admin_env = admin.post("/api/environments", json={"name": "admin-env"})
    admin_headers = {"X-Applab-Env-Token": platform.row(admin_env.json()["id"])["internal_token"]}
    create_prod(inside, headers)
    users = {user["username"]: user["has_production"] for user in inside.get("/internal/users", headers=admin_headers).json()}
    assert users["taro"] is True
    assert users[ADMIN_USERNAME] is False


# ---- 持ち主の変更（環境の中のコマンド専用の API） ----


@pytest.fixture
def admin_headers(platform):
    admin = platform.admin()
    admin.put("/api/connection-settings", json={"ai_mode": "subscription"})
    environment_id = admin.post("/api/environments", json={"name": "admin-env"}).json()["id"]
    return {"X-Applab-Env-Token": platform.row(environment_id)["internal_token"]}


def transfer(inside, headers, owner="taro", name="dev-env", new_owner="jiro"):
    return inside.post(f"/internal/users/{owner}/environments/{name}/transfer", headers=headers, json={"new_owner": new_owner})


def test_持ち主の変更のエラーの全行(platform, inside, env, admin_headers):
    _environment_id, taro_headers = env
    assert_error(transfer(inside, taro_headers), 403, "この操作は管理者だけができます")
    assert_error(transfer(inside, admin_headers, owner="nobody"), 404, "その利用者は登録されていません")
    assert_error(transfer(inside, admin_headers, name="nothing"), 404, "その環境はありません")
    assert_error(transfer(inside, admin_headers, new_owner="nobody"), 400, "その利用者は登録されていません")
    jiro = platform.api_user("jiro")
    assert_error(transfer(inside, admin_headers), 400, "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません")
    jiro.put("/api/connection-settings", json={**GIT_SETTINGS, "git_user_email": "jiro@example.test"})
    jiro.post("/api/environments", json={"name": "dev-env"})
    assert_error(transfer(inside, admin_headers), 400, "新しい持ち主に同じ名前の環境があります")


def test_持ち主の変更の上限と実行中の断りと成功(platform, inside, env, admin_headers):
    environment_id, _taro_headers = env
    jiro = platform.api_user("jiro")
    jiro.put("/api/connection-settings", json={**GIT_SETTINGS, "git_user_email": "jiro@example.test"})
    for name in ("j-one", "j-two", "j-three"):
        assert jiro.post("/api/environments", json={"name": name}).status_code == 200
    assert_error(transfer(inside, admin_headers), 400, "環境は 3 つまでです。不要な環境を削除してください")
    platform.services.environments.delete_by_admin("jiro", "j-three")
    platform.set_row(environment_id, busy_operation="stop")
    assert_error(transfer(inside, admin_headers), 409, BUSY)
    platform.set_row(environment_id, busy_operation=None)
    result = transfer(inside, admin_headers)
    assert result.status_code == 200, result.text
    assert result.json()["owner"] == "jiro"
    assert platform.wait_for_mail()[-1][0] == "jiro@example.test"
    assert platform.mail.sent[-1][1].endswith("持ち主になりました")


# ---- 環境の作成のリポジトリの URL ----


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("-x", "URL の形が正しくありません"),
        ("https://exa mple.com/r.git", "URL の形が正しくありません"),
        (
            "https://user:token@example.com/r.git",
            "URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください",
        ),
        ("https://example.com/" + "a" * 481, "URL は 500 文字までにしてください"),
    ],
)
def test_コマンドの環境の作成はリポジトリのURLの誤りを画面と同じ文言で断る(platform, taro, inside, env, url, message):
    _environment_id, headers = env
    response = inside.post("/internal/environments", json={"name": "appy", "repository_url": url}, headers=headers)
    assert_error(response, 400, message, "repository_url")
    assert [row["name"] for row in taro.get("/api/environments").json()] == ["dev-env"]


def test_コマンドの環境の作成はリポジトリのURLを受け取ってcloneする(platform, taro, inside, env):
    _environment_id, headers = env
    url = "https://git.test/team/app.git"
    response = inside.post("/internal/environments", json={"name": "appy", "repository_url": url}, headers=headers)
    assert response.status_code == 200, response.text
    clones = [args for _w, args in platform.docker.git_args() if args[:1] == ["clone"]]
    assert clones == [["clone", "--", url, "/workspace/appy"]]
    assert {row["name"]: row["state"] for row in taro.get("/api/environments").json()}["appy"] == "running"


def test_コマンドの環境の作成で名前の誤りはURLの誤りより先(platform, inside, env):
    _environment_id, headers = env
    response = inside.post("/internal/environments", json={"name": "Bad", "repository_url": "-x"}, headers=headers)
    assert_error(response, 400, "名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "name")


def test_本番環境があるあいだはコマンドでもGitの接続先を消せずホストの変更は通す(platform, taro, inside, prod_env):
    _environment_id, headers = prod_env
    create_prod(inside, headers)
    response = inside.put("/internal/connection-settings/git", json={"kind": "none"}, headers=headers)
    assert_error(response, 400, "本番環境があるあいだは、Git の接続先とメールアドレスを消せません")
    payload = {"kind": "gitlab", "host": "gitlab.example.test", "token": "token-0002", "name": "太郎", "email": "taro@example.test"}
    response = inside.put("/internal/connection-settings/git", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    assert taro.get("/api/connection-settings").json()["git_host"] == "gitlab.example.test"
    # トークンだけを消す変更は、本番環境があるあいだも受け付ける
    response = inside.put("/internal/connection-settings/git", json={**payload, "token": "", "clear_token": True}, headers=headers)
    assert response.status_code == 200, response.text
    assert taro.get("/api/connection-settings").json()["git_token_masked"] == ""
