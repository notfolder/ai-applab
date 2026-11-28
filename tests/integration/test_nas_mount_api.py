"""NAS のマウントの依頼 API（環境の中のコマンド専用）の結合テスト。一覧、追加、解除。"""

import io

import nas_mount
import pytest
from conftest import BUSY, DockerError, assert_error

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


# ---- 合言葉 ----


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


# ---- 一覧と追加 ----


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


# ---- 解除 ----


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


# ---- 操作の重なりと状態 ----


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


# ---- 環境の中のコマンドから API まで ----


@pytest.fixture
def command(platform, inside, env, monkeypatch):
    """``nas-mount`` コマンドを、通信の部分だけ結合テスト用のクライアントに差し替えて実行する関数。"""
    _environment_id, headers = env

    def call_platform(method, payload=None, query=None):
        response = inside.request(method, URL, json=payload, params=query, headers=headers)
        if response.status_code >= 400:
            raise RuntimeError(response.json().get("message") or "基盤に接続できません")
        return response.json()

    monkeypatch.setattr(nas_mount, "call_platform", call_platform)

    def run(*argv):
        out, err = io.StringIO(), io.StringIO()
        code = nas_mount.main(list(argv), out=out, err=err)
        return code, out.getvalue().splitlines(), err.getvalue().splitlines()

    return run


def test_コマンドで追加して一覧に出し解除できる(platform, env, command):
    environment_id, _headers = env
    assert command("list") == (0, ["マウントはありません"], [])
    assert command("add", "team/data", "/mnt/nas/data", "--read-only") == (
        0,
        ["環境を作り直します。会話が中断します", "依頼を受け付けました"],
        [],
    )
    assert command("add", "team/out", "/mnt/nas/out")[0] == 0
    assert command("list") == (
        0,
        ["team/data\t/mnt/nas/data\t読み取りだけ", "team/out\t/mnt/nas/out\t読み書き"],
        [],
    )
    assert nas_targets(platform, environment_id)["/mnt/nas/data"]["ReadOnly"] is True
    assert command("remove", "/mnt/nas/data") == (
        0,
        ["環境を作り直します。会話が中断します", "依頼を受け付けました"],
        [],
    )
    assert command("list") == (0, ["team/out\t/mnt/nas/out\t読み書き"], [])


def test_コマンドはAPIのエラーの文言を標準エラー出力に出して終了コード1(platform, command):
    assert command("add", "../secret", "/mnt/nas/secret") == (1, ["環境を作り直します。会話が中断します"], [OUTSIDE])
    assert command("add", "team", "/etc/passwd")[1:] == (["環境を作り直します。会話が中断します"], [BAD_TARGET])
    assert command("remove", "/mnt/nas/none")[2] == ["そのマウントはありません"]
    assert command("add", "team", "/mnt/nas/team")[0] == 0
    assert command("add", "other", "/mnt/nas/team")[2] == ["そのマウント先は使われています"]
    assert command("list")[1] == ["team\t/mnt/nas/team\t読み書き"]
