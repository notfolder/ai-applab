"""公開アプリへの接続の試しと、起動の確認。

基盤の中の通信なので連携ライブラリを使わず、標準ライブラリ asyncio の TCP の接続で HTTP の ``GET /`` を送る。
"""

import asyncio
import time
from typing import Callable, Sequence

PROBE_TIMEOUT_SECONDS = 10.0
STARTUP_INTERVAL_SECONDS = 5.0


class AppProbe:
    """本番の公開アプリへ HTTP で接続を試す。

    Args:
        timeout: 接続から状態の行を読むまでの打ち切りの秒数。
        interval: 起動の確認で接続を試す間隔の秒数。
        clock: 経過時間を測る時計。テストで差し替える。
    """

    def __init__(
        self,
        timeout: float = PROBE_TIMEOUT_SECONDS,
        interval: float = STARTUP_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.timeout = timeout
        self.interval = interval
        self._clock = clock

    async def probe(self, host: str, port: int) -> bool:
        """``GET /`` を送り、状態の行を読む。

        Args:
            host: 接続先のホスト名（本番環境のコンテナの名前）。
            port: 接続先のポート番号（公開アプリの環境の中のポート番号）。

        Returns:
            状態が 100〜499 なら True。500〜599、応答が無い、つながらない、時間切れなら False。
        """
        try:
            return await asyncio.wait_for(self._request(host, port), timeout=self.timeout)
        except (OSError, asyncio.TimeoutError, ValueError, asyncio.IncompleteReadError):
            return False

    async def _request(self, host: str, port: int) -> bool:
        reader, writer = await asyncio.open_connection(host, port)
        try:
            writer.write(f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode("ascii"))
            await writer.drain()
            line = await reader.readline()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
        parts = line.decode("latin-1").split()
        if len(parts) < 2 or not parts[0].startswith("HTTP/") or not parts[1].isdigit():
            return False
        return 100 <= int(parts[1]) <= 499

    async def probe_all(self, targets: Sequence[tuple[str, int]]) -> list[bool]:
        """複数の公開アプリへ同時に接続を試す。

        Args:
            targets: 接続先（ホスト名とポート番号）の一覧。

        Returns:
            接続先ごとの成否。
        """
        return list(await asyncio.gather(*(self.probe(host, port) for host, port in targets)))

    async def _wait_for_startup(self, targets: Sequence[tuple[str, int]], wait_seconds: float) -> bool:
        remaining = list(dict.fromkeys(targets))
        deadline = self._clock() + wait_seconds
        while True:
            results = await self.probe_all(remaining)
            remaining = [target for target, ok in zip(remaining, results) if not ok]
            if not remaining:
                return True
            if self._clock() + self.interval > deadline:
                return False
            await asyncio.sleep(self.interval)

    def wait_for_startup(self, targets: Sequence[tuple[str, int]], wait_seconds: float) -> bool:
        """起動を待つ時間のあいだ、間隔をあけて公開アプリのすべてへ接続を試す。別スレッドから呼ぶ。

        どの公開アプリも 1 回ずつ成功した時点で起動したとする。

        Args:
            targets: 接続先（ホスト名とポート番号）の一覧。
            wait_seconds: 起動を待つ秒数。

        Returns:
            起動したら True。時間が過ぎたら False。
        """
        return asyncio.run(self._wait_for_startup(targets, wait_seconds))
