"""NAS のマウントの処理。環境と本番環境の依頼を検証して記録し、作り直しを頼む。"""

import re
from typing import Any, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.errors import invalid
from applab.models import NasMount
from applab.services.environments import EnvironmentService

MAX_MOUNTS = 5
TARGET_ROOT = "/mnt/nas/"
TARGET_PATTERN = re.compile(r"^[A-Za-z0-9._/-]+$")
OUTSIDE_APP_FOLDER = "アプリ用フォルダの外は指定できません"
BAD_TARGET = "マウント先は /mnt/nas/ の下にしてください"


class NasMountService:
    """環境と本番環境の NAS のマウントの依頼を検証して記録し、作り直しを頼む。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        environments: EnvironmentService,
        productions: Any = None,
    ) -> None:
        """使う部品を受け取る。

        Args:
            sessions: セッションを作る関数。
            settings: 基盤の設定。
            environments: 環境の状態と操作。
            productions: 本番環境の状態と操作（本番環境の作り直しを頼む）。
        """
        self._sessions = sessions
        self._settings = settings
        self._environments = environments
        self._productions = productions

    @staticmethod
    def validate_nas_mount(nas_path: Any, target_path: Any) -> tuple[str, str]:
        """NAS 側のフォルダとマウント先を検証する。

        NAS 側のフォルダは、アプリ用フォルダからの相対パスで、``..`` や ``.`` の区切りを含まず、1〜200 文字。
        マウント先は ``/mnt/nas/`` の下で、使える文字（英数字、``.``、``_``、``-``、``/``）だけ、1〜200 文字。

        Args:
            nas_path: NAS 側のフォルダ。
            target_path: 環境側のマウント先。

        Returns:
            検証済みの NAS 側のフォルダとマウント先。
        """
        if not isinstance(nas_path, str) or not 1 <= len(nas_path) <= 200:
            raise invalid(OUTSIDE_APP_FOLDER, "nas_path")
        if nas_path.startswith("/") or "\\" in nas_path or "\x00" in nas_path:
            raise invalid(OUTSIDE_APP_FOLDER, "nas_path")
        parts = nas_path.split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise invalid(OUTSIDE_APP_FOLDER, "nas_path")

        if not isinstance(target_path, str) or not 1 <= len(target_path) <= 200:
            raise invalid(BAD_TARGET, "target_path")
        if not target_path.startswith(TARGET_ROOT) or not TARGET_PATTERN.fullmatch(target_path):
            raise invalid(BAD_TARGET, "target_path")
        target_parts = target_path[len(TARGET_ROOT):].rstrip("/").split("/")
        if any(part in ("", ".", "..") for part in target_parts):
            raise invalid(BAD_TARGET, "target_path")
        return nas_path, TARGET_ROOT + "/".join(target_parts)

    @staticmethod
    def _owner_condition(environment_id: int, production_id: Optional[int]) -> Any:
        if production_id is not None:
            return NasMount.production_id == production_id
        return NasMount.environment_id == environment_id

    def list_mounts(self, environment_id: int, production_id: Optional[int] = None) -> list[dict[str, Any]]:
        """環境か本番環境の NAS のマウントの一覧を返す。"""
        with session_scope(self._sessions) as db:
            rows = db.scalars(
                select(NasMount).where(self._owner_condition(environment_id, production_id)).order_by(NasMount.id)
            )
            return [
                {"nas_path": row.nas_path, "target_path": row.target_path, "read_only": row.read_only}
                for row in rows
            ]

    def add_mount(
        self,
        environment_id: int,
        nas_path: Any,
        target_path: Any,
        read_only: Any = False,
        production_id: Optional[int] = None,
    ) -> None:
        """NAS のマウントを足し、環境か本番環境の作り直しを頼む。

        Args:
            environment_id: 環境の番号（持ち主か環境の合言葉で確かめ済みであること）。
            nas_path: NAS 側のフォルダ。
            target_path: 環境か本番環境の側のマウント先。
            read_only: 読み取りだけかどうか。
            production_id: 本番環境のマウントにするときの本番環境の番号。
        """
        if not self._settings.nas_configured:
            raise invalid("NAS は設定されていません")
        nas_path, target_path = self.validate_nas_mount(nas_path, target_path)
        with session_scope(self._sessions) as db:
            existing = list(db.scalars(select(NasMount).where(self._owner_condition(environment_id, production_id))))
        if any(row.target_path == target_path for row in existing):
            raise invalid("そのマウント先は使われています", "target_path")
        if len(existing) >= MAX_MOUNTS:
            raise invalid(f"マウントは {MAX_MOUNTS} 件までです")

        def change(db: Session) -> Sequence[str]:
            db.add(
                NasMount(
                    environment_id=None if production_id is not None else environment_id,
                    production_id=production_id,
                    nas_path=nas_path,
                    target_path=target_path,
                    read_only=read_only is True,
                )
            )
            return ()

        self._recreate(environment_id, production_id, change)

    def remove_mount(self, environment_id: int, target_path: Any, production_id: Optional[int] = None) -> None:
        """NAS のマウントを外し、環境か本番環境の作り直しを頼む。

        Args:
            environment_id: 環境の番号（持ち主か環境の合言葉で確かめ済みであること）。
            target_path: 環境か本番環境の側のマウント先。
            production_id: 本番環境のマウントを外すときの本番環境の番号。
        """
        normalized = target_path.rstrip("/") if isinstance(target_path, str) else ""
        with session_scope(self._sessions) as db:
            mount_id = db.scalar(
                select(NasMount.id).where(
                    self._owner_condition(environment_id, production_id), NasMount.target_path == normalized
                )
            )
        if mount_id is None:
            raise invalid("そのマウントはありません", "target_path")

        def change(db: Session) -> Sequence[str]:
            row = db.get(NasMount, mount_id)
            if row is not None:
                db.delete(row)
            if production_id is not None:
                return (self._settings.production_nas_volume(production_id, int(mount_id)),)
            return (self._settings.nas_volume(environment_id, int(mount_id)),)

        self._recreate(environment_id, production_id, change)

    def _recreate(
        self, environment_id: int, production_id: Optional[int], change: Any
    ) -> None:
        """記録したあと、環境か本番環境の作り直しを頼む。"""
        if production_id is not None:
            if self._productions is None:
                raise invalid("本番環境はありません")
            self._productions.recreate_for_nas(production_id, change)
        else:
            self._environments.recreate_environment(environment_id, change)
