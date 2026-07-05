"""
Minerva-南美牛肉现货价格指数 Repository
=====================================

修复说明 (Archi 修复批次 #1, 2026-07-05)：
  原 ``minerva_router`` 路由层直连 DB（``SessionLocal()`` + 内部
  ``from backend.db.models.minerva_price_index import MinervaPriceIndex``），
  违反 ADR-004 Repository 层规范。本文件提供最小可用的 Repository 抽象，
  把所有 ``minerva_price_index`` 表的读写操作集中到一处，路由层只
  负责 HTTP 序列化。

设计原则：
  - 最小可用版：仅暴露路由层当前用到的 CRUD，不做完整抽象
  - 不引入 UnitOfWork 模式（后续批次再议）
  - 保留 ``minerva_router`` 中的 Excel 解析 / 缓存 / 配置 JSON 逻辑
    在路由层（属于业务编排而非数据访问）
"""
from __future__ import annotations

import logging
from typing import Iterable

from sqlalchemy.orm import Session

from backend.db.models.minerva_price_index import MinervaPriceIndex

logger = logging.getLogger(__name__)


class MinervaPriceIndexRepository:
    """MinervaPriceIndex 数据访问层（最小可用版）。

    路由层调用示例：

        from backend.repositories.minerva_price_index_repository import (
            get_minerva_price_index_repository,
        )

        repo = get_minerva_price_index_repository()
        with SessionLocal() as db:
            rows = repo.list_all(db, limit=1000)
    """

    def list_all(self, db: Session, limit: int = 1000) -> list[MinervaPriceIndex]:
        """按日期升序返回全部数据。"""
        return (
            db.query(MinervaPriceIndex)
            .order_by(MinervaPriceIndex.date.asc())
            .limit(limit)
            .all()
        )

    def count(self, db: Session) -> int:
        """返回表行数。"""
        return db.query(MinervaPriceIndex).count()

    def upsert_many(self, db: Session, rows: Iterable[dict]) -> int:
        """批量 upsert（按 date 唯一键）。

        Args:
            rows: 形如 ``{"date": "2024-01-01", "index_value": 1.23,
                "spot_price": 0.66}`` 的可迭代对象。

        Returns:
            写入（含 upsert 命中）行数。
        """
        count = 0
        for row in rows:
            existing = (
                db.query(MinervaPriceIndex)
                .filter(MinervaPriceIndex.date == row["date"])
                .first()
            )
            if existing:
                existing.index_value = float(row["index_value"])
                existing.spot_price = (
                    float(row["spot_price"])
                    if row.get("spot_price") is not None
                    else None
                )
            else:
                db.add(
                    MinervaPriceIndex(
                        date=row["date"],
                        index_value=float(row["index_value"]),
                        spot_price=(
                            float(row["spot_price"])
                            if row.get("spot_price") is not None
                            else None
                        ),
                    )
                )
            count += 1
        db.commit()
        return count


# ── 单例获取 ────────────────────────────────────────────────────


def get_minerva_price_index_repository() -> MinervaPriceIndexRepository:
    """获取 MinervaPriceIndexRepository 单例（无状态，无需 DI 容器）。"""
    return MinervaPriceIndexRepository()
