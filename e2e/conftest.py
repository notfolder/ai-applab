"""E2E テストの共通の部品。基盤一式（Caddy、基盤、SMB サーバー）を本物の Docker で動かして確かめる。"""

import base64
import json
import os
import shlex
import socket
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Iterator, Optional

import docker
import httpx
import pytest
import smbclient

MODE = os.environ.get("E2E_MODE", "mock")
STACK = os.environ["E2E_STACK_NAME"]
HOST = os.environ["E2E_PUBLIC_HOST"]
PORT = int(os.environ["E2E_PUBLIC_PORT"])
BASE = f"http://{HOST}:{PORT}"
ADMIN_USERNAME = os.environ["E2E_ADMIN_USERNAME"]
ADMIN_PASSWORD = os.environ["E2E_ADMIN_PASSWORD"]
PASSWORD = "password-1234"
SETTINGS_FILE = "/work/config/settings.yaml"
MOCK_AI_URL = os.environ.get("E2E_MOCK_AI_URL", "")
MOCK_AI_KEY = "mock-ai-key-1234"
REAL_AI_URL = os.environ.get("E2E_AI_BASE_URL", "")
REAL_AI_KEY = os.environ.get("E2E_AI_KEY", "") or "local"
REAL_AI_MODEL = os.environ.get("E2E_AI_MODEL", "")
CREATE_TIMEOUT = 180
MAILPIT = os.environ.get("E2E_MAILPIT_URL", "http://mailpit:8025")
PRODUCTION_APP_DIR = os.path.join(os.path.dirname(__file__), "apps", "production-app")
RELEASE_TIMEOUT = 900
# 本番環境の操作（再起動、リリースと自動で前の版に戻す操作など）が終わるのを待つ上限の秒数
OPERATION_TIMEOUT = 600
# 後片付けで同時に消す数（コンテナ、ネットワーク、保存領域のそれぞれ）
CLEANUP_WORKERS = 8
# 後片付けでコンテナの削除を Docker に断られたときに試す回数と、試し直す前に待つ秒数
CONTAINER_REMOVE_ATTEMPTS = 3
CONTAINER_REMOVE_RETRY_SECONDS = 5
# 基盤が消している途中のコンテナが消え終わるのを待つ上限の秒数
CONTAINER_GONE_TIMEOUT = 120
# mock モードだけ基準の設定に書く秒数（監視の間隔と送り直しの待ち時間は要件の 10 分の 1。real モードは書かない）
MOCK_INTERVALS = {
    "monitor_interval_seconds": 6,
    "notification_retry_wait_seconds": 6,
    "startup_wait_unit_seconds": 30,
}
# 片付けと NAS の用意に使う使い捨てのコンテナのイメージ（基盤のイメージ。名前で指す）
HELPER_IMAGE = f"{STACK}-applab"
# テスト用のセット（設定ファイルの基準の設定に、この順で並べる）。リポジトリは E2E の Git サーバーに、テストの始めに作る。
# files が None のセットはリポジトリを作らない（取得に失敗する）。token が真のセットはアクセストークンを求める
TEST_SKILL_SETS: dict[str, dict[str, Any]] = {
    "s1": {"repository": "public-set-s1", "description": "スキルを 2 つ持つセット",
           "files": {"skills/s1-a/SKILL.md": "s1-a", "skills/s1-b/SKILL.md": "s1-b", "README.md": "s1 の説明"}},
    "s2": {"repository": "public-set-s2", "description": "スキルを 1 つ持つセット",
           "files": {"skills/s2-a/SKILL.md": "s2-a"}},
    "t1": {"repository": "public-set-t1", "description": "新しい版の確認に使うセット",
           "files": {"skills/t1-a/SKILL.md": "t1-a"}},
    "t2": {"repository": "public-set-t2", "description": "新しい版を足すセット",
           "files": {"skills/t2-a/SKILL.md": "t2-a"}},
    "isdd": {"repository": "public-set-isdd", "description": "同じグループのセット", "group": "AI開発フロー",
             "files": {"skills/isdd-a/SKILL.md": "isdd-a"}},
    "ai-dlc": {"repository": "public-set-ai-dlc", "description": "同じグループのセット", "group": "AI開発フロー",
               "files": {"skills/ai-dlc-a/SKILL.md": "ai-dlc-a"}},
    "guide": {"repository": "public-set-guide", "description": "名前がぶつかるセット",
              "files": {"skills/g-a/SKILL.md": "g-a"}},
    "dup": {"repository": "public-set-dup", "description": "名前がぶつかるセット",
            "files": {"skills/g-a/SKILL.md": "g-a（dup）"}},
    "common-dup": {"repository": "public-set-common-dup", "description": "共通のスキルと同じ名前のスキルを持つセット",
                   "files": {"skills/nas-mount/SKILL.md": "nas-mount（common-dup）"}},
    "bad": {"repository": "public-set-bad", "description": "skills/ 以外のファイルを持つセット",
            "files": {"skills/b-a/SKILL.md": "b-a", "CLAUDE.md": "置けないファイル"}},
    "private-set": {"repository": "set-private", "description": "アクセストークンが要るセット", "token": True,
                    "files": {"skills/p-a/SKILL.md": "p-a"}},
    "broken": {"repository": "public-set-missing", "description": "取得できないセット", "files": None},
}
# 基盤から E2E の Git サーバーに届く URL（compose の中のサービス名）
SET_GIT_URL = "http://app-git:8000/git"
# E2E のアプリのリポジトリを置く Git サーバー（app-git）。環境の中からは host.docker.internal で届く
APP_GIT_PORT = int(os.environ.get("E2E_APP_GIT_PORT", "18096"))
APP_GIT_HOST = f"host.docker.internal:{APP_GIT_PORT}"
# テストのたびに作って消す Git サーバー用の固定の値（e2e/git-server/git-users と同じ）
APP_GIT_TOKEN = "e2e-app-git-token"
APP_GIT_HEADER = "Authorization: Basic " + base64.b64encode(f"oauth2:{APP_GIT_TOKEN}".encode()).decode()

client = docker.from_env()


# ---- 設定ファイルと基盤の起動し直し ----

def skill_set_entry(name: str) -> dict[str, Any]:
    """テスト用のセットの、設定ファイルのセットの定義（基盤からは compose の中のサービス名で届く URL）。"""
    definition = TEST_SKILL_SETS[name]
    entry: dict[str, Any] = {
        "name": name,
        "description": definition["description"],
        "url": f"{SET_GIT_URL}/{definition['repository']}.git",
    }
    if definition.get("group"):
        entry["group"] = definition["group"]
    if definition.get("token"):
        entry["token_env"] = "E2E_SET_TOKEN"
    return entry


def base_settings() -> dict[str, Any]:
    """テストの基準の設定。両方のモードで、E2E の Git サーバーのテスト用のセットを表の順に並べる。"""
    settings: dict[str, Any] = {
        "skill_sets": [skill_set_entry(name) for name in TEST_SKILL_SETS],
        "announcements": [],
        "max_environments_per_user": 3,
        "environment_memory": "4g",
        "environment_cpus": 2,
        "max_published_apps_per_environment": 5,
        "default_permission_mode": "auto",
    }
    if MODE == "mock":
        settings.update(MOCK_INTERVALS)
    return settings


def monitor_wait_seconds(minutes: float) -> float:
    """要件の待ち時間（分）を、設定の監視の間隔に合わせた秒数にする（要件の時間 × 監視の間隔 ÷ 60）。"""
    return minutes * 60 * base_settings().get("monitor_interval_seconds", 60) / 60


def write_settings(settings: dict[str, Any]) -> None:
    """設定ファイルを書く（JSON は YAML としても読める）。"""
    with open(SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, ensure_ascii=False, indent=2)


def stack_container(role: str) -> Any:
    """基盤のコンテナ（caddy、applab、samba）と、テスト用のサービスのコンテナ（app-git など）を返す。"""
    return client.containers.get(f"{STACK}-{role}")


def wait_until(check: Callable[[], Any], timeout: float = 60, interval: float = 1.0, what: str = "条件") -> Any:
    """条件が成り立つまで待つ。"""
    deadline = time.monotonic() + timeout
    last: Any = None
    while time.monotonic() < deadline:
        try:
            last = check()
            if last:
                return last
        except Exception as error:  # 起動の途中の失敗は待つ
            last = error
        time.sleep(interval)
    raise AssertionError(f"{what} が {timeout} 秒以内に成り立ちませんでした（最後の値: {last!r}）")


def wait_platform() -> None:
    """基盤の画面用のポートが応答するまで待つ。"""
    wait_until(lambda: httpx.get(f"{BASE}/api/signing-keys", timeout=3).status_code == 200, 90, what="基盤の起動")


def restart_platform() -> None:
    """基盤のコンテナを起動し直す（設定ファイルを読み直させる）。"""
    stack_container("applab").restart(timeout=20)
    wait_platform()


def run_in_parallel(action: Callable[[Any], None], items: list[Any]) -> None:
    """同じ種類の後片付けを、スレッドで同時に行う（同時に CLEANUP_WORKERS 個まで）。

    どれかが失敗したら、ほかが終わるのを待ってから、その例外を上げる。
    """
    if not items:
        return
    with ThreadPoolExecutor(max_workers=CLEANUP_WORKERS) as pool:
        for future in [pool.submit(action, item) for item in items]:
            future.result()


def remove_container(container: Any) -> None:
    """コンテナを消す。Docker が止める合図の終わりを受け取れなかったと断ったときは、待って消し直す。
    基盤が消している途中（409）なら、消え終わるのを待つ。

    入れ子の Docker を持つコンテナを同時に止めると、Docker が「止めた通知を受け取れなかった」と 500 を返すことがある
    （コンテナはその少しあとに止まる）。CONTAINER_REMOVE_ATTEMPTS 回断られたら、その例外を上げる。
    """
    for attempt in range(1, CONTAINER_REMOVE_ATTEMPTS + 1):
        try:
            container.remove(force=True, v=True)
            return
        except docker.errors.NotFound:
            return
        except docker.errors.APIError as error:
            if error.status_code == 409:  # 基盤が消している途中（環境と本番環境の削除）。消え終わるのを待つ
                wait_until(lambda: _container_gone(container), CONTAINER_GONE_TIMEOUT, 2,
                           what=f"コンテナ {container.name} が消え終わること")
                return
            if attempt == CONTAINER_REMOVE_ATTEMPTS:
                raise
            time.sleep(CONTAINER_REMOVE_RETRY_SECONDS)


def _container_gone(container: Any) -> bool:
    try:
        client.containers.get(container.id)
    except docker.errors.NotFound:
        return True
    return False


def remove_volume(volume: Any) -> None:
    """保存領域を消す。一覧を取ったあとに基盤が消していれば、何もしない。"""
    try:
        volume.remove(force=True)
    except docker.errors.NotFound:
        pass


def cleanup_stack() -> None:
    """テストが残した環境と本番環境のコンテナ、ネットワーク、保存領域を消し、基盤のデータを空にする。

    コンテナ、ネットワーク、保存領域の順に、種類ごとにまとめて同時に消す。種類ごとの数と時間を出す
    （pytest の -s で見える）。
    """
    started = time.monotonic()
    containers = [
        container
        for prefix in (f"{STACK}-env-", f"{STACK}-prod-")
        for container in client.containers.list(all=True, filters={"name": prefix})
        if container.name.startswith(prefix)
    ]
    run_in_parallel(remove_container, containers)
    after_containers = time.monotonic()
    applab = stack_container("applab")
    samba = stack_container("samba")
    caddy = stack_container("caddy")

    def remove_network(network: Any) -> None:
        for member in (applab, caddy):
            try:
                network.disconnect(member, force=True)
            except docker.errors.APIError:
                pass
        try:
            network.remove()
        except docker.errors.NotFound:  # 一覧を取ったあとに基盤が消した（消えていればよい）
            pass

    networks = [
        network
        for prefix in (f"{STACK}-envnet-", f"{STACK}-prod-")
        for network in client.networks.list(names=[prefix])
        if network.name.startswith(prefix)
    ]
    run_in_parallel(remove_network, networks)
    after_networks = time.monotonic()
    volumes = [
        volume
        for prefix in (f"{STACK}-nas-", f"{STACK}-prod-")
        for volume in client.volumes.list(filters={"name": prefix})
        if volume.name.startswith(prefix) and volume.name != f"{STACK}-prod-state"
    ]
    run_in_parallel(remove_volume, volumes)
    after_volumes = time.monotonic()
    print(
        f"\n後片付けの内訳: コンテナ {len(containers)} 個 {after_containers - started:.1f} 秒、"
        f"ネットワーク {len(networks)} 個 {after_networks - after_containers:.1f} 秒、"
        f"保存領域 {len(volumes)} 個 {after_volumes - after_networks:.1f} 秒",
        flush=True,
    )
    applab.stop(timeout=20)
    samba.stop(timeout=10)
    client.containers.run(
        HELPER_IMAGE,
        ["sh", "-c", "rm -rf /d/* /w/* /s/* /m/* /p/*"],
        volumes={
            f"{STACK}-data": {"bind": "/d", "mode": "rw"},
            f"{STACK}-workspaces": {"bind": "/w", "mode": "rw"},
            f"{STACK}-env-state": {"bind": "/s", "mode": "rw"},
            f"{STACK}-samba-state": {"bind": "/m", "mode": "rw"},
            f"{STACK}-prod-state": {"bind": "/p", "mode": "rw"},
        },
        remove=True,
    )
    samba.start()
    applab.start()


@pytest.fixture(scope="session", autouse=True)
def stack() -> Iterator[None]:
    """テストの始めと終わりに、前回と今回のテストが作ったものを消す。始めにテスト用のセットを作る。"""
    write_settings(base_settings())
    create_test_skill_sets()
    timed_cleanup("始め")
    wait_platform()
    yield
    write_settings(base_settings())
    timed_cleanup("終わり")
    wait_platform()


def timed_cleanup(when: str) -> None:
    """後片付けを行い、かかった時間を出す（pytest の -s で見える）。"""
    started = time.monotonic()
    cleanup_stack()
    print(f"\n後片付け（{when}）: {time.monotonic() - started:.1f} 秒", flush=True)


# ---- API ----

class Api:
    """基盤の API を、1 人の利用者のログインで呼ぶ。"""

    def __init__(self, username: str, password: str) -> None:
        self.username = username
        self.password = password
        self.http = httpx.Client(base_url=BASE, headers={"Origin": BASE}, timeout=30)
        response = self.http.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text

    def get(self, path: str) -> httpx.Response:
        return self.http.get(path)

    def post(self, path: str, body: Optional[dict[str, Any]] = None) -> httpx.Response:
        return self.http.post(path, json=body or {})

    def put(self, path: str, body: Optional[dict[str, Any]] = None) -> httpx.Response:
        return self.http.put(path, json=body or {})

    def delete(self, path: str, body: Optional[dict[str, Any]] = None) -> httpx.Response:
        return self.http.request("DELETE", path, json=body or {})


@pytest.fixture(scope="session")
def admin_api(stack: None) -> Api:
    """最初の管理者でログインした API。"""
    return Api(ADMIN_USERNAME, ADMIN_PASSWORD)


def unique(prefix: str) -> str:
    """テストごとに重ならない名前を作る。"""
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


@pytest.fixture
def make_user(admin_api: Api) -> Callable[..., dict[str, str]]:
    """利用者を登録する関数を返す。"""

    def _make(prefix: str = "user", ai: bool = True) -> dict[str, str]:
        username = unique(prefix)
        display_name = f"テスト {username}"
        response = admin_api.post(
            "/api/users", {"username": username, "display_name": display_name, "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
        user = {"id": response.json()["id"], "username": username, "display_name": display_name, "password": PASSWORD}
        if ai:
            configure_ai(Api(username, PASSWORD))
        return user

    return _make


def configure_ai(api: Api, **extra: Any) -> None:
    """接続設定の AI の接続方式を登録する。mock モードでは模擬の AI サーバーを接続先にする。"""
    if MODE == "mock":
        body = {"ai_mode": "endpoint", "ai_base_url": MOCK_AI_URL, "ai_key": MOCK_AI_KEY}
    elif REAL_AI_URL:
        # real モードで、接続先を指定できる AI（この Mac の中のローカル LLM など）があるとき
        body = {"ai_mode": "endpoint", "ai_base_url": REAL_AI_URL, "ai_key": REAL_AI_KEY, "ai_model": REAL_AI_MODEL}
    else:
        body = {"ai_mode": "subscription"}
    body.update(extra)
    response = api.put("/api/connection-settings", body)
    assert response.status_code == 200, response.text


def wait_state(api: Api, environment_id: int, state: str, timeout: float = CREATE_TIMEOUT) -> dict[str, Any]:
    """環境が指定の状態になり、実行中の操作が無くなるまで待つ。"""

    def check() -> Any:
        body = api.get(f"/api/environments/{environment_id}").json()
        if body.get("state") == "error" and state != "error":
            raise AssertionError(f"環境がエラーになりました: {body.get('error_message')}")
        return body if body.get("state") == state and not body.get("busy") else None

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(1)
    raise AssertionError(f"環境 {environment_id} が {timeout} 秒以内に {state} になりませんでした")


def create_environment(
    api: Api, name: str, set_names: Any = None, wait: bool = True, repository_url: Optional[str] = None
) -> dict[str, Any]:
    """環境を作る。稼働中になるまで待つ。リポジトリの URL があれば、作業フォルダへ clone させる。

    セットの名前は、名前の一覧か、1 つなら文字列で渡す。
    """
    if isinstance(set_names, str):
        set_names = [set_names]
    body: dict[str, Any] = {"name": name, "set_names": list(set_names or [])}
    if repository_url is not None:
        body["repository_url"] = repository_url
    response = api.post("/api/environments", body)
    assert response.status_code == 200, response.text
    environment = response.json()
    return wait_state(api, environment["id"], "running") if wait else environment


def delete_environment(api: Api, environment: dict[str, Any]) -> None:
    """環境を削除し、一覧から消えるまで待つ。"""
    response = api.delete(f"/api/environments/{environment['id']}", {"name": environment["name"]})
    assert response.status_code == 200, response.text
    wait_until(
        lambda: all(e["id"] != environment["id"] for e in api.get("/api/environments").json()),
        90,
        what="環境の削除",
    )


def stop_environment(api: Api, environment_id: int) -> None:
    """環境を停止し、停止中になるまで待つ。"""
    assert api.post(f"/api/environments/{environment_id}/stop").status_code == 200
    wait_state(api, environment_id, "stopped", 90)


def resume_environment(api: Api, environment_id: int) -> dict[str, Any]:
    """環境を再開し、稼働中になるまで待つ。"""
    assert api.post(f"/api/environments/{environment_id}/resume").status_code == 200
    return wait_state(api, environment_id, "running")


# ---- 環境のコンテナの中 ----

def environment_container(environment_id: int) -> Any:
    """環境のコンテナを返す。"""
    return client.containers.get(f"{STACK}-env-{environment_id}")


def app_dir(environment_id: int) -> str:
    """環境の作業フォルダ（``/workspace/<環境の名前>``）を、環境のコンテナの環境変数 ``APPLAB_APP_DIR`` から読む。

    環境の番号は、削除したあとの新しい環境で使い回されることがあるので、覚えておかずに毎回コンテナから読む。
    """
    container = environment_container(environment_id)
    pairs = (item.split("=", 1) for item in container.attrs["Config"]["Env"] if "=" in item)
    value = dict(pairs).get("APPLAB_APP_DIR", "")
    assert value.startswith("/workspace/"), value
    return value


def app_path(environment_id: int, relative: str = "") -> str:
    """作業フォルダの中の場所を作る。"""
    return app_dir(environment_id) + ("/" + relative.lstrip("/") if relative else "")


def run_in_environment(
    environment_id: int,
    command: str,
    user: str = "node",
    detach: bool = False,
    extra_environment: Optional[dict[str, str]] = None,
) -> tuple[int, str]:
    """環境のコンテナの中で、作業フォルダでコマンドを実行し、終了コードと出力を返す。"""
    home = "/home/node" if user == "node" else "/root"
    result = environment_container(environment_id).exec_run(
        ["bash", "-c", command],
        user=user,
        environment={"HOME": home, **(extra_environment or {})},
        workdir=app_dir(environment_id),
        detach=detach,
    )
    if detach:
        return 0, ""
    return int(result.exit_code), result.output.decode("utf-8", errors="replace")


def applab(environment_id: int, *arguments: str, cwd: Optional[str] = None) -> tuple[int, str, str]:
    """環境のコンテナの中で、環境の利用者（node）として、作業フォルダ（既定）で ``applab`` を実行する。

    Returns:
        終了コード、標準出力、標準エラー出力。
    """
    command = "applab " + " ".join(shlex.quote(argument) for argument in arguments)
    result = environment_container(environment_id).exec_run(
        ["bash", "-c", command],
        user="node",
        environment={"HOME": "/home/node"},
        workdir=cwd or app_dir(environment_id),
        demux=True,
    )
    stdout, stderr = result.output
    return (
        int(result.exit_code),
        (stdout or b"").decode("utf-8", errors="replace"),
        (stderr or b"").decode("utf-8", errors="replace"),
    )


def write_in_environment(environment_id: int, path: str, text: str) -> None:
    """環境のコンテナの中に、環境の利用者（node）としてファイルを書く（``.env`` や ``.gitignore`` など）。"""
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    code, output = run_in_environment(environment_id, f"printf %s {encoded} | base64 -d > {shlex.quote(path)}")
    assert code == 0, output


def make_workspace_repository(environment_id: int, ignore_dotenv: bool = True) -> None:
    """作業フォルダそのものを Git リポジトリにする。既定では ``.gitignore`` に ``.env`` を書く。"""
    code, output = run_in_environment(environment_id, f"git init -q {shlex.quote(app_dir(environment_id))}")
    assert code == 0, output
    if ignore_dotenv:
        write_in_environment(environment_id, app_path(environment_id, ".gitignore"), ".env\n")


# ---- E2E のアプリのリポジトリを置く Git サーバー（app-git） ----

def app_git_url(name: str) -> str:
    """E2E の Git サーバーのリポジトリの、環境の中から届く URL。"""
    return f"http://{APP_GIT_HOST}/git/{name}.git"


def create_app_repository(name: Optional[str] = None) -> str:
    """E2E の Git サーバーに、既定のブランチ main の空のリポジトリを作り、環境の中から届く URL を返す。

    名前を ``private-`` で始めると、テスト用のアクセストークンでは読めないリポジトリになる。
    """
    repository = name or unique("app")
    result = stack_container("app-git").exec_run(
        ["git", "init", "-q", "--bare", "--initial-branch=main", f"/srv/git/{repository}.git"]
    )
    assert result.exit_code == 0, result.output
    return app_git_url(repository)


def create_public_app_repository(name: Optional[str] = None) -> str:
    """E2E の Git サーバーに、認証なしで読み書きできる、既定のブランチ main の空のリポジトリを作る。

    名前を ``public-`` で始め、認証の無い要求でも push を受け付けるよう、リポジトリの設定の
    ``http.receivepack`` を真にする。

    Returns:
        環境の中から届く URL。
    """
    repository = name or unique("public-app")
    assert repository.startswith("public-")
    container = stack_container("app-git")
    path = f"/srv/git/{repository}.git"
    result = container.exec_run(["git", "init", "-q", "--bare", "--initial-branch=main", path])
    assert result.exit_code == 0, result.output
    result = container.exec_run(["git", "-C", path, "config", "http.receivepack", "true"])
    assert result.exit_code == 0, result.output
    return app_git_url(repository)


def run_in_app_git(command: str) -> tuple[int, str]:
    """E2E の Git サーバーのコンテナの中でコマンドを実行する（別の作業コピーからの push などの準備）。"""
    result = stack_container("app-git").exec_run(["sh", "-c", command])
    return int(result.exit_code), result.output.decode("utf-8", errors="replace")


def git_with_token(environment_id: int, arguments: str) -> tuple[int, str]:
    """環境の中の作業フォルダで、E2E の Git サーバーのアクセストークンのヘッダーを付けて ``git`` を実行する。

    E2E の Git サーバーは HTTP なので、環境の起動スクリプトが HTTPS 向けに用意した git の認証は使えないため。
    """
    return run_in_environment(
        environment_id,
        f"GIT_TERMINAL_PROMPT=0 git -c http.extraHeader={shlex.quote(APP_GIT_HEADER)} {arguments}",
    )


def set_origin(environment_id: int, url: str) -> None:
    """作業フォルダのリポジトリのリモート ``origin`` を置く（あれば付け替える）。"""
    quoted = shlex.quote(url)
    code, output = run_in_environment(
        environment_id, f"git remote add origin {quoted} 2>/dev/null || git remote set-url origin {quoted}"
    )
    assert code == 0, output


def push_to_default_branch(environment_id: int, url: Optional[str] = None, source: str = "HEAD") -> str:
    """作業フォルダの ``origin`` を E2E の Git サーバーに置き（無ければリポジトリを作る）、既定のブランチ main に push する。

    Returns:
        ``origin`` の URL。
    """
    code, current = run_in_environment(environment_id, "git remote get-url origin")
    origin = url or (current.strip() if code == 0 and current.strip() else create_app_repository())
    set_origin(environment_id, origin)
    code, output = git_with_token(environment_id, f"push -q origin {shlex.quote(source)}:refs/heads/main")
    assert code == 0, output
    return origin


def ensure_pushed_workspace(environment_id: int) -> str:
    """作業フォルダを Git リポジトリにし、コミットが無ければ空のコミットを作り、既定のブランチに push する。

    リモートに既定のブランチがあれば push しない。本番環境を作る前の準備に使う。

    Returns:
        ``origin`` の URL。
    """
    directory = shlex.quote(app_dir(environment_id))
    code, output = run_in_environment(
        environment_id,
        f"test -d {directory}/.git || git init -q {directory}; "
        "git rev-parse --verify -q HEAD >/dev/null || "
        "git -c user.name=e2e -c user.email=e2e@example.test commit -q --allow-empty -m first",
    )
    assert code == 0, output
    code, current = run_in_environment(environment_id, "git remote get-url origin")
    if code == 0 and current.strip():
        code, heads = git_with_token(environment_id, "ls-remote --heads origin main")
        if code == 0 and heads.strip():
            return current.strip()
    return push_to_default_branch(environment_id)


def environment_address(environment_id: int) -> str:
    """環境のコンテナの、環境専用のネットワークの中のアドレスを返す。"""
    container = environment_container(environment_id)
    container.reload()
    networks = container.attrs["NetworkSettings"]["Networks"]
    return str(next(iter(networks.values()))["IPAddress"])


def can_connect(address: str, port: int, timeout: float = 3.0) -> bool:
    """テスト用のコンテナから、指定のアドレスとポートへ直接つなげるかを返す。"""
    try:
        with socket.create_connection((address, port), timeout=timeout):
            return True
    except OSError:
        return False


ECHO_APP = r'''
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({k.lower(): v for k, v in self.headers.items()}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass

HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
'''


def start_echo_app(environment_id: int) -> None:
    """環境の中で、受け取った通信のヘッダーを表示するアプリをポート 8000 で動かす。"""
    code, output = run_in_environment(
        environment_id, "cat > /tmp/echo_app.py <<'PYEOF'\n" + ECHO_APP + "\nPYEOF"
    )
    assert code == 0, output
    run_in_environment(environment_id, "python3 /tmp/echo_app.py", detach=True)
    wait_until(
        lambda: run_in_environment(environment_id, "curl -s -o /dev/null localhost:8000")[0] == 0,
        20,
        what="ヘッダーを表示するアプリの起動",
    )


# ---- SMB 共有 ----

def smb_path(share: str, name: str = "") -> str:
    """SMB サーバーの共有の中のパスを作る。"""
    return rf"\\samba\{share}" + (rf"\{name}" if name else "")


def smb_session(username: str, password: str) -> None:
    """SMB サーバーに、指定の利用者でつなぎ直す。"""
    smbclient.reset_connection_cache()
    smbclient.register_session("samba", username=username, password=password, port=445)


def smb_can_list(username: str, password: str, share: str) -> bool:
    """指定の利用者で共有に接続して一覧を取れるかを返す。"""
    try:
        smb_session(username, password)
        smbclient.listdir(smb_path(share))
        return True
    except Exception:
        return False
    finally:
        smbclient.reset_connection_cache()


# ---- 画面 ----

def open_page(browser: Any, locale: str = "ja-JP") -> Any:
    """ほかの利用者と分かれた、新しいブラウザーの画面を開く。ブラウザの言語は ``locale`` で決める。"""
    context = browser.new_context(locale=locale)
    context.set_default_timeout(15000)
    return context.new_page()


def ui_login(page: Any, username: str, password: str, expect_success: bool = True) -> None:
    """ログイン画面でログインする。"""
    if "/login" not in page.url:
        page.goto(f"{BASE}/login")
    page.get_by_test_id("login-username").fill(username)
    page.get_by_test_id("login-password").fill(password)
    page.get_by_test_id("login-submit").click()
    if expect_success:
        page.wait_for_url(lambda url: "/login" not in url)


@pytest.fixture
def login(browser: Any) -> Iterator[Callable[[dict[str, str]], Any]]:
    """利用者ごとに分かれた画面を開いてログインする関数を返す。"""
    pages: list[Any] = []

    def _login(user: dict[str, str]) -> Any:
        page = open_page(browser)
        pages.append(page)
        ui_login(page, user["username"], user["password"])
        return page

    yield _login
    for page in pages:
        page.context.close()


def body_text(page: Any) -> str:
    """画面に表示されている文字を返す。"""
    return str(page.locator("body").inner_text())


ENTER_PATH = "/__applab_enter"


def open_environment_screen(page: Any, environment: dict[str, Any]) -> Any:
    """ログインした画面で、環境の画面の URL を開き、入るためのページを通って claudecodeui の先頭が出るまで待つ。"""
    page.goto(environment["screen_url"])
    page.wait_for_url(lambda url: ENTER_PATH not in url)
    page.wait_for_load_state("networkidle")
    page.locator("textarea").first.wait_for()
    return page


def ask_in_conversation(screen: Any, message: str) -> None:
    """claudecodeui の画面の入力欄に頼みごとを書いて送る（新しい会話の画面で呼ぶと、新しい会話を始める）。"""
    box = screen.locator("textarea").first
    box.click()
    box.fill(message)
    box.press("Enter")


def cli(*arguments: str) -> tuple[int, str]:
    """基盤のコンテナの中で、管理用のコマンドを実行する。"""
    result = stack_container("applab").exec_run(["python", "-m", "applab.cli", *arguments], demux=True)
    stdout, stderr = result.output
    text = (stdout or b"").decode("utf-8", errors="replace") + (stderr or b"").decode("utf-8", errors="replace")
    return int(result.exit_code), text


# ---- NAS（real モードだけ） ----

def _nas_settings() -> dict[str, str]:
    """基盤のコンテナに渡された NAS の接続先を読む。値はテストの出力に出さない。"""
    container = stack_container("applab")
    container.reload()
    pairs = (item.split("=", 1) for item in container.attrs["Config"]["Env"] if "=" in item)
    return {key: value for key, value in pairs if key.startswith("NAS_")}


def run_on_nas(command: str) -> tuple[int, str]:
    """アプリ用フォルダ（検証用フォルダ）をマウントした使い捨てのコンテナで、コマンドを実行する。

    フォルダの用意と、テストが作ったものの片付けに使う。作業の場所は ``/nas``。
    """
    nas = _nas_settings()
    options = [
        f"addr={nas['NAS_HOST']}",
        f"username={nas['NAS_USERNAME']}",
        f"password={nas['NAS_PASSWORD']}",
        "uid=1000",
        "gid=1000",
        "vers=3.0",
    ]
    if nas.get("NAS_DOMAIN"):
        options.append(f"domain={nas['NAS_DOMAIN']}")
    volume_name = f"{STACK}-nas-helper-{uuid.uuid4().hex[:6]}"
    device = "//" + nas["NAS_HOST"] + "/" + nas["NAS_SHARE"].strip("/") + "/" + nas["NAS_APP_FOLDER"].strip("/")
    volume = client.volumes.create(
        name=volume_name, driver="local", driver_opts={"type": "cifs", "device": device, "o": ",".join(options)}
    )
    try:
        output = client.containers.run(
            HELPER_IMAGE,
            ["sh", "-c", command],
            volumes={volume_name: {"bind": "/nas", "mode": "rw"}},
            working_dir="/nas",
            remove=True,
            stderr=True,
        )
        return 0, output.decode("utf-8", errors="replace")
    except docker.errors.ContainerError as error:
        return int(error.exit_status), (error.stderr or b"").decode("utf-8", errors="replace")
    finally:
        volume.remove(force=True)


# ---- セットのリポジトリ（E2E の Git サーバーのテスト用のセット） ----

def _files_script(files: dict[str, str]) -> str:
    """ファイルの一覧を、作業コピーに書くシェルのコマンドにする（中身は base64 で渡す）。"""
    commands = []
    for relative, content in files.items():
        encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
        quoted = shlex.quote(relative)
        commands.append(f"mkdir -p \"$(dirname {quoted})\" && printf %s {encoded} | base64 -d > {quoted}")
    return " && ".join(commands)


def create_test_skill_sets() -> None:
    """E2E の Git サーバーに、テスト用のセットのリポジトリを作り直す（既定のブランチ main の bare のリポジトリ）。

    E2E の Git サーバーのコンテナの中で、作業コピーに中身を書いてコミットし、bare のリポジトリに push する。
    前回のテストが足した版は、作り直しで消える。
    """
    scripts = []
    for definition in TEST_SKILL_SETS.values():
        bare = f"/srv/git/{definition['repository']}.git"
        scripts.append(f"rm -rf {bare}")
        if definition["files"] is None:
            continue
        work = f"/tmp/e2e-set-{definition['repository']}"
        scripts.append(
            f"rm -rf {work} && git init -q --bare --initial-branch=main {bare} && mkdir -p {work} && cd {work}"
            f" && git init -q --initial-branch=main && {_files_script(definition['files'])} && git add -A"
            " && git -c user.name=e2e -c user.email=e2e@example.test commit -q -m 'E2E: テスト用のセット'"
            f" && git push -q {bare} HEAD:main && cd / && rm -rf {work}"
        )
    result = stack_container("app-git").exec_run(["sh", "-c", "set -e; " + "; ".join(scripts)])
    assert result.exit_code == 0, result.output.decode("utf-8", errors="replace")


def add_set_version(set_name: str) -> None:
    """テスト用のセットのリポジトリに新しい版（コミット）を足す。

    E2E の Git サーバーのコンテナの中で、最初のスキルのフォルダの ``SKILL.md`` を書き換えてコミットし、push する。
    """
    definition = TEST_SKILL_SETS[set_name]
    skill = sorted(path for path in definition["files"] if path.startswith("skills/"))[0]
    bare = f"/srv/git/{definition['repository']}.git"
    work = f"/tmp/e2e-version-{definition['repository']}"
    script = (
        f"set -e; rm -rf {work}; git clone -q {bare} {work}; cd {work}; date +%s%N >> {shlex.quote(skill)}; git add -A;"
        " git -c user.name=e2e -c user.email=e2e@example.test commit -q -m 'E2E: 新しい版';"
        f" git push -q origin HEAD:main; cd /; rm -rf {work}"
    )
    result = stack_container("app-git").exec_run(["sh", "-c", script])
    assert result.exit_code == 0, result.output.decode("utf-8", errors="replace")


# ---- テスト用のメールサーバー（Mailpit） ----

def clear_mail() -> None:
    """テスト用のメールサーバーに届いたメールを空にする。"""
    response = httpx.delete(f"{MAILPIT}/api/v1/messages", timeout=10)
    assert response.status_code == 200, response.text


def mail_messages() -> list[dict[str, Any]]:
    """テスト用のメールサーバーに届いたメールの一覧（新しい順）を返す。"""
    response = httpx.get(f"{MAILPIT}/api/v1/messages", params={"limit": 200}, timeout=10)
    assert response.status_code == 200, response.text
    return list(response.json().get("messages") or [])


def mails_to(address: str, subject_suffix: str = "") -> list[dict[str, Any]]:
    """宛先と、件名の終わりの文言で、届いたメールを絞る。"""
    return [
        message
        for message in mail_messages()
        if any(item.get("Address") == address for item in message.get("To") or [])
        and str(message.get("Subject", "")).endswith(subject_suffix)
    ]


def mail_text(message: dict[str, Any]) -> str:
    """メールの本文（テキスト）を返す。"""
    response = httpx.get(f"{MAILPIT}/api/v1/message/{message['ID']}", timeout=10)
    assert response.status_code == 200, response.text
    return str(response.json().get("Text", ""))


def wait_for_mail(address: str, subject_suffix: str, timeout: float = 120, count: int = 1) -> list[dict[str, Any]]:
    """宛先と件名の終わりの文言に合うメールが count 通以上届くまで待つ。"""
    return wait_until(
        lambda: (found if len(found := mails_to(address, subject_suffix)) >= count else None),
        timeout,
        2,
        what=f"メール「{subject_suffix}」",
    )


# ---- 本番環境 ----

GIT_FOR_PRODUCTION = {
    "git_kind": "gitlab",
    "git_host": APP_GIT_HOST,
    "git_token": APP_GIT_TOKEN,
    "git_user_name": "e2e user",
}


def register_address(api: Api, address: str) -> None:
    """接続設定に Git の接続先とメールアドレスを登録する（AI の接続方式は今のまま。Git の接続先は E2E の Git サーバー）。"""
    current = api.get("/api/connection-settings").json()
    body = {
        "ai_mode": current["ai_mode"],
        "ai_base_url": current["ai_base_url"],
        "ai_key": "",
        "ai_model": current["ai_model"],
        **GIT_FOR_PRODUCTION,
        "git_user_email": address,
    }
    response = api.put("/api/connection-settings", body)
    assert response.status_code == 200, response.text


def production_of(api: Api, environment_id: int) -> dict[str, Any]:
    """本番環境の詳細を返す。"""
    response = api.get(f"/api/environments/{environment_id}/production")
    assert response.status_code == 200, response.text
    return dict(response.json())


def wait_production(
    api: Api, environment_id: int, state: str = "running", timeout: float = RELEASE_TIMEOUT, **expected: Any
) -> dict[str, Any]:
    """本番環境が指定の状態になり、実行中の操作が無くなるまで待つ（expected の項目も一致するまで）。"""

    def check() -> Any:
        body = production_of(api, environment_id)
        if body.get("state") != state or body.get("busy"):
            return None
        return body if all(body.get(key) == value for key, value in expected.items()) else None

    return wait_until(check, timeout, 2, what=f"本番環境が {state} になること")


def wait_production_operation(api: Api, environment_id: int, timeout: float = OPERATION_TIMEOUT) -> dict[str, Any]:
    """本番環境の操作が終わる（状態が「動作中」か「起動しなかった」になり、実行中の操作が無くなる）まで待つ。"""

    def check() -> Any:
        body = production_of(api, environment_id)
        if body.get("state") not in ("running", "startup_failed") or body.get("busy"):
            return None
        return body

    return wait_until(check, timeout, 2, what="本番環境の操作が終わること")


def create_production(api: Api, environment_id: int) -> dict[str, Any]:
    """作業フォルダをリモートの既定のブランチに push 済みにしてから本番環境を作り、稼働中になるまで待つ。"""
    ensure_pushed_workspace(environment_id)
    response = api.post(f"/api/environments/{environment_id}/production")
    assert response.status_code == 200, response.text
    return wait_production(api, environment_id, "running", 180)


def production_container(production_id: int) -> Any:
    """本番環境のコンテナを返す。"""
    return client.containers.get(f"{STACK}-prod-{production_id}")


def run_in_production(production_id: int, command: str) -> tuple[int, str]:
    """本番環境のコンテナの中でコマンドを実行する（テストの準備と確かめのため）。"""
    result = production_container(production_id).exec_run(["sh", "-c", command])
    return int(result.exit_code), result.output.decode("utf-8", errors="replace")


def commit_production_app(
    environment_id: int, version: str, broken: bool = False, message: str = "", push: bool = True
) -> str:
    """テスト用のアプリを作業フォルダに置き、版の文字列を書き換えてコミットし、既定のブランチに push する。

    コミットを返す。broken なら、Web のサービスがすぐ終わる（起動しない）版にする。push が偽なら push しない。
    """
    directory = shlex.quote(app_dir(environment_id))
    code, output = run_in_environment(environment_id, f"test -d {directory}/.git || git init -q {directory}")
    assert code == 0, output
    write_in_environment(environment_id, app_path(environment_id, ".gitignore"), ".env\n")
    for name in ("compose.yaml", ".env.example", "Dockerfile", "web.sh"):
        with open(os.path.join(PRODUCTION_APP_DIR, name), encoding="utf-8") as handle:
            text = handle.read()
        if name == "web.sh":
            text = text.replace('VERSION="version-1"', f'VERSION="{version}"')
        if name == "compose.yaml" and broken:
            text = text.replace("    build: .\n", '    build: .\n    command: ["sh", "-c", "exit 1"]\n')
        write_in_environment(environment_id, app_path(environment_id, name), text)
    code, output = run_in_environment(
        environment_id,
        "git add -A && git -c user.name=e2e -c user.email=e2e@example.test commit -q --allow-empty -m "
        + shlex.quote(message or version)
        + " && git rev-parse HEAD",
    )
    assert code == 0, output
    commit = output.strip().splitlines()[-1]
    if push:
        push_to_default_branch(environment_id)
    return commit


def set_basic_dotenv(environment_id: int, password: str = "db-secret-pass-9876") -> None:
    """テスト用のアプリが要る本番の .env の項目を、環境の中のコマンドで置く。"""
    write_in_environment(environment_id, app_path(environment_id, ".env"), f"APPLAB_PROD_DB_PASSWORD={password}\n")
    for arguments in (
        ("prod", "env", "secret", "DB_PASSWORD"),
        ("prod", "env", "set", "DB_MAX_CONNECTIONS", "50"),
        ("prod", "env", "set", "WEB_PORT", "8000"),
        ("prod", "env", "set", "WEB_MEMORY", "256m"),
    ):
        code, out, err = applab(environment_id, *arguments)
        assert code == 0, out + err


def http_get(url: str, cookies: Optional[dict[str, str]] = None, timeout: float = 15) -> httpx.Response:
    """URL を開く（公開アプリの関門を通るときはログインのクッキーを付ける）。"""
    return httpx.get(url, cookies=cookies or {}, timeout=timeout, follow_redirects=False)


def app_cookies(api: Api) -> dict[str, str]:
    """利用者のログインのクッキー（公開アプリの関門を通るため）。"""
    return dict(api.http.cookies)


# ---- 本番環境のシナリオの共通の準備 ----

def owner_with_address(make_user: Callable[..., dict[str, str]], prefix: str = "prod") -> tuple[dict[str, str], Api, str]:
    """Git の接続先（E2E の Git サーバー）とメールアドレスを登録した持ち主を作る。"""
    owner = make_user(prefix)
    api = Api(owner["username"], PASSWORD)
    address = f"{owner['username']}@example.com"
    register_address(api, address)
    return owner, api, address


def released_production(
    api: Api, environment_id: int, version: str = "version-1", wait_minutes: int = 0
) -> tuple[dict[str, Any], str]:
    """テスト用のアプリをコミットして既定のブランチに push し、本番環境を作り、公開アプリ web と本番の .env を
    用意して、リリースする。"""
    commit = commit_production_app(environment_id, version)
    production = create_production(api, environment_id)
    code, out, err = applab(environment_id, "app", "add", "web", "8000", "--prod")
    assert code == 0, out + err
    set_basic_dotenv(environment_id)
    if wait_minutes:
        assert applab(environment_id, "prod", "wait", str(wait_minutes))[0] == 0
    code, out, err = applab(environment_id, "prod", "release")
    assert code == 0, out + err
    wait_production(api, environment_id, "running", last_result="リリースしました")
    detail = production_of(api, environment_id)
    assert detail["current"]["commit"] == commit
    return detail, commit


def app_url(detail: dict[str, Any]) -> str:
    return str(detail["apps"][0]["url"])


def page_text(page: Any, url: str) -> str:
    page.goto(url)
    return body_text(page)
