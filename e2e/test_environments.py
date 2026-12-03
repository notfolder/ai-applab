"""環境の作成、連絡とセットの新しい版、作成のエラー、操作、持ち主だけの操作のシナリオ。"""

import json
import time
from typing import Any, Callable

import httpx
from conftest import (
    BASE,
    CREATE_TIMEOUT,
    ENTER_PATH,
    MODE,
    PASSWORD,
    TEST_SKILL_SETS,
    Api,
    add_set_version,
    applab,
    ask_in_conversation,
    base_settings,
    body_text,
    can_connect,
    create_environment,
    delete_environment,
    environment_address,
    environment_container,
    open_environment_screen,
    restart_platform,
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
COMMON_SKILLS = (
    "app-publishing",
    "docker-compose-app",
    "git-merge-request",
    "nas-mount",
    "platform-settings",
    "production-operations",
)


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


def _create_by_screen(page: Any, name: str, *set_names: str) -> None:
    """環境の作成画面で、名前を入れ、セットにチェックを入れて（無ければどれにも入れずに）作成のボタンを押す。"""
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-name").fill(name)
    page.get_by_test_id("create-submit").wait_for()
    for set_name in set_names:
        page.get_by_test_id(f"create-set-{set_name}").check()
    page.get_by_test_id("create-submit").click()


def _skills_listing(environment_id: int) -> tuple[list[str], dict[str, str]]:
    """環境の利用者の ``~/.agents/skills/`` の名前の一覧と、``~/.claude/skills/`` の名前ごとのリンク先を返す。"""
    code, agents = run_in_environment(environment_id, "ls -A ~/.agents/skills")
    assert code == 0, agents
    code, links = run_in_environment(
        environment_id,
        'for p in ~/.claude/skills/*; do if [ -L "$p" ]; then echo "$(basename "$p")=$(readlink "$p")";'
        ' else echo "$(basename "$p")=NOT-LINK"; fi; done',
    )
    assert code == 0, links
    pairs = dict(line.split("=", 1) for line in links.splitlines() if "=" in line)
    return sorted(agents.split()), pairs


def _assert_agent_skills(environment_id: int, expected: list[str]) -> None:
    """``~/.agents/skills/`` に expected のフォルダだけがあり、``~/.claude/skills/`` に同じ名前のリンクがあること。"""
    agents, links = _skills_listing(environment_id)
    assert agents == sorted(expected), agents
    assert links == {name: f"/home/node/.agents/skills/{name}" for name in expected}, links
    for name in expected:
        assert run_in_environment(environment_id, f"test -d ~/.agents/skills/{name} -a ! -L ~/.agents/skills/{name}")[0] == 0
        assert run_in_environment(environment_id, f"test -f ~/.claude/skills/{name}/SKILL.md")[0] == 0, name


def test_environment_creation_with_set(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """複数のセットを選んで環境を作ると、すべてのセットのスキルと共通のスキルが ~/.agents/skills/ に置かれて
    ~/.claude/skills/ からリンクされ、最初の会話は無く、環境を開くと claudecodeui の先頭が開くこと。"""
    user = make_user("create")
    api = Api(user["username"], PASSWORD)
    name = "appw"
    page = login(user)

    # 1. 環境の作成画面で、名前 appw を入れ、s1 と s2 にチェックを入れて作成する
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-set-s1").wait_for()
    assert TEST_SKILL_SETS["s1"]["description"] in body_text(page)
    assert page.get_by_test_id("create-set-group-s1").count() == 0
    assert page.get_by_test_id("create-set-s1").is_checked() is False
    wait_until(lambda: "3" in page.get_by_test_id("create-remaining").inner_text(), 10, what="作れる残りの数")
    started = time.monotonic()
    _create_by_screen(page, name, "s1", "s2")

    # 2. 一覧で状態とセットの列を見る → 3 分以内に稼働中になり、セットの列は「s1, s2」
    _row(page, name).wait_for()
    assert _row(page, name).get_by_test_id("env-state").inner_text().strip() in ("作成中", "稼働中")
    _wait_row_state(page, name, "稼働中", 180)
    assert time.monotonic() - started < 180
    environment = next(e for e in api.get("/api/environments").json() if e["name"] == name)
    assert _row(page, name).get_by_test_id("env-set").inner_text().strip() == "s1, s2"

    # 3. 「開く」で環境を開く → claudecodeui の先頭が開き、ログイン画面は出ず、appw のプロジェクトがあり、会話は無い
    detail = api.get(f"/api/environments/{environment['id']}").json()
    assert detail["warnings"] == []
    screen, path = _open_from_list(page, name, int(environment["screen_port"]))
    assert path == "/", path
    assert screen.evaluate("() => !!localStorage.getItem('auth-token')")
    assert screen.locator("input[type=password]").count() == 0
    status = screen.evaluate(
        "async () => { const t = localStorage.getItem('auth-token');"
        " const h = {Authorization: 'Bearer ' + t};"
        " const user = await (await fetch('/api/auth/user', {headers: h})).json();"
        " const onboarding = await (await fetch('/api/user/onboarding-status', {headers: h})).json();"
        " return {user, onboarding}; }"
    )
    assert status["user"]["user"]["username"] == user["username"]
    assert status["onboarding"].get("hasCompletedOnboarding") is True
    assert "/workspace/appw" in _projects_text(screen)
    code, conversations = run_in_environment(
        environment["id"], "find /home/node/.claude/projects -name '*.jsonl' 2>/dev/null | wc -l"
    )
    assert code == 0 and conversations.strip() == "0", conversations
    screen.close()

    # 4. 環境の中で、~/.agents/skills/ と ~/.claude/skills/ と ~/.claude/CLAUDE.md と作業フォルダを確かめる
    _assert_agent_skills(environment["id"], ["s1-a", "s1-b", "s2-a", *COMMON_SKILLS])
    for path_name in ("~/.agents/skills/README.md", "~/.claude/README.md", "~/.claude/skills/README.md",
                      "~/.claude/CLAUDE.md"):
        assert run_in_environment(environment["id"], f"test -e {path_name}")[0] != 0, path_name
    code, listing = run_in_environment(environment["id"], "ls -A .")
    assert code == 0 and listing.strip() == "", listing

    # 5. 共通のスキルの文書を読む → 1 つの環境に 1 つのアプリの決まりが書いてある
    code, guide = run_in_environment(environment["id"], "cat /home/node/.claude/skills/platform-settings/SKILL.md")
    assert code == 0 and "1 つの環境では 1 つのアプリだけを作る" in guide, guide

    # 6. 権限の扱いの既定が自動モードである（mock モードでは模擬の AI がファイルを作れないので、設定で確かめる）
    settings = json.loads(run_in_environment(environment["id"], "cat ~/.claude/settings.json")[1])
    assert settings["permissions"]["defaultMode"] == "auto"
    if MODE == "real":
        conversation = open_environment_screen(login(user), environment)
        ask_in_conversation(conversation, "作業フォルダに hello.txt という名前の空のファイルを作ってください")
        wait_until(
            lambda: run_in_environment(environment["id"], "test -f hello.txt")[0] == 0, 300, 5, "AI が作ったファイル"
        )
    # claudecodeui は公開されている配布物の版のまま
    assert "1.37.11" in run_in_environment(environment["id"], "npm ls -g --depth 0 2>/dev/null | grep cloudcli")[1]

    # 7. セットに何もチェックを入れずに環境 appv を作る → 共通のスキルだけが同じ置き方で置かれる
    _create_by_screen(page, "appv")
    _row(page, "appv").wait_for()
    _wait_row_state(page, "appv", "稼働中", 180)
    plain = next(e for e in api.get("/api/environments").json() if e["name"] == "appv")
    assert _row(page, "appv").get_by_test_id("env-set").inner_text().strip() == "-"
    _assert_agent_skills(plain["id"], list(COMMON_SKILLS))


def test_announcements_and_set_update(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """基盤からの連絡と、入れたセットのどれかに新しい版があるときの印が表示されること。"""
    user = make_user("notice")
    api = Api(user["username"], PASSWORD)
    environment = create_environment(api, unique("env"), ["t1", "t2"])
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

        # 3. t2 のリポジトリにだけ新しい版を push し、基盤を起動し直して覚え書きを空にする（10 分以上あとの代わり）
        add_set_version("t2")
        restart_platform()
        page.reload()
        _row(page, name).get_by_test_id("env-update-notice").wait_for()
        assert UPDATE_NOTICE in _row(page, name).inner_text()
        assert _row(page, name).get_by_test_id("env-update-notice").count() == 1

        # 4. t1 と t2 の URL を届かないもの（E2E の Git サーバーの無いリポジトリ）に変えて基盤を起動し直す
        #    → 印が出ず、エラーも表示されない
        for entry in settings["skill_sets"]:
            if entry["name"] in ("t1", "t2"):
                entry["url"] = entry["url"].rsplit("/", 1)[0] + f"/public-set-unreachable-{entry['name']}.git"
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

    # 2. 取得できるセット private-set と取得できないセット broken にチェックを入れて作成する → 状態がエラーになり、
    #    一覧と詳細画面と applab env show に「セットを取得できませんでした: broken」が出る
    broken = unique("broken")
    _create_by_screen(page, broken, "private-set", "broken")
    _row(page, broken).wait_for()
    _wait_row_state(page, broken, "エラー", 90)
    reason = "セットを取得できませんでした: broken"
    assert _row(page, broken).get_by_test_id("env-error").inner_text().strip() == reason
    broken_env = next(e for e in api.get("/api/environments").json() if e["name"] == broken)
    page.goto(f"{BASE}/environments/{broken_env['id']}")
    wait_until(lambda: reason in body_text(page), 10, what="詳細画面のエラーの理由")
    code, out, _err = applab(existing["id"], "env", "show", "--env", broken)
    assert code == 0 and f"エラー\t{reason}" in out.splitlines(), out
    page.goto(f"{BASE}/environments")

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


def _error_by_screen(page: Any, api: Api, owner_env_id: int, name: str, *set_names: str) -> str:
    """環境の作成画面でセットを選んで環境を作り、エラーになるのを待って、一覧と applab env show の理由を確かめて消す。"""
    _create_by_screen(page, name, *set_names)
    _row(page, name).wait_for()
    _wait_row_state(page, name, "エラー", 120)
    reason = _row(page, name).get_by_test_id("env-error").inner_text().strip()
    code, out, _err = applab(owner_env_id, "env", "show", "--env", name)
    assert code == 0 and f"エラー\t{reason}" in out.splitlines(), out
    environment = next(e for e in api.get("/api/environments").json() if e["name"] == name)
    delete_environment(api, environment)
    return reason


def test_skill_set_combination_rules(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """同じグループのセットを画面とコマンドで断り、コマンドで複数のセットを指定でき、セットのリポジトリの形と
    スキルの名前の重複の誤りで環境をエラーにすること。"""
    user = make_user("combo")
    api = Api(user["username"], PASSWORD)
    env_x = create_environment(api, unique("envx"))
    x_id = env_x["id"]
    page = login(user)
    same_group = "isdd と ai-dlc は同時に選べません（グループ: AI開発フロー）"

    # 1. X の中で applab set list → 1 行に 1 件、名前、説明、グループ（isdd と ai-dlc だけ「AI開発フロー」）
    code, out, err = applab(x_id, "set", "list")
    assert (code, err) == (0, ""), err
    rows = [line.split("\t") for line in out.splitlines() if line]
    assert [row[0] for row in rows] == list(TEST_SKILL_SETS)
    for row in rows:
        assert len(row) == 3, row
        assert row[1] == TEST_SKILL_SETS[row[0]]["description"]
        assert row[2] == ("AI開発フロー" if row[0] in ("isdd", "ai-dlc") else ""), row

    # 2. 環境の作成画面で isdd と ai-dlc にチェックを入れて作成する → チェック欄の下に文言が出て、環境は作られない
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-set-group-isdd").wait_for()
    assert page.get_by_test_id("create-set-group-isdd").inner_text().strip() == "グループ: AI開発フロー"
    assert page.get_by_test_id("create-set-group-guide").count() == 0
    _create_by_screen(page, unique("envg"), "isdd", "ai-dlc")
    page.get_by_test_id("create-error-sets").wait_for()
    assert page.get_by_test_id("create-error-sets").inner_text().strip() == same_group
    assert page.get_by_test_id("create-set-isdd").is_checked() and page.get_by_test_id("create-set-ai-dlc").is_checked()
    assert len(api.get("/api/environments").json()) == 1

    # 3. applab env create env-p --set isdd --set ai-dlc → 同じ文言で終了コード 1、環境は作られない
    assert applab(x_id, "env", "create", "env-p", "--set", "isdd", "--set", "ai-dlc") == (1, "", same_group + "\n")
    assert len(api.get("/api/environments").json()) == 1

    # 4. applab env create env-q --set isdd --set guide --set guide → 受け付け、一覧と詳細のセットの名前は「isdd, guide」
    assert applab(x_id, "env", "create", "env-q", "--set", "isdd", "--set", "guide", "--set", "guide") == (
        0,
        "依頼を受け付けました\n",
        "",
    )
    env_q = next(e for e in api.get("/api/environments").json() if e["name"] == "env-q")
    wait_state(api, env_q["id"], "running")
    listed = [line.split("\t") for line in applab(x_id, "env", "list")[1].splitlines()]
    assert next(row for row in listed if row[0] == "env-q")[1] == "isdd, guide"
    code, out, _err = applab(x_id, "env", "show", "--env", "env-q")
    assert code == 0 and "セット\tisdd, guide" in out.splitlines(), out
    code, skills = run_in_environment(env_q["id"], "ls -A ~/.agents/skills")
    assert code == 0 and {"isdd-a", "g-a"} <= set(skills.split()), skills
    delete_environment(api, env_q)

    # 5. applab env create env-r --set nothing → 「そのセットはありません: nothing」で終了コード 1
    assert applab(x_id, "env", "create", "env-r", "--set", "nothing") == (1, "", "そのセットはありません: nothing\n")

    # 6〜8. 画面で guide と dup、common-dup、bad を選んで作る → それぞれエラーになり理由が出る（9 を前倒しして消す）
    assert _error_by_screen(page, api, x_id, "env-s", "guide", "dup") == "セット guide と dup に同じ名前のスキル g-a があります"
    assert _error_by_screen(page, api, x_id, "env-t", "common-dup") == (
        "セット common-dup と共通のスキルに同じ名前のスキル nas-mount があります"
    )
    assert _error_by_screen(page, api, x_id, "env-u", "bad") == "セット bad に skills/ 以外のファイルがあります: CLAUDE.md"
    assert [e["name"] for e in api.get("/api/environments").json()] == [env_x["name"]]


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


# ---- 環境の画面に入る ----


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
