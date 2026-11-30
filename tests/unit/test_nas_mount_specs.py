"""環境と本番環境で共通の、NAS のマウントの指定の用意の単体テスト。NAS の連携ライブラリを代役にする。"""

from nas_volume_client import NasError

from applab.services.nas_mount_specs import prepare_nas_mount_specs
from conftest import FakeNas

MOUNTS = [(1, "team", "/mnt/nas/team", True), (2, "shared/docs", "/mnt/nas/docs", False)]


def name(mount_id):
    return f"lab-prod-3-nas-{mount_id}"


def test_マウントごとに保存領域を作り直し接続を確かめてマウントの指定を作る():
    nas = FakeNas()
    specs, failed = prepare_nas_mount_specs(nas, True, MOUNTS, name)
    assert failed is False
    assert nas.calls[:3] == [
        ("remove_volume", "lab-prod-3-nas-1"),
        ("create_volume", "lab-prod-3-nas-1", "team"),
        ("probe_volume", "lab-prod-3-nas-1"),
    ]
    assert specs == [
        {"Type": "volume", "Source": "lab-prod-3-nas-1", "Target": "/mnt/nas/team", "ReadOnly": True},
        {"Type": "volume", "Source": "lab-prod-3-nas-2", "Target": "/mnt/nas/docs", "ReadOnly": False},
    ]


def test_接続できないマウント先は書き込みできない空のフォルダにする():
    nas = FakeNas()
    nas.reachable = False
    specs, failed = prepare_nas_mount_specs(nas, True, MOUNTS, name)
    assert failed is True
    assert specs == [
        {"Type": "tmpfs", "Target": "/mnt/nas/team", "ReadOnly": True},
        {"Type": "tmpfs", "Target": "/mnt/nas/docs", "ReadOnly": True},
    ]


def test_保存領域を作れなければ接続できないものとする():
    nas = FakeNas()
    nas.create_error = NasError("作れません")
    specs, failed = prepare_nas_mount_specs(nas, True, MOUNTS[:1], name)
    assert failed is True
    assert specs[0]["Type"] == "tmpfs"


def test_NASが設定されていなければNASに触らず接続できないものとする():
    nas = FakeNas()
    specs, failed = prepare_nas_mount_specs(nas, False, MOUNTS, name)
    assert failed is True
    assert nas.calls == []
    assert [spec["Type"] for spec in specs] == ["tmpfs", "tmpfs"]


def test_マウントが無ければ空で失敗しない():
    nas = FakeNas()
    assert prepare_nas_mount_specs(nas, True, [], name) == ([], False)
