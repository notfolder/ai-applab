"""本番の調査の中継のサーバーの単体テスト。一時フォルダの unix ソケットで模擬の Docker を動かす。"""

import asyncio
import json
import os
import tempfile
from datetime import datetime

import pytest

from applab.database import create_session_factory, engine_of, session_scope
from applab.models import Environment, ProductionEnvironment, RelayRecord, User
from applab.services.relay import RelayPolicy, RelayServer
from applab.services.relay_records import RelayRecordStore

TOKEN = "env-token-0001"


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "applab.db"))
    yield factory
    engine_of(factory).dispose()


@pytest.fixture
def production_id(sessions):
    with session_scope(sessions) as db:
        owner = User(username="taro", display_name="太郎", password_hash="h", role="user")
        db.add(owner)
        db.flush()
        environment = Environment(
            owner_id=owner.id, name="app", state="running", screen_port=21000, subnet_index=0, internal_token=TOKEN
        )
        db.add(environment)
        db.flush()
        production = ProductionEnvironment(environment_id=environment.id, state="running", memory_gb=2, cpus=1, subnet_index=0)
        db.add(production)
        db.flush()
        return production.id


@pytest.fixture
def socket_path():
    directory = tempfile.mkdtemp(prefix="relay", dir="/tmp")
    return os.path.join(directory, "docker.sock")


class FakeDockerEngine:
    """模擬の Docker。受けた要求を覚え、パスごとに決めた応答を返す。exec の開始は 101 で切り替えて折り返す。"""

    def __init__(self, path):
        self.path = path
        self.requests = []
        self.server = None

    async def start(self):
        self.server = await asyncio.start_unix_server(self._handle, path=self.path)

    async def stop(self):
        self.server.close()
        await self.server.wait_closed()

    async def _handle(self, reader, writer):
        head = await reader.readuntil(b"\r\n\r\n")
        lines = head.decode().split("\r\n")
        method, path, _ = lines[0].split(" ")
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()
        body = b""
        if headers.get("content-length"):
            body = await reader.readexactly(int(headers["content-length"]))
        self.requests.append({"method": method, "path": path, "headers": headers, "body": body})
        if path.endswith("/start"):
            writer.write(b"HTTP/1.1 101 UPGRADED\r\nContent-Type: application/vnd.docker.raw-stream\r\nConnection: Upgrade\r\nUpgrade: tcp\r\n\r\n")
            await writer.drain()
            while True:
                data = await reader.read(1024)
                if not data:
                    break
                writer.write(b"echo:" + data)
                await writer.drain()
            writer.write(b"done")
            await writer.drain()
            writer.close()
            return
        payload = json.dumps({"path": path}).encode()
        if path.endswith("/exec"):
            payload = b'{"Id":"exec0001"}'
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(payload) + payload)
        await writer.drain()
        writer.close()


async def send(port, request: bytes):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(request)
    await writer.drain()
    data = await asyncio.wait_for(reader.read(), timeout=10)
    writer.close()
    return data


def head(method, path, token=TOKEN, extra="", body=b""):
    lines = [f"{method} {path} HTTP/1.1", "Host: applab:2375", "User-Agent: Docker-Client/27"]
    if token is not None:
        lines.append(f"X-Applab-Env-Token: {token}")
    if body:
        lines.append(f"Content-Length: {len(body)}")
        lines.append("Content-Type: application/json")
    if extra:
        lines.append(extra)
    return ("\r\n".join(lines) + "\r\n\r\n").encode() + body


def status_and_body(data):
    head_part, _, body = data.partition(b"\r\n\r\n")
    status = int(head_part.split(b" ")[1])
    return status, body


def records(sessions):
    with session_scope(sessions) as db:
        return [(r.operation, r.command, r.refused) for r in db.query(RelayRecord).order_by(RelayRecord.id)]


def run(sessions, socket_path, scenario, engine=True, store=None):
    async def main():
        fake = FakeDockerEngine(socket_path)
        if engine:
            await fake.start()
        server = RelayServer(
            sessions, RelayPolicy(), store or RelayRecordStore(sessions), lambda _pid: socket_path, host="127.0.0.1", port=0
        )
        await server.start()
        try:
            return await scenario(server.port, fake)
        finally:
            await server.stop()
            if engine:
                await fake.stop()

    return asyncio.run(main())


def test_許す操作は合言葉を外してそのまま渡し記録する(sessions, socket_path, production_id):
    async def scenario(port, fake):
        data = await send(port, head("GET", "/v1.47/containers/json?all=1", extra="Connection: keep-alive"))
        return data, fake.requests

    data, requests = run(sessions, socket_path, scenario)
    status, body = status_and_body(data)
    assert status == 200
    assert json.loads(body) == {"path": "/v1.47/containers/json?all=1"}
    sent = requests[0]
    assert sent["path"] == "/v1.47/containers/json?all=1"
    assert "x-applab-env-token" not in sent["headers"]
    assert sent["headers"]["connection"] == "close"
    assert records(sessions) == [("ps", None, False)]


def test_pingとexecの続きは記録しない(sessions, socket_path, production_id):
    async def scenario(port, fake):
        await send(port, head("HEAD", "/_ping"))
        await send(port, head("GET", "/v1.47/exec/exec0001/json"))
        await send(port, head("HEAD", "/containers/c1/archive?path=/x"))
        return len(fake.requests)

    assert run(sessions, socket_path, scenario) == 3
    assert records(sessions) == []


def test_execの作成は本文を読んでコマンドを記録し開始は101のあと両方向に流す(sessions, socket_path, production_id):
    create_body = json.dumps({"Cmd": ["sh", "-c", "cat /etc/hostname && echo ok"], "AttachStdout": True}).encode()
    start_body = b'{"Detach":false,"Tty":false}'

    async def scenario(port, fake):
        created = await send(port, head("POST", "/v1.47/containers/app-web-1/exec", body=create_body))
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(head("POST", "/v1.47/exec/exec0001/start", body=start_body, extra="Connection: Upgrade\r\nUpgrade: tcp"))
        await writer.drain()
        response_head = await reader.readuntil(b"\r\n\r\n")
        writer.write(b"hello")
        await writer.drain()
        first = await asyncio.wait_for(reader.readexactly(len(b"echo:hello")), timeout=5)
        writer.write_eof()
        rest = await asyncio.wait_for(reader.read(), timeout=5)
        writer.close()
        return created, response_head, first, rest, fake.requests

    created, response_head, first, rest, requests = run(sessions, socket_path, scenario)
    assert status_and_body(created) == (200, b'{"Id":"exec0001"}')
    assert requests[0]["body"] == create_body
    assert response_head.startswith(b"HTTP/1.1 101")
    assert first == b"echo:hello"
    assert rest == b"done"
    start = requests[1]
    assert start["headers"]["connection"] == "Upgrade"
    assert start["headers"]["upgrade"] == "tcp"
    assert start["body"] == start_body
    assert records(sessions) == [("exec", "sh -c 'cat /etc/hostname && echo ok'", False)]


@pytest.mark.parametrize(
    "method,path,name",
    [
        ("POST", "/v1.47/containers/create", "create"),
        ("POST", "/v1.47/containers/app-web-1/stop", "stop"),
        ("DELETE", "/v1.47/containers/app-web-1?force=1", "rm"),
        ("PUT", "/v1.47/containers/app-web-1/archive?path=/tmp", "cp"),
        ("POST", "/v1.47/images/create?fromImage=busybox", "pull"),
        ("POST", "/v1.47/build", "build"),
        ("POST", "/v1.47/networks/app_default/connect", "POST /networks/{id}/connect"),
        ("DELETE", "/v1.47/volumes/app_data", "DELETE /volumes/{id}"),
    ],
)
def test_許さない操作は403で断り断ったことを記録して渡さない(sessions, socket_path, production_id, method, path, name):
    async def scenario(port, fake):
        return await send(port, head(method, path)), fake.requests

    data, requests = run(sessions, socket_path, scenario)
    status, body = status_and_body(data)
    assert status == 403
    assert json.loads(body) == {"message": "この操作は本番の調査の中継では使えません。applab で頼んでください"}
    assert requests == []
    assert records(sessions) == [(name, None, True)]


def test_chunkedの本文の要求は許す操作でも断る(sessions, socket_path, production_id):
    async def scenario(port, fake):
        return await send(port, head("POST", "/containers/c1/exec", extra="Transfer-Encoding: chunked") + b"0\r\n\r\n"), fake.requests

    data, requests = run(sessions, socket_path, scenario)
    assert status_and_body(data)[0] == 403
    assert requests == []


@pytest.mark.parametrize("token", [None, "", "wrong-token"])
def test_合言葉が無いか違えば401(sessions, socket_path, production_id, token):
    async def scenario(port, fake):
        return await send(port, head("GET", "/version", token=token))

    status, body = status_and_body(run(sessions, socket_path, scenario))
    assert (status, json.loads(body)) == (401, {"message": "環境の合言葉が違います"})


def test_持ち主が無効なら401(sessions, socket_path, production_id):
    with session_scope(sessions) as db:
        db.query(User).first().is_active = False

    async def scenario(port, fake):
        return await send(port, head("GET", "/version"))

    assert status_and_body(run(sessions, socket_path, scenario))[0] == 401


def test_本番環境が無ければ404(sessions, socket_path, production_id):
    with session_scope(sessions) as db:
        db.delete(db.get(ProductionEnvironment, production_id))

    async def scenario(port, fake):
        return await send(port, head("GET", "/version"))

    status, body = status_and_body(run(sessions, socket_path, scenario))
    assert (status, json.loads(body)) == (404, {"message": "本番環境はありません"})


@pytest.mark.parametrize("state", ["stopped", "creating", "error"])
def test_停止中と作成中とエラーなら409(sessions, socket_path, production_id, state):
    with session_scope(sessions) as db:
        db.get(ProductionEnvironment, production_id).state = state

    async def scenario(port, fake):
        return await send(port, head("GET", "/version"))

    status, body = status_and_body(run(sessions, socket_path, scenario))
    assert (status, json.loads(body)) == (409, {"message": "本番環境は停止中です"})


@pytest.mark.parametrize("state", ["running", "releasing", "rolling_back", "changing", "startup_failed"])
def test_ほかの状態なら中継する(sessions, socket_path, production_id, state):
    with session_scope(sessions) as db:
        db.get(ProductionEnvironment, production_id).state = state

    async def scenario(port, fake):
        return await send(port, head("GET", "/version"))

    assert status_and_body(run(sessions, socket_path, scenario))[0] == 200


def test_入れ子のDockerに届かなければ502(sessions, socket_path, production_id):
    async def scenario(port, fake):
        return await send(port, head("GET", "/version"))

    status, body = status_and_body(run(sessions, socket_path, scenario, engine=False))
    assert (status, json.loads(body)) == (502, {"message": "Docker を起動できませんでした"})


def test_記録を書けなければ500で通さない(sessions, socket_path, production_id):
    class BrokenStore(RelayRecordStore):
        def record(self, *args, **kwargs):
            raise RuntimeError("disk full")

    async def scenario(port, fake):
        return await send(port, head("GET", "/version")), fake.requests

    data, requests = run(sessions, socket_path, scenario, store=BrokenStore(sessions))
    status, body = status_and_body(data)
    assert (status, json.loads(body)) == (500, {"message": "エラーが発生しました"})
    assert requests == []


def test_要求の頭が大きすぎるか形が違えば400(sessions, socket_path, production_id):
    async def scenario(port, fake):
        too_big = b"GET /version HTTP/1.1\r\nX-Big: " + b"x" * (70 * 1024) + b"\r\n\r\n"
        first = await send(port, too_big)
        second = await send(port, b"NONSENSE\r\n\r\n")
        return first, second

    first, second = run(sessions, socket_path, scenario)
    assert status_and_body(first)[0] == 400
    assert status_and_body(second)[0] == 400


def test_中継の記録の一覧は新しい順で90日まで_古い記録は消す(sessions, production_id):
    clock = {"now": datetime(2026, 11, 30, 12, 0, 0)}
    store = RelayRecordStore(sessions, now=lambda: clock["now"])
    clock["now"] = datetime(2026, 8, 1, 0, 0, 0)
    store.record(production_id, "logs", None, False)
    clock["now"] = datetime(2026, 11, 29, 9, 0, 0)
    store.record(production_id, "exec", "ls -la", False)
    clock["now"] = datetime(2026, 11, 29, 9, 0, 1)
    store.record(production_id, "stop", None, True)
    clock["now"] = datetime(2026, 11, 30, 12, 0, 0)
    assert store.list_records(production_id) == [
        {"recorded_at": "2026-11-29 09:00:01", "operation": "stop", "command": "", "refused": True},
        {"recorded_at": "2026-11-29 09:00:00", "operation": "exec", "command": "ls -la", "refused": False},
    ]
    assert store.purge_old() == 1
    assert store.purge_old() == 0
    with session_scope(sessions) as db:
        assert db.query(RelayRecord).count() == 2


def test_中継の記録のコマンドは4000文字で切り詰める(sessions, production_id):
    store = RelayRecordStore(sessions)
    store.record(production_id, "exec", "x" * 5000, False)
    assert len(store.list_records(production_id)[0]["command"]) == 4000
