"""Docker の連携ライブラリの単体テスト。低水準の API クライアントを代役に差し替える。"""

import pytest
from docker.errors import APIError, DockerException, NotFound
from docker_client import ContainerSpec, DockerClient, DockerError, ExecResult


class FakeApi:
    """低水準の API クライアントの代役。呼ばれたメソッドと引数を記録する。"""

    def __init__(self):
        self.calls = []
        self.errors = {}
        self.existing_networks = []
        self.container_info = {"State": {"Status": "running"}}
        self.exec_output = b"ok\n"
        self.exec_exit_code = 0
        self.exec_chunks = []

    def _enter(self, method, *args, **kwargs):
        self.calls.append((method, args, kwargs))
        error = self.errors.get(method)
        if error is not None:
            raise error

    def call(self, method):
        """そのメソッドの最後の呼び出しの引数を返す。"""
        found = [entry for entry in self.calls if entry[0] == method]
        assert found, f"{method} は呼ばれていません"
        return found[-1][1], found[-1][2]

    def called(self, method):
        return any(entry[0] == method for entry in self.calls)

    def create_host_config(self, **kwargs):
        self._enter("create_host_config", **kwargs)
        return {"host_config": kwargs}

    def create_endpoint_config(self, **kwargs):
        self._enter("create_endpoint_config", **kwargs)
        return {"endpoint": kwargs}

    def create_networking_config(self, endpoints):
        self._enter("create_networking_config", endpoints)
        return {"networking": endpoints}

    def create_container(self, **kwargs):
        self._enter("create_container", **kwargs)
        return {"Id": "container-id-1"}

    def start(self, name):
        self._enter("start", name)

    def stop(self, name, **kwargs):
        self._enter("stop", name, **kwargs)

    def remove_container(self, name, **kwargs):
        self._enter("remove_container", name, **kwargs)

    def inspect_container(self, name):
        self._enter("inspect_container", name)
        return self.container_info

    def exec_create(self, name, command, **kwargs):
        self._enter("exec_create", name, command, **kwargs)
        return {"Id": "exec-id-1"}

    def exec_start(self, exec_id, **kwargs):
        self._enter("exec_start", exec_id, **kwargs)
        if kwargs.get("stream"):
            return iter(self.exec_chunks)
        return self.exec_output

    def _url(self, path, *args):
        return "http+docker://localhost" + path.format(*args)

    def _post_json(self, url, data=None):
        self._enter("_post_json", url, data=data)
        return {"response": url}

    def _result(self, response, json=False):
        self._enter("_result", response, json=json)
        return {"Warnings": []}

    def exec_inspect(self, exec_id):
        self._enter("exec_inspect", exec_id)
        return {"ExitCode": self.exec_exit_code}

    def networks(self, names=None):
        self._enter("networks", names=names)
        return [{"Name": name} for name in self.existing_networks if name in (names or [])]

    def create_network(self, name, **kwargs):
        self._enter("create_network", name, **kwargs)

    def remove_network(self, name):
        self._enter("remove_network", name)

    def connect_container_to_network(self, container, network, **kwargs):
        self._enter("connect_container_to_network", container, network, **kwargs)

    def disconnect_container_from_network(self, container, network, **kwargs):
        self._enter("disconnect_container_from_network", container, network, **kwargs)


@pytest.fixture
def api():
    return FakeApi()


@pytest.fixture
def client(api):
    return DockerClient(api=api)


SPEC = ContainerSpec(
    image="applab-environment:latest",
    name="applab-env-1",
    environment={"APPLAB_ENV_TOKEN": "token"},
    mounts=[{"Type": "volume", "Source": "applab-workspaces", "Target": "/workspace"}],
    network="applab-envnet-1",
    privileged=True,
    mem_limit="4g",
    nano_cpus=2_000_000_000,
    restart_policy="unless-stopped",
    extra_hosts={"host.docker.internal": "host-gateway"},
    hostname="env-1",
)


def test_コンテナの作成は指定をすべて渡して識別子を返す(client, api):
    assert client.create_container(SPEC) == "container-id-1"
    _args, host = api.call("create_host_config")
    assert host["privileged"] is True
    assert host["mem_limit"] == "4g"
    assert host["nano_cpus"] == 2_000_000_000
    assert host["restart_policy"] == {"Name": "unless-stopped"}
    assert host["extra_hosts"] == {"host.docker.internal": "host-gateway"}
    assert host["mounts"] == SPEC.mounts
    assert host["network_mode"] == "applab-envnet-1"
    (endpoints,), _kwargs = api.call("create_networking_config")
    assert list(endpoints) == ["applab-envnet-1"]
    _args, created = api.call("create_container")
    assert created["image"] == "applab-environment:latest"
    assert created["name"] == "applab-env-1"
    assert created["environment"] == {"APPLAB_ENV_TOKEN": "token"}
    assert created["hostname"] == "env-1"
    assert created["host_config"] == {"host_config": host}
    assert created["networking_config"] == {"networking": endpoints}


def test_コンテナの作成は指定の無い項目を付けない(client, api):
    client.create_container(ContainerSpec(image="image", name="plain"))
    _args, host = api.call("create_host_config")
    assert host["privileged"] is False
    assert host["mem_limit"] is None
    assert host["nano_cpus"] is None
    assert host["restart_policy"] is None
    assert not host["mounts"]
    assert not host["extra_hosts"]
    assert not api.called("create_networking_config")
    assert api.call("create_container")[1]["networking_config"] is None


def test_コンテナの起動(client, api):
    client.start_container("applab-env-1")
    assert api.call("start") == (("applab-env-1",), {})


def test_コンテナの停止は待つ秒数を渡す(client, api):
    client.stop_container("applab-env-1", timeout=20)
    assert api.call("stop") == (("applab-env-1",), {"timeout": 20})


def test_コンテナの削除は強制で行う(client, api):
    client.remove_container("applab-env-1")
    args, kwargs = api.call("remove_container")
    assert args == ("applab-env-1",)
    assert kwargs["force"] is True


def test_コンテナの削除と停止は対象が無ければ何もしない(client, api):
    api.errors["remove_container"] = NotFound("no such container")
    api.errors["stop"] = NotFound("no such container")
    assert client.remove_container("applab-env-1") is None
    assert client.stop_container("applab-env-1") is None


def test_コンテナの状態の取得は状態の名前を返す(client, api):
    assert client.inspect_container("applab-env-1") == "running"
    api.container_info = {"State": {"Status": "exited"}}
    assert client.inspect_container("applab-env-1") == "exited"


def test_コンテナの状態の取得はコンテナが無ければ無いと返す(client, api):
    api.errors["inspect_container"] = NotFound("no such container")
    assert client.inspect_container("applab-env-1") is None


def test_コンテナの中でのコマンドの実行は利用者と環境変数を渡し終了コードと出力を返す(client, api):
    api.exec_output = "結果\n".encode("utf-8")
    api.exec_exit_code = 3
    result = client.exec_in_container("applab-samba", ["smbpasswd", "-a", "taro"], user="node", environment={"A": "1"})
    assert result == ExecResult(exit_code=3, output="結果\n")
    args, kwargs = api.call("exec_create")
    assert args == ("applab-samba", ["smbpasswd", "-a", "taro"])
    assert kwargs["user"] == "node"
    assert kwargs["environment"] == {"A": "1"}
    assert api.call("exec_start") == (("exec-id-1",), {})
    assert api.call("exec_inspect") == (("exec-id-1",), {})


def test_コマンドの実行は利用者と環境変数を省ける(client, api):
    result = client.exec_in_container("applab-env-1", ("cat", "/run/status"))
    assert result == ExecResult(exit_code=0, output="ok\n")
    args, kwargs = api.call("exec_create")
    assert args == ("applab-env-1", ["cat", "/run/status"])
    assert not kwargs["user"]
    assert kwargs["environment"] is None


def test_ネットワークの作成は名前とアドレスの範囲を渡す(client, api):
    client.create_network("applab-envnet-1", "10.210.0.16/28")
    args, kwargs = api.call("create_network")
    assert args == ("applab-envnet-1",)
    assert kwargs["ipam"]["Config"][0]["Subnet"] == "10.210.0.16/28"


def test_ネットワークの作成は同じ名前があれば何もしない(client, api):
    api.existing_networks = ["applab-envnet-1"]
    client.create_network("applab-envnet-1", "10.210.0.16/28")
    assert not api.called("create_network")


def test_ネットワークの作成は名前の一部が同じだけなら作る(client, api):
    api.existing_networks = ["applab-envnet-10"]
    api.networks = lambda names=None: [{"Name": "applab-envnet-10"}]
    client.create_network("applab-envnet-1", "10.210.0.16/28")
    assert api.called("create_network")


def test_ネットワークの削除(client, api):
    client.remove_network("applab-envnet-1")
    assert api.call("remove_network") == (("applab-envnet-1",), {})


def test_ネットワークの削除は対象が無ければ何もしない(client, api):
    api.errors["remove_network"] = NotFound("no such network")
    assert client.remove_network("applab-envnet-1") is None


def test_ネットワークにつなぐときに別名を指定できる(client, api):
    client.connect_network("applab-envnet-1", "applab-applab", aliases=["applab"])
    args, kwargs = api.call("connect_container_to_network")
    assert args == ("applab-applab", "applab-envnet-1")
    assert kwargs["aliases"] == ["applab"]
    client.connect_network("applab-envnet-1", "applab-caddy")
    assert not api.call("connect_container_to_network")[1]["aliases"]


def test_すでにつながっていれば何もしない(client, api):
    api.errors["connect_container_to_network"] = APIError(
        "endpoint with name applab-caddy already exists in network applab-envnet-1"
    )
    assert client.connect_network("applab-envnet-1", "applab-caddy") is None


def test_ネットワークから外す(client, api):
    client.disconnect_network("applab-envnet-1", "applab-caddy")
    args, _kwargs = api.call("disconnect_container_from_network")
    assert args == ("applab-caddy", "applab-envnet-1")


@pytest.mark.parametrize(
    "error", [NotFound("no such network"), APIError("container applab-caddy is not connected to network")]
)
def test_つながっていないか対象が無ければ外す操作は何もしない(client, api, error):
    api.errors["disconnect_container_from_network"] = error
    assert client.disconnect_network("applab-envnet-1", "applab-caddy") is None


OPERATIONS = [
    ("create_container", lambda c: c.create_container(SPEC)),
    ("start", lambda c: c.start_container("x")),
    ("stop", lambda c: c.stop_container("x")),
    ("remove_container", lambda c: c.remove_container("x")),
    ("inspect_container", lambda c: c.inspect_container("x")),
    ("exec_create", lambda c: c.exec_in_container("x", ["true"])),
    ("exec_start", lambda c: c.exec_in_container("x", ["true"])),
    ("create_network", lambda c: c.create_network("n", "10.210.0.16/28")),
    ("remove_network", lambda c: c.remove_network("n")),
    ("connect_container_to_network", lambda c: c.connect_network("n", "x")),
    ("disconnect_container_from_network", lambda c: c.disconnect_network("n", "x")),
]


@pytest.mark.parametrize(("method", "operation"), OPERATIONS)
@pytest.mark.parametrize("error", [APIError("server error"), DockerException("接続できません")])
def test_Dockerの操作の失敗は連携ライブラリの失敗として伝える(client, api, method, operation, error):
    api.errors[method] = error
    with pytest.raises(DockerError):
        operation(client)


def test_代役を渡さなければ使うときまでDockerに接続しない():
    DockerClient()
    DockerClient(base_url="unix:///var/run/none.sock")


def test_標準出力のファイルへの書き出しは逐次書いて終了コードと標準エラー出力を返す(client, api, tmp_path):
    api.exec_chunks = [(b"part-1", None), (None, b"warn: "), (b"part-2", b"slow\n"), (b"\x00\xff", None)]
    api.exec_exit_code = 0
    target = tmp_path / "incoming.tar"
    result = client.exec_to_file(
        "lab-env-1", ["git", "archive", "--format=tar", "a" * 40], str(target), user="node", workdir="/workspace"
    )
    assert target.read_bytes() == b"part-1part-2\x00\xff"
    assert result == ExecResult(exit_code=0, output="warn: slow\n")
    args, kwargs = api.call("exec_create")
    assert args == ("lab-env-1", ["git", "archive", "--format=tar", "a" * 40])
    assert kwargs["user"] == "node"
    assert kwargs["workdir"] == "/workspace"
    assert api.call("exec_start")[1] == {"stream": True, "demux": True}


def test_標準出力のファイルへの書き出しは失敗の終了コードも返す(client, api, tmp_path):
    api.exec_chunks = [(None, b"fatal: not a tree object\n")]
    api.exec_exit_code = 128
    result = client.exec_to_file("c", ["git", "archive"], str(tmp_path / "out.tar"))
    assert result.exit_code == 128
    assert "fatal" in result.output
    assert api.call("exec_create")[1]["user"] == ""


def test_標準出力のファイルへの書き出しの失敗は連携ライブラリの失敗として伝える(client, api, tmp_path):
    api.errors["exec_create"] = APIError("boom")
    with pytest.raises(DockerError):
        client.exec_to_file("c", ["true"], str(tmp_path / "out"))
    api.errors.clear()
    with pytest.raises(DockerError):
        client.exec_to_file("c", ["true"], str(tmp_path / "missing" / "out"))


def test_上限の変更はスワップを含めた上限をメモリと同じにする(client, api):
    client.update_container_resources("lab-prod-1", "3g", 2_000_000_000)
    args, kwargs = api.call("_post_json")
    assert args == ("http+docker://localhost/containers/lab-prod-1/update",)
    assert kwargs["data"] == {"Memory": 3 * 1024**3, "MemorySwap": 3 * 1024**3, "NanoCpus": 2_000_000_000}
    assert api.called("_result")


def test_上限の変更の失敗は連携ライブラリの失敗として伝える(client, api):
    api.errors["_post_json"] = APIError("Conflicting options")
    with pytest.raises(DockerError):
        client.update_container_resources("lab-prod-1", "2g", 1_000_000_000)
