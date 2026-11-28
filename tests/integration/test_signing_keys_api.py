"""署名を確かめる公開鍵の配布 API の結合テスト。"""

import json

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

URL = "/api/signing-keys"


def test_ログインしていなくても公開鍵の一覧を取得できる(platform):
    response = platform.client().get(URL)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert list(response.json()) == ["keys"]
    assert len(response.json()["keys"]) >= 1


def test_公開鍵は鍵の識別子と種類とRSAの公開鍵の値を持つ(platform):
    for key in platform.client().get(URL).json()["keys"]:
        assert key["kid"]
        assert key["kty"] == "RSA"
        assert key["n"] and key["e"]
        public = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
        assert isinstance(public, rsa.RSAPublicKey)
        assert public.key_size == 2048


def test_秘密鍵の値は配布しない(platform):
    response = platform.client().get(URL)
    for key in response.json()["keys"]:
        assert not {"d", "p", "q", "dp", "dq", "qi"} & set(key)
    assert "PRIVATE" not in response.text


def test_配布した公開鍵で関門が付けた署名付きの証明書を確かめられる(platform):
    taro = platform.api_user("taro")
    environment_id = taro.post("/api/environments", json={"name": "dev-env"}).json()["id"]
    app = taro.post(f"/api/environments/{environment_id}/apps", json={"name": "web-app", "port": 3000}).json()
    passed = taro.get("/gate/app", headers={"X-Applab-Port": str(app["public_port"])})
    assert passed.status_code == 200
    token = passed.headers["X-Platform-Identity"]
    kid = jwt.get_unverified_header(token)["kid"]
    keys = {key["kid"]: key for key in platform.client().get(URL).json()["keys"]}
    public = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(keys[kid]))
    payload = jwt.decode(token, public, algorithms=["RS256"], issuer="applab")
    assert (payload["sub"], payload["name"], payload["app"]) == ("taro", "taro さん", "web-app")


def test_公開鍵は基盤を再起動しても変わらない(platform):
    before = platform.client().get(URL).json()
    from fastapi.testclient import TestClient

    from applab.main import create_app

    restarted = TestClient(create_app(services=platform.rebuild()))
    assert restarted.get(URL).json() == before
