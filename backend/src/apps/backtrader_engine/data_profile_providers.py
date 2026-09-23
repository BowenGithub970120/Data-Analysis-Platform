from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from backend.src.apps.backtrader_engine.data_feeds import _augment_mock_columns, _generate_mock_data


@dataclass(frozen=True)
class ProviderLoadResult:
    dataframe: pd.DataFrame
    source: str
    is_mock: bool


class ProviderNotReadyError(RuntimeError):
    """Raised when a real data provider is declared but no real data is available."""


_ROOT_DIR = Path(__file__).resolve().parents[2]
_BOND_DATA_CANDIDATES = [
    _ROOT_DIR / "database" / "data" / "bond_premium",
    _ROOT_DIR / "backend" / "backtrader_engine" / "strategies" / "library" / "datas",
    _ROOT_DIR / "tools" / "analysis" / "bond_premium",
]


def _iter_bond_data_directories() -> list[Path]:
    env_value = os.getenv("BACKTRADER_BOND_PREMIUM_DIR")
    env_dir = Path(env_value) if env_value else None
    directories = []
    if env_dir is not None:
        directories.append(env_dir)
    directories.extend(_BOND_DATA_CANDIDATES)
    return directories


_REQUIRED_BOND_COLUMNS = [
    "datetime",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "pure_bond_value",
    "convert_value",
    "pure_bond_premium_rate",
    "convert_premium_rate",
]


def _normalize_bond_premium_df(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    rename_map = {
        "date": "datetime",
        "日期": "datetime",
        "开盘": "open",
        "最高": "high",
        "最低": "low",
        "收盘": "close",
        "成交量": "volume",
        "纯债价值": "pure_bond_value",
        "转股价值": "convert_value",
        "纯债溢价率": "pure_bond_premium_rate",
        "转股溢价率": "convert_premium_rate",
    }
    normalized = normalized.rename(columns=rename_map)
    missing = [column for column in _REQUIRED_BOND_COLUMNS if column not in normalized.columns]
    if missing:
        raise ProviderNotReadyError(f"bond_premium 真实数据缺少字段: {', '.join(missing)}")

    normalized = normalized[_REQUIRED_BOND_COLUMNS].copy()
    normalized["datetime"] = pd.to_datetime(normalized["datetime"], errors="coerce")
    for column in _REQUIRED_BOND_COLUMNS[1:]:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")
    normalized = normalized.dropna(subset=["datetime", "open", "high", "low", "close"])
    normalized["volume"] = normalized["volume"].fillna(0)
    normalized = normalized.sort_values("datetime").reset_index(drop=True)
    if normalized.empty:
        raise ProviderNotReadyError("bond_premium 真实数据为空")
    return normalized


def _resolve_bond_csv(symbol: str) -> Path | None:
    symbol_key = (symbol or "").strip()
    if not symbol_key:
        return None
    candidates = [
        f"{symbol_key}.csv",
        f"{symbol_key.replace('.SZ', '').replace('.SH', '')}.csv",
    ]
    for base_dir in _iter_bond_data_directories():
        if not base_dir.exists():
            continue
        for filename in candidates:
            path = base_dir / filename
            if path.exists():
                return path
    return None


def load_bond_premium_dataframe(
    symbol: str,
    start_date: str | None,
    end_date: str | None,
    *,
    allow_mock: bool = True,
    mock_loader: Callable[[str, str | None, str | None], pd.DataFrame] | None = None,
) -> ProviderLoadResult:
    csv_path = _resolve_bond_csv(symbol)
    if csv_path is not None:
        raw_df = pd.read_csv(csv_path)
        normalized = _normalize_bond_premium_df(raw_df)
        if start_date:
            normalized = normalized[normalized["datetime"] >= pd.to_datetime(start_date)]
        if end_date:
            normalized = normalized[normalized["datetime"] <= pd.to_datetime(end_date)]
        if normalized.empty:
            raise ProviderNotReadyError("bond_premium 真实数据在所选时间范围内为空")
        return ProviderLoadResult(dataframe=normalized.reset_index(drop=True), source=str(csv_path), is_mock=False)

    searched_dirs = ", ".join(str(path) for path in _iter_bond_data_directories())
    if not allow_mock:
        raise ProviderNotReadyError(f"未找到 bond_premium 真实数据文件: {symbol}；已搜索目录: {searched_dirs}")

    base_loader = mock_loader or _generate_mock_data
    mock_df = _augment_mock_columns(base_loader(symbol, start_date, end_date), symbol)
    return ProviderLoadResult(dataframe=mock_df, source="mock:bond_premium", is_mock=True)
