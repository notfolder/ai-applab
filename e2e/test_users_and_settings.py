"""利用者の管理、接続設定、管理用のコマンド、接続先を指定した環境の自動モードのシナリオ。"""

import json
from typing import Any, Callable

import pytest
from conftest import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    BASE,
    MOCK_AI_KEY,
    MOCK_AI_URL,
    MODE,
    PASSWORD,
    REAL_AI_KEY,
    REAL_AI_MODEL,
    REAL_AI_URL,
    Api,
    ask_in_conversation,
    body_text,
    cli,
    configure_ai,
    create_environment,
    open_environment_screen,
    open_page,
    resume_environment,
    run_in_environment,
    smb_can_list,
    stop_environment,
    ui_login,
    unique,
    wait_until,
)

LOGIN_FAILED = "ユーザー名またはパスワードが違います"


def _register_by_screen(page: Any, username: str, display_name: str) -> None:
    page.get_by_test_id("new-username").fill(username)
    page.get_by_test_id("new-display-name").fill(display_name)
    page.get_by_test_id("new-password").fill(PASSWORD)
    page.get_by_test_id("new-submit").click()
    page.get_by_test_id(f"user-row-{username}").wait_for()


def test_user_administration(browser: Any, login: Callable[..., Any]) -> None:
    """管理者が利用者を管理でき、一般の利用者にはできないこと。"""
    user_a, user_b = unique("usera"), unique("userb")

    # 1. 管理者でログインし、利用者の管理画面で A と B を登録する
    admin_page = login({"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    admin_page.get_by_test_id("nav-users").click()
    _register_by_screen(admin_page, user_a, "利用者 A")
    _register_by_screen(admin_page, user_b, "利用者 B")
    assert "有効" in admin_page.get_by_test_id(f"user-row-{user_a}").get_by_test_id("user-active").inner_text()

    # 2. A でログインする
    page_a = login({"username": user_a, "password": PASSWORD})
    assert "/environments" in page_a.url
    assert page_a.get_by_test_id("nav-users").count() == 0

    # 4 の前に、A で環境を 1 つ作っておく
    api_a = Api(user_a, PASSWORD)
    configure_ai(api_a)
    environment = create_environment(api_a, unique("env"))
    share = f"{user_a}-{environment['name']}"
    assert smb_can_list(user_a, PASSWORD, share)

    # 3. A で利用者の管理画面の URL を直接開く → 表示されない
    page_a.goto(f"{BASE}/users")
    page_a.wait_for_url(lambda url: url.rstrip("/").endswith("/environments"))
    assert api_a.get("/api/users").status_code == 403
    assert api_a.post("/api/users", {"username": unique("x"), "display_name": "x", "password": PASSWORD}).status_code == 403

    # 4. 管理者で A を無効化し、A でログインを試す
    admin_page.get_by_test_id(f"user-row-{user_a}").get_by_test_id("user-disable").click()
    wait_until(
        lambda: "無効" in admin_page.get_by_test_id(f"user-row-{user_a}").get_by_test_id("user-active").inner_text(),
        10,
        what="無効の表示",
    )
    fresh = open_page(browser)
    ui_login(fresh, user_a, PASSWORD, expect_success=False)
    fresh.get_by_test_id("login-error").wait_for()
    assert LOGIN_FAILED in fresh.get_by_test_id("login-error").inner_text()
    # A の環境は停止中になる
    wait_until(
        lambda: f"{user_a}\t{environment['name']}\tstopped" in cli("list")[1], 90, what="無効化された利用者の環境の停止"
    )
    # A の SMB 共有への接続が失敗する
    assert not smb_can_list(user_a, PASSWORD, share)

    # 5. 管理者で A を有効化し、パスワードを再設定して、新しいパスワードでログインする
    new_password = "new-password-5678"
    row = admin_page.get_by_test_id(f"user-row-{user_a}")
    row.get_by_test_id("user-enable").click()
    wait_until(lambda: "有効" in row.get_by_test_id("user-active").inner_text(), 10, what="有効の表示")
    row.get_by_test_id("user-reset").click()
    admin_page.get_by_test_id("reset-password-input").fill(new_password)
    admin_page.get_by_test_id("reset-confirm").click()
    admin_page.get_by_test_id("reset-password-input").wait_for(state="hidden")
    ui_login(fresh, user_a, new_password)
    assert "/environments" in fresh.url
    assert smb_can_list(user_a, new_password, share)

    # 6. 誤ったパスワードでログインを試す
    wrong = open_page(browser)
    ui_login(wrong, user_a, "wrong-password", expect_success=False)
    wrong.get_by_test_id("login-error").wait_for()
    assert LOGIN_FAILED in wrong.get_by_test_id("login-error").inner_text()
    fresh.context.close()
    wrong.context.close()


def test_connection_settings(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """接続設定を登録でき、環境に渡り、Git は種類に要る項目だけで登録でき、トークンを消せること。"""
    user = make_user("conn", ai=False)
    api = Api(user["username"], PASSWORD)
    token = "glpat-secret-token-9876"
    git_host = "gitlab.example.test"

    # 1. AI の接続方式を「月額契約にログイン」にして保存する
    page = login(user)
    page.get_by_test_id("nav-settings").click()
    page.get_by_test_id("settings-ai-mode-subscription").check()
    page.get_by_test_id("settings-save").click()
    page.get_by_test_id("settings-saved").wait_for()

    # 2. Git の種類を GitLab にし、ホスト名、アクセストークン、名前、メールアドレスを登録する
    page.get_by_test_id("settings-git-kind").select_option("gitlab")
    page.get_by_test_id("settings-git-host").fill(git_host)
    page.get_by_test_id("settings-git-token").fill(token)
    page.get_by_test_id("settings-git-user-name").fill("山田 太郎")
    page.get_by_test_id("settings-git-user-email").fill("yamada@example.test")
    page.get_by_test_id("settings-save").click()
    wait_until(lambda: api.get("/api/connection-settings").json()["git_host"] == git_host, 10, what="接続設定の保存")

    # 3. 画面を開き直す → トークンは末尾 4 文字だけ表示される
    page.reload()
    page.get_by_test_id("settings-git-token-masked").wait_for()
    assert "9876" in page.get_by_test_id("settings-git-token-masked").inner_text()
    assert token not in page.content()
    assert token not in api.get("/api/connection-settings").text

    # 4. パスワードを 7 文字に変えようとする → 入力欄の下に理由が出る
    page.get_by_test_id("password-current").fill(PASSWORD)
    page.get_by_test_id("password-new").fill("1234567")
    page.get_by_test_id("password-submit").click()
    page.get_by_test_id("password-error").wait_for()
    assert "パスワードは 8 文字以上にしてください" in page.get_by_test_id("password-error").inner_text()

    # 5. 環境を作り、環境の中で Git の設定と認証の状態（https:// と http:// の両方）を確かめる
    first = create_environment(api, unique("env"))
    assert run_in_environment(first["id"], "git config --global user.name")[1].strip() == "山田 太郎"
    assert run_in_environment(first["id"], "git config --global user.email")[1].strip() == "yamada@example.test"
    credentials = run_in_environment(first["id"], "cat ~/.git-credentials")[1].split()
    assert sorted(credentials) == sorted([f"https://oauth2:{token}@{git_host}", f"http://oauth2:{token}@{git_host}"])
    assert run_in_environment(first["id"], "git config --global credential.helper")[1].strip() == "store"
    assert git_host in run_in_environment(first["id"], "glab config get token --host " + git_host + " | wc -c; glab auth status 2>&1")[1]
    assert run_in_environment(first["id"], "printenv ANTHROPIC_BASE_URL")[0] != 0

    # 6. AI の接続方式を「接続先を指定」に変え、URL とキーを登録して別の環境を作り、接続先の設定を確かめる
    base_url = MOCK_AI_URL if MODE == "mock" else "https://litellm.example.test"
    page.get_by_test_id("settings-ai-mode-endpoint").check()
    page.get_by_test_id("settings-ai-base-url").fill(base_url)
    page.get_by_test_id("settings-ai-key").fill(MOCK_AI_KEY)
    page.get_by_test_id("settings-save").click()
    wait_until(lambda: api.get("/api/connection-settings").json()["ai_mode"] == "endpoint", 10, what="接続方式の保存")
    assert api.get("/api/connection-settings").json()["ai_key_masked"].endswith(MOCK_AI_KEY[-4:])
    second = create_environment(api, unique("env"))
    assert run_in_environment(second["id"], "printenv ANTHROPIC_BASE_URL")[1].strip() == base_url
    assert run_in_environment(second["id"], "printenv ANTHROPIC_AUTH_TOKEN")[1].strip() == MOCK_AI_KEY

    # 7. 種類を GitHub にして画面を見る → ホスト名の入力欄が消え、「ホスト名: github.com」が出る
    page.get_by_test_id("settings-git-kind").select_option("github")
    page.get_by_test_id("settings-git-host-fixed").wait_for()
    assert "ホスト名: github.com" in page.get_by_test_id("settings-git-host-fixed").inner_text()
    assert page.get_by_test_id("settings-git-host").count() == 0

    # 8. 「登録済みのアクセストークンを消す」にチェックを入れ、トークンの入力欄にも値を入れて保存する → 断られ、トークンは残る
    clear_message = "アクセストークンを消すときは、新しいアクセストークンを入れないでください"
    page.get_by_test_id("settings-git-clear-token").check()
    page.get_by_test_id("settings-git-token").fill("glpat-other-token-1111")
    page.get_by_test_id("settings-save").click()
    page.get_by_test_id("settings-error-git_token").wait_for()
    assert clear_message in page.get_by_test_id("settings-error-git_token").inner_text()
    settings = api.get("/api/connection-settings").json()
    assert settings["git_token_masked"].endswith("9876")
    assert (settings["git_kind"], settings["git_host"]) == ("gitlab", git_host)

    # 9. トークンの入力欄を空にして、チェックだけを入れて保存し、画面を開き直す
    page.get_by_test_id("settings-git-token").fill("")
    page.get_by_test_id("settings-save").click()
    wait_until(lambda: api.get("/api/connection-settings").json()["git_token_masked"] == "", 10, what="トークンの削除")
    page.reload()
    page.get_by_test_id("settings-git-token-missing").wait_for()
    assert "アクセストークンが無いと、非公開のリポジトリの読み書きと" in page.get_by_test_id("settings-git-token-missing").inner_text()
    assert page.get_by_test_id("settings-git-token-masked").count() == 0
    assert page.get_by_test_id("settings-git-clear-token").count() == 0
    settings = api.get("/api/connection-settings").json()
    assert (settings["git_kind"], settings["git_host"], settings["git_token_masked"]) == ("github", "github.com", "")

    # 10. 環境を停止して再開し、環境の中で Git の設定と認証の状態を確かめる → 名前とメールアドレスだけが設定されている
    stop_environment(api, first["id"])
    resume_environment(api, first["id"])
    assert run_in_environment(first["id"], "git config --global user.name")[1].strip() == "山田 太郎"
    assert run_in_environment(first["id"], "git config --global user.email")[1].strip() == "yamada@example.test"
    assert run_in_environment(first["id"], "test -e ~/.git-credentials")[0] != 0
    assert run_in_environment(first["id"], "git config --global credential.helper")[1].strip() == ""
    assert run_in_environment(first["id"], "test -e ~/.config/gh/hosts.yml")[0] != 0
    assert run_in_environment(first["id"], "test -e ~/.config/glab-cli/config.yml")[0] != 0


def test_admin_cleanup_cli(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """サーバーを管理する人が、コマンドで環境を停止し削除できること。"""
    user = make_user("cli")
    api = Api(user["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    name = environment["name"]
    page = login(user)

    # 一覧に A の環境が出る
    code, output = cli("list")
    assert code == 0
    assert f"{user['username']}\t{name}\trunning" in output

    # 無い環境は終了コード 1
    code, output = cli("stop", user["username"], "no-such-env")
    assert code == 1 and "その環境はありません" in output

    # 停止のあと停止中になる
    code, output = cli("stop", user["username"], name)
    assert code == 0, output
    page.reload()
    row = page.get_by_test_id(f"env-row-{name}")
    row.wait_for()
    assert "停止中" in row.get_by_test_id("env-state").inner_text()

    # 削除のあと一覧から消える
    code, output = cli("delete", user["username"], name)
    assert code == 0, output
    page.reload()
    page.get_by_test_id("env-create-link").wait_for()
    assert page.get_by_test_id(f"env-row-{name}").count() == 0
    assert f"\t{name}\t" not in cli("list")[1]


# ---- 接続先を指定した環境の自動モード ----


def _endpoint_settings() -> dict[str, Any]:
    """「接続先を指定」の接続設定（mock モードは模擬の AI サーバー、real モードは .env の AI の接続先）。"""
    if MODE == "mock":
        return {"ai_mode": "endpoint", "ai_base_url": MOCK_AI_URL, "ai_key": MOCK_AI_KEY}
    return {"ai_mode": "endpoint", "ai_base_url": REAL_AI_URL, "ai_key": REAL_AI_KEY, "ai_model": REAL_AI_MODEL}


def _auto_mode_variable(environment_id: int) -> tuple[int, str]:
    """環境の中で、環境の利用者として printenv CLAUDE_CODE_AUTO_MODE_SERVER を実行した終了コードと出力。"""
    return run_in_environment(environment_id, "printenv CLAUDE_CODE_AUTO_MODE_SERVER")


def test_auto_mode_with_endpoint(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """AI の接続先を指定した環境では、自動モードの判定を Claude Code 自身が行い、判定を返さない接続先でも
    自動モードで操作が進み、月額契約の環境には設定が付かないこと。"""
    if MODE == "real" and not REAL_AI_URL:
        pytest.skip("real モードで接続先を指定できる AI（E2E_AI_BASE_URL）が無い")
    user_a, user_b = make_user("autoa", ai=False), make_user("autob", ai=False)
    api_a, api_b = Api(user_a["username"], PASSWORD), Api(user_b["username"], PASSWORD)
    assert api_a.put("/api/connection-settings", _endpoint_settings()).status_code == 200
    assert api_b.put("/api/connection-settings", {"ai_mode": "subscription"}).status_code == 200

    # 1. A で環境 X を作り、環境変数 CLAUDE_CODE_AUTO_MODE_SERVER を確かめる → 0
    env_x = create_environment(api_a, unique("envx"))
    assert _auto_mode_variable(env_x["id"]) == (0, "0\n")

    # 2. X の自動モードの会話で、コマンドの実行を伴う作業を頼む → 確認の表示なしでコマンドが実行される
    #    （mock モードでは、模擬の AI はコマンドの実行を頼めないので、権限の扱いの既定が自動モードであることで代える）
    settings = json.loads(run_in_environment(env_x["id"], "cat ~/.claude/settings.json")[1])
    assert settings["permissions"]["defaultMode"] == "auto"
    if MODE == "real":
        screen = open_environment_screen(login(user_a), env_x)
        ask_in_conversation(screen, "作業フォルダで touch auto-mode-ok.txt を実行してください")
        wait_until(
            lambda: run_in_environment(env_x["id"], "test -f auto-mode-ok.txt")[0] == 0, 300, 5, "AI が実行したコマンド"
        )
        assert "Auto mode is unavailable" not in body_text(screen)

    # 3. B で環境 Y を作り、同じ環境変数を確かめる → 無い（終了コード 1 で何も出ない）
    env_y = create_environment(api_b, unique("envy"))
    assert _auto_mode_variable(env_y["id"]) == (1, "")

    # 4. B の AI の接続方式を「接続先を指定」に変え、Y を停止して再開する → 0
    assert api_b.put("/api/connection-settings", _endpoint_settings()).status_code == 200
    stop_environment(api_b, env_y["id"])
    resume_environment(api_b, env_y["id"])
    assert _auto_mode_variable(env_y["id"]) == (0, "0\n")
