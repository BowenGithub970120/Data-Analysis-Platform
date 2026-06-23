"""模型价格配置（元/1000 tokens）"""

from __future__ import annotations

# 价格单位：人民币元 / 1000 tokens
# 数据来源：各厂商官方定价（截至 2026-06）
MODEL_PRICES: dict[str, dict[str, float]] = {
    # OpenAI 兼容
    "gpt-4o": {"prompt": 0.036, "completion": 0.108},
    "gpt-4o-mini": {"prompt": 0.002, "completion": 0.008},
    "gpt-4-turbo": {"prompt": 0.072, "completion": 0.216},
    "gpt-3.5-turbo": {"prompt": 0.004, "completion": 0.011},
    # DeepSeek
    "deepseek-chat": {"prompt": 0.001, "completion": 0.002},
    "deepseek-reasoner": {"prompt": 0.004, "completion": 0.016},
    "deepseek-v4-pro": {"prompt": 0.003, "completion": 0.009},
    # 豆包（火山引擎）
    "doubao-pro-32k": {"prompt": 0.002, "completion": 0.008},
    "doubao-pro-128k": {"prompt": 0.005, "completion": 0.01},
    "doubao-lite-32k": {"prompt": 0.0008, "completion": 0.004},
    # 通义千问
    "qwen-turbo": {"prompt": 0.002, "completion": 0.006},
    "qwen-plus": {"prompt": 0.004, "completion": 0.012},
    "qwen-max": {"prompt": 0.04, "completion": 0.12},
    # Anthropic Claude
    "claude-3-5-sonnet": {"prompt": 0.022, "completion": 0.11},
    "claude-3-opus": {"prompt": 0.11, "completion": 0.33},
    "claude-3-haiku": {"prompt": 0.002, "completion": 0.009},
    # Google Gemini
    "gemini-1.5-pro": {"prompt": 0.01, "completion": 0.04},
    "gemini-1.5-flash": {"prompt": 0.001, "completion": 0.004},
    # SiliconFlow / Groq (免费或极低)
    "llama-3-70b": {"prompt": 0.003, "completion": 0.006},
    "llama-3-8b": {"prompt": 0.0005, "completion": 0.001},
    "mixtral-8x7b": {"prompt": 0.004, "completion": 0.004},
}

# 默认价格（未知模型）
DEFAULT_PRICE = {"prompt": 0.005, "completion": 0.015}


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """估算单次调用费用（元）"""
    price = MODEL_PRICES.get(model, DEFAULT_PRICE)
    prompt_cost = (prompt_tokens / 1000) * price["prompt"]
    completion_cost = (completion_tokens / 1000) * price["completion"]
    return round(prompt_cost + completion_cost, 6)


def get_model_price(model: str) -> dict[str, float]:
    """获取模型单价"""
    return MODEL_PRICES.get(model, DEFAULT_PRICE)
