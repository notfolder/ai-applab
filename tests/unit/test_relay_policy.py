"""中継で許す操作の判定の単体テスト。"""

import pytest

from applab.services.relay import ALLOWED_OPERATIONS, RelayPolicy

policy = RelayPolicy()

ALLOWED = [
    ("GET", "/_ping", "ping", False),
    ("HEAD", "/_ping", "ping", False),
    ("GET", "/version", "version", True),
    ("GET", "/info", "info", True),
    ("GET", "/containers/json?all=1", "ps", True),
    ("GET", "/containers/app-web-1/json", "inspect", True),
    ("GET", "/images/library/busybox:latest/json", "inspect", True),
    ("GET", "/images/sha256:abc123/json", "inspect", True),
    ("GET", "/networks/app_default", "inspect", True),
    ("GET", "/volumes/app_data", "inspect", True),
    ("GET", "/containers/abc123/logs?follow=1&stdout=1", "logs", True),
    ("GET", "/containers/abc123/stats?stream=0", "stats", True),
    ("GET", "/containers/abc123/top", "top", True),
    ("GET", "/containers/abc123/changes", "diff", True),
    ("GET", "/containers/abc123/archive?path=/etc/hosts", "cp", True),
    ("HEAD", "/containers/abc123/archive?path=/etc/hosts", "cp", False),
    ("GET", "/images/json", "images", True),
    ("GET", "/networks", "network ls", True),
    ("GET", "/volumes", "volume ls", True),
    ("GET", "/system/df", "system df", True),
    ("GET", "/events?filters=x", "events", True),
    ("POST", "/containers/app-db-1/exec", "exec", True),
    ("POST", "/exec/0123abcd/start", "exec", False),
    ("POST", "/exec/0123abcd/resize?h=10&w=80", "exec", False),
    ("GET", "/exec/0123abcd/json", "exec", False),
]


def test_許す操作の表は16の種類():
    assert len({entry[0] for entry in ALLOWED_OPERATIONS}) == 16
    assert len(ALLOWED_OPERATIONS) == 24


@pytest.mark.parametrize("method,path,operation,record", ALLOWED)
def test_許す操作の表の全行(method, path, operation, record):
    decision = policy.classify_request(method, path)
    assert (decision.allowed, decision.operation, decision.record) == (True, operation, record)
    assert decision.is_exec_create is (method == "POST" and path.startswith("/containers/") and operation == "exec")


@pytest.mark.parametrize("method,path,operation,record", ALLOWED)
def test_APIの版を取り除いて判定する(method, path, operation, record):
    decision = policy.classify_request(method, "/v1.47" + path)
    assert (decision.allowed, decision.operation) == (True, operation)


@pytest.mark.parametrize(
    "method,path,name",
    [
        ("POST", "/containers/create", "create"),
        ("POST", "/v1.47/containers/create?name=x", "create"),
        ("POST", "/containers/abc/stop", "stop"),
        ("POST", "/containers/abc/start", "start"),
        ("POST", "/containers/abc/restart", "restart"),
        ("POST", "/containers/abc/kill", "kill"),
        ("POST", "/containers/abc/update", "update"),
        ("POST", "/containers/abc/attach", "attach"),
        ("DELETE", "/containers/abc", "rm"),
        ("PUT", "/containers/abc/archive?path=/tmp", "cp"),
        ("POST", "/images/create?fromImage=x", "pull"),
        ("POST", "/build", "build"),
        ("DELETE", "/images/busybox:latest", "rmi"),
        ("POST", "/networks/app_default/connect", "POST /networks/{id}/connect"),
        ("DELETE", "/volumes/app_data", "DELETE /volumes/{id}"),
        ("POST", "/networks/create", "POST /networks/create"),
        ("POST", "/volumes/prune", "POST /volumes/prune"),
        ("GET", "/swarm", "GET /swarm"),
        ("POST", "/containers/json", "POST /containers/json"),
    ],
)
def test_断る操作の名前(method, path, name):
    decision = policy.classify_request(method, path)
    assert (decision.allowed, decision.operation, decision.record) == (False, name, True)


def test_断る操作の名前は100文字で切り詰める():
    decision = policy.classify_request("GET", "/" + "x" * 300)
    assert decision.allowed is False
    assert len(decision.operation) == 100


@pytest.mark.parametrize(
    "path",
    [
        "/containers/../images/json",
        "/containers/abc/../../build/json",
        "/v1.47/containers/abc%2F..%2Fx/json",
        "/containers/a b/json",
        "/containers/abc/json/extra",
        "/v1.47/v1.47/version",
    ],
)
def test_ドットドットと使えない文字を含むパスは断る(path):
    assert policy.classify_request("GET", path).allowed is False


def test_メソッドが違えば断る():
    assert policy.classify_request("POST", "/containers/abc/logs").allowed is False
    assert policy.classify_request("DELETE", "/_ping").allowed is False


def test_APIの版の取り除き():
    assert policy.strip_version("/v1.47/containers/json?all=1") == "/containers/json"
    assert policy.strip_version("/v1/version") == "/version"
    assert policy.strip_version("/version") == "/version"
    assert policy.strip_version("/v1.47") == "/v1.47"


@pytest.mark.parametrize(
    "body,command",
    [
        (b'{"Cmd": ["ls", "-la", "/srv"]}', "ls -la /srv"),
        (b'{"Cmd": ["sh", "-c", "echo $HOME && ls"]}', "sh -c 'echo $HOME && ls'"),
        (b'{"Cmd": ["psql", "-c", "it\'s"]}', "psql -c 'it'\"'\"'s'"),
        (b'{"Cmd": ["echo", ""]}', "echo ''"),
        (b'{"AttachStdout": true}', ""),
        (b'{"Cmd": "ls"}', ""),
        (b"not json", ""),
        (b"", ""),
    ],
)
def test_execのコマンドの取り出しと引用(body, command):
    assert policy.extract_exec_command(body) == command


def test_execのコマンドは4000文字で切り詰める():
    body = ('{"Cmd": ["echo", "' + "x" * 5000 + '"]}').encode()
    assert len(policy.extract_exec_command(body)) == 4000
