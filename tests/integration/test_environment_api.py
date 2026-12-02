"""環境 API の結合テスト。連絡の一覧、セットの一覧、環境の一覧・作成・詳細・停止・再開、削除の前の確認、削除。"""

import os

import pytest
from conftest import BUSY, COMMIT_A, COMMIT_B, NOT_OWNER, SET_NAME, DockerError, GitError, assert_error


@pytest.fixture
def taro(platform):
    return platform.api_user("taro")


@pytest.fixture
def jiro(platform):
    return platform.api_user("jiro")


def create(client, name="dev-env", set_name=None):
    payload = {"name": name}
    if set_name is not None:
        payload["set_names"] = [set_name] if isinstance(set_name, str) else set_name
    return client.post("/api/environments", json=payload)


def created_id(client, name="dev-env", set_name=None):
    response = create(client, name, set_name)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def delete(client, environment_id, name):
    return client.request("DELETE", f"/api/environments/{environment_id}", json={"name": name})


# ---- 連絡とセットの一覧 ----


def test_連絡の一覧は設定の連絡を返す(platform, taro):
    response = taro.get("/api/announcements")
    assert response.status_code == 200
    assert response.json() == {"announcements": ["12/5 はメンテナンスのため停止します"]}


def test_セットの一覧は名前と説明とグループと作れる残りの数を返す(platform, taro):
    body = taro.get("/api/skill-sets").json()
    assert body["skill_sets"] == [{"name": SET_NAME, "description": "基本のセット", "group": ""}]
    assert body["remaining"] == 3
    created_id(taro, "env-1")
    assert taro.get("/api/skill-sets").json()["remaining"] == 2
    assert "token" not in repr(body).lower()
    assert "git.test" not in repr(body)


def test_作れる残りの数は利用者ごと(platform, taro, jiro):
    created_id(taro, "env-1")
    assert jiro.get("/api/skill-sets").json()["remaining"] == 3


# ---- 作成 ----


def test_作成を受け付けると作成中の環境を返し用意は裏で進む(platform, taro):
    platform.spawner.deferred = True
    response = create(taro)
    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["state"], body["set_names"]) == ("dev-env", "creating", [])
    assert platform.docker.containers == {}
    assert taro.get(f"/api/environments/{body['id']}").json()["state"] == "creating"
    platform.spawner.run_all()
    assert taro.get(f"/api/environments/{body['id']}").json()["state"] == "running"
    assert platform.docker.containers[platform.container(body["id"])] == "running"


def test_セットを選んで作成するとセットを配置して稼働中になる(platform, taro):
    environment_id = created_id(taro, "with-set", SET_NAME)
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert (detail["state"], detail["set_names"], detail["warnings"]) == ("running", [SET_NAME], [])
    home = os.path.join(platform.settings.env_state_dir, str(environment_id), "home")
    assert os.path.isfile(os.path.join(home, ".agents", "skills", "demo", "SKILL.md"))
    assert os.readlink(os.path.join(home, ".claude", "skills", "demo")) == "/home/node/.agents/skills/demo"
    assert os.listdir(os.path.join(platform.settings.workspaces_dir, str(environment_id), "app")) == []


def written_language(platform):
    """最後に claudecodeui の利用者の設定へ書き込んだ言語。"""
    return [call[2] for call in platform.ui.calls if call[0] == "update_user_preferences"][-1]["userLanguage"]


@pytest.mark.parametrize(
    ("header", "language"),
    [("ja-JP", "ja"), ("ja-JP,ja;q=0.9,en-US;q=0.8", "ja"), ("en-US,en;q=0.9", "en"), ("th", "en"), ("zh-TW", "zh-TW")],
)
def test_作成ではブラウザが希望する言語から環境の画面の言語を決める(platform, taro, header, language):
    response = taro.post("/api/environments", json={"name": "lang-env"}, headers={"Accept-Language": header})
    assert response.status_code == 200, response.text
    assert written_language(platform) == language


def test_ブラウザが希望する言語が無ければ英語にする(platform, taro):
    response = taro.post("/api/environments", json={"name": "lang-env"})
    assert response.status_code == 200, response.text
    assert written_language(platform) == "en"
    response = taro.post("/api/environments", json={"name": "lang-env2"}, headers={"Accept-Language": ""})
    assert response.status_code == 200, response.text
    assert written_language(platform) == "en"


@pytest.mark.parametrize("payload", [{}, {"set_names": None}, {"set_names": []}, {"set_names": ["", "  "]}])
def test_セットの指定は無くても空でもよい(platform, taro, payload):
    response = taro.post("/api/environments", json={"name": "dev-env", **payload})
    assert response.status_code == 200, response.text
    assert response.json()["set_names"] == []
    assert platform.git.clone_calls == []


@pytest.mark.parametrize(
    "name", ["ab", "a" * 31, "Dev-env", "dev_env", "dev env", "開発環境", "", None, "dev.env", "dev/env", 123]
)
def test_名前の形式の違反は400と理由(platform, taro, name):
    response = taro.post("/api/environments", json={"name": name})
    assert response.status_code == 400
    body = response.json()
    assert set(body) == {"code", "message", "field"}
    assert body["field"] == "name"
    assert body["message"]
    assert taro.get("/api/environments").json() == []
    assert "create_container" not in platform.docker.names()


@pytest.mark.parametrize("name", ["abc", "a" * 30, "dev-env-01", "000"])
def test_名前の形式の境界は通る(platform, taro, name):
    assert create(taro, name).status_code == 200


def test_名前の無い作成は400(platform, taro):
    assert taro.post("/api/environments", json={}).status_code == 400
    assert taro.post("/api/environments").status_code == 400


def test_設定ファイルに無いセットの名前は400(platform, taro):
    response = create(taro, "dev-env", [SET_NAME, "no-such-set", "other"])
    assert_error(response, 400, "そのセットはありません: no-such-set", "set_names")
    assert taro.get("/api/environments").json() == []


@pytest.mark.parametrize("value", ["base-set", {"name": "base-set"}, 1, [SET_NAME, 1], [None]])
def test_セットの指定が配列でないか文字列でない要素があれば400(platform, taro, value):
    response = taro.post("/api/environments", json={"name": "dev-env", "set_names": value})
    assert_error(response, 400, "セットの指定が正しくありません", "set_names")
    assert taro.get("/api/environments").json() == []


@pytest.fixture
def grouped(make_platform):
    platform = make_platform(
        skill_sets=[
            {"name": "isdd", "url": "http://git.test/isdd.git", "group": "AI開発フロー"},
            {"name": "ai-dlc", "url": "http://git.test/ai-dlc.git", "group": "AI開発フロー"},
            {"name": "x1", "url": "http://git.test/x1.git", "group": "X"},
            {"name": "x2", "url": "http://git.test/x2.git", "group": "X"},
            {"name": "free", "url": "http://git.test/free.git", "description": "自由"},
        ]
    )
    return platform


def test_同じグループのセットを選ぶと400と1行の文言(grouped):
    client = grouped.api_user("taro")
    response = create(client, "dev-env", ["ai-dlc", "isdd"])
    assert_error(response, 400, "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）", "set_names")
    assert client.get("/api/environments").json() == []


def test_反したグループが2つなら2行の文言(grouped):
    client = grouped.api_user("taro")
    response = create(client, "dev-env", ["x2", "x1", "ai-dlc", "isdd", "free"])
    assert_error(
        response,
        400,
        "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）\nx1 と x2 は同時に選べません（グループ: X）",
        "set_names",
    )


def test_セットの一覧はグループを設定ファイルの順で返す(grouped):
    client = grouped.api_user("taro")
    body = client.get("/api/skill-sets").json()
    assert [(item["name"], item["description"], item["group"]) for item in body["skill_sets"]] == [
        ("isdd", "", "AI開発フロー"),
        ("ai-dlc", "", "AI開発フロー"),
        ("x1", "", "X"),
        ("x2", "", "X"),
        ("free", "自由", ""),
    ]


def test_作成の誤りは名前とURLとセットの指定の順に確かめる(grouped):
    client = grouped.api_user("taro")
    response = client.post("/api/environments", json={"name": "x", "set_names": ["nope"], "repository_url": "-x"})
    assert response.json()["field"] == "name"
    response = client.post("/api/environments", json={"name": "dev-env", "set_names": ["nope"], "repository_url": "-x"})
    assert response.json()["field"] == "repository_url"
    response = client.post("/api/environments", json={"name": "dev-env", "set_names": ["nope"]})
    assert response.json()["field"] == "set_names"


def test_作成した環境のセットの名前は重なりを除いて表示の順(grouped):
    client = grouped.api_user("taro")
    response = create(client, "dev-env", ["free", "isdd", "free"])
    assert response.status_code == 200, response.text
    assert response.json()["set_names"] == ["isdd", "free"]


def test_同じ持ち主の中の名前の重複は400(platform, taro):
    created_id(taro)
    assert_error(create(taro), 400, "その名前の環境があります", "name")
    assert len(taro.get("/api/environments").json()) == 1


def test_持ち主が違えば同じ名前で作れる(platform, taro, jiro):
    created_id(taro)
    assert create(jiro).status_code == 200


def test_数の上限を超える作成は400(platform, taro):
    for index in range(3):
        created_id(taro, f"env-{index}")
    assert_error(create(taro, "env-3"), 400, "環境は 3 つまでです。不要な環境を削除してください")
    assert len(taro.get("/api/environments").json()) == 3


def test_数の上限の文言の数は設定の値(make_platform):
    platform = make_platform(max_environments_per_user=1)
    taro = platform.api_user("taro")
    created_id(taro, "env-0")
    assert_error(create(taro, "env-1"), 400, "環境は 1 つまでです。不要な環境を削除してください")


def test_数の上限は利用者ごとに数え_削除すればまた作れる(platform, taro, jiro):
    ids = [created_id(taro, f"env-{index}") for index in range(3)]
    assert create(jiro, "env-0").status_code == 200
    assert create(taro, "env-3").status_code == 400
    assert delete(taro, ids[0], "env-0").status_code == 200
    assert create(taro, "env-3").status_code == 200


def test_エラーや停止中の環境も数に入る(platform, taro):
    first = created_id(taro, "env-0")
    created_id(taro, "env-1")
    assert taro.post(f"/api/environments/{first}/stop").status_code == 200
    platform.docker.failures["start_container"] = DockerError("起動できません")
    assert create(taro, "env-2").json()["state"] == "creating"
    del platform.docker.failures["start_container"]
    assert sorted(e["state"] for e in taro.get("/api/environments").json()) == ["error", "running", "stopped"]
    assert create(taro, "env-3").status_code == 400


def test_AIの接続方式が未選択なら400(platform):
    taro = platform.api_user("taro", ai=False)
    assert_error(create(taro), 400, "個人設定で AI の接続方式を選んでください")
    assert taro.get("/api/environments").json() == []
    assert taro.put("/api/connection-settings", json={"ai_mode": "subscription"}).status_code == 200
    assert create(taro).status_code == 200


def test_画面用のポートの空きが無ければ400(make_platform):
    platform = make_platform(env_port_start=21000, env_port_end=21001)
    taro = platform.api_user("taro")
    jiro = platform.api_user("jiro")
    created_id(taro, "env-0")
    created_id(jiro, "env-0")
    assert_error(create(taro, "env-1"), 400, "環境の画面用のポートに空きがありません")
    assert len(taro.get("/api/environments").json()) == 1
    assert delete(jiro, jiro.get("/api/environments").json()[0]["id"], "env-0").status_code == 200
    assert create(taro, "env-1").status_code == 200


def test_環境の画面のURLは基盤のホスト名と環境ごとのポート(platform, taro, jiro):
    first = create(taro, "env-0").json()
    second = create(jiro, "env-0").json()
    assert first["screen_url"].rstrip("/") == "http://applab.test:21000"
    assert second["screen_url"].rstrip("/") == "http://applab.test:21001"


# ---- 一覧と詳細 ----


def test_一覧は自分の環境だけを返す(platform, taro, jiro):
    created_id(taro, "env-a")
    created_id(taro, "env-b")
    created_id(jiro, "env-c")
    assert [e["name"] for e in taro.get("/api/environments").json()] == ["env-a", "env-b"]
    assert [e["name"] for e in jiro.get("/api/environments").json()] == ["env-c"]
    assert platform.admin().get("/api/environments").json() == []


def test_一覧は名前とセットと新しい版と状態とエラーの理由と公開アプリの数と画面のURLを返す(platform, taro):
    plain = created_id(taro, "plain-env")
    with_set = created_id(taro, "set-env", SET_NAME)
    taro.post(f"/api/environments/{plain}/apps", json={"name": "app-1", "port": 3000})
    taro.post(f"/api/environments/{plain}/apps", json={"name": "app-2", "port": 3001})
    first, second = taro.get("/api/environments").json()
    assert (first["id"], first["name"], first["set_names"], first["state"]) == (plain, "plain-env", [], "running")
    assert (first["has_set_update"], first["error_message"], first["app_count"]) == (False, None, 2)
    assert first["screen_url"].rstrip("/") == "http://applab.test:21000"
    assert (second["id"], second["name"], second["set_names"], second["app_count"]) == (with_set, "set-env", [SET_NAME], 0)
    assert second["has_set_update"] is False


def test_一覧にエラーの理由が出る(platform, taro):
    platform.git.clone_error = GitError("取得できません")
    created_id(taro, "set-env", SET_NAME)
    platform.docker.failures["start_container"] = DockerError("起動できません")
    created_id(taro, "plain-env")
    first, second = taro.get("/api/environments").json()
    assert (first["state"], first["error_message"]) == ("error", f"セットを取得できませんでした: {SET_NAME}")
    assert (second["state"], second["error_message"]) == ("error", "環境を起動できませんでした")


def test_セットに新しい版があれば一覧で知らせる(platform, taro):
    created_id(taro, "set-env", SET_NAME)
    created_id(taro, "plain-env")
    platform.git.latest = COMMIT_B
    first, second = taro.get("/api/environments").json()
    assert first["has_set_update"] is True
    assert second["has_set_update"] is False


def test_セットの最新の版を取得できなければ一覧で何も知らせない(platform, taro):
    created_id(taro, "set-env", SET_NAME)
    platform.git.ls_remote_error = GitError("取得できません")
    response = taro.get("/api/environments")
    assert response.status_code == 200
    assert response.json()[0]["has_set_update"] is False


def test_セットが設定ファイルから消えていれば一覧で新しい版を知らせない(platform, taro):
    created_id(taro, "set-env", SET_NAME)
    platform.git.latest = COMMIT_B
    platform.settings.skill_sets.clear()
    assert taro.get("/api/environments").json()[0]["has_set_update"] is False


def test_一覧を続けて取得しても最新の版の確認は10分に1度(platform, taro):
    created_id(taro, "set-a", SET_NAME)
    created_id(taro, "set-b", SET_NAME)
    for _attempt in range(3):
        assert taro.get("/api/environments").status_code == 200
    assert len(platform.git.ls_remote_calls) == 1


def test_詳細は警告と公開アプリと共有とNASのマウントを返す(platform, taro, jiro):
    environment_id = created_id(taro)
    app = taro.post(f"/api/environments/{environment_id}/apps", json={"name": "web-app", "port": 3000}).json()
    taro.post(f"/api/apps/{app['id']}/viewers", json={"username": "jiro"})
    taro.put(f"/api/environments/{environment_id}/share-permissions/jiro", json={"permission": "read"})
    token = platform.row(environment_id)["internal_token"]
    added = platform.client().post(
        "/internal/nas-mounts",
        json={"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True},
        headers={"X-Applab-Env-Token": token},
    )
    assert added.status_code == 200
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert (detail["id"], detail["name"], detail["state"], detail["warnings"]) == (environment_id, "dev-env", "running", [])
    assert [(a["name"], a["internal_port"], a["visibility"]) for a in detail["apps"]] == [("web-app", 3000, "specified")]
    assert detail["apps"][0]["url"].rstrip("/") == "http://applab.test:20000"
    assert [(v["username"], v["is_owner"]) for v in detail["apps"][0]["viewers"]] == [("taro", True), ("jiro", False)]
    assert detail["share"]["name"] == "taro-dev-env"
    assert "applab.test" in detail["share"]["path"] and "taro-dev-env" in detail["share"]["path"]
    assert [(p["username"], p["permission"], p["is_owner"]) for p in detail["share"]["permissions"]] == [
        ("taro", "write", True),
        ("jiro", "read", False),
    ]
    assert detail["nas_mounts"] == [{"nas_path": "team/data", "target_path": "/mnt/nas/data", "read_only": True}]


def test_詳細に秘密の値を出さない(platform, taro):
    environment_id = created_id(taro, "set-env", SET_NAME)
    row = platform.row(environment_id)
    for response in (taro.get(f"/api/environments/{environment_id}"), taro.get("/api/environments")):
        assert row["internal_token"] not in response.text
        assert row["ui_password"] not in response.text


def test_詳細の警告は要件の文言で出る(platform, taro):
    platform.docker.docker_status = "failed"
    environment_id = created_id(taro, "set-env", SET_NAME)
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    assert detail["warnings"] == ["Docker を起動できませんでした"]
    platform.nas.reachable = False
    token = platform.row(environment_id)["internal_token"]
    platform.client().post(
        "/internal/nas-mounts",
        json={"nas_path": "team", "target_path": "/mnt/nas/team"},
        headers={"X-Applab-Env-Token": token},
    )
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    assert detail["warnings"] == ["NAS に接続できませんでした", "Docker を起動できませんでした"]


def test_持ち主でない環境の詳細は403(platform, taro, jiro):
    environment_id = created_id(taro)
    assert_error(jiro.get(f"/api/environments/{environment_id}"), 403, NOT_OWNER)
    assert_error(platform.admin().get(f"/api/environments/{environment_id}"), 403, NOT_OWNER)
    assert "dev-env" not in jiro.get(f"/api/environments/{environment_id}").text


def test_無い環境の詳細は403(platform, taro):
    assert_error(taro.get("/api/environments/999"), 403, NOT_OWNER)


# ---- 停止と再開 ----


def test_停止を受け付けると環境を返し停止中になる(platform, taro):
    environment_id = created_id(taro)
    response = taro.post(f"/api/environments/{environment_id}/stop")
    assert response.status_code == 200
    assert (response.json()["id"], response.json()["state"]) == (environment_id, "stopped")
    assert platform.docker.containers[platform.container(environment_id)] == "exited"
    assert taro.get("/api/environments").json()[0]["state"] == "stopped"


def test_再開を受け付けると作成中を経て稼働中になる(platform, taro):
    environment_id = created_id(taro)
    taro.post(f"/api/environments/{environment_id}/stop")
    platform.spawner.deferred = True
    response = taro.post(f"/api/environments/{environment_id}/resume")
    assert response.status_code == 200
    assert (response.json()["id"], response.json()["state"]) == (environment_id, "creating")
    platform.spawner.run_all()
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "running"
    assert platform.docker.containers[platform.container(environment_id)] == "running"


@pytest.mark.parametrize("action", ["stop", "resume"])
def test_持ち主でなければ停止も再開も403で状態は変わらない(platform, taro, jiro, action):
    environment_id = created_id(taro)
    if action == "resume":
        taro.post(f"/api/environments/{environment_id}/stop")
    before = platform.row(environment_id)
    for client in (jiro, platform.admin()):
        assert_error(client.post(f"/api/environments/{environment_id}/{action}"), 403, NOT_OWNER)
    assert platform.row(environment_id) == before


@pytest.mark.parametrize("action", ["stop", "resume"])
def test_無い環境の停止と再開は403(platform, taro, action):
    assert_error(taro.post(f"/api/environments/999/{action}"), 403, NOT_OWNER)


def test_停止中の環境の停止は409(platform, taro):
    environment_id = created_id(taro)
    assert taro.post(f"/api/environments/{environment_id}/stop").status_code == 200
    assert_error(taro.post(f"/api/environments/{environment_id}/stop"), 409, BUSY)
    assert platform.row(environment_id)["state"] == "stopped"


def test_稼働中の環境の再開は409(platform, taro):
    environment_id = created_id(taro)
    assert_error(taro.post(f"/api/environments/{environment_id}/resume"), 409, BUSY)
    assert platform.row(environment_id)["state"] == "running"


def test_エラーの環境は停止も再開もできない(platform, taro):
    platform.docker.failures["start_container"] = DockerError("起動できません")
    environment_id = created_id(taro)
    del platform.docker.failures["start_container"]
    assert_error(taro.post(f"/api/environments/{environment_id}/stop"), 409, BUSY)
    assert_error(taro.post(f"/api/environments/{environment_id}/resume"), 409, BUSY)
    assert platform.row(environment_id)["state"] == "error"


def test_作成の処理の途中の停止と再開と削除は409(platform, taro):
    platform.spawner.deferred = True
    environment_id = created_id(taro)
    assert_error(taro.post(f"/api/environments/{environment_id}/stop"), 409, BUSY)
    assert_error(taro.post(f"/api/environments/{environment_id}/resume"), 409, BUSY)
    assert_error(delete(taro, environment_id, "dev-env"), 409, BUSY)
    platform.spawner.run_all()
    assert platform.row(environment_id)["state"] == "running"
    assert taro.post(f"/api/environments/{environment_id}/stop").status_code == 200


@pytest.mark.parametrize("first", ["stop", "delete"])
def test_ほかの操作を実行中の環境への操作は409(platform, taro, first):
    environment_id = created_id(taro)
    platform.spawner.deferred = True
    if first == "stop":
        assert taro.post(f"/api/environments/{environment_id}/stop").status_code == 200
    else:
        assert delete(taro, environment_id, "dev-env").status_code == 200
    assert_error(taro.post(f"/api/environments/{environment_id}/stop"), 409, BUSY)
    assert_error(taro.post(f"/api/environments/{environment_id}/resume"), 409, BUSY)
    assert_error(delete(taro, environment_id, "dev-env"), 409, BUSY)
    assert taro.get(f"/api/environments/{environment_id}").json()["busy"] is True
    platform.spawner.run_all()
    expected = "stopped" if first == "stop" else None
    row = platform.row(environment_id)
    assert (row["state"] if row else None) == expected


def test_再開の処理の途中の操作は409(platform, taro):
    environment_id = created_id(taro)
    taro.post(f"/api/environments/{environment_id}/stop")
    platform.spawner.deferred = True
    assert taro.post(f"/api/environments/{environment_id}/resume").status_code == 200
    assert_error(taro.post(f"/api/environments/{environment_id}/resume"), 409, BUSY)
    assert_error(taro.post(f"/api/environments/{environment_id}/stop"), 409, BUSY)
    assert_error(delete(taro, environment_id, "dev-env"), 409, BUSY)


# ---- 削除の前の確認 ----


@pytest.mark.parametrize("answer", ["unsaved", "clean"])
def test_稼働中の環境は未保管の変更があるかを返す(platform, taro, answer):
    environment_id = created_id(taro)
    platform.docker.unsaved_output = answer
    response = taro.get(f"/api/environments/{environment_id}/unsaved-changes")
    assert response.status_code == 200
    assert response.json() == {"status": answer}


def test_稼働中でない環境は調べられないと返す(platform, taro):
    environment_id = created_id(taro)
    platform.docker.unsaved_output = "unsaved"
    taro.post(f"/api/environments/{environment_id}/stop")
    assert taro.get(f"/api/environments/{environment_id}/unsaved-changes").json() == {"status": "unknown"}


def test_確認用のスクリプトを実行できなければ調べられないと返す(platform, taro):
    environment_id = created_id(taro)
    platform.docker.failures["exec_in_container"] = DockerError("実行できません")
    assert taro.get(f"/api/environments/{environment_id}/unsaved-changes").json() == {"status": "unknown"}


def test_持ち主でなければ削除の前の確認は403(platform, taro, jiro):
    environment_id = created_id(taro)
    executed = len(platform.docker.execs)
    assert_error(jiro.get(f"/api/environments/{environment_id}/unsaved-changes"), 403, NOT_OWNER)
    assert_error(platform.admin().get(f"/api/environments/{environment_id}/unsaved-changes"), 403, NOT_OWNER)
    assert_error(taro.get("/api/environments/999/unsaved-changes"), 403, NOT_OWNER)
    assert len(platform.docker.execs) == executed


# ---- 削除 ----


def test_名前を入力して削除すると環境と資源が無くなる(platform, taro):
    environment_id = created_id(taro)
    workspace = os.path.join(platform.settings.workspaces_dir, str(environment_id))
    assert os.path.isdir(workspace)
    response = delete(taro, environment_id, "dev-env")
    assert response.status_code == 200
    assert taro.get("/api/environments").json() == []
    assert_error(taro.get(f"/api/environments/{environment_id}"), 403, NOT_OWNER)
    assert platform.container(environment_id) not in platform.docker.containers
    assert platform.network(environment_id) not in platform.docker.networks
    assert "taro-dev-env" not in platform.docker.shares
    assert not os.path.exists(workspace)
    assert taro.get("/api/skill-sets").json()["remaining"] == 3


@pytest.mark.parametrize("state", ["stopped", "error"])
def test_停止中とエラーの環境も削除できる(platform, taro, state):
    if state == "error":
        platform.docker.failures["start_container"] = DockerError("起動できません")
    environment_id = created_id(taro)
    platform.docker.failures.clear()
    if state == "stopped":
        taro.post(f"/api/environments/{environment_id}/stop")
    assert platform.row(environment_id)["state"] == state
    assert delete(taro, environment_id, "dev-env").status_code == 200
    assert platform.row(environment_id) is None


@pytest.mark.parametrize("name", ["dev-en", "dev-env2", "DEV-ENV", "", None, " dev-env"])
def test_確認の名前が一致しなければ400で削除しない(platform, taro, name):
    environment_id = created_id(taro)
    assert_error(delete(taro, environment_id, name), 400, "環境の名前が違います")
    assert platform.row(environment_id)["state"] == "running"
    assert platform.docker.containers[platform.container(environment_id)] == "running"


def test_確認の名前を送らなければ400で削除しない(platform, taro):
    environment_id = created_id(taro)
    assert_error(taro.delete(f"/api/environments/{environment_id}"), 400, "環境の名前が違います")
    assert platform.row(environment_id)["state"] == "running"


def test_ほかの環境の名前では削除できない(platform, taro):
    first = created_id(taro, "env-a")
    created_id(taro, "env-b")
    assert_error(delete(taro, first, "env-b"), 400, "環境の名前が違います")
    assert len(taro.get("/api/environments").json()) == 2


def test_持ち主でなければ削除は403(platform, taro, jiro):
    environment_id = created_id(taro)
    assert_error(delete(jiro, environment_id, "dev-env"), 403, NOT_OWNER)
    assert_error(delete(platform.admin(), environment_id, "dev-env"), 403, NOT_OWNER)
    assert_error(delete(taro, 999, "dev-env"), 403, NOT_OWNER)
    assert platform.row(environment_id)["state"] == "running"
    assert platform.docker.containers[platform.container(environment_id)] == "running"


def test_削除の途中で失敗すると一覧に理由が出て_もう一度削除できる(platform, taro):
    environment_id = created_id(taro)
    platform.docker.failures["remove_container"] = DockerError("消せません")
    assert delete(taro, environment_id, "dev-env").status_code == 200
    listed = taro.get("/api/environments").json()[0]
    assert (listed["state"], listed["error_message"], listed["busy"]) == ("error", "環境を削除できませんでした", False)
    del platform.docker.failures["remove_container"]
    assert delete(taro, environment_id, "dev-env").status_code == 200
    assert taro.get("/api/environments").json() == []


def test_削除するとその環境の公開アプリのURLも無くなる(platform, taro):
    environment_id = created_id(taro)
    app = taro.post(f"/api/environments/{environment_id}/apps", json={"name": "web-app", "port": 3000}).json()
    assert delete(taro, environment_id, "dev-env").status_code == 200
    gate = taro.get("/gate/app", headers={"X-Applab-Port": str(app["public_port"])})
    assert gate.status_code == 404
    second = created_id(taro, "second-env")
    again = taro.post(f"/api/environments/{second}/apps", json={"name": "web-app", "port": 3000}).json()
    assert again["public_port"] == app["public_port"]


# ---- リポジトリの URL ----


URL_ERRORS = [
    ("-x", "URL の形が正しくありません"),
    ("https://exa mple.com/r.git", "URL の形が正しくありません"),
    (
        "https://user:token@example.com/r.git",
        "URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください",
    ),
    ("https://example.com/" + "a" * 481, "URL は 500 文字までにしてください"),
]


@pytest.mark.parametrize(("url", "message"), URL_ERRORS)
def test_リポジトリのURLの誤りは入力欄repository_urlの400で環境を作らない(platform, taro, url, message):
    response = taro.post("/api/environments", json={"name": "appx", "repository_url": url})
    assert_error(response, 400, message, "repository_url")
    assert taro.get("/api/environments").json() == []


def test_名前の形式の誤りはURLの誤りより先(platform, taro):
    response = taro.post("/api/environments", json={"name": "X", "repository_url": "-x"})
    assert_error(response, 400, "名前は半角の英小文字、数字、ハイフンで 3〜30 文字にしてください", "name")


def test_URLの誤りは重複より先(platform, taro):
    created_id(taro)
    response = taro.post("/api/environments", json={"name": "dev-env", "repository_url": "-x"})
    assert_error(response, 400, "URL の形が正しくありません", "repository_url")


def test_リポジトリのURLを付けて作るとcloneして稼働中になる(platform, taro):
    response = taro.post(
        "/api/environments", json={"name": "appx", "repository_url": "https://git.test/team/app.git"}
    )
    assert response.status_code == 200, response.text
    environment_id = response.json()["id"]
    clones = [args for workdir, args in platform.docker.git_args() if args[:1] == ["clone"]]
    assert clones == [["clone", "--", "https://git.test/team/app.git", "/workspace/appx"]]
    assert taro.get(f"/api/environments/{environment_id}").json()["state"] == "running"


def test_空のリポジトリのURLではcloneしない(platform, taro):
    response = taro.post("/api/environments", json={"name": "appz", "repository_url": ""})
    assert response.status_code == 200, response.text
    assert [args for _w, args in platform.docker.git_args() if args[:1] == ["clone"]] == []


def test_cloneに失敗したら一覧と詳細にエラーの理由を出す(platform, taro):
    from conftest import ExecResult

    platform.docker.exec_hook = (
        lambda _c, command: ExecResult(128, "fatal: Authentication failed for 'x'\n") if "clone" in command else None
    )
    environment_id = taro.post(
        "/api/environments", json={"name": "appx", "repository_url": "https://git.test/private.git"}
    ).json()["id"]
    expected = (
        "リポジトリを clone できませんでした: 認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください"
    )
    listed = taro.get("/api/environments").json()[0]
    assert (listed["state"], listed["error_message"]) == ("error", expected)
    assert taro.get(f"/api/environments/{environment_id}").json()["error_message"] == expected
    assert delete(taro, environment_id, "appx").status_code == 200


def test_詳細の警告にプロジェクトの登録を最後に足す(platform, taro):
    from conftest import ClaudecodeuiError

    platform.ui.errors["create_project"] = ClaudecodeuiError("claudecodeui がエラーを返しました（409）")
    platform.docker.docker_status = "failed"
    environment_id = created_id(taro, "appx")
    detail = taro.get(f"/api/environments/{environment_id}").json()
    assert detail["state"] == "running"
    assert detail["warnings"] == [
        "Docker を起動できませんでした",
        "claudecodeui にプロジェクトを登録できませんでした。環境の画面で /workspace/appx を開いてください",
    ]


def test_削除の前の確認は作業フォルダとworktreeのフォルダを調べる(platform, taro):
    environment_id = created_id(taro, "appx")
    platform.docker.unsaved_output = "unsaved"
    response = taro.get(f"/api/environments/{environment_id}/unsaved-changes")
    assert response.status_code == 200, response.text
    assert platform.docker.execs[-1].command == [
        "applab-check-unsaved", "/workspace/appx", "/workspace/appx-worktrees",
    ]
