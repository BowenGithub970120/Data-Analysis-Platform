"""
AI 内容分类器 — 云端免费 API

支持引擎（按优先级）：
  1. Gemini Flash  — 每天免费 1500 次，多语言强
  2. Groq          — 每天免费 14400 次，速度极快
  3. SiliconFlow   — 国内直连，中文最强，注册送额度

设计原则：
  - 仅在关键词规则评分不足时才调用，节省额度
  - 每次只发标题（约 20-50 token），成本极低
  - 失败自动降级，不阻塞爬虫
  - 结果缓存到内存（进程级），相同标题不重复调用

配置（.env 文件或环境变量）：
  AI_CLASSIFIER_ENABLED=true
  AI_CLASSIFIER_ENGINE=gemini        # gemini / groq / siliconflow
  GEMINI_API_KEY=your_key
  GROQ_API_KEY=your_key
  SILICONFLOW_API_KEY=your_key
"""

import json
import logging
import threading

from backend.src.shared.core.ssrf import guard_request

logger = logging.getLogger(__name__)

# ── 进程级缓存（标题 -> 结果），避免重复调用 ──
_cache: dict = {}
_cache_lock = threading.Lock()
_CACHE_MAX = 2000  # 最多缓存 2000 条

# 用于判断的 Prompt（结构化输出，稳定可靠）
_SYSTEM_PROMPT = """你是一个专业的农业资讯分类助手。
判断给定标题是否与以下任一主题相关：
牛肉/羊肉/畜牧业、肉类进出口贸易、活牛交易、屠宰加工、牧场养殖、
饲料、动物疫病、肉类市场价格行情、农业政策法规、USDA/FAO等农业机构报告。

只返回 JSON，不要其他任何内容：
{"relevant": true或false, "category": "分类名称", "confidence": 0到1的数字}

category 从以下选择：牛肉/畜牧业新闻、市场价格行情、进出口贸易、政策法规、
养殖技术、疫病防控、行业报告、完全不相关"""


def is_enabled() -> bool:
    """检查 AI 分类是否已启用且配置了有效 Key"""
    try:
        from backend.src.apps.beef_crawler.config import (
            AI_CLASSIFIER_ENABLED,
            AI_CLASSIFIER_ENGINE,
            GEMINI_API_KEY,
            GROQ_API_KEY,
            SILICONFLOW_API_KEY,
        )

        if not AI_CLASSIFIER_ENABLED:
            return False
        engine = AI_CLASSIFIER_ENGINE
        if engine == "gemini" and GEMINI_API_KEY:
            return True
        if engine == "groq" and GROQ_API_KEY:
            return True
        if engine == "siliconflow" and SILICONFLOW_API_KEY:
            return True
        # 任意引擎有 Key 也可用
        return bool(GEMINI_API_KEY or GROQ_API_KEY or SILICONFLOW_API_KEY)
    except Exception as _exc:
        logger.exception("Suppressed error in ai_classifier")
        return False


def classify_title(title: str) -> dict:
    """
    判断标题是否与牛肉产业链相关。

    Returns:
        {
            "relevant": bool,
            "category": str,
            "confidence": float,  # 0-1
            "engine": str,        # 使用的引擎
            "cached": bool
        }
    """
    if not title or len(title) < 5:
        return _default(False, "标题过短")

    title = title.strip()[:300]  # 截断，节省 token

    # 查缓存
    with _cache_lock:
        if title in _cache:
            result = dict(_cache[title])
            result["cached"] = True
            return result

    result = _call_with_fallback(title)

    # 写缓存（限制大小）
    with _cache_lock:
        if len(_cache) >= _CACHE_MAX:
            # 删除最老的 200 条
            keys = list(_cache.keys())[:200]
            for k in keys:
                _cache.pop(k, None)
        _cache[title] = result

    return result


def get_engine_status() -> dict:
    """返回各引擎的配置状态（供 Web 端显示）"""
    try:
        from backend.src.apps.beef_crawler.config import (
            AI_CLASSIFIER_ENABLED,
            AI_CLASSIFIER_ENGINE,
            GEMINI_API_KEY,
            GROQ_API_KEY,
            SILICONFLOW_API_KEY,
        )

        return {
            "enabled": AI_CLASSIFIER_ENABLED,
            "engine": AI_CLASSIFIER_ENGINE,
            "gemini": bool(GEMINI_API_KEY),
            "groq": bool(GROQ_API_KEY),
            "siliconflow": bool(SILICONFLOW_API_KEY),
            "any_configured": bool(GEMINI_API_KEY or GROQ_API_KEY or SILICONFLOW_API_KEY),
        }
    except Exception as _exc:
        logger.exception("Suppressed error in ai_classifier")
        return {
            "enabled": False,
            "engine": "",
            "gemini": False,
            "groq": False,
            "siliconflow": False,
            "any_configured": False,
        }


# ── 内部：带降级的调用链 ────────────────────────


def _call_with_fallback(title: str) -> dict:
    """按优先级尝试各引擎，全部失败则返回不确定结果"""
    try:
        from backend.src.apps.beef_crawler.config import (
            AI_CLASSIFIER_ENGINE,
            GEMINI_API_KEY,
            GROQ_API_KEY,
            SILICONFLOW_API_KEY,
        )
    except Exception as _exc:
        logger.exception("Suppressed error in ai_classifier")
        return _default(None, "配置读取失败")

    # 引擎优先级：首选配置的引擎，然后尝试其他有 Key 的
    engine_order = [AI_CLASSIFIER_ENGINE]
    for e in ["gemini", "groq", "siliconflow"]:
        if e not in engine_order:
            engine_order.append(e)

    key_map = {
        "gemini": GEMINI_API_KEY,
        "groq": GROQ_API_KEY,
        "siliconflow": SILICONFLOW_API_KEY,
    }
    caller_map = {
        "gemini": _call_gemini,
        "groq": _call_groq,
        "siliconflow": _call_siliconflow,
    }

    for engine in engine_order:
        if not key_map.get(engine):
            continue
        try:
            result = caller_map[engine](title, key_map[engine])
            if result is not None:
                result["engine"] = engine
                result["cached"] = False
                return result
        except Exception as e:
            logger.warning(f"[AI分类][{engine}] 调用失败: {e}")

    logger.debug(f"[AI分类] 所有引擎失败，返回不确定: {title[:50]}")
    return _default(None, "all_failed")


def _parse_response(text: str) -> dict | None:
    """从模型输出中提取 JSON"""
    text = text.strip()
    # 提取 JSON 块
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        obj = json.loads(text[start : end + 1])
        relevant = obj.get("relevant")
        if relevant is None:
            return None
        return {
            "relevant": bool(relevant),
            "category": str(obj.get("category", "")),
            "confidence": float(obj.get("confidence", 0.8)),
        }
    except Exception as _exc:
        logger.exception("Suppressed error in ai_classifier")
        return None


def _default(relevant, category: str) -> dict:
    return {
        "relevant": relevant,
        "category": category,
        "confidence": 0.0,
        "engine": "none",
        "cached": False,
    }


# ── Gemini Flash ─────────────────────────────────


def _call_gemini(title: str, api_key: str) -> dict | None:
    """
    Google Gemini 1.5 Flash API
    免费：每天 1500 次，每分钟 15 次
    文档：https://ai.google.dev/
    """
    import urllib.error
    import urllib.request

    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash-latest:generateContent"
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": f"{_SYSTEM_PROMPT}\n\n标题：{title}"}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 80,
                "responseMimeType": "application/json",
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(guard_request(req), timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return _parse_response(text)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        logger.warning(f"[Gemini] HTTP {e.code}: {body[:200]}")
        return None
    except Exception as e:
        logger.warning(f"[Gemini] 异常: {e}")
        return None


# ── Groq ─────────────────────────────────────────


def _call_groq(title: str, api_key: str) -> dict | None:
    """
    Groq API (Llama-3.1-8b-instant)
    免费：每天 14400 次，每分钟 30 次
    文档：https://console.groq.com/docs/openai
    """
    import urllib.error
    import urllib.request

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = json.dumps(
        {
            "model": "llama-3.1-8b-instant",
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": f"标题：{title}"},
            ],
            "temperature": 0,
            "max_tokens": 80,
            "response_format": {"type": "json_object"},
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(guard_request(req), timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"]
        return _parse_response(text)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        logger.warning(f"[Groq] HTTP {e.code}: {body[:200]}")
        return None
    except Exception as e:
        logger.warning(f"[Groq] 异常: {e}")
        return None


# ── SiliconFlow ──────────────────────────────────


def _call_siliconflow(title: str, api_key: str) -> dict | None:
    """
    SiliconFlow API (Qwen2.5-7B-Instruct)
    国内直连，注册送免费额度，极低成本
    文档：https://docs.siliconflow.cn/
    """
    import urllib.error
    import urllib.request

    url = "https://api.siliconflow.cn/v1/chat/completions"
    payload = json.dumps(
        {
            "model": "Qwen/Qwen2.5-7B-Instruct",
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": f"标题：{title}"},
            ],
            "temperature": 0,
            "max_tokens": 80,
            "response_format": {"type": "json_object"},
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(guard_request(req), timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"]
        return _parse_response(text)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        logger.warning(f"[SiliconFlow] HTTP {e.code}: {body[:200]}")
        return None
    except Exception as e:
        logger.warning(f"[SiliconFlow] 异常: {e}")
        return None
