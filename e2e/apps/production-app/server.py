"""テスト用のアプリ。GET / で版の文字列と DB の一覧を出し、GET /add?item=名前 で DB に 1 件書く。"""

import html
import os
import subprocess
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "version-1"


def psql(sql: str) -> str:
    """DB に SQL を送る。失敗したら例外にする。"""
    result = subprocess.run(
        ["psql", "-h", "db", "-U", "postgres", "-At", "-c", sql],
        env={**os.environ, "PGPASSWORD": os.environ.get("DB_PASSWORD", "")},
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        url = urllib.parse.urlparse(self.path)
        try:
            psql("create table if not exists items (name text)")
            if url.path == "/add":
                item = urllib.parse.parse_qs(url.query).get("item", [""])[0]
                psql("insert into items values ('" + item.replace("'", "''") + "')")
            items = [line for line in psql("select name from items order by name").splitlines() if line]
        except (subprocess.SubprocessError, OSError):
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"db is not ready")
            return
        body = f"<p id='version'>{VERSION}</p><ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items) + "</ul>"
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:  # noqa: ANN002
        pass


ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("WEB_PORT", "8000"))), Handler).serve_forever()
