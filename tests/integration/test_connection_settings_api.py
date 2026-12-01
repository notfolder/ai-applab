"""接続設定 API の結合テスト。本人の接続設定の取得と保存。"""

import pytest

from applab.database import session_scope
from applab.models import ConnectionSettings

URL = "/api/connection-settings"
AI_KEY = "sk-ai-key-secret-1234"
GIT_TOKEN = "glpat-token-secret-5678"
ENDPOINT = {"ai_mode": "endpoint", "ai_base_url": "https://ai.test/v1", "ai_key": AI_KEY, "ai_model": "model-x"}
GIT = {
    "git_kind": "gitlab",
    "git_host": "gitlab.test",
    "git_token": GIT_TOKEN,
    "git_user_name": "Taro Yamada",
    "git_user_email": "taro@applab.test",
}
FULL = {**ENDPOINT, **GIT}


@pytest.fixture
def taro(platform):
    return platform.api_user("taro", ai=False)


def stored(platform, client):
    """DB に保存してある本人の接続設定を返す。"""
    user_id = client.get("/api/auth/me").json()["id"]
    with session_scope(platform.services.sessions) as db:
        row = db.get(ConnectionSettings, user_id)
        if row is None:
            return None
        return {column.name: getattr(row, column.name) for column in ConnectionSettings.__table__.columns}


def assert_masked(value, secret):
    """末尾 4 文字だけが見え、それより前の文字が出ていないことを確かめる。"""
    assert value.endswith(secret[-4:])
    assert secret not in value
    assert secret[:-4] not in value
    assert secret[-5:] not in value


# ---- 取得と保存 ----


def test_保存する前は何も選ばれていない(platform, taro):
    response = taro.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert body["ai_mode"] == ""
    assert body["git_kind"] == ""
    assert stored(platform, taro) is None


def test_接続先を指定の方式とGitの設定を保存し登録済みの内容を返す(platform, taro):
    response = taro.put(URL, json=FULL)
    assert response.status_code == 200
    for body in (response.json(), taro.get(URL).json()):
        assert body["ai_mode"] == "endpoint"
        assert body["ai_base_url"] == "https://ai.test/v1"
        assert body["ai_model"] == "model-x"
        assert body["git_kind"] == "gitlab"
        assert body["git_host"] == "gitlab.test"
        assert body["git_user_name"] == "Taro Yamada"
        assert body["git_user_email"] == "taro@applab.test"
    row = stored(platform, taro)
    assert (row["ai_key"], row["git_token"]) == (AI_KEY, GIT_TOKEN)


def test_応答ではキーとトークンは末尾4文字だけ(platform, taro):
    saved = taro.put(URL, json=FULL)
    fetched = taro.get(URL)
    for response in (saved, fetched):
        assert AI_KEY not in response.text
        assert GIT_TOKEN not in response.text
        body = response.json()
        assert_masked(body["ai_key_masked"], AI_KEY)
        assert_masked(body["git_token_masked"], GIT_TOKEN)
        assert "ai_key" not in body
        assert "git_token" not in body


@pytest.mark.parametrize("secret", ["a", "abcd"])
def test_キーとトークンが4文字以下なら伏せ字だけ(platform, taro, secret):
    assert taro.put(URL, json={**FULL, "ai_key": secret, "git_token": secret}).status_code == 200
    body = taro.get(URL).json()
    for masked in (body["ai_key_masked"], body["git_token_masked"]):
        assert masked
        assert not set(masked) & set("abcd")


def test_月額契約の方式は接続先とキーが無くても保存できる(platform, taro):
    response = taro.put(URL, json={"ai_mode": "subscription"})
    assert response.status_code == 200
    body = response.json()
    assert (body["ai_mode"], body["ai_base_url"], body["ai_key_masked"], body["git_kind"]) == ("subscription", "", "", "")
    row = stored(platform, taro)
    assert (row["ai_mode"], row["ai_base_url"], row["ai_key"], row["git_kind"]) == ("subscription", None, None, None)


def test_モデルは空でもよい(platform, taro):
    payload = {**ENDPOINT, "ai_model": ""}
    assert taro.put(URL, json=payload).status_code == 200
    assert taro.get(URL).json()["ai_model"] == ""
    assert stored(platform, taro)["ai_model"] is None


def test_Gitの種類は空でもよくgithubも選べる(platform, taro):
    assert taro.put(URL, json={**ENDPOINT, "git_kind": ""}).status_code == 200
    assert stored(platform, taro)["git_kind"] is None
    assert taro.put(URL, json={**FULL, "git_kind": "github"}).status_code == 200
    assert taro.get(URL).json()["git_kind"] == "github"


def test_キーとトークンを空で送ると登録済みの値を変えない(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    changed = {**FULL, "ai_key": "", "git_token": "", "ai_base_url": "https://ai2.test/v1", "git_host": "gitlab2.test"}
    response = taro.put(URL, json=changed)
    assert response.status_code == 200
    row = stored(platform, taro)
    assert (row["ai_key"], row["git_token"]) == (AI_KEY, GIT_TOKEN)
    assert (row["ai_base_url"], row["git_host"]) == ("https://ai2.test/v1", "gitlab2.test")
    assert_masked(response.json()["ai_key_masked"], AI_KEY)


def test_キーとトークンの項目を送らなくても登録済みの値を変えない(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    without = {key: value for key, value in FULL.items() if key not in ("ai_key", "git_token")}
    assert taro.put(URL, json=without).status_code == 200
    row = stored(platform, taro)
    assert (row["ai_key"], row["git_token"]) == (AI_KEY, GIT_TOKEN)


def test_キーとトークンを送れば新しい値に変える(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    assert taro.put(URL, json={**FULL, "ai_key": "sk-new-key-9999", "git_token": "glpat-new-0000"}).status_code == 200
    row = stored(platform, taro)
    assert (row["ai_key"], row["git_token"]) == ("sk-new-key-9999", "glpat-new-0000")
    assert taro.get(URL).json()["ai_key_masked"].endswith("9999")


def test_接続設定は本人のものだけを読み書きする(platform, taro):
    jiro = platform.api_user("jiro", ai=False)
    assert taro.put(URL, json=FULL).status_code == 200
    assert jiro.get(URL).json()["ai_mode"] == ""
    assert jiro.put(URL, json={"ai_mode": "subscription"}).status_code == 200
    assert taro.get(URL).json()["ai_mode"] == "endpoint"
    assert stored(platform, taro)["ai_key"] == AI_KEY
    assert stored(platform, jiro)["ai_key"] is None


def test_管理者も自分の接続設定を保存できる(platform):
    admin = platform.admin()
    assert admin.put(URL, json=FULL).status_code == 200
    assert admin.get(URL).json()["ai_mode"] == "endpoint"


# ---- 形式の違反 ----


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"ai_mode": ""}, "ai_mode"),
        ({"ai_mode": "other"}, "ai_mode"),
        ({"ai_mode": None}, "ai_mode"),
        ({"ai_base_url": ""}, "ai_base_url"),
        ({"ai_base_url": "ai.test/v1"}, "ai_base_url"),
        ({"ai_base_url": "ftp://ai.test/v1"}, "ai_base_url"),
        ({"ai_base_url": None}, "ai_base_url"),
        ({"ai_key": ""}, "ai_key"),
        ({"ai_key": "k" * 501}, "ai_key"),
        ({"ai_model": "m" * 101}, "ai_model"),
        ({"git_kind": "svn"}, "git_kind"),
        ({"git_host": ""}, "git_host"),
        ({"git_token": "t" * 501}, "git_token"),
        ({"git_user_name": ""}, "git_user_name"),
        ({"git_user_name": "n" * 51}, "git_user_name"),
        ({"git_user_email": ""}, "git_user_email"),
        ({"git_user_email": "taro"}, "git_user_email"),
        ({"git_user_email": "taro@"}, "git_user_email"),
        ({"git_user_email": "@applab.test"}, "git_user_email"),
        ({"git_user_email": "taro applab.test"}, "git_user_email"),
    ],
)
def test_形式の違反は400と理由で_何も保存しない(platform, taro, change, field):
    response = taro.put(URL, json={**FULL, **change})
    assert response.status_code == 400
    body = response.json()
    assert set(body) == {"code", "message", "field"}
    assert body["field"] == field
    assert body["message"]
    assert stored(platform, taro) is None
    assert AI_KEY not in response.text
    assert GIT_TOKEN not in response.text


def test_形式の違反のときは登録済みの内容を変えない(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    before = stored(platform, taro)
    assert taro.put(URL, json={**FULL, "ai_base_url": "https://ai2.test", "git_user_email": "bad"}).status_code == 400
    assert stored(platform, taro) == before


@pytest.mark.parametrize(
    "change",
    [
        {"ai_base_url": "http://ai.test"},
        {"ai_key": "k"},
        {"ai_key": "k" * 500},
        {"ai_model": "m" * 100},
        {"git_token": "t" * 500},
        {"git_user_name": "n"},
        {"git_user_name": "n" * 50},
    ],
)
def test_形式の境界は通る(platform, taro, change):
    assert taro.put(URL, json={**FULL, **change}).status_code == 200


def test_項目の無い保存は400(platform, taro):
    assert taro.put(URL, json={}).status_code == 400
    assert taro.put(URL).status_code == 400
    assert stored(platform, taro) is None


# ---- 本番環境があるあいだの Git の接続先とメールアドレス ----


KEEP = "本番環境があるあいだは、Git の接続先とメールアドレスを消せません"


def add_production(platform, client):
    """本人の環境と、その本番環境の行を作る。"""
    from applab.models import ProductionEnvironment

    environment_id = client.post("/api/environments", json={"name": "stock"}).json()["id"]
    with session_scope(platform.services.sessions) as db:
        db.add(ProductionEnvironment(environment_id=environment_id, state="running", memory_gb=2, cpus=1, subnet_index=0))


def test_本番環境があるあいだはGitの種類を空にする保存とメールアドレスを空にする保存を断る(platform, taro):
    from conftest import assert_error

    assert taro.put(URL, json=FULL).status_code == 200
    add_production(platform, taro)
    assert_error(taro.put(URL, json=ENDPOINT), 400, KEEP, "git_user_email")
    assert_error(taro.put(URL, json={**FULL, "git_kind": ""}), 400, KEEP, "git_user_email")
    assert_error(taro.put(URL, json={**FULL, "git_user_email": ""}), 400, "メールアドレスの形式が正しくありません")
    assert stored(platform, taro)["git_kind"] == "gitlab"


def test_本番環境があってもGitのホストの変更は通す(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    add_production(platform, taro)
    response = taro.put(URL, json={**FULL, "git_host": "gitlab.example.test"})
    assert response.status_code == 200, response.text
    assert stored(platform, taro)["git_host"] == "gitlab.example.test"


# ---- GitHub のホスト名、任意のアクセストークン、トークンの削除 ----


CLEAR = "アクセストークンを消すときは、新しいアクセストークンを入れないでください"


def test_GitHubは送られたホスト名を使わずgithub_comを書き_取得もgithub_comを返す(platform, taro):
    response = taro.put(URL, json={**FULL, "git_kind": "github", "git_host": "gitlab.test"})
    assert response.status_code == 200, response.text
    assert response.json()["git_host"] == "github.com"
    assert taro.get(URL).json()["git_host"] == "github.com"
    assert stored(platform, taro)["git_host"] == "github.com"
    assert taro.put(URL, json={**FULL, "git_kind": "github", "git_host": ""}).status_code == 200


def test_GitLabはホスト名が空なら400(platform, taro):
    from conftest import assert_error

    assert_error(taro.put(URL, json={**FULL, "git_host": ""}), 400, "Git のホスト名を入力してください", "git_host")
    assert stored(platform, taro) is None


def test_アクセストークンは無くても保存でき_伏せ字は空(platform, taro):
    response = taro.put(URL, json={**FULL, "git_token": ""})
    assert response.status_code == 200, response.text
    assert response.json()["git_token_masked"] == ""
    assert taro.get(URL).json()["git_token_masked"] == ""
    assert stored(platform, taro)["git_token"] is None


def test_消す指定で登録済みのトークンを消す(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    response = taro.put(URL, json={**FULL, "git_token": "", "clear_git_token": True})
    assert response.status_code == 200, response.text
    assert response.json()["git_token_masked"] == ""
    row = stored(platform, taro)
    assert row["git_token"] is None
    assert (row["git_kind"], row["git_host"], row["git_user_email"]) == ("gitlab", "gitlab.test", "taro@applab.test")


def test_消す指定と新しいトークンを同時に送ったら400で_何も変えない(platform, taro):
    from conftest import assert_error

    assert taro.put(URL, json=FULL).status_code == 200
    before = stored(platform, taro)
    response = taro.put(URL, json={**FULL, "git_host": "other.test", "git_token": "glpat-new-0000", "clear_git_token": True})
    assert_error(response, 400, CLEAR, "git_token")
    assert stored(platform, taro) == before


def test_本番環境があってもトークンだけを消す保存は通す(platform, taro):
    assert taro.put(URL, json=FULL).status_code == 200
    add_production(platform, taro)
    response = taro.put(URL, json={**FULL, "git_token": "", "clear_git_token": True})
    assert response.status_code == 200, response.text
    assert stored(platform, taro)["git_token"] is None
