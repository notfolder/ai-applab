"""監視とメールの E2E。本番が止まると持ち主にメールが届き、戻ると知らせ、操作の間と停止中は知らせず、
送れないときは送り直して画面に出すこと。手順の待ち時間は、要件の時間に「設定の監視の間隔 ÷ 60 秒」を掛けた時間
（mock モードは 10 分の 1、real モードは要件の時間のまま）。本番環境の操作（再起動など）のあとの手順では、
操作が終わる（状態が「動作中」か「起動しなかった」。600 秒まで）のを待ってから、この時間を数える。"""

import time
from typing import Callable

from conftest import (
    STACK,
    applab,
    clear_mail,
    client,
    create_environment,
    mail_text,
    mails_to,
    monitor_wait_seconds,
    owner_with_address,
    production_of,
    released_production,
    run_in_environment,
    unique,
    wait_for_mail,
    wait_production,
    wait_production_operation,
    wait_until,
)

DOWN = "止まりました"
RECOVERED = "戻りました"


def stop_web(environment_id: int) -> None:
    """本番の Web の待ち受けのプロセス（nc）を、環境の中の docker --context prod exec で止める。"""
    code, output = run_in_environment(environment_id, "docker --context prod exec app-web-1 pkill -x nc 2>&1 || true")
    assert "この操作は" not in output, output
    wait_until(
        lambda: "app-web-1" not in run_in_environment(environment_id, "docker --context prod ps 2>&1")[1],
        60,
        2,
        what="Web の停止",
    )


def test_monitoring_and_email(make_user: Callable[..., dict[str, str]]) -> None:
    """本番が止まると知らせ、戻ると知らせ、操作の間と停止中は知らせず、送れないときは画面に出すこと。"""
    _owner, api, address = owner_with_address(make_user, "monitor")
    x = create_environment(api, unique("x"))
    released_production(api, x["id"], wait_minutes=1)
    wait_until(lambda: production_of(api, x["id"])["monitoring_state"] == "up", 120, 5, what="監視が動いている")
    clear_mail()
    # 1〜2. Web を止めて 4 分待つと、止まりましたが 1 通届き、監視は止まっている
    stop_web(x["id"])
    time.sleep(monitor_wait_seconds(4))
    assert len(mails_to(address, DOWN)) == 1
    mail = mails_to(address, DOWN)[0]
    assert "知らせ: 止まりました" in mail_text(mail)
    assert "監視\t止まっている" in applab(x["id"], "prod", "show")[1]
    # 3〜4. 再起動すると戻りましたが 1 通届く
    assert applab(x["id"], "prod", "restart")[0] == 0
    wait_production_operation(api, x["id"])
    time.sleep(monitor_wait_seconds(2))
    assert len(mails_to(address, RECOVERED)) == 1
    # 5. 操作の間は知らせない
    before = len(mails_to(address))
    assert applab(x["id"], "prod", "restart")[0] == 0
    wait_production(api, x["id"], "running", 600)
    # 6. 停止中は知らせない
    assert applab(x["id"], "prod", "stop")[0] == 0
    wait_production(api, x["id"], "stopped", 600)
    time.sleep(monitor_wait_seconds(4))
    assert len(mails_to(address)) == before
    # 7. 再開し、テスト用のメールサーバーを止めて Web を止めると、送れなかった知らせが出る
    assert applab(x["id"], "prod", "resume")[0] == 0
    wait_production(api, x["id"], "running", 600)
    wait_until(lambda: "app-web-1" in run_in_environment(x["id"], "docker --context prod ps 2>&1")[1], 120, 3,
               what="再開のあとの Web")
    mailpit = client.containers.get(f"{STACK}-mailpit")
    mailpit.stop(timeout=5)
    try:
        stop_web(x["id"])
        time.sleep(monitor_wait_seconds(8))
        assert "警告\t通知のメールを送れませんでした" in applab(x["id"], "prod", "show")[1]
    finally:
        mailpit.start()
    wait_until(lambda: _mailpit_ready(), 60, 2, what="テスト用のメールサーバーの起動")
    # 8. メールサーバーを動かして Web を再起動すると、戻りましたが届き、知らせが消える
    assert applab(x["id"], "prod", "restart")[0] == 0
    wait_production_operation(api, x["id"])
    time.sleep(monitor_wait_seconds(2))
    wait_for_mail(address, RECOVERED, 120)
    wait_until(lambda: "通知のメールを送れませんでした" not in production_of(api, x["id"])["warnings"], 60, 5,
               what="送れなかった知らせが消える")


def _mailpit_ready() -> bool:
    import httpx

    from conftest import MAILPIT

    try:
        return httpx.get(f"{MAILPIT}/api/v1/messages", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
