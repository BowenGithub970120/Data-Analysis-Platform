"""
LLM 智能文章分类器 — SiliconFlow API (Qwen2.5-7B-Instruct)

职责：
  - classify_article(title, summary, source) → dict
  - 调用 SiliconFlow Chat Completions API
  - 判断文章是否与牛肉产业链相关
  - 处理 API 错误重试，超时 15s

使用方式：
  from backend.src.apps.beef_crawler.llm_classifier import classify_article

  result = classify_article("牛肉价格暴涨", "今日牛肉批发价...", "农业部")
  # → {"relevant": True, "reason": "...", "confidence": 0.95}
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

# ── API 配置 ────────────────────────────────────
try:
    from backend.src.apps.beef_crawler.config import SILICONFLOW_API_KEY as _API_KEY
except ImportError:
    import os

    _API_KEY: str = os.getenv("SILICONFLOW_API_KEY", "")
if not _API_KEY:
    raise RuntimeError("SILICONFLOW_API_KEY 未配置，请检查环境变量或 backend/.env.local")
_API_ENDPOINT: str = "https://api.siliconflow.cn/v1/chat/completions"
_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
_TIMEOUT: int = 15
_MAX_RETRIES: int = 2

# ── Prompt 设计 ─────────────────────────────────

_SYSTEM_PROMPT: str = """你是一个专业的农业资讯分类助手，专门判断文章是否与「牛肉产业链及其上下游」相关。

## 相关范围（以下主题全部判定为相关）：
### 核心牛肉产业
- 活牛养殖、肉牛育肥、牧场管理、牛品种选育、种牛拍卖/比赛
- 牛肉加工、屠宰、分割、冷链
- 牛肉贸易（进出口、国际贸易政策、关税）
- 牛肉价格、批发市场行情、期货
- 牛肉消费趋势、餐饮、零售

### 饲料与投入品（上游）
- 饲料原料：玉米、大豆、豆粕、菜粕、牧草、苜蓿、谷物、粮食、粕类
- 饲料添加剂、兽药、疫苗、停药期
- 化肥、农药、农机（饲料作物种植）

### 畜牧疫病防控（交叉影响）
- 口蹄疫、牛瘟、疯牛病、非洲猪瘟、禽流感、螺旋虫、布鲁氏菌病等
- 任何畜牧相关疫病（即使标题未提及"牛"，疫病有交叉传播风险）

### 相关农牧行业（交叉影响）
- 奶牛养殖、乳制品（与肉牛产业交叉，奶牛淘汰后进入牛肉市场）
- 猪肉、禽类、水产养殖（饲料竞争、疫病交叉、市场替代关系）
- 羊毛、棉花（农牧业通用）

### 宏观与政策
- 畜牧政策法规、补贴、环保政策、农牧业通用政策
- USDA、FAO 等机构的农牧业报告、统计数据
- 大宗农产品进口（粮食、油脂油料、乳制品、肉类、食糖等）
- 天气/气候（影响牧场和饲料产量）
- 农牧业相关的贸易摩擦、反倾销、关税政策

## 不相关范围（只有以下明显非农牧内容才判定为不相关）：
- 纯广告、招聘启事、节日祝福
- 纯汇率表、股票大盘指数（非农产品相关个股）
- 宠物、娱乐八卦、社会新闻
- 化工产品（非农牧业）、IT/科技、房地产
- 石油、黄金、矿产、汽车

## 输出要求
只返回一行标准 JSON，不要任何其他内容，不要 markdown 代码块，不要注释。
JSON 的 key 只能用 relevant 和 reason 两个英文单词，reason 的值用中文。
必须严格遵循以下格式（这是唯一正确格式）：
{"relevant": true, "reason": "这篇文章讨论了巴西牛肉出口价格，属于牛肉贸易范畴"}
{"relevant": false, "reason": "文章内容为某公司招聘启事，与农牧业完全无关"}
注意：key 与 value 之间用英文冒号和逗号分隔，字符串用英文双引号包裹。"""

_USER_PROMPT_TEMPLATE: str = """请判断以下文章是否与牛肉产业链相关。

标题：{title}
摘要：{summary}
来源：{source}

请返回 JSON 判断结果。"""


# ── 公开 API ────────────────────────────────────


def classify_article(
    title: str,
    summary: str = "",
    source: str = "",
) -> dict[str, Any]:
    """
    判断文章是否与牛肉产业链相关。

    Args:
        title: 文章标题（必填）
        summary: 文章摘要/内容片段
        source: 文章来源

    Returns:
        {
            "relevant": bool,       # 是否相关
            "reason": str,          # 判断理由
            "confidence": float,    # 置信度 0.0-1.0
            "model": str,           # 使用的模型
            "raw_response": str,    # API 原始响应文本
        }
    """
    if not title or len(title.strip()) < 3:
        return {
            "relevant": False,
            "reason": "标题过短，无法判断",
            "confidence": 0.0,
            "model": _MODEL,
            "raw_response": "",
        }

    # 截断过长的输入，控制 token 消耗
    title = title.strip()[:200]
    summary = (summary or "").strip()[:500]
    source = (source or "").strip()[:100]

    user_content = _USER_PROMPT_TEMPLATE.format(
        title=title,
        summary=summary or "（无摘要）",
        source=source or "（未知来源）",
    )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    last_error: str = ""
    for attempt in range(1, _MAX_RETRIES + 2):  # 总共最多 3 次尝试
        try:
            raw_text = _call_api(messages)
            parsed = _parse_response(raw_text)
            if parsed is not None:
                parsed["model"] = _MODEL
                parsed["raw_response"] = raw_text
                return parsed
            # JSON 解析失败，重试
            last_error = f"JSON 解析失败 (attempt {attempt})"
            logger.warning("[LLM分类] %s, raw=%s", last_error, raw_text[:200])
        except Exception as e:
            last_error = str(e)
            logger.warning("[LLM分类] API 调用失败 (attempt %d): %s", attempt, e)

        if attempt <= _MAX_RETRIES:
            time.sleep(1.0)

    # 所有重试耗尽
    logger.error("[LLM分类] 所有重试耗尽: %s", last_error)
    return {
        "relevant": False,
        "reason": f"API 调用失败: {last_error}",
        "confidence": 0.0,
        "model": _MODEL,
        "raw_response": "",
    }


# ── 内部实现 ────────────────────────────────────


def _call_api(messages: list[dict[str, str]]) -> str:
    """
    调用 SiliconFlow Chat Completions API。

    Args:
        messages: 消息列表 [system, user]

    Returns:
        API 返回的 assistant 消息文本

    Raises:
        RuntimeError: API 调用失败
        ImportError: requests 未安装
    """
    try:
        import requests
    except ImportError:
        raise ImportError("requests 库未安装。请执行: pip install requests")

    payload: dict[str, Any] = {
        "model": _MODEL,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": 200,
        "stream": False,
        "stop": ["on on", "\n\n\n", "问题 问题"],  # 防止 Qwen 无限循环输出
    }

    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_API_KEY}",
    }

    try:
        resp = requests.post(
            guard_url(_API_ENDPOINT),
            json=payload,
            headers=headers,
            timeout=_TIMEOUT,
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(f"API 请求超时 ({_TIMEOUT}s)")
    except requests.exceptions.ConnectionError as e:
        raise RuntimeError(f"API 连接失败: {e}")

    if not resp.ok:
        detail = resp.text[:300]
        raise RuntimeError(f"API 返回 HTTP {resp.status_code}: {detail}")

    try:
        data: dict[str, Any] = resp.json()
    except json.JSONDecodeError:
        raise RuntimeError(f"API 返回非 JSON: {resp.text[:200]}")

    choices: list[dict[str, Any]] = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"API 返回无 choices: {json.dumps(data, ensure_ascii=False)[:300]}")

    message: dict[str, Any] = choices[0].get("message", {})
    content: str = message.get("content", "")
    if not content:
        raise RuntimeError("API 返回空 content")

    return content.strip()


def _parse_response(text: str) -> dict[str, Any] | None:
    """
    从模型输出中提取 JSON 判断结果。

    处理 Qwen2.5-7B 可能输出的格式变体：
      - 标准 JSON: {"relevant": true, "reason": "..."}
      - 缺逗号:    {"relevant": true "reason": "..."}
      - 中文 key:  {"relevant": true, "原因": "..."}
      - 重复值:    {"relevant": true true" ...
      - 双层括号:  {"{"relevant": true, ...}
      - 引号混乱:  {" " "relevant":: "true" ...}
      - 缺闭合 }:  {"relevant": true "reason": "...
      - 乱码后缀:  ...on on on on

    Args:
        text: 模型原始输出文本

    Returns:
        {"relevant": bool, "reason": str, "confidence": float} 或 None
    """
    import re

    text = text.strip()

    # 提取 JSON 块（处理可能的前后缀文本）
    start = text.find("{")
    end = text.rfind("}")

    # ── 情况 A：完全没有花括号 —— 模型可能直接输出裸值 ──
    if start == -1:
        return _parse_bare_output(text)

    # ── 情况 B：有 { 但没有 }，说明输出被截断 ──
    if start != -1 and end == -1:
        # 用正则提取 relevant 值，然后补全 JSON
        json_str = text[start:]
        # 先尝试修复 + 正则提取
        rel_match = re.search(
            r'"relevant"\s*:?\s*:?\s*,?\s*(true|false)',
            json_str,
            re.IGNORECASE,
        )
        if rel_match:
            relevant = rel_match.group(1).lower() == "true"
            reason_match = re.search(
                r'"(?:reason|原因)"\s*:?\s*:?\s*"([^"]*)"',
                json_str,
            )
            reason = reason_match.group(1) if reason_match else ""
            reason = _clean_reason(reason)
            logger.debug(
                "[LLM分类] 截断输出正则提取: relevant=%s, reason=%s",
                relevant,
                reason[:60],
            )
            return _build_result({"relevant": relevant, "reason": reason})

        # 兜底：只要看到 relevant:true 就判定相关
        if re.search(r'"relevant"\s*:?\s*:?\s*true', json_str, re.IGNORECASE):
            logger.warning("[LLM分类] 截断输出兜底判定为相关")
            return _build_result({"relevant": True, "reason": "（截断兜底）全文含 relevant:true"})

        # 极端情况：{"relevant", " ... → 没有布尔值，尝试从上下文推断
        # 如果 reason 中提到牛肉相关内容，保守判为相关
        if re.search(r"牛肉|活牛|肉牛|牛养殖|牛价|牛贸易|口蹄疫", json_str):
            logger.warning("[LLM分类] 截断输出含牛肉关键词，兜底判定相关")
            return _build_result({"relevant": True, "reason": "（截断兜底）含牛肉关键词"})

        logger.warning("[LLM分类] 输出被截断且无法提取: %s", json_str[:200])
        return None

    if start == -1 or end == -1 or end <= start:
        logger.warning("[LLM分类] 输出中未找到 JSON: %s", text[:200])
        return None

    json_str = text[start : end + 1]

    # ── 第一次尝试：标准 JSON 解析 ──
    try:
        obj: dict[str, Any] = json.loads(json_str)
        return _build_result(obj)
    except json.JSONDecodeError:
        pass

    # ── 第二次尝试：修复常见格式问题 ──
    fixed = _fix_malformed_json(json_str)
    if fixed != json_str:
        try:
            obj = json.loads(fixed)
            logger.debug("[LLM分类] JSON 修复后解析成功")
            return _build_result(obj)
        except json.JSONDecodeError:
            pass

    # ── 第三次尝试：正则提取 relevant 和 reason ──
    # 匹配 "relevant": true/false（含中文 key "原因" 变体，容忍各种格式损坏）
    rel_match = re.search(
        r'"relevant"\s*:?\s*:?\s*(true|false)',
        json_str,
        re.IGNORECASE,
    )
    if rel_match:
        relevant = rel_match.group(1).lower() == "true"
        # 匹配 "reason" 或 "原因": "..."（非贪婪，处理转义引号）
        reason_match = re.search(
            r'"(?:reason|原因)"\s*:?\s*:?\s*"([^"]*)"',
            json_str,
        )
        reason = reason_match.group(1) if reason_match else ""
        # 清理 reason 中的乱码片段
        reason = _clean_reason(reason)
        logger.debug(
            "[LLM分类] 正则提取成功: relevant=%s, reason=%s",
            relevant,
            reason[:60],
        )
        return _build_result({"relevant": relevant, "reason": reason})

    # ── 第四次尝试：在原始全文 text 中搜索 "relevant": true ──
    if re.search(r'"relevant"\s*:?\s*:?\s*true', text, re.IGNORECASE):
        logger.warning(
            "[LLM分类] 兜底判定为相关（全文含 relevant:true），raw=%s",
            text[:150],
        )
        return _build_result({"relevant": True, "reason": "（兜底判定）全文含 relevant:true"})

    logger.warning("[LLM分类] 所有解析方式均失败, raw=%s", json_str[:200])
    return None


def _clean_reason(reason: str) -> str:
    """清理 reason 字符串中的乱码片段。

    常见乱码模式：
      - 重复的 on on on on ...
      - nâ nâ nâ ...
      - 尾部无意义字符
    """
    import re

    # 移除重复的 "on on on on" 模式
    reason = re.sub(r"\b(on\s+){2,}on\b", "", reason, flags=re.IGNORECASE)
    # 移除 "nâ" 重复
    reason = re.sub(r"(nâ\s*)+", "", reason)
    # 移除尾部连续的不可读字符
    reason = re.sub(r"[\x00-\x1f\x7f-\x9f]+", "", reason)
    # 合并多余空格
    reason = re.sub(r"\s{2,}", " ", reason)

    return reason.strip()


def _parse_bare_output(text: str) -> dict[str, Any] | None:
    """处理模型完全不输出 JSON 花括号的情况。

    已知模式：
      - false "这篇文章讨论的是..."  → 直接以 true/false 开头
      - true "理由..."
      - 纯中文解释
    """
    import re

    text = text.strip()

    # 模式: 以 true/false 开头，后面跟引号包裹的理由
    m = re.match(r'(true|false)\s*["\u201c](.*?)["\u201d]?\s*$', text, re.IGNORECASE)
    if m:
        relevant = m.group(1).lower() == "true"
        reason = _clean_reason(m.group(2))
        logger.debug("[LLM分类] 裸输出解析: relevant=%s", relevant)
        return _build_result({"relevant": relevant, "reason": reason})

    # 模式: 以 true/false 开头，后面是自由文本
    m = re.match(r"(true|false)\s+(.+)$", text, re.IGNORECASE)
    if m:
        relevant = m.group(1).lower() == "true"
        reason = _clean_reason(m.group(2)[:100])
        logger.debug("[LLM分类] 裸输出解析(自由文本): relevant=%s", relevant)
        return _build_result({"relevant": relevant, "reason": reason})

    # 纯 true/false
    if text.lower() in ("true", "false"):
        return _build_result({"relevant": text.lower() == "true", "reason": ""})

    # 兜底：文本含"牛肉"、"牛"等关键词 → 保守判为相关
    beef_keywords = ["牛肉", "活牛", "肉牛", "牛养殖", "牛饲料", "牛价", "牛贸易", "口蹄疫", "疯牛病"]
    if any(kw in text for kw in beef_keywords):
        logger.warning("[LLM分类] 裸输出兜底判定相关（含牛肉关键词）: %s", text[:100])
        return _build_result({"relevant": True, "reason": "（兜底）含牛肉关键词"})

    logger.warning("[LLM分类] 裸输出无法解析: %s", text[:200])
    return None


def _fix_malformed_json(json_str: str) -> str:
    """修复 Qwen 模型常见的 JSON 格式问题。

    已知失败模式（按修复顺序）：
      1. 中文 key:  {"relevant": true, "原因": "..."}  → "原因" → "reason"
      2. key 前空格: {"relevant": false, " reason": "..."} → " reason" → "reason"
      3. 双冒号:    {"relevant":: true, ...} → 去掉多余冒号
      4. 引号空格:  {" " "relevant":: "true" ...} → 去掉多余引号
      5. 重复 true:  {"relevant": true true" ... → true true" → true,"
      6. 双层花括号: {"{"relevant": true, ...} → 去掉内层 {{
      7. 缺值:      {"relevant": " "reason" ...} → 提取 true/false
      8. 行尾乱码:   on on on on / nâ nâ 等 → 截断
    """
    import re

    fixed = json_str

    # 0. 先去掉内层多余花括号: {"{" → {"
    fixed = re.sub(r'\{\s*\{\s*"', '{"', fixed)

    # 1. 中文 key "原因" → "reason"
    fixed = fixed.replace('"原因"', '"reason"')

    # 2. key 前空格: " reason" → "reason"
    fixed = fixed.replace('" reason"', '"reason"')

    # 3. 双冒号: "relevant":: → "relevant":
    fixed = re.sub(r'"\s*::\s*', '": ', fixed)

    # 4. 多余引号-空格-引号模式: {" " "relevant" → {"relevant"
    #    以及: " " "true" → "true"
    fixed = re.sub(r'"\s+"\s*"', '"', fixed)

    # 5. 缺失的冒号后接引号: "relevant" " → "relevant": "
    fixed = re.sub(r'"relevant"\s+"', '"relevant": "', fixed)

    # 6. 重复 true/false: true true" → true," / false false" → false,"
    fixed = re.sub(r'(true|false)\s+\1\s*"', r'\1, "', fixed)
    # 变体: true"reason"（缺逗号和空格）→ true, "reason"
    fixed = re.sub(r'(true|false)"([a-zA-Z\u4e00-\u9fff])', r'\1, "\2', fixed)

    # 7. 双逗号: "," " → ", "
    fixed = fixed.replace('"," "', '", "')

    # 8. 布尔值后缺逗号: true "reason" → true, "reason"
    fixed = re.sub(r'(true|false)\s+"', r'\1, "', fixed)
    # 变体: true" → true, " (布尔值紧接引号)
    fixed = re.sub(r'(true|false)"([a-zA-Z\u4e00-\u9fff])', r'\1, "\2', fixed)

    # 9. } 后缺逗号: } "reason" → }, "reason"
    fixed = re.sub(r'}\s+"', r'}, "', fixed)

    # 10. ] 后缺逗号: ] "reason" → ], "reason"
    fixed = re.sub(r']\s+"', r'], "', fixed)

    # 11. 数字后缺逗号
    fixed = re.sub(r'(\d)\s+"', r'\1, "', fixed)

    # 12. "relevant": 后面不是 true/false 而是引号开头 → 尝试插入 true
    #     例: {"relevant": " "reason" → {"relevant": true, "reason"
    fixed = re.sub(
        r'"relevant"\s*:\s*""',
        '"relevant": true, "',
        fixed,
    )

    # 13. 移除行尾乱码：在最后一个 "} 之后的内容全部丢弃
    last_quote_brace = fixed.rfind('"}')
    if last_quote_brace != -1:
        after_end = fixed[last_quote_brace + 2 :]
        if len(after_end.strip()) > 5:
            fixed = fixed[: last_quote_brace + 2]

    # 14. 移除连续的 "on on on" 无限循环（Qwen 常见 bug）
    fixed = re.sub(r"(\s*on\s*){3,}.*$", "", fixed, flags=re.IGNORECASE)

    # 15. 清理不可打印字符和零宽字符
    fixed = re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202f\ufffd]",
        "",
        fixed,
    )

    # 16. 确保 JSON 以 } 结尾（截断乱码后可能丢失）
    fixed = fixed.rstrip()
    if fixed and not fixed.endswith("}"):
        # 尝试找到最后一个合理的 }
        last_brace = fixed.rfind("}")
        if last_brace != -1:
            fixed = fixed[: last_brace + 1]

    return fixed


def _build_result(obj: dict[str, Any]) -> dict[str, Any] | None:
    """从解析后的 dict 构建标准结果。"""
    relevant = obj.get("relevant")
    if relevant is None:
        logger.warning("[LLM分类] JSON 缺少 relevant 字段")
        return None

    # 兼容中文 key "原因"
    reason = str(obj.get("reason") or obj.get("原因") or "").strip()
    confidence = float(obj.get("confidence", 0.85))

    return {
        "relevant": bool(relevant),
        "reason": reason or ("牛肉产业链相关" if relevant else "与牛肉产业链无关"),
        "confidence": confidence,
    }
