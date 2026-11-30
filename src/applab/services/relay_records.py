"""本番の調査の中継の記録。書き、本番環境ごとに一覧にし、90 日を過ぎたものを消す。"""

from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from applab.database import session_scope
from applab.models import RelayRecord

KEEP_DAYS = 90
MAX_COMMAND_LENGTH = 4000
MAX_OPERATION_LENGTH = 100


class RelayRecordStore:
    """中継の記録を書き、一覧にし、古いものを消す。

    Args:
        sessions: セッションを作る関数。
        now: 日時を返す関数。テストで差し替える。
    """

    def __init__(self, sessions: sessionmaker[Session], now: Callable[[], datetime] = datetime.now) -> None:
        self._sessions = sessions
        self._now = now

    def record(self, production_id: int, operation: str, command: Optional[str], refused: bool) -> None:
        """中継の記録を 1 件書く（日時、操作の種類、``docker exec`` で実行したコマンド、断ったか）。

        Args:
            production_id: 本番環境の番号。
            operation: 操作の種類の名前（100 文字で切り詰める）。
            command: ``docker exec`` で実行したコマンド（4000 文字で切り詰める）。無ければ None。
            refused: 断ったかどうか。
        """
        with session_scope(self._sessions) as db:
            db.add(
                RelayRecord(
                    production_id=production_id,
                    recorded_at=self._now(),
                    operation=operation[:MAX_OPERATION_LENGTH],
                    command=None if command is None else command[:MAX_COMMAND_LENGTH],
                    refused=refused,
                )
            )

    def list_records(self, production_id: int) -> list[dict[str, Any]]:
        """本番環境の中継の記録（直近 90 日）を新しい順に返す。"""
        since = self._now() - timedelta(days=KEEP_DAYS)
        with session_scope(self._sessions) as db:
            rows = db.scalars(
                select(RelayRecord)
                .where(RelayRecord.production_id == production_id, RelayRecord.recorded_at >= since)
                .order_by(RelayRecord.recorded_at.desc(), RelayRecord.id.desc())
            ).all()
            return [
                {
                    "recorded_at": row.recorded_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "operation": row.operation,
                    "command": row.command or "",
                    "refused": bool(row.refused),
                }
                for row in rows
            ]

    def purge_old(self) -> int:
        """日時が 90 日より前の記録を消す。

        Returns:
            消した件数。
        """
        limit = self._now() - timedelta(days=KEEP_DAYS)
        with session_scope(self._sessions) as db:
            result = db.execute(delete(RelayRecord).where(RelayRecord.recorded_at < limit))
            return int(result.rowcount or 0)
