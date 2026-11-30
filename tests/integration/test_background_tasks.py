"""基盤の lifespan で始める本番の調査の中継と監視の処理の結合テスト。"""

import socket

from fastapi.testclient import TestClient

from applab.main import create_app


def can_connect(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        try:
            sock.connect(("127.0.0.1", port))
            return True
        except OSError:
            return False


def test_lifespanの中で中継のポートが開き止めると閉じる(platform):
    services = platform.services
    app = create_app(services=services)
    with TestClient(app) as client:
        port = services.relay.port
        assert port != 0
        assert can_connect(port)
        assert services.monitor._task is not None
        assert services.notifier._loop is not None
        assert client.get("/api/announcements").status_code in (200, 401)
    assert not can_connect(port)
    assert services.monitor._task is None
    assert services.notifier._loop is None


def test_中継は合言葉の無い要求を断る(platform):
    services = platform.services
    app = create_app(services=services)
    with TestClient(app):
        with socket.create_connection(("127.0.0.1", services.relay.port), timeout=5) as sock:
            sock.sendall(b"GET /_ping HTTP/1.1\r\nHost: applab\r\n\r\n")
            data = sock.recv(4096)
    assert data.startswith(b"HTTP/1.1 401")
    assert "環境の合言葉が違います".encode() in data


def test_起動時の整合で本番環境の整合も行う(platform):
    calls = []
    platform.services.productions.reconcile_productions_on_startup = lambda: calls.append("productions")
    app = create_app(services=platform.services)
    with TestClient(app):
        pass
    assert calls == ["productions"]
