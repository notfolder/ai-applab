"""公開アプリへの接続の試しと起動の確認の単体テスト。テストの中で小さな HTTP サーバーを起こす。"""

import asyncio
import socket
import threading

import pytest

from applab.services.app_probe import PROBE_TIMEOUT_SECONDS, STARTUP_INTERVAL_SECONDS, AppProbe


class TinyServer:
    """決まった状態の行を返すか、黙っている小さな HTTP サーバー（別スレッドのイベントループで動く）。"""

    def __init__(self, status_line=b"HTTP/1.1 200 OK", silent=False, fail_times=0):
        self.status_line = status_line
        self.silent = silent
        self.fail_times = fail_times
        self.requests = []
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        self.ready.wait(5)

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.server = self.loop.run_until_complete(asyncio.start_server(self._handle, "127.0.0.1", 0))
        self.port = self.server.sockets[0].getsockname()[1]
        self.ready.set()
        self.loop.run_forever()

    async def _handle(self, reader, writer):
        data = await reader.readuntil(b"\r\n\r\n")
        self.requests.append(data)
        if self.silent:
            await asyncio.sleep(30)
            return
        if self.fail_times > 0:
            self.fail_times -= 1
            writer.write(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\n\r\n")
        else:
            writer.write(self.status_line + b"\r\nLocation: /login\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()

    def close(self):
        self.loop.call_soon_threadsafe(self.server.close)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)


@pytest.fixture
def servers():
    made = []

    def make(**kwargs):
        server = TinyServer(**kwargs)
        made.append(server)
        return server

    yield make
    for server in made:
        server.close()


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def probe(server_port, timeout=PROBE_TIMEOUT_SECONDS):
    return asyncio.run(AppProbe(timeout=timeout).probe("127.0.0.1", server_port))


def test_既定の打ち切りは10秒で間隔は5秒():
    assert PROBE_TIMEOUT_SECONDS == 10
    assert STARTUP_INTERVAL_SECONDS == 5


@pytest.mark.parametrize(
    "status_line,expected",
    [
        (b"HTTP/1.1 200 OK", True),
        (b"HTTP/1.1 302 Found", True),
        (b"HTTP/1.1 401 Unauthorized", True),
        (b"HTTP/1.1 403 Forbidden", True),
        (b"HTTP/1.1 499 Client Closed", True),
        (b"HTTP/1.1 500 Internal Server Error", False),
        (b"HTTP/1.1 503 Service Unavailable", False),
        (b"garbage", False),
    ],
)
def test_状態の行で成功と失敗を決める(servers, status_line, expected):
    server = servers(status_line=status_line)
    assert probe(server.port) is expected


def test_GETのスラッシュをHostとConnectionの見出しだけで送り転送先を追わない(servers):
    server = servers(status_line=b"HTTP/1.1 302 Found")
    assert probe(server.port) is True
    assert len(server.requests) == 1
    lines = server.requests[0].decode().split("\r\n")
    assert lines[0] == "GET / HTTP/1.1"
    assert lines[1] == f"Host: 127.0.0.1:{server.port}"
    assert lines[2] == "Connection: close"
    assert lines[3:] == ["", ""]


def test_応答が無ければ打ち切りの時間で失敗にする(servers):
    server = servers(silent=True)
    assert probe(server.port, timeout=0.3) is False


def test_つながらなければ失敗にする():
    assert probe(free_port()) is False


def test_名前を引けなければ失敗にする():
    assert asyncio.run(AppProbe(timeout=1).probe("no-such-host.invalid", 80)) is False


def test_複数の公開アプリへ同時に試す(servers):
    good = servers()
    bad = servers(status_line=b"HTTP/1.1 500 Error")
    results = asyncio.run(AppProbe().probe_all([("127.0.0.1", good.port), ("127.0.0.1", bad.port)]))
    assert results == [True, False]


def test_全部が1回ずつ成功したら起動した(servers):
    first = servers(fail_times=2)
    second = servers()
    checker = AppProbe(timeout=1, interval=0.05)
    assert checker.wait_for_startup([("127.0.0.1", first.port), ("127.0.0.1", second.port)], 5) is True
    # 一度成功した公開アプリには、もう試さない
    assert len(second.requests) == 1
    assert len(first.requests) == 3


def test_時間が過ぎたら起動しなかった(servers):
    server = servers(status_line=b"HTTP/1.1 503 Service Unavailable")
    checker = AppProbe(timeout=1, interval=0.05)
    assert checker.wait_for_startup([("127.0.0.1", server.port)], 0.3) is False
    assert len(server.requests) >= 2


def test_起動の確認は別スレッドから呼べる(servers):
    server = servers()
    checker = AppProbe(timeout=1, interval=0.05)
    result = {}
    thread = threading.Thread(target=lambda: result.update(ok=checker.wait_for_startup([("127.0.0.1", server.port)], 2)))
    thread.start()
    thread.join(5)
    assert result == {"ok": True}
