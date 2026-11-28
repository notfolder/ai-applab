"""NAS のマウントの検証の単体テスト。"""

import pytest

from applab.errors import DomainError
from applab.services.nas_mounts import NasMountService

OUTSIDE = "アプリ用フォルダの外は指定できません"
BAD_TARGET = "マウント先は /mnt/nas/ の下にしてください"
validate = NasMountService.validate_nas_mount


@pytest.mark.parametrize(
    ("nas_path", "target_path"),
    [
        ("team", "/mnt/nas/team"),
        ("team/data/2026", "/mnt/nas/team/data"),
        ("チーム/資料", "/mnt/nas/docs"),
        ("a b", "/mnt/nas/a.b_c-d"),
        ("x" * 200, "/mnt/nas/" + "y" * 191),
        ("...", "/mnt/nas/dots"),
        ("a..b/c.d", "/mnt/nas/a..b"),
    ],
)
def test_検証を通る指定(nas_path, target_path):
    assert validate(nas_path, target_path) == (nas_path, target_path)


@pytest.mark.parametrize(
    "nas_path",
    [
        "/team",
        "/",
        "..",
        ".",
        "../other",
        "team/..",
        "team/../../secret",
        "team/./data",
        "./team",
        "",
        "x" * 201,
        None,
        123,
        ["team"],
    ],
)
def test_NAS側のフォルダがアプリ用フォルダの外を指しうるなら断る(nas_path):
    with pytest.raises(DomainError) as caught:
        validate(nas_path, "/mnt/nas/team")
    assert (caught.value.status, caught.value.message) == (400, OUTSIDE)


@pytest.mark.parametrize(
    "target_path",
    [
        "/mnt/other/team",
        "/mnt/nas",
        "/mnt/nas/",
        "/mnt/nasx/team",
        "mnt/nas/team",
        "/workspace/team",
        "/",
        "/mnt/nas/../../etc",
        "/mnt/nas/team/..",
        "/mnt/nas/te am",
        "/mnt/nas/チーム",
        "/mnt/nas/team;rm",
        "/mnt/nas/team$HOME",
        "/mnt/nas/team\n",
        "/mnt/nas/" + "y" * 192,
        "",
        None,
        123,
    ],
)
def test_マウント先がmnt_nasの下でないか使えない文字を含むなら断る(target_path):
    with pytest.raises(DomainError) as caught:
        validate("team", target_path)
    assert (caught.value.status, caught.value.message) == (400, BAD_TARGET)


def test_マウント先の長さは200文字まで():
    assert validate("team", "/mnt/nas/" + "y" * 191)[1] == "/mnt/nas/" + "y" * 191
    with pytest.raises(DomainError):
        validate("team", "/mnt/nas/" + "y" * 192)


def test_登録済みのマウントの一覧は登録した順(platform):
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner)
    service = platform.services.nas_mounts
    assert service.list_mounts(environment_id) == []
    service.add_mount(environment_id, "team/b", "/mnt/nas/b", True)
    service.add_mount(environment_id, "team/a", "/mnt/nas/a", False)
    assert service.list_mounts(environment_id) == [
        {"nas_path": "team/b", "target_path": "/mnt/nas/b", "read_only": True},
        {"nas_path": "team/a", "target_path": "/mnt/nas/a", "read_only": False},
    ]


def test_追加を断ったときはマウントを記録せず環境も作り直さない(platform):
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner)
    created = platform.docker.names().count("create_container")
    with pytest.raises(DomainError):
        platform.services.nas_mounts.add_mount(environment_id, "../secret", "/mnt/nas/secret", False)
    with pytest.raises(DomainError):
        platform.services.nas_mounts.add_mount(environment_id, "team", "/etc", False)
    assert platform.services.nas_mounts.list_mounts(environment_id) == []
    assert platform.docker.names().count("create_container") == created
    assert platform.row(environment_id)["state"] == "running"


def test_環境が稼働中でなければマウントを記録しない(platform):
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner)
    platform.services.environments.stop_environment(owner, environment_id)
    with pytest.raises(DomainError) as caught:
        platform.services.nas_mounts.add_mount(environment_id, "team", "/mnt/nas/team", False)
    assert caught.value.status == 409
    assert platform.services.nas_mounts.list_mounts(environment_id) == []
