"""本番環境の監視。60 秒ごとに本番の公開アプリへ接続を試し、監視の状態を変えて持ち主に知らせる。

あわせて、24 時間ごとに 90 日を過ぎた中継の記録を消す。基盤の lifespan の asyncio の処理として動く。
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.models import ProductionEnvironment
from applab.services import notifications
from applab.services.app_probe import AppProbe
from applab.services.notifications import NotificationService
from applab.services.relay_records import RelayRecordStore

logger = logging.getLogger("applab.monitoring")

INTERVAL_SECONDS = 60
DOWN_THRESHOLD = 3
PURGE_INTERVAL_SECONDS = 24 * 60 * 60


@dataclass
class _Target:
    production_id: int
    monitoring_state: str
    consecutive_failures: int
    down_notified: bool
    targets: list[tuple[str, int]]


class ProductionMonitor:
    """1 分ごとに監視の対象を調べて監視の状態を変え、通知を頼み、古い中継の記録を消す。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
        probe: 公開アプリへの接続の試し。
        notifier: 通知のメールの処理。
        records: 中継の記録。
        interval: 監視の間隔の秒数。
        clock: 経過時間を測る時計（中継の記録を消す時機に使う）。テストで差し替える。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        probe: AppProbe,
        notifier: NotificationService,
        records: RelayRecordStore,
        interval: float = INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._probe = probe
        self._notifier = notifier
        self._records = records
        self._interval = interval
        self._clock = clock
        self.last_purge: Optional[float] = None
        self._task: Optional[asyncio.Task] = None  # type: ignore[type-arg]

    # ---- 開始と停止 ----

    def start(self) -> None:
        """監視の処理を、いま動いているイベントループの上で始める。"""
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._run())
            logger.info("本番環境の監視を始めました")

    async def stop(self) -> None:
        """監視の処理を止める。"""
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
            self._task = None
            logger.info("本番環境の監視を止めました")

    async def _run(self) -> None:
        while True:
            try:
                await self.evaluate_monitoring_round()
            except asyncio.CancelledError:
                raise
            except Exception as error:  # 想定していないエラーでも監視を止めない
                logger.error("監視の処理に失敗しました: %s: %s", type(error).__name__, error)
            await asyncio.sleep(self._interval)

    # ---- 1 回分の判定 ----

    def _load(self) -> list[_Target]:
        """監視の対象を調べ、対象から外れた本番環境を ``unmonitored`` にする。"""
        found: list[_Target] = []
        with session_scope(self._sessions) as db:
            for production in db.scalars(select(ProductionEnvironment)):
                has_current = any(version.kind == "current" for version in production.versions)
                target = (
                    production.state == "running"
                    and production.busy_operation is None
                    and has_current
                    and len(production.apps) > 0
                )
                if not target:
                    if production.monitoring_state != "unmonitored":
                        production.monitoring_state = "unmonitored"
                        production.consecutive_failures = 0
                        logger.info("本番環境 %d を監視の対象から外しました", production.id)
                    continue
                if production.monitoring_state == "unmonitored":
                    production.monitoring_state = "up"
                    production.consecutive_failures = 0
                found.append(
                    _Target(
                        production.id,
                        production.monitoring_state,
                        production.consecutive_failures,
                        production.down_notified,
                        [(self._settings.production_container(production.id), app.internal_port) for app in production.apps],
                    )
                )
        return found

    def _write(self, production_id: int, values: dict[str, Any]) -> bool:
        """条件付きの更新文で監視の結果を書く。その間に操作が始まっていれば書かずに False。"""
        with session_scope(self._sessions) as db:
            result = db.execute(
                update(ProductionEnvironment)
                .where(
                    ProductionEnvironment.id == production_id,
                    ProductionEnvironment.busy_operation.is_(None),
                    ProductionEnvironment.state == "running",
                )
                .values(**values)
            )
            return bool(result.rowcount)

    async def evaluate_monitoring_round(self) -> None:
        """監視の 1 回分を行う。

        監視の対象（稼働中、実行中の操作が空、今の版がある、公開アプリが 1 つ以上）の本番環境ごとに、公開アプリの
        すべてへ同時に接続を試す。成功なら続けて失敗した回数を 0 にし、「止まりました」を知らせたままなら
        「戻りました」を送る。失敗なら回数を 1 増やし、3 回目で ``down`` にして「止まりました」を送る。
        24 時間たっていれば、90 日を過ぎた中継の記録を消す。
        """
        targets = await asyncio.to_thread(self._load)
        results = await asyncio.gather(*(self._probe.probe_all(target.targets) for target in targets))
        for target, outcome in zip(targets, results):
            success = all(outcome)
            notice: Optional[str] = None
            if success:
                values: dict[str, Any] = {"consecutive_failures": 0, "monitoring_state": "up"}
                if target.down_notified:
                    values["down_notified"] = False
                    notice = notifications.RECOVERED
            else:
                failures = target.consecutive_failures + 1
                values = {"consecutive_failures": failures}
                if failures >= DOWN_THRESHOLD and target.monitoring_state == "up":
                    values.update({"monitoring_state": "down", "down_notified": True})
                    notice = notifications.DOWN
            written = await asyncio.to_thread(self._write, target.production_id, values)
            if not written:
                continue
            if values.get("monitoring_state") != target.monitoring_state and "monitoring_state" in values:
                logger.info("本番環境 %d の監視の状態: %s", target.production_id, values["monitoring_state"])
            if notice is not None:
                await asyncio.to_thread(self._notifier.notify, target.production_id, notice)
        now = self._clock()
        if self.last_purge is None or now - self.last_purge >= PURGE_INTERVAL_SECONDS:
            self.last_purge = now
            removed = await asyncio.to_thread(self._records.purge_old)
            logger.info("90 日を過ぎた中継の記録を消しました: %d 件", removed)
