"""本番環境の資源の用意と片付け。

本番環境 1 つ分の Docker の資源（フォルダ、ネットワーク、コンテナ）を作り、変え、消す。
"""

import logging
import os
import shutil
import time
from typing import Any, Callable, Sequence

from docker_client import ContainerSpec, DockerClient, DockerError
from nas_volume_client import NasError, NasVolumeClient
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from applab.config import Settings
from applab.database import session_scope
from applab.models import ProductionEnvironment
from applab.services.nas_mount_specs import prepare_nas_mount_specs

logger = logging.getLogger("applab.production_provisioner")

CREATE_FAILED = "本番環境を作れませんでした"
DOCKER_STATUS_FILE = "/run/applab/docker-status"
DOCKER_STATUS_WAIT_SECONDS = 60
DOCKER_STATUS_INTERVAL_SECONDS = 2
STOP_WAIT_SECONDS = 30
STORAGE_FOLDERS = ("docker", "app", "env", "relay")


class ProvisioningFailed(Exception):
    """本番環境のネットワークかコンテナを用意できなかったことを表す。"""


class ProductionProvisioner:
    """本番環境 1 つ分の Docker の資源を作り、変え、消す。

    Args:
        sessions: セッションを作る関数。
        settings: 基盤の設定。
        docker: Docker の連携ライブラリ。
        nas: NAS の連携ライブラリ。
        sleep: 待つ関数。テストで差し替える。
        clock: 経過時間を測る時計。テストで差し替える。
    """

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        docker: DockerClient,
        nas: NasVolumeClient,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._docker = docker
        self._nas = nas
        self._sleep = sleep
        self._clock = clock

    # ---- 場所と名前 ----

    def production_dir(self, production_id: int) -> str:
        """本番環境の保存領域の中の、その本番環境のフォルダ（基盤から見た場所）。"""
        return os.path.join(self._settings.prod_state_dir, str(production_id))

    def relay_socket(self, production_id: int) -> str:
        """入れ子の Docker が中継のために待ち受ける unix ソケットの場所（基盤から見た場所）。"""
        return os.path.join(self.production_dir(production_id), "relay", "docker.sock")

    def connect_core(self, production_id: int) -> None:
        """Caddy と基盤を、本番環境専用のネットワークにつなぐ。すでにつながっていれば何もしない。"""
        network = self._settings.production_network(production_id)
        self._docker.connect_network(network, self._settings.container_name("caddy"))
        self._docker.connect_network(network, self._settings.container_name("applab"))

    # ---- 用意の実行 ----

    def run_provisioning(self, production_id: int, first: bool, obsolete_volumes: Sequence[str] = ()) -> bool:
        """本番環境の用意を実行する（作成、再開、NAS のマウントによる作り直しに共通）。

        初回の作成では、保存領域にフォルダと空の ``.env`` を作り、ネットワークを作って Caddy と基盤をつなぐ。
        それ以外では古いコンテナを消す。NAS のマウントの指定を用意してコンテナを作って起動し、
        入れ子の Docker の起動の結果を読んで、NAS と Docker の警告を書く。
        初回の作成では、続けて状態を稼働中（失敗したらエラー）にし、実行中の操作を空にする。

        Args:
            production_id: 本番環境の番号。
            first: 初回の作成なら True。再開と作り直しなら False。
            obsolete_volumes: 古いコンテナを消したあとに消す、使わなくなった NAS の保存領域の名前。

        Returns:
            コンテナを起動できたら True。
        """
        try:
            warnings = self._provision(production_id, first, obsolete_volumes)
        except Exception as error:  # 想定していないエラーでも、作成中のまま残さない
            logger.error("本番環境 %d の用意に失敗しました: %s", production_id, type(error).__name__)
            if first:
                self._update(production_id, state="error", error_message=CREATE_FAILED, busy_operation=None)
            return False
        if first:
            self._update(production_id, state="running", error_message=None, busy_operation=None, **warnings)
            logger.info("本番環境 %d を作りました", production_id)
        else:
            self._update(production_id, **warnings)
        return True

    def _update(self, production_id: int, **values: Any) -> None:
        with session_scope(self._sessions) as db:
            db.execute(update(ProductionEnvironment).where(ProductionEnvironment.id == production_id).values(**values))

    def _provision(self, production_id: int, first: bool, obsolete_volumes: Sequence[str]) -> dict[str, bool]:
        settings = self._settings
        with session_scope(self._sessions) as db:
            production = db.get(ProductionEnvironment, production_id)
            if production is None:
                raise ProvisioningFailed("本番環境がありません")
            subnet_index = production.subnet_index
            mounts = [(m.id, m.nas_path, m.target_path, m.read_only) for m in production.nas_mounts]
        container = settings.production_container(production_id)
        network = settings.production_network(production_id)
        if first:
            self.prepare_storage(production_id)
        try:
            if not first:
                self._docker.remove_container(container)
            self._docker.create_network(network, settings.prod_subnet_for(subnet_index))
            self.connect_core(production_id)
        except DockerError as error:
            raise ProvisioningFailed("ネットワークを用意できませんでした") from error
        for volume in obsolete_volumes:
            try:
                self._nas.remove_volume(volume)
            except NasError:
                logger.error("使わなくなった NAS の保存領域を消せませんでした")
        nas_specs, nas_failed = prepare_nas_mount_specs(
            self._nas,
            settings.nas_configured,
            mounts,
            lambda mount_id: settings.production_nas_volume(production_id, mount_id),
        )
        spec = self.build_container_spec(production_id, nas_specs)
        try:
            self._docker.create_container(spec)
            self._docker.start_container(container)
        except DockerError as error:
            raise ProvisioningFailed("コンテナを起動できませんでした") from error
        docker_failed = not self.nested_docker_started(production_id)
        if docker_failed:
            logger.error("本番環境 %d の入れ子の Docker を起動できませんでした", production_id)
        if nas_failed:
            logger.error("本番環境 %d の NAS に接続できませんでした", production_id)
        return {"warning_nas": nas_failed, "warning_docker": docker_failed}

    def prepare_storage(self, production_id: int) -> None:
        """本番環境の保存領域に、docker、app、env、relay のフォルダと空の ``.env`` を作る。"""
        base = self.production_dir(production_id)
        for name in STORAGE_FOLDERS:
            os.makedirs(os.path.join(base, name), exist_ok=True)
        env_file = os.path.join(base, "env", ".env")
        if not os.path.exists(env_file):
            with open(env_file, "w", encoding="utf-8"):
                pass
            os.chmod(env_file, 0o600)

    def build_container_spec(self, production_id: int, nas_mounts: Sequence[dict[str, Any]] = ()) -> ContainerSpec:
        """本番環境のコンテナの指定を組み立てる。

        特権を与え、サーバーの Docker のソケットは渡さない。メモリ（スワップを含めた上限も同じ値）と CPU の上限は
        本番環境の行の値。マウントは本番環境のフォルダの中の 4 つと NAS のマウント。環境変数は本番環境専用の
        ネットワークのアドレスの範囲だけで、合言葉、接続設定、メールの設定、NAS の部署共通アカウントは渡さない。

        Args:
            production_id: 本番環境の番号。
            nas_mounts: NAS のマウントの指定。

        Returns:
            コンテナの作成の指定。
        """
        settings = self._settings
        with session_scope(self._sessions) as db:
            row = db.get(ProductionEnvironment, production_id)
            if row is None:
                raise ProvisioningFailed("本番環境がありません")
            subnet = settings.prod_subnet_for(row.subnet_index)
            memory_gb = row.memory_gb
            cpus = row.cpus

        def volume(subpath: str, target: str, read_only: bool) -> dict[str, Any]:
            return {
                "Type": "volume",
                "Source": settings.prod_state_volume,
                "Target": target,
                "ReadOnly": read_only,
                "VolumeOptions": {"Subpath": f"{production_id}/{subpath}"},
            }

        mounts = [
            volume("docker", "/var/lib/docker", False),
            volume("app", "/srv/applab/app", True),
            volume("env", "/srv/applab/env", True),
            volume("relay", "/run/applab-relay", False),
        ]
        mounts.extend(nas_mounts)
        return ContainerSpec(
            image=settings.production_image,
            name=settings.production_container(production_id),
            environment={"APPLAB_ENV_SUBNET": subnet},
            mounts=mounts,
            network=settings.production_network(production_id),
            privileged=True,
            mem_limit=f"{memory_gb}g",
            nano_cpus=cpus * 1_000_000_000,
            restart_policy="unless-stopped",
            hostname=f"prod-{production_id}",
        )

    def nested_docker_started(self, production_id: int) -> bool:
        """本番環境の起動スクリプトが書いた入れ子の Docker の起動の結果を読む（最長 60 秒待つ）。"""
        container = self._settings.production_container(production_id)
        deadline = self._clock() + DOCKER_STATUS_WAIT_SECONDS
        while True:
            try:
                result = self._docker.exec_in_container(container, ["cat", DOCKER_STATUS_FILE])
                if result.exit_code == 0 and result.output.strip() in ("ok", "failed"):
                    return result.output.strip() == "ok"
            except DockerError:
                pass
            if self._clock() >= deadline:
                return False
            self._sleep(DOCKER_STATUS_INTERVAL_SECONDS)

    # ---- 停止、上限、確認、片付け ----

    def stop_container(self, production_id: int) -> None:
        """本番環境のコンテナを止める（待つのは 30 秒）。コンテナ、ネットワーク、フォルダは残す。"""
        self._docker.stop_container(self._settings.production_container(production_id), timeout=STOP_WAIT_SECONDS)

    def update_limits(self, production_id: int, memory_gb: int, cpus: int) -> None:
        """動いている本番環境のコンテナのまま、メモリと CPU の上限を変える。"""
        self._docker.update_container_resources(
            self._settings.production_container(production_id), f"{memory_gb}g", cpus * 1_000_000_000
        )

    def container_running(self, production_id: int) -> bool:
        """本番環境のコンテナが動いているか。無いか確かめられなければ False。"""
        try:
            return self._docker.inspect_container(self._settings.production_container(production_id)) == "running"
        except DockerError:
            return False

    def teardown(self, production_id: int, nas_volumes: Sequence[str]) -> None:
        """本番環境の資源を消す。どの手順も、対象が無ければ何もしない。

        コンテナ、NAS のマウントの保存領域、ネットワーク（Caddy と基盤を外してから）、
        保存領域の中のその本番環境のフォルダの順に消す。

        Args:
            production_id: 本番環境の番号。
            nas_volumes: その本番環境の NAS のマウントの保存領域の名前。
        """
        settings = self._settings
        network = settings.production_network(production_id)
        self._docker.remove_container(settings.production_container(production_id))
        for volume in nas_volumes:
            self._nas.remove_volume(volume)
        self._docker.disconnect_network(network, settings.container_name("caddy"))
        self._docker.disconnect_network(network, settings.container_name("applab"))
        self._docker.remove_network(network)
        path = self.production_dir(production_id)
        if os.path.isdir(path):
            shutil.rmtree(path)


