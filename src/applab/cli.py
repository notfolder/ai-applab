"""管理用のコマンド。サーバーを管理する人が、基盤のコンテナの中で実行する。

    python -m applab.cli list
    python -m applab.cli stop <持ち主> <環境の名前>
    python -m applab.cli delete <持ち主> <環境の名前>
"""

import argparse
import sys
from types import SimpleNamespace
from typing import Optional, Sequence, TextIO

from applab.errors import DomainError


def run(
    argv: Sequence[str], services: SimpleNamespace, out: TextIO = sys.stdout, err: TextIO = sys.stderr
) -> int:
    """管理用のコマンドを実行する。

    Args:
        argv: コマンド名を除いた引数。
        services: 業務の処理の一式。
        out: 標準出力。
        err: 標準エラー出力。

    Returns:
        終了コード（成功 0、失敗 1）。
    """
    parser = argparse.ArgumentParser(prog="python -m applab.cli", description="環境の一覧、停止、削除")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="すべての利用者の環境の一覧")
    for name, description in (("stop", "環境を停止する"), ("delete", "環境を削除する")):
        sub = commands.add_parser(name, help=description)
        sub.add_argument("owner", help="持ち主のユーザー名")
        sub.add_argument("name", help="環境の名前")
    try:
        args = parser.parse_args(list(argv))
    except SystemExit:
        return 1

    try:
        if args.command == "list":
            for environment in services.environments.list_all():
                print("\t".join([environment["owner"], environment["name"], environment["state"]]), file=out)
            return 0
        if args.command == "stop":
            state = services.environments.stop_by_admin(args.owner, args.name)
            if state != "stopped":
                print("環境を停止できませんでした", file=err)
                return 1
            print(f"{args.owner} の環境 {args.name} を停止しました", file=out)
            return 0
        if services.environments.delete_by_admin(args.owner, args.name):
            print(f"{args.owner} の環境 {args.name} を削除しました", file=out)
            return 0
        print("環境を削除できませんでした", file=err)
        return 1
    except DomainError as error:
        print(error.message, file=err)
        return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    """コマンドの入口。設定を読み、業務の処理の一式を組み立てて実行する。"""
    from applab.config import Settings
    from applab.main import build_services, configure_logging

    configure_logging()
    return run(sys.argv[1:] if argv is None else argv, build_services(Settings.load()))


if __name__ == "__main__":
    sys.exit(main())
