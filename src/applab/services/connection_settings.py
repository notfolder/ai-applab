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

    def _view(self, row: Optional[ConnectionSettings]) -> dict[str, Any]:
        return {
            "ai_mode": row.ai_mode if row else "",
            "ai_base_url": (row.ai_base_url or "") if row else "",
            "ai_key_masked": self.mask_secret(row.ai_key) if row else "",
            "ai_model": (row.ai_model or "") if row else "",
            "git_kind": (row.git_kind or "") if row else "",
            "git_host": (row.git_host or "") if row else "",
            "git_token_masked": self.mask_secret(row.git_token) if row else "",
            "git_user_name": (row.git_user_name or "") if row else "",
            "git_user_email": (row.git_user_email or "") if row else "",
        }

    def get(self, user_id: int) -> dict[str, Any]:
        """本人の接続設定を、キーとトークンを伏せ字にして返す。"""
        with session_scope(self._sessions) as db:
            return self._view(db.get(ConnectionSettings, user_id))

    def save(self, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        """接続設定を検証して保存する。キーとトークンは、空で送られたら登録済みの値を変えない。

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

            git_kind = text("git_kind") or None
            git_host = git_token = git_user_name = git_user_email = None
            if git_kind is not None:
                if git_kind not in ("gitlab", "github"):
                    raise invalid("Git の種類は GitLab か GitHub を選んでください", "git_kind")
                git_host = text("git_host")
                if not HOST_PATTERN.match(git_host):
                    raise invalid("Git のホスト名を入力してください", "git_host")
                git_token = text("git_token") or (row.git_token if row else None)
                if not git_token or len(git_token) > 500:
                    raise invalid("アクセストークンは 1〜500 文字で入力してください", "git_token")
                git_user_name = text("git_user_name")
                if not 1 <= len(git_user_name) <= 50:
                    raise invalid("名前は 1〜50 文字で入力してください", "git_user_name")
                git_user_email = text("git_user_email")
                if not EMAIL_PATTERN.match(git_user_email):
                    raise invalid("メールアドレスの形式が正しくありません", "git_user_email")

            self.keep_git_connection_and_address(db, user_id, git_user_email)
            if row is None:
                row = ConnectionSettings(user_id=user_id)
                db.add(row)
            row.ai_mode = ai_mode
            row.ai_base_url = ai_base_url
            row.ai_key = ai_key
            row.ai_model = ai_model
            row.git_kind = git_kind
            row.git_host = git_host
            row.git_token = git_token
            row.git_user_name = git_user_name
            row.git_user_email = git_user_email
            db.flush()
            return self._view(row)
