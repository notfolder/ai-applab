"""認証の部品の単体テスト。パスワードのハッシュ、ログインのクッキー、署名付きの証明書、API の共通の確認。"""

import json
import os
import stat
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from applab.api.dependencies import get_current_user, require_admin, require_same_origin
from applab.errors import DomainError
from applab.security import (
    IDENTITY_HEADER,
    SESSION_COOKIE,
    IdentitySigner,
    PasswordHasher,
    SessionManager,
)

SECRET = b"0123456789abcdef0123456789abcdef"


# ---- パスワード ----


def test_パスワードはargon2のハッシュにし元の文字列を残さない():
    hasher = PasswordHasher()
    hashed = hasher.hash("correct-password")
    assert hashed.startswith("$argon2")
    assert "correct-password" not in hashed


def test_同じパスワードでもハッシュは毎回違う():
    hasher = PasswordHasher()
    assert hasher.hash("correct-password") != hasher.hash("correct-password")


def test_パスワードの照合():
    hasher = PasswordHasher()
    hashed = hasher.hash("correct-password")
    assert hasher.verify(hashed, "correct-password") is True
    assert hasher.verify(hashed, "wrong-password") is False
    assert hasher.verify(hashed, "") is False


def test_ハッシュの形でない値との照合は一致しないと返す():
    assert PasswordHasher().verify("not-a-hash", "correct-password") is False
    assert PasswordHasher().verify("", "correct-password") is False


# ---- ログインのクッキー ----


def test_クッキーの名前と有効時間():
    assert SESSION_COOKIE == "applab_session"
    assert SessionManager(SECRET).lifetime_seconds == 12 * 60 * 60


def test_発行した値から利用者の番号を取り出せる():
    manager = SessionManager(SECRET)
    assert manager.verify(manager.issue(42)) == 42


def test_値には利用者の番号と12時間後の有効期限が入る():
    manager = SessionManager(SECRET)
    payload = jwt.decode(manager.issue(42, now=1_700_000_000), SECRET, algorithms=["HS256"], options={"verify_exp": False})
    assert payload["sub"] == "42"
    assert payload["exp"] - payload["iat"] == 12 * 60 * 60
    assert payload["iat"] == 1_700_000_000


def test_有効時間が過ぎた値は無効():
    manager = SessionManager(SECRET)
    now = time.time()
    assert manager.verify(manager.issue(42, now=now - 12 * 60 * 60 - 60)) is None
    assert manager.verify(manager.issue(42, now=now - 12 * 60 * 60 + 60)) == 42


def test_有効時間を指定できる():
    manager = SessionManager(SECRET, lifetime_seconds=60)
    assert manager.verify(manager.issue(1, now=time.time() - 120)) is None
    assert manager.verify(manager.issue(1, now=time.time() - 10)) == 1


def test_書き換えた値と別の鍵の値は無効():
    manager = SessionManager(SECRET)
    value = manager.issue(42)
    header, payload, signature = value.split(".")
    forged_payload = jwt.utils.base64url_encode(
        json.dumps({"sub": "1", "iat": int(time.time()), "exp": int(time.time()) + 600}).encode()
    ).decode()
    assert manager.verify(f"{header}.{forged_payload}.{signature}") is None
    assert manager.verify(SessionManager(b"another-secret-another-secret-00").issue(42)) is None


def test_署名の無い値は無効():
    unsigned = jwt.encode({"sub": "42", "exp": int(time.time()) + 600}, None, algorithm="none")
    assert SessionManager(SECRET).verify(unsigned) is None


@pytest.mark.parametrize("value", [None, "", "abc", "a.b.c"])
def test_クッキーが無いか形が違えば無効(value):
    assert SessionManager(SECRET).verify(value) is None


def test_利用者の番号が入っていない値は無効():
    manager = SessionManager(SECRET)
    assert manager.verify(jwt.encode({"exp": int(time.time()) + 600}, SECRET, algorithm="HS256")) is None
    assert manager.verify(jwt.encode({"sub": "abc", "exp": int(time.time()) + 600}, SECRET, algorithm="HS256")) is None


def test_クッキーの鍵のファイルは初回に32バイトの乱数で作りほかの人に読ませない(tmp_path):
    path = tmp_path / "data" / "session_secret"
    manager = SessionManager.from_file(str(path))
    content = path.read_bytes()
    assert len(content) == 32
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    again = SessionManager.from_file(str(path))
    assert path.read_bytes() == content
    assert again.verify(manager.issue(7)) == 7


def test_クッキーの鍵は作るたびに違う(tmp_path):
    SessionManager.from_file(str(tmp_path / "a"))
    SessionManager.from_file(str(tmp_path / "b"))
    assert (tmp_path / "a").read_bytes() != (tmp_path / "b").read_bytes()


# ---- 署名付きの証明書 ----


@pytest.fixture(scope="module")
def signer(tmp_path_factory):
    return IdentitySigner.from_file(str(tmp_path_factory.mktemp("keys") / "identity_key.pem"))


def public_key_of(signer, token):
    """配布する公開鍵の一覧から、証明書の鍵の識別子に合う公開鍵を取り出す。"""
    kid = jwt.get_unverified_header(token)["kid"]
    key = next(key for key in signer.jwks()["keys"] if key["kid"] == kid)
    return jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))


def test_証明書を入れるヘッダーの名前():
    assert IDENTITY_HEADER == "X-Platform-Identity"


def test_証明書はRS256のJWTで配布する公開鍵で確かめられる(signer):
    token = signer.issue_identity_token("taro", "太郎", "web-app")
    header = jwt.get_unverified_header(token)
    assert header["alg"] == "RS256"
    assert header["kid"] == signer.key_id
    payload = jwt.decode(token, public_key_of(signer, token), algorithms=["RS256"], issuer="applab")
    assert payload["iss"] == "applab"
    assert payload["sub"] == "taro"
    assert payload["name"] == "太郎"
    assert payload["app"] == "web-app"


def test_証明書の有効期限は発行から5分(signer):
    token = signer.issue_identity_token("taro", "太郎", "web-app", now=1_900_000_000)
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["iat"] == 1_900_000_000
    assert payload["exp"] == 1_900_000_000 + 5 * 60
    expired = signer.issue_identity_token("taro", "太郎", "web-app", now=time.time() - 5 * 60 - 30)
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(expired, public_key_of(signer, expired), algorithms=["RS256"])


def test_証明書は通信のたびに新しく作る(signer):
    first = signer.issue_identity_token("taro", "太郎", "web-app", now=1_900_000_000)
    second = signer.issue_identity_token("taro", "太郎", "web-app", now=1_900_000_001)
    assert first != second


def test_別の鍵で署名した証明書は確かめられない(signer, tmp_path):
    other = IdentitySigner.from_file(str(tmp_path / "other.pem"))
    token = other.issue_identity_token("taro", "太郎", "web-app")
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(signer.jwks()["keys"][0])), algorithms=["RS256"])
    assert other.key_id != signer.key_id


def test_公開鍵の一覧は鍵の識別子と種類とRSAの公開鍵の値を持ち秘密の値を持たない(signer):
    keys = signer.jwks()["keys"]
    assert len(keys) == 1
    key = keys[0]
    assert key["kid"] == signer.key_id
    assert key["kty"] == "RSA"
    assert key["n"] and key["e"]
    assert not {"d", "p", "q", "dp", "dq", "qi"} & set(key)
    public = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
    assert isinstance(public, rsa.RSAPublicKey)
    assert public.key_size == 2048


def test_署名の鍵のファイルは初回にRSA2048ビットで作りほかの人に読ませない(tmp_path):
    path = tmp_path / "data" / "identity_key.pem"
    first = IdentitySigner.from_file(str(path))
    content = path.read_bytes()
    assert content.startswith(b"-----BEGIN PRIVATE KEY-----")
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    second = IdentitySigner.from_file(str(path))
    assert path.read_bytes() == content
    assert second.key_id == first.key_id
    assert second.jwks() == first.jwks()


def test_RSAでない鍵は受け付けない():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    with pytest.raises(ValueError):
        IdentitySigner(pem)


# ---- API の共通の確認 ----


def request_of(method="POST", origin=None, cookie=None):
    headers = {} if origin is None else {"origin": origin}
    cookies = {} if cookie is None else {SESSION_COOKIE: cookie}
    return SimpleNamespace(method=method, headers=headers, cookies=cookies)


def services_of(users=None):
    manager = SessionManager(SECRET)
    active = users or {}
    return SimpleNamespace(
        settings=SimpleNamespace(base_url="http://applab.test:8080"),
        session_manager=manager,
        users=SimpleNamespace(get_active=lambda user_id: active.get(user_id)),
    )


@pytest.mark.parametrize("origin", [None, "", "http://applab.test:8080", "http://applab.test:8080/"])
def test_Originが無いか基盤のURLなら状態を変える通信を通す(origin):
    assert require_same_origin(request_of("POST", origin), services_of()) is None


@pytest.mark.parametrize(
    "origin",
    [
        "http://applab.test:20000",
        "http://applab.test",
        "https://applab.test:8080",
        "http://evil.test:8080",
        "http://applab.test:8080.evil.test",
        "null",
    ],
)
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
def test_Originが基盤のURLと違えば状態を変える通信を断る(method, origin):
    with pytest.raises(DomainError) as caught:
        require_same_origin(request_of(method, origin), services_of())
    assert caught.value.status == 403


@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS"])
def test_状態を変えない通信はOriginを見ない(method):
    assert require_same_origin(request_of(method, "http://applab.test:20000"), services_of()) is None


def test_管理者の確認():
    admin = {"id": 1, "username": "admin", "role": "admin"}
    assert require_admin(admin) == admin
    with pytest.raises(DomainError) as caught:
        require_admin({"id": 2, "username": "taro", "role": "user"})
    assert caught.value.status == 403


def test_ログインの確認は署名と有効期限と利用者が有効かを確かめる():
    taro = {"id": 5, "username": "taro", "display_name": "太郎", "role": "user", "is_active": True}
    services = services_of({5: taro})
    manager = services.session_manager
    assert get_current_user(request_of(cookie=manager.issue(5)), services) == taro
    for cookie in (None, "abc", manager.issue(5, now=time.time() - 13 * 60 * 60), manager.issue(6)):
        with pytest.raises(DomainError) as caught:
            get_current_user(request_of(cookie=cookie), services)
        assert caught.value.status == 401
