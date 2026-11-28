"""パスワード、ログインのクッキー、署名付きの証明書。"""

import base64
import hashlib
import os
import secrets
import time
from typing import Any, Optional

import jwt
from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import Argon2Error, InvalidHashError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

SESSION_COOKIE = "applab_session"
SESSION_SECONDS = 12 * 60 * 60
IDENTITY_SECONDS = 5 * 60
IDENTITY_ISSUER = "applab"
IDENTITY_HEADER = "X-Platform-Identity"


class PasswordHasher:
    """パスワードを argon2 のハッシュにし、照合する。"""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher()

    def hash(self, password: str) -> str:
        """パスワードをハッシュにする。

        Args:
            password: 元の文字列。

        Returns:
            argon2 のハッシュ。
        """
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """パスワードを照合する。

        Args:
            password_hash: 保存してあるハッシュ。
            password: 入力された文字列。

        Returns:
            一致すれば True。
        """
        try:
            return bool(self._hasher.verify(password_hash, password))
        except (Argon2Error, InvalidHashError):
            return False


class SessionManager:
    """ログインのクッキーの値を作り、確かめる。"""

    def __init__(self, secret: bytes, lifetime_seconds: int = SESSION_SECONDS) -> None:
        """署名の鍵と有効時間を用意する。

        Args:
            secret: 署名の鍵。
            lifetime_seconds: 有効時間（秒）。
        """
        self._secret = secret
        self.lifetime_seconds = lifetime_seconds

    @classmethod
    def from_file(cls, path: str) -> "SessionManager":
        """鍵のファイルを読む。無ければ 32 バイトの乱数で作る。"""
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            _write_private(path, secrets.token_bytes(32))
        with open(path, "rb") as handle:
            return cls(handle.read())

    def issue(self, user_id: int, now: Optional[float] = None) -> str:
        """利用者の番号と有効期限を入れて署名した値を作る。

        Args:
            user_id: 利用者の番号。
            now: 現在時刻（秒）。テストで渡す。

        Returns:
            クッキーに入れる値。
        """
        issued = int(now if now is not None else time.time())
        payload = {"sub": str(user_id), "iat": issued, "exp": issued + self.lifetime_seconds}
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def verify(self, value: Optional[str]) -> Optional[int]:
        """クッキーの値の署名と有効期限を確かめる。

        Args:
            value: クッキーの値。

        Returns:
            利用者の番号。無効なら None。
        """
        if not value:
            return None
        try:
            payload = jwt.decode(value, self._secret, algorithms=["HS256"])
            return int(payload["sub"])
        except (jwt.PyJWTError, KeyError, ValueError):
            return None


class IdentitySigner:
    """署名付きの証明書を作り、署名を確かめる公開鍵の一覧を返す。"""

    def __init__(self, private_key_pem: bytes) -> None:
        """秘密鍵を読み、鍵の識別子を決める。

        Args:
            private_key_pem: PEM 形式の RSA の秘密鍵。
        """
        key = serialization.load_pem_private_key(private_key_pem, password=None)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise ValueError("署名の鍵は RSA の秘密鍵にしてください")
        self._private_key = key
        public_der = key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self.key_id = hashlib.sha256(public_der).hexdigest()[:16]

    @classmethod
    def from_file(cls, path: str) -> "IdentitySigner":
        """鍵のファイルを読む。無ければ RSA 2048 ビットの秘密鍵を作る。"""
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            _write_private(
                path,
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                ),
            )
        with open(path, "rb") as handle:
            return cls(handle.read())

    def issue_identity_token(
        self, username: str, display_name: str, app_name: str, now: Optional[float] = None
    ) -> str:
        """署名付きの証明書（JWT、RS256）を作る。通信のたびに新しく作る。

        Args:
            username: ログイン名。
            display_name: 表示名。
            app_name: 公開アプリの名前。
            now: 現在時刻（秒）。テストで渡す。

        Returns:
            署名付きの証明書。有効期限は発行から 5 分。
        """
        issued = int(now if now is not None else time.time())
        payload = {
            "iss": IDENTITY_ISSUER,
            "sub": username,
            "name": display_name,
            "app": app_name,
            "iat": issued,
            "exp": issued + IDENTITY_SECONDS,
        }
        return jwt.encode(payload, self._private_key, algorithm="RS256", headers={"kid": self.key_id})

    def jwks(self) -> dict[str, list[dict[str, Any]]]:
        """署名を確かめる公開鍵の一覧（JWK Set の形式）を返す。"""
        numbers = self._private_key.public_key().public_numbers()
        return {
            "keys": [
                {
                    "kid": self.key_id,
                    "kty": "RSA",
                    "alg": "RS256",
                    "use": "sig",
                    "n": _b64url_uint(numbers.n),
                    "e": _b64url_uint(numbers.e),
                }
            ]
        }


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _write_private(path: str, data: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
