"""LLM 统一聊天路由（流式 + 非流式）

架构：API → Application(Query Handler) → Domain → Infrastructure
Provider 配置查找通过 Application 层，不直接接触 DB。
"""

import json as _json
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.src.apps import ROUTER_PREFIX
from backend.src.db.engine import get_db
from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.queries import ListProvidersQuery
from ..application.query_handlers import ProviderQueryHandler
from ..infrastructure.repositories import SQLProviderRepository
from ._shared import _api_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/llm", tags=["LLM Providers"], dependencies=[Depends(get_current_user)])


def _get_enabled_provider_by_slug(db: Session, slug: str):
    """通过 Application Query Handler 查找已启用的 Provider

    替代直接 DB 查询，保持架构分层正确。
    返回 (provider_domain_obj, api_key_plain) 或 (None, "")
    """
    repo = SQLProviderRepository(db)
    query_handler = ProviderQueryHandler(repo)
    providers = query_handler.handle_list(ListProvidersQuery(enabled_only=True))
    for p in providers:
        if p.slug == slug:
            api_key = decrypt_api_key(p.api_key_encrypted or "")
            if api_key == _DECRYPT_FAILED_MSG:
                api_key = ""
                logger.warning(f"Provider '{p.name}' chat API Key 解密失败")
            return p, api_key
    return None, ""


class UnifiedChatRequest(BaseModel):
    messages: list[dict]
    stream: bool = True
    temperature: float = 0.7
    max_tokens: int = 4096
    think: bool | None = None
    enable_search: bool = False
    enable_rag: bool = False
    provider_slug: str = ""
    model: str = ""


@router.post("/chat/stream", summary="统一流式聊天（自动路由到对应 Provider）")
@require_perm_async("llm_settings:api:unified")
async def unified_chat_stream(req: UnifiedChatRequest, db: Session = Depends(get_db)):
    """根据 provider_slug 查配置，自动路由到 Ollama/OpenAI/Anthropic"""

    p, api_key = _get_enabled_provider_by_slug(db, req.provider_slug)

    if not p:

        async def _err():
            yield f"data: {_json.dumps({'error': f'Provider {req.provider_slug} 不存在或未启用'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    base = p.base_url.rstrip("/")

    if p.provider_type != "ollama" and not api_key:

        async def _err():
            yield f"data: {_json.dumps({'error': '该 Provider 未配置 API Key（可能加密密钥已更换，需重新输入）'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    if p.provider_type == "ollama":
        return await _ollama_stream(base, req)
    elif p.provider_type == "openai_compat":
        extra_headers_str = _json.dumps(p.extra_headers) if p.extra_headers else ""
        return await _openai_compat_stream(base, req, api_key, extra_headers_str)
    else:

        async def _err():
            yield f"data: {_json.dumps({'error': f'不支持的协议类型: {p.provider_type}'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")


async def _ollama_stream(base: str, req: UnifiedChatRequest):
    """直接调 Ollama"""
    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": True,
        "keep_alive": "0m",
        "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
    }
    if req.think is not None:
        payload["think"] = req.think

    async def _generate():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=120.0)) as client:
                async with client.stream("POST", f"{base}/api/chat", json=payload) as resp:
                    if resp.status_code != 200:
                        yield f"data: {_json.dumps({'error': f'Ollama 返回 {resp.status_code}'})}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = _json.loads(line)
                        except _json.JSONDecodeError:
                            continue
                        if chunk.get("done"):
                            yield "data: [DONE]\n\n"
                            break
                        msg = chunk.get("message", {})
                        thinking = msg.get("thinking", "")
                        if thinking:
                            yield f"data: {_json.dumps({'content': thinking, 'thinking': True})}\n\n"
                        content = msg.get("content", "")
                        if content:
                            yield f"data: {_json.dumps({'content': content})}\n\n"
        except Exception as e:
            yield f"data: {_json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(_generate(), media_type="text/event-stream")


async def _openai_compat_stream(base: str, req: UnifiedChatRequest, api_key: str, extra_headers_str: str = ""):
    """OpenAI 兼容流式"""
    if not api_key:

        async def _err():
            yield f"data: {_json.dumps({'error': 'API Key 未配置，请在大模型API设置中填写'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers_str:
        try:
            headers.update(_json.loads(extra_headers_str))
        except Exception:
            pass

    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": True,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
    }
    endpoint_url = _api_url(base, "chat/completions")

    async def _generate():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, read=120.0)) as client:
                async with client.stream("POST", endpoint_url, json=payload, headers=headers) as resp:
                    if resp.status_code != 200:
                        detail = (
                            f"API 返回 {resp.status_code}，请求地址: {endpoint_url}，model='{req.model}'，base='{base}'"
                        )
                        if resp.status_code == 404:
                            detail += "（可能 Base URL 或模型路径不正确；火山引擎 Ark 需使用 Endpoint ID 而非模型名）"
                        yield f"data: {_json.dumps({'error': detail})}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for line in resp.aiter_lines():
                        if not line.strip() or not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            yield "data: [DONE]\n\n"
                            break
                        try:
                            chunk = _json.loads(data_str)
                        except _json.JSONDecodeError:
                            continue
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        reasoning = delta.get("reasoning_content", "") or delta.get("thinking", "")
                        if reasoning:
                            yield f"data: {_json.dumps({'content': reasoning, 'thinking': True})}\n\n"
                        if content:
                            yield f"data: {_json.dumps({'content': content})}\n\n"
        except Exception as e:
            yield f"data: {_json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(_generate(), media_type="text/event-stream")


@router.post("/chat", summary="统一非流式聊天")
@require_perm_async("llm_settings:api:unified")
async def unified_chat(req: UnifiedChatRequest, db: Session = Depends(get_db)):
    """非流式统一路由"""
    p, api_key = _get_enabled_provider_by_slug(db, req.provider_slug)

    if not p:
        raise HTTPException(status_code=400, detail=f"Provider {req.provider_slug} 不存在或未启用")

    base = p.base_url.rstrip("/")

    if p.provider_type != "ollama" and not api_key:
        raise HTTPException(status_code=400, detail="该 Provider 未配置 API Key（可能加密密钥已更换，需重新输入）")

    if p.provider_type == "ollama":
        payload = {
            "model": req.model,
            "messages": req.messages,
            "stream": False,
            "keep_alive": "0m",
            "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=120.0)) as client:
            resp = await client.post(f"{base}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data.get("message", {}).get("content", "") or data.get("message", {}).get("thinking", "")
        return {
            "content": content,
            "model": req.model,
            "promptTokens": data.get("prompt_eval_count", 0),
            "completionTokens": data.get("eval_count", 0),
        }

    # OpenAI 兼容
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": False,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
    }
    endpoint_url = _api_url(base, "chat/completions")
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, read=120.0)) as client:
        resp = await client.post(endpoint_url, json=payload, headers=headers)
        if resp.status_code == 404:
            raise HTTPException(
                status_code=502,
                detail=(
                    f"上游 API 返回 404，请求地址: {endpoint_url}，model='{req.model}'，base='{base}'"
                    "（可能 Base URL 或模型路径不正确；火山引擎 Ark 需使用 Endpoint ID 而非模型名）"
                ),
            )
        resp.raise_for_status()
        data = resp.json()
    content = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return {
        "content": content,
        "model": req.model,
        "promptTokens": usage.get("prompt_tokens", 0),
        "completionTokens": usage.get("completion_tokens", 0),
    }
