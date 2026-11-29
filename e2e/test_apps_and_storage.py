"""アプリの公開と関門、公開アプリの上限、SMB 共有、NAS のマウント、入れ子の Docker のシナリオ。"""

import json
from typing import Any, Callable

import httpx
import jwt
import pytest
import smbclient
from conftest import (
    BASE,
    HOST,
    PASSWORD,
    Api,
    body_text,
    can_connect,
    create_environment,
    environment_address,
    environment_container,
    open_page,
    resume_environment,
    run_in_environment,
    run_on_nas,
    smb_can_list,
    smb_path,
    smb_session,
    start_echo_app,
    stop_environment,
    ui_login,
    unique,
    wait_state,
    wait_until,
)

NOT_RUNNING = "アプリは現在動いていません"
COMPOSE_FILE = """
services:
  web:
    image: busybox:1.37
    command: sh -c "mkdir -p /www && echo compose-app-ok > /www/index.html && httpd -f -p 8000 -h /www"
    ports:
      - "8000:8000"
    restart: unless-stopped
  worker:
    image: busybox:1.37
    command: sh -c "while true; do sleep 5; done"
    restart: unless-stopped
"""


def _open_detail(page: Any, environment_id: int) -> None:
    page.goto(f"{BASE}/environments/{environment_id}")
    page.get_by_test_id("app-name-input").wait_for()


def _register_app(page: Any, name: str, port: str) -> None:
    page.get_by_test_id("app-name-input").fill(name)
    page.get_by_test_id("app-port-input").fill(port)
    page.get_by_test_id("app-register").click()


def _text_of(page: Any, url: str) -> str:
    page.goto(url)
    return body_text(page)


def test_app_publishing_and_gate(
    browser: Any, make_user: Callable[..., dict[str, str]], login: Callable[..., Any]
) -> None:
    """アプリを公開でき、関門が開ける人だけを通し、署名付きの証明書を渡すこと。"""
    owner, user_b, user_c = make_user("owner"), make_user("userb", ai=False), make_user("userc", ai=False)
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    start_echo_app(environment["id"])
    app_name = "stock-viewer"

    # 1. 環境の詳細画面で、名前とポート 8000 で公開アプリを登録する → URL が発行される
    page_a = login(owner)
    _open_detail(page_a, environment["id"])
    _register_app(page_a, app_name, "8000")
    row = page_a.get_by_test_id(f"app-row-{app_name}")
    row.wait_for()
    url = row.get_by_test_id("app-url").get_attribute("href")
    assert url and url.startswith(f"http://{HOST}:")
    assert row.get_by_test_id(f"app-viewer-{owner['username']}").count() == 1
    assert row.get_by_test_id("app-visibility-specified").is_checked()

    # 2. ログインしていないブラウザで URL を開く → ログイン画面になる
    page_b = open_page(browser)
    page_b.goto(url)
    page_b.wait_for_url(lambda current: "/login" in current)
    page_b.get_by_test_id("login-username").wait_for()

    # 3. B でログインする → このアプリを開く権限がありません
    ui_login(page_b, user_b["username"], PASSWORD)
    page_b.wait_for_url(lambda current: current.startswith(url.rstrip("/")))
    assert "このアプリを開く権限がありません" in body_text(page_b)

    # 4. A で開ける人に B を足す
    row.get_by_test_id("app-viewer-input").fill(user_b["username"])
    row.get_by_test_id("app-viewer-add").click()
    row.get_by_test_id(f"app-viewer-{user_b['username']}").wait_for()
    row.get_by_test_id("app-viewer-input").fill("no-such-user")
    row.get_by_test_id("app-viewer-add").click()
    wait_until(lambda: "その利用者は登録されていません" in body_text(page_a), 10, what="登録されていない利用者の文言")

    # 5. B で URL を開く → アプリが表示される
    headers = json.loads(_text_of(page_b, url))
    assert "x-platform-identity" in headers

    # 6. アプリに渡された証明書を、公開鍵の配布の API で取得した鍵で確かめる
    keys = httpx.get(f"{BASE}/api/signing-keys", timeout=10).json()["keys"]
    token = headers["x-platform-identity"]
    key = next(k for k in keys if k["kid"] == jwt.get_unverified_header(token)["kid"])
    claims = jwt.decode(token, jwt.PyJWK(key).key, algorithms=["RS256"], issuer="applab")
    assert claims["sub"] == user_b["username"]
    assert claims["name"] == user_b["display_name"]
    assert claims["app"] == app_name
    assert 0 < claims["exp"] - claims["iat"] <= 300
    # アプリが受け取ったクッキーに基盤のログインのクッキーが無く、送り先のヘッダーも渡らない
    assert "applab_session" not in headers.get("cookie", "")
    assert "x-applab-upstream" not in headers
    # 利用者が付けた偽のヘッダーは、基盤の値で置き換わる
    forged = page_b.context.request.get(url, headers={"X-Platform-Identity": "forged", "X-Applab-Upstream": "x:1"})
    forged_headers = forged.json()
    assert forged_headers["x-platform-identity"] != "forged"
    assert jwt.decode(
        forged_headers["x-platform-identity"], jwt.PyJWK(key).key, algorithms=["RS256"], issuer="applab"
    )["sub"] == user_b["username"]

    # 7. A で開ける人の範囲を「登録者全員」にし、C で開く
    page_c = login(user_c)
    assert "このアプリを開く権限がありません" in _text_of(page_c, url)
    row.get_by_test_id("app-visibility-all").check()
    wait_until(
        lambda: api.get(f"/api/environments/{environment['id']}").json()["apps"][0]["visibility"] == "all",
        10,
        what="開ける人の範囲の切り替え",
    )
    assert "x-platform-identity" in json.loads(_text_of(page_c, url))

    # 8. A の環境を停止し、B で開く
    stop_environment(api, environment["id"])
    assert NOT_RUNNING in _text_of(page_b, url)

    # 9. 環境を再開する。アプリがそのポートで待ち受けていないあいだも同じ文言になる
    resume_environment(api, environment["id"])
    assert NOT_RUNNING in _text_of(page_b, url)
    # A で公開を取り下げて、B で開く
    page_a.reload()
    row.get_by_test_id("app-unpublish").click()
    wait_until(lambda: page_a.get_by_test_id(f"app-row-{app_name}").count() == 0, 10, what="公開の取り下げ")
    assert "このアプリは公開されていません" in _text_of(page_b, url)
    page_b.context.close()


def test_app_publishing_limits(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """公開アプリの入力チェックと上限、関門を通らない経路が無いこと。"""
    owner = make_user("limits")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    page = login(owner)
    _open_detail(page, environment["id"])

    def error_after(name: str, port: str) -> str:
        _register_app(page, name, port)
        page.get_by_test_id("app-form-error").wait_for()
        return str(page.get_by_test_id("app-form-error").inner_text())

    # 1. ポート番号 80、同じ名前、同じポート番号でそれぞれ登録する
    assert "1024〜65535" in error_after("app-low", "80")
    _register_app(page, "app-one", "8000")
    page.get_by_test_id("app-row-app-one").wait_for()
    assert "その名前の公開アプリがあります" in error_after("app-one", "8001")
    assert "そのポート番号は登録済みです" in error_after("app-two", "8000")

    # 2. 公開アプリを 5 つ登録し、6 つ目を登録する
    for index in range(2, 6):
        assert api.post(
            f"/api/environments/{environment['id']}/apps", {"name": f"app-{index}", "port": 8000 + index}
        ).status_code == 200
    assert "公開アプリは 5 個までです" in error_after("app-six", "8100")
    apps = api.get(f"/api/environments/{environment['id']}").json()["apps"]
    assert len(apps) == 5
    assert len({a["public_port"] for a in apps}) == 5

    # 3. 関門を通らずに、環境のコンテナのアドレスとポートへ直接つなぐ → 届かない
    start_echo_app(environment["id"])
    address = environment_address(environment["id"])
    assert not can_connect(address, 8000)
    assert not can_connect(address, 3001)
    container = environment_container(environment["id"])
    container.reload()
    assert not container.attrs["HostConfig"].get("PortBindings")
    assert not any("docker.sock" in (m.get("Source") or "") for m in container.attrs["Mounts"])


def test_workspace_smb_share(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """作業フォルダを SMB 共有で開け、権限が効くこと。"""
    owner, user_b, user_c = make_user("owner"), make_user("userb", ai=False), make_user("userc", ai=False)
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    share = f"{owner['username']}-{environment['name']}"
    page = login(owner)
    _open_detail(page, environment["id"])
    assert f"\\\\{HOST}\\{share}" in page.get_by_test_id("share-path").inner_text()

    # 1. A のユーザー名とパスワードで接続し、ファイルを置く
    smb_session(owner["username"], PASSWORD)
    with smbclient.open_file(smb_path(share, "from-pc.txt"), mode="w") as handle:
        handle.write("hello from pc")
    smbclient.reset_connection_cache()

    # 2. 環境の中でそのファイルを確かめる
    assert run_in_environment(environment["id"], "cat /workspace/from-pc.txt")[1] == "hello from pc"
    assert run_in_environment(environment["id"], "stat -c %u /workspace/from-pc.txt")[1].strip() == "1000"
    assert run_in_environment(environment["id"], "echo more >> /workspace/from-pc.txt")[0] == 0

    # 3. B で同じ共有に接続する → 接続できない
    assert not smb_can_list(user_b["username"], PASSWORD, share)

    # 4. A で詳細画面から B に「読み取りだけ」を与える
    page.get_by_test_id("share-user-input").fill(user_b["username"])
    page.get_by_test_id("share-new-permission").select_option("read")
    page.get_by_test_id("share-add").click()
    page.get_by_test_id(f"share-row-{user_b['username']}").wait_for()

    # 5. B で接続し、ファイルを読み、書き込みを試す
    smb_session(user_b["username"], PASSWORD)
    with smbclient.open_file(smb_path(share, "from-pc.txt"), mode="r") as handle:
        assert "hello from pc" in handle.read()
    with pytest.raises(Exception):
        with smbclient.open_file(smb_path(share, "by-b.txt"), mode="w") as handle:
            handle.write("x")
    smbclient.reset_connection_cache()
    assert run_in_environment(environment["id"], "test -e /workspace/by-b.txt")[0] != 0

    # 6. A で B を「読み書き」に変え、B で書き込む
    page.get_by_test_id(f"share-permission-{user_b['username']}").select_option("write")
    wait_until(
        lambda: any(
            p["username"] == user_b["username"] and p["permission"] == "write"
            for p in api.get(f"/api/environments/{environment['id']}").json()["share"]["permissions"]
        ),
        10,
        what="権限の変更",
    )
    smb_session(user_b["username"], PASSWORD)
    with smbclient.open_file(smb_path(share, "by-b.txt"), mode="w") as handle:
        handle.write("written by b")
    smbclient.reset_connection_cache()
    assert run_in_environment(environment["id"], "cat /workspace/by-b.txt")[1] == "written by b"

    # 7. C で接続する → 接続できない
    assert not smb_can_list(user_c["username"], PASSWORD, share)
    # 登録されていない利用者と、持ち主の権限は指定できない
    assert "その利用者は登録されていません" in api.put(
        f"/api/environments/{environment['id']}/share-permissions/no-such-user", {"permission": "read"}
    ).json()["message"]
    assert "持ち主の権限は変えられません" in api.delete(
        f"/api/environments/{environment['id']}/share-permissions/{owner['username']}"
    ).json()["message"]


def _wait_recreated(api: Api, environment_id: int) -> None:
    """作り直しが始まって（作成中になって）から、稼働中に戻るまで待つ。"""
    wait_until(
        lambda: api.get(f"/api/environments/{environment_id}").json()["state"] == "creating", 15, 0.3, "作り直しの開始"
    )
    wait_state(api, environment_id, "running")


@pytest.mark.real_only
def test_nas_mount_by_command(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の中から applab nas で NAS のマウントを頼め、範囲の外は断られること（real モードだけ）。"""
    owner = make_user("nas")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    folder, late = unique("e2e"), unique("e2e-late")
    assert run_in_environment(env_id, "echo keep > /workspace/keep.txt")[0] == 0
    # テスト用のフォルダを、NAS の検証用フォルダの下に作る（終わりに消す）
    code, output = run_on_nas(f"mkdir -p {folder}/sub && echo from-nas > {folder}/seed.txt")
    assert code == 0, output
    try:
        # 1. 一覧
        assert run_in_environment(env_id, "applab nas list") == (0, "マウントはありません\n")

        # 2. アプリ用フォルダの中のフォルダを /mnt/nas/data に追加する
        code, output = run_in_environment(env_id, f"applab nas add {folder} /mnt/nas/data")
        assert code == 0 and "環境を作り直します。会話が中断します" in output and "依頼を受け付けました" in output
        _wait_recreated(api, env_id)

        # 3. 作業フォルダのファイルが残り、NAS に読み書きできる
        assert run_in_environment(env_id, "cat /workspace/keep.txt")[1].strip() == "keep"
        assert api.get(f"/api/environments/{env_id}").json()["warnings"] == []
        assert run_in_environment(env_id, "cat /mnt/nas/data/seed.txt")[1].strip() == "from-nas"
        assert run_in_environment(env_id, "echo from-env > /mnt/nas/data/e2e.txt")[0] == 0
        assert run_on_nas(f"cat {folder}/e2e.txt")[1].strip() == "from-env"

        # 4. 一覧のコマンドと、環境の詳細画面に同じ内容が出る
        assert f"{folder}\t/mnt/nas/data\t読み書き" in run_in_environment(env_id, "applab nas list")[1]
        page = login(owner)
        _open_detail(page, env_id)
        assert "/mnt/nas/data" in page.get_by_test_id("nas-row").first.inner_text()

        # 5、6. 範囲の外と、決まりに合わないマウント先は終了コード 1 で断られ、環境は作り直されない
        for arguments, reason in (
            ("../outside /mnt/nas/x", "アプリ用フォルダの外は指定できません"),
            (f"{folder}/../.. /mnt/nas/x", "アプリ用フォルダの外は指定できません"),
            (f"{folder} /etc/x", "マウント先は /mnt/nas/ の下にしてください"),
            (f"{folder} /mnt/nas/data", "そのマウント先は使われています"),
        ):
            code, output = run_in_environment(env_id, f"applab nas add {arguments}")
            assert code == 1 and reason in output, (arguments, output)
        detail = api.get(f"/api/environments/{env_id}").json()
        assert detail["state"] == "running" and len(detail["nas_mounts"]) == 1

        # 7. 読み取りだけで別のフォルダを追加し、書き込みを試す
        assert run_in_environment(env_id, f"applab nas add {folder}/sub /mnt/nas/ro --read-only")[0] == 0
        _wait_recreated(api, env_id)
        assert run_in_environment(env_id, "ls /mnt/nas/ro")[0] == 0
        assert run_in_environment(env_id, "touch /mnt/nas/ro/x")[0] != 0
        assert f"{folder}/sub\t/mnt/nas/ro\t読み取りだけ" in run_in_environment(env_id, "applab nas list")[1]

        # 10. NAS に接続できないマウント（NAS 側のフォルダがまだ無い）を含めて起動する
        #     → 環境は稼働中になり、書き込みは失敗し、詳細画面に警告が出る
        assert run_in_environment(env_id, f"applab nas add {late} /mnt/nas/late")[0] == 0
        _wait_recreated(api, env_id)
        assert run_in_environment(env_id, "touch /mnt/nas/late/x")[0] != 0
        assert run_in_environment(env_id, "ls -A /mnt/nas/late")[1].strip() == ""
        _open_detail(page, env_id)
        wait_until(lambda: page.get_by_test_id("detail-warning").count() >= 1, 10, what="警告の表示")
        assert "NAS に接続できませんでした" in body_text(page)
        assert run_in_environment(env_id, "cat /mnt/nas/data/e2e.txt")[1].strip() == "from-env"

        # 11. 接続できるようにして、環境を停止して再開する → NAS に読み書きできる
        assert run_on_nas(f"mkdir -p {late}")[0] == 0
        stop_environment(api, env_id)
        detail = resume_environment(api, env_id)
        assert "NAS に接続できませんでした" not in detail["warnings"]
        assert run_in_environment(env_id, "echo ok > /mnt/nas/late/late.txt && cat /mnt/nas/late/late.txt")[1].strip() == "ok"

        # 8. 6 件目を追加する
        for index in (4, 5):
            assert run_in_environment(env_id, f"applab nas add {folder} /mnt/nas/m{index}")[0] == 0
            _wait_recreated(api, env_id)
        code, output = run_in_environment(env_id, f"applab nas add {folder} /mnt/nas/m6")
        assert code == 1 and "マウントは 5 件までです" in output

        # 9. 環境の中で NAS の部署共通アカウントを探す → 見つからない
        #    部署共通アカウントの値を環境の中へ持ち込まないよう、環境の中の情報を取り出して、テストの側で探す
        secrets = _nas_secrets()
        code, output = run_in_environment(
            env_id,
            "env; cat /proc/1/environ | tr '\\0' '\\n'; cat /proc/mounts; "
            "cat /home/node/.claude/settings.json /home/node/.git-credentials 2>/dev/null; "
            "grep -rIh -i -e nas -e cifs -e smb /etc/fstab /etc/environment /run/applab 2>/dev/null",
            user="root",
        )
        assert code == 0 or output
        for name in ("NAS_PASSWORD", "NAS_USERNAME", "NAS_HOST"):
            assert name not in output
        assert secrets["password"] not in output
        assert "password=" not in output

        # 12. /mnt/nas/data を解除する
        code, output = run_in_environment(env_id, "applab nas remove /mnt/nas/data")
        assert code == 0 and "環境を作り直します。会話が中断します" in output
        _wait_recreated(api, env_id)
        assert run_in_environment(env_id, "test -e /mnt/nas/data/e2e.txt")[0] != 0
        assert "/mnt/nas/data" not in run_in_environment(env_id, "applab nas list")[1]
        code, output = run_in_environment(env_id, "applab nas remove /mnt/nas/data")
        assert code == 1 and "そのマウントはありません" in output
        assert run_in_environment(env_id, "cat /workspace/keep.txt")[1].strip() == "keep"
    finally:
        # テストが NAS に作ったフォルダとファイルを消す
        run_on_nas(f"rm -rf {folder} {late}")


def _nas_secrets() -> dict[str, str]:
    """NAS の部署共通アカウントを、基盤のコンテナから読む（環境の中に無いことを確かめるため）。"""
    from conftest import _nas_settings

    nas = _nas_settings()
    return {"username": nas["NAS_USERNAME"], "password": nas["NAS_PASSWORD"]}


def _start_compose_app(environment_id: int) -> None:
    code, output = run_in_environment(
        environment_id,
        "mkdir -p /workspace/capp && cat > /workspace/capp/compose.yaml <<'YAMLEOF'\n" + COMPOSE_FILE + "\nYAMLEOF\n"
        "cd /workspace/capp && docker compose up -d 2>&1",
    )
    assert code == 0, output
    wait_until(
        lambda: run_in_environment(
            environment_id, "cd /workspace/capp && docker compose ps --status running -q | wc -l"
        )[1].strip()
        == "2",
        60,
        what="compose の 2 つのコンテナの起動",
    )


def test_nested_docker_compose_app(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の中で docker compose のアプリを動かして公開でき、再開のあとも動き続けること。"""
    owner = make_user("nested")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    assert api.get(f"/api/environments/{env_id}").json()["warnings"] == []

    # 1. Web とワーカーの 2 つのコンテナからなる compose のアプリを起動する
    _start_compose_app(env_id)

    # 2. 環境の詳細画面で、ポート 8000 で公開アプリを登録して URL を開く
    page = login(owner)
    _open_detail(page, env_id)
    _register_app(page, "compose-app", "8000")
    row = page.get_by_test_id("app-row-compose-app")
    row.wait_for()
    url = row.get_by_test_id("app-url").get_attribute("href")
    viewer = login(owner)
    assert "compose-app-ok" in _text_of(viewer, url)

    # 3. 環境を停止して再開し、何も操作せずに URL を開く
    stop_environment(api, env_id)
    resume_environment(api, env_id)
    wait_until(lambda: "compose-app-ok" in _text_of(viewer, url), 60, 2, "再開のあとのアプリの表示")
    assert "busybox" in run_in_environment(env_id, "docker image ls")[1]

    # 5. 上限を超えるメモリを確保する入れ子のコンテナを起動する → そのコンテナだけが止められる
    code, output = run_in_environment(env_id, "docker run --rm busybox:1.37 awk 'BEGIN { while (1) { a[i++] = sprintf(\"%1000000s\", \"x\") } }' 2>&1")
    assert code == 137, output
    environment_container(env_id).reload()
    assert environment_container(env_id).status == "running"
    wait_until(lambda: "compose-app-ok" in _text_of(viewer, url), 30, 2, "メモリの上限のあとのアプリの表示")

    # 6. 共通のスキルに docker compose の案内がある
    assert run_in_environment(env_id, "grep -c restart ~/.claude/skills/docker-compose-app/SKILL.md")[0] == 0

    # 7. 入れ子の Docker が起動できない状態にして、環境を停止して再開する
    code, output = run_in_environment(
        env_id, "mv /var/lib/docker/volumes /var/lib/docker/volumes.keep && touch /var/lib/docker/volumes", user="root"
    )
    assert code == 0, output
    stop_environment(api, env_id)
    detail = resume_environment(api, env_id)
    assert detail["state"] == "running"
    assert run_in_environment(env_id, "docker ps")[0] != 0
    _open_detail(page, env_id)
    wait_until(lambda: page.get_by_test_id("detail-warning").count() >= 1, 10, what="警告の表示")
    assert "Docker を起動できませんでした" in body_text(page)

    # 8. 起動できない状態を戻し、環境を停止して再開する
    code, output = run_in_environment(
        env_id, "rm /var/lib/docker/volumes && mv /var/lib/docker/volumes.keep /var/lib/docker/volumes", user="root"
    )
    assert code == 0, output
    stop_environment(api, env_id)
    detail = resume_environment(api, env_id)
    assert "Docker を起動できませんでした" not in detail["warnings"]
    wait_until(lambda: "compose-app-ok" in _text_of(viewer, url), 60, 2, "戻したあとのアプリの表示")


@pytest.mark.real_only
def test_nested_docker_after_recreation(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """NAS のマウントの追加による作り直しのあとも、compose のアプリとイメージが残ること（real モードだけ）。"""
    owner = make_user("nested")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    _start_compose_app(env_id)
    app = api.post(f"/api/environments/{env_id}/apps", {"name": "compose-app", "port": 8000}).json()
    viewer = login(owner)
    assert "compose-app-ok" in _text_of(viewer, app["url"])

    # 4. NAS のフォルダのマウントを追加し、稼働中に戻ったら、何も操作せずに URL を開き、イメージの一覧を見る
    folder = unique("e2e")
    assert run_on_nas(f"mkdir -p {folder}")[0] == 0
    try:
        assert run_in_environment(env_id, f"applab nas add {folder} /mnt/nas/data")[0] == 0
        _wait_recreated(api, env_id)
        assert api.get(f"/api/environments/{env_id}").json()["warnings"] == []
        wait_until(lambda: "compose-app-ok" in _text_of(viewer, app["url"]), 60, 2, "作り直しのあとのアプリの表示")
        assert "busybox" in run_in_environment(env_id, "docker image ls")[1]
        assert run_in_environment(env_id, "cd /workspace/capp && docker compose ps --status running -q | wc -l")[1].strip() == "2"
    finally:
        run_on_nas(f"rm -rf {folder}")
