"""画面からの NAS のマウントの E2E（real モードだけ。NAS は模擬しない）。"""

from typing import Any, Callable

import pytest
from conftest import (
    BASE,
    PASSWORD,
    Api,
    create_environment,
    run_in_environment,
    run_on_nas,
    unique,
    wait_state,
    wait_until,
)


@pytest.mark.real_only
def test_nas_mount_from_screen(make_user: Callable[..., dict[str, str]], login: Callable[..., Any]) -> None:
    """環境の詳細画面から NAS のマウントを頼めること。"""
    owner = make_user("nasui")
    api = Api(owner["username"], PASSWORD)
    x = create_environment(api, unique("x"))
    folder = unique("e2e-ui-nas")
    code, output = run_on_nas(f"mkdir -p {folder} && echo ui-nas-ok > {folder}/hello.txt")
    assert code == 0, output
    try:
        page = login(owner)
        page.goto(f"{BASE}/environments/{x['id']}")
        # 1. 確認のあと頼む
        page.get_by_test_id("nas-path-input").fill(folder)
        page.get_by_test_id("nas-target-input").fill("data")
        page.get_by_test_id("nas-add").click()
        assert "環境を作り直します。会話が中断します" in page.get_by_test_id("nas-dialog").inner_text()
        page.get_by_test_id("nas-confirm").click()
        wait_until(lambda: api.get(f"/api/environments/{x['id']}").json()["nas_mounts"], 60, what="マウントの記録")
        wait_state(api, x["id"], "running")
        # 2. 中身が見える
        code, output = run_in_environment(x["id"], "cat /mnt/nas/data/hello.txt")
        assert (code, output.strip()) == (0, "ui-nas-ok"), output
        # 3. アプリ用フォルダの外は入力欄の下に理由が出る
        page.reload()
        page.get_by_test_id("nas-path-input").fill("../outside")
        page.get_by_test_id("nas-target-input").fill("outside")
        page.get_by_test_id("nas-add").click()
        page.get_by_test_id("nas-confirm").click()
        wait_until(lambda: "アプリ用フォルダの外は指定できません" in page.get_by_test_id("nas-error").inner_text(), 15,
                   what="範囲外の理由")
        # 4. 外す
        page.get_by_test_id("nas-remove").click()
        page.get_by_test_id("nas-confirm").click()
        wait_until(lambda: not api.get(f"/api/environments/{x['id']}").json()["nas_mounts"], 60, what="マウントの解除")
        wait_state(api, x["id"], "running")
    finally:
        run_on_nas(f"rm -rf {folder}")
