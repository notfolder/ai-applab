"""作業フォルダ（/workspace/<環境の名前>）の E2E。リポジトリを指定した環境の作成、リポジトリの URL の誤り、
作業フォルダの書き込みの権限、共通のスキルの作業フォルダの案内。"""

import shlex
import time
from typing import Any, Callable

import smbclient
from conftest import (
    BASE,
    PASSWORD,
    Api,
    app_dir,
    app_git_url,
    applab,
    body_text,
    create_app_repository,
    create_environment,
    owner_with_address,
    run_in_app_git,
    run_in_environment,
    smb_path,
    smb_session,
    stack_container,
    unique,
    wait_state,
    wait_until,
)

ACCEPTED = "依頼を受け付けました"
BAD_FORM = "URL の形が正しくありません"
HAS_CREDENTIALS = "URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください"
TOO_LONG = "URL は 500 文字までにしてください"
CLONE_NOT_FOUND = "リポジトリを clone できませんでした: リポジトリが見つかりません。URL と読む権限を確かめてください"
CLONE_AUTH_FAILED = (
    "リポジトリを clone できませんでした: 認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください"
)
UNSAVED = "Git に保管していない変更があります。削除すると戻せません"

# 画面の中で、画面のトークンを付けて claudecodeui のプロジェクトの一覧を読む
PROJECTS_SCRIPT = """
async () => {
  const token = localStorage.getItem('auth-token');
  const headers = {Authorization: 'Bearer ' + token};
  const raw = await (await fetch('/api/projects', {headers})).json();
  const list = Array.isArray(raw) ? raw : (raw.projects || (raw.data && raw.data.projects) || raw.data || []);
  return list.map(p => ({
    id: p.projectId || p.id || p.name,
    path: p.fullPath || p.path || p.projectPath || '',
    name: p.displayName || p.name || ''
  }));
}
"""

# 画面の中で、API キーを作り、作業フォルダで会話を始める
CONVERSATION_SCRIPT = """
async (projectPath) => {
  const token = localStorage.getItem('auth-token');
  const headers = {Authorization: 'Bearer ' + token, 'Content-Type': 'application/json'};
  const created = await (await fetch('/api/settings/api-keys', {
    method: 'POST', headers, body: JSON.stringify({keyName: 'e2e-app-folder'})
  })).json();
  let apiKey = created.apiKey;
  if (apiKey && typeof apiKey === 'object') { apiKey = apiKey.apiKey || apiKey.api_key || apiKey.key; }
  const response = await fetch('/api/agent', {
    method: 'POST',
    headers: {'x-api-key': apiKey, 'Content-Type': 'application/json'},
    body: JSON.stringify({projectPath, message: 'こんにちは', provider: 'claude', stream: false, permissionMode: 'plan'})
  });
  return {status: response.status, body: await response.json()};
}
"""

# 画面の中で、画面のトークンを付けて claudecodeui の worktree を作る
WORKTREE_SCRIPT = """
async ([project, branch]) => {
  const token = localStorage.getItem('auth-token');
  const headers = {Authorization: 'Bearer ' + token, 'Content-Type': 'application/json'};
  const response = await fetch('/api/worktrees/create', {method: 'POST', headers, body: JSON.stringify({project, branch})});
  return {status: response.status, body: await response.text()};
}
"""


def _row(page: Any, name: str) -> Any:
    return page.get_by_test_id(f"env-row-{name}")


def _open_screen(page: Any, name: str) -> Any:
    """環境の一覧画面の「開く」から環境の画面に入り、その画面を返す。"""
    page.goto(f"{BASE}/environments")
    _row(page, name).wait_for()
    with page.expect_popup() as popup_info:
        _row(page, name).get_by_test_id("env-open").click()
    screen = popup_info.value
    screen.wait_for_url(lambda url: "__applab_enter" not in url)
    screen.wait_for_load_state("networkidle")
    return screen


def _project(screen: Any, path: str) -> dict[str, str]:
    """claudecodeui のプロジェクトの一覧から、場所が path のプロジェクトを探す。"""
    return wait_until(
        lambda: next((p for p in screen.evaluate(PROJECTS_SCRIPT) if p["path"] == path), None),
        60,
        2,
        what=f"claudecodeui のプロジェクト {path}",
    )


def _create_repository_with_file() -> str:
    """E2E の Git サーバーに、既定のブランチ main にファイルが 1 つあるリポジトリを作り、URL を返す。"""
    url = create_app_repository()
    name = url.rsplit("/", 1)[-1]
    work = f"/tmp/{unique('seed')}"
    code, output = run_in_app_git(
        f"set -e; git clone -q /srv/git/{name} {work}; cd {work}; echo seeded > README.md; git add README.md;"
        " git -c user.name=e2e -c user.email=e2e@example.test commit -q -m seed; git push -q origin HEAD:main;"
        f" rm -rf {work}"
    )
    assert code == 0, output
    return url


def _create_by_screen(page: Any, name: str, url: str) -> None:
    page.goto(f"{BASE}/environments/new")
    page.get_by_test_id("create-name").fill(name)
    page.get_by_test_id("create-set-s1").wait_for()  # セットはどれにもチェックを入れない
    page.get_by_test_id("create-repository").fill(url)
    page.get_by_test_id("create-submit").click()


def test_environment_creation_with_repository(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """リポジトリの URL を指定して環境を作ると、作業フォルダに clone され、claudecodeui のプロジェクトとして登録されること。"""
    owner, api, _address = owner_with_address(make_user, "clone")
    repository = _create_repository_with_file()
    appx, appy, appz = unique("appx"), unique("appy"), unique("appz")
    page = login(owner)

    # 1. 環境の作成画面で、セットを選ばず、R の URL を入れて作成する
    started = time.monotonic()
    _create_by_screen(page, appx, repository)
    page.wait_for_url(f"{BASE}/environments")

    # 2. 一覧で状態を見る → 3 分以内に稼働中になる
    wait_until(lambda: "稼働中" in _row(page, appx).get_by_test_id("env-state").inner_text(), 180, 2,
               what="環境の稼働中")
    assert time.monotonic() - started < 180
    x = next(e for e in api.get("/api/environments").json() if e["name"] == appx)
    assert api.get(f"/api/environments/{x['id']}").json()["warnings"] == []

    # 3. 環境の画面に入り、プロジェクトの一覧に appx が出て、作業フォルダで会話を始められる
    folder = f"/workspace/{appx}"
    screen = _open_screen(page, appx)
    wait_until(lambda: appx in body_text(screen), 60, 2, what="画面のプロジェクトの一覧の appx")
    project = _project(screen, folder)
    assert project["name"] == appx
    conversation = screen.evaluate(CONVERSATION_SCRIPT, folder)
    assert conversation["status"] == 200, conversation
    assert conversation["body"].get("sessionId"), conversation
    screen.close()

    # 4. 環境の中で、作業フォルダのファイル、ブランチ、origin を確かめる。トークンはリポジトリの設定に無い
    assert app_dir(x["id"]) == folder
    assert run_in_environment(x["id"], "cat README.md")[1].strip() == "seeded"
    assert run_in_environment(x["id"], "git branch --show-current")[1].strip() == "main"
    assert run_in_environment(x["id"], "git remote get-url origin")[1].strip() == repository
    code, config = run_in_environment(x["id"], "git config --list --show-origin")
    assert code == 0 and "extraheader" not in config.lower() and "e2e-app-git-token" not in config

    # 5. 環境の中で applab env create appy --repository R を実行する
    code, out, err = applab(x["id"], "env", "create", appy, "--repository", repository)
    assert (code, out.strip()) == (0, ACCEPTED), out + err

    # 6. applab env list で appy が稼働中になる
    def appy_running() -> bool:
        code, out, _err = applab(x["id"], "env", "list")
        return code == 0 and any(line.split("\t")[:3] == [appy, "-", "稼働中"] for line in out.splitlines())

    wait_until(appy_running, 180, 3, what="appy の稼働中")
    y = next(e for e in api.get("/api/environments").json() if e["name"] == appy)
    assert run_in_environment(y["id"], "cat README.md")[1].strip() == "seeded"

    # 7. URL を空にして appz を作る → 作業フォルダは空で、appz のプロジェクトが出ている
    _create_by_screen(page, appz, "")
    page.wait_for_url(f"{BASE}/environments")
    z = next(e for e in api.get("/api/environments").json() if e["name"] == appz)
    wait_state(api, z["id"], "running")
    code, listing = run_in_environment(z["id"], f"ls -A /workspace/{appz}")
    assert code == 0 and listing.strip() == "", listing
    screen = _open_screen(page, appz)
    assert _project(screen, f"/workspace/{appz}")["name"] == appz
    screen.close()
    # 基盤の動作ログにアクセストークンが出ていない
    logs = stack_container("applab").logs().decode("utf-8", errors="replace")
    assert "e2e-app-git-token" not in logs and "Authorization: Basic" not in logs


def test_repository_url_errors(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """リポジトリの URL の誤りを断り、clone に失敗したら環境をエラーにして理由を出すこと。"""
    owner, api, _address = owner_with_address(make_user, "urlerr")
    base = create_environment(api, unique("base"))
    page = login(owner)
    long_url = "https://example.com/" + "a" * 481
    cases = [
        ("-x", BAD_FORM),
        ("https://exa mple.com/r.git", BAD_FORM),
        ("https://user:token@example.com/r.git", HAS_CREDENTIALS),
        (long_url, TOO_LONG),
    ]
    # 1. 作成画面で、誤った URL ごとに入力欄の下に理由が出て、環境は作られない
    for url, message in cases:
        _create_by_screen(page, unique("bad"), url)
        field_error = page.locator(".form-field:has(#create-repository) [data-testid=create-error]")
        wait_until(lambda message=message: field_error.count() == 1 and field_error.inner_text().strip() == message,
                   15, what=f"URL の誤り {message}")
    assert [e["name"] for e in api.get("/api/environments").json()] == [base["name"]]

    # 2. 同じ URL で applab env create を実行する → 同じ文言で終了コード 1
    for url, message in cases:
        code, _out, err = applab(base["id"], "env", "create", unique("bad"), "--repository", url)
        assert (code, err.strip()) == (1, message), err
    assert [e["name"] for e in api.get("/api/environments").json()] == [base["name"]]

    # 3. E2E の Git サーバーに無いリポジトリの URL で作る → エラーになり、理由が 3 か所で同じ
    missing_name = unique("missing")
    _create_by_screen(page, missing_name, app_git_url(unique("none")))
    page.wait_for_url(f"{BASE}/environments")
    missing = next(e for e in api.get("/api/environments").json() if e["name"] == missing_name)
    wait_state(api, missing["id"], "error")
    wait_until(lambda: CLONE_NOT_FOUND in _row(page, missing_name).get_by_test_id("env-error").inner_text(), 30,
               what="一覧のエラーの理由")
    page.goto(f"{BASE}/environments/{missing['id']}")
    wait_until(lambda: page.get_by_test_id("detail-error-message").inner_text().strip() == CLONE_NOT_FOUND, 30,
               what="詳細画面のエラーの理由")
    code, out, _err = applab(base["id"], "env", "show", "--env", missing_name)
    assert code == 0 and f"エラー\t{CLONE_NOT_FOUND}" in out.splitlines(), out

    # 4. テスト用のアクセストークンでは読めないリポジトリ P で作る → 認証の失敗
    private_url = create_app_repository(unique("private-p"))
    private_name = unique("private")
    _create_by_screen(page, private_name, private_url)
    page.wait_for_url(f"{BASE}/environments")
    private = next(e for e in api.get("/api/environments").json() if e["name"] == private_name)
    wait_state(api, private["id"], "error")
    wait_until(lambda: CLONE_AUTH_FAILED in _row(page, private_name).get_by_test_id("env-error").inner_text(), 30,
               what="一覧の認証の失敗の理由")
    page.goto(f"{BASE}/environments/{private['id']}")
    wait_until(lambda: page.get_by_test_id("detail-error-message").inner_text().strip() == CLONE_AUTH_FAILED, 30,
               what="詳細画面の認証の失敗の理由")
    code, out, _err = applab(base["id"], "env", "show", "--env", private_name)
    assert code == 0 and f"エラー\t{CLONE_AUTH_FAILED}" in out.splitlines(), out

    # 5. エラーの環境を一覧画面から削除できる
    for name in (missing_name, private_name):
        page.goto(f"{BASE}/environments")
        _row(page, name).get_by_test_id("env-delete").click()
        page.get_by_test_id("delete-name-input").fill(name)
        page.get_by_test_id("delete-confirm").click()
        wait_until(lambda name=name: all(e["name"] != name for e in api.get("/api/environments").json()), 90,
                   what=f"{name} の削除")


def test_app_folder_permissions(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """/workspace の直下には書き込めず、作業フォルダと worktree のフォルダには書き込め、worktree の未保管の変更も
    削除の前に知らせること。"""
    owner, api, _address = owner_with_address(make_user, "perm")
    repository = _create_repository_with_file()
    name = unique("appx")
    environment = create_environment(api, name, repository_url=repository)
    env_id = environment["id"]
    folder, worktrees = f"/workspace/{name}", f"/workspace/{name}-worktrees"

    # 1. /workspace にファイルとフォルダを作ろうとする → 書き込みの権限が無い
    code, output = run_in_environment(env_id, "touch /workspace/x")
    assert code != 0 and "Permission denied" in output, output
    code, output = run_in_environment(env_id, "mkdir /workspace/y")
    assert code != 0 and "Permission denied" in output, output

    # 2. 作業フォルダと worktree のフォルダには作れる（確かめたら片付ける）
    for path in (f"{folder}/probe.txt", f"{worktrees}/probe.txt"):
        code, output = run_in_environment(env_id, f"touch {shlex.quote(path)} && rm {shlex.quote(path)}")
        assert code == 0, output

    # 3. claudecodeui の worktree の機能で feature-a の worktree を作る
    page = login(owner)
    screen = _open_screen(page, name)
    project = _project(screen, folder)
    result = screen.evaluate(WORKTREE_SCRIPT, [project["id"], "feature-a"])
    assert result["status"] == 200, result
    screen.close()
    code, output = run_in_environment(env_id, f"git -C {worktrees}/feature-a branch --show-current")
    assert (code, output.strip()) == (0, "feature-a"), output
    assert api.get(f"/api/environments/{env_id}/unsaved-changes").json()["status"] == "clean"

    # 4. SMB 共有には作業フォルダの中身だけが見え、worktree のフォルダは見えない
    share = f"{owner['username']}-{name}"
    smb_session(owner["username"], PASSWORD)
    try:
        names = smbclient.listdir(smb_path(share))
    finally:
        smbclient.reset_connection_cache()
    assert "README.md" in names and f"{name}-worktrees" not in names and "feature-a" not in names

    # 5. worktree の中のファイルを変えてコミットせずに、削除を押す → 未保管の知らせ
    code, output = run_in_environment(env_id, f"echo changed >> {worktrees}/feature-a/README.md")
    assert code == 0, output
    page.goto(f"{BASE}/environments")
    _row(page, name).get_by_test_id("env-delete").click()
    page.get_by_test_id("delete-unsaved-notice").wait_for()
    assert UNSAVED in page.get_by_test_id("delete-unsaved-notice").inner_text()

    # 6. 名前を入力せずに閉じ、停止して再開する → worktree とファイルが残っている
    page.get_by_test_id("delete-cancel").click()
    page.reload()
    _row(page, name).get_by_test_id("env-stop").click()
    wait_state(api, env_id, "stopped", 90)
    page.reload()
    _row(page, name).get_by_test_id("env-resume").click()
    wait_state(api, env_id, "running")
    code, output = run_in_environment(env_id, f"tail -1 {worktrees}/feature-a/README.md")
    assert (code, output.strip()) == (0, "changed"), output
    assert run_in_environment(env_id, f"git -C {worktrees}/feature-a status --porcelain")[1].strip() == "M README.md"


def test_common_skills_guide_app_folder(make_user: Callable[..., dict[str, str]]) -> None:
    """共通のスキルに、作業フォルダの使い方と、push してから本番に出すことの案内があること。"""
    owner = make_user("skillsa")
    api = Api(owner["username"], PASSWORD)
    environment = create_environment(api, unique("env"))
    env_id = environment["id"]

    code, git_skill = run_in_environment(env_id, "cat /home/node/.claude/skills/git-merge-request/SKILL.md")
    assert code == 0, git_skill
    headings = [line[3:].strip() for line in git_skill.splitlines() if line.startswith("## ")]
    assert "作業フォルダの使い方" in headings
    usage = git_skill.split("## 作業フォルダの使い方", 1)[1].split("\n## ", 1)[0]
    for text in (
        "作業フォルダ（/workspace/<環境の名前>）の中だけ",
        "claudecodeui の画面からの clone と新しいプロジェクトの作成は、/workspace に書き込めないので使えない",
        "applab env create <名前> --repository <URL>",
        "git clone <URL> .",
        "claudecodeui の worktree は使える",
        "/workspace/<環境の名前>-worktrees",
    ):
        assert text in usage, text

    code, production_skill = run_in_environment(env_id, "cat /home/node/.claude/skills/production-operations/SKILL.md")
    assert code == 0, production_skill
    heading = "本番環境を作る前とリリースの前に、リモートの既定のブランチへ push する"
    assert heading in [line[3:].strip() for line in production_skill.splitlines() if line.startswith("## ")]
    push = production_skill.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
    for text in (
        "git remote add origin <URL>",
        "既定のブランチに push する",
        "マージリクエストを出し、人がマージしてからリリースする",
    ):
        assert text in push, text
