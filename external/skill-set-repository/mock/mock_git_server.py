"""模擬の Git サーバー。起動のときにテスト用のセットのリポジトリを 3 つ作り、HTTP で配信する。

    python mock_git_server.py serve                 配信する
    python mock_git_server.py add-version <名前>    リポジトリに新しい版（コミット）を足す
"""

import base64
import os
import sys
import time
from wsgiref.simple_server import WSGIRequestHandler, make_server

from dulwich import porcelain
from dulwich.repo import Repo
from dulwich.server import DictBackend
from dulwich.web import make_wsgi_chain

ROOT = "/srv/git"
TOKEN = os.environ.get("MOCK_GIT_TOKEN", "e2e-set-token")
AUTHOR = b"mock <mock@example.test>"

SETS = {
    # 最初の指示文を持つセット
    "with-prompt": {
        "claude/skills/sample-skill/SKILL.md": "---\nname: sample-skill\ndescription: テスト用のスキル\n---\nテスト用のスキルです。\n",
        "claude/settings.json": '{"hooks": {"SessionStart": []}}\n',
        "claude/CLAUDE.md": "# テスト用のセット\n\n利用者の設定フォルダに置く指示です。\n",
        # 基盤が読まないことを確かめるためのフォルダ（作業フォルダには置かれない）
        "workspace/CLAUDE.md": "# テスト用のセット\n\nこの作業フォルダは、テスト用のセットで用意しました。\n",
        "first-prompt.md": "要件定義を始めてください。まず、利用者に作りたいアプリを質問してください。\n",
    },
    # 最初の指示文を持たないセット
    "no-prompt": {
        "claude/skills/other-skill/SKILL.md": "---\nname: other-skill\ndescription: テスト用のスキル\n---\nテスト用のスキルです。\n",
        "workspace/AGENTS.md": "# テスト用のセット（指示文なし）\n",
    },
    # アクセストークンが要るセット
    "private": {
        "workspace/CLAUDE.md": "# アクセストークンが要るセット\n",
    },
}


def _commit(name: str, files: dict[str, str], message: str) -> None:
    path = os.path.join(ROOT, name)
    for relative, content in files.items():
        target = os.path.join(path, relative)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(content)
    porcelain.add(path, paths=[os.path.join(path, relative) for relative in files])
    porcelain.commit(path, message=message.encode("utf-8"), author=AUTHOR, committer=AUTHOR)


def create_repositories() -> None:
    """テスト用のリポジトリを作る。すでにあれば何もしない。"""
    for name, files in SETS.items():
        path = os.path.join(ROOT, name)
        if os.path.isdir(os.path.join(path, ".git")):
            continue
        os.makedirs(path, exist_ok=True)
        porcelain.init(path)
        _commit(name, files, "最初の版")


def add_version(name: str) -> None:
    """リポジトリに新しい版（コミット）を足す。"""
    stamp = str(time.time())
    _commit(name, {"workspace/VERSION.txt": stamp + "\n"}, "新しい版 " + stamp)


class _QuietHandler(WSGIRequestHandler):
    def log_message(self, *_args: object) -> None:
        return


def serve() -> None:
    """リポジトリを HTTP で配信する。``/private.git`` はアクセストークンを確かめる。"""
    create_repositories()
    backend = DictBackend({f"/{name}.git": Repo(os.path.join(ROOT, name)) for name in SETS})
    # 要求の本文の長さの制限と圧縮の展開を含む、dulwich に付属の配信の組み立てを使う
    git_app = make_wsgi_chain(backend)
    expected = base64.b64encode(f"oauth2:{TOKEN}".encode("utf-8")).decode("ascii")

    def application(environ, start_response):  # type: ignore[no-untyped-def]
        if environ.get("PATH_INFO", "").startswith("/private.git"):
            if environ.get("HTTP_AUTHORIZATION", "") != f"Basic {expected}":
                start_response("401 Unauthorized", [("WWW-Authenticate", 'Basic realm="mock"')])
                return [b"unauthorized"]
        return git_app(environ, start_response)

    make_server("0.0.0.0", 8000, application, handler_class=_QuietHandler).serve_forever()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "add-version":
        add_version(sys.argv[2])
    else:
        serve()
