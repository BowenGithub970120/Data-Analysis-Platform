"""LLM Settings API 共享工具函数和常量"""

import logging
import re as _re

from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG

logger = logging.getLogger(__name__)

_SENTINEL_KEEP = "__KEEP__"


def _api_url(base: str, path: str) -> str:
    """智能拼接 API URL。如果 base 已含 /v1 /v2 /v3 /v1beta /api/v3 等版本路径，直接加 path；否则补 /v1。"""
    base = base.rstrip("/")
    if _re.search(r"/(?:api/)?v\d+[a-z]*/?(?:$|/)", base):
        return f"{base}/{path.lstrip('/')}"
    return f"{base}/v1/{path.lstrip('/')}"


def _mask_key(plain: str) -> str:
    """脱敏 API Key: sk-****abcd"""
    if not plain:
        return ""
    if len(plain) <= 8:
        return "****"
    return plain[:4] + "****" + plain[-4:]
