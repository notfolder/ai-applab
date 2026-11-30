"""Docker の生の接続の連携ライブラリの単体テスト。一時フォルダの unix ソケットを相手にする。"""

import asyncio
import os
import tempfile

import pytest
from docker_engine_socket import EngineSocketError, open_engine_socket


def short_socket_path():
    # unix ソケットの場所は 100 文字ほどまでなので、短い一時フォルダに作る
    directory = tempfile.mkdtemp(prefix="sock", dir="/tmp")
    return os.path.join(directory, "docker.sock")


def test_unixソケットに接続して読み書きできる():
    path = short_socket_path()

    async def scenario():
        async def handle(reader, writer):
            data = await reader.readline()
            writer.write(b"HTTP/1.1 200 OK\r\n\r\n" + data)
            await writer.drain()
            writer.close()

        server = await asyncio.start_unix_server(handle, path=path)
        async with server:
            reader, writer = await open_engine_socket(path)
            writer.write(b"GET /_ping HTTP/1.1\r\n")
            await writer.drain()
            response = await reader.read()
            writer.close()
            return response

    assert asyncio.run(scenario()) == b"HTTP/1.1 200 OK\r\n\r\nGET /_ping HTTP/1.1\r\n"


def test_ソケットが無ければ接続の失敗の例外にする():
    path = short_socket_path()
    with pytest.raises(EngineSocketError):
        asyncio.run(open_engine_socket(path))


def test_待ち受けていないソケットのファイルは接続の失敗の例外にする():
    path = short_socket_path()
    import socket

    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.bind(path)
    sock.close()
    with pytest.raises(EngineSocketError):
        asyncio.run(open_engine_socket(path))
