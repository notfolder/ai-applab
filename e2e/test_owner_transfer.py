"""持ち主の変更の E2E。管理者が持ち主を変えられ、元の持ち主の秘密が残らず、新しい持ち主に知らせが届くこと。"""

from typing import Any, Callable

from conftest import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    BASE,
    PASSWORD,
    Api,
    app_path,
    applab,
    body_text,
    clear_mail,
    create_environment,
    owner_with_address,
    production_of,
    register_address,
    released_production,
    run_in_environment,
    smb_can_list,
    unique,
    wait_for_mail,
    wait_state,
    wait_until,
    write_in_environment,
)


def test_owner_transfer(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """管理者が持ち主を変えられ、元の持ち主の秘密が残らず、新しい持ち主に知らせが届くこと。"""
    user_a, api_a, _address_a = owner_with_address(make_user, "owner-a")
    x = create_environment(api_a, unique("x"))
    released_production(api_a, x["id"])
    run_in_environment(x["id"], "docker --context prod ps >/dev/null 2>&1 || true")
    write_in_environment(x["id"], app_path(x["id"], ".env"), "APPLAB_AI_KEY=sk-owner-a-key-0001\nAPP_MODE=production\n")
    user_b = make_user("owner-b")
    api_b = Api(user_b["username"], PASSWORD)
    address_b = f"{user_b['username']}@example.com"
    register_address(api_b, address_b)
    user_c = make_user("owner-c")
    clear_mail()
    admin = login({"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    admin.goto(f"{BASE}/users")
    admin.get_by_test_id(f"user-row-{user_a['username']}").get_by_test_id("user-environments").click()
    row = admin.get_by_test_id(f"owner-env-row-{x['name']}")
    row.wait_for()
    assert row.get_by_test_id("owner-env-production").inner_text().strip() == "本番環境あり"
    # 1. Git の接続先とメールアドレスの無い利用者には変えられない
    row.get_by_test_id("transfer-input").fill(user_c["username"])
    row.get_by_test_id("transfer-submit").click()
    wait_until(
        lambda: "新しい持ち主が接続設定に Git の接続先とメールアドレスを登録していません"
        in row.get_by_test_id("transfer-error").inner_text(),
        15,
        what="Git の接続先とメールアドレスが無いときの理由",
    )
    # 2. B に変える
    row.get_by_test_id("transfer-input").fill(user_b["username"])
    row.get_by_test_id("transfer-submit").click()
    wait_until(lambda: any(e["id"] == x["id"] for e in api_b.get("/api/environments").json()), 30, what="持ち主の変更")
    wait_state(api_b, x["id"], "running")
    # 3. B の一覧と本番環境の詳細画面に、本番の版と中継の記録が残っている
    page_b = login(user_b)
    page_b.goto(f"{BASE}/environments")
    page_b.get_by_test_id(f"env-row-{x['name']}").wait_for()
    detail = production_of(api_b, x["id"])
    assert detail["current"] is not None
    assert detail["relay_records"]
    page_b.goto(f"{BASE}/environments/{x['id']}/production")
    wait_until(lambda: "稼働中" in page_b.get_by_test_id("prod-state").inner_text(), 30, what="本番環境の詳細画面")
    # 4. 作業フォルダの直下の .env の APPLAB_ の行が消え、アプリの変数は残り、共有は B の名前で B だけ
    code, dotenv = run_in_environment(x["id"], "cat " + app_path(x["id"], ".env"))
    assert code == 0
    assert "APPLAB_AI_KEY" not in dotenv and "APP_MODE=production" in dotenv
    share = f"{user_b['username']}-{x['name']}"
    assert smb_can_list(user_b["username"], PASSWORD, share)
    assert not smb_can_list(user_a["username"], PASSWORD, share)
    # 5. A の一覧に X は出ない
    assert all(e["id"] != x["id"] for e in api_a.get("/api/environments").json())
    page_a = login(user_a)
    page_a.goto(f"{BASE}/environments")
    assert x["name"] not in body_text(page_a)
    # 6. B 宛ての「持ち主になりました」
    wait_for_mail(address_b, "持ち主になりました")
    # 7. 管理者でない A は持ち主を変えられない
    w = create_environment(api_a, unique("w"))
    code, _out, err = applab(w["id"], "user", "transfer", user_b["username"], x["name"], user_a["username"])
    assert (code, err.strip()) == (1, "この操作は管理者だけができます")
    # 8. 本番環境を持つ B の無効化には知らせが出る
    admin.goto(f"{BASE}/users")
    admin.get_by_test_id(f"user-row-{user_b['username']}").get_by_test_id("user-disable").click()
    dialog = admin.get_by_test_id("disable-dialog")
    assert "この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください" in dialog.inner_text()
    admin.get_by_test_id("disable-cancel").click()
