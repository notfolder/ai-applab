"""業務上のエラーの単体テスト。"""

import pytest

from applab.errors import DomainError, busy, forbidden, invalid, not_environment_owner, share_failed, unauthenticated


def test_業務上のエラーは種類と文言と入力欄の名前と状態を持つ():
    error = DomainError("invalid", "名前を入力してください", "name", 400)
    assert (error.code, error.message, error.field, error.status) == ("invalid", "名前を入力してください", "name", 400)
    assert str(error) == "名前を入力してください"
    assert isinstance(error, Exception)


def test_APIの応答の形は種類と文言と入力欄の名前の3つ():
    assert DomainError("invalid", "文言", "name").to_dict() == {"code": "invalid", "message": "文言", "field": "name"}
    assert DomainError("busy", "文言", None, 409).to_dict() == {"code": "busy", "message": "文言", "field": None}


def test_状態を省くと400になる():
    assert DomainError("invalid", "文言").status == 400


@pytest.mark.parametrize(
    ("error", "status", "message", "field"),
    [
        (invalid("そのユーザー名は使われています", "username"), 400, "そのユーザー名は使われています", "username"),
        (invalid("自分自身は無効化できません"), 400, "自分自身は無効化できません", None),
        (unauthenticated(), 401, "ログインしてください", None),
        (unauthenticated("ユーザー名またはパスワードが違います"), 401, "ユーザー名またはパスワードが違います", None),
        (forbidden("このアプリを開く権限がありません"), 403, "このアプリを開く権限がありません", None),
        (not_environment_owner(), 403, "この環境を操作する権限がありません", None),
        (busy(), 409, "ほかの操作を実行中です", None),
        (share_failed(), 500, "SMB 共有の設定に失敗しました", None),
    ],
)
def test_エラーを作る関数は設計の状態と文言を返す(error, status, message, field):
    assert isinstance(error, DomainError)
    assert (error.status, error.message, error.field) == (status, message, field)


def test_種類はエラーごとに区別できる():
    codes = {invalid("x").code, unauthenticated().code, forbidden("x").code, busy().code, share_failed().code}
    assert len(codes) == 5
