"""業務上のエラー。利用者に見せる文言を持ち、API の入口で応答に変える。"""

from typing import Optional


class DomainError(Exception):
    """業務上のエラー。

    Attributes:
        code: エラーの種類。
        message: 利用者に見せる文言。
        field: 入力欄の名前（入力の誤りのときだけ）。
        status: HTTP の状態。
    """

    def __init__(self, code: str, message: str, field: Optional[str] = None, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.status = status

    def to_dict(self) -> dict[str, Optional[str]]:
        """API の応答の形にする。"""
        return {"code": self.code, "message": self.message, "field": self.field}


def invalid(message: str, field: Optional[str] = None) -> DomainError:
    """入力の誤り、業務ルールの違反のエラー（400）を作る。"""
    return DomainError("invalid", message, field, 400)


def unauthenticated(message: str = "ログインしてください") -> DomainError:
    """ログインしていないエラー（401）を作る。"""
    return DomainError("unauthenticated", message, None, 401)


def forbidden(message: str) -> DomainError:
    """権限が無いエラー（403）を作る。"""
    return DomainError("forbidden", message, None, 403)


def not_environment_owner() -> DomainError:
    """持ち主でない環境を操作しようとしたエラーを作る。"""
    return forbidden("この環境を操作する権限がありません")


def busy() -> DomainError:
    """操作の重なり、または、その状態でできない操作のエラー（409）を作る。"""
    return DomainError("busy", "ほかの操作を実行中です", None, 409)


def share_failed() -> DomainError:
    """SMB サーバーの操作の失敗のエラーを作る。"""
    return DomainError("share_failed", "SMB 共有の設定に失敗しました", None, 500)
