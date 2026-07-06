"""AES-256-GCM API Key 加密/解密工具 — **向后兼容 shim**。

历史：
  2026-07-05 之前，``decrypt_api_key`` / ``encrypt_api_key`` 实际定义
  在本文件中，ollama 跨 DDD 限界上下文反向 import 此处，违反 ADR-002
  的"上下文独立性"原则（详见 ``deliverables/engineering-assurance/
  tech-debt-full-2026-07-05.md`` 第 24 行架构债）。

迁移：
  Archi 修复批次 #1 已把真实实现迁出到
  ``backend.src.shared.common.api_key_crypto``，本文件改为 thin
  re-export，所有旧 import 路径继续可用。

后续计划：
  v3.1 之前所有 llm_settings 内部 import 切到 shared/common；之后本
  shim 可删除。
"""

from __future__ import annotations

# ── 真实实现的 thin re-export ─────────────────────────────────────
from backend.src.shared.common.api_key_crypto import (  # noqa: F401
    DECRYPT_FAILED_MSG,
    decrypt_api_key,
    encrypt_api_key,
)

# 保持旧模块导出名（部分调用方可能用 ``_DECRYPT_FAILED_MSG``）
_DECRYPT_FAILED_MSG = DECRYPT_FAILED_MSG

__all__ = [
    "_DECRYPT_FAILED_MSG",
    "DECRYPT_FAILED_MSG",
    "decrypt_api_key",
    "encrypt_api_key",
]
