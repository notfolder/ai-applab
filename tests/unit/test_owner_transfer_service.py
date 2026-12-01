"""持ち主の変更の単体テスト。SMB サーバーと Docker と通知は代役を使う。"""

import os

import pytest
from conftest import BUSY, ExecResult

from applab.database import session_scope
from applab.errors import DomainError
from applab.models import AppViewer, ConnectionSettings, Environment, ProductionEnvironment, SharePermission
from applab.services.owner_transfer import OwnerTransferService


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def notify_owner_changed(self, environment_id, admin_username):
        self.sent.append((environment_id, admin_username))


def email(platform, user_id, address="x@example.test"):
    platform.services.connection_settings.save(
        user_id,
        {
            "ai_mode": "subscription",
            "git_kind": "gitlab",
            "git_host": "git.test",
            "git_token": "token-0001",
            "git_user_name": "name",
            "git_user_email": address,
        },
    )


@pytest.fixture
def ctx(platform):
    a = platform.add_user("user-a")
    b = platform.add_user("user-b")
    email(platform, b, "b@example.test")
    environment_id = platform.create_environment(a, "stock")
    notifier = FakeNotifier()
    service = OwnerTransferService(
        platform.services.sessions, platform.settings, platform.services.environments, platform.services.shares, notifier
    )
    return platform, service, notifier, a, b, environment_id


def error_of(callable_):
    with pytest.raises(DomainError) as caught:
        callable_()
    return caught.value


def owner_of(platform, environment_id):
    with session_scope(platform.services.sessions) as db:
        return db.get(Environment, environment_id).owner_id


def permissions(platform, environment_id):
    with session_scope(platform.services.sessions) as db:
        return {
            row.user_id: row.permission
            for row in db.query(SharePermission).filter(SharePermission.environment_id == environment_id)
        }


def test_断る理由の全種類と順(ctx):
    platform, service, _notifier, a, b, environment_id = ctx
    c = platform.add_user("user-c")
    platform.create_environment(b, "other")
    assert error_of(lambda: service.transfer_environment_owner("admin", b, environment_id, "user-c")).message == "その環境はありません"
    assert error_of(lambda: service.transfer_environment_owner("admin", a, 999, "user-c")).status == 404
    assert error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "nobody")).message == "その利用者は登録されていません"
    platform.services.users.disable(platform.add_user("boss", admin=True), c)
    assert error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-c")).message == "その利用者は登録されていません"
    platform.services.users.enable(c)
    # 新しい持ち主の環境の数の上限
    platform.create_environment(c, "c-1")
    platform.create_environment(c, "c-2")
    platform.create_environment(c, "c-3")
    email(platform, c)
    assert error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-c")).message == (
        "環境は 3 つまでです。不要な環境を削除してください"
    )
    # 同じ名前の環境
    platform.services.environments.delete_by_admin("user-b", "other")
    platform.create_environment(b, "stock")
    assert error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-b")).message == (
        "新しい持ち主に同じ名前の環境があります"
    )
    # メールアドレスが無い
    d = platform.add_user("user-d")
    assert error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-d")).message == (
        "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません"
    )
    # ほかの操作を実行中
    email(platform, d)
    platform.set_row(environment_id, busy_operation="stop")
    error = error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-d"))
    assert (error.status, error.message) == (409, BUSY)
    assert owner_of(platform, environment_id) == a


def test_稼働中の環境は持ち主と権限と開ける人と共有を付け替えて作り直し新しい持ち主に知らせる(ctx):
    platform, service, notifier, a, b, environment_id = ctx
    guest = platform.add_user("guest")
    platform.services.shares.set_permission(environment_id, "guest", "read")
    app = platform.services.published_apps.register(environment_id, "web-app", 3000)
    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(environment_id=environment_id, state="running", memory_gb=2, cpus=1, subnet_index=0)
        db.add(production)
        db.flush()
        production_id = production.id
    prod_app = platform.services.published_apps.register(environment_id, "web-app", 3000, production_id=production_id)
    platform.docker.specs.clear()
    result = service.transfer_environment_owner("admin", a, environment_id, "user-b")
    assert result["owner"] == "user-b"
    assert owner_of(platform, environment_id) == b
    assert permissions(platform, environment_id) == {b: "write", guest: "read"}
    assert "user-a-stock" not in platform.docker.shares
    share = platform.docker.shares["user-b-stock"]
    assert set(share["valid users"].split()) == {"user-b", "guest"}
    assert "user-b" in share["write list"].split()
    with session_scope(platform.services.sessions) as db:
        for app_id in (app["id"], prod_app["id"]):
            viewers = {row.user_id for row in db.query(AppViewer).filter(AppViewer.app_id == app_id)}
            assert viewers == {a, b}
        assert db.get(ProductionEnvironment, production_id).state == "running"
    # 稼働中なので作り直した（新しい持ち主の接続設定で起動する）
    assert platform.container(environment_id) in platform.docker.specs
    assert platform.row(environment_id)["state"] == "running"
    assert platform.row(environment_id)["busy_operation"] is None
    assert notifier.sent == [(environment_id, "admin")]


def test_停止中の環境は作り直さない(ctx):
    platform, service, notifier, a, b, environment_id = ctx
    platform.services.environments.stop_environment(a, environment_id)
    platform.docker.specs.clear()
    service.transfer_environment_owner("admin", a, environment_id, "user-b")
    assert owner_of(platform, environment_id) == b
    assert platform.docker.specs == {}
    assert platform.row(environment_id)["state"] == "stopped"
    assert notifier.sent == [(environment_id, "admin")]


def test_envのAPPLABの行だけを消してほかは残す(ctx):
    platform, service, _notifier, a, b, environment_id = ctx
    path = service.dotenv_path(environment_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(
            "# 秘密\nAPPLAB_AI_KEY=sk-old-0001\n  APPLAB_GIT_TOKEN = tok\nexport APPLAB_PROD_DB_PASSWORD=x\n"
            "APP_MODE=production\nMY_APPLAB_X=1\n# APPLAB_COMMENT=keep\n\nAPPLAB=keep\n"
        )
    os.chmod(path, 0o640)
    service.transfer_environment_owner("admin", a, environment_id, "user-b")
    with open(path, encoding="utf-8") as handle:
        assert handle.read() == "# 秘密\nAPP_MODE=production\nMY_APPLAB_X=1\n# APPLAB_COMMENT=keep\n\nAPPLAB=keep\n"
    assert os.stat(path).st_mode & 0o777 == 0o640


def test_envの場所は作業フォルダの直下でworktreeの中のenvは読まない(ctx):
    platform, service, _notifier, a, b, environment_id = ctx
    root = os.path.join(platform.settings.workspaces_dir, str(environment_id))
    assert service.dotenv_path(environment_id) == os.path.join(root, "app", ".env")
    worktree_env = os.path.join(root, "worktrees", "feature-a", ".env")
    os.makedirs(os.path.dirname(worktree_env), exist_ok=True)
    with open(worktree_env, "w", encoding="utf-8") as handle:
        handle.write("APPLAB_AI_KEY=sk-worktree\n")
    service.transfer_environment_owner("admin", a, environment_id, "user-b")
    with open(worktree_env, encoding="utf-8") as handle:
        assert handle.read() == "APPLAB_AI_KEY=sk-worktree\n"


def test_停止中の環境でもenvのAPPLABの行を消す(ctx):
    platform, service, _notifier, a, b, environment_id = ctx
    platform.services.environments.stop_environment(a, environment_id)
    path = service.dotenv_path(environment_id)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("APPLAB_AI_KEY=sk-old\nAPP_MODE=1\n")
    service.transfer_environment_owner("admin", a, environment_id, "user-b")
    with open(path, encoding="utf-8") as handle:
        assert handle.read() == "APP_MODE=1\n"


def test_envが無ければ何もしない(ctx):
    platform, service, _notifier, a, b, environment_id = ctx
    assert service.remove_applab_variables_from_dotenv(environment_id) is None
    service.transfer_environment_owner("admin", a, environment_id, "user-b")
    assert not os.path.exists(service.dotenv_path(environment_id))


def test_SMBの操作に失敗したらDBを元に戻す(ctx):
    platform, service, notifier, a, b, environment_id = ctx
    app = platform.services.published_apps.register(environment_id, "web-app", 3000)
    original_hook = platform.docker.exec_hook

    def fail_add(name, command):
        if name == platform.docker.samba_container and command[:3] == ["net", "conf", "addshare"] and command[3] == "user-b-stock":
            return ExecResult(1, "failed")
        return original_hook(name, command) if original_hook else None

    platform.docker.exec_hook = fail_add
    error = error_of(lambda: service.transfer_environment_owner("admin", a, environment_id, "user-b"))
    assert error.message == "SMB 共有の設定に失敗しました"
    assert owner_of(platform, environment_id) == a
    assert permissions(platform, environment_id) == {a: "write"}
    with session_scope(platform.services.sessions) as db:
        assert {row.user_id for row in db.query(AppViewer).filter(AppViewer.app_id == app["id"])} == {a}
    assert "user-a-stock" in platform.docker.shares
    assert platform.row(environment_id)["busy_operation"] is None
    assert notifier.sent == []


def test_コマンドからは今の持ち主のユーザー名と環境の名前で指す(ctx):
    platform, service, notifier, a, b, environment_id = ctx
    assert error_of(lambda: service.transfer_by_names("admin", "nobody", "stock", "user-b")).message == "その利用者は登録されていません"
    assert error_of(lambda: service.transfer_by_names("admin", "user-a", "nothing", "user-b")).message == "その環境はありません"
    service.transfer_by_names("admin", "user-a", "stock", "user-b")
    assert owner_of(platform, environment_id) == b


def test_持ち主になりましたは新しい持ち主にだけ頼む(ctx):
    platform, service, notifier, a, b, environment_id = ctx
    service.transfer_environment_owner("boss", a, environment_id, "user-b")
    assert notifier.sent == [(environment_id, "boss")]
    with session_scope(platform.services.sessions) as db:
        assert db.get(Environment, environment_id).owner_id == b
        assert db.get(ConnectionSettings, b).git_user_email == "b@example.test"
