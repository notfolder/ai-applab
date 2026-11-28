"""環境の中から、NAS のマウントの追加、解除、一覧を基盤に頼むコマンド。

標準ライブラリだけで書く。基盤の内部の URL と環境の合言葉は、環境変数
``APPLAB_INTERNAL_URL`` と ``APPLAB_ENV_TOKEN`` から読む。
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional, Sequence, TextIO

USAGE = (
    "使い方:\n"
    "  nas-mount add <NAS 側のフォルダ> <マウント先> [--read-only]\n"
    "  nas-mount remove <マウント先>\n"
    "  nas-mount list"
)
RECREATE_NOTICE = "環境を作り直します。会話が中断します"
ACCEPTED = "依頼を受け付けました"
NO_MOUNTS = "マウントはありません"
UNREACHABLE = "基盤に接続できません"
TOKEN_HEADER = "X-Applab-Env-Token"


def call_platform(method: str, payload: Optional[dict] = None, query: Optional[dict] = None) -> Any:
    """基盤の NAS のマウントの依頼 API を呼ぶ。

    Args:
        method: HTTP のメソッド。
        payload: JSON で送る内容。
        query: URL に付ける項目。

    Returns:
        応答の JSON。

    Raises:
        RuntimeError: API がエラーを返した（文言を持つ）か、基盤に届かなかったとき。
    """
    base = os.environ.get("APPLAB_INTERNAL_URL", "").rstrip("/")
    url = base + "/internal/nas-mounts"
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header(TOKEN_HEADER, os.environ.get("APPLAB_ENV_TOKEN", ""))
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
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


def format_mount(mount: dict) -> str:
    """マウント 1 件を、一覧の 1 行（タブ区切り）にする。"""
    mode = "読み取りだけ" if mount.get("read_only") else "読み書き"
    return "\t".join([str(mount.get("nas_path", "")), str(mount.get("target_path", "")), mode])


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
    read_only = "--read-only" in args
    positional = [a for a in args if a != "--read-only"]
    command = positional[0] if positional else ""
    rest = positional[1:]

    try:
        if command == "list" and not rest and not read_only:
            mounts = call_platform("GET") or []
            if not mounts:
                print(NO_MOUNTS, file=out)
            for mount in mounts:
                print(format_mount(mount), file=out)
            return 0
        if command == "add" and len(rest) == 2:
            print(RECREATE_NOTICE, file=out, flush=True)
            call_platform("POST", {"nas_path": rest[0], "target_path": rest[1], "read_only": read_only})
            print(ACCEPTED, file=out)
            return 0
        if command == "remove" and len(rest) == 1 and not read_only:
            print(RECREATE_NOTICE, file=out, flush=True)
            call_platform("DELETE", query={"target_path": rest[0]})
            print(ACCEPTED, file=out)
            return 0
    except RuntimeError as error:
        print(str(error), file=err)
        return 1

    print(USAGE, file=err)
    return 1


if __name__ == "__main__":
    sys.exit(main())
