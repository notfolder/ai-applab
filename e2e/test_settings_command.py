"""環境の中の applab コマンドで基盤の設定を頼むシナリオと、環境の画面の言語のシナリオ。

applab は、環境のコンテナの中で、環境の利用者（node）として、作業フォルダで実行する。
"""

import json
import re
import time
from typing import Any, Callable

import httpx
import smbclient
from conftest import (
    ADMIN_PASSWORD,
    APP_GIT_HOST,
    APP_GIT_TOKEN,
    ADMIN_USERNAME,
    BASE,
    CREATE_TIMEOUT,
    MOCK_AI_URL,
    MODE,
    PASSWORD,
    Api,
    app_path,
    applab,
    ask_in_conversation,
    body_text,
    configure_ai,
    create_environment,
    create_public_app_repository,
    delete_environment,
    make_workspace_repository,
    open_environment_screen,
    open_page,
    run_in_app_git,
    run_in_environment,
    smb_path,
    smb_session,
    start_echo_app,
    ui_login,
    unique,
    wait_state,
    wait_until,
    write_in_environment,
)

ACCEPTED = "依頼を受け付けました"
LOGIN_FAILED = "ユーザー名またはパスワードが違います"
ADMIN_ONLY = "この操作は管理者だけができます"
KANA = re.compile(r"[぀-ヿ]")


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _login_status(username: str, password: str) -> int:
    response = httpx.post(
        f"{BASE}/api/auth/login", json={"username": username, "password": password}, headers={"Origin": BASE}, timeout=30
    )
    return response.status_code


def _env_row(environment_id: int, name: str) -> list[str]:
    """applab env list の、その名前の環境の行（タブで区切った項目）。無ければ空。"""
    code, out, err = applab(environment_id, "env", "list")
    assert code == 0, err
    for line in _lines(out):
        items = line.split("\t")
        if items[0] == name:
            return items
    return []


def _wait_env_state(environment_id: int, name: str, label: str, timeout: float = CREATE_TIMEOUT) -> None:
    """applab env list を繰り返して、その環境の状態が label になるのを待つ。"""
    wait_until(
        lambda: (row := _env_row(environment_id, name)) and row[2] == label,
        timeout,
        2,
        f"applab env list での {name} の {label}",
    )


# ---- コマンドによるアプリの公開 ----


def test_app_publishing_by_command(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の中から、コマンドで公開アプリ、開ける人、SMB 共有の権限を設定でき、画面と同じ規則が効くこと。"""
    owner, user_b, user_c = make_user("owner"), make_user("userb", ai=False), make_user("userc", ai=False)
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    start_echo_app(env_id)

    # 1. 公開アプリの一覧 → 公開アプリはありません
    assert applab(env_id, "app", "list") == (0, "公開アプリはありません\n", "")

    # 2. 名前とポート 8000 で登録する → URL が出る
    code, out, err = applab(env_id, "app", "add", "echo-app", "8000")
    assert (code, err) == (0, ""), err
    message, url = out.strip().split("\t")
    assert message == "公開アプリを登録しました"
    assert url.startswith(f"{BASE.rsplit(':', 1)[0]}:")

    # 3. 同じ名前、ポート 80 → 画面と同じ理由が標準エラー出力に出て、終了コード 1
    assert applab(env_id, "app", "add", "echo-app", "8001") == (1, "", "その名前の公開アプリがあります\n")
    assert applab(env_id, "app", "add", "echo-two", "80") == (1, "", "ポート番号は 1024〜65535 にしてください\n")

    # 4. 開ける人に B を足し、B で URL を開く → アプリが表示される
    assert applab(env_id, "viewer", "add", "echo-app", user_b["username"]) == (0, "開ける人に足しました\n", "")
    page_b = login(user_b)
    page_b.goto(url)
    assert "x-platform-identity" in json.loads(body_text(page_b))

    # 5. 範囲を登録者全員にし、C で開く → アプリが表示される
    assert applab(env_id, "viewer", "scope", "echo-app", "all") == (0, "開ける人の範囲を変えました\n", "")
    page_c = login(user_c)
    page_c.goto(url)
    assert "x-platform-identity" in json.loads(body_text(page_c))
    code, out, _err = applab(env_id, "viewer", "list", "echo-app")
    assert code == 0 and _lines(out) == ["登録者全員", owner["username"], user_b["username"]]

    # 6. B に SMB 共有の「読み取りだけ」を与え、表示する → 接続先と B の「読み取りだけ」が出る
    assert applab(env_id, "share", "set", user_b["username"], "read") == (0, "共有の権限を変えました\n", "")
    code, out, _err = applab(env_id, "share", "show")
    share_lines = _lines(out)
    assert code == 0
    assert share_lines[0].endswith(f"\\{owner['username']}-{environment['name']}")
    assert f"{user_b['username']}\t読み取りだけ" in share_lines

    # 7. A で環境の詳細画面を開く → コマンドで設定した公開アプリ、開ける人、共有の権限が出ている
    page_a = login(owner)
    page_a.goto(f"{BASE}/environments/{env_id}")
    row = page_a.get_by_test_id("app-row-echo-app")
    row.wait_for()
    assert row.get_by_test_id(f"app-viewer-{user_b['username']}").count() == 1
    assert row.get_by_test_id("app-visibility-all").is_checked()
    page_a.get_by_test_id(f"share-row-{user_b['username']}").wait_for()

    # 8. 取り下げて、B で URL を開く → このアプリは公開されていません
    assert applab(env_id, "app", "remove", "echo-app") == (0, "公開アプリを取り下げました\n", "")
    page_b.goto(url)
    assert "このアプリは公開されていません" in body_text(page_b)
    assert applab(env_id, "app", "remove", "echo-app") == (1, "", "その公開アプリはありません\n")


# ---- コマンドによる環境の操作 ----


def test_environment_operations_by_command(make_user: Callable[..., dict[str, str]]) -> None:
    """環境の中から、コマンドで自分の環境を作成、停止、再開、削除でき、戻せない操作は確認を求め、
    ほかの人の環境は操作できないこと。"""
    owner, other = make_user("ops"), make_user("other")
    api, api_b = Api(owner["username"], PASSWORD), Api(other["username"], PASSWORD)
    env_x = create_environment(api, unique("envx"))
    env_y = create_environment(api_b, unique("envy"))
    x_id = env_x["id"]
    assert run_in_environment(x_id, "echo not-in-git > note.txt")[0] == 0
    z_name = unique("envz")

    # 1. セットの一覧と環境の一覧 → セットと X が出る
    code, out, _err = applab(x_id, "set", "list")
    assert code == 0 and "s1\tスキルを 2 つ持つセット\t" in _lines(out)
    row = _env_row(x_id, env_x["name"])
    assert row[1:4] == ["-", "稼働中", "0"]
    assert _env_row(x_id, env_y["name"]) == []

    # 2. 名前とセットを指定して環境 Z を作る → 依頼を受け付けました
    started = time.monotonic()
    assert applab(x_id, "env", "create", z_name, "--set", "s2") == (0, f"{ACCEPTED}\n", "")

    # 3. Z が 3 分以内に稼働中になる
    _wait_env_state(x_id, z_name, "稼働中", 180)
    assert time.monotonic() - started < 180
    assert _env_row(x_id, z_name)[1] == "s2"

    # 4. Z を停止し、すぐにもう一度停止する → 2 回目はほかの操作を実行中です
    assert applab(x_id, "env", "stop", "--env", z_name) == (0, f"{ACCEPTED}\n", "")
    assert applab(x_id, "env", "stop", "--env", z_name) == (1, "", "ほかの操作を実行中です\n")

    # 5. Z が停止中になったら再開する → 稼働中に戻る
    _wait_env_state(x_id, z_name, "停止中", 90)
    assert applab(x_id, "env", "resume", "--env", z_name) == (0, f"{ACCEPTED}\n", "")
    _wait_env_state(x_id, z_name, "稼働中")

    # 6. --yes なしで Z を削除する → 削除すると戻せません、終了コード 1、Z は残る
    code, out, err = applab(x_id, "env", "delete", "--env", z_name)
    assert (code, out) == (1, "")
    assert "削除すると戻せません。削除するときは --yes を付けて実行し直してください" in err
    assert _env_row(x_id, z_name)

    # 7. --yes を付ける → Z が一覧から消える
    assert applab(x_id, "env", "delete", "--env", z_name, "--yes") == (0, f"{ACCEPTED}\n", "")
    wait_until(lambda: _env_row(x_id, z_name) == [], 90, 2, "Z の削除")

    # 8. ほかの人の環境 Y を指定する → その環境はありません
    assert applab(x_id, "env", "show", "--env", env_y["name"]) == (1, "", "その環境はありません\n")
    assert applab(x_id, "env", "stop", "--env", env_y["name"]) == (1, "", "その環境はありません\n")
    assert wait_state(api_b, env_y["id"], "running", 10)["state"] == "running"

    # 9. X の中で --yes なしで X を削除する → Git に保管していない変更の知らせが出て、X は残る
    code, out, err = applab(x_id, "env", "delete")
    assert (code, out) == (1, "")
    assert _lines(err) == [
        "Git に保管していない変更があります。削除すると戻せません",
        "削除すると戻せません。削除するときは --yes を付けて実行し直してください",
    ]
    assert wait_state(api, x_id, "running", 10)["state"] == "running"

    # 10. X を停止する → 会話の中断の知らせと受け付けが出て、X が停止中になる
    code, out, err = applab(x_id, "env", "stop")
    assert (code, err) == (0, "")
    assert _lines(out) == ["環境を停止します。会話が中断します", ACCEPTED]
    wait_state(api, x_id, "stopped", 90)
    assert next(e for e in api.get("/api/environments").json() if e["id"] == x_id)["state"] == "stopped"


# ---- 秘密の読み取り ----


def test_secrets_from_dotenv(make_user: Callable[..., dict[str, str]]) -> None:
    """秘密を .env から読み、規則に合わないときは断り、SMB 共有では .env が見えないこと。"""
    owner, user_b = make_user("secret"), make_user("userb", ai=False)
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    share = f"{owner['username']}-{environment['name']}"
    assert api.put(
        f"/api/environments/{env_id}/share-permissions/{user_b['username']}", {"permission": "read"}
    ).status_code == 200
    ai_url = MOCK_AI_URL if MODE == "mock" else "https://ai.example.test/v1"
    key = "sk-e2e-dotenv-key-5678"
    command = ("settings", "ai", "--mode", "endpoint", "--url", ai_url)

    # 1. 作業フォルダが Git リポジトリでない → Git リポジトリの中で実行してください
    assert applab(env_id, *command) == (1, "", "Git リポジトリの中で実行してください\n")

    # 2. Git リポジトリにする → .env がありません
    make_workspace_repository(env_id, ignore_dotenv=False)
    assert applab(env_id, *command) == (1, "", ".env がありません\n")

    # 3. APPLAB_AI_KEY を書かずに .env を作る → Git の管理から外れていません
    write_in_environment(env_id, app_path(env_id, ".env"), "OTHER=1\n")
    not_ignored = ".env が Git の管理から外れていません。.gitignore に .env を足してください\n"
    assert applab(env_id, *command) == (1, "", not_ignored)

    # 4. APPLAB_AI_KEY を書く → 3 と同じ
    dotenv = f"# 秘密\nAPPLAB_AI_KEY={key}\n"
    write_in_environment(env_id, app_path(env_id, ".env"), dotenv)
    assert applab(env_id, *command) == (1, "", not_ignored)
    assert api.get("/api/connection-settings").json()["ai_key_masked"] != "****5678"

    # 5. .gitignore に .env を足す → 成功する
    write_in_environment(env_id, app_path(env_id, ".gitignore"), ".env\n")
    assert applab(env_id, *command) == (0, "接続設定を変えました。環境を停止して再開すると反映されます\n", "")

    # 6. 接続設定を表示する → キーは末尾 4 文字だけ。.env は書き換わっていない
    code, out, _err = applab(env_id, "settings", "show")
    assert code == 0
    assert "AI のキー\t****5678" in _lines(out)
    assert f"AI の接続先の URL\t{ai_url}" in _lines(out)
    assert key not in out
    assert run_in_environment(env_id, "cat .env")[1] == dotenv

    # 7. 今のパスワードと新しいパスワードを書いて変える → 新しいパスワードで基盤にログインできる
    new_password = "e2e-new-pass-0001"
    write_in_environment(env_id, app_path(env_id, ".env"), f"APPLAB_CURRENT_PASSWORD={PASSWORD}\nAPPLAB_NEW_PASSWORD={new_password}\n"
    )
    code, out, err = applab(env_id, "password")
    assert (code, out, err) == (0, "パスワードを変えました\n", "")
    assert new_password not in out + err and PASSWORD not in out + err
    assert _login_status(owner["username"], new_password) == 200
    assert _login_status(owner["username"], PASSWORD) == 401

    # 8. B で SMB 共有に接続し、.env を探して開く → 一覧に出ず、開けない
    smb_session(user_b["username"], PASSWORD)
    try:
        names = smbclient.listdir(smb_path(share))
        assert ".gitignore" in names
        assert ".env" not in names
        opened = True
        try:
            with smbclient.open_file(smb_path(share, ".env"), mode="r") as handle:
                handle.read()
        except Exception:
            opened = False
        assert opened is False
    finally:
        smbclient.reset_connection_cache()
    assert run_in_environment(env_id, "test -f .env")[0] == 0


def test_dotenv_link_guide(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """AI が .env のリンクを会話に出し、利用者が claudecodeui でそのリンクから .env を開いて書け、.env は Git の
    管理から外れたままで、SMB 共有では見えないこと。"""
    owner, user_b = make_user("dotenv"), make_user("dotenvb", ai=False)
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, "appx")
    env_id = environment["id"]
    share = f"{owner['username']}-appx"
    assert api.put(
        f"/api/environments/{env_id}/share-permissions/{user_b['username']}", {"permission": "read"}
    ).status_code == 200
    # 作業フォルダを Git リポジトリにし、.env を含まない行だけの .gitignore をコミットする
    make_workspace_repository(env_id, ignore_dotenv=False)
    write_in_environment(env_id, app_path(env_id, ".gitignore"), "node_modules/\n")
    code, output = run_in_environment(
        env_id, "git add .gitignore && git -c user.name=e2e -c user.email=e2e@example.test commit -q -m first"
    )
    assert code == 0, output
    assert run_in_environment(env_id, "test -e .env")[0] != 0

    # 1. 共通のスキルの文書を読む → リンクを出す 3 つの場面、リンクの形、.env が無いときのこと、秘密ごとの登録先の画面
    code, guide = run_in_environment(env_id, "cat /home/node/.claude/skills/platform-settings/SKILL.md")
    assert code == 0, guide
    secrets = guide.split("## 秘密は .env に書く", 1)[1].split("\n## ", 1)[0]
    for text in (
        "`.env` を作ったとき",
        "持ち主に `.env` を直してもらうとき",
        "持ち主が `.env` を見たい、直したいと言ったとき",
        "`[.env](/workspace/<環境の名前>/.env)`",
        "空の `.env` を作り",
        "`.gitignore` に `.env` の行があることを確かめ",
        "個人設定画面",
        "本番環境の詳細画面",
        "利用者の管理画面",
    ):
        assert text in secrets, text

    # 2. claudecodeui の会話で、AI に .env を見たいと頼む → .env へ移る押せるリンクが返る
    screen = open_environment_screen(login(owner), environment)
    if MODE == "mock":
        # 模擬の AI はファイルを作れないので、AI の操作の代わりに、環境の利用者として空の .env を作り .gitignore に足す
        code, output = run_in_environment(env_id, "touch .env && printf '.env\\n' >> .gitignore")
        assert code == 0, output
        ask_in_conversation(screen, ".env を見たい（/workspace/appx/.env）")
    else:
        ask_in_conversation(screen, ".env を見たい")
    link = screen.locator("a[href='/workspace/appx/.env']")
    link.first.wait_for(timeout=300000)
    assert link.first.inner_text().strip() == ".env"
    assert link.first.evaluate("element => element.closest('code, pre') === null")
    if MODE == "real":
        assert run_in_environment(env_id, "test -f .env")[0] == 0

    # 3. リンクを押して開き、APPLAB_AI_KEY を書いて、claudecodeui の保存の操作で保存する
    key = "sk-e2e-link-key-2468"
    link.first.click()
    editor = screen.locator(".cm-content")
    editor.wait_for()
    editor.click()
    screen.keyboard.press("Control+End")
    screen.keyboard.type(f"APPLAB_AI_KEY={key}")
    screen.get_by_title("Save", exact=True).click()

    # 4. 環境の中で、.env の中身、.gitignore、git status を確かめる
    wait_until(
        lambda: f"APPLAB_AI_KEY={key}" in run_in_environment(env_id, "cat .env")[1], 30, what="保存した .env の中身"
    )
    ignored = run_in_environment(env_id, "cat .gitignore")[1].splitlines()
    assert ".env" in [line.strip() for line in ignored], ignored
    code, status = run_in_environment(env_id, "git status --porcelain --untracked-files=all")
    assert code == 0 and ".env" not in [line[3:].strip() for line in status.splitlines()], status

    # 5. B で SMB 共有に接続し、.env を探して開く → 一覧に出ず、開けない
    smb_session(user_b["username"], PASSWORD)
    try:
        names = smbclient.listdir(smb_path(share))
        assert ".gitignore" in names
        assert ".env" not in names
        opened = True
        try:
            with smbclient.open_file(smb_path(share, ".env"), mode="r") as handle:
                handle.read()
        except Exception:
            opened = False
        assert opened is False
    finally:
        smbclient.reset_connection_cache()


def test_missing_dotenv_variable(make_user: Callable[..., dict[str, str]]) -> None:
    """.env に要る変数（APPLAB_AI_KEY）が無いときと値が空のときに断ること。"""
    owner = make_user("missing", ai=False)
    api = Api(owner["username"], PASSWORD)
    # 前提: AI の接続方式は「月額契約にログイン」で、AI のキーは登録されていない
    assert api.put("/api/connection-settings", {"ai_mode": "subscription"}).status_code == 200
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]
    make_workspace_repository(env_id)
    write_in_environment(env_id, app_path(env_id, ".env"), "APPLAB_GIT_TOKEN=unused-0000\n")
    before = api.get("/api/connection-settings").json()
    assert before["ai_key_masked"] == ""
    url = MOCK_AI_URL if MODE == "mock" else "https://ai.example.test/v1"
    command = ("settings", "ai", "--mode", "endpoint", "--url", url)

    # 1. APPLAB_AI_KEY を書かずに実行する
    assert applab(env_id, *command) == (1, "", ".env に APPLAB_AI_KEY がありません\n")

    # 2. 値を空にして実行する
    write_in_environment(env_id, app_path(env_id, ".env"), "APPLAB_AI_KEY=\n")
    assert applab(env_id, *command) == (1, "", ".env に APPLAB_AI_KEY がありません\n")

    # 接続設定は変わらない（基盤の接続設定 API で確かめる）
    assert api.get("/api/connection-settings").json() == before


def _settings_show(environment_id: int) -> dict[str, str]:
    """applab settings show の出力を、項目名と値の辞書にする。"""
    code, out, err = applab(environment_id, "settings", "show")
    assert code == 0, err
    return dict(line.split("\t", 1) for line in _lines(out))


def test_git_settings_without_token(make_user: Callable[..., dict[str, str]]) -> None:
    """applab settings git で、GitHub はホスト名なしで、トークンは任意で登録でき、トークンを消せ、
    トークンなしで clone と本番環境の作成ができること。"""
    owner = make_user("notoken")
    api = Api(owner["username"], PASSWORD)
    assert api.get("/api/connection-settings").json()["git_kind"] == ""
    x = create_environment(api, unique("env"))
    env_id = x["id"]
    name, email = "トークンなし 太郎", "notoken@example.test"
    changed = (0, "接続設定を変えました。環境を停止して再開すると反映されます\n", "")

    # 1. 作業フォルダの外（/tmp）で、GitHub をホスト名なしで登録する
    assert applab(env_id, "settings", "git", "--kind", "github", "--name", name, "--email", email, cwd="/tmp") == changed
    shown = _settings_show(env_id)
    assert (shown["Git の種類"], shown["Git のホスト名"], shown["Git のアクセストークン"]) == ("GitHub", "github.com", "未登録")

    # 2. GitHub にホスト名を付ける → 断られる
    github_with_host = ("settings", "git", "--kind", "github", "--host", "github.com", "--name", name, "--email", email)
    assert applab(env_id, *github_with_host) == (1, "", "GitHub ではホスト名を指定しません\n")

    # 3. 作業フォルダの .env にトークンを書き、GitLab（H）で登録する → トークンは末尾 4 文字で出る
    make_workspace_repository(env_id)
    gitlab = ("settings", "git", "--kind", "gitlab", "--host", APP_GIT_HOST, "--name", name, "--email", email)
    write_in_environment(env_id, app_path(env_id, ".env"), f"APPLAB_GIT_TOKEN={APP_GIT_TOKEN}\n")
    assert applab(env_id, *gitlab) == changed
    masked = _settings_show(env_id)["Git のアクセストークン"]
    assert masked.endswith(APP_GIT_TOKEN[-4:]) and APP_GIT_TOKEN not in masked

    # 4. .env から APPLAB_GIT_TOKEN を消して同じコマンドを実行する → トークンは残る
    write_in_environment(env_id, app_path(env_id, ".env"), "OTHER=1\n")
    assert applab(env_id, *gitlab) == changed
    assert _settings_show(env_id)["Git のアクセストークン"] == masked

    # 5. .env にトークンを書いたまま --clear-token を付ける → 断られる
    write_in_environment(env_id, app_path(env_id, ".env"), f"APPLAB_GIT_TOKEN={APP_GIT_TOKEN}\n")
    assert applab(env_id, *gitlab, "--clear-token") == (
        1,
        "",
        "アクセストークンを消すときは、新しいアクセストークンを入れないでください\n",
    )
    assert _settings_show(env_id)["Git のアクセストークン"] == masked

    # 6. .env から APPLAB_GIT_TOKEN を消し、--clear-token を付ける → トークンは「未登録」
    write_in_environment(env_id, app_path(env_id, ".env"), "OTHER=1\n")
    assert applab(env_id, *gitlab, "--clear-token") == changed
    assert _settings_show(env_id)["Git のアクセストークン"] == "未登録"

    # 7. 認証なしで読めるリポジトリ R を指定して環境 appy を作る → 稼働中になり、作業フォルダに R のファイルがある
    repository = unique("public-src")
    r_url = create_public_app_repository(repository)
    code, output = run_in_app_git(
        "set -e; rm -rf /tmp/seed && git init -q -b main /tmp/seed && cd /tmp/seed"
        " && echo 'トークンなしの clone' > README.md && git add README.md"
        " && git -c user.name=e2e -c user.email=e2e@example.test commit -q -m first"
        f" && git push -q /srv/git/{repository}.git main && rm -rf /tmp/seed"
    )
    assert code == 0, output
    code, out, err = applab(env_id, "env", "create", "appy", "--repository", r_url)
    assert (code, out.strip()) == (0, "依頼を受け付けました"), out + err
    _wait_env_state(env_id, "appy", "稼働中", CREATE_TIMEOUT)
    appy = next(e for e in api.get("/api/environments").json() if e["name"] == "appy")
    assert "トークンなしの clone" in run_in_environment(appy["id"], "cat README.md")[1]

    # 8. X の作業フォルダの origin を H の空のリポジトリにし、ヘッダーを付けずに main を push して、本番環境を作る
    h_url = create_public_app_repository()
    code, output = run_in_environment(
        env_id,
        "git -c user.name=e2e -c user.email=e2e@example.test commit -q --allow-empty -m first"
        f" && git remote add origin {h_url} && GIT_TERMINAL_PROMPT=0 git push -q origin HEAD:refs/heads/main",
    )
    assert code == 0, output
    code, out, err = applab(env_id, "prod", "create")
    assert (code, out.strip()) == (0, "依頼を受け付けました"), out + err
    wait_until(lambda: applab(env_id, "prod", "show")[0] == 0, 60, 2, what="applab prod show で本番環境が見えること")

    # 終わりに、作った本番環境と appy を消す
    wait_until(
        lambda: (body := api.get(f"/api/environments/{env_id}/production").json()) and not body.get("busy"),
        180,
        2,
        what="本番環境の作成が終わること",
    )
    code, out, err = applab(env_id, "prod", "delete", "--yes")
    assert code == 0, out + err
    wait_until(
        lambda: api.get(f"/api/environments/{env_id}/production").status_code == 404, 180, 2, what="本番環境の削除"
    )
    delete_environment(api, appy)


# ---- コマンドによる利用者の管理 ----


def test_user_administration_by_command(make_user: Callable[..., dict[str, str]], admin_api: Api) -> None:
    """管理者の環境からコマンドで利用者を管理でき、一般の利用者の環境からはできないこと。"""
    configure_ai(admin_api)
    admin_env = create_environment(admin_api, unique("adminenv"))
    m_id = admin_env["id"]
    user_a = make_user("usera")
    api_a = Api(user_a["username"], PASSWORD)
    env_a = create_environment(api_a, unique("enva"))
    for environment_id in (m_id, env_a["id"]):
        make_workspace_repository(environment_id)
    username = unique("userd")
    temp_1, temp_2 = "e2e-temp-pass-0001", "e2e-temp-pass-0002"
    try:
        # 1. 仮のパスワードを .env に書き、利用者 D を登録する
        write_in_environment(m_id, app_path(m_id, ".env"), f"APPLAB_TEMP_PASSWORD={temp_1}\n")
        assert applab(m_id, "user", "add", username, "利用者 D") == (0, "利用者を登録しました\n", "")

        # 2. 利用者の一覧に D が出る
        code, out, _err = applab(m_id, "user", "list")
        assert code == 0 and f"{username}\t利用者 D\t利用者\t有効" in _lines(out)
        assert f"{ADMIN_USERNAME}\t" in out and "\t管理者\t有効" in out

        # 3. D でログインする → 成功する
        assert _login_status(username, temp_1) == 200

        # 4. --yes なしで無効化する → 知らせが出て終了コード 1、D は有効のまま
        code, out, err = applab(m_id, "user", "disable", username)
        assert (code, out) == (1, "")
        assert err.strip() == (
            "無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください"
        )
        assert f"{username}\t利用者 D\t利用者\t有効" in _lines(applab(m_id, "user", "list")[1])

        # 5. --yes を付けて無効化し、D でログインを試す → ユーザー名またはパスワードが違います
        assert applab(m_id, "user", "disable", username, "--yes") == (0, "利用者を無効化しました\n", "")
        response = httpx.post(
            f"{BASE}/api/auth/login", json={"username": username, "password": temp_1}, headers={"Origin": BASE}, timeout=30
        )
        assert response.status_code == 401 and response.json()["message"] == LOGIN_FAILED

        # 6. 有効化とパスワードの再設定を行い、新しい仮のパスワードで D でログインする
        assert applab(m_id, "user", "enable", username) == (0, "利用者を有効化しました\n", "")
        write_in_environment(m_id, app_path(m_id, ".env"), f"APPLAB_TEMP_PASSWORD={temp_2}\n")
        assert applab(m_id, "user", "reset-password", username) == (0, "パスワードを再設定しました\n", "")
        assert _login_status(username, temp_2) == 200
        assert _login_status(username, temp_1) == 401

        # 7. 一般の利用者 A の環境で利用者の一覧を見る → この操作は管理者だけができます
        assert applab(env_a["id"], "user", "list") == (1, "", f"{ADMIN_ONLY}\n")
        write_in_environment(env_a["id"], app_path(env_a["id"], ".env"), f"APPLAB_TEMP_PASSWORD={temp_1}\n")
        assert applab(env_a["id"], "user", "add", unique("intruder"), "侵入") == (1, "", f"{ADMIN_ONLY}\n")
    finally:
        delete_environment(admin_api, admin_env)
        assert _login_status(ADMIN_USERNAME, ADMIN_PASSWORD) == 200


# ---- 共通のスキルの案内 ----


def test_common_skills_guide_settings(make_user: Callable[..., dict[str, str]]) -> None:
    """共通のスキルに、基盤の設定のコマンドの案内と、1 つの環境に 1 つのアプリの決まりがあること。"""
    owner = make_user("skills")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]

    code, guide = run_in_environment(env_id, "cat /home/node/.claude/skills/platform-settings/SKILL.md")
    assert code == 0, guide
    headings = [line[3:].strip() for line in guide.splitlines() if line.startswith("## ")]
    for heading in ("コマンドの使い方", "秘密は .env に書く", "頼まれたときだけ設定を変える", "1 つの環境では 1 つのアプリだけを作る"):
        assert heading in headings, heading
    one_app = guide.split("## 1 つの環境では 1 つのアプリだけを作る", 1)[1]
    assert "作業フォルダ（/workspace/<環境の名前>）そのものを、アプリの Git リポジトリにする" in one_app
    assert "2 つ目のアプリは、別の環境を作って、そこで作る" in one_app
    usage = guide.split("## コマンドの使い方", 1)[1].split("## ", 1)[0]
    for operation in ("applab app add", "applab viewer add", "applab share set", "applab env create", "applab nas add",
                      "applab settings ai", "applab password", "applab user add"):
        assert operation in usage, operation
    secrets = guide.split("## 秘密は .env に書く", 1)[1].split("## ", 1)[0]
    assert "APPLAB_AI_KEY" in secrets and ".gitignore" in secrets

    code, nas_skill = run_in_environment(env_id, "cat /home/node/.claude/skills/nas-mount/SKILL.md")
    assert code == 0
    for operation in ("applab nas list", "applab nas add", "applab nas remove"):
        assert operation in nas_skill, operation
    code, skills = run_in_environment(env_id, "grep -rlR 'nas-mount ' /home/node/.claude/skills/ || true")
    assert skills.strip() == "", skills


# ---- 環境の画面の言語 ----


def _ui_language_setting(environment_id: int) -> str:
    """環境のコンテナの中から、claudecodeui の利用者の設定の言語を読む。無ければ空。"""
    code, output = run_in_environment(
        environment_id,
        "sqlite3 /home/node/.cloudcli/auth.db "
        "\"select preference_value from user_preferences where preference_key = 'userLanguage'\"",
    )
    assert code == 0, output
    return output.strip().strip('"')


def _open_screen(page: Any, name: str) -> Any:
    """環境の一覧画面の「開く」から環境の画面を開き、言語が決まるまで待つ。"""
    page.goto(f"{BASE}/environments")
    row = page.get_by_test_id(f"env-row-{name}")
    row.wait_for()
    wait_until(lambda: "稼働中" in row.get_by_test_id("env-state").inner_text(), CREATE_TIMEOUT, what=f"{name} の稼働中")
    with page.expect_popup() as popup_info:
        row.get_by_test_id("env-open").click()
    screen = popup_info.value
    screen.wait_for_url(lambda url: "__applab_enter" not in url)
    screen.wait_for_load_state("networkidle")
    return screen


def _screen_is_japanese(screen: Any) -> bool:
    return bool(KANA.search(body_text(screen)))


def _create_by_screen(page: Any, name: str) -> None:
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-name").fill(name)
    page.get_by_test_id("create-set-s1").wait_for()  # セットはどれにもチェックを入れない
    page.get_by_test_id("create-submit").click()
    page.get_by_test_id(f"env-row-{name}").wait_for()


def test_ui_language_from_browser(browser: Any, make_user: Callable[..., dict[str, str]]) -> None:
    """環境の画面が、環境を作った人のブラウザの言語で始まること。"""
    owner = make_user("lang")
    api = Api(owner["username"], PASSWORD)
    pages = []

    def browser_in(locale: str) -> Any:
        page = open_page(browser, locale)
        pages.append(page)
        ui_login(page, owner["username"], owner["password"])
        return page

    try:
        japanese, english, thai = browser_in("ja-JP"), browser_in("en-US"), browser_in("th")
        names = {key: unique(f"env{key}") for key in ("p", "q", "r", "s")}

        # 1. 日本語のブラウザで P を作って開く → 日本語の画面で始まる
        _create_by_screen(japanese, names["p"])
        screen = _open_screen(japanese, names["p"])
        wait_until(lambda: _screen_is_japanese(screen), 30, what="P の画面が日本語になる")
        screen.close()
        environments = {e["name"]: e for e in api.get("/api/environments").json()}
        p_id = environments[names["p"]]["id"]
        assert _ui_language_setting(p_id) == "ja"

        # 2. 英語のブラウザで Q、3. claudecodeui に無い言語（タイ語）だけのブラウザで R → どちらも英語
        for page, key in ((english, "q"), (thai, "r")):
            _create_by_screen(page, names[key])
            screen = _open_screen(page, names[key])
            screen.wait_for_timeout(3000)
            assert not _screen_is_japanese(screen), body_text(screen)[:200]
            screen.close()
            environment = next(e for e in api.get("/api/environments").json() if e["name"] == names[key])
            assert _ui_language_setting(environment["id"]) in ("en", "")

        # Q と R を削除してから 4 を行う（環境の数の上限に収めるため）
        for key in ("q", "r"):
            environment = next(e for e in api.get("/api/environments").json() if e["name"] == names[key])
            delete_environment(api, environment)

        # 4. P の中で applab env create で S を作り、英語のブラウザで S を開く → 日本語
        assert applab(p_id, "env", "create", names["s"]) == (0, f"{ACCEPTED}\n", "")
        s_env = wait_until(
            lambda: next((e for e in api.get("/api/environments").json() if e["name"] == names["s"]), None),
            30,
            what="S の作成の受け付け",
        )
        wait_state(api, s_env["id"], "running")
        assert _ui_language_setting(s_env["id"]) == "ja"
        # 消した Q か R と同じポートが S に割り当てられると、英語のブラウザの文脈に、そのポートの画面の
        # 言語（英語）が残っている。環境を作った人が初めて開くときと同じにするため、新しい文脈で開く
        screen = _open_screen(browser_in("en-US"), names["s"])
        wait_until(lambda: _screen_is_japanese(screen), 30, what="S の画面が日本語になる")
        screen.close()
        assert _ui_language_setting(s_env["id"]) == "ja"
    finally:
        for page in pages:
            page.context.close()
