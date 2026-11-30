"""本番環境の資源の用意と片付けの単体テスト。Docker と NAS の連携ライブラリは代役を使う。"""

import os

import pytest
from conftest import NAS_PASSWORD, DockerError, ExecResult, NasError

from applab.database import session_scope
from applab.models import NasMount, ProductionEnvironment
from applab.services.production_provisioner import ProductionProvisioner


@pytest.fixture
def setup(platform):
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner, "app")
    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(
            environment_id=environment_id, state="creating", busy_operation="create", memory_gb=2, cpus=1, subnet_index=3
        )
        db.add(production)
        db.flush()
        production_id = production.id
    provisioner = ProductionProvisioner(
        platform.services.sessions, platform.settings, platform.docker, platform.nas, sleep=platform.clock.sleep, clock=platform.clock
    )
    return platform, provisioner, production_id


def row(platform, production_id):
    with session_scope(platform.services.sessions) as db:
        production = db.get(ProductionEnvironment, production_id)
        return {column.name: getattr(production, column.name) for column in ProductionEnvironment.__table__.columns}


def add_mount(platform, production_id, name, read_only=True):
    with session_scope(platform.services.sessions) as db:
        db.add(NasMount(production_id=production_id, nas_path=name, target_path=f"/mnt/nas/{name}", read_only=read_only))


def test_作成はフォルダと空のenvとネットワークを作りCaddyと基盤をつなぎ稼働中にする(setup):
    platform, provisioner, production_id = setup
    assert provisioner.run_provisioning(production_id, first=True) is True
    base = os.path.join(platform.settings.prod_state_dir, str(production_id))
    assert sorted(os.listdir(base)) == ["app", "docker", "env", "relay"]
    assert open(os.path.join(base, "env", ".env")).read() == ""
    network = platform.settings.production_network(production_id)
    assert network == f"applab-prod-{production_id}-net"
    assert platform.docker.networks[network] == platform.settings.prod_subnet_for(3)
    assert set(platform.docker.connections[network]) == {"applab-caddy", "applab-applab"}
    assert platform.docker.containers[f"applab-prod-{production_id}"] == "running"
    values = row(platform, production_id)
    assert (values["state"], values["busy_operation"], values["monitoring_state"]) == ("running", None, "unmonitored")
    assert (values["warning_nas"], values["warning_docker"]) == (False, False)


def test_コンテナの指定(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    spec = platform.docker.specs[f"applab-prod-{production_id}"]
    assert spec.image == platform.settings.production_image
    assert spec.privileged is True
    assert (spec.mem_limit, spec.nano_cpus) == ("2g", 1_000_000_000)
    assert spec.restart_policy == "unless-stopped"
    assert spec.network == platform.settings.production_network(production_id)
    assert spec.environment == {"APPLAB_ENV_SUBNET": platform.settings.prod_subnet_for(3)}
    by_target = {mount["Target"]: mount for mount in spec.mounts}
    assert set(by_target) == {"/var/lib/docker", "/srv/applab/app", "/srv/applab/env", "/run/applab-relay"}
    for target, subpath, read_only in (
        ("/var/lib/docker", "docker", False),
        ("/srv/applab/app", "app", True),
        ("/srv/applab/env", "env", True),
        ("/run/applab-relay", "relay", False),
    ):
        mount = by_target[target]
        assert mount["Source"] == platform.settings.prod_state_volume
        assert mount["VolumeOptions"]["Subpath"] == f"{production_id}/{subpath}"
        assert mount["ReadOnly"] is read_only
    assert "docker.sock" not in repr(spec.mounts)


def test_合言葉と接続設定とメールの設定とNASのアカウントを渡さない(make_platform):
    platform = make_platform(smtp_host="mail.test", smtp_password="smtp-secret-7788", mail_from="a@example.test")
    owner = platform.add_user("taro")
    environment_id = platform.create_environment(owner, "app")
    token = platform.row(environment_id)["internal_token"]
    with session_scope(platform.services.sessions) as db:
        production = ProductionEnvironment(environment_id=environment_id, state="creating", memory_gb=3, cpus=2, subnet_index=0)
        db.add(production)
        db.flush()
        production_id = production.id
    provisioner = ProductionProvisioner(platform.services.sessions, platform.settings, platform.docker, platform.nas,
                                        sleep=platform.clock.sleep, clock=platform.clock)
    provisioner.run_provisioning(production_id, first=True)
    spec = platform.docker.specs[f"applab-prod-{production_id}"]
    text = repr(spec)
    for secret in (token, "smtp-secret-7788", "mail.test", NAS_PASSWORD, platform.settings.nas_username):
        assert secret not in text
    assert not [name for name in spec.environment if name.startswith(("APPLAB_ENV_TOKEN", "SMTP_", "ANTHROPIC_", "GIT_"))]
    assert (spec.mem_limit, spec.nano_cpus) == ("3g", 2_000_000_000)


def test_作り直しは古いコンテナを消して作り直しフォルダはそのまま(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    marker = os.path.join(platform.settings.prod_state_dir, str(production_id), "env", ".env")
    with open(marker, "w") as handle:
        handle.write("A='1'\n")
    with session_scope(platform.services.sessions) as db:
        db.get(ProductionEnvironment, production_id).state = "changing"
    platform.docker.calls.clear()
    assert provisioner.run_provisioning(production_id, first=False) is True
    names = platform.docker.names()
    assert names.index("remove_container") < names.index("create_container") < names.index("start_container")
    assert open(marker).read() == "A='1'\n"
    assert row(platform, production_id)["state"] == "changing"  # 作成でなければ状態は呼ぶ側が決める


def test_NASのマウントは保存領域を作り直してマウントし_接続できなければ警告(setup):
    platform, provisioner, production_id = setup
    add_mount(platform, production_id, "team")
    provisioner.run_provisioning(production_id, first=True)
    volume = f"applab-prod-{production_id}-nas-1"
    by_target = {m["Target"]: m for m in platform.docker.specs[f"applab-prod-{production_id}"].mounts}
    assert (by_target["/mnt/nas/team"]["Type"], by_target["/mnt/nas/team"]["Source"]) == ("volume", volume)
    assert row(platform, production_id)["warning_nas"] is False
    platform.nas.reachable = False
    provisioner.run_provisioning(production_id, first=False)
    by_target = {m["Target"]: m for m in platform.docker.specs[f"applab-prod-{production_id}"].mounts}
    assert by_target["/mnt/nas/team"] == {"Type": "tmpfs", "Target": "/mnt/nas/team", "ReadOnly": True}
    assert row(platform, production_id)["warning_nas"] is True


def test_使わなくなったNASの保存領域を消す(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    platform.nas.volumes["old-volume"] = "x"
    provisioner.run_provisioning(production_id, first=False, obsolete_volumes=["old-volume"])
    assert "old-volume" not in platform.nas.volumes


def test_入れ子のDockerを起動できなければ警告を立てて稼働中にする(setup):
    platform, provisioner, production_id = setup
    platform.docker.docker_status = "failed"
    assert provisioner.run_provisioning(production_id, first=True) is True
    values = row(platform, production_id)
    assert (values["state"], values["warning_docker"]) == ("running", True)


def test_入れ子のDockerの結果は最長60秒待つ(setup):
    platform, provisioner, production_id = setup
    platform.docker.docker_status = ""
    provisioner.run_provisioning(production_id, first=True)
    assert row(platform, production_id)["warning_docker"] is True
    assert 58 <= sum(platform.clock.sleeps) <= 62


def test_コンテナを起動できなければ作成はエラー(setup):
    platform, provisioner, production_id = setup
    platform.docker.failures["start_container"] = DockerError("boom")
    assert provisioner.run_provisioning(production_id, first=True) is False
    values = row(platform, production_id)
    assert (values["state"], values["error_message"], values["busy_operation"]) == ("error", "本番環境を作れませんでした", None)


def test_作り直しで起動できなければ失敗を返し状態は変えない(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    platform.docker.failures["create_container"] = DockerError("boom")
    assert provisioner.run_provisioning(production_id, first=False) is False
    assert row(platform, production_id)["state"] == "running"


def test_停止と上限の変更(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    provisioner.update_limits(production_id, 4, 2)
    assert platform.docker.resources[f"applab-prod-{production_id}"] == ("4g", 2_000_000_000)
    provisioner.stop_container(production_id)
    assert ("stop_container", f"applab-prod-{production_id}", 30) in platform.docker.calls
    assert provisioner.container_running(production_id) is False


def test_片付けの順と対象が無ければ何もしない(setup):
    platform, provisioner, production_id = setup
    add_mount(platform, production_id, "team")
    provisioner.run_provisioning(production_id, first=True)
    volume = f"applab-prod-{production_id}-nas-1"
    platform.docker.calls.clear()
    provisioner.teardown(production_id, [volume])
    names = platform.docker.names()
    assert names == ["remove_container", "disconnect_network", "disconnect_network", "remove_network"]
    assert volume not in platform.nas.volumes
    assert not os.path.exists(os.path.join(platform.settings.prod_state_dir, str(production_id)))
    assert f"applab-prod-{production_id}" not in platform.docker.containers
    provisioner.teardown(production_id, [volume])


def test_片付けの途中の失敗は伝える(setup):
    platform, provisioner, production_id = setup
    provisioner.run_provisioning(production_id, first=True)
    platform.nas.remove_error = NasError("boom")
    with pytest.raises(NasError):
        provisioner.teardown(production_id, ["v"])
