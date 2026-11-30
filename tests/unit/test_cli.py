"""管理用のコマンドの単体テスト。出力と終了コード。"""

import io

import pytest
from conftest import BUSY, DockerError

from applab import cli

NOT_FOUND = "その環境はありません"


@pytest.fixture
def world(platform):
    """利用者 2 人と環境 3 つ（稼働中、停止中、稼働中）を用意する。"""
    taro = platform.add_user("taro")
    jiro = platform.add_user("jiro")
    ids = {
        "taro/dev-env": platform.create_environment(taro, "dev-env"),
        "taro/old-env": platform.create_environment(taro, "old-env"),
        "jiro/dev-env": platform.create_environment(jiro, "dev-env"),
    }
    platform.services.environments.stop_environment(taro, ids["taro/old-env"])
    return platform, ids


def run(platform, *argv):
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(list(argv), platform.services, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


# ---- list ----


def test_listはすべての利用者の環境を1行に1件_持ち主と名前と状態で出す(world):
    platform, _ids = world
    code, out, err = run(platform, "list")
    assert code == 0
    assert err == ""
    assert [line.split() for line in out.splitlines()] == [
        ["taro", "dev-env", "running"],
        ["taro", "old-env", "stopped"],
        ["jiro", "dev-env", "running"],
    ]


def test_listは環境が無ければ何も出さず終了コード0(platform):
    assert run(platform, "list") == (0, "", "")


def test_listはエラーと作成中の状態も出す(world):
    platform, ids = world
    platform.set_row(ids["taro/dev-env"], state="error")
    platform.set_row(ids["jiro/dev-env"], state="creating")
    _code, out, _err = run(platform, "list")
    assert [line.split()[2] for line in out.splitlines()] == ["error", "stopped", "creating"]


# ---- stop ----


def test_stopは持ち主と名前で指定した環境を停止し結果を1行出す(world):
    platform, ids = world
    code, out, err = run(platform, "stop", "taro", "dev-env")
    assert code == 0
    assert err == ""
    assert len(out.splitlines()) == 1
    assert "taro" in out and "dev-env" in out
    assert platform.row(ids["taro/dev-env"])["state"] == "stopped"
    assert platform.docker.containers[platform.container(ids["taro/dev-env"])] == "exited"
    assert platform.row(ids["jiro/dev-env"])["state"] == "running"


def test_stopは停止が終わるまで待つ(world):
    platform, ids = world
    platform.spawner.deferred = True
    code, _out, _err = run(platform, "stop", "jiro", "dev-env")
    assert code == 0
    assert platform.spawner.jobs == []
    row = platform.row(ids["jiro/dev-env"])
    assert (row["state"], row["busy_operation"]) == ("stopped", None)


@pytest.mark.parametrize(("owner", "name"), [("taro", "none-env"), ("nobody", "dev-env"), ("jiro", "old-env")])
@pytest.mark.parametrize("command", ["stop", "delete"])
def test_環境が無ければ標準エラー出力にその環境はありませんを出して終了コード1(world, command, owner, name):
    platform, _ids = world
    code, out, err = run(platform, command, owner, name)
    assert code == 1
    assert out == ""
    assert err.splitlines() == [NOT_FOUND]
    assert len(platform.services.environments.list_all()) == 3


@pytest.mark.parametrize("command", ["stop", "delete"])
def test_ほかの操作を実行中なら標準エラー出力に出して終了コード1(world, command):
    platform, ids = world
    platform.set_row(ids["taro/dev-env"], busy_operation="recreate")
    code, out, err = run(platform, command, "taro", "dev-env")
    assert code == 1
    assert out == ""
    assert err.splitlines() == [BUSY]
    row = platform.row(ids["taro/dev-env"])
    assert (row["state"], row["busy_operation"]) == ("running", "recreate")


def test_停止中の環境のstopは断って終了コード1(world):
    platform, ids = world
    code, out, err = run(platform, "stop", "taro", "old-env")
    assert code == 1
    assert out == ""
    assert err.splitlines() == [BUSY]
    assert platform.row(ids["taro/old-env"])["state"] == "stopped"


def test_stopでコンテナを止められなければ終了コード1で停止したとは出さない(world):
    platform, ids = world
    platform.docker.failures["stop_container"] = DockerError("止められません")
    code, out, err = run(platform, "stop", "taro", "dev-env")
    assert code == 1
    assert out == ""
    assert len(err.splitlines()) == 1
    assert platform.row(ids["taro/dev-env"])["state"] == "running"


# ---- delete ----


@pytest.mark.parametrize("target", ["taro/dev-env", "taro/old-env"])
def test_deleteは持ち主と名前で指定した環境を削除し結果を1行出す(world, target):
    platform, ids = world
    owner, name = target.split("/")
    code, out, err = run(platform, "delete", owner, name)
    assert code == 0
    assert err == ""
    assert len(out.splitlines()) == 1
    assert owner in out and name in out
    assert platform.row(ids[target]) is None
    assert platform.container(ids[target]) not in platform.docker.containers
    assert len(platform.services.environments.list_all()) == 2


def test_deleteはエラーの環境も削除できる(world):
    platform, ids = world
    platform.set_row(ids["taro/dev-env"], state="error", error_message="環境を起動できませんでした")
    code, _out, _err = run(platform, "delete", "taro", "dev-env")
    assert code == 0
    assert platform.row(ids["taro/dev-env"]) is None


def test_deleteは削除が終わるまで待つ(world):
    platform, ids = world
    platform.spawner.deferred = True
    code, _out, _err = run(platform, "delete", "jiro", "dev-env")
    assert code == 0
    assert platform.spawner.jobs == []
    assert platform.row(ids["jiro/dev-env"]) is None


def test_deleteの途中で失敗したら終了コード1で_もう一度実行すると削除できる(world):
    platform, ids = world
    platform.docker.failures["remove_container"] = DockerError("消せません")
    code, out, err = run(platform, "delete", "taro", "dev-env")
    assert code == 1
    assert out == ""
    assert len(err.splitlines()) == 1
    assert platform.row(ids["taro/dev-env"])["state"] == "error"
    del platform.docker.failures["remove_container"]
    code, out, err = run(platform, "delete", "taro", "dev-env")
    assert (code, err) == (0, "")
    assert platform.row(ids["taro/dev-env"]) is None


# ---- 引数 ----


@pytest.mark.parametrize(
    "argv",
    [[], ["stop"], ["stop", "taro"], ["delete", "taro"], ["start", "taro", "dev-env"], ["stop", "taro", "dev-env", "x"]],
)
def test_引数が合わなければ終了コード1で何もしない(world, argv, capsys):
    platform, _ids = world
    before = list(platform.docker.calls)
    code, out, _err = run(platform, *argv)
    capsys.readouterr()
    assert code == 1
    assert out == ""
    assert platform.docker.calls == before
    assert len(platform.services.environments.list_all()) == 3


# ---- send-test-mail ----


def test_send_test_mailは確認のメールを1通送る(platform):
    code, out, err = run(platform, "send-test-mail", "admin@example.test")
    assert (code, out, err) == (0, "送りました\n", "")
    assert len(platform.mail.sent) == 1
    to, subject, _body = platform.mail.sent[0]
    assert (to, subject) == ("admin@example.test", "[applab] 通知のメールの確認")


@pytest.mark.parametrize("address", ["not-an-address", "a@b", "@example.test", "a b@example.test"])
def test_send_test_mailは宛先の形式を確かめる(platform, address):
    code, out, err = run(platform, "send-test-mail", address)
    assert (code, out, err) == (1, "", "メールアドレスの形式が違います\n")
    assert platform.mail.sent == []


def test_send_test_mailは送れなければ応答を標準エラー出力に出す(platform):
    from mail_client import MailError

    platform.mail.error = MailError("認証に失敗しました: 535 5.7.8 Authentication failed")
    code, out, err = run(platform, "send-test-mail", "admin@example.test")
    assert (code, out) == (1, "")
    assert err == "認証に失敗しました: 535 5.7.8 Authentication failed\n"


def test_send_test_mailはメールサーバーが無ければ失敗(make_platform):
    platform = make_platform(smtp_host="")
    code, _out, err = run(platform, "send-test-mail", "admin@example.test")
    assert code == 1
    assert "メールサーバーが設定されていません" in err
