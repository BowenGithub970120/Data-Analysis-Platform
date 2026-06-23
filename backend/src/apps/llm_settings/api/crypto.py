"""AES-256-GCM API Key 加密/解密工具"""

from __future__ import annotations

import base64
import logging
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

logger = logging.getLogger(__name__)

_ENV_KEY_NAME = "LLM_KEY_ENCRYPTION_KEY"

# 进程级缓存：同一个进程内加解密使用同一个 key
_cached_key: bytes | None = None


def _get_or_generate_key() -> bytes:
    """获取加密密钥（进程级缓存，未配置时自动生成并警告）。

    每次调用都会从 os.getenv 读取，确保 .env 延迟加载场景下也能获取到环境变量。
    """
    global _cached_key
    if _cached_key is not None:
        return _cached_key

    key = os.getenv(_ENV_KEY_NAME, "")
    if not key:
        key = os.urandom(32).hex()
        import warnings

        warnings.warn(
            f"环境变量 {_ENV_KEY_NAME} 未设置，已自动生成临时密钥（重启后加密数据不可解密）。\n"
            f"生产环境请在 .env 中设置: LLM_KEY_ENCRYPTION_KEY={key}",
            RuntimeWarning,
        )
    elif len(key) != 64:
        raise ValueError(f"{_ENV_KEY_NAME} 必须是 64 个十六进制字符（32 字节）")

    _cached_key = bytes.fromhex(key)
    return _cached_key


def encrypt_api_key(plaintext: str) -> str:
    """加密 API Key → Base64 字符串"""
    if not plaintext:
        return ""
    key = _get_or_generate_key()
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


_DECRYPT_FAILED_MSG = "__DECRYPT_FAILED__"


def decrypt_api_key(ciphertext_b64: str) -> str:
    """解密 Base64 字符串 → 明文 API Key。
    解密失败（密钥不匹配等）时返回 __DECRYPT_FAILED__ 标记，不抛异常。
    调用方应检查此标记做降级处理。"""
    if not ciphertext_b64:
        return ""
    try:
        key = _get_or_generate_key()
        raw = base64.b64decode(ciphertext_b64)
        nonce, ciphertext = raw[:12], raw[12:]
        aesgcm = AESGCM(key)
        return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")
    except (InvalidTag, ValueError, Exception) as e:
        logger.warning(f"API Key 解密失败（密钥不匹配或数据损坏）: {type(e).__name__}: {e}")
        return _DECRYPT_FAILED_MSG
