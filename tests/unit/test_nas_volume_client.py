"""NAS の連携ライブラリの単体テスト。低水準の Docker の API クライアントを代役に差し替える。"""

import pytest
from docker.errors import APIError, DockerException, NotFound
from nas_volume_client import NasError, NasVolumeClient

PASSWORD = "nas-password-secret-4455"


class FakeApi:
    """低水準の API クライアントの代役。"""

    def __init__(self):
        self.calls = []
        self.errors = {}
        self.wait_result = {"StatusCode": 0}

    def _enter(self, method, *args, **kwargs):
        self.calls.append((method, args, kwargs))
        error = self.errors.get(method)
        if error is not None:
            raise error

    def call(self, method):
        found = [entry for entry in self.calls if entry[0] == method]
        assert found, f"{method} は呼ばれていません"
        return found[-1][1], found[-1][2]

    def names(self):
        return [entry[0] for entry in self.calls]

    def create_volume(self, **kwargs):
        self._enter("create_volume", **kwargs)

    def remove_volume(self, name, **kwargs):
        self._enter("remove_volume", name, **kwargs)

    def create_host_config(self, **kwargs):
        self._enter("create_host_config", **kwargs)
        return {"host_config": kwargs}

    def create_container(self, **kwargs):
        self._enter("create_container", **kwargs)
        return {"Id": "probe-id-1"}

    def start(self, container_id):
        self._enter("start", container_id)

    def wait(self, container_id, **kwargs):
        self._enter("wait", container_id, **kwargs)
        return self.wait_result

    def remove_container(self, container_id, **kwargs):
        self._enter("remove_container", container_id, **kwargs)


def make_client(api, **overrides):
    values = {
        "host": "nas.test",
        "share": "department",
        "username": "nas-common-user",
        "password": PASSWORD,
        "domain": "",
        "app_folder": "apps",
        "probe_image": "applab-environment:latest",
        "owner_uid": 1000,
        "api": api,
    }
    values.update(overrides)
    return NasVolumeClient(**values)


@pytest.fixture
def api():
    return FakeApi()


def options_of(api):
    _args, kwargs = api.call("create_volume")
    return kwargs["driver_opts"], kwargs["driver_opts"]["o"].split(",")


def test_保存領域の作成は種類をcifsにしアプリ用フォルダからの相対パスを指す(api):
    make_client(api).create_volume("applab-nas-1-1", "team/data")
    _args, kwargs = api.call("create_volume")
    assert kwargs["name"] == "applab-nas-1-1"
    assert kwargs["driver"] == "local"
    assert kwargs["driver_opts"]["type"] == "cifs"
    assert kwargs["driver_opts"]["device"] == "//nas.test/department/apps/team/data"


def test_保存領域の作成は部署共通アカウントを付け所有者を環境の利用者の番号にする(api):
    make_client(api).create_volume("applab-nas-1-1", "team")
    _driver_opts, options = options_of(api)
    assert "username=nas-common-user" in options
    assert f"password={PASSWORD}" in options
    assert "uid=1000" in options
    assert "gid=1000" in options
    assert not any(option.startswith("domain=") for option in options)


def test_所有者の番号とドメインを指定できる(api):
    make_client(api, owner_uid=1234, domain="WORKGROUP").create_volume("v", "team")
    _driver_opts, options = options_of(api)
    assert "uid=1234" in options
    assert "domain=WORKGROUP" in options


@pytest.mark.parametrize(("app_folder", "relative"), [("/apps/", "/team/"), ("apps", "team"), ("apps/", "team/")])
def test_パスの前後の斜線はそろえる(api, app_folder, relative):
    make_client(api, app_folder=app_folder).create_volume("v", relative)
    assert options_of(api)[0]["device"] == "//nas.test/department/apps/team"


@pytest.mark.parametrize("error", [APIError(f"mount failed: password={PASSWORD}"), DockerException(f"x {PASSWORD}")])
def test_保存領域を作れなければ失敗にし認証情報を外へ出さない(api, error):
    api.errors["create_volume"] = error
    with pytest.raises(NasError) as caught:
        make_client(api).create_volume("v", "team")
    assert PASSWORD not in str(caught.value)
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__ is True


def test_保存領域の削除(api):
    make_client(api).remove_volume("applab-nas-1-1")
    args, _kwargs = api.call("remove_volume")
    assert args == ("applab-nas-1-1",)


def test_保存領域の削除は対象が無ければ何もしない(api):
    api.errors["remove_volume"] = NotFound("no such volume")
    assert make_client(api).remove_volume("applab-nas-1-1") is None


@pytest.mark.parametrize("error", [APIError(f"volume in use {PASSWORD}"), DockerException("接続できません")])
def test_保存領域を削除できなければ失敗にする(api, error):
    api.errors["remove_volume"] = error
    with pytest.raises(NasError) as caught:
        make_client(api).remove_volume("applab-nas-1-1")
    assert PASSWORD not in str(caught.value)


def test_接続の確認は保存領域をマウントした使い捨てのコンテナを起動して消す(api):
    assert make_client(api).probe_volume("applab-nas-1-1") is True
    _args, host = api.call("create_host_config")
    assert [(mount["Type"], mount["Source"]) for mount in host["mounts"]] == [("volume", "applab-nas-1-1")]
    _args, created = api.call("create_container")
    assert created["image"] == "applab-environment:latest"
    assert api.call("start")[0] == ("probe-id-1",)
    args, kwargs = api.call("remove_container")
    assert args == ("probe-id-1",)
    assert kwargs["force"] is True
    assert api.names().index("start") < api.names().index("remove_container")


def test_接続の確認の使い捨てのコンテナに認証情報を渡さない(api):
    make_client(api).probe_volume("applab-nas-1-1")
    for _method, args, kwargs in api.calls:
        assert PASSWORD not in repr(args) + repr(kwargs)
        assert "nas-common-user" not in repr(args) + repr(kwargs)


def test_使い捨てのコンテナが失敗で終われば接続できないと返す(api):
    api.wait_result = {"StatusCode": 1}
    assert make_client(api).probe_volume("applab-nas-1-1") is False
    assert api.call("remove_container")[0] == ("probe-id-1",)


@pytest.mark.parametrize("method", ["start", "wait"])
def test_使い捨てのコンテナを起動できなければ接続できないと返し後始末をする(api, method):
    api.errors[method] = APIError("mount error(13): Permission denied")
    assert make_client(api).probe_volume("applab-nas-1-1") is False
    assert api.call("remove_container")[0] == ("probe-id-1",)


def test_使い捨てのコンテナを作れなければ接続できないと返す(api):
    api.errors["create_container"] = APIError("no such image")
    assert make_client(api).probe_volume("applab-nas-1-1") is False
    assert "remove_container" not in api.names()


def test_後始末に失敗しても確認の結果を返す(api):
    api.errors["remove_container"] = APIError("removal in progress")
    assert make_client(api).probe_volume("applab-nas-1-1") is True


def test_接続先が設定されているかどうか(api):
    assert make_client(api).configured is True
    assert make_client(api, host="").configured is False
    assert make_client(api, share="").configured is False
