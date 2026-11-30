"""作業フォルダのリポジトリのリモート（clone するリポジトリと ``origin``）の扱い。

リポジトリの URL の検査、URL のホストと接続設定の Git のホストの比べ方、アクセストークンを HTTP のヘッダーで
``git`` に渡す環境変数、clone の失敗の理由の文言を作る。外部を呼ばない純粋な関数だけを置く。
"""

import base64
import re
from typing import Optional
from urllib.parse import urlsplit

from applab.errors import invalid

REPOSITORY_URL_FIELD = "repository_url"
MAX_URL_LENGTH = 500
MAX_REASON_LENGTH = 500
TOO_LONG = "URL は 500 文字までにしてください"
BAD_FORM = "URL の形が正しくありません"
HAS_CREDENTIALS = "URL に利用者名やトークンを入れないでください。アクセストークンは接続設定に登録してください"
TIMED_OUT = "10 分以内に終わりませんでした"
AUTH_FAILED = "認証に失敗しました。接続設定のアクセストークンと、リポジトリを読む権限を確かめてください"
NOT_FOUND = "リポジトリが見つかりません。URL と読む権限を確かめてください"
TOKEN_USER = "oauth2"

_HOST_PATTERN = re.compile(r"^[A-Za-z0-9.-]+$")
_SHORT_SSH_PATTERN = re.compile(r"^(?:([A-Za-z0-9._-]+)@)?([A-Za-z0-9.-]+):(.+)$")
_CONTROL_OR_SPACE = re.compile(r"[\s\x00-\x1f\x7f]")
_TIMEOUT_EXIT_CODES = (124, 137)
_AUTH_PATTERNS = (
    "authentication failed",
    "could not read username",
    "could not read password",
    "http basic: access denied",
    "the requested url returned error: 401",
    "the requested url returned error: 403",
)
_NOT_FOUND_PATTERNS = (
    "repository not found",
    "not found",
    "does not appear to be a git repository",
    "the requested url returned error: 404",
)

#: clone と取り込みの ``git`` にいつも渡す環境変数（認証を端末で尋ねさせない、許すプロトコルを限る）。
BASE_GIT_ENVIRONMENT = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ALLOW_PROTOCOL": "http:https:ssh",
    "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
}


def _is_http(url: str) -> bool:
    lowered = url.lower()
    return lowered.startswith("http://") or lowered.startswith("https://")


def _split_host_port(netloc: str) -> tuple[str, Optional[str]]:
    """URL のネットワークの部分から、利用者の部分を除いたホストとポート（無ければ None）を取り出す。"""
    host_port = netloc.rsplit("@", 1)[-1]
    host, separator, port = host_port.partition(":")
    return host, (port if separator else None)


def _url_host(url: str) -> Optional[str]:
    """URL のホスト名を取り出す。取り出せなければ None。"""
    text = (url or "").strip()
    lowered = text.lower()
    if lowered.startswith(("http://", "https://", "ssh://")):
        try:
            host, _port = _split_host_port(urlsplit(text).netloc)
        except ValueError:
            return None
        return host or None
    if "://" in text:
        return None
    match = _SHORT_SSH_PATTERN.match(text)
    return match.group(2) if match else None


def validate_repository_url(url: object) -> str:
    """リポジトリの URL を検査する。

    前後の空白を取り除き、空なら空を返す（clone しない）。長さ、先頭の ``-`` と空白と制御文字、
    HTTP と HTTPS の URL の利用者名とパスワード、ホスト名とポート、``ssh://`` と SSH の短い形を順に確かめる。

    Args:
        url: 入力されたリポジトリの URL。文字列でなければ空とみなす。

    Returns:
        前後の空白を取り除いた URL。空なら空の文字列。

    Raises:
        DomainError: 検査に通らないとき（入力欄 ``repository_url``）。
    """
    text = url.strip() if isinstance(url, str) else ""
    if not text:
        return ""
    if len(text) > MAX_URL_LENGTH:
        raise invalid(TOO_LONG, REPOSITORY_URL_FIELD)
    if text.startswith("-") or _CONTROL_OR_SPACE.search(text):
        raise invalid(BAD_FORM, REPOSITORY_URL_FIELD)
    lowered = text.lower()
    if _is_http(text):
        try:
            netloc = urlsplit(text).netloc
        except ValueError:
            raise invalid(BAD_FORM, REPOSITORY_URL_FIELD) from None
        if "@" in netloc:
            raise invalid(HAS_CREDENTIALS, REPOSITORY_URL_FIELD)
        host, port = _split_host_port(netloc)
        if not host or not _HOST_PATTERN.match(host):
            raise invalid(BAD_FORM, REPOSITORY_URL_FIELD)
        if port is not None and not (port.isdigit() and 1 <= int(port) <= 65535):
            raise invalid(BAD_FORM, REPOSITORY_URL_FIELD)
        return text
    if lowered.startswith("ssh://"):
        if not _url_host(text):
            raise invalid(BAD_FORM, REPOSITORY_URL_FIELD)
        return text
    if "://" in text or not _SHORT_SSH_PATTERN.match(text):
        raise invalid(BAD_FORM, REPOSITORY_URL_FIELD)
    return text


def match_git_host(url: Optional[str], git_host: Optional[str]) -> bool:
    """リポジトリの URL のホスト名と、接続設定の Git のホスト名が同じかを返す。

    URL のホスト名は、``http://``、``https://``、``ssh://`` の形なら URL のホスト名、SSH の短い形なら ``@`` と
    ``:`` のあいだ（``@`` が無ければ先頭から ``:`` まで）。接続設定のホスト名は末尾の ``:ポート番号`` を取り除く。
    大文字と小文字を区別せずに比べ、ポート番号と利用者名は比べない。

    Args:
        url: リポジトリの URL。
        git_host: 接続設定の Git のホスト名。

    Returns:
        同じなら True。どちらかが空か、ホスト名を取り出せなければ False。
    """
    host = _url_host(url or "")
    configured = re.sub(r":\d+$", "", (git_host or "").strip())
    if not host or not configured:
        return False
    return host.casefold() == configured.casefold()


def build_git_token_environment(url: Optional[str], git_host: Optional[str], git_token: Optional[str]) -> dict[str, str]:
    """clone と取り込みの ``git`` に渡す環境変数を作る。

    URL が ``http://`` か ``https://`` で、ホストが接続設定の Git のホストと同じで、アクセストークンがあるときだけ、
    ``Authorization: Basic <「oauth2:アクセストークン」の Base64>`` のヘッダーを ``git`` の設定の環境変数
    （``GIT_CONFIG_COUNT``、``GIT_CONFIG_KEY_0``、``GIT_CONFIG_VALUE_0``）で渡す。認証を端末で尋ねさせない
    環境変数（``GIT_TERMINAL_PROMPT``、``GIT_ALLOW_PROTOCOL``、``GIT_SSH_COMMAND``）はいつも入れる。

    Args:
        url: リポジトリの URL。
        git_host: 接続設定の Git のホスト名。
        git_token: 接続設定のアクセストークン。

    Returns:
        環境変数の名前と値。
    """
    environment = dict(BASE_GIT_ENVIRONMENT)
    if url and _is_http(url.strip()) and git_token and match_git_host(url, git_host):
        credentials = base64.b64encode(f"{TOKEN_USER}:{git_token}".encode("utf-8")).decode("ascii")
        environment.update(
            {
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "http.extraHeader",
                "GIT_CONFIG_VALUE_0": f"Authorization: Basic {credentials}",
            }
        )
    return environment


def describe_clone_failure(exit_code: int, output: str) -> str:
    """clone の失敗の理由の文言を作る。

    ``timeout`` が打ち切った（終了コード 124 か 137）、認証の失敗、リポジトリが見つからない、の順に照らし、
    どれでもなければ ``git`` が出した最後の空でない行（500 文字まで）を返す。

    Args:
        exit_code: ``git clone`` の終了コード。
        output: ``git`` の出力（標準エラー出力を含む）。

    Returns:
        理由の文言。
    """
    if exit_code in _TIMEOUT_EXIT_CODES:
        return TIMED_OUT
    lines = [line.strip() for line in (output or "").splitlines() if line.strip()]
    lowered = [line.lower() for line in lines]
    if any(pattern in line for line in lowered for pattern in _AUTH_PATTERNS):
        return AUTH_FAILED
    if any(pattern in line for line in lowered for pattern in _NOT_FOUND_PATTERNS):
        return NOT_FOUND
    if lines:
        return lines[-1][:MAX_REASON_LENGTH]
    return f"git が終了コード {exit_code} で終わりました"
