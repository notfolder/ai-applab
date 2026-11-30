"""本番の調査の中継。

環境の中の ``docker --context prod`` の要求を、基盤のポート 2375 で受け、合言葉から組になる本番環境を割り出し、
許す操作の表で判定して記録したうえで、本番環境の入れ子の Docker の中継用の unix ソケットへそのまま流す。
"""

import asyncio
import json
import logging
import re
import shlex
from dataclasses import dataclass
from typing import Any, Callable, Optional

from docker_engine_socket import EngineSocketError, open_engine_socket
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from applab.config import RELAY_PORT
from applab.database import session_scope
from applab.models import Environment, ProductionEnvironment
from applab.services.relay_records import MAX_COMMAND_LENGTH, MAX_OPERATION_LENGTH, RelayRecordStore

logger = logging.getLogger("applab.relay")

TOKEN_HEADER = "x-applab-env-token"
MAX_HEAD_BYTES = 64 * 1024
MAX_BODY_BYTES = 64 * 1024
HEAD_TIMEOUT_SECONDS = 30
STOPPED_STATES = ("stopped", "creating", "error")
REFUSED_MESSAGE = "この操作は本番の調査の中継では使えません。applab で頼んでください"
TOKEN_MESSAGE = "環境の合言葉が違います"
NOT_FOUND_MESSAGE = "本番環境はありません"
STOPPED_MESSAGE = "本番環境は停止中です"
UNREACHABLE_MESSAGE = "Docker を起動できませんでした"
RECORD_FAILED_MESSAGE = "エラーが発生しました"
BAD_REQUEST_MESSAGE = "要求の形が正しくありません"

NAME = r"[A-Za-z0-9_.:@-]+"
IMAGE_NAME = r"[A-Za-z0-9_.:@/-]+"
VERSION_PREFIX = re.compile(r"^/v\d+(\.\d+)?(?=/)")

# 中継で許す操作の表（API の版を取り除いたパス）。操作の種類の名前、メソッド、パスの正規表現、記録するか
ALLOWED_OPERATIONS: tuple[tuple[str, str, str, bool], ...] = (
    ("ping", "GET", r"/_ping", False),
    ("ping", "HEAD", r"/_ping", False),
    ("version", "GET", r"/version", True),
    ("info", "GET", r"/info", True),
    ("ps", "GET", r"/containers/json", True),
    ("inspect", "GET", rf"/containers/{NAME}/json", True),
    ("inspect", "GET", rf"/images/{IMAGE_NAME}/json", True),
    ("inspect", "GET", rf"/networks/{NAME}", True),
    ("inspect", "GET", rf"/volumes/{NAME}", True),
    ("logs", "GET", rf"/containers/{NAME}/logs", True),
    ("stats", "GET", rf"/containers/{NAME}/stats", True),
    ("top", "GET", rf"/containers/{NAME}/top", True),
    ("diff", "GET", rf"/containers/{NAME}/changes", True),
    ("cp", "GET", rf"/containers/{NAME}/archive", True),
    ("cp", "HEAD", rf"/containers/{NAME}/archive", False),
    ("images", "GET", r"/images/json", True),
    ("network ls", "GET", r"/networks", True),
    ("volume ls", "GET", r"/volumes", True),
    ("system df", "GET", r"/system/df", True),
    ("events", "GET", r"/events", True),
    ("exec", "POST", rf"/containers/{NAME}/exec", True),
    ("exec", "POST", rf"/exec/{NAME}/start", False),
    ("exec", "POST", rf"/exec/{NAME}/resize", False),
    ("exec", "GET", rf"/exec/{NAME}/json", False),
)
_COMPILED = tuple((name, method, re.compile(pattern), record) for name, method, pattern, record in ALLOWED_OPERATIONS)
COLLECTIONS = {"containers", "images", "networks", "volumes", "exec", "plugins", "services", "nodes", "tasks",
               "secrets", "configs", "distribution", "swarm", "session"}
COLLECTION_VERBS = {"create", "json", "prune", "load", "get", "search", "push", "pull", "import"}


@dataclass(frozen=True)
class RelayDecision:
    """中継の要求の判定の結果。

    Attributes:
        allowed: 許す操作か。
        operation: 操作の種類の名前。
        record: 記録するか（断った操作は常に記録する）。
        is_exec_create: exec の作成の要求か（本文からコマンドを取り出す）。
    """

    allowed: bool
    operation: str
    record: bool
    is_exec_create: bool = False


class RelayPolicy:
    """Docker Engine API の要求のメソッドとパスを、中継で許す操作の表で判定する。"""

    @staticmethod
    def strip_version(path: str) -> str:
        """パスのクエリを除き、先頭の API の版（``/v1.数字``）を取り除く。"""
        path = path.split("?", 1)[0]
        return VERSION_PREFIX.sub("", path, count=1)

    def classify_request(self, method: str, raw_path: str) -> RelayDecision:
        """要求を判定し、操作の種類の名前と、記録するかを決める。

        パスの区切りの中の名前は ``[A-Za-z0-9_.:@/-]`` だけを許し、``..`` を含むパスは許さない操作として扱う。

        Args:
            method: HTTP のメソッド。
            raw_path: 要求のパス（クエリと API の版を含んでよい）。

        Returns:
            判定の結果。
        """
        method = method.upper()
        path = self.strip_version(raw_path)
        if ".." not in path:
            for name, allowed_method, pattern, record in _COMPILED:
                if method == allowed_method and pattern.fullmatch(path):
                    return RelayDecision(True, name, record, is_exec_create=(name == "exec" and path.startswith("/containers/")))
        return RelayDecision(False, self.refused_name(method, path), True)

    @staticmethod
    def refused_name(method: str, path: str) -> str:
        """断った操作の種類の名前を付ける。"""
        parts = [part for part in path.split("/") if part]
        if method == "POST" and parts == ["containers", "create"]:
            return "create"
        if method == "POST" and len(parts) == 3 and parts[0] == "containers":
            return parts[2][:MAX_OPERATION_LENGTH]
        if method == "DELETE" and len(parts) == 2 and parts[0] == "containers":
            return "rm"
        if method == "PUT" and len(parts) == 3 and parts[0] == "containers" and parts[2] == "archive":
            return "cp"
        if method == "POST" and parts == ["images", "create"]:
            return "pull"
        if method == "POST" and parts == ["build"]:
            return "build"
        if method == "DELETE" and len(parts) >= 2 and parts[0] == "images":
            return "rmi"
        replaced = []
        previous = ""
        for part in parts:
            if previous in COLLECTIONS and part not in COLLECTION_VERBS:
                replaced.append("{id}")
            else:
                replaced.append(part)
            previous = part
        return f"{method} /{'/'.join(replaced)}"[:MAX_OPERATION_LENGTH]

    @staticmethod
    def extract_exec_command(body: bytes) -> str:
        """exec の作成の本文の JSON から ``Cmd`` を取り出し、POSIX のシェルの書き方で引用してつなぐ。

        4000 文字で切り詰める。``Cmd`` が無いか読めなければ空の文字列。
        """
        try:
            payload = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, ValueError):
            return ""
        command = payload.get("Cmd") if isinstance(payload, dict) else None
        if not isinstance(command, list) or not all(isinstance(part, str) for part in command):
            return ""
        return shlex.join(command)[:MAX_COMMAND_LENGTH]


@dataclass
class _Head:
    method: str
    path: str
    version: str
    headers: list[tuple[str, str]]

    def get(self, name: str) -> Optional[str]:
        for key, value in self.headers:
            if key.lower() == name:
                return value
        return None


def _parse_head(data: bytes) -> Optional[_Head]:
    try:
        text = data.decode("latin-1")
    except UnicodeDecodeError:
        return None
    lines = text.split("\r\n")
    request = lines[0].split(" ")
    if len(request) != 3 or not request[2].startswith("HTTP/"):
        return None
    headers = []
    for line in lines[1:]:
        if not line:
            continue
        if ":" not in line:
            return None
        key, value = line.split(":", 1)
        headers.append((key.strip(), value.strip()))
    return _Head(request[0], request[1], request[2], headers)


def _reason(status: int) -> str:
    return {400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 409: "Conflict",
            500: "Internal Server Error", 502: "Bad Gateway"}.get(status, "Error")


class RelayServer:
    """中継のポートで要求を受け、判定と記録のあと入れ子の Docker へそのまま流す。

    Args:
        sessions: セッションを作る関数。
        policy: 中継で許す操作の判定。
        records: 中継の記録。
        socket_path_of: 本番環境の番号から、入れ子の Docker の中継用の unix ソケットの場所を返す関数。
        open_socket: unix ソケットに接続する関数（Docker の生の接続の連携ライブラリ）。テストで差し替える。
        host: 待ち受けるアドレス。
        port: 待ち受けるポート。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        policy: RelayPolicy,
        records: RelayRecordStore,
        socket_path_of: Callable[[int], str],
        open_socket: Callable[[str], Any] = open_engine_socket,
        host: str = "0.0.0.0",
        port: int = RELAY_PORT,
    ) -> None:
        self._sessions = sessions
        self._policy = policy
        self._records = records
        self._socket_path_of = socket_path_of
        self._open_socket = open_socket
        self._host = host
        self.port = port
        self._server: Optional[asyncio.base_events.Server] = None

    async def start(self) -> None:
        """中継のサーバーを始める。"""
        self._server = await asyncio.start_server(self.handle_connection, self._host, self.port, limit=MAX_HEAD_BYTES)
        sockets = self._server.sockets or []
        if sockets:
            self.port = sockets[0].getsockname()[1]
        logger.info("本番の調査の中継を始めました（ポート %d）", self.port)

    async def stop(self) -> None:
        """中継のサーバーを閉じる。"""
        if self._server is not None:
            self._server.close()
            try:
                await asyncio.wait_for(self._server.wait_closed(), timeout=5)
            except asyncio.TimeoutError:
                pass
            self._server = None
            logger.info("本番の調査の中継を止めました")

    # ---- 接続の処理 ----

    async def handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """1 つの接続で 1 つの要求を扱う。応答を返したら接続を閉じる。"""
        upstream: Optional[asyncio.StreamWriter] = None
        try:
            upstream = await self._handle(reader, writer)
        except Exception as error:  # 接続ごとの想定していないエラーで中継を止めない
            logger.error("中継の要求を処理できませんでした: %s", type(error).__name__)
        finally:
            for stream in (upstream, writer):
                if stream is not None:
                    stream.close()
                    try:
                        await stream.wait_closed()
                    except (OSError, ConnectionError):
                        pass

    async def _respond(self, writer: asyncio.StreamWriter, status: int, message: str) -> None:
        body = json.dumps({"message": message}, ensure_ascii=False).encode("utf-8")
        writer.write(
            (
                f"HTTP/1.1 {status} {_reason(status)}\r\nContent-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
            ).encode("ascii")
            + body
        )
        try:
            await writer.drain()
        except (OSError, ConnectionError):
            pass

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> Optional[asyncio.StreamWriter]:
        # 1. 要求の頭を空の行まで読む（最大 64KB、30 秒）
        try:
            raw_head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=HEAD_TIMEOUT_SECONDS)
        except (asyncio.LimitOverrunError, asyncio.IncompleteReadError, asyncio.TimeoutError, ValueError):
            await self._respond(writer, 400, BAD_REQUEST_MESSAGE)
            return None
        head = _parse_head(raw_head[:-4])
        if head is None:
            await self._respond(writer, 400, BAD_REQUEST_MESSAGE)
            return None
        # 2. 合言葉から環境を探し、持ち主が有効であることを確かめる / 3. 本番環境とその状態
        token = head.get(TOKEN_HEADER) or ""
        found = await asyncio.to_thread(self._find_production, token)
        if found == "token":
            logger.info("中継で合言葉の違う要求を断りました")
            await self._respond(writer, 401, TOKEN_MESSAGE)
            return None
        if found == "none":
            await self._respond(writer, 404, NOT_FOUND_MESSAGE)
            return None
        if found == "stopped":
            await self._respond(writer, 409, STOPPED_MESSAGE)
            return None
        production_id = int(found)
        # 4. 許す操作の表で判定する
        decision = self._policy.classify_request(head.method, head.path)
        chunked = "chunked" in (head.get("transfer-encoding") or "").lower()
        if not decision.allowed or chunked:
            try:
                await asyncio.to_thread(self._records.record, production_id, decision.operation, None, True)
            except Exception as error:
                logger.error("中継の記録を書けませんでした: %s", type(error).__name__)
            await self._respond(writer, 403, REFUSED_MESSAGE)
            return None
        # 5. 本文を Content-Length の分だけ読む（最大 64KB）
        body = b""
        length_text = head.get("content-length")
        if length_text:
            if not length_text.isdigit() or int(length_text) > MAX_BODY_BYTES:
                await self._respond(writer, 400, BAD_REQUEST_MESSAGE)
                return None
            try:
                body = await asyncio.wait_for(reader.readexactly(int(length_text)), timeout=HEAD_TIMEOUT_SECONDS)
            except (asyncio.IncompleteReadError, asyncio.TimeoutError):
                await self._respond(writer, 400, BAD_REQUEST_MESSAGE)
                return None
        # 6. exec の作成ならコマンドを取り出す / 7. 記録する
        command = self._policy.extract_exec_command(body) if decision.is_exec_create else None
        if decision.record:
            try:
                await asyncio.to_thread(self._records.record, production_id, decision.operation, command, False)
            except Exception as error:
                logger.error("中継の記録を書けませんでした: %s", type(error).__name__)
                await self._respond(writer, 500, RECORD_FAILED_MESSAGE)
                return None
        # 8. 入れ子の Docker の中継用の unix ソケットに接続する
        try:
            upstream_reader, upstream_writer = await self._open_socket(self._socket_path_of(production_id))
        except EngineSocketError:
            logger.error("本番環境 %d の入れ子の Docker に届きませんでした", production_id)
            await self._respond(writer, 502, UNREACHABLE_MESSAGE)
            return None
        # 9. 要求の頭を送る（合言葉のヘッダーを取り除き、通信の切り替えでなければ Connection: close にする）
        upgrade = head.get("upgrade") is not None
        lines = [f"{head.method} {head.path} {head.version}"]
        for key, value in head.headers:
            lower = key.lower()
            if lower == TOKEN_HEADER or (lower == "connection" and not upgrade):
                continue
            lines.append(f"{key}: {value}")
        if not upgrade:
            lines.append("Connection: close")
        upstream_writer.write(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + body)
        await upstream_writer.drain()
        # 10. 応答の頭を読み、101 なら両方向に、それ以外は相手が閉じるまで流す
        try:
            response_head = await upstream_reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            await self._respond(writer, 502, UNREACHABLE_MESSAGE)
            return upstream_writer
        writer.write(response_head)
        await writer.drain()
        status_line = response_head.split(b"\r\n", 1)[0].split(b" ")
        if len(status_line) >= 2 and status_line[1] == b"101":
            await self._pipe_both(reader, writer, upstream_reader, upstream_writer)
        else:
            await self._pipe_response(reader, writer, upstream_reader)
        return upstream_writer

    def _find_production(self, token: str) -> str:
        """合言葉から本番環境を割り出す。``token``、``none``、``stopped``、または本番環境の番号を返す。"""
        if not token:
            return "token"
        with session_scope(self._sessions) as db:
            environment = db.scalar(select(Environment).where(Environment.internal_token == token))
            if environment is None or not environment.owner.is_active:
                return "token"
            production = db.scalar(
                select(ProductionEnvironment).where(ProductionEnvironment.environment_id == environment.id)
            )
            if production is None:
                return "none"
            if production.state in STOPPED_STATES:
                return "stopped"
            return str(production.id)

    @staticmethod
    async def _copy(source: asyncio.StreamReader, destination: asyncio.StreamWriter) -> None:
        while True:
            chunk = await source.read(65536)
            if not chunk:
                return
            destination.write(chunk)
            await destination.drain()

    async def _pipe_response(
        self, client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter, upstream: asyncio.StreamReader
    ) -> None:
        """応答の本文を、入れ子の Docker が閉じるまで流す。利用者の側が閉じたら止める。"""
        forward = asyncio.create_task(self._copy(upstream, client_writer))
        watch = asyncio.create_task(client_reader.read())
        try:
            # 利用者の側が閉じたら（docker logs -f の中断など）、流すのを止める
            await asyncio.wait({forward, watch}, return_when=asyncio.FIRST_COMPLETED)
        except (OSError, ConnectionError):
            pass
        finally:
            for task in (forward, watch):
                if not task.done():
                    task.cancel()
            await asyncio.gather(forward, watch, return_exceptions=True)

    async def _pipe_both(
        self,
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
        upstream_reader: asyncio.StreamReader,
        upstream_writer: asyncio.StreamWriter,
    ) -> None:
        """通信の切り替えのあと、両方向のバイト列をそのまま流す。

        利用者の側の送信が終わったら入れ子の Docker の側の送信を閉じ、入れ子の Docker の側が閉じるまで流す。
        """

        async def client_to_upstream() -> None:
            try:
                await self._copy(client_reader, upstream_writer)
                if upstream_writer.can_write_eof():
                    upstream_writer.write_eof()
            except (OSError, ConnectionError):
                pass

        upward = asyncio.create_task(client_to_upstream())
        try:
            await self._copy(upstream_reader, client_writer)
        except (OSError, ConnectionError):
            pass
        finally:
            if not upward.done():
                upward.cancel()
            await asyncio.gather(upward, return_exceptions=True)
