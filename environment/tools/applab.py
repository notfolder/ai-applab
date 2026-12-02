"""環境の中から、持ち主が基盤の画面でできる操作を、持ち主の立場で基盤に頼むコマンド ``applab``。

``applab <まとまり> <操作> [引数] [オプション]`` の形で使う。標準ライブラリだけで書く。基盤の内部の URL と
環境の合言葉は、環境変数 ``APPLAB_INTERNAL_URL`` と ``APPLAB_ENV_TOKEN`` から読む。秘密は引数で受け取らず、
Git リポジトリの最上位の ``.env`` から読む（``applab_secrets``）。
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional, Sequence, TextIO

import applab_secrets

USAGE = """使い方:
  applab app list [--env <環境>] [--prod]
  applab app add <名前> <ポート番号> [--env <環境>] [--prod]
  applab app remove <名前> [--env <環境>] [--prod]
  applab viewer list <公開アプリ> [--env <環境>] [--prod]
  applab viewer add <公開アプリ> <ユーザー名> [--env <環境>] [--prod]
  applab viewer remove <公開アプリ> <ユーザー名> [--env <環境>] [--prod]
  applab viewer scope <公開アプリ> all|selected [--env <環境>] [--prod]
  applab share show [--env <環境>]
  applab share set <ユーザー名> read|readwrite [--env <環境>]
  applab share remove <ユーザー名> [--env <環境>]
  applab env list
  applab env show [--env <環境>]
  applab env create <名前> [--set <セット>]... [--repository <URL>]
  applab env stop [--env <環境>]
  applab env resume --env <環境>
  applab env delete [--env <環境>] [--yes]
  applab nas list [--env <環境>] [--prod]
  applab nas add <NAS 側のフォルダ> <マウント先> [--read-only] [--env <環境>] [--prod]
  applab nas remove <マウント先> [--env <環境>] [--prod]
  applab prod create [--env <環境>]
  applab prod show [--env <環境>]
  applab prod release [--commit <コミット>] [--env <環境>]
  applab prod rollback [--yes] [--env <環境>]
  applab prod restart [<サービスの名前>] [--env <環境>]
  applab prod stop [--env <環境>]
  applab prod resume [--env <環境>]
  applab prod delete [--yes] [--env <環境>]
  applab prod env list [--env <環境>]
  applab prod env set <項目の名前> <値> [--env <環境>]
  applab prod env secret <項目の名前> [--env <環境>]
  applab prod env unset <項目の名前> [--env <環境>]
  applab prod limit [--memory <GB>] [--cpus <個数>] [--env <環境>]
  applab prod wait <分> [--env <環境>]
  applab prod audit [--env <環境>]
  applab set list
  applab settings show
  applab settings ai --mode endpoint --url <URL> [--model <モデル名>]
  applab settings ai --mode subscription
  applab settings git --kind gitlab --host <ホスト名> --name <名前> --email <メールアドレス> [--clear-token]
  applab settings git --kind github --name <名前> --email <メールアドレス> [--clear-token]
  applab settings git --kind none
  applab password
  applab user list
  applab user add <ユーザー名> <表示名> [--admin]
  applab user disable <ユーザー名> [--yes]
  applab user enable <ユーザー名>
  applab user reset-password <ユーザー名>
  applab user transfer <今の持ち主のユーザー名> <環境の名前> <新しい持ち主のユーザー名>
秘密（キー、アクセストークン、パスワード、本番の秘密 APPLAB_PROD_<項目の名前>）は、作業フォルダの直下の .env
（Git リポジトリの本体の作業ツリーの最上位。worktree の中で実行しても、作業フォルダの直下の .env を読む）に書く。"""

TOKEN_HEADER = "X-Applab-Env-Token"
TIMEOUT_SECONDS = 30
UNREACHABLE = "基盤に接続できません"
ACCEPTED = "依頼を受け付けました"
STOP_NOTICE = "環境を停止します。会話が中断します"
DELETE_NOTICE = "環境を削除します。会話が中断します"
RECREATE_NOTICE = "環境を作り直します。会話が中断します"
PROD_RECREATE_NOTICE = "本番環境を作り直します。本番のアプリが止まります"
UNCOMMITTED_NOTICE = "コミットしていない変更は含めていません"
NO_PREVIOUS = "戻せる前の版がありません"
ROLLBACK_CONFIRM = "前の版（{commit}）に戻します。データは戻りません。戻すときは --yes を付けて実行し直してください"
PROD_DELETE_CONFIRM = "本番のデータも消えます。戻せません。削除するときは --yes を付けて実行し直してください"
DISABLE_PRODUCTION_NOTICE = "この利用者の本番環境が止まります。部門の人が使っているなら、先に持ち主を変えてください"
WAIT_CHANGED = "起動を待つ時間を変えました"
NO_PRODUCTION = "本番環境なし"
DELETE_CONFIRM = "削除すると戻せません。削除するときは --yes を付けて実行し直してください"
UNSAVED_NOTICES = {
    "unsaved": "Git に保管していない変更があります。削除すると戻せません",
    "unknown": "Git に保管していない変更があるかを確認できません",
}
DISABLE_CONFIRM = "無効化すると、その利用者はログインできず、環境が停止します。無効化するときは --yes を付けて実行し直してください"
SETTINGS_CHANGED = "接続設定を変えました。環境を停止して再開すると反映されます"
NO_APP = "その公開アプリはありません"
NOT_REGISTERED = "未登録"

VALUE_OPTIONS = (
    "--env",
    "--set",
    "--repository",
    "--mode",
    "--url",
    "--model",
    "--kind",
    "--host",
    "--name",
    "--email",
    "--commit",
    "--memory",
    "--cpus",
)
FLAG_OPTIONS = ("--yes", "--read-only", "--admin", "--prod", "--clear-token")
# 何回でも付けられるオプション（値を付けた順の一覧にする）
REPEATABLE_OPTIONS = ("--set",)

VISIBILITY_LABELS = {"all": "登録者全員", "specified": "指定した人だけ"}
PERMISSION_LABELS = {"read": "読み取りだけ", "write": "読み書き"}
STATE_LABELS = {"creating": "作成中", "running": "稼働中", "stopped": "停止中", "error": "エラー"}
PRODUCTION_STATE_LABELS = {
    "creating": "作成中",
    "running": "稼働中",
    "releasing": "リリース中",
    "rolling_back": "前の版に戻し中",
    "changing": "変更中",
    "stopped": "停止中",
    "startup_failed": "起動しませんでした",
    "error": "エラー",
}
MONITORING_LABELS = {"up": "動いている", "down": "止まっている", "unmonitored": "監視していない"}
ROLE_LABELS = {"admin": "管理者", "user": "利用者"}
AI_MODE_LABELS = {"endpoint": "接続先を指定", "subscription": "月額契約にログイン"}
GIT_KIND_LABELS = {"gitlab": "GitLab", "github": "GitHub"}


def call_platform(method: str, path: str, payload: Optional[dict] = None, query: Optional[dict] = None) -> Any:
    """基盤の環境の中のコマンド専用の API を呼ぶ。

    Args:
        method: HTTP のメソッド。
        path: ``/internal`` から始まるパス。
        payload: JSON で送る内容。
        query: URL に付ける項目。

    Returns:
        応答の JSON。

    Raises:
        RuntimeError: API がエラーを返した（その文言を持つ）か、基盤に届かなかったとき。
    """
    base = os.environ.get("APPLAB_INTERNAL_URL", "").rstrip("/")
    url = base + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    try:
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header(TOKEN_HEADER, os.environ.get("APPLAB_ENV_TOKEN", ""))
        if data is not None:
            request.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as error:
        try:
            message = json.loads(error.read().decode("utf-8")).get("message")
        except (ValueError, AttributeError):
            message = None
        raise RuntimeError(message or UNREACHABLE) from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise RuntimeError(UNREACHABLE) from error


class _UsageError(Exception):
    pass


def _parse(args: Sequence[str]) -> tuple[list[str], dict[str, Any]]:
    """引数を、位置の引数とオプションに分ける。知らないオプションや値の無いオプションは使い方の誤りにする。

    何回でも付けられるオプション（``--set``）は、値を付けた順の一覧にする。
    """
    positional: list[str] = []
    options: dict[str, Any] = {}
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in FLAG_OPTIONS:
            options[arg] = True
        elif arg in VALUE_OPTIONS:
            if index + 1 >= len(args) or args[index + 1] in VALUE_OPTIONS + FLAG_OPTIONS:
                raise _UsageError()
            if arg in REPEATABLE_OPTIONS:
                options.setdefault(arg, []).append(args[index + 1])
            else:
                options[arg] = args[index + 1]
            index += 1
        elif arg.startswith("--"):
            raise _UsageError()
        else:
            positional.append(arg)
        index += 1
    return positional, options


def _expect(positional: Sequence[str], options: dict[str, Any], count: int, allowed: Sequence[str] = ()) -> None:
    if len(positional) != count or any(name not in allowed for name in options):
        raise _UsageError()


def _env_query(options: dict[str, Any]) -> Optional[dict[str, str]]:
    query: dict[str, str] = {}
    if options.get("--env"):
        query["env"] = options["--env"]
    if options.get("--prod"):
        query["prod"] = "1"
    return query or None


def _set_names_label(set_names: Any) -> str:
    """基盤が返したセットの名前の一覧を「, 」で並べる。一覧が空なら ``-``。"""
    names = [str(name) for name in set_names or []]
    return ", ".join(names) if names else "-"


def _production_label(summary: Any) -> str:
    """本番環境の要約から、本番環境の状態の表示を作る。無ければ「本番環境なし」。"""
    if not summary:
        return NO_PRODUCTION
    return PRODUCTION_STATE_LABELS.get(summary.get("state"), str(summary.get("state", "")))


def _is_caller(options: dict[str, Any]) -> bool:
    """対象がコマンドを実行した環境かを答える。``--env`` が無いか、自分の環境の名前と同じなら True。"""
    name = options.get("--env")
    if not name:
        return True
    own = call_platform("GET", "/internal/self") or {}
    return bool(own.get("environment") == name)


def _value(value: Any) -> str:
    return str(value) if value not in (None, "") else NOT_REGISTERED


def _find_app(options: dict[str, Any], name: str) -> dict:
    for app in call_platform("GET", "/internal/apps", query=_env_query(options)) or []:
        if app.get("name") == name:
            return dict(app)
    raise RuntimeError(NO_APP)


def _secrets(names: Sequence[str]) -> dict[str, str]:
    return applab_secrets.read_dotenv_secrets(names)


# ---- まとまりごとの操作 ----


def _app(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    query = _env_query(options)
    if action == "list":
        _expect(positional, options, 0, ("--env", "--prod"))
        apps = call_platform("GET", "/internal/apps", query=query) or []
        if not apps:
            print("公開アプリはありません", file=out)
        for app in apps:
            row = [app.get("name", ""), app.get("internal_port", ""), app.get("url", "")]
            row.append(VISIBILITY_LABELS.get(app.get("visibility"), app.get("visibility", "")))
            print("\t".join(str(item) for item in row), file=out)
        return 0
    if action == "add":
        _expect(positional, options, 2, ("--env", "--prod"))
        port: Any = positional[1]
        try:
            port = int(port)
        except ValueError:
            pass
        app = call_platform("POST", "/internal/apps", {"name": positional[0], "port": port}, query) or {}
        print(f"公開アプリを登録しました\t{app.get('url', '')}", file=out)
        return 0
    if action == "remove":
        _expect(positional, options, 1, ("--env", "--prod"))
        call_platform("DELETE", "/internal/apps/" + urllib.parse.quote(positional[0], safe=""), query=query)
        print("公開アプリを取り下げました", file=out)
        return 0
    raise _UsageError()


def _viewer(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    query = _env_query(options)
    if action == "list":
        _expect(positional, options, 1, ("--env", "--prod"))
        app = _find_app(options, positional[0])
        print(VISIBILITY_LABELS.get(app.get("visibility"), str(app.get("visibility", ""))), file=out)
        for viewer in app.get("viewers") or []:
            print(viewer.get("username", ""), file=out)
        return 0
    if action not in ("add", "remove", "scope"):
        raise _UsageError()
    _expect(positional, options, 2, ("--env", "--prod"))
    app_path = "/internal/apps/" + urllib.parse.quote(positional[0], safe="")
    if action == "add":
        call_platform("POST", app_path + "/viewers", {"username": positional[1]}, query)
        print("開ける人に足しました", file=out)
        return 0
    if action == "remove":
        call_platform("DELETE", app_path + "/viewers/" + urllib.parse.quote(positional[1], safe=""), query=query)
        print("開ける人から外しました", file=out)
        return 0
    scopes = {"all": "all", "selected": "specified"}
    if positional[1] not in scopes:
        raise _UsageError()
    call_platform("PUT", app_path + "/visibility", {"visibility": scopes[positional[1]]}, query)
    print("開ける人の範囲を変えました", file=out)
    return 0


def _share(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    query = _env_query(options)
    if action == "show":
        _expect(positional, options, 0, ("--env",))
        share = call_platform("GET", "/internal/share", query=query) or {}
        print(share.get("path", ""), file=out)
        for row in share.get("permissions") or []:
            label = PERMISSION_LABELS.get(row.get("permission"), str(row.get("permission", "")))
            print(f"{row.get('username', '')}\t{label}", file=out)
        return 0
    if action == "set":
        _expect(positional, options, 2, ("--env",))
        permissions = {"read": "read", "readwrite": "write"}
        if positional[1] not in permissions:
            raise _UsageError()
        path = "/internal/share/" + urllib.parse.quote(positional[0], safe="")
        call_platform("PUT", path, {"permission": permissions[positional[1]]}, query)
        print("共有の権限を変えました", file=out)
        return 0
    if action == "remove":
        _expect(positional, options, 1, ("--env",))
        call_platform("DELETE", "/internal/share/" + urllib.parse.quote(positional[0], safe=""), query=query)
        print("共有の権限を外しました", file=out)
        return 0
    raise _UsageError()


def _env(action: str, positional: list[str], options: dict[str, Any], out: TextIO, err: TextIO) -> int:
    query = _env_query(options)
    if action == "list":
        _expect(positional, options, 0)
        for environment in call_platform("GET", "/internal/environments") or []:
            row = [
                environment.get("name", ""),
                _set_names_label(environment.get("set_names")),
                STATE_LABELS.get(environment.get("state"), str(environment.get("state", ""))),
                environment.get("app_count", 0),
            ]
            row.append(_production_label(environment.get("production")))
            if environment.get("has_set_update"):
                row.append("セットに新しい版があります")
            print("\t".join(str(item) for item in row), file=out)
        return 0
    if action == "show":
        _expect(positional, options, 0, ("--env",))
        detail = call_platform("GET", "/internal/environment", query=query) or {}
        lines = [("状態", STATE_LABELS.get(detail.get("state"), str(detail.get("state", ""))))]
        if detail.get("error_message"):
            lines.append(("エラー", detail.get("error_message")))
        lines.extend(
            [
                ("セット", _set_names_label(detail.get("set_names"))),
                ("環境の画面", detail.get("screen_url", "")),
            ]
        )
        for app in detail.get("apps") or []:
            lines.append(("公開アプリ", app.get("name", ""), app.get("url", "")))
        lines.append(("SMB 共有", (detail.get("share") or {}).get("path", "")))
        for mount in detail.get("nas_mounts") or []:
            mode = "読み取りだけ" if mount.get("read_only") else "読み書き"
            lines.append(("NAS のマウント", mount.get("nas_path", ""), mount.get("target_path", ""), mode))
        lines.append(("本番環境", _production_label(detail.get("production"))))
        for warning in detail.get("warnings") or []:
            lines.append(("警告", warning))
        for line in lines:
            print("\t".join(str(item) for item in line), file=out)
        return 0
    if action == "create":
        _expect(positional, options, 1, ("--set", "--repository"))
        payload = {"name": positional[0], "set_names": list(options.get("--set") or [])}
        if options.get("--repository") is not None:
            payload["repository_url"] = options.get("--repository")
        call_platform("POST", "/internal/environments", payload)
        print(ACCEPTED, file=out)
        return 0
    if action == "stop":
        _expect(positional, options, 0, ("--env",))
        if _is_caller(options):
            print(STOP_NOTICE, file=out, flush=True)
        call_platform("POST", "/internal/environment/stop", query=query)
        print(ACCEPTED, file=out)
        return 0
    if action == "resume":
        _expect(positional, options, 0, ("--env",))
        if not options.get("--env"):
            raise _UsageError()
        call_platform("POST", "/internal/environment/resume", query=query)
        print(ACCEPTED, file=out)
        return 0
    if action == "delete":
        _expect(positional, options, 0, ("--env", "--yes"))
        if not options.get("--yes"):
            status = (call_platform("GET", "/internal/environment/unsaved-changes", query=query) or {}).get("status")
            if status in UNSAVED_NOTICES:
                print(UNSAVED_NOTICES[status], file=err)
            print(DELETE_CONFIRM, file=err)
            return 1
        if _is_caller(options):
            print(DELETE_NOTICE, file=out, flush=True)
        call_platform("DELETE", "/internal/environment", query=query)
        print(ACCEPTED, file=out)
        return 0
    raise _UsageError()


def _nas(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    query = _env_query(options)
    if action == "list":
        _expect(positional, options, 0, ("--env", "--prod"))
        mounts = call_platform("GET", "/internal/nas-mounts", query=query) or []
        if not mounts:
            print("マウントはありません", file=out)
        for mount in mounts:
            mode = "読み取りだけ" if mount.get("read_only") else "読み書き"
            print("\t".join([str(mount.get("nas_path", "")), str(mount.get("target_path", "")), mode]), file=out)
        return 0
    if action == "add":
        _expect(positional, options, 2, ("--env", "--read-only", "--prod"))
        _recreate_notice(options, out)
        payload = {"nas_path": positional[0], "target_path": positional[1], "read_only": bool(options.get("--read-only"))}
        call_platform("POST", "/internal/nas-mounts", payload, query)
        print(ACCEPTED, file=out)
        return 0
    if action == "remove":
        _expect(positional, options, 1, ("--env", "--prod"))
        _recreate_notice(options, out)
        call_platform("DELETE", "/internal/nas-mounts", query={**(query or {}), "target_path": positional[0]})
        print(ACCEPTED, file=out)
        return 0
    raise _UsageError()


def _recreate_notice(options: dict[str, Any], out: TextIO) -> None:
    """NAS のマウントの変更の前の知らせ。本番環境なら本番のアプリが止まることを、呼んだ環境なら会話の中断を出す。"""
    if options.get("--prod"):
        print(PROD_RECREATE_NOTICE, file=out, flush=True)
    elif _is_caller(options):
        print(RECREATE_NOTICE, file=out, flush=True)


def _production_show(detail: dict[str, Any], out: TextIO) -> None:
    def version(value: Any) -> tuple[str, ...]:
        if not value:
            return ("無し",)
        return (str(value.get("commit", "")), str(value.get("released_at", "")))

    limits = detail.get("limits") or {}
    lines: list[tuple[Any, ...]] = [
        ("状態", PRODUCTION_STATE_LABELS.get(detail.get("state"), str(detail.get("state", "")))),
        ("監視", MONITORING_LABELS.get(detail.get("monitoring_state"), str(detail.get("monitoring_state", "")))),
        ("今の版", *version(detail.get("current"))),
        ("前の版", *version(detail.get("previous"))),
        ("最後の結果", detail.get("last_result") or "無し"),
    ]
    branch = detail.get("default_branch") or {}
    lines.append(("リモートの既定のブランチ", branch.get("name") or branch.get("message") or "分かりません"))
    for app in detail.get("apps") or []:
        lines.append(("公開アプリ", app.get("name", ""), app.get("url", "")))
    lines.append(
        (
            "上限",
            f"メモリ {limits.get('memory_gb')}GB（最大 {limits.get('memory_max')}GB）、"
            f"CPU {limits.get('cpus')} 個（最大 {limits.get('cpus_max')} 個）",
        )
    )
    lines.append(("起動を待つ時間", f"{detail.get('startup_wait_minutes')} 分"))
    for mount in detail.get("nas_mounts") or []:
        mode = "読み取りだけ" if mount.get("read_only") else "読み書き"
        lines.append(("NAS のマウント", mount.get("nas_path", ""), mount.get("target_path", ""), mode))
    for warning in detail.get("warnings") or []:
        lines.append(("警告", warning))
    for line in lines:
        print("\t".join(str(item) for item in line), file=out)


def _prod(action: str, positional: list[str], options: dict[str, Any], out: TextIO, err: TextIO) -> int:
    query = _env_query(options)
    simple = {"create": ("POST", ""), "stop": ("POST", "/stop"), "resume": ("POST", "/resume")}
    if action in simple:
        _expect(positional, options, 0, ("--env",))
        method, suffix = simple[action]
        call_platform(method, "/internal/production" + suffix, query=query)
        print(ACCEPTED, file=out)
        return 0
    if action == "show":
        _expect(positional, options, 0, ("--env",))
        _production_show(call_platform("GET", "/internal/production", query=query) or {}, out)
        return 0
    if action == "release":
        _expect(positional, options, 0, ("--env", "--commit"))
        result = call_platform("POST", "/internal/production/release", {"commit": options.get("--commit", "")}, query)
        if (result or {}).get("uncommitted"):
            print(UNCOMMITTED_NOTICE, file=out)
        print(ACCEPTED, file=out)
        return 0
    if action == "rollback":
        _expect(positional, options, 0, ("--env", "--yes"))
        if not options.get("--yes"):
            previous = (call_platform("GET", "/internal/production", query=query) or {}).get("previous")
            if not previous:
                print(NO_PREVIOUS, file=err)
            else:
                print(ROLLBACK_CONFIRM.format(commit=str(previous.get("commit", ""))[:7]), file=err)
            return 1
        call_platform("POST", "/internal/production/rollback", query=query)
        print(ACCEPTED, file=out)
        return 0
    if action == "restart":
        if len(positional) > 1:
            raise _UsageError()
        _expect(positional, options, len(positional), ("--env",))
        call_platform("POST", "/internal/production/restart", {"service": positional[0] if positional else ""}, query)
        print(ACCEPTED, file=out)
        return 0
    if action == "delete":
        _expect(positional, options, 0, ("--env", "--yes"))
        if not options.get("--yes"):
            call_platform("GET", "/internal/production", query=query)
            print(PROD_DELETE_CONFIRM, file=err)
            return 1
        call_platform("DELETE", "/internal/production", query=query)
        print(ACCEPTED, file=out)
        return 0
    if action == "env":
        return _prod_env(positional, options, out)
    if action == "limit":
        _expect(positional, options, 0, ("--env", "--memory", "--cpus"))
        if "--memory" not in options and "--cpus" not in options:
            raise _UsageError()
        payload = {"memory": _number(options.get("--memory")), "cpus": _number(options.get("--cpus"))}
        call_platform("PUT", "/internal/production/limits", payload, query)
        print(ACCEPTED, file=out)
        return 0
    if action == "wait":
        _expect(positional, options, 1, ("--env",))
        call_platform("PUT", "/internal/production/startup-wait", {"minutes": _number(positional[0])}, query)
        print(WAIT_CHANGED, file=out)
        return 0
    if action == "audit":
        _expect(positional, options, 0, ("--env",))
        records = call_platform("GET", "/internal/production/relay-records", query=query) or []
        if not records:
            print("記録はありません", file=out)
        for record in records:
            row = [record.get("recorded_at", ""), record.get("operation", ""), record.get("command") or ""]
            if record.get("refused"):
                row.append("断った")
            print("\t".join(str(item) for item in row), file=out)
        return 0
    raise _UsageError()


def _number(value: Any) -> Any:
    """数の引数を整数にする。整数でなければそのまま渡し、基盤の検証に任せる。"""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


def _prod_env(positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    if not positional:
        raise _UsageError()
    action, rest = positional[0], positional[1:]
    query = _env_query(options)
    if action == "list":
        _expect(rest, options, 0, ("--env",))
        items = call_platform("GET", "/internal/production/dotenv", query=query) or []
        if not items:
            print("項目はありません", file=out)
        for item in items:
            print(f"{item.get('name', '')}\t{item.get('value', '')}", file=out)
        return 0
    if action == "set":
        _expect(rest, options, 2, ("--env",))
        path = "/internal/production/dotenv/" + urllib.parse.quote(rest[0], safe="")
        call_platform("PUT", path, {"value": rest[1], "is_secret": False}, query)
        print(ACCEPTED, file=out)
        return 0
    if action == "secret":
        _expect(rest, options, 1, ("--env",))
        value = applab_secrets.read_production_secret(rest[0])
        path = "/internal/production/dotenv/" + urllib.parse.quote(rest[0], safe="")
        call_platform("PUT", path, {"value": value, "is_secret": True}, query)
        print(ACCEPTED, file=out)
        return 0
    if action == "unset":
        _expect(rest, options, 1, ("--env",))
        call_platform("DELETE", "/internal/production/dotenv/" + urllib.parse.quote(rest[0], safe=""), query=query)
        print(ACCEPTED, file=out)
        return 0
    raise _UsageError()


def _set(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    if action != "list":
        raise _UsageError()
    _expect(positional, options, 0)
    sets = (call_platform("GET", "/internal/skill-sets") or {}).get("skill_sets") or []
    if not sets:
        print("セットはありません", file=out)
    for entry in sets:
        print(f"{entry.get('name', '')}\t{entry.get('description') or ''}\t{entry.get('group') or ''}", file=out)
    return 0


def _settings(action: str, positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    if action == "show":
        _expect(positional, options, 0)
        current = call_platform("GET", "/internal/connection-settings") or {}
        lines = [
            ("AI の接続方式", AI_MODE_LABELS.get(current.get("ai_mode"), _value(current.get("ai_mode")))),
            ("AI の接続先の URL", _value(current.get("ai_base_url"))),
            ("AI のキー", _value(current.get("ai_key_masked"))),
            ("AI のモデル名", _value(current.get("ai_model"))),
            ("Git の種類", GIT_KIND_LABELS.get(current.get("git_kind"), _value(current.get("git_kind")))),
            ("Git のホスト名", _value(current.get("git_host"))),
            ("Git のアクセストークン", _value(current.get("git_token_masked"))),
            ("コミットに載せる名前", _value(current.get("git_user_name"))),
            ("メールアドレス", _value(current.get("git_user_email"))),
        ]
        for name, value in lines:
            print(f"{name}\t{value}", file=out)
        return 0
    if action == "ai":
        _expect(positional, options, 0, ("--mode", "--url", "--model"))
        mode = options.get("--mode")
        if mode == "endpoint":
            if not options.get("--url"):
                raise _UsageError()
            key = _secrets([applab_secrets.AI_KEY])[applab_secrets.AI_KEY]
            payload = {"mode": mode, "url": options["--url"], "model": options.get("--model", ""), "key": key}
        elif mode == "subscription" and "--url" not in options and "--model" not in options:
            payload = {"mode": mode}
        else:
            raise _UsageError()
        call_platform("PUT", "/internal/connection-settings/ai", payload)
        print(SETTINGS_CHANGED, file=out)
        return 0
    if action == "git":
        _expect(positional, options, 0, ("--kind", "--host", "--name", "--email", "--clear-token"))
        kind = options.get("--kind")
        if kind in ("gitlab", "github"):
            required = ("--host", "--name", "--email") if kind == "gitlab" else ("--name", "--email")
            if not all(options.get(name) for name in required):
                raise _UsageError()
            token = applab_secrets.read_optional_dotenv_secret(applab_secrets.GIT_TOKEN) or ""
            payload = {
                "kind": kind,
                "host": options.get("--host", ""),
                "name": options["--name"],
                "email": options["--email"],
                "token": token,
                "clear_token": bool(options.get("--clear-token")),
            }
        elif kind == "none" and len(options) == 1:
            payload = {"kind": "none"}
        else:
            raise _UsageError()
        call_platform("PUT", "/internal/connection-settings/git", payload)
        print(SETTINGS_CHANGED, file=out)
        return 0
    raise _UsageError()


def _password(positional: list[str], options: dict[str, Any], out: TextIO) -> int:
    _expect(positional, options, 0)
    secrets = _secrets([applab_secrets.CURRENT_PASSWORD, applab_secrets.NEW_PASSWORD])
    call_platform(
        "PUT",
        "/internal/password",
        {
            "current_password": secrets[applab_secrets.CURRENT_PASSWORD],
            "new_password": secrets[applab_secrets.NEW_PASSWORD],
        },
    )
    print("パスワードを変えました", file=out)
    return 0


def _user(action: str, positional: list[str], options: dict[str, Any], out: TextIO, err: TextIO) -> int:
    if action == "list":
        _expect(positional, options, 0)
        for user in call_platform("GET", "/internal/users") or []:
            row = [
                user.get("username", ""),
                user.get("display_name", ""),
                ROLE_LABELS.get(user.get("role"), str(user.get("role", ""))),
                "有効" if user.get("is_active") else "無効",
            ]
            print("\t".join(str(item) for item in row), file=out)
        return 0
    if action == "add":
        _expect(positional, options, 2, ("--admin",))
        password = _secrets([applab_secrets.TEMP_PASSWORD])[applab_secrets.TEMP_PASSWORD]
        payload = {
            "username": positional[0],
            "display_name": positional[1],
            "password": password,
            "is_admin": bool(options.get("--admin")),
        }
        call_platform("POST", "/internal/users", payload)
        print("利用者を登録しました", file=out)
        return 0
    if action == "disable":
        _expect(positional, options, 1, ("--yes",))
        if not options.get("--yes"):
            print(DISABLE_CONFIRM, file=err)
            users = call_platform("GET", "/internal/users") or []
            if any(user.get("username") == positional[0] and user.get("has_production") for user in users):
                print(DISABLE_PRODUCTION_NOTICE, file=err)
            return 1
        call_platform("POST", f"/internal/users/{urllib.parse.quote(positional[0], safe='')}/disable")
        print("利用者を無効化しました", file=out)
        return 0
    if action == "enable":
        _expect(positional, options, 1)
        call_platform("POST", f"/internal/users/{urllib.parse.quote(positional[0], safe='')}/enable")
        print("利用者を有効化しました", file=out)
        return 0
    if action == "transfer":
        _expect(positional, options, 3)
        path = (
            f"/internal/users/{urllib.parse.quote(positional[0], safe='')}"
            f"/environments/{urllib.parse.quote(positional[1], safe='')}/transfer"
        )
        call_platform("POST", path, {"new_owner": positional[2]})
        print(ACCEPTED, file=out)
        return 0
    if action == "reset-password":
        _expect(positional, options, 1)
        password = _secrets([applab_secrets.TEMP_PASSWORD])[applab_secrets.TEMP_PASSWORD]
        path = f"/internal/users/{urllib.parse.quote(positional[0], safe='')}/reset-password"
        call_platform("POST", path, {"password": password})
        print("パスワードを再設定しました", file=out)
        return 0
    raise _UsageError()


def main(argv: Optional[Sequence[str]] = None, out: TextIO = sys.stdout, err: TextIO = sys.stderr) -> int:
    """コマンドの入口。

    Args:
        argv: コマンド名を除いた引数。
        out: 標準出力。
        err: 標準エラー出力。

    Returns:
        終了コード（成功 0、失敗 1）。
    """
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        positional, options = _parse(args)
        if not positional:
            raise _UsageError()
        group, rest = positional[0], positional[1:]
        if group == "password":
            return _password(rest, options, out)
        if not rest:
            raise _UsageError()
        action, rest = rest[0], rest[1:]
        handlers: dict[str, Callable[[], int]] = {
            "app": lambda: _app(action, rest, options, out),
            "viewer": lambda: _viewer(action, rest, options, out),
            "share": lambda: _share(action, rest, options, out),
            "env": lambda: _env(action, rest, options, out, err),
            "nas": lambda: _nas(action, rest, options, out),
            "set": lambda: _set(action, rest, options, out),
            "settings": lambda: _settings(action, rest, options, out),
            "user": lambda: _user(action, rest, options, out, err),
            "prod": lambda: _prod(action, rest, options, out, err),
        }
        handler = handlers.get(group)
        if handler is None:
            raise _UsageError()
        return handler()
    except _UsageError:
        print(USAGE, file=err)
        return 1
    except RuntimeError as error:
        print(str(error), file=err)
        return 1


if __name__ == "__main__":
    sys.exit(main())
