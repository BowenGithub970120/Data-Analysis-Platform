from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DataProfileSpec:
    profile_id: str
    required_columns: list[str]
    supports_real_data: bool = False
    description: str = ""


DEFAULT_REQUIRED_COLUMNS = ["open", "high", "low", "close", "volume"]


DATA_PROFILE_REGISTRY: dict[str, DataProfileSpec] = {
    "ohlcv": DataProfileSpec(
        profile_id="ohlcv",
        required_columns=list(DEFAULT_REQUIRED_COLUMNS),
        supports_real_data=True,
        description="标准 OHLCV 行情数据。",
    ),
    "bond_premium": DataProfileSpec(
        profile_id="bond_premium",
        required_columns=[
            "open",
            "high",
            "low",
            "close",
            "volume",
            "pure_bond_value",
            "convert_value",
            "pure_bond_premium_rate",
            "convert_premium_rate",
        ],
        supports_real_data=True,
        description="可转债溢价率/纯债价值扩展数据。",
    ),
    "fear_greed_sentiment": DataProfileSpec(
        profile_id="fear_greed_sentiment",
        required_columns=["open", "high", "low", "close", "volume", "fear_greed", "put_call", "vix"],
        supports_real_data=False,
        description="Fear & Greed 情绪扩展数据。",
    ),
    "put_call_sentiment": DataProfileSpec(
        profile_id="put_call_sentiment",
        required_columns=["open", "high", "low", "close", "volume", "put_call", "fear_greed", "vix"],
        supports_real_data=False,
        description="Put/Call 情绪扩展数据。",
    ),
    "vix_sentiment": DataProfileSpec(
        profile_id="vix_sentiment",
        required_columns=["open", "high", "low", "close", "volume", "vix", "fear_greed", "put_call"],
        supports_real_data=False,
        description="VIX 波动率扩展数据。",
    ),
    "crypto_sentiment": DataProfileSpec(
        profile_id="crypto_sentiment",
        required_columns=["open", "high", "low", "close", "volume", "sentiment"],
        supports_real_data=False,
        description="加密资产情绪扩展数据。",
    ),
}


def get_data_profile_spec(profile_id: str | None) -> DataProfileSpec:
    key = (profile_id or "ohlcv").strip() or "ohlcv"
    return DATA_PROFILE_REGISTRY.get(key, DATA_PROFILE_REGISTRY["ohlcv"])
