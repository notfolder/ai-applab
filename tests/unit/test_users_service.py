"""利用者の処理の単体テスト。最初の管理者の作成、登録、無効化、パスワードの変更と SMB サーバーへの反映。"""

import pytest
from conftest import ADMIN_PASSWORD, ADMIN_USERNAME, USER_PASSWORD, DockerError, ExecResult

from applab.database import session_scope
from applab.errors import DomainError
from applab.main import initialize
from applab.models import User


def stored_user(platform, username):
    from sqlalchemy import select

    with session_scope(platform.services.sessions) as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            return None
        return {column.name: getattr(user, column.name) for column in User.__table__.columns}


def samba_arguments(platform):
    """SMB サーバーの中で実行したコマンドの引数を、すべてつないだ文字列で返す。"""
    return "\n".join(" ".join(entry.command) for entry in platform.docker.samba_execs())


# ---- 最初の管理者 ----


def test_利用者が1人も居なければ設定のユーザー名とパスワードで管理者を作る(platform):
    users = platform.services.users
    assert users.ensure_initial_admin(ADMIN_USERNAME, ADMIN_PASSWORD) is True
    assert [(u["username"], u["role"], u["is_active"]) for u in users.list_users()] == [(ADMIN_USERNAME, "admin", True)]
    assert users.authenticate(ADMIN_USERNAME, ADMIN_PASSWORD)["role"] == "admin"
    assert platform.docker.smb_users[ADMIN_USERNAME] == {"password": ADMIN_PASSWORD, "enabled": True}


def test_利用者が居れば最初の管理者を作らない(platform):
    platform.add_user("taro")
    assert platform.services.users.ensure_initial_admin(ADMIN_USERNAME, ADMIN_PASSWORD) is False
    assert [u["username"] for u in platform.services.users.list_users()] == ["taro"]


def test_最初の管理者は1度だけ作る(platform):
    users = platform.services.users
    assert users.ensure_initial_admin(ADMIN_USERNAME, ADMIN_PASSWORD) is True
    assert users.ensure_initial_admin("another", "another-password") is False
    assert len(users.list_users()) == 1


@pytest.mark.parametrize(("username", "password"), [("", ADMIN_PASSWORD), (ADMIN_USERNAME, ""), ("", "")])
def test_最初の管理者の設定が無ければ作らない(platform, username, password):
    assert platform.services.users.ensure_initial_admin(username, password) is False
    assert platform.services.users.list_users() == []


def test_SMBサーバーに登録できなくても最初の管理者は作る(platform):
    platform.docker.failures["exec_in_container"] = DockerError("SMB サーバーに届きません")
    assert platform.services.users.ensure_initial_admin(ADMIN_USERNAME, ADMIN_PASSWORD) is True
    assert platform.services.users.authenticate(ADMIN_USERNAME, ADMIN_PASSWORD)["username"] == ADMIN_USERNAME


def test_基盤の起動のときに最初の管理者を作りSMBサーバーの利用者を確かめる(platform):
    initialize(platform.services)
    assert [u["username"] for u in platform.services.users.list_users()] == [ADMIN_USERNAME]
    platform.add_user("taro")
    platform.add_user("jiro")
    platform.services.users.disable(1, 3)
    platform.docker.smb_users.clear()
    initialize(platform.services)
    assert set(platform.docker.smb_users) == {ADMIN_USERNAME, "taro"}
    assert len(platform.services.users.list_users()) == 3


def test_起動時の整合に失敗しても基盤の起動は続ける(platform):
    platform.add_user("taro")
    platform.docker.failures["exec_in_container"] = DockerError("SMB サーバーに届きません")
    platform.docker.failures["connect_network"] = DockerError("つなげません")
    initialize(platform.services)


# ---- 登録 ----


def test_パスワードはargon2のハッシュで保存し元の文字列は保存しない(platform):
    platform.add_user("taro")
    row = stored_user(platform, "taro")
    assert row["password_hash"].startswith("$argon2")
    assert USER_PASSWORD not in repr(row)
    assert (row["role"], row["is_active"], row["display_name"]) == ("user", True, "taro さん")


def test_登録するとSMBサーバーにも同じユーザー名とパスワードを設定する(platform):
    platform.add_user("taro")
    assert platform.docker.smb_users["taro"] == {"password": USER_PASSWORD, "enabled": True}


def test_SMBサーバーへはパスワードを引数ではなく環境変数で渡す(platform):
    platform.add_user("taro")
    platform.services.users.change_password(1, USER_PASSWORD, "changed-pass-0002")
    platform.services.users.reset_password(1, "reset-pass-0003")
    arguments = samba_arguments(platform)
    for password in (USER_PASSWORD, "changed-pass-0002", "reset-pass-0003"):
        assert password not in arguments
    passwords = [e.environment["SMB_PASSWORD"] for e in platform.docker.samba_execs() if e.environment]
    assert passwords == [USER_PASSWORD, "changed-pass-0002", "reset-pass-0003"]


def test_管理者かどうかは真のときだけ管理者にする(platform):
    users = platform.services.users
    assert users.register("boss", "上司", USER_PASSWORD, True)["role"] == "admin"
    assert users.register("taro", "太郎", USER_PASSWORD, False)["role"] == "user"
    assert users.register("jiro", "次郎", USER_PASSWORD)["role"] == "user"


@pytest.mark.parametrize("username", ["ab", "a" * 31, "Taro", "ta_ro", "ta ro", "太郎", "", None, 5, "taro\n"])
def test_ユーザー名の形式に合わないものは断る(platform, username):
    with pytest.raises(DomainError) as caught:
        platform.services.users.register(username, "太郎", USER_PASSWORD)
    assert (caught.value.status, caught.value.field) == (400, "username")
    assert platform.services.users.list_users() == []


@pytest.mark.parametrize("display_name", ["", "   ", "あ" * 51, None, 5])
def test_表示名が1から50文字でなければ断る(platform, display_name):
    with pytest.raises(DomainError) as caught:
        platform.services.users.register("taro", display_name, USER_PASSWORD)
    assert (caught.value.status, caught.value.field) == (400, "display_name")


@pytest.mark.parametrize("password", ["1234567", "", None, 12345678])
def test_仮のパスワードが8文字未満なら断る(platform, password):
    with pytest.raises(DomainError) as caught:
        platform.services.users.register("taro", "太郎", password)
    assert (caught.value.status, caught.value.message) == (400, "パスワードは 8 文字以上にしてください")


def test_形式の境界は通る(platform):
    users = platform.services.users
    assert users.register("abc", "あ", "12345678")["username"] == "abc"
    assert users.register("a" * 30, "あ" * 50, "12345678")["display_name"] == "あ" * 50


def test_ユーザー名の重複は断る(platform):
    platform.add_user("taro")
    with pytest.raises(DomainError) as caught:
        platform.services.users.register("taro", "別の太郎", USER_PASSWORD)
    assert (caught.value.status, caught.value.message) == (400, "そのユーザー名は使われています")
    assert len(platform.services.users.list_users()) == 1


def test_SMBサーバーの操作に失敗したら登録を取り消す(platform):
    platform.docker.exec_hook = lambda _container, _command: ExecResult(1, "失敗")
    with pytest.raises(DomainError) as caught:
        platform.services.users.register("taro", "太郎", USER_PASSWORD)
    assert (caught.value.status, caught.value.message) == (500, "SMB 共有の設定に失敗しました")
    assert platform.services.users.list_users() == []


# ---- 認証 ----


def test_ユーザー名が無い_パスワードが違う_無効化されている_はどれも同じ401(platform):
    users = platform.services.users
    taro = platform.add_user("taro")
    jiro = platform.add_user("jiro")
    users.disable(taro, jiro)
    for username, password in (
        ("nobody", USER_PASSWORD),
        ("taro", "wrong-password"),
        ("jiro", USER_PASSWORD),
        ("taro", ""),
        ("", ""),
        (None, None),
        ("taro", None),
    ):
        with pytest.raises(DomainError) as caught:
            users.authenticate(username, password)
        assert (caught.value.status, caught.value.message) == (401, "ユーザー名またはパスワードが違います")
    assert users.authenticate("taro", USER_PASSWORD)["username"] == "taro"


# ---- 無効化と有効化 ----


def test_自分自身は無効化できない(platform):
    taro = platform.add_user("taro", admin=True)
    with pytest.raises(DomainError) as caught:
        platform.services.users.disable(taro, taro)
    assert (caught.value.status, caught.value.message) == (400, "自分自身は無効化できません")
    assert stored_user(platform, "taro")["is_active"] is True


def test_無効化するとSMBサーバーの利用者も無効にし_稼働中の環境を停止する(platform):
    admin = platform.add_user("boss", admin=True)
    taro = platform.add_user("taro")
    running = platform.create_environment(taro, "env-1")
    stopped = platform.create_environment(taro, "env-2")
    platform.services.environments.stop_environment(taro, stopped)
    admins = platform.create_environment(admin, "env-1")
    view = platform.services.users.disable(admin, taro)
    assert view["is_active"] is False
    assert platform.docker.smb_users["taro"]["enabled"] is False
    assert platform.row(running)["state"] == "stopped"
    assert platform.row(stopped)["state"] == "stopped"
    assert platform.row(admins)["state"] == "running"
    assert platform.services.users.get_active(taro) is None


def test_無効化の受け付けは環境の停止を待たない(platform):
    admin = platform.add_user("boss", admin=True)
    taro = platform.add_user("taro")
    environment_id = platform.create_environment(taro)
    platform.spawner.deferred = True
    assert platform.services.users.disable(admin, taro)["is_active"] is False
    assert platform.row(environment_id)["state"] == "running"
    platform.spawner.run_all()
    assert platform.row(environment_id)["state"] == "stopped"


def test_有効化するとSMBサーバーの利用者も有効にし_またログインできる(platform):
    admin = platform.add_user("boss", admin=True)
    taro = platform.add_user("taro")
    platform.services.users.disable(admin, taro)
    view = platform.services.users.enable(taro)
    assert view["is_active"] is True
    assert platform.docker.smb_users["taro"]["enabled"] is True
    assert platform.services.users.authenticate("taro", USER_PASSWORD)["username"] == "taro"
    assert platform.services.users.get_active(taro)["username"] == "taro"


def test_SMBサーバーの操作に失敗したら無効化を取り消す(platform):
    admin = platform.add_user("boss", admin=True)
    taro = platform.add_user("taro")
    platform.docker.failures["exec_in_container"] = DockerError("SMB サーバーに届きません")
    with pytest.raises(DomainError) as caught:
        platform.services.users.disable(admin, taro)
    assert caught.value.message == "SMB 共有の設定に失敗しました"
    assert stored_user(platform, "taro")["is_active"] is True


# ---- パスワードの変更と再設定 ----


def test_本人のパスワードの変更はSMBサーバーのパスワードも同じ値に変える(platform):
    taro = platform.add_user("taro")
    platform.services.users.change_password(taro, USER_PASSWORD, "changed-pass-0002")
    assert platform.docker.smb_users["taro"]["password"] == "changed-pass-0002"
    assert platform.services.users.authenticate("taro", "changed-pass-0002")["username"] == "taro"
    with pytest.raises(DomainError):
        platform.services.users.authenticate("taro", USER_PASSWORD)


@pytest.mark.parametrize("current", ["wrong-password", "", None])
def test_今のパスワードが違えば変えない(platform, current):
    taro = platform.add_user("taro")
    with pytest.raises(DomainError) as caught:
        platform.services.users.change_password(taro, current, "changed-pass-0002")
    assert (caught.value.status, caught.value.message) == (400, "今のパスワードが違います")
    assert platform.docker.smb_users["taro"]["password"] == USER_PASSWORD
    assert platform.services.users.authenticate("taro", USER_PASSWORD)["username"] == "taro"


def test_新しいパスワードが8文字未満なら変えない(platform):
    taro = platform.add_user("taro")
    with pytest.raises(DomainError) as caught:
        platform.services.users.change_password(taro, USER_PASSWORD, "short-7")
    assert (caught.value.status, caught.value.message) == (400, "パスワードは 8 文字以上にしてください")
    assert platform.services.users.authenticate("taro", USER_PASSWORD)["username"] == "taro"


def test_SMBサーバーの操作に失敗したらパスワードの変更を取り消す(platform):
    taro = platform.add_user("taro")
    platform.docker.failures["exec_in_container"] = DockerError("SMB サーバーに届きません")
    with pytest.raises(DomainError):
        platform.services.users.change_password(taro, USER_PASSWORD, "changed-pass-0002")
    assert platform.services.users.authenticate("taro", USER_PASSWORD)["username"] == "taro"


def test_管理者によるパスワードの再設定はSMBサーバーのパスワードも変える(platform):
    taro = platform.add_user("taro")
    platform.services.users.reset_password(taro, "reset-pass-0003")
    assert platform.docker.smb_users["taro"] == {"password": "reset-pass-0003", "enabled": True}
    assert platform.services.users.authenticate("taro", "reset-pass-0003")["username"] == "taro"


def test_無効な利用者のパスワードを再設定してもSMBサーバーの利用者は無効のまま(platform):
    admin = platform.add_user("boss", admin=True)
    taro = platform.add_user("taro")
    platform.services.users.disable(admin, taro)
    platform.services.users.reset_password(taro, "reset-pass-0003")
    assert platform.docker.smb_users["taro"] == {"password": "reset-pass-0003", "enabled": False}
    assert stored_user(platform, "taro")["is_active"] is False


def test_一覧に本番環境を持つかを付ける(platform):
    from applab.models import ProductionEnvironment

    owner = platform.add_user("taro")
    platform.add_user("jiro")
    environment_id = platform.create_environment(owner)
    with session_scope(platform.services.sessions) as db:
        db.add(ProductionEnvironment(environment_id=environment_id, state="running", memory_gb=2, cpus=1, subnet_index=0))
    flags = {user["username"]: user["has_production"] for user in platform.services.users.list_users()}
    assert flags == {"taro": True, "jiro": False}
    assert platform.services.users.list_environments_of(owner) == [
        {"id": environment_id, "name": "dev-env", "has_production": True}
    ]


def test_無効化では環境に続けて本番環境の停止を頼む(platform):
    from applab.services.users import UserService

    calls = []

    class FakeProductions:
        def stop_productions_of_user(self, user_id):
            calls.append(("production", user_id))

    class FakeEnvironments:
        spawn = staticmethod(lambda job: job())

        def stop_environments_of_user(self, user_id):
            calls.append(("environment", user_id))

    owner = platform.add_user("taro")
    service = UserService(
        platform.services.sessions,
        platform.services.hasher,
        platform.services.shares,
        FakeEnvironments(),
        productions=FakeProductions(),
    )
    admin_id = platform.add_user("boss", admin=True)
    service.disable(admin_id, owner)
    assert calls == [("environment", owner), ("production", owner)]
