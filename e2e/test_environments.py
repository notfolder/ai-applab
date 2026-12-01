"""環境の作成、連絡とセットの新しい版、作成のエラー、操作、持ち主だけの操作のシナリオ。"""

import json
import time
from typing import Any, Callable

import httpx
from conftest import (
    BASE,
    CREATE_TIMEOUT,
    MODE,
    PASSWORD,
    REAL_SET_URL,
    Api,
    add_set_version,
    base_settings,
    body_text,
    can_connect,
    create_environment,
    delete_environment,
    environment_address,
    environment_container,
    restart_platform,
    resume_environment,
    run_in_environment,
    stack_container,
    start_echo_app,
    stop_environment,
    unique,
    wait_platform,
    wait_state,
    wait_until,
    write_settings,
)

NOT_OWNER = "この環境を操作する権限がありません"
UPDATE_NOTICE = "セットに新しい版があります。使うには環境を作り直してください"
COMMON_SKILLS = ("nas-mount", "app-publishing", "git-merge-request", "docker-compose-app", "platform-settings")


COUNT_AI_REPLIES = """
import glob, json, os
count = 0
for path in glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")):
    for line in open(path, encoding="utf-8"):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") != "assistant" or entry.get("isApiErrorMessage"):
            continue
        content = (entry.get("message") or {}).get("content") or []
        if any(isinstance(part, dict) and part.get("type") == "text" and part.get("text", "").strip() for part in content):
            count += 1
print(count)
"""


def _row(page: Any, name: str) -> Any:
    return page.get_by_test_id(f"env-row-{name}")


def _wait_row_state(page: Any, name: str, state: str, timeout: float = CREATE_TIMEOUT) -> None:
    wait_until(
        lambda: state in _row(page, name).get_by_test_id("env-state").inner_text(),
        timeout,
        what=f"環境 {name} の状態 {state}",
    )


def _create_by_screen(page: Any, name: str, set_name: str = "") -> None:
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-name").fill(name)
    page.get_by_test_id(f"create-set-{set_name}" if set_name else "create-set-none").check()
    page.get_by_test_id("create-submit").click()


def test_environment_creation_with_set(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """セットを選んで環境を作ると、セットが利用者の設定フォルダにだけ配置され、AI が先に話し始めていること。"""
    user = make_user("create")
    api = Api(user["username"], PASSWORD)
    name = unique("env")
    page = login(user)

    # 1. 環境の作成画面で、名前とセットを決めて作成する
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-set-with-prompt").wait_for()
    assert "with-prompt" in body_text(page)
    assert "最初の指示文を持つセット" in body_text(page)
    wait_until(lambda: "3" in page.get_by_test_id("create-remaining").inner_text(), 10, what="作れる残りの数")
    started = time.monotonic()
    _create_by_screen(page, name, "with-prompt")

    # 2. 一覧で状態を見る → 3 分以内に稼働中になる
    _row(page, name).wait_for()
    assert _row(page, name).get_by_test_id("env-state").inner_text().strip() in ("作成中", "稼働中")
    _wait_row_state(page, name, "稼働中", 180)
    assert time.monotonic() - started < 180
    environment = next(e for e in api.get("/api/environments").json() if e["name"] == name)
    assert "with-prompt" in _row(page, name).get_by_test_id("env-set").inner_text()

    # 3. 環境の一覧画面の「開く」から入る → claudecodeui のログイン画面も初回の案内も出ず、最初の会話がある
    detail = api.get(f"/api/environments/{environment['id']}").json()
    assert detail["warnings"] == []
    with page.expect_popup() as popup_info:
        _row(page, name).get_by_test_id("env-open").click()
    screen = popup_info.value
    screen.wait_for_url(lambda url: "__applab_enter" not in url)
    screen.wait_for_load_state("networkidle")
    assert screen.evaluate("() => !!localStorage.getItem('auth-token')")
    assert screen.locator("input[type=password]").count() == 0
    status = screen.evaluate(
        "async () => { const t = localStorage.getItem('auth-token');"
        " const h = {Authorization: 'Bearer ' + t};"
        " const user = await (await fetch('/api/auth/user', {headers: h})).json();"
        " const onboarding = await (await fetch('/api/user/onboarding-status', {headers: h})).json();"
        " const projects = await (await fetch('/api/projects', {headers: h})).text();"
        " return {user, onboarding, projects}; }"
    )
    assert status["user"]["user"]["username"] == user["username"]
    assert status["onboarding"].get("hasCompletedOnboarding") is True
    # 会話の記録が環境の利用者のフォルダにあり、画面の会話の一覧にも出る
    #   AI の返事（接続先のエラーではない文章）が、会話の記録に入っている
    code, replies = run_in_environment(environment["id"], "python3 - <<'PYEOF'\n" + COUNT_AI_REPLIES + "\nPYEOF")
    assert code == 0 and int(replies.strip()) >= 1, replies
    assert "workspace" in status["projects"]
    screen.close()

    # 4. 環境の中で、セットのスキルと CLAUDE.md が利用者の設定フォルダにあり、共通のスキル 5 つがあり、
    #    作業フォルダの中身が空であることを確かめる（セットのリポジトリには workspace/ もある）
    assert run_in_environment(environment["id"], "test -f /home/node/.claude/skills/sample-skill/SKILL.md")[0] == 0
    assert "テスト用のセット" in run_in_environment(environment["id"], "cat /home/node/.claude/CLAUDE.md")[1]
    code, listing = run_in_environment(environment["id"], "ls -A .")
    assert code == 0 and listing.strip() == "", listing
    for skill in COMMON_SKILLS:
        assert run_in_environment(environment["id"], f"test -f ~/.claude/skills/{skill}/SKILL.md")[0] == 0, skill

    # 5. 権限の扱いの既定が自動モードである（セットが置いたフックの設定は残る）
    settings = json.loads(run_in_environment(environment["id"], "cat ~/.claude/settings.json")[1])
    assert settings["permissions"]["defaultMode"] == "auto"
    assert "hooks" in settings
    if MODE == "mock":
        seen = httpx.get("http://mock-ai:8000/__mock/requests", timeout=10).json()
        assert any(item["has_key"] for item in seen)
    # claudecodeui は公開されている配布物の版のまま
    assert "1.37.11" in run_in_environment(environment["id"], "npm ls -g --depth 0 2>/dev/null | grep cloudcli")[1]


def test_announcements_and_set_update(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """基盤からの連絡と、セットの新しい版の知らせが表示されること。"""
    user = make_user("notice")
    api = Api(user["username"], PASSWORD)
    environment = create_environment(api, unique("env"), "no-prompt")
    name = environment["name"]
    page = login(user)
    try:
        # 1. 一覧を開く → 連絡の欄も印も出ない
        _row(page, name).wait_for()
        assert page.get_by_test_id("announcement").count() == 0
        assert _row(page, name).get_by_test_id("env-update-notice").count() == 0

        # 2. 設定ファイルに連絡を 2 件書いて基盤を起動し直す
        settings = base_settings()
        settings["announcements"] = ["12/5 18:00-19:00 はメンテナンスのため停止します", "セットを更新しました"]
        write_settings(settings)
        restart_platform()
        page.reload()
        _row(page, name).wait_for()
        assert page.get_by_test_id("announcement").count() == 2
        assert "メンテナンスのため停止します" in body_text(page)

        # 3. セットのリポジトリに新しい版を足し、基盤を起動し直して覚え書きを空にする
        add_set_version("no-prompt")
        restart_platform()
        page.reload()
        _row(page, name).get_by_test_id("env-update-notice").wait_for()
        assert UPDATE_NOTICE in _row(page, name).inner_text()

        # 4. セットの URL を届かないものに変えて基盤を起動し直す → 印が出ず、エラーも表示されない
        for entry in settings["skill_sets"]:
            if entry["name"] == "no-prompt":
                entry["url"] = "http://mock-git:8000/unreachable.git"
        write_settings(settings)
        restart_platform()
        page.reload()
        _row(page, name).wait_for()
        assert _row(page, name).get_by_test_id("env-update-notice").count() == 0
        assert page.get_by_test_id("list-error").count() == 0
        assert page.get_by_test_id("announcement").count() == 2
    finally:
        write_settings(base_settings())
        restart_platform()


def test_environment_creation_errors(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の作成の入力チェック、上限、失敗時の扱い。"""
    user = make_user("errors")
    api = Api(user["username"], PASSWORD)
    existing = create_environment(api, unique("env"))
    page = login(user)

    # 1. 名前を 2 文字、大文字入り、既存と同じ名前でそれぞれ作成する
    for bad_name, reason in (("ab", "3〜30 文字"), ("Abc-Env", "3〜30 文字"), (existing["name"], "その名前の環境があります")):
        _create_by_screen(page, bad_name)
        page.get_by_test_id("create-error").wait_for()
        assert reason in page.get_by_test_id("create-error").inner_text()
    assert len(api.get("/api/environments").json()) == 1

    # 2. 取得できないセットを選んで作成する → 状態がエラーになる
    broken = unique("broken")
    _create_by_screen(page, broken, "broken")
    _row(page, broken).wait_for()
    _wait_row_state(page, broken, "エラー", 90)
    assert "セットを取得できませんでした" in _row(page, broken).get_by_test_id("env-error").inner_text()

    # 3. エラーの環境を削除する
    _row(page, broken).get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-name-input").fill(broken)
    page.get_by_test_id("delete-confirm").click()
    wait_until(lambda: _row(page, broken).count() == 0, 60, what="エラーの環境の削除")

    # 4. 環境を 3 つ作り、4 つ目を作成する
    others = [create_environment(api, unique("env")) for _ in range(2)]
    _create_by_screen(page, unique("fourth"))
    page.get_by_test_id("create-error").wait_for()
    assert "環境は 3 つまでです。不要な環境を削除してください" in page.get_by_test_id("create-error").inner_text()
    assert len(api.get("/api/environments").json()) == 3

    # 5. 接続設定の AI の接続方式が未選択の利用者で作成する
    newcomer = make_user("noai", ai=False)
    page_b = login(newcomer)
    _create_by_screen(page_b, unique("env"))
    page_b.get_by_test_id("create-error").wait_for()
    assert "個人設定で AI の接続方式を選んでください" in page_b.get_by_test_id("create-error").inner_text()

    for environment in [existing, *others]:
        delete_environment(api, environment)


def test_environment_operations(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の停止、再開、削除、データの保持、操作の重なり、基盤の再起動。"""
    user = make_user("ops")
    api = Api(user["username"], PASSWORD)
    first = create_environment(api, unique("first"))
    second = create_environment(api, unique("second"))
    assert run_in_environment(first["id"], "echo keep-this > data.txt")[0] == 0
    app = api.post(f"/api/environments/{second['id']}/apps", {"name": "kept-app", "port": 8000}).json()
    page = login(user)
    row = _row(page, first["name"])
    row.wait_for()

    # 1. 環境を停止する。3. 停止の処理中に削除を押す → ほかの操作を実行中です
    row.get_by_test_id("env-stop").click()
    wait_until(
        lambda: api.get(f"/api/environments/{first['id']}").json()["busy"], 10, 0.05, "停止の処理の開始"
    )
    conflict = api.delete(f"/api/environments/{first['id']}", {"name": first["name"]})
    assert conflict.status_code == 409
    assert conflict.json()["message"] == "ほかの操作を実行中です"
    _wait_row_state(page, first["name"], "停止中", 90)

    # 2. 再開して、ファイルを確かめる
    wait_state(api, first["id"], "stopped", 30)
    page.reload()
    row.get_by_test_id("env-resume").click()
    _wait_row_state(page, first["name"], "稼働中")
    wait_state(api, first["id"], "running")
    assert run_in_environment(first["id"], "cat data.txt")[1].strip() == "keep-this"

    # 4. Git で管理していないフォルダがある状態で削除を押し、誤った名前を入力する
    assert run_in_environment(first["id"], "mkdir -p proj && echo x > proj/a.txt")[0] == 0
    page.reload()
    row.get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-unsaved-notice").wait_for()
    assert "Git に保管していない変更があります。削除すると戻せません" in page.get_by_test_id("delete-unsaved-notice").inner_text()
    page.get_by_test_id("delete-name-input").fill("wrong-name")
    page.get_by_test_id("delete-confirm").click()
    page.get_by_test_id("delete-error").wait_for()
    assert "環境の名前が違います" in page.get_by_test_id("delete-error").inner_text()
    assert any(e["id"] == first["id"] for e in api.get("/api/environments").json())

    # 5. 正しい名前を入力する → 一覧から消える
    page.get_by_test_id("delete-name-input").fill(first["name"])
    page.get_by_test_id("delete-confirm").click()
    wait_until(lambda: _row(page, first["name"]).count() == 0, 90, what="環境の削除")
    wait_until(lambda: all(e["id"] != first["id"] for e in api.get("/api/environments").json()), 90, what="環境の削除")

    # 6. 基盤、Caddy、SMB サーバーのコンテナを止めて起動し直す → 稼働中だった環境が稼働中に戻る
    for role in ("caddy", "applab", "samba"):
        stack_container(role).stop(timeout=20)
    for role in ("samba", "applab", "caddy"):
        stack_container(role).start()
    wait_platform()
    after = Api(user["username"], PASSWORD)
    detail = wait_state(after, second["id"], "running", 60)
    assert environment_container(second["id"]).status == "running"
    assert [a["name"] for a in detail["apps"]] == ["kept-app"]
    assert detail["apps"][0]["public_port"] == app["public_port"]
    wait_until(lambda: run_in_environment(second["id"], "curl -s -o /dev/null localhost:3001/api/auth/status")[0] == 0, 60, what="環境の画面")

    # 7. すべて push 済みの環境で削除を押す → 知らせが出ない
    script = (
        "set -e; git init -q --bare /home/node/remote.git; mkdir app; cd app; git init -q;"
        " git config user.name t; git config user.email t@example.test; echo hello > README.md; git add -A;"
        " git commit -q -m first; git remote add origin /home/node/remote.git; git push -q -u origin HEAD"
    )
    code, output = run_in_environment(second["id"], script)
    assert code == 0, output
    assert after.get(f"/api/environments/{second['id']}/unsaved-changes").json()["status"] == "clean"
    # Caddy のコンテナを起動し直すとアドレスが変わる。ブラウザーが古いアドレスを覚えている間は待つ
    wait_until(lambda: page.reload() is not None, 120, 3, "起動し直したあとの画面の読み込み")
    second_row = _row(page, second["name"])
    second_row.get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-name-input").wait_for()
    page.wait_for_timeout(1500)
    assert page.get_by_test_id("delete-unsaved-notice").count() == 0
    page.get_by_test_id("delete-cancel").click()

    # 8. 停止中の環境で削除を押す → 確認できない知らせが出る。名前を入力すれば削除できる
    stop_environment(after, second["id"])
    page.reload()
    second_row.get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-unsaved-notice").wait_for()
    assert "Git に保管していない変更があるかを確認できません" in page.get_by_test_id("delete-unsaved-notice").inner_text()
    page.get_by_test_id("delete-name-input").fill(second["name"])
    page.get_by_test_id("delete-confirm").click()
    wait_until(lambda: after.get("/api/environments").json() == [], 90, what="停止中の環境の削除")


def test_owner_only_access(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """持ち主以外が環境を開けず、操作できないこと。"""
    owner, other = make_user("owner"), make_user("other")
    api_a, api_b = Api(owner["username"], PASSWORD), Api(other["username"], PASSWORD)
    env_a = create_environment(api_a, unique("enva"))
    env_b = create_environment(api_b, unique("envb"))
    start_echo_app(env_a["id"])
    assert api_a.post(f"/api/environments/{env_a['id']}/apps", {"name": "echo", "port": 8000}).status_code == 200

    # 1. B でログインし、環境の一覧を見る → A の環境は出ない
    page = login(other)
    _row(page, env_b["name"]).wait_for()
    assert _row(page, env_a["name"]).count() == 0

    # 2. B で A の環境の画面の URL を直接開く
    page.goto(env_a["screen_url"])
    assert NOT_OWNER in body_text(page)

    # 3. B で A の環境の詳細画面の URL を直接開く
    page.goto(f"{BASE}/environments/{env_a['id']}")
    wait_until(lambda: NOT_OWNER in body_text(page), 10, what="権限が無い文言")

    # B のログインで A の環境の API を直接呼ぶ → 403
    for response in (
        api_b.get(f"/api/environments/{env_a['id']}"),
        api_b.post(f"/api/environments/{env_a['id']}/stop"),
        api_b.delete(f"/api/environments/{env_a['id']}", {"name": env_a["name"]}),
        api_b.post(f"/api/environments/{env_a['id']}/apps", {"name": "intruder", "port": 9000}),
        api_b.put(f"/api/environments/{env_a['id']}/share-permissions/{other['username']}", {"permission": "write"}),
    ):
        assert response.status_code == 403, response.text
        assert response.json()["message"] == NOT_OWNER
    assert wait_state(api_a, env_a["id"], "running", 10)["state"] == "running"

    # 4. B の環境の中から、A の環境と A の公開アプリのコンテナに直接通信を試す → 届かない
    address = environment_address(env_a["id"])
    assert run_in_environment(env_a["id"], "curl -s -m 3 -o /dev/null localhost:8000")[0] == 0
    for port in (3001, 8000):
        code, _output = run_in_environment(env_b["id"], f"curl -s -m 4 -o /dev/null http://{address}:{port}/")
        assert code != 0, f"B の環境から A の環境のポート {port} に届いた"
    code, _output = run_in_environment(
        env_b["id"], f"curl -s -m 4 -o /dev/null http://{environment_container(env_a['id']).name}:8000/"
    )
    assert code != 0
    assert not can_connect(address, 8000)


# ---- 初めて入ったときの最初の会話 ----

MOCK_FIRST_PROMPT = "要件定義を始めてください。"
MOCK_AI_REPLY = "こんにちは。どのような業務のアプリを作りたいですか。"
ENTER_PATH = "/__applab_enter"


def _first_prompt_head() -> str:
    """最初の指示文を持つセットの、最初の指示文の先頭の文。"""
    if MODE == "mock":
        return MOCK_FIRST_PROMPT
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as work:
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", REAL_SET_URL, work], check=True, timeout=120)
        with open(f"{work}/first-prompt.md", encoding="utf-8") as handle:
            text = handle.read().strip()
    return text.split("。")[0].split("\n")[0]


def _open_and_follow(page: Any, open_screen: Callable[[], Any], screen_port: int) -> tuple[Any, str]:
    """環境の画面を開き、ブラウザが環境の画面で最初に要求した URL のパスを返す。

    入るためのページを通ったときは、そのページの移り先のパスを返す（claudecodeui がそのあと画面の中で URL を変えても問わない）。
    """
    paths: list[str] = []

    def record(request: Any) -> None:
        url = httpx.URL(request.url)
        if request.is_navigation_request() and url.port == screen_port:
            paths.append(url.path)

    page.context.on("request", record)
    try:
        screen = open_screen()
        screen.wait_for_url(lambda url: ENTER_PATH not in url)
        screen.wait_for_load_state("networkidle")
    finally:
        page.context.remove_listener("request", record)
    assert paths, "環境の画面への要求がありません"
    if ENTER_PATH in paths:
        following = paths[paths.index(ENTER_PATH) + 1 :]
        assert following, paths
        return screen, following[0]
    return screen, paths[0]


def _open_from_list(page: Any, name: str, screen_port: int) -> tuple[Any, str]:
    def open_screen() -> Any:
        with page.expect_popup() as popup_info:
            _row(page, name).get_by_test_id("env-open").click()
        return popup_info.value

    return _open_and_follow(page, open_screen, screen_port)


def _projects_text(screen: Any) -> str:
    return screen.evaluate(
        "async () => { const t = localStorage.getItem('auth-token');"
        " return await (await fetch('/api/projects', {headers: {Authorization: 'Bearer ' + t}})).text(); }"
    )


def test_open_first_conversation(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """初めて環境に入ったときだけ最初の会話が開き、2 回目からは claudecodeui の先頭が開くこと。"""
    user = make_user("first")
    api = Api(user["username"], PASSWORD)
    page = login(user)

    # 1. 環境の作成画面から、最初の指示文を持つセットを選んで環境 X を作る
    x_name = unique("env")
    _create_by_screen(page, x_name, "with-prompt")
    _row(page, x_name).wait_for()
    _wait_row_state(page, x_name, "稼働中", CREATE_TIMEOUT)
    x = next(e for e in api.get("/api/environments").json() if e["name"] == x_name)
    x_port = int(x["screen_port"])

    # 2. 一覧の「開く」で X を開く → 最初の会話の画面が開き、最初の指示文と AI の返事が出る
    screen, path = _open_from_list(page, x_name, x_port)
    assert path.startswith("/session/"), path
    session_id = path[len("/session/") :]
    assert screen.locator("input[type=password]").count() == 0
    head = _first_prompt_head()
    wait_until(lambda: head in body_text(screen), 60, what="最初の指示文の表示")
    if MODE == "mock":
        wait_until(lambda: MOCK_AI_REPLY in body_text(screen), 60, what="AI の返事の表示")
    else:
        code, replies = run_in_environment(x["id"], "python3 - <<'PYEOF'\n" + COUNT_AI_REPLIES + "\nPYEOF")
        assert code == 0 and int(replies.strip()) >= 1, replies
    screen.close()

    # 3. タブを閉じ、もう一度「開く」で X を開く → claudecodeui の先頭が開き、会話の一覧に最初の会話がある
    screen, path = _open_from_list(page, x_name, x_port)
    assert path == "/", path
    assert screen.locator("input[type=password]").count() == 0
    assert session_id in _projects_text(screen)
    screen.close()

    # 4. X を停止して再開し、新しいブラウザの文脈（入ったことを示すクッキーが無い）で環境の画面の URL を直接開く
    stop_environment(api, x["id"])
    resume_environment(api, x["id"])
    fresh = login(user)
    screen, path = _open_and_follow(fresh, lambda: (fresh.goto(x["screen_url"]), fresh)[1], x_port)
    assert path == "/", path
    assert screen.locator("input[type=password]").count() == 0
    assert session_id in _projects_text(screen)

    # 5. セットを選ばずに環境 Y を作り、「開く」で開く → claudecodeui の先頭が開く
    y_name = unique("env")
    _create_by_screen(page, y_name)
    _row(page, y_name).wait_for()
    _wait_row_state(page, y_name, "稼働中", CREATE_TIMEOUT)
    y = next(e for e in api.get("/api/environments").json() if e["name"] == y_name)
    screen, path = _open_from_list(page, y_name, int(y["screen_port"]))
    assert path == "/", path
    assert screen.locator("input[type=password]").count() == 0
    screen.close()
