"""本番の調査の中継の E2E。環境の中の docker --context prod で本番の Docker を調べ、許さない操作は断られ、記録が残ること。"""

from typing import Any, Callable

from conftest import (
    BASE,
    PASSWORD,
    Api,
    applab,
    body_text,
    create_environment,
    create_production,
    production_container,
    production_of,
    register_address,
    run_in_environment,
    unique,
    owner_with_address,
    released_production,
    wait_until,
)

REFUSED = "この操作は本番の調査の中継では使えません。applab で頼んでください"


def prod_docker(environment_id: int, arguments: str) -> tuple[int, str]:
    """環境の中で、環境の利用者として docker --context prod を実行する。"""
    return run_in_environment(environment_id, f"docker --context prod {arguments} 2>&1")


def test_production_relay(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の中から中継を通して本番の Docker を調べられ、許さない操作は断られ、記録が残り、ほかの本番環境に届かないこと。"""
    owner, api, _address = owner_with_address(make_user, "relay")
    x = create_environment(api, unique("x"))
    detail, _commit = released_production(api, x["id"])
    other = make_user("relayb")
    other_api = Api(other["username"], PASSWORD)
    register_address(other_api, f"{other['username']}@example.com")
    y = create_environment(other_api, unique("y"))
    other_production = create_production(other_api, y["id"])

    # 1. 読み取り
    code, output = prod_docker(x["id"], "ps")
    assert code == 0 and "app-web-1" in output and "app-db-1" in output, output
    code, output = prod_docker(x["id"], "logs app-db-1")
    assert code == 0, output
    code, output = prod_docker(x["id"], "stats --no-stream app-web-1")
    assert code == 0 and "app-web-1" in output, output
    code, output = prod_docker(x["id"], "inspect app-web-1")
    assert code == 0, output
    assert "DB_PASSWORD=db-secret-pass-9876" in output  # 本番の秘密も伏せずに返す
    # 2. コマンドの実行（DB の接続数を調べる。本番のコンテナの中にファイルも作れる）
    sql = "select count(*) from pg_stat_activity"
    code, output = prod_docker(x["id"], f'exec app-db-1 psql -U postgres -At -c "{sql}"')
    assert code == 0 and output.strip().splitlines()[-1].isdigit(), output
    code, output = prod_docker(x["id"], "exec app-web-1 touch /tmp/written-by-relay")
    assert code == 0, output
    assert prod_docker(x["id"], "exec app-web-1 ls /tmp/written-by-relay")[0] == 0
    # 3. ファイルの取り出し
    code, output = prod_docker(x["id"], "cp app-db-1:/var/lib/postgresql/data/postgresql.conf /tmp/pg.conf")
    assert code == 0, output
    assert run_in_environment(x["id"], "test -s /tmp/pg.conf")[0] == 0
    # 4. 許さない操作
    for arguments in ("stop app-web-1", "rm -f app-web-1", "run --rm busybox true", "cp /tmp/pg.conf app-db-1:/tmp/pg.conf"):
        code, output = prod_docker(x["id"], arguments)
        assert code != 0 and REFUSED in output, (arguments, output)
    assert "app-web-1" in prod_docker(x["id"], "ps")[1]
    # 5. 中継の記録
    code, out, _err = applab(x["id"], "prod", "audit")
    assert code == 0
    rows = [line.split("\t") for line in out.splitlines()]
    allowed = {row[1] for row in rows if len(row) < 4}
    refused = {row[1] for row in rows if len(row) >= 4 and row[3] == "断った"}
    assert {"ps", "logs", "stats", "inspect", "exec", "cp"} <= allowed, rows
    assert {"stop", "rm", "create", "cp"} <= refused, rows
    assert any(row[1] == "exec" and sql in row[2] for row in rows), rows
    times = [row[0] for row in rows]
    assert times == sorted(times, reverse=True)
    page = login(owner)
    page.goto(f"{BASE}/environments/{x['id']}/production")
    wait_until(lambda: "断った" in " ".join(page.get_by_test_id("relay-row").all_inner_texts()), 30, what="中継の記録の画面")
    assert sql in body_text(page)
    # 6. ほかの本番環境の入れ子の Docker と公開アプリには直接届かない
    container = production_container(other_production["id"])
    container.reload()
    address = next(iter(container.attrs["NetworkSettings"]["Networks"].values()))["IPAddress"]
    for port in (2375, 2376, 8000):
        code, output = run_in_environment(x["id"], f"timeout 5 bash -c '</dev/tcp/{address}/{port}' && echo connected")
        assert "connected" not in output, (port, output)
    # 7. 持ち主でない利用者は本番環境の詳細画面を開けない
    other_page = login(other)
    other_page.goto(f"{BASE}/environments/{x['id']}/production")
    wait_until(lambda: "この環境を操作する権限がありません" in body_text(other_page), 15, what="権限の無い画面")
    assert production_of(api, x["id"])["state"] == "running"
    assert detail
