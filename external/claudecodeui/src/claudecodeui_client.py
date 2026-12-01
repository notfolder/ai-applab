"""claudecodeui の連携ライブラリ。環境の中の claudecodeui の API を 1 つずつメソッドにする薄い包み。"""

from typing import Any, Optional
from urllib.parse import quote

import httpx


class ClaudecodeuiError(Exception):
    """claudecodeui の API の呼び出しに失敗したことを表す。"""


class ClaudecodeuiClient:
    """環境の中の claudecodeui の API を呼ぶ。"""

    def __init__(self, base_url: str, transport: Optional[httpx.BaseTransport] = None, timeout: float = 10.0) -> None:
        """接続先を用意する。

        Args:
            base_url: claudecodeui の URL（例: ``http://コンテナ名:3001``）。
            transport: 通信の差し替え。テストで渡す。
            timeout: 1 回の通信の制限時間（秒）。
        """
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        json: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> dict[str, Any]:
        try:
            with httpx.Client(transport=self._transport, timeout=timeout or self._timeout) as client:
                response = client.request(method, self._base_url + path, json=json, headers=headers)
        except httpx.HTTPError as error:
            raise ClaudecodeuiError(f"claudecodeui に接続できません（{type(error).__name__}）") from error
        if response.status_code >= 400:
            raise ClaudecodeuiError(f"claudecodeui がエラーを返しました（{response.status_code}）")
        try:
            body = response.json()
        except ValueError as error:
            raise ClaudecodeuiError("claudecodeui の応答を読めませんでした") from error
        return body if isinstance(body, dict) else {"value": body}

    @staticmethod
    def _bearer(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def conversation_page_path(session_id: str) -> str:
        """会話の識別子から、その会話を表示する claudecodeui の画面の場所を返す。通信はしない。

        識別子は URL のパスの部品として符号化する（英数字と ``-``、``_``、``.``、``~`` 以外を ``%XX`` にする）。

        Args:
            session_id: 会話の識別子（会話の開始の API が返した ``sessionId``）。

        Returns:
            画面の場所（``/session/<符号化した識別子>``）。

        Raises:
            ClaudecodeuiError: 識別子が空のとき。
        """
        if not session_id:
            raise ClaudecodeuiError("会話の識別子がありません")
        return "/session/" + quote(session_id, safe="")

    def get_auth_status(self) -> dict[str, Any]:
        """認証の状態を取得する。起動の完了の確認にも使う。

        Returns:
            ``needsSetup``（1 人目の利用者の登録が要るか）を含む辞書。
        """
        return self._request("GET", "/api/auth/status")

    def register_user(self, username: str, password: str) -> str:
        """1 人目の利用者を登録する。

        Args:
            username: ユーザー名（3 文字以上）。
            password: パスワード（6 文字以上）。

        Returns:
            画面のトークン。
        """
        body = self._request("POST", "/api/auth/register", json={"username": username, "password": password})
        return self._token_of(body)

    def login(self, username: str, password: str) -> str:
        """ログインする。

        Args:
            username: ユーザー名。
            password: パスワード。

        Returns:
            画面のトークン。
        """
        body = self._request("POST", "/api/auth/login", json={"username": username, "password": password})
        return self._token_of(body)

    @staticmethod
    def _token_of(body: dict[str, Any]) -> str:
        token = body.get("token")
        if not isinstance(token, str) or not token:
            raise ClaudecodeuiError("claudecodeui の応答に画面のトークンがありません")
        return token

    def create_api_key(self, token: str, key_name: str) -> str:
        """API キーを作る。

        Args:
            token: 画面のトークン。
            key_name: キーの名前。

        Returns:
            作った API キー。
        """
        body = self._request("POST", "/api/settings/api-keys", json={"keyName": key_name}, headers=self._bearer(token))
        api_key = body.get("apiKey")
        if isinstance(api_key, dict):
            api_key = api_key.get("apiKey") or api_key.get("api_key") or api_key.get("key")
        if not isinstance(api_key, str) or not api_key:
            raise ClaudecodeuiError("claudecodeui の応答に API キーがありません")
        return api_key

    def complete_onboarding(self, token: str) -> None:
        """初回の案内を完了済みにする。

        Args:
            token: 画面のトークン。
        """
        self._request("POST", "/api/user/complete-onboarding", json={}, headers=self._bearer(token))

    def get_user_preferences(self, token: str) -> dict[str, Any]:
        """利用者の設定を取得する。

        Args:
            token: 画面のトークン。

        Returns:
            利用者の設定（応答の ``preferences``）。設定が無ければ空の辞書。
        """
        body = self._request("GET", "/api/user/preferences", headers=self._bearer(token))
        preferences = body.get("preferences")
        if preferences is None:
            return {}
        if not isinstance(preferences, dict):
            raise ClaudecodeuiError("claudecodeui の応答に利用者の設定がありません")
        return preferences

    def update_user_preferences(self, token: str, changes: dict[str, Any]) -> None:
        """利用者の設定のうち、渡した項目だけを書き換える。

        Args:
            token: 画面のトークン。
            changes: 書き換える項目（例: ``{"userLanguage": "ja"}``）。
        """
        body = self._request("PATCH", "/api/user/preferences", json=changes, headers=self._bearer(token))
        if body.get("success") is not True:
            raise ClaudecodeuiError("claudecodeui が利用者の設定を書き換えませんでした")

    def create_project(self, token: str, path: str, display_name: str) -> dict[str, Any]:
        """フォルダをプロジェクトとして登録する。

        Args:
            token: 画面のトークン。
            path: プロジェクトにするフォルダの場所（環境の中の場所）。
            display_name: 表示の名前。

        Returns:
            登録したプロジェクト（応答の ``project``。``projectId``、``path``、``displayName`` を含む）。

        Raises:
            ClaudecodeuiError: 応答の状態が 2xx でない（同じ場所が登録済みなら 409）、``success`` が真でない、
                つながらない、応答が無いとき。
        """
        body = self._request(
            "POST",
            "/api/projects/create-project",
            json={"path": path, "customName": display_name},
            headers=self._bearer(token),
        )
        project = body.get("project")
        if body.get("success") is not True or not isinstance(project, dict):
            raise ClaudecodeuiError("claudecodeui がプロジェクトを登録しませんでした")
        return project

    def start_conversation(
        self,
        api_key: str,
        project_path: str,
        message: str,
        permission_mode: str = "plan",
        timeout: float = 120.0,
        model: Optional[str] = None,
    ) -> str:
        """会話を始める。応答は逐次で受けず、会話の識別子を受け取る。

        Args:
            api_key: claudecodeui の API キー。
            project_path: 作業フォルダの場所。
            message: 指示文。
            permission_mode: 権限の扱い（既定は計画だけ）。
            timeout: 応答を待つ秒数。
            model: 使うモデルの名前。空なら claudecodeui の既定（接続先に無い名前のことがある）。

        Returns:
            会話の識別子。
        """
        payload: dict[str, Any] = {
            "projectPath": project_path,
            "message": message,
            "provider": "claude",
            "stream": False,
            "permissionMode": permission_mode,
        }
        if model:
            payload["model"] = model
        body = self._request(
            "POST",
            "/api/agent",
            json=payload,
            headers={"x-api-key": api_key},
            timeout=timeout,
        )
        session_id = body.get("sessionId")
        if body.get("success") is False or not isinstance(session_id, str) or not session_id:
            raise ClaudecodeuiError("claudecodeui が会話の識別子を返しませんでした")
        return session_id
