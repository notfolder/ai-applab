"""Docker の生の接続の連携ライブラリ。Docker Engine API の unix ソケットへの asyncio の接続を返す。

要求と応答のバイト列をそのまま流す処理（本番の調査の中継）のための薄い包みで、業務の処理は持たない。
"""

import asyncio


class EngineSocketError(Exception):
    """Docker Engine API の口に接続できなかったことを表す。"""


async def open_engine_socket(path: str) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    """Docker Engine API の unix ソケットに接続する。

    Args:
        path: unix ソケットの場所。

    Returns:
        asyncio の読み書きの組。

    Raises:
        EngineSocketError: ソケットが無いか、つながらないとき。
    """
    try:
        return await asyncio.open_unix_connection(path)
    except (OSError, ValueError) as error:
        raise EngineSocketError(f"Docker Engine API に接続できませんでした: {type(error).__name__}") from error
