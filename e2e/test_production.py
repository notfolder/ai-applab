"""本番環境の E2E。作成、リリース、自動で前の版に戻す、操作、本番の .env と上限、削除の規則、画面、共通のスキル。"""

import re
from typing import Any, Callable

import pytest
from conftest import (
    BASE,
    app_url,
    owner_with_address,
    page_text,
    released_production,
    PASSWORD,
    STACK,
    Api,
    app_path,
    applab,
    body_text,
    clear_mail,
    client,
    commit_production_app,
    create_environment,
    create_app_repository,
    create_production,
    ensure_pushed_workspace,
    git_with_token,
    mail_text,
    production_container,
    production_of,
    push_to_default_branch,
    register_address,
    run_in_app_git,
    run_in_environment,
    run_in_production,
    run_on_nas,
    set_basic_dotenv,
    set_origin,
    stack_container,
    stop_environment,
    unique,
    wait_for_mail,
    wait_production,
    wait_production_operation,
    wait_until,
    write_in_environment,
)

ACCEPTED = "依頼を受け付けました"


def test_production_creation(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """本番環境を作れ、数と、Git の接続先とメールアドレスの規則が効くこと。"""
    owner = make_user("pcreate")
    api = Api(owner["username"], PASSWORD)
    x = create_environment(api, unique("x"))
    y = create_environment(api, unique("y"))
    # 前提: X と Y の作業フォルダは、E2E の Git サーバーのリポジトリの既定のブランチに push 済み
    #   （Git の接続先を登録する前なので、テストがヘッダーを付けた git push で行う）
    ensure_pushed_workspace(x["id"])
    ensure_pushed_workspace(y["id"])
    page = login(owner)
    # 1. Git の接続先とメールアドレスが無いと作れない
    page.goto(f"{BASE}/environments/{x['id']}")
    page.get_by_test_id("production-create").click()
    wait_until(
        lambda: "接続設定に Git の接続先とメールアドレスを登録してください"
        in page.get_by_test_id("production-error").inner_text(),
        15,
        what="Git の接続先とメールアドレスが無いときの理由",
    )
    # 2. E2E の Git サーバーの Git の接続先とメールアドレスを登録して作る
    register_address(api, f"{owner['username']}@example.com")
    page.get_by_test_id("production-create").click()
    wait_production(api, x["id"], "running", 180)
    # 3. 一覧の本番の列
    page.goto(f"{BASE}/environments")
    row = page.get_by_test_id(f"env-row-{x['name']}")
    wait_until(lambda: row.get_by_test_id("env-production").inner_text().strip() == "稼働中・監視していない", 30,
               what="一覧の本番の列")
    # 4. 2 つ目は作れない
    code, out, err = applab(x["id"], "prod", "create")
    assert (code, err.strip()) == (1, "本番環境は既にあります"), out + err
    # 5. 本番環境は環境の数に入らない
    page.goto(f"{BASE}/environments/new")
    name = unique("z")
    page.get_by_test_id("create-name").fill(name)
    page.get_by_test_id("create-set-s1").wait_for()  # セットはどれにもチェックを入れない
    page.get_by_test_id("create-submit").click()
    page.wait_for_url(f"{BASE}/environments")
    assert any(e["name"] == name for e in api.get("/api/environments").json())
    # 6. ほかの環境の本番環境は作れる
    code, out, err = applab(y["id"], "prod", "create")
    assert (code, out.strip()) == (0, ACCEPTED), out + err
    wait_production(api, y["id"], "running", 180)
    # 7. 本番環境があるあいだは Git の接続先とメールアドレスを消せない
    page.goto(f"{BASE}/settings")
    # 画面が登録済みの接続設定を読み終えてから選ぶ（読み終える前に選ぶと、読んだ値で上書きされる）
    wait_until(lambda: page.get_by_test_id("settings-git-kind").input_value() != "", 15,
               what="個人設定の画面が登録済みの Git の接続先を読み終える")
    page.get_by_test_id("settings-git-kind").select_option("")
    page.get_by_test_id("settings-save").click()
    wait_until(
        lambda: "本番環境があるあいだは、Git の接続先とメールアドレスを消せません"
        in page.get_by_test_id("settings-error-git_user_email").inner_text(),
        15,
        what="Git の接続先とメールアドレスを消せない理由",
    )
    assert "通知のメールの宛先にもなります" in page.get_by_test_id("settings-email-notice").inner_text()


def test_release(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """確かめた版だけを本番に出せ、リリースの前の確かめが効き、本番の .env とデータが残ること。"""
    owner, api, _address = owner_with_address(make_user, "release")
    member = make_user("member", ai=False)
    x = create_environment(api, unique("x"))
    production = create_production(api, x["id"])
    commit_production_app(x["id"], "version-1")
    for arguments in (("prod", "env", "set", "WEB_PORT", "8000"), ("prod", "env", "set", "WEB_MEMORY", "256m")):
        assert applab(x["id"], *arguments)[0] == 0
    # 1. 公開アプリが無い
    code, _out, err = applab(x["id"], "prod", "release")
    assert (code, err.strip()) == (1, "先に本番の公開アプリを登録してください")
    # 2. 本番の .env に無い項目
    assert applab(x["id"], "app", "add", "web", "8000", "--prod")[0] == 0
    code, _out, err = applab(x["id"], "prod", "release")
    assert (code, err.strip()) == (1, "本番の .env に次の項目がありません: DB_PASSWORD, DB_MAX_CONNECTIONS")
    # 3. 秘密と調整値
    write_in_environment(x["id"], app_path(x["id"], ".env"), "APPLAB_PROD_DB_PASSWORD=db-secret-pass-9876\n")
    assert applab(x["id"], "prod", "env", "secret", "DB_PASSWORD")[0] == 0
    assert applab(x["id"], "prod", "env", "set", "DB_MAX_CONNECTIONS", "50")[0] == 0
    code, out, _err = applab(x["id"], "prod", "env", "list")
    assert code == 0
    assert "DB_PASSWORD\t****9876" in out.splitlines()
    assert "DB_MAX_CONNECTIONS\t50" in out.splitlines()
    assert "db-secret-pass" not in out
    # 4. コミットしていない変更は含めない
    write_in_environment(x["id"], app_path(x["id"], "notes.txt"), "not committed\n")
    code, out, _err = applab(x["id"], "prod", "release")
    assert (code, out.splitlines()) == (0, ["コミットしていない変更は含めていません", ACCEPTED])
    # 5. 稼働中になり、リリースした版が出る
    head = run_in_environment(x["id"], "git rev-parse HEAD")[1].strip()
    detail = wait_production(api, x["id"], "running", last_result="リリースしました")
    code, out, _err = applab(x["id"], "prod", "show")
    assert f"今の版\t{head}" in out
    # 6. 部門の人が本番の URL を開いてデータを入れる
    assert applab(x["id"], "viewer", "add", "web", member["username"], "--prod")[0] == 0
    viewer = login(member)
    text = page_text(viewer, app_url(detail) + "add?item=data-1")
    assert "version-1" in text and "data-1" in text
    # 7. 直してリリースし直す（コミットしていなかったファイルは片付ける）
    run_in_environment(x["id"], "rm -f notes.txt")
    second = commit_production_app(x["id"], "version-2")
    assert applab(x["id"], "prod", "release")[0] == 0
    wait_until(lambda: (production_of(api, x["id"])["current"] or {}).get("commit") == second, 60, what="版 2")
    wait_production(api, x["id"], "running", last_result="リリースしました")
    # 8. 直した版が出て、データと本番の .env が残る
    text = wait_until(lambda: (t if "version-2" in (t := page_text(viewer, app_url(detail))) else None), 120, 3,
                      what="直した版の表示")
    assert "data-1" in text
    out = applab(x["id"], "prod", "env", "list")[1]
    assert "DB_PASSWORD\t****9876" in out and "DB_MAX_CONNECTIONS\t50" in out
    # 本番環境の保存領域の .env に本番の .env の項目があり、作業フォルダの .env は写っていない
    pid = production["id"]
    result = stack_container("applab").exec_run(["cat", f"/volumes/prod-state/{pid}/env/.env"])
    assert "DB_MAX_CONNECTIONS='50'" in result.output.decode()
    result = stack_container("applab").exec_run(["ls", "-a", f"/volumes/prod-state/{pid}/app/current"])
    listing = result.output.decode().split()
    assert ".env" not in listing and "notes.txt" not in listing
    # 9. .env.example が無い版は出せない（コミットしたあと既定のブランチに push してからリリースする）
    run_in_environment(x["id"], "git rm -q .env.example && git -c user.name=e2e -c user.email=e2e@example.test commit -q -m drop")
    push_to_default_branch(x["id"])
    code, _out, err = applab(x["id"], "prod", "release")
    assert (code, err.strip()) == (1, ".env.example がありません")


def test_auto_rollback(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """起動しない版を出すと自動で前の版に戻り、メールで知らせ、戻せる版が 1 つだけであること。"""
    owner, api, address = owner_with_address(make_user, "rollback")
    x = create_environment(api, unique("x"))
    detail, first = released_production(api, x["id"], wait_minutes=1)
    clear_mail()
    # 1. 起動しない版をリリースする
    commit_production_app(x["id"], "version-2", broken=True)
    assert applab(x["id"], "prod", "release")[0] == 0
    # 2. リリースと自動で前の版に戻す操作が終わると（600 秒まで待つ）、前の版に戻り、メールが届いている
    after = wait_production_operation(api, x["id"])
    assert (after["state"], after["last_result"]) == ("running", "起動しなかったので前の版に戻しました")
    assert after["current"]["commit"] == first
    out = applab(x["id"], "prod", "show")[1]
    assert "最後の結果\t起動しなかったので前の版に戻しました" in out
    assert "前の版\t無し" in out
    mails = wait_for_mail(address, "起動しなかったので前の版に戻しました")
    assert "本番のデータは戻っていません" in mail_text(mails[0])
    # 3. 本番の URL は版 1
    page = login(owner)
    assert "version-1" in page_text(page, app_url(detail))
    # 4. 戻せる版は 1 つだけ
    code, _out, err = applab(x["id"], "prod", "rollback", "--yes")
    assert (code, err.strip()) == (1, "戻せる前の版がありません")
    # 5. 初めてのリリースが起動しない
    y = create_environment(api, unique("y"))
    create_production(api, y["id"])
    assert applab(y["id"], "app", "add", "web", "8000", "--prod")[0] == 0
    commit_production_app(y["id"], "version-1", broken=True)
    set_basic_dotenv(y["id"])
    assert applab(y["id"], "prod", "wait", "1")[0] == 0
    assert applab(y["id"], "prod", "release")[0] == 0
    failed = wait_production(api, y["id"], "startup_failed", 600)
    assert failed["last_result"] == "起動しませんでした"
    wait_for_mail(address, "起動しませんでした")


def test_production_operations(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """前の版に戻す、再起動、停止、再開、起動を待つ時間の変更ができ、確認を求め、重なると断ること。"""
    owner, api, _address = owner_with_address(make_user, "ops")
    x = create_environment(api, unique("x"))
    detail, first = released_production(api, x["id"])
    commit_production_app(x["id"], "version-2")
    assert applab(x["id"], "prod", "release")[0] == 0
    wait_until(lambda: production_of(api, x["id"])["previous"] is not None, 120, what="版 2 のリリース")
    wait_production(api, x["id"], "running")
    page = login(owner)
    # 1. --yes が無ければ確認だけ
    code, out, err = applab(x["id"], "prod", "rollback")
    assert code == 1 and out == ""
    assert err.strip() == f"前の版（{first[:7]}）に戻します。データは戻りません。戻すときは --yes を付けて実行し直してください"
    # 2. 前の版に戻す
    assert applab(x["id"], "prod", "rollback", "--yes")[0] == 0
    wait_production(api, x["id"], "running", last_result="前の版に戻しました")
    wait_until(lambda: "version-1" in page_text(page, app_url(detail)), 120, 3, what="版 1 の表示")
    # 3. 再起動が重なると断る
    assert applab(x["id"], "prod", "restart", "web")[0] == 0
    code, _out, err = applab(x["id"], "prod", "restart")
    assert (code, err.strip()) == (1, "ほかの操作を実行中です")
    wait_production(api, x["id"], "running")
    # 4. 停止すると公開アプリも中継も止まる
    assert applab(x["id"], "prod", "stop")[0] == 0
    wait_production(api, x["id"], "stopped", 120)
    assert "アプリは現在動いていません" in page_text(page, app_url(detail))
    code, output = run_in_environment(x["id"], "docker --context prod ps")
    assert code != 0 and "本番環境は停止中です" in output, output
    # 5. 再開
    assert applab(x["id"], "prod", "resume")[0] == 0
    wait_production(api, x["id"], "running", 180)
    # 6. 起動を待つ時間
    code, _out, err = applab(x["id"], "prod", "wait", "31")
    assert (code, err.strip()) == (1, "1 から 30 までの分で指定してください")
    assert applab(x["id"], "prod", "wait", "5")[1].strip() == "起動を待つ時間を変えました"
    assert production_of(api, x["id"])["startup_wait_minutes"] == 5
    # 7. 無いサービス
    code, _out, err = applab(x["id"], "prod", "restart", "nothing")
    assert (code, err.strip()) == (1, "そのサービスはありません")


def test_production_dotenv_and_limits(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """本番の .env と上限を変えられ、起動しない変更は自動で前に戻ること。"""
    owner, api, address = owner_with_address(make_user, "dotenv")
    x = create_environment(api, unique("x"))
    detail, _commit = released_production(api, x["id"], wait_minutes=1)
    clear_mail()
    # 1. 名前の規則
    code, _out, err = applab(x["id"], "prod", "env", "set", "web_port", "9000")
    assert (code, err.strip()) == (1, "項目の名前は半角の英大文字、数字、下線にしてください")
    # 2. 起動しない値は前に戻る
    assert applab(x["id"], "prod", "env", "set", "WEB_PORT", "9999")[0] == 0
    after = wait_production_operation(api, x["id"])
    assert (after["state"], after["last_result"]) == ("running", "起動しなかったので本番の .env を前に戻しました")
    assert "WEB_PORT\t8000" in applab(x["id"], "prod", "env", "list")[1].splitlines()
    page = login(owner)
    assert "version-1" in page_text(page, app_url(detail))
    wait_for_mail(address, "起動しなかったので本番の .env を前に戻しました")
    # 3. 無い項目
    code, _out, err = applab(x["id"], "prod", "env", "unset", "NOTHING")
    assert (code, err.strip()) == (1, "その項目はありません")
    # 4. 上限
    code, _out, err = applab(x["id"], "prod", "limit", "--memory", "8")
    assert (code, err.strip()) == (1, "上限は最大でメモリ 4GB、CPU 2 個です")
    assert applab(x["id"], "prod", "limit", "--memory", "3", "--cpus", "2")[0] == 0
    wait_production(api, x["id"], "running", 300)
    # 5. 上限が変わっている
    out = applab(x["id"], "prod", "show")[1]
    assert "上限\tメモリ 3GB（最大 4GB）、CPU 2 個（最大 2 個）" in out
    container = production_container(detail["id"])
    container.reload()
    host_config = container.attrs["HostConfig"]
    assert host_config["Memory"] == 3 * 1024**3
    assert host_config["NanoCpus"] == 2_000_000_000


def test_production_delete_rules(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """本番環境がある環境は消せず、本番環境の削除は確認を求めること。"""
    owner, api, _address = owner_with_address(make_user, "pdelete")
    x = create_environment(api, unique("x"))
    detail, _commit = released_production(api, x["id"])
    page = login(owner)
    # 1. 画面から環境を消そうとする
    page.goto(f"{BASE}/environments")
    row = page.get_by_test_id(f"env-row-{x['name']}")
    row.get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-name-input").fill(x["name"])
    page.get_by_test_id("delete-confirm").click()
    wait_until(lambda: "先に本番環境を削除してください" in page.get_by_test_id("delete-error").inner_text(), 15,
               what="環境の削除の断り")
    # 2. コマンドでも消せない
    code, _out, err = applab(x["id"], "env", "delete", "--env", x["name"], "--yes")
    assert (code, err.strip()) == (1, "先に本番環境を削除してください")
    # 3. --yes が無ければ何もしない
    code, _out, err = applab(x["id"], "prod", "delete")
    assert (code, err.strip()) == (1, "本番のデータも消えます。戻せません。削除するときは --yes を付けて実行し直してください")
    assert production_of(api, x["id"])["state"] == "running"
    # 4. 削除すると一覧の本番の列が「無し」になり、資源が消える
    assert applab(x["id"], "prod", "delete", "--yes")[0] == 0
    wait_until(lambda: api.get(f"/api/environments/{x['id']}/production").status_code == 404, 180, 2,
               what="本番環境の削除")
    page.goto(f"{BASE}/environments")
    wait_until(lambda: page.get_by_test_id(f"env-row-{x['name']}").get_by_test_id("env-production").inner_text().strip()
               == "無し", 30, what="一覧の本番の列")
    pid = detail["id"]
    assert not client.containers.list(all=True, filters={"name": f"{STACK}-prod-{pid}"})
    assert not [n for n in client.networks.list(names=[f"{STACK}-prod-{pid}-net"]) if n.name == f"{STACK}-prod-{pid}-net"]
    assert stack_container("applab").exec_run(["test", "-e", f"/volumes/prod-state/{pid}"]).exit_code != 0
    # 5. 環境を消せる
    response = api.delete(f"/api/environments/{x['id']}", {"name": x["name"]})
    assert response.status_code == 200, response.text


def test_production_screen(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """コマンドでできる本番環境の操作が、本番環境の詳細画面からもできること（NAS のマウントは別のテスト）。"""
    owner, api, _address = owner_with_address(make_user, "screen")
    member = make_user("pmember", ai=False)
    x = create_environment(api, unique("x"))
    detail, first = released_production(api, x["id"])
    second = commit_production_app(x["id"], "version-2")
    page = login(owner)
    # 1. 本番環境の詳細画面を開く
    page.goto(f"{BASE}/environments/{x['id']}/production")
    wait_until(lambda: page.get_by_test_id("prod-state").inner_text().strip() == "稼働中", 30, what="詳細画面")
    # 2. 本番の .env の項目と秘密、上限と起動を待つ時間
    page.get_by_test_id("dotenv-name-input").fill("FEATURE_FLAG")
    page.get_by_test_id("dotenv-value-input").fill("on")
    page.get_by_test_id("dotenv-add").click()
    # 画面の依頼が届いて入力欄が空に戻るのを待ってから、次の項目を入れる
    wait_until(lambda: any(item["name"] == "FEATURE_FLAG" for item in production_of(api, x["id"])["dotenv"]), 30,
               what="項目の追加")
    wait_until(lambda: page.get_by_test_id("dotenv-name-input").input_value() == "", 15, what="入力欄が空に戻る")
    wait_production(api, x["id"], "running", 300)
    page.get_by_test_id("dotenv-name-input").fill("API_TOKEN")
    page.get_by_test_id("dotenv-secret").check()
    assert page.get_by_test_id("dotenv-value-input").get_attribute("type") == "password"
    page.get_by_test_id("dotenv-value-input").fill("secret-token-4321")
    page.get_by_test_id("dotenv-add").click()
    wait_until(
        lambda: any(item["name"] == "API_TOKEN" for item in production_of(api, x["id"])["dotenv"]),
        30,
        what="秘密の項目の追加（画面の理由: " + _text_or_empty(page, "dotenv-error") + "）",
    )
    wait_production(api, x["id"], "running", 300)
    wait_until(lambda: page.get_by_test_id("dotenv-name-input").input_value() == "", 15, what="入力欄が空に戻る")
    page.reload()
    wait_until(lambda: "****4321" in page.get_by_test_id("dotenv-row-API_TOKEN").inner_text(), 30, what="秘密の伏せ字")
    assert "secret-token-4321" not in body_text(page)
    page.get_by_test_id("dotenv-name-input").fill("bad-name")
    page.get_by_test_id("dotenv-value-input").fill("x")
    page.get_by_test_id("dotenv-add").click()
    wait_until(lambda: "項目の名前は半角の英大文字、数字、下線にしてください" in page.get_by_test_id("dotenv-error").inner_text(),
               15, what="名前の規則の理由")
    # 操作の実行中は画面が 3 秒ごとに詳細を取り直して入力欄を書き戻すので、取り直しが止まってから入れる
    page.reload()
    wait_until(lambda: page.get_by_test_id("prod-state").inner_text().strip() == "稼働中", 30, what="詳細画面")

    def fill_limits() -> bool:
        page.get_by_test_id("limit-memory").fill("3")
        page.get_by_test_id("limit-wait").fill("4")
        page.wait_for_timeout(1000)
        return (page.get_by_test_id("limit-memory").input_value(), page.get_by_test_id("limit-wait").input_value()) == (
            "3",
            "4",
        )

    wait_until(fill_limits, 30, what="上限と起動を待つ時間の入力")
    page.get_by_test_id("limit-save").click()
    wait_production(api, x["id"], "running", 300, startup_wait_minutes=4)
    assert production_of(api, x["id"])["limits"]["memory_gb"] == 3
    # 3. リリース、前の版に戻す、再起動、停止と再開
    page.reload()
    page.get_by_test_id("prod-commit-input").fill(second)
    page.get_by_test_id("prod-release").click()
    wait_until(lambda: (production_of(api, x["id"])["current"] or {}).get("commit") == second, 60, what="版 2")
    wait_production(api, x["id"], "running", last_result="リリースしました")
    page.reload()
    page.get_by_test_id("prod-rollback").click()
    assert f"前の版（{first[:7]}）に戻します。データは戻りません" in page.get_by_test_id("rollback-dialog").inner_text()
    page.get_by_test_id("rollback-confirm").click()
    wait_production(api, x["id"], "running", last_result="前の版に戻しました")
    page.reload()
    with page.expect_response(lambda response: response.url.endswith("/production/restart")):
        page.get_by_test_id("prod-restart").click()
    wait_production(api, x["id"], "running", 300)
    page.reload()
    page.get_by_test_id("prod-stop").click()
    wait_production(api, x["id"], "stopped", 120)
    page.reload()
    page.get_by_test_id("prod-resume").click()
    wait_production(api, x["id"], "running", 180)
    # 4. 本番の公開アプリと開ける人
    page.reload()
    page.get_by_test_id("app-name-input").fill("admin-app")
    page.get_by_test_id("app-port-input").fill("8001")
    page.get_by_test_id("app-register").click()
    row = page.get_by_test_id("app-row-admin-app")
    row.wait_for()
    row.get_by_test_id("app-viewer-input").fill(member["username"])
    row.get_by_test_id("app-viewer-add").click()
    wait_until(lambda: row.get_by_test_id(f"app-viewer-{member['username']}").count() == 1, 15, what="開ける人の追加")
    # 6. 中継の記録
    run_in_environment(x["id"], "docker --context prod ps >/dev/null 2>&1 || true")
    page.reload()
    wait_until(lambda: "ps" in " ".join(page.get_by_test_id("relay-row").all_inner_texts()), 30, what="中継の記録")
    # 7. 削除は名前を求め、本番のデータも消えると出る
    page.get_by_test_id("prod-delete").click()
    dialog = page.get_by_test_id("prod-delete-dialog")
    assert "本番のデータも消えます。戻せません" in dialog.inner_text()
    page.get_by_test_id("prod-delete-name-input").fill("wrong")
    page.get_by_test_id("prod-delete-confirm").click()
    wait_until(lambda: "環境の名前が違います" in page.get_by_test_id("prod-delete-error").inner_text(), 15, what="名前の確認")
    page.get_by_test_id("prod-delete-name-input").fill(x["name"])
    page.get_by_test_id("prod-delete-confirm").click()
    wait_until(lambda: api.get(f"/api/environments/{x['id']}/production").status_code == 404, 180, 2,
               what="本番環境の削除")
    assert detail


def _text_or_empty(page: Any, test_id: str) -> str:
    locator = page.get_by_test_id(test_id)
    return locator.inner_text() if locator.count() else ""


@pytest.mark.real_only
def test_production_screen_nas_mount(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """本番環境の詳細画面から、本番環境に NAS のマウントを足して外せること（real モードだけ）。"""
    owner, api, _address = owner_with_address(make_user, "pnas")
    x = create_environment(api, unique("x"))
    create_production(api, x["id"])
    folder = unique("e2e-prod-nas")
    code, output = run_on_nas(f"mkdir -p {folder} && echo prod-nas-ok > {folder}/hello.txt")
    assert code == 0, output
    try:
        page = login(owner)
        page.goto(f"{BASE}/environments/{x['id']}/production")
        page.get_by_test_id("nas-path-input").fill(folder)
        page.get_by_test_id("nas-target-input").fill("data")
        page.get_by_test_id("nas-add").click()
        assert "本番環境を作り直します。本番のアプリが止まります" in page.get_by_test_id("nas-dialog").inner_text()
        page.get_by_test_id("nas-confirm").click()
        wait_until(lambda: production_of(api, x["id"])["nas_mounts"], 60, what="本番環境の NAS のマウント")
        detail = wait_production(api, x["id"], "running", 300)
        assert "NAS に接続できませんでした" not in detail["warnings"]
        code, output = run_in_production(detail["id"], "cat /mnt/nas/data/hello.txt")
        assert (code, output.strip()) == (0, "prod-nas-ok"), output
        page.reload()
        page.get_by_test_id("nas-remove").click()
        page.get_by_test_id("nas-confirm").click()
        wait_until(lambda: not production_of(api, x["id"])["nas_mounts"], 60, what="本番環境の NAS のマウントの解除")
        wait_production(api, x["id"], "running", 300)
    finally:
        run_on_nas(f"rm -rf {folder}")


def test_common_skills_guide_production(make_user: Callable[..., dict[str, str]]) -> None:
    """共通のスキルに本番環境の運用の案内があること。"""
    owner = make_user("skillsp")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    code, guide = run_in_environment(environment["id"], "cat /home/node/.claude/skills/production-operations/SKILL.md")
    assert code == 0, guide
    headings = [line[3:].strip() for line in guide.splitlines() if line.startswith("## ")]
    assert headings == [
        "本番環境を作る前とリリースの前に、リモートの既定のブランチへ push する",
        "リリースの頼み方と結果の確かめ方",
        "本番の調整値は compose のファイルに変数で書く",
        ".env.example に項目の名前を書く",
        "DB の形の移行はアプリの起動のときに行う",
        "本番は調べるだけにし、直すのは開発兼検証環境で行う",
        "本番のデータを直すのは持ち主に頼まれたときだけ",
        "本番のデータを開発兼検証環境に写さない",
        "直すついでにライブラリとイメージの更新を確かめる",
        "本番環境ができたら、開発兼検証環境の公開アプリの開ける人を見直す",
    ]
    for text in ("applab prod release", "--commit", "applab prod show", "applab prod env set", "applab prod env secret",
                 "APPLAB_PROD_", "docker --context prod"):
        assert text in guide, text
    code, compose_skill = run_in_environment(environment["id"], "cat /home/node/.claude/skills/docker-compose-app/SKILL.md")
    assert code == 0
    assert "${名前}" in compose_skill and "名前付きのボリューム" in compose_skill
    code, settings_skill = run_in_environment(environment["id"], "cat /home/node/.claude/skills/platform-settings/SKILL.md")
    assert code == 0
    for text in ("applab prod", "--prod", "applab user transfer"):
        assert text in settings_skill, text
    assert re.search(r"本番のデータも消えます", settings_skill)


def test_push_required_for_production(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """リモートの既定のブランチに push していなければ本番環境を作れず、既定のブランチにあるコミットだけを
    リリースでき、前の版に戻すときは確かめないこと。"""
    owner, api, _address = owner_with_address(make_user, "push")
    x = create_environment(api, unique("x"))
    y = create_environment(api, unique("y"))
    stop_environment(api, y["id"])
    repository = create_app_repository()
    repository_name = repository.rsplit("/", 1)[-1]
    # 1. 作業フォルダが空のまま applab prod create を実行する
    code, _out, err = applab(x["id"], "prod", "create")
    assert (code, err.strip()) == (1, "作業フォルダが Git リポジトリではありません"), err
    # 2. git init してコミットし、origin を H 以外のホストにして実行する
    first = commit_production_app(x["id"], "version-1", push=False)
    set_origin(x["id"], "http://other.example.test/team/app.git")
    code, _out, err = applab(x["id"], "prod", "create")
    assert (code, err.strip()) == (1, "リモートのリポジトリが、接続設定の Git のホストと違います"), err
    # 3. origin を R にして（push はせずに）実行する
    set_origin(x["id"], repository)
    code, _out, err = applab(x["id"], "prod", "create")
    assert (code, err.strip()) == (1, "リモートの既定のブランチが分かりません。リモートのリポジトリに push してください"), err
    # 4. main を R に push して実行する → 本番環境ができる
    code, output = git_with_token(x["id"], "push -q origin HEAD:refs/heads/main")
    assert code == 0, output
    code, out, err = applab(x["id"], "prod", "create")
    assert (code, out.strip()) == (0, ACCEPTED), out + err
    wait_production(api, x["id"], "running", 180)
    # 5. 停止中の Y を対象に実行する
    code, _out, err = applab(x["id"], "prod", "create", "--env", y["name"])
    assert (code, err.strip()) == (1, "環境を再開してから本番環境を作ってください"), err
    # 6 と 7 の前に、本番の公開アプリと本番の .env の項目をそろえ、既定のブランチの版を 1 度リリースしておく
    assert applab(x["id"], "app", "add", "web", "8000", "--prod")[0] == 0
    set_basic_dotenv(x["id"])
    assert applab(x["id"], "prod", "release")[0] == 0
    wait_production(api, x["id"], "running", last_result="リリースしました")
    assert production_of(api, x["id"])["current"]["commit"] == first
    # 6. ブランチ feature-a にコミットして push し、そのコミットを指定してリリースする
    code, output = run_in_environment(
        x["id"],
        "git switch -q -c feature-a && echo feature > feature.txt && git add feature.txt"
        " && git -c user.name=e2e -c user.email=e2e@example.test commit -q -m feature && git rev-parse HEAD",
    )
    assert code == 0, output
    feature = output.strip().splitlines()[-1]
    code, output = git_with_token(x["id"], "push -q origin feature-a")
    assert code == 0, output
    code, _out, err = applab(x["id"], "prod", "release", "--commit", feature)
    assert (code, err.strip()) == (1, "そのコミットはリモートの既定のブランチ（main）にありません"), err
    # 7. 別の作業コピーから R の main に feature-a をマージして push し、--commit なしでリリースする
    work = f"/tmp/{unique('merge')}"
    code, output = run_in_app_git(
        f"set -e; git clone -q /srv/git/{repository_name} {work}; cd {work};"
        " git -c user.name=e2e -c user.email=e2e@example.test merge -q --no-ff origin/feature-a -m merge;"
        f" git push -q origin HEAD:main; git rev-parse HEAD; rm -rf {work}"
    )
    assert code == 0, output
    merged = output.strip().splitlines()[-1]
    code, out, err = applab(x["id"], "prod", "release")
    assert (code, out.strip()) == (0, ACCEPTED), out + err
    wait_until(lambda: (production_of(api, x["id"])["current"] or {}).get("commit") == merged, 60, what="マージした版")
    wait_production(api, x["id"], "running", last_result="リリースしました")
    code, out, _err = applab(x["id"], "prod", "show")
    assert f"今の版\t{merged}" in out and "リモートの既定のブランチ\tmain" in out.splitlines(), out
    # 8. 本番環境の詳細画面のリリースの欄
    page = login(owner)
    page.goto(f"{BASE}/environments/{x['id']}/production")
    wait_until(lambda: "リモートの既定のブランチ: main" in page.get_by_test_id("prod-default-branch").inner_text(), 30,
               what="リモートの既定のブランチの表示")
    assert "空ならリモートの既定のブランチの最新" in page.get_by_test_id("prod-commit-hint").inner_text()
    # 9 と 10. H を止めてリリースすると接続できないと断られ、前の版に戻すは確かめずにできる
    app_git = stack_container("app-git")
    app_git.stop(timeout=10)
    try:
        code, _out, err = applab(x["id"], "prod", "release")
        assert (code, err.strip()) == (1, "リモートのリポジトリに接続できませんでした"), err
        code, out, err = applab(x["id"], "prod", "rollback", "--yes")
        assert (code, out.strip()) == (0, ACCEPTED), out + err
        wait_production(api, x["id"], "running", last_result="前の版に戻しました")
        assert production_of(api, x["id"])["current"]["commit"] == first
    finally:
        app_git.start()
        wait_until(lambda: run_in_app_git("test -d /srv/git")[0] == 0, 30, what="E2E の Git サーバーの再起動")
