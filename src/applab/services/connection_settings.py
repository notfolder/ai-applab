"""接続設定の処理。検証して保存し、キーとトークンを伏せ字にして返す。"""

import re
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from applab.database import session_scope
from applab.errors import invalid
from applab.models import ConnectionSettings, Environment, ProductionEnvironment

KEEP_GIT_CONNECTION_AND_ADDRESS = "本番環境があるあいだは、Git の接続先とメールアドレスを消せません"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HOST_PATTERN = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?$")
GITHUB_HOST = "github.com"
CLEAR_TOKEN_WITH_NEW_TOKEN = "アクセストークンを消すときは、新しいアクセストークンを入れないでください"


def read_git_connection(row: Optional[ConnectionSettings]) -> dict[str, str]:
    """接続設定の行から、基盤が使う Git の値を読む。DB は読まない。

    種類が GitHub なら、行に残っているホスト名にかかわらず `github.com` とみなす。
    値の無い項目は空の文字列にする（アクセストークンが無ければ空）。

    Args:
        row: 接続設定の行。無ければ None。

    Returns:
        `kind`（`gitlab`、`github`、空）、`host`、`token`、`user_name`、`user_email` の 5 つ。
    """
    if row is None or not row.git_kind:
        return {"kind": "", "host": "", "token": "", "user_name": "", "user_email": ""}
    host = GITHUB_HOST if row.git_kind == "github" else (row.git_host or "")
    return {
        "kind": row.git_kind,
        "host": host,
        "token": row.git_token or "",
        "user_name": row.git_user_name or "",
        "user_email": row.git_user_email or "",
    }


class ConnectionSettingsService:
    """接続設定を検証して保存し、伏せ字にして返す。"""

    def __init__(self, sessions: sessionmaker[Session]) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
        """
        self._sessions = sessions

    @staticmethod
    def mask_secret(value: Optional[str]) -> str:
        """キーとトークンを、末尾 4 文字だけ残して伏せ字にする。4 文字以下なら伏せ字だけにする。

        Args:
            value: 元の値。

        Returns:
            伏せ字にした値。登録が無ければ空文字。
        """
        if not value:
            return ""
        if len(value) <= 4:
            return "****"
        return "****" + value[-4:]

    @staticmethod
    def keep_git_connection_and_address(db: Session, user_id: int, new_address: Optional[str]) -> None:
        """本人の環境に本番環境があるあいだは、Git の接続先と通知の宛先のメールアドレスを消させない。

        Git の種類を空にする保存はメールアドレスも空になるので、どちらもメールアドレスが空になるかで判断する。
        Git のホストの変更は通す。

        Args:
            db: セッション。
            user_id: 利用者の番号。
            new_address: 保存しようとしているメールアドレス（Git の種類を空にするときは空）。

        Raises:
            DomainError: 本番環境があり、Git の接続先かメールアドレスが消えるとき（入力欄はメールアドレス）。
        """
        if new_address:
            return
        owns_production = db.scalar(
            select(ProductionEnvironment.id)
            .join(Environment, Environment.id == ProductionEnvironment.environment_id)
            .where(Environment.owner_id == user_id)
            .limit(1)
        )
        if owns_production is not None:
            raise invalid(KEEP_GIT_CONNECTION_AND_ADDRESS, "git_user_email")

    @staticmethod
    def validate_git_connection(git: dict[str, Any], row: Optional[ConnectionSettings]) -> dict[str, Optional[str]]:
        """接続設定の Git の部分を上から順に確かめ、保存する値を決める。最初に当たった誤りで断る。

        1. 種類が空なら、Git の部分をすべて空にする。
        2. 種類は GitLab か GitHub。
        3. GitLab ならホスト名の形を確かめる。GitHub なら送られたホスト名は使わず `github.com` にする。
        4. 消す指定と新しいアクセストークンを同時に受けたら断る。
        5. アクセストークンは 500 文字以下。消す指定なら空、送られた値があればその値、無ければ登録済みの値。
        6. 名前は 1〜50 文字。
        7. メールアドレスの形。

        Args:
            git: 入力の Git の部分（`git_kind`、`git_host`、`git_token`、`git_user_name`、`git_user_email`、
                `clear_git_token`）。
            row: 登録済みの接続設定の行。無ければ None。

        Returns:
            保存する値（`git_kind`、`git_host`、`git_token`、`git_user_name`、`git_user_email`。空は None）。

        Raises:
            DomainError: 入力の誤り（入力欄の名前つき）。
        """

        def text(name: str) -> str:
            value = git.get(name)
            return value.strip() if isinstance(value, str) else ""

        git_kind = text("git_kind")
        if not git_kind:
            return {"git_kind": None, "git_host": None, "git_token": None, "git_user_name": None, "git_user_email": None}
        if git_kind not in ("gitlab", "github"):
            raise invalid("Git の種類は GitLab か GitHub を選んでください", "git_kind")
        if git_kind == "gitlab":
            git_host = text("git_host")
            if not HOST_PATTERN.match(git_host):
                raise invalid("Git のホスト名を入力してください", "git_host")
        else:
            git_host = GITHUB_HOST
        clear_token = git.get("clear_git_token") is True
        sent_token = text("git_token")
        if clear_token and sent_token:
            raise invalid(CLEAR_TOKEN_WITH_NEW_TOKEN, "git_token")
        if len(sent_token) > 500:
            raise invalid("アクセストークンは 1〜500 文字で入力してください", "git_token")
        if clear_token:
            git_token: Optional[str] = None
        else:
            git_token = sent_token or ((row.git_token or None) if row else None)
        git_user_name = text("git_user_name")
        if not 1 <= len(git_user_name) <= 50:
            raise invalid("名前は 1〜50 文字で入力してください", "git_user_name")
        git_user_email = text("git_user_email")
        if not EMAIL_PATTERN.match(git_user_email):
            raise invalid("メールアドレスの形式が正しくありません", "git_user_email")
        return {
            "git_kind": git_kind,
            "git_host": git_host,
            "git_token": git_token,
            "git_user_name": git_user_name,
            "git_user_email": git_user_email,
        }

    def _view(self, row: Optional[ConnectionSettings]) -> dict[str, Any]:
        git = read_git_connection(row)
        return {
            "ai_mode": row.ai_mode if row else "",
            "ai_base_url": (row.ai_base_url or "") if row else "",
            "ai_key_masked": self.mask_secret(row.ai_key) if row else "",
            "ai_model": (row.ai_model or "") if row else "",
            "git_kind": git["kind"],
            "git_host": git["host"],
            "git_token_masked": self.mask_secret(git["token"]),
            "git_user_name": git["user_name"],
            "git_user_email": git["user_email"],
        }

    def get(self, user_id: int) -> dict[str, Any]:
        """本人の接続設定を、キーとトークンを伏せ字にして返す。"""
        with session_scope(self._sessions) as db:
            return self._view(db.get(ConnectionSettings, user_id))

    def save(self, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        """接続設定を検証して保存する。キーとトークンは、空で送られたら登録済みの値を変えない。

        Git の部分は `validate_git_connection` で確かめる。`clear_git_token` が真なら登録済みのトークンを消す。

        Args:
            user_id: 利用者の番号。
            payload: 入力された項目。

        Returns:
            保存後の内容（キーとトークンは伏せ字）。
        """

        def text(name: str) -> str:
            value = payload.get(name)
            return value.strip() if isinstance(value, str) else ""

        with session_scope(self._sessions) as db:
            row = db.get(ConnectionSettings, user_id)
            ai_mode = text("ai_mode")
            if ai_mode not in ("endpoint", "subscription"):
                raise invalid("AI の接続方式を選んでください", "ai_mode")
            ai_base_url: Optional[str] = None
            ai_key: Optional[str] = None
            if ai_mode == "endpoint":
                ai_base_url = text("ai_base_url")
                if not re.match(r"^https?://\S+$", ai_base_url):
                    raise invalid("接続先の URL は http:// か https:// で始まるものにしてください", "ai_base_url")
                ai_key = text("ai_key") or (row.ai_key if row else None)
                if not ai_key or len(ai_key) > 500:
                    raise invalid("キーは 1〜500 文字で入力してください", "ai_key")
            ai_model = text("ai_model") or None
            if ai_model and len(ai_model) > 100:
                raise invalid("モデル名は 100 文字以内にしてください", "ai_model")

            git = self.validate_git_connection(payload, row)
            self.keep_git_connection_and_address(db, user_id, git["git_user_email"])
            if row is None:
                row = ConnectionSettings(user_id=user_id)
                db.add(row)
            row.ai_mode = ai_mode
            row.ai_base_url = ai_base_url
            row.ai_key = ai_key
            row.ai_model = ai_model
            row.git_kind = git["git_kind"]
            row.git_host = git["git_host"]
            row.git_token = git["git_token"]
            row.git_user_name = git["git_user_name"]
            row.git_user_email = git["git_user_email"]
            db.flush()
            return self._view(row)
