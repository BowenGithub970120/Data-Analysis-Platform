"""预测结果缓存 — 负责预测报告的磁盘持久化"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path

from ..domain.entities import ForecastReport
from ..domain.interfaces import IResultCache

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(__file__).resolve().parents[4] / "data" / "cache"
_RESULT_CACHE_FILE = _CACHE_DIR / "latest_result.pkl"


class ResultCache(IResultCache):
    """预测结果缓存实现 — pickle 序列化到磁盘"""

    def save(self, report: ForecastReport) -> None:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with open(_RESULT_CACHE_FILE, "wb") as f:
            pickle.dump(report, f)
        logger.info("预测结果已缓存: %s", _RESULT_CACHE_FILE)

    def load(self) -> ForecastReport | None:
        if not _RESULT_CACHE_FILE.exists():
            return None
        try:
            with open(_RESULT_CACHE_FILE, "rb") as f:
                report = pickle.load(f)
            logger.info("已从磁盘恢复缓存结果: %d 个预测点", len(report.forecast))
            return report
        except Exception as e:
            logger.warning("加载缓存结果失败: %s", e)
            return None

    def clear_model_cache(self) -> None:
        """清除所有模型缓存文件（保留预测结果缓存）"""
        if not _CACHE_DIR.exists():
            return
        try:
            for f in _CACHE_DIR.glob("*.pkl"):
                if f.name == "latest_result.pkl":
                    continue
                f.unlink()
            for f in _CACHE_DIR.glob("*_meta.json"):
                f.unlink()
            logger.info("已清除旧模型缓存（保留预测结果缓存）")
        except Exception as e:
            logger.warning("清除缓存失败: %s", e)
