"""E2E テストの共通の部品。基盤一式（Caddy、基盤、SMB サーバー）を本物の Docker で動かして確かめる。"""

import base64
import json
import os
import shlex
import socket
import time
import uuid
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
MOCK_GIT = "http://mock-git:8000"
REAL_SET_URL = os.environ.get("E2E_SET_REPOSITORY_URL", "")
REAL_AI_URL = os.environ.get("E2E_AI_BASE_URL", "")
REAL_AI_KEY = os.environ.get("E2E_AI_KEY", "") or "local"
REAL_AI_MODEL = os.environ.get("E2E_AI_MODEL", "")
CREATE_TIMEOUT = 180
# 片付けと NAS の用意に使う使い捨てのコンテナのイメージ（基盤のイメージ。名前で指す）
HELPER_IMAGE = f"{STACK}-applab"

client = docker.from_env()


# ---- 設定ファイルと基盤の起動し直し ----

def base_settings() -> dict[str, Any]:
    """テストの基準の設定。mock モードでは模擬の Git サーバーのセットを使う。"""
    if MODE == "mock":
        sets = [
            {"name": "with-prompt", "description": "最初の指示文を持つセット", "url": f"{MOCK_GIT}/with-prompt.git"},
            {"name": "no-prompt", "description": "最初の指示文を持たないセット", "url": f"{MOCK_GIT}/no-prompt.git"},
            {"name": "private-set", "description": "アクセストークンが要るセット", "url": f"{MOCK_GIT}/private.git",
             "token_env": "E2E_SET_TOKEN"},
            {"name": "broken", "description": "取得できないセット", "url": f"{MOCK_GIT}/missing.git"},
        ]
    else:
        sets = [{"name": "broken", "description": "取得できないセット", "url": "http://127.0.0.1:9/missing.git"}]
        if REAL_SET_URL:
            sets = [
                {"name": "with-prompt", "description": "最初の指示文を持つセット", "url": REAL_SET_URL},
                {"name": "no-prompt", "description": "新しい版の確認に使うセット", "url": REAL_SET_URL},
                *sets,
            ]
    return {
        "skill_sets": sets,
        "announcements": [],
        "max_environments_per_user": 3,
        "environment_memory": "4g",
        "environment_cpus": 2,
        "max_published_apps_per_environment": 5,
        "default_permission_mode": "auto",
    }


def write_settings(settings: dict[str, Any]) -> None:
    """設定ファイルを書く（JSON は YAML としても読める）。"""
    with open(SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, ensure_ascii=False, indent=2)


def stack_container(role: str) -> Any:
    """基盤のコンテナ（caddy、applab、samba、mock-git）を返す。"""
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


def cleanup_stack() -> None:
    """テストが残した環境のコンテナ、ネットワーク、保存領域を消し、基盤のデータを空にする。"""
    for container in client.containers.list(all=True, filters={"name": f"{STACK}-env-"}):
        container.remove(force=True, v=True)
    applab = stack_container("applab")
    samba = stack_container("samba")
    caddy = stack_container("caddy")
    for network in client.networks.list(names=[f"{STACK}-envnet-"]):
        if not network.name.startswith(f"{STACK}-envnet-"):
            continue
        for member in (applab, caddy):
            try:
                network.disconnect(member, force=True)
            except docker.errors.APIError:
                pass
        network.remove()
    for volume in client.volumes.list(filters={"name": f"{STACK}-nas-"}):
        volume.remove(force=True)
    applab.stop(timeout=20)
    samba.stop(timeout=10)
    client.containers.run(
        HELPER_IMAGE,
        ["sh", "-c", "rm -rf /d/* /w/* /s/* /m/*"],
        volumes={
            f"{STACK}-data": {"bind": "/d", "mode": "rw"},
            f"{STACK}-workspaces": {"bind": "/w", "mode": "rw"},
            f"{STACK}-env-state": {"bind": "/s", "mode": "rw"},
            f"{STACK}-samba-state": {"bind": "/m", "mode": "rw"},
        },
        remove=True,
    )
    samba.start()
    applab.start()


@pytest.fixture(scope="session", autouse=True)
def stack() -> Iterator[None]:
    """テストの始めと終わりに、前回と今回のテストが作ったものを消す。"""
    write_settings(base_settings())
    cleanup_stack()
    wait_platform()
    yield
    write_settings(base_settings())
    cleanup_stack()
    wait_platform()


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


def create_environment(api: Api, name: str, set_name: Optional[str] = None, wait: bool = True) -> dict[str, Any]:
    """環境を作る。稼働中になるまで待つ。"""
    response = api.post("/api/environments", {"name": name, "set_name": set_name})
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


def run_in_environment(
    environment_id: int,
    command: str,
    user: str = "node",
    detach: bool = False,
    extra_environment: Optional[dict[str, str]] = None,
) -> tuple[int, str]:
    """環境のコンテナの中でコマンドを実行し、終了コードと出力を返す。"""
    home = "/home/node" if user == "node" else "/root"
    result = environment_container(environment_id).exec_run(
        ["bash", "-c", command],
        user=user,
        environment={"HOME": home, **(extra_environment or {})},
        workdir="/workspace",
        detach=detach,
    )
    if detach:
        return 0, ""
    return int(result.exit_code), result.output.decode("utf-8", errors="replace")


def applab(environment_id: int, *arguments: str, cwd: str = "/workspace") -> tuple[int, str, str]:
    """環境のコンテナの中で、環境の利用者（node）として、作業フォルダで ``applab`` を実行する。

    Returns:
        終了コード、標準出力、標準エラー出力。
    """
    command = "applab " + " ".join(shlex.quote(argument) for argument in arguments)
    result = environment_container(environment_id).exec_run(
        ["bash", "-c", command], user="node", environment={"HOME": "/home/node"}, workdir=cwd, demux=True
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
    code, output = run_in_environment(environment_id, "git init -q /workspace")
    assert code == 0, output
    if ignore_dotenv:
        write_in_environment(environment_id, "/workspace/.gitignore", ".env\n")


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


# ---- セットのリポジトリ ----

def add_set_version(set_name: str) -> None:
    """セットのリポジトリに新しい版（コミット）を足す。

    mock モードでは模擬の Git サーバーの中で足し、real モードでは本物のリポジトリに push する。
    """
    if MODE == "mock":
        result = stack_container("mock-git").exec_run(["python", "mock_git_server.py", "add-version", set_name])
        assert result.exit_code == 0, result.output
        return
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as work:
        commands = [
            ["git", "clone", "--quiet", "--depth", "1", REAL_SET_URL, work],
            ["sh", "-c", f"mkdir -p {work}/workspace && date +%s%N > {work}/workspace/VERSION.txt"],
            ["git", "-C", work, "add", "-A"],
            ["git", "-C", work, "-c", "user.name=e2e", "-c", "user.email=e2e@example.test", "commit", "--quiet",
             "-m", "E2E: 新しい版"],
            ["git", "-C", work, "push", "--quiet", "origin", "HEAD"],
        ]
        for command in commands:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=60)
            assert completed.returncode == 0, completed.stderr
