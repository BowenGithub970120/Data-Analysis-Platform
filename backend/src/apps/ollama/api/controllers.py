"""Ollama AI 聊天 API 控制器"""

import json
import logging
from collections.abc import AsyncIterator

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from .schemas import ChatRequest, ChatResponse, ModelActionRequest, ModelInfo, ModelsResponse

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/ollama", tags=["Ollama"], dependencies=[Depends(get_current_user)])

OLLAMA_BASE = "http://127.0.0.1:11434"
OLLAMA_TIMEOUT = httpx.Timeout(10.0, read=120.0)


def _log_usage_sync(
    provider_slug: str,
    provider_name: str,
    model: str,
    request_type: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: int,
    status: str = "success",
    error_msg: str = "",
) -> None:
    """同步写入使用日志（从异步端点调用无问题 — SQLite WAL 模式支持）"""
    try:
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.llm_usage_log import LLMUsageLog

        db = SessionLocal()
        try:
            log = LLMUsageLog(
                provider_slug=provider_slug,
                provider_name=provider_name,
                model=model,
                request_type=request_type,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
                status=status,
                error_msg=error_msg,
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            db.add(log)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("Unexpected error in controllers")

        logger.warning("写入使用日志失败", exc_info=True)


def _clean_model(name: str) -> str:
    """去除 ollama/ 前缀（兼容前端可能漏带的）"""
    return name.replace("ollama/", "", 1)


# ─────────────────────────────────────────────
# 模型列表
# ─────────────────────────────────────────────


@router.get("/models", response_model=ModelsResponse, summary="获取已安装模型列表")
async def list_models():
    """查询本地 Ollama 已安装的模型"""
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.get(f"{OLLAMA_BASE}/api/tags")
            resp.raise_for_status()
            data = resp.json()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行，请检查 localhost:11434")
    except Exception as e:
        logger.error(f"获取模型列表失败: {e}")
        raise HTTPException(status_code=502, detail=f"Ollama 通信失败: {e}")

    models = [
        ModelInfo(
            name=m["name"],
            size=m.get("size", 0),
            modified_at=m.get("modified_at", ""),
        )
        for m in data.get("models", [])
    ]

    return ModelsResponse(models=models, active_model="")


# ─────────────────────────────────────────────
# 非流式聊天
# ─────────────────────────────────────────────


@router.post("/chat", response_model=ChatResponse, summary="发送聊天消息（非流式）")
@require_perm_async("ollama:api:chat")
async def chat(req: ChatRequest):
    """调用 Ollama 聊天 API，非流式模式"""
    start_ts = datetime.now(timezone.utc)
    try:
        content, prompt_tokens, completion_tokens = await _call_ollama_non_stream(req)
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行")
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(
                status_code=404, detail=f"模型 '{req.model}' 未安装，请通过 ollama pull {req.model} 下载"
            )
        raise HTTPException(status_code=502, detail=f"AI 调用失败: {e}")
    except Exception as e:
        logger.error(f"Ollama 聊天失败: {e}")
        raise HTTPException(status_code=502, detail=f"AI 调用失败: {e}")

    latency_ms = int((datetime.now(timezone.utc) - start_ts).total_seconds() * 1000)
    _log_usage_sync(
        "ollama", "Ollama 本地", _clean_model(req.model), "chat", prompt_tokens, completion_tokens, latency_ms
    )

    return ChatResponse(
        content=content, model=req.model, promptTokens=prompt_tokens, completionTokens=completion_tokens
    )


async def _call_ollama_non_stream(req: ChatRequest) -> tuple[str, int, int]:
    """非流式调用 Ollama，累积完整响应。返回 (content, prompt_tokens, completion_tokens)。"""
    model = _clean_model(req.model)
    payload = {
        "model": model,
        "messages": [{"role": m.role, "content": m.content} for m in req.messages],
        "stream": False,
        "keep_alive": "0m",
        "options": {
            "temperature": req.temperature,
            "num_predict": req.max_tokens,
        },
    }
    if req.think is not None:
        payload["think"] = req.think

    async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
        resp = await client.post(f"{OLLAMA_BASE}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()

    content = data.get("message", {}).get("content", "") or data.get("message", {}).get("thinking", "")
    prompt_tokens = data.get("prompt_eval_count", 0)
    completion_tokens = data.get("eval_count", 0)
    return content, prompt_tokens, completion_tokens


# ─────────────────────────────────────────────
# 流式聊天 (SSE)
# ─────────────────────────────────────────────


@router.post("/chat/stream", summary="发送聊天消息（SSE 流式）")
@require_perm_async("ollama:api:chat")
async def chat_stream(req: ChatRequest):
    """调用 Ollama 聊天 API，返回 SSE 流（含 token 统计自动记录）"""
    token_info: dict[str, int] = {}
    start_ts = datetime.now(timezone.utc)
    model = _clean_model(req.model)

    async def _stream_with_logging():
        async for chunk in _stream_ollama(req, token_info=token_info):
            yield chunk
        # 流结束后记录使用量
        latency_ms = int((datetime.now(timezone.utc) - start_ts).total_seconds() * 1000)
        _log_usage_sync(
            "ollama",
            "Ollama 本地",
            model,
            "stream",
            token_info.get("prompt", 0),
            token_info.get("completion", 0),
            latency_ms,
        )

    return StreamingResponse(
        _stream_with_logging(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_ollama(
    req: ChatRequest,
    keep_alive: str = "0m",
    token_info: dict[str, int] | None = None,
) -> AsyncIterator[str]:
    """流式调用 Ollama，逐块产出 SSE。

    keep_alive: 推理完后的驻留时间，默认 "0m"（立即卸载释放内存）。
    token_info: 传入空 dict，完成后会填入 {"prompt": ..., "completion": ...}。
    """
    model = _clean_model(req.model)  # 兼容前端可能漏带的 ollama/ 前缀
    payload = {
        "model": model,
        "messages": [{"role": m.role, "content": m.content} for m in req.messages],
        "stream": True,
        "keep_alive": keep_alive,
        "options": {
            "temperature": req.temperature,
            "num_predict": req.max_tokens,
        },
    }
    if req.think is not None:
        payload["think"] = req.think

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            async with client.stream("POST", f"{OLLAMA_BASE}/api/chat", json=payload) as resp:
                if resp.status_code == 404:
                    yield f"data: {json.dumps({'error': f'模型 {model} 调用失败(404)，请检查 ollama pull {model}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if chunk.get("done"):
                        # 捕获 token 统计
                        if token_info is not None:
                            token_info["prompt"] = chunk.get("prompt_eval_count", 0)
                            token_info["completion"] = chunk.get("eval_count", 0)
                        yield "data: [DONE]\n\n"
                        break

                    msg = chunk.get("message", {})

                    # 推理模型(deepseek-r1等)的思考过程
                    thinking = msg.get("thinking", "")
                    if thinking:
                        yield f"data: {json.dumps({'content': thinking, 'thinking': True})}\n\n"

                    content = msg.get("content", "")
                    if content:
                        yield f"data: {json.dumps({'content': content})}\n\n"
    except httpx.ConnectError:
        yield f"data: {json.dumps({'error': 'Ollama 服务未运行'})}\n\n"
        yield "data: [DONE]\n\n"
    except Exception as e:
        logger.error(f"流式聊天失败 (model={req.model}): {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"


# ─────────────────────────────────────────────
# 网络搜索增强聊天
# ─────────────────────────────────────────────


@router.post("/chat/search", response_model=ChatResponse, summary="带网络搜索的聊天")
@require_perm_async("ollama:api:chat")
async def chat_with_search(req: ChatRequest):
    """先搜索网络，将搜索结果注入上下文后调用 AI"""
    search_results_text = ""
    if req.enable_search:
        try:
            search_results_text = await _web_search(req.messages[-1].content if req.messages else "")
        except Exception as e:
            logger.warning(f"网络搜索失败，回退到普通聊天: {e}")

    # 构建增强 prompt：将搜索结果作为系统消息注入
    if search_results_text:
        enhanced_messages = [
            {
                "role": "system",
                "content": f"以下是网络搜索结果，请基于这些信息回答用户问题：\n\n{search_results_text}\n\n请基于以上搜索结果回答，如果搜索结果不相关请如实告知。",
            }
        ] + [{"role": m.role, "content": m.content} for m in req.messages]
    else:
        enhanced_messages = [{"role": m.role, "content": m.content} for m in req.messages]

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            body = {
                "model": _clean_model(req.model),
                "messages": enhanced_messages,
                "stream": False,
                "keep_alive": "0m",
                "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
            }
            if req.think is not None:
                body["think"] = req.think
            resp = await client.post(f"{OLLAMA_BASE}/api/chat", json=body)
            resp.raise_for_status()
            data = resp.json()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行")
    except Exception as e:
        logger.error(f"搜索增强聊天失败: {e}")
        raise HTTPException(status_code=502, detail=f"AI 调用失败: {e}")

    return ChatResponse(
        content=data.get("message", {}).get("content", ""),
        model=req.model,
        promptTokens=data.get("prompt_eval_count", 0),
        completionTokens=data.get("eval_count", 0),
    )


# ─────────────────────────────────────────────
# RAG 项目数据增强聊天
# ─────────────────────────────────────────────


@router.post("/chat/rag", response_model=ChatResponse, summary="RAG 项目数据增强聊天")
@require_perm_async("ollama:api:chat")
async def chat_with_rag(req: ChatRequest):
    """先检索项目文档/数据库 Schema，将上下文注入后调用 AI"""
    try:
        from backend.src.apps.ollama.doc_index import build_enhanced_context

        context = build_enhanced_context(req.messages[-1].content if req.messages else "")
    except Exception as e:
        logger.warning(f"RAG 检索失败，回退到普通聊天: {e}")
        context = ""

    if context:
        system_msg = {
            "role": "system",
            "content": (
                "你是 ART 数据分析平台的 AI 助手。以下是项目相关上下文：\n\n"
                + context
                + "\n\n请基于以上项目文档和数据库信息回答用户问题。如果上下文不足以回答，请如实告知并建议查阅哪些文档。"
            ),
        }
        enhanced_messages = [system_msg] + [{"role": m.role, "content": m.content} for m in req.messages]
    else:
        enhanced_messages = [{"role": m.role, "content": m.content} for m in req.messages]

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            body = {
                "model": _clean_model(req.model),
                "messages": enhanced_messages,
                "stream": False,
                "keep_alive": "0m",
                "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
            }
            if req.think is not None:
                body["think"] = req.think
            resp = await client.post(f"{OLLAMA_BASE}/api/chat", json=body)
            resp.raise_for_status()
            data = resp.json()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行")
    except Exception as e:
        logger.error(f"RAG 聊天失败: {e}")
        raise HTTPException(status_code=502, detail=f"AI 调用失败: {e}")

    return ChatResponse(
        content=data.get("message", {}).get("content", ""),
        model=req.model,
    )


@router.post("/chat/rag/stream", summary="RAG 增强流式聊天")
@require_perm_async("ollama:api:chat")
async def chat_with_rag_stream(req: ChatRequest):
    """RAG 检索 + 流式返回"""
    try:
        from backend.src.apps.ollama.doc_index import build_enhanced_context

        context = build_enhanced_context(req.messages[-1].content if req.messages else "")
    except Exception as e:
        logger.warning(f"RAG 检索失败: {e}")
        context = ""

    if context:
        system_msg = {
            "role": "system",
            "content": f"你是 ART 数据分析平台的 AI 助手。以下是项目相关上下文：\n\n{context}\n\n请基于以上信息回答。",
        }
        enhanced = [system_msg] + [{"role": m.role, "content": m.content} for m in req.messages]
    else:
        enhanced = [{"role": m.role, "content": m.content} for m in req.messages]

    req_copy = ChatRequest(
        messages=[ChatMessage(role=m["role"], content=m["content"]) for m in enhanced],
        model=req.model,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        stream=True,
    )
    return StreamingResponse(
        _stream_ollama(req_copy),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


async def _web_search(query: str) -> str:
    """执行网络搜索，返回文本摘要

    优先使用 DuckDuckGo Instant Answer API（免费、无需 Key）。
    """
    if not query.strip():
        return ""

    # DuckDuckGo Instant Answer API
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.duckduckgo.com",
                params={
                    "q": query,
                    "format": "json",
                    "no_html": 1,
                    "skip_disambig": 1,
                },
                headers={"User-Agent": "ART-Data-Platform/1.0"},
            )
            resp.raise_for_status()
            data = resp.json()

        parts: list[str] = []

        # Abstract
        abstract = data.get("Abstract", "").strip()
        if abstract:
            parts.append(f"摘要：{abstract}")
            source = data.get("AbstractURL", "")
            if source:
                parts.append(f"来源：{source}")

        # Related topics
        related = data.get("RelatedTopics", [])
        for topic in related[:5]:
            if isinstance(topic, dict) and topic.get("Text"):
                parts.append(f"- {topic['Text']}")

        # Answer
        answer = data.get("Answer", "").strip()
        if answer:
            parts.append(f"答案：{answer}")

        if not parts:
            return f"未找到与「{query}」相关的搜索结果"

        return "\n".join(parts)

    except Exception:
        logger.exception("Unexpected error in controllers")

        return ""  # 搜索失败时静默回退


# ─────────────────────────────────────────────
# 模型内存管理（预加载 / 卸载）
# ─────────────────────────────────────────────


@router.post("/model/preload", summary="预加载模型到内存（keep_alive=3m）")
@require_perm_async("ollama:api:preload")
async def preload_model(req: ModelActionRequest):
    """发送空请求将模型加载到内存，3 分钟 idle 后自动卸载。
    用于用户切换模型时预热，减少首条消息等待时间。"""
    name = _clean_model(req.model)
    if not name:
        raise HTTPException(status_code=400, detail="model 参数必填")

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.post(
                f"{OLLAMA_BASE}/api/generate",
                json={"model": name, "prompt": "", "keep_alive": "3m", "stream": False},
            )
            resp.raise_for_status()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行")
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail=f"模型 '{name}' 未安装，请 ollama pull {name}")
        raise HTTPException(status_code=502, detail=f"预加载失败: {e}")
    except Exception as e:
        logger.error(f"预加载模型失败 (model={name}): {e}")
        raise HTTPException(status_code=502, detail=f"预加载失败: {e}")

    return {"status": "preloaded", "model": name}


@router.post("/model/unload", summary="立即卸载模型释放内存（keep_alive=0）")
@require_perm_async("ollama:api:unload")
async def unload_model(req: ModelActionRequest):
    """发送 keep_alive=0 请求立即卸载模型，释放 GPU/CPU 内存。"""
    name = _clean_model(req.model)
    if not name:
        raise HTTPException(status_code=400, detail="model 参数必填")

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.post(
                f"{OLLAMA_BASE}/api/generate",
                json={"model": name, "prompt": "", "keep_alive": 0, "stream": False},
            )
            resp.raise_for_status()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Ollama 服务未运行")
    except Exception as e:
        # 模型可能已经不在内存中，卸载失败不算错误
        logger.warning(f"卸载模型失败 (model={name}): {e}")

    return {"status": "unloaded", "model": name}


# ─────────────────────────────────────────────
# OpenAI 兼容 API 代理（Antigravity Tools）
# ─────────────────────────────────────────────


@router.get("/openai/models", summary="获取 OpenAI 兼容 API 模型列表")
async def list_openai_models():
    """查询 Antigravity Tools 可用的云端模型"""
    try:
        from .openai_proxy import list_models as _list

        models = await _list()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Antigravity API 服务未运行 (127.0.0.1:8010)")
    except Exception as e:
        logger.error(f"获取 OpenAI 模型列表失败: {e}")
        raise HTTPException(status_code=502, detail=f"API 通信失败: {e}")

    return {
        "models": [
            {"name": m["id"], "owned_by": m.get("owned_by", ""), "max_tokens": m.get("maxInputTokens", 0)}
            for m in models
        ]
    }


@router.post("/openai/chat", response_model=ChatResponse, summary="OpenAI 兼容非流式聊天")
@require_perm_async("ollama:api:openai")
async def openai_chat(req: ChatRequest):
    """调用 OpenAI 兼容 API 聊天（非流式）"""
    try:
        from .openai_proxy import chat as _chat

        msgs = [{"role": m.role, "content": m.content} for m in req.messages]
        content = await _chat(msgs, model=req.model, temperature=req.temperature, max_tokens=req.max_tokens)
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Antigravity API 服务未运行")
    except Exception as e:
        logger.error(f"OpenAI 聊天失败: {e}")
        raise HTTPException(status_code=502, detail=f"AI 调用失败: {e}")

    return ChatResponse(content=content, model=req.model)


@router.post("/openai/chat/stream", summary="OpenAI 兼容流式聊天")
@require_perm_async("ollama:api:openai")
async def openai_chat_stream(req: ChatRequest):
    """调用 OpenAI 兼容 API 流式聊天"""
    from .openai_proxy import chat_stream as _stream

    msgs = [{"role": m.role, "content": m.content} for m in req.messages]

    async def generate():
        async for chunk in _stream(msgs, model=req.model, temperature=req.temperature, max_tokens=req.max_tokens):
            yield chunk

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


# ─────────────────────────────────────────────
# 统一模型列表（Ollama + OpenAI 合并）
# ─────────────────────────────────────────────


@router.get("/models/all", summary="获取所有可用模型（Ollama + OpenAI）")
async def list_all_models():
    """合并 Ollama 本地模型和 OpenAI 云端模型"""
    ollama_models: list[ModelInfo] = []
    openai_models: list[dict] = []

    # Ollama
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.get(f"{OLLAMA_BASE}/api/tags")
            resp.raise_for_status()
            data = resp.json()
        ollama_models = [
            ModelInfo(
                name=f"ollama/{m['name']}",
                size=m.get("size", 0),
                modified_at=m.get("modified_at", ""),
            )
            for m in data.get("models", [])
        ]
    except Exception:
        logger.exception("Unexpected error in controllers")

        pass

    # OpenAI
    try:
        from .openai_proxy import list_models as _list

        raw = await _list()
        openai_models = raw
    except Exception:
        logger.exception("Unexpected error in controllers")

        pass

    return {
        "ollama": [m.model_dump(by_alias=False) for m in ollama_models],
        "openai": [
            {"name": m["id"], "owned_by": m.get("owned_by", ""), "max_tokens": m.get("maxInputTokens", 0)}
            for m in openai_models
        ],
    }
