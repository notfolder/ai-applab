"""環境と本番環境で共通の、NAS のマウントの指定の用意。"""

from typing import Any, Callable, Sequence

from nas_volume_client import NasError, NasVolumeClient


def prepare_nas_mount_specs(
    nas: NasVolumeClient,
    nas_configured: bool,
    mounts: Sequence[tuple[int, str, str, bool]],
    volume_name: Callable[[int], str],
) -> tuple[list[dict[str, Any]], bool]:
    """NAS のマウントごとに保存領域を作り直し、接続できるかを確かめて、コンテナのマウントの指定を作る。

    接続できないマウント先は、書き込みできない空のフォルダにする。

    Args:
        nas: NAS の連携ライブラリ。
        nas_configured: NAS の接続先が設定されているか。されていなければ、どのマウントも接続できないものとする。
        mounts: NAS のマウントの一覧（マウントの番号、NAS 側のフォルダ、マウント先、読み取りだけか）。
        volume_name: マウントの番号から保存領域の名前を作る関数。

    Returns:
        コンテナのマウントの指定の一覧と、接続できないものがあったか。
    """
    specs: list[dict[str, Any]] = []
    failed = False
    for mount_id, nas_path, target_path, read_only in mounts:
        volume = volume_name(mount_id)
        connected = False
        if nas_configured:
            try:
                nas.remove_volume(volume)
                nas.create_volume(volume, nas_path)
                connected = nas.probe_volume(volume)
            except NasError:
                connected = False
        if connected:
            specs.append({"Type": "volume", "Source": volume, "Target": target_path, "ReadOnly": bool(read_only)})
        else:
            failed = True
            specs.append({"Type": "tmpfs", "Target": target_path, "ReadOnly": True})
    return specs, failed
