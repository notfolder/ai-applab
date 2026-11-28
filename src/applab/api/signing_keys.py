"""署名を確かめる公開鍵の配布 API。ログインは要らない。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Depends

from applab.api.dependencies import get_services

router = APIRouter(prefix="/api")


@router.get("/signing-keys")
def get_signing_keys(services: SimpleNamespace = Depends(get_services)) -> dict[str, Any]:
    """署名付きの証明書を確かめる公開鍵の一覧（JWK Set の形式）を返す。"""
    result: dict[str, Any] = services.signer.jwks()
    return result
