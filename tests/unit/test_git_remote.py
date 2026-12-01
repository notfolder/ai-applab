"""作業フォルダのリポジトリのリモートのモジュール（URL の検査、ホストの比べ方、トークンの渡し方、clone の失敗の理由）の単体テスト。"""

import base64

import pytest

from applab.errors import DomainError
from applab.services.git_remote import (
    AUTH_FAILED,
    BAD_FORM,
    HAS_CREDENTIALS,
    NOT_FOUND,
    TIMED_OUT,
    TOO_LONG,
    build_git_token_environment,
    describe_clone_failure,
    match_git_host,
    validate_repository_url,
)


def rejected(url):
    with pytest.raises(DomainError) as caught:
        validate_repository_url(url)
    assert caught.value.field == "repository_url"
    assert caught.value.status == 400
    return caught.value.message


# ---- リポジトリの URL の検査 ----


@pytest.mark.parametrize("url", ["", "   ", None, 123])
def test_空のURLは空を返してcloneしない(url):
    assert validate_repository_url(url) == ""


def test_前後の空白を取り除いて返す():
    assert validate_repository_url("  https://git.example.test/org/r.git \n") == "https://git.example.test/org/r.git"


def test_500文字は通り501文字は長すぎると断る():
    base = "https://git.example.test/"
    ok = base + "a" * (500 - len(base))
    assert validate_repository_url(ok) == ok
    assert rejected(ok + "a") == TOO_LONG


def test_長さは形より先に確かめる():
    assert rejected("-" + "a" * 500) == TOO_LONG


@pytest.mark.parametrize(
    "url",
    [
        "-x",
        "https://exa mple.com/r.git",
        "https://example.com/r.git\tx",
        "https://example.com/\x01r.git",
        "--upload-pack=touch /tmp/x",
    ],
)
def test_先頭のハイフンと空白と制御文字は形の誤り(url):
    assert rejected(url) == BAD_FORM


@pytest.mark.parametrize(
    "url",
    [
        "https://user:token@example.com/r.git",
        "https://user@example.com/r.git",
        "HTTP://user@example.com/r.git",
        "https://:token@example.com/r.git",
    ],
)
def test_HTTPのURLに利用者名やパスワードがあれば断る(url):
    assert rejected(url) == HAS_CREDENTIALS


def test_利用者名の確かめはホスト名の確かめより先():
    assert rejected("https://user@/r.git") == HAS_CREDENTIALS


@pytest.mark.parametrize(
    "url",
    [
        "https:///r.git",
        "https://exa_mple.com/r.git",
        "https://[::1]/r.git",
        "https://example.com:0/r.git",
        "https://example.com:65536/r.git",
        "https://example.com:abc/r.git",
        "https://example.com:/r.git",
    ],
)
def test_ホスト名とポートの誤りは形の誤り(url):
    assert rejected(url) == BAD_FORM


@pytest.mark.parametrize(
    "url",
    [
        "https://git.example.test/org/r.git",
        "http://host.docker.internal:18096/git/r.git",
        "HTTPS://Git.Example.Test:1/r",
        "https://git.example.test:65535/r",
        "ssh://git@git.example.test:22/org/r.git",
        "ssh://git.example.test/org/r.git",
        "git@git.example.test:org/r.git",
        "host:path",
        "deploy.user-1@git.example.test:org/r.git",
    ],
)
def test_受け付けるURL(url):
    assert validate_repository_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/r.git",
        "file:///etc/passwd",
        "ssh:///r.git",
        "example.com/r.git",
        "user@:path",
        "host:",
        "us er@host:path",
        "user@ho_st:path",
    ],
)
def test_HTTPでもSSHでもない形は断る(url):
    assert rejected(url) == BAD_FORM


# ---- ホストの比べ方 ----


@pytest.mark.parametrize(
    ("url", "host", "same"),
    [
        ("https://GitLab.Example.Test/org/r.git", "gitlab.example.test", True),
        ("https://gitlab.example.test:8443/org/r.git", "gitlab.example.test", True),
        ("https://gitlab.example.test/org/r.git", "gitlab.example.test:8443", True),
        ("http://host.docker.internal:18096/git/r.git", "host.docker.internal:18096", True),
        ("ssh://git@gitlab.example.test:2222/org/r.git", "GITLAB.example.test", True),
        ("git@gitlab.example.test:org/r.git", "gitlab.example.test", True),
        ("gitlab.example.test:org/r.git", "gitlab.example.test", True),
        ("https://other.example.test/org/r.git", "gitlab.example.test", False),
        ("git@other.example.test:org/r.git", "gitlab.example.test", False),
        ("https://gitlab.example.test/org/r.git", "", False),
        ("https://gitlab.example.test/org/r.git", None, False),
        ("", "gitlab.example.test", False),
        (None, "gitlab.example.test", False),
        ("ftp://gitlab.example.test/r.git", "gitlab.example.test", False),
    ],
)
def test_ホストの比べ方(url, host, same):
    assert match_git_host(url, host) is same


# ---- アクセストークンを渡す環境変数 ----


BASE = {"GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "http:https:ssh", "GIT_SSH_COMMAND": "ssh -o BatchMode=yes"}


@pytest.mark.parametrize(
    "url", ["https://git.example.test/org/r.git", "http://GIT.example.test:8080/org/r.git"]
)
def test_同じホストのHTTPとHTTPSならトークンのヘッダーを作る(url):
    environment = build_git_token_environment(url, "git.example.test", "secret-token")
    expected = base64.b64encode(b"oauth2:secret-token").decode()
    assert environment == {
        **BASE,
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.extraHeader",
        "GIT_CONFIG_VALUE_0": f"Authorization: Basic {expected}",
    }


@pytest.mark.parametrize(
    ("url", "host", "token"),
    [
        ("https://other.example.test/org/r.git", "git.example.test", "t"),
        ("git@git.example.test:org/r.git", "git.example.test", "t"),
        ("ssh://git@git.example.test/org/r.git", "git.example.test", "t"),
        ("https://git.example.test/org/r.git", None, None),
        ("https://git.example.test/org/r.git", "git.example.test", ""),
        ("", "git.example.test", "t"),
    ],
)
def test_違うホストやSSHやGitの接続先が無いときはトークンを渡さない(url, host, token):
    assert build_git_token_environment(url, host, token) == BASE


def test_トークンはURLに入れない():
    environment = build_git_token_environment("https://git.example.test/r.git", "git.example.test", "secret-token")
    assert all("secret-token" not in value for value in environment.values())


# ---- clone の失敗の理由 ----


@pytest.mark.parametrize("code", [124, 137])
def test_timeoutが打ち切ったら10分の文言(code):
    assert describe_clone_failure(code, "fatal: Authentication failed\n") == TIMED_OUT


@pytest.mark.parametrize(
    "line",
    [
        "fatal: Authentication failed for 'https://git.example.test/r.git/'",
        "fatal: could not read Username for 'https://git.example.test': terminal prompts disabled",
        "fatal: could not read Password for 'https://x@git.example.test': terminal prompts disabled",
        "remote: HTTP Basic: Access denied",
        "fatal: unable to access 'https://git.example.test/r.git/': The requested URL returned error: 401",
        "fatal: unable to access 'https://git.example.test/r.git/': The requested URL returned error: 403",
    ],
)
def test_認証の失敗の行(line):
    assert describe_clone_failure(128, "Cloning into '/workspace/appx'...\n" + line + "\n") == AUTH_FAILED


@pytest.mark.parametrize(
    "line",
    [
        "remote: Repository not found.",
        "fatal: repository 'http://host.docker.internal:18096/git/none.git/' not found",
        "fatal: 'origin' does not appear to be a git repository",
        "fatal: unable to access 'https://git.example.test/r.git/': The requested URL returned error: 404",
    ],
)
def test_見つからないの行(line):
    assert describe_clone_failure(128, line + "\n") == NOT_FOUND


def test_認証の失敗は見つからないより先に照らす():
    output = "remote: Repository not found.\nfatal: Authentication failed for 'x'\n"
    assert describe_clone_failure(128, output) == AUTH_FAILED


def test_それ以外はgitの最後の空でない行():
    output = "Cloning into '/workspace/appx'...\n  fatal: unable to connect to git.example.test  \n\n"
    assert describe_clone_failure(128, output) == "fatal: unable to connect to git.example.test"


def test_最後の行は500文字で切り詰める():
    assert describe_clone_failure(128, "x" * 600) == "x" * 500


@pytest.mark.parametrize("output", ["", "  \n\n"])
def test_出力が無ければ終了コードを出す(output):
    assert describe_clone_failure(128, output) == "git が終了コード 128 で終わりました"
