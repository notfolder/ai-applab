"""NAS の連携ライブラリ。NAS のフォルダを Docker の保存領域（種類は cifs）として作り、消し、確かめる。"""

from typing import Any, Optional

import docker
from docker.errors import APIError, DockerException, NotFound


class NasError(Exception):
    """NAS の保存領域の操作に失敗したことを表す。"""


class NasVolumeClient:
    """NAS のフォルダを Docker の保存領域として扱う。部署共通アカウントは保存領域の設定にだけ入れる。"""

    def __init__(
        self,
        host: str,
        share: str,
        username: str,
        password: str,
        domain: str,
        app_folder: str,
        probe_image: str,
        owner_uid: int = 1000,
        api: Any = None,
    ) -> None:
        """NAS の接続先と Docker への接続を用意する。

        Args:
            host: NAS のホスト名かアドレス。
            share: 共有の名前。
            username: 部署共通アカウントのユーザー名。
            password: 部署共通アカウントのパスワード。
            domain: ドメインかワークグループ。無ければ空。
            app_folder: アプリ用フォルダ（共有の直下からの相対パス）。
            probe_image: 接続できるかの確認に使う使い捨てのコンテナのイメージ。
            owner_uid: マウントしたファイルの所有者にする利用者の番号。
            api: 低水準の Docker の API クライアント。テストで差し替えるときに渡す。
        """
        self._host = host
        self._share = share
        self._username = username
        self._password = password
        self._domain = domain
        self._app_folder = app_folder.strip("/")
        self._probe_image = probe_image
        self._owner_uid = owner_uid
        self._api = api

    @property
    def api(self) -> Any:
        """低水準の API クライアント。初めて使うときに接続する。"""
        if self._api is None:
            try:
                self._api = docker.APIClient()
            except DockerException as error:
                raise NasError("Docker に接続できません") from error
        return self._api

    @property
    def configured(self) -> bool:
        """NAS の接続先が設定されているかどうか。"""
        return bool(self._host and self._share)

    def create_volume(self, name: str, relative_path: str) -> None:
        """NAS のフォルダの保存領域を作る。

        Args:
            name: 保存領域の名前。
            relative_path: アプリ用フォルダからの相対パス。
        """
        parts = [self._share.strip("/")]
        if self._app_folder:
            parts.append(self._app_folder)
        parts.append(relative_path.strip("/"))
        device = "//" + self._host + "/" + "/".join(p for p in parts if p)
        options = [
            f"addr={self._host}",
            f"username={self._username}",
            f"password={self._password}",
            f"uid={self._owner_uid}",
            f"gid={self._owner_uid}",
            "file_mode=0664",
            "dir_mode=0775",
            "vers=3.0",
        ]
        if self._domain:
            options.append(f"domain={self._domain}")
        try:
            self.api.create_volume(
                name=name,
                driver="local",
                driver_opts={"type": "cifs", "device": device, "o": ",".join(options)},
            )
        except (APIError, DockerException) as error:
            # 例外の文言には認証情報が入りうるので、そのまま外へ出さない
            raise NasError("NAS の保存領域を作れませんでした") from None

    def remove_volume(self, name: str) -> None:
        """NAS のフォルダの保存領域を削除する。無ければ何もしない。

        Args:
            name: 保存領域の名前。
        """
        try:
            self.api.remove_volume(name, force=True)
        except NotFound:
            return
        except (APIError, DockerException):
            raise NasError("NAS の保存領域を削除できませんでした") from None

    def probe_volume(self, name: str) -> bool:
        """保存領域をマウントした使い捨てのコンテナを起動して、NAS のフォルダに接続できるかを確かめる。

        Args:
            name: 保存領域の名前。

        Returns:
            接続できれば True。
        """
        container_id: Optional[str] = None
        try:
            host_config = self.api.create_host_config(
                mounts=[{"Type": "volume", "Source": name, "Target": "/probe", "ReadOnly": True}],
                network_mode="none",
            )
            created = self.api.create_container(
                image=self._probe_image, entrypoint=["true"], host_config=host_config
            )
            container_id = created["Id"]
            self.api.start(container_id)
            result = self.api.wait(container_id, timeout=60)
            return int(result.get("StatusCode", 1)) == 0
        except Exception:
            return False
        finally:
            if container_id is not None:
                try:
                    self.api.remove_container(container_id, force=True)
                except Exception:
                    pass
