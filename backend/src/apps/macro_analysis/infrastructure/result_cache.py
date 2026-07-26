"""预测结果缓存 — 负责预测报告的磁盘持久化"""

from __future__ import annotations

import json
import logging
import pickle  # noqa: F401 — 向后兼容 fallback
from pathlib import Path

from ..domain.entities import ForecastReport
from ..domain.interfaces import IResultCache

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(__file__).resolve().parents[4] / "data" / "cache"
_RESULT_CACHE_FILE = _CACHE_DIR / "latest_result.json"
_LEGACY_CACHE_FILE = _CACHE_DIR / "latest_result.pkl"


class ResultCache(IResultCache):
    """预测结果缓存实现 — JSON 序列化到磁盘"""

    def save(self, report: ForecastReport) -> None:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with open(_RESULT_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        logger.info("预测结果已缓存: %s", _RESULT_CACHE_FILE)

    def load(self) -> ForecastReport | None:
        # 优先加载 JSON 格式
        if _RESULT_CACHE_FILE.exists():
            try:
                with open(_RESULT_CACHE_FILE, encoding="utf-8") as f:
                    data = json.load(f)
                report = ForecastReport.from_dict(data)
                logger.info("已从磁盘恢复缓存结果: %d 个预测点", len(report.forecast))
                return report
            except Exception as e:
                logger.warning("加载 JSON 缓存失败: %s", e)

        # 向后兼容：从旧 .pkl 文件迁移
        if _LEGACY_CACHE_FILE.exists():
            try:
                with open(_LEGACY_CACHE_FILE, "rb") as f:
                    report = pickle.load(f)  # noqa: S301 — 一次性迁移加载
                logger.info("从旧 pickle 缓存迁移到 JSON: %d 个预测点", len(report.forecast))
                self.save(report)
                return report
            except Exception as e:
                logger.warning("加载旧 pickle 缓存失败: %s", e)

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
