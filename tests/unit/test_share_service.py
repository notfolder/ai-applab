"""SMB サーバーの操作の単体テスト。共有の追加と削除、共有の権限の反映。"""

import pytest
from conftest import DockerError, ExecResult

from applab.errors import DomainError
from applab.services.shares import ShareService

SHARE_FAILED = "SMB 共有の設定に失敗しました"


@pytest.fixture
def owner(platform):
    return platform.add_user("taro")


@pytest.fixture
def env(platform, owner):
    return platform.create_environment(owner)


@pytest.fixture
def guests(platform):
    return platform.add_user("jiro"), platform.add_user("hanako")


def users_of(platform, share, parameter):
    return set(platform.docker.shares[share][parameter].split())


def test_共有の名前は持ち主のユーザー名と環境の名前をつないだもの():
    assert ShareService.share_name("taro", "dev-env") == "taro-dev-env"


def test_共有の追加は作業フォルダの場所を登録し持ち主だけが読み書きできるようにする(platform, env):
    share = platform.docker.shares["taro-dev-env"]
    assert share["path"] == f"/workspaces/{env}/app"
    assert users_of(platform, "taro-dev-env", "valid users") == {"taro"}
    assert users_of(platform, "taro-dev-env", "write list") == {"taro"}
    assert "taro" not in users_of(platform, "taro-dev-env", "read list")


def test_共有はSMBサーバーのコンテナの中でSambaの標準のコマンドで設定する(platform, env):
    commands = [entry.command for entry in platform.docker.samba_execs()]
    assert all(entry.container == "applab-samba" for entry in platform.docker.samba_execs())
    assert ["net", "conf", "addshare", "taro-dev-env"] in [command[:4] for command in commands]


def test_権限を足すと接続できる利用者と読み取りだけ_読み書きの一覧に反映する(platform, env, guests):
    shares = platform.services.shares
    result = shares.set_permission(env, "jiro", "read")
    assert [(p["username"], p["permission"], p["is_owner"]) for p in result] == [
        ("taro", "write", True),
        ("jiro", "read", False),
    ]
    shares.set_permission(env, "hanako", "write")
    assert users_of(platform, "taro-dev-env", "valid users") == {"taro", "jiro", "hanako"}
    assert users_of(platform, "taro-dev-env", "write list") == {"taro", "hanako"}
    assert users_of(platform, "taro-dev-env", "read list") == {"jiro"}


def test_権限を変えると一覧を入れ替える(platform, env, guests):
    shares = platform.services.shares
    shares.set_permission(env, "jiro", "read")
    result = shares.set_permission(env, "jiro", "write")
    assert [(p["username"], p["permission"]) for p in result] == [("taro", "write"), ("jiro", "write")]
    assert users_of(platform, "taro-dev-env", "write list") == {"taro", "jiro"}
    assert "jiro" not in users_of(platform, "taro-dev-env", "read list")


def test_権限を消すと接続できる利用者から外す(platform, env, guests):
    shares = platform.services.shares
    shares.set_permission(env, "jiro", "read")
    shares.set_permission(env, "hanako", "write")
    result = shares.remove_permission(env, "jiro")
    assert [p["username"] for p in result] == ["taro", "hanako"]
    assert users_of(platform, "taro-dev-env", "valid users") == {"taro", "hanako"}
    assert "jiro" not in users_of(platform, "taro-dev-env", "read list")


@pytest.mark.parametrize("permission", ["admin", "", None, "READ", 1])
def test_権限はreadかwriteだけ(platform, env, guests, permission):
    with pytest.raises(DomainError) as caught:
        platform.services.shares.set_permission(env, "jiro", permission)
    assert caught.value.status == 400
    assert len(platform.services.shares.list_permissions(env)) == 1


@pytest.mark.parametrize("username", ["nobody-here", "", None])
def test_登録されていないユーザー名には権限を付けられない(platform, env, username):
    with pytest.raises(DomainError) as caught:
        platform.services.shares.set_permission(env, username, "read")
    assert (caught.value.status, caught.value.message) == (400, "その利用者は登録されていません")


def test_無効な利用者には権限を付けられない(platform, owner, env, guests):
    platform.services.users.disable(owner, guests[0])
    with pytest.raises(DomainError) as caught:
        platform.services.shares.set_permission(env, "jiro", "read")
    assert (caught.value.status, caught.value.message) == (400, "その利用者は登録されていません")


def test_登録されていないユーザー名の権限は消せない(platform, env):
    with pytest.raises(DomainError) as caught:
        platform.services.shares.remove_permission(env, "nobody-here")
    assert (caught.value.status, caught.value.message) == (400, "その利用者は登録されていません")


@pytest.mark.parametrize("permission", ["read", "write"])
def test_持ち主の権限は変えられない(platform, env, permission):
    with pytest.raises(DomainError) as caught:
        platform.services.shares.set_permission(env, "taro", permission)
    assert (caught.value.status, caught.value.message) == (400, "持ち主の権限は変えられません")
    assert platform.services.shares.list_permissions(env)[0]["permission"] == "write"


def test_持ち主の権限は消せない(platform, env):
    with pytest.raises(DomainError) as caught:
        platform.services.shares.remove_permission(env, "taro")
    assert (caught.value.status, caught.value.message) == (400, "持ち主の権限は変えられません")
    assert [p["username"] for p in platform.services.shares.list_permissions(env)] == ["taro"]
    assert users_of(platform, "taro-dev-env", "valid users") == {"taro"}


@pytest.mark.parametrize(
    "failure",
    [
        lambda docker: docker.failures.__setitem__("exec_in_container", DockerError("SMB サーバーに届きません")),
        lambda docker: setattr(docker, "exec_hook", lambda _container, _command: ExecResult(1, "失敗")),
    ],
)
def test_SMBサーバーの操作に失敗したら権限の変更を取り消す(platform, env, guests, failure):
    shares = platform.services.shares
    shares.set_permission(env, "jiro", "read")
    failure(platform.docker)
    with pytest.raises(DomainError) as added:
        shares.set_permission(env, "hanako", "write")
    assert (added.value.status, added.value.message) == (500, SHARE_FAILED)
    with pytest.raises(DomainError) as changed:
        shares.set_permission(env, "jiro", "write")
    assert changed.value.message == SHARE_FAILED
    with pytest.raises(DomainError) as removed:
        shares.remove_permission(env, "jiro")
    assert removed.value.message == SHARE_FAILED
    assert [(p["username"], p["permission"]) for p in shares.list_permissions(env)] == [
        ("taro", "write"),
        ("jiro", "read"),
    ]


def test_権限は環境ごとに別(platform, owner, env, guests):
    second = platform.create_environment(owner, "second-env")
    platform.services.shares.set_permission(env, "jiro", "read")
    assert [p["username"] for p in platform.services.shares.list_permissions(second)] == ["taro"]
    assert users_of(platform, "taro-second-env", "valid users") == {"taro"}


def test_共有の削除は共有が無ければ何もしない(platform, env):
    shares = platform.services.shares
    shares.remove_share(env)
    assert "taro-dev-env" not in platform.docker.shares
    deletes = [e for e in platform.docker.samba_execs() if e.command[:3] == ["net", "conf", "delshare"]]
    shares.remove_share(env)
    assert [e for e in platform.docker.samba_execs() if e.command[:3] == ["net", "conf", "delshare"]] == deletes


def test_共有の一覧を読めなければ削除を失敗にする(platform, env):
    platform.docker.exec_hook = lambda _container, _command: ExecResult(1, "失敗")
    with pytest.raises(DomainError) as caught:
        platform.services.shares.remove_share(env)
    assert caught.value.message == SHARE_FAILED


def test_SMBサーバーに有効な利用者のOSの利用者があることを確かめる(platform, owner, guests):
    platform.services.users.disable(owner, guests[1])
    platform.docker.smb_users.clear()
    platform.services.shares.reconcile_users()
    assert set(platform.docker.smb_users) == {"taro", "jiro"}
