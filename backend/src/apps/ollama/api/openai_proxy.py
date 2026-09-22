"""
OpenAI 兼容 API 代理（通用 Provider）
======================================
支持从 llm_providers DB 表动态读取配置（OpenAI 兼容/Anthropic 等）。
env var 作为默认 Provider 的 fallback（向后兼容）。
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import AsyncIterator

import httpx

logger = logging.getLogger(__name__)

OAI_TIMEOUT = httpx.Timeout(15.0, read=120.0)

# ── 从 DB 读取 Provider 配置 ──────────────────────


async def _get_provider_config(slug: str | None = None) -> dict | None:
    """从 llm_providers 表读取指定 Provider 配置（含解密后的 API Key）"""
    from sqlalchemy import select

    from backend.src.db.engine import SessionLocal
    from backend.src.db.models.llm_provider import LLMProvider

    # shared/common 共享内核，跨 DDD 边界可用（2026-07-05 Archi 修复）
    from backend.src.shared.common import decrypt_api_key

    db = SessionLocal()
    try:
        if slug:
            result = db.execute(select(LLMProvider).where(LLMProvider.slug == slug, LLMProvider.is_enabled == 1))
            p = result.scalar_one_or_none()
        else:
            # 取第一个启用的 openai_compat 类型 Provider
            result = db.execute(
                select(LLMProvider)
                .where(LLMProvider.provider_type == "openai_compat", LLMProvider.is_enabled == 1)
                .order_by(LLMProvider.sort_order)
            )
            p = result.scalars().first()

        if not p:
            return None

        return {
            "slug": p.slug,
            "name": p.name,
            "type": p.provider_type,
            "base_url": p.base_url,
            "api_key": decrypt_api_key(p.api_key_encrypted or ""),
            "extra_headers": json.loads(p.extra_headers) if p.extra_headers else {},
        }
    except Exception as e:
        logger.warning(f"从 DB 读取 Provider 配置失败，降级到 env: {e}")
        return None
    finally:
        db.close()


def _get_env_fallback() -> dict:
    """env var fallback（兼容旧配置，逐步废弃）"""
    return {
        "slug": "antigravity",
        "name": "Antigravity (env)",
        "type": "openai_compat",
        "base_url": os.getenv("ANTIGRAVITY_BASE_URL", "http://127.0.0.1:8010/v1"),
        "api_key": os.getenv("ANTIGRAVITY_API_KEY", ""),
        "extra_headers": {},
    }


async def _resolve_config(provider_slug: str | None = None) -> dict:
    """获取 Provider 配置：优先 DB → 降级 env → 报错"""
    db_cfg = await _get_provider_config(provider_slug)
    if db_cfg and db_cfg["api_key"]:
        return db_cfg

    # 降级到 env
    env_cfg = _get_env_fallback()
    if env_cfg["api_key"]:
        logger.info(f"使用 env 降级 Provider: {env_cfg['name']}")
        return env_cfg

    raise RuntimeError("无可用的 OpenAI 兼容 Provider：请在 大模型API设置 中配置，或设置 ANTIGRAVITY_API_KEY 环境变量")


# ── API 函数 ──────────────────────────────────────


async def list_models(provider_slug: str | None = None) -> list[dict]:
    """获取 OpenAI 兼容 API 的模型列表"""
    cfg = await _resolve_config(provider_slug)
    headers = {"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"}
    base = cfg["base_url"].rstrip("/")

    async with httpx.AsyncClient(timeout=OAI_TIMEOUT) as client:
        resp = await client.get(f"{base}/models", headers=headers)
        resp.raise_for_status()
        data = resp.json()
    return data.get("data", [])


async def chat(
    messages: list[dict],
    model: str = "auto",
    temperature: float = 0.7,
    max_tokens: int = 4096,
    provider_slug: str | None = None,
) -> tuple[str, dict]:
    """非流式聊天 → (content, usage_dict)"""
    cfg = await _resolve_config(provider_slug)
    base = cfg["base_url"].rstrip("/")
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
        **cfg.get("extra_headers", {}),
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    async with httpx.AsyncClient(timeout=OAI_TIMEOUT) as client:
        resp = await client.post(f"{base}/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    content = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return content, usage


async def chat_stream(
    messages: list[dict],
    model: str = "auto",
    temperature: float = 0.7,
    max_tokens: int = 4096,
    provider_slug: str | None = None,
) -> AsyncIterator[str]:
    """流式聊天 - 返回 SSE 行，最后一条 [DONE] 之前的 data 行包含 usage 信息"""
    cfg = await _resolve_config(provider_slug)
    base = cfg["base_url"].rstrip("/")
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
        **cfg.get("extra_headers", {}),
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    try:
        async with httpx.AsyncClient(timeout=OAI_TIMEOUT) as client:
            async with client.stream("POST", f"{base}/chat/completions", json=payload, headers=headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip() or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    reasoning = delta.get("reasoning_content", "") or delta.get("thinking", "")
                    if reasoning:
                        yield f"data: {json.dumps({'content': reasoning, 'thinking': True})}\n\n"
                    if content:
                        yield f"data: {json.dumps({'content': content})}\n\n"
    except httpx.ConnectError:
        yield f"data: {json.dumps({'error': 'API 服务未运行'})}\n\n"
        yield "data: [DONE]\n\n"
    except Exception as e:
        logger.error(f"流式聊天失败: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"
