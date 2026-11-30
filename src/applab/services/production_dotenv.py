"""本番の ``.env`` の項目。検証して保存し、写しを残して戻し、本番環境に置くファイルに書き出す。"""

import json
import os
import re
from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import invalid
from applab.models import ProductionDotenvItem, ProductionEnvironment
from applab.services.connection_settings import ConnectionSettingsService

NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{0,99}$")
MAX_VALUE_LENGTH = 4000
NAME_ERROR = "項目の名前は半角の英大文字、数字、下線にしてください"
NEWLINE_ERROR = "値に改行は使えません"
LENGTH_ERROR = "値は 4000 文字までです"
MISSING_ERROR = "その項目はありません"


def render_dotenv(items: list[tuple[str, str]]) -> str:
    """本番環境に置く ``.env`` のファイルの中身を作る。

    項目の名前の順に 1 行に 1 つ ``名前=値`` を書く。値は、``'`` を含まなければ ``'`` で囲む
    （docker compose は ``'`` で囲んだ値の中の ``$`` を読み替えない）。``'`` を含むときは ``"`` で囲み、
    値の中の ``\\`` を ``\\\\``、``"`` を ``\\"``、``$`` を ``\\$`` に置き換える。

    Args:
        items: 項目の名前と値の組の一覧。

    Returns:
        ファイルの中身。
    """
    lines = []
    for name, value in sorted(items):
        if "'" not in value:
            lines.append(f"{name}='{value}'")
        else:
            escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
            lines.append(f'{name}="{escaped}"')
    return "".join(line + "\n" for line in lines)


class ProductionDotenvService:
    """本番の ``.env`` の項目を検証して保存し、写しを残して戻し、ファイルに書き出す。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
    """

    def __init__(self, sessions: sessionmaker[Session], settings: Settings) -> None:
        self._sessions = sessions
        self._settings = settings

    # ---- 一覧と検証 ----

    def list_items(self, db: Session, production_id: int) -> list[dict[str, Any]]:
        """項目の一覧を名前の順に返す。秘密は末尾 4 文字だけを残した伏せ字にする。"""
        rows = db.scalars(
            select(ProductionDotenvItem)
            .where(ProductionDotenvItem.production_id == production_id)
            .order_by(ProductionDotenvItem.name)
        ).all()
        return [
            {
                "name": row.name,
                "value": ConnectionSettingsService.mask_secret(row.value) if row.is_secret else row.value,
                "is_secret": bool(row.is_secret),
            }
            for row in rows
        ]

    def names(self, db: Session, production_id: int) -> set[str]:
        """項目の名前の集まりを返す。"""
        return set(
            db.scalars(
                select(ProductionDotenvItem.name).where(ProductionDotenvItem.production_id == production_id)
            ).all()
        )

    @staticmethod
    def validate_item(name: Any, value: Any) -> tuple[str, str]:
        """項目の名前と値を確かめる。

        名前は半角の英大文字、数字、下線で 1〜100 文字、先頭は英大文字。値は 0〜4000 文字で、改行を含まない。

        Args:
            name: 項目の名前。
            value: 値。

        Returns:
            確かめた名前と値。

        Raises:
            DomainError: 規則に合わないとき。
        """
        if not isinstance(name, str) or not NAME_PATTERN.match(name):
            raise invalid(NAME_ERROR, "name")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise invalid(LENGTH_ERROR, "value")
        if "\n" in value or "\r" in value:
            raise invalid(NEWLINE_ERROR, "value")
        if len(value) > MAX_VALUE_LENGTH:
            raise invalid(LENGTH_ERROR, "value")
        return name, value

    # ---- 追加、変更、削除（呼び出す側のトランザクションの中で行う） ----

    def set_item(self, db: Session, production_id: int, name: str, value: str, is_secret: bool) -> None:
        """項目を足すか、同じ名前の項目の値を変える。"""
        row = db.scalar(
            select(ProductionDotenvItem).where(
                ProductionDotenvItem.production_id == production_id, ProductionDotenvItem.name == name
            )
        )
        if row is None:
            db.add(ProductionDotenvItem(production_id=production_id, name=name, value=value, is_secret=is_secret))
        else:
            row.value = value
            row.is_secret = is_secret
        db.flush()

    def delete_item(self, db: Session, production_id: int, name: str) -> None:
        """項目を消す。

        Raises:
            DomainError: その名前の項目が無いとき。
        """
        row = db.scalar(
            select(ProductionDotenvItem).where(
                ProductionDotenvItem.production_id == production_id, ProductionDotenvItem.name == name
            )
        )
        if row is None:
            raise invalid(MISSING_ERROR, "name")
        db.delete(row)
        db.flush()

    def require_item(self, db: Session, production_id: int, name: str) -> None:
        """その名前の項目があることを確かめる。

        Raises:
            DomainError: その名前の項目が無いとき。
        """
        if name not in self.names(db, production_id):
            raise invalid(MISSING_ERROR, "name")

    # ---- 写しの保存と戻し ----

    def save_snapshot(self, db: Session, production: ProductionEnvironment) -> None:
        """変える前の項目を、本番環境の行の写し（JSON の配列）に保存する。"""
        rows = db.scalars(
            select(ProductionDotenvItem)
            .where(ProductionDotenvItem.production_id == production.id)
            .order_by(ProductionDotenvItem.name)
        ).all()
        production.previous_dotenv = json.dumps(
            [{"name": row.name, "value": row.value, "is_secret": bool(row.is_secret)} for row in rows],
            ensure_ascii=False,
        )
        db.flush()

    def restore_snapshot(self, db: Session, production: ProductionEnvironment) -> bool:
        """項目をすべて消し、写しの項目を足す。

        Returns:
            写しがあって戻したら True。写しが無ければ何もせず False。
        """
        if production.previous_dotenv is None:
            return False
        items = json.loads(production.previous_dotenv)
        db.execute(delete(ProductionDotenvItem).where(ProductionDotenvItem.production_id == production.id))
        for item in items:
            db.add(
                ProductionDotenvItem(
                    production_id=production.id,
                    name=item["name"],
                    value=item["value"],
                    is_secret=bool(item["is_secret"]),
                )
            )
        db.flush()
        return True

    # ---- ファイルの書き出し ----

    def env_dir(self, production_id: int) -> str:
        """本番環境に置く ``.env`` のファイルのフォルダ（基盤から見た場所）。"""
        return os.path.join(self._settings.prod_state_dir, str(production_id), "env")

    def write_file(self, production_id: int, db: Optional[Session] = None) -> str:
        """DB の項目から、本番環境に置く ``.env`` のファイルの全体を書き直す。

        Args:
            production_id: 本番環境の番号。
            db: 使うセッション。空なら新しく開く。

        Returns:
            書いたファイルの場所。
        """
        if db is None:
            with session_scope(self._sessions) as session:
                return self.write_file(production_id, session)
        rows = db.scalars(
            select(ProductionDotenvItem).where(ProductionDotenvItem.production_id == production_id)
        ).all()
        content = render_dotenv([(row.name, row.value) for row in rows])
        directory = self.env_dir(production_id)
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, ".env")
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        return path
