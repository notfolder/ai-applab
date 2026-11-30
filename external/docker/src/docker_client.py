"""Docker の連携ライブラリ。Docker の操作を 1 つずつメソッドにする薄い包みで、業務の処理は持たない。"""

from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

import docker
from docker.errors import APIError, DockerException, NotFound


class DockerError(Exception):
    """Docker の操作に失敗したことを表す。"""


@dataclass
class ContainerSpec:
    """コンテナの作成の指定。

    Attributes:
        image: イメージの名前。
        name: コンテナの名前。
        environment: 環境変数。
        mounts: マウントの指定（Docker Engine API の Mount の形の辞書）の一覧。
        network: つなぐネットワークの名前。
        privileged: 特権を与えるかどうか。
        mem_limit: メモリの上限（例: ``4g``）。
        nano_cpus: CPU の上限（10 億分の 1 個の単位）。
        restart_policy: 再起動の方針の名前（例: ``unless-stopped``）。
        extra_hosts: 追加のホスト名と、その指す先。
        hostname: コンテナのホスト名。
    """

    image: str
    name: str
    environment: dict[str, str] = field(default_factory=dict)
    mounts: list[dict[str, Any]] = field(default_factory=list)
    network: Optional[str] = None
    privileged: bool = False
    mem_limit: Optional[str] = None
    nano_cpus: Optional[int] = None
    restart_policy: Optional[str] = None
    extra_hosts: dict[str, str] = field(default_factory=dict)
    hostname: Optional[str] = None


@dataclass
class ExecResult:
    """コンテナの中で実行したコマンドの結果。

    Attributes:
        exit_code: 終了コード。
        output: 標準出力と標準エラー出力をつないだ文字列。
    """

    exit_code: int
    output: str


class DockerClient:
    """サーバーの Docker の操作を 1 つずつメソッドにする。"""

    def __init__(self, base_url: Optional[str] = None, api: Any = None) -> None:
        """Docker への接続を用意する。

        Args:
            base_url: Docker のソケットの URL。空なら環境の既定を使う。
            api: 低水準の API クライアント。テストで差し替えるときに渡す。
        """
        self._base_url = base_url
        self._api = api

    @property
    def api(self) -> Any:
        """低水準の API クライアント。初めて使うときに接続する。"""
        if self._api is None:
            try:
                self._api = docker.APIClient(base_url=self._base_url) if self._base_url else docker.APIClient()
            except DockerException as error:
                raise DockerError(str(error)) from error
        return self._api

    def create_container(self, spec: ContainerSpec) -> str:
        """コンテナを作る。

        Args:
            spec: コンテナの作成の指定。

        Returns:
            作ったコンテナの識別子。
        """
        try:
            host_config = self.api.create_host_config(
                mounts=spec.mounts or None,
                privileged=spec.privileged,
                mem_limit=spec.mem_limit,
                # スワップを含めた上限を同じ値にして、上限を超えた分がスワップに逃げないようにする
                memswap_limit=spec.mem_limit,
                nano_cpus=spec.nano_cpus,
                restart_policy={"Name": spec.restart_policy} if spec.restart_policy else None,
                extra_hosts=spec.extra_hosts or None,
                network_mode=spec.network,
            )
            networking_config = None
            if spec.network:
                networking_config = self.api.create_networking_config(
                    {spec.network: self.api.create_endpoint_config()}
                )
            created = self.api.create_container(
                image=spec.image,
                name=spec.name,
                environment=spec.environment,
                hostname=spec.hostname,
                host_config=host_config,
                networking_config=networking_config,
            )
            return str(created["Id"])
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def start_container(self, name: str) -> None:
        """コンテナを起動する。

        Args:
            name: コンテナの名前か識別子。
        """
        try:
            self.api.start(name)
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def stop_container(self, name: str, timeout: int = 10) -> None:
        """コンテナを停止する。無ければ何もしない。

        Args:
            name: コンテナの名前か識別子。
            timeout: 強制終了までに待つ秒数。
        """
        try:
            self.api.stop(name, timeout=timeout)
        except NotFound:
            return
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def remove_container(self, name: str) -> None:
        """コンテナを削除する。無ければ何もしない。

        Args:
            name: コンテナの名前か識別子。
        """
        try:
            self.api.remove_container(name, force=True, v=True)
        except NotFound:
            return
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def inspect_container(self, name: str) -> Optional[str]:
        """コンテナの状態を取得する。

        Args:
            name: コンテナの名前か識別子。

        Returns:
            状態の名前（動いていれば ``running``）。コンテナが無ければ None。
        """
        try:
            info = self.api.inspect_container(name)
        except NotFound:
            return None
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error
        return str(info.get("State", {}).get("Status", "unknown"))

    def exec_in_container(
        self,
        name: str,
        command: Sequence[str],
        user: Optional[str] = None,
        environment: Optional[dict[str, str]] = None,
    ) -> ExecResult:
        """コンテナの中でコマンドを実行する。

        Args:
            name: コンテナの名前か識別子。
            command: 実行するコマンドと引数。
            user: 実行する利用者。
            environment: コマンドに渡す環境変数。

        Returns:
            終了コードと出力。
        """
        try:
            created = self.api.exec_create(
                name, list(command), user=user or "", environment=environment, stdout=True, stderr=True
            )
            output = self.api.exec_start(created["Id"])
            inspected = self.api.exec_inspect(created["Id"])
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error
        text = output.decode("utf-8", errors="replace") if isinstance(output, bytes) else str(output or "")
        exit_code = inspected.get("ExitCode")
        return ExecResult(exit_code=-1 if exit_code is None else int(exit_code), output=text)

    def exec_to_file(
        self,
        name: str,
        command: Sequence[str],
        path: str,
        user: Optional[str] = None,
        workdir: Optional[str] = None,
    ) -> ExecResult:
        """コンテナの中でコマンドを実行し、標準出力のバイト列を逐次ファイルに書き出す。

        Args:
            name: コンテナの名前か識別子。
            command: 実行するコマンドと引数。
            path: 標準出力を書き出すファイルの場所（呼び出す側から見た場所）。
            user: 実行する利用者。
            workdir: コマンドを実行するフォルダ。

        Returns:
            終了コードと、標準エラー出力。
        """
        errors: list[bytes] = []
        try:
            created = self.api.exec_create(
                name, list(command), user=user or "", workdir=workdir, stdout=True, stderr=True
            )
            with open(path, "wb") as destination:
                for stdout, stderr in self.api.exec_start(created["Id"], stream=True, demux=True):
                    if stdout:
                        destination.write(stdout)
                    if stderr:
                        errors.append(stderr)
            inspected = self.api.exec_inspect(created["Id"])
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error
        except OSError as error:
            raise DockerError(f"書き出し先のファイルに書けませんでした: {error}") from error
        exit_code = inspected.get("ExitCode")
        return ExecResult(
            exit_code=-1 if exit_code is None else int(exit_code),
            output=b"".join(errors).decode("utf-8", errors="replace"),
        )

    def update_container_resources(self, name: str, mem_limit: str, nano_cpus: int) -> None:
        """動いているコンテナのまま、メモリと CPU の上限を変える。

        Args:
            name: コンテナの名前か識別子。
            mem_limit: メモリの上限（例: ``2g``）。スワップを含めた上限も同じ値にする。
            nano_cpus: CPU の上限（10 億分の 1 個の単位）。
        """
        try:
            memory = docker.utils.parse_bytes(mem_limit)
            response = self.api._post_json(
                self.api._url("/containers/{0}/update", name),
                data={"Memory": memory, "MemorySwap": memory, "NanoCpus": nano_cpus},
            )
            self.api._result(response, True)
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def create_network(self, name: str, subnet: str) -> None:
        """ネットワークを作る。同じ名前のネットワークがあれば何もしない。

        Args:
            name: ネットワークの名前。
            subnet: アドレスの範囲（例: ``10.210.0.16/28``）。
        """
        try:
            if self.api.networks(names=[name]):
                existing = [n for n in self.api.networks(names=[name]) if n.get("Name") == name]
                if existing:
                    return
            ipam = docker.types.IPAMConfig(pool_configs=[docker.types.IPAMPool(subnet=subnet)])
            self.api.create_network(name, driver="bridge", ipam=ipam)
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def remove_network(self, name: str) -> None:
        """ネットワークを削除する。無ければ何もしない。

        Args:
            name: ネットワークの名前。
        """
        try:
            self.api.remove_network(name)
        except NotFound:
            return
        except (APIError, DockerException) as error:
            raise DockerError(str(error)) from error

    def connect_network(self, network: str, container: str, aliases: Optional[Sequence[str]] = None) -> None:
        """コンテナをネットワークにつなぐ。すでにつながっていれば何もしない。

        Args:
            network: ネットワークの名前。
            container: コンテナの名前か識別子。
            aliases: そのネットワークの中での別名。
        """
        try:
            self.api.connect_container_to_network(container, network, aliases=list(aliases) if aliases else None)
        except APIError as error:
            if "already exists" in str(error):
                return
            raise DockerError(str(error)) from error
        except DockerException as error:
            raise DockerError(str(error)) from error

    def disconnect_network(self, network: str, container: str) -> None:
        """コンテナをネットワークから外す。つながっていなければ何もしない。

        Args:
            network: ネットワークの名前。
            container: コンテナの名前か識別子。
        """
        try:
            self.api.disconnect_container_from_network(container, network, force=True)
        except NotFound:
            return
        except APIError as error:
            if "is not connected" in str(error):
                return
            raise DockerError(str(error)) from error
        except DockerException as error:
            raise DockerError(str(error)) from error
