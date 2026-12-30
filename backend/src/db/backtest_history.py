"""
回测历史持久层（ORM 版本）
========================

使用 SQLAlchemy ORM 替代 raw SQL，支持旧 SQLite 迁移。

用法（API 签名完全兼容旧版）：

    from backend.src.db.backtest_history import init_db, get_history, save_history, delete_history

    # 首次启动时调用（会自动迁移旧 .db 数据到 unified.db）
    init_db()

    # CRUD
    records = get_history(strategy_id='MACross', limit=50)
    save_history(record_dict)
    delete_history('history_20240101120000')
"""

import json
import logging
import os
from datetime import datetime
from typing import Any

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select

from backend.src.db.engine import SessionLocal
from backend.src.db.models.backtest import BacktestHistory
from backend.src.shared.common.backtest_helpers import history_to_number
from backend.src.shared.common.sse import sanitize_sse_payload
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

_initialized = False


def init_db() -> None:
    """初始化数据库（幂等调用）。"""
    global _initialized
    if _initialized:
        return

    settings.ensure_db_dir()
    _initialized = True
    logger.info("[BacktestHistory] ORM 持久层已初始化")


def _dict_to_orm(record: dict[str, Any]) -> BacktestHistory:
    """将前端格式字典转为 ORM 对象。"""

    def _num(val):
        return history_to_number(val) if val is not None else None

    def _json_list(val):
        def _item(v):
            # D-A4-01: structured details (trade dicts, nested lists) and date text
            # must survive; history_to_number would flatten them all to 0.0.
            if isinstance(v, dict | list):
                return sanitize_sse_payload(v)
            if isinstance(v, str):
                try:
                    float(v.replace("%", "").replace(",", "").strip())
                except ValueError:
                    return v
                return history_to_number(v)
            return history_to_number(v)

        if isinstance(val, list):
            return json.dumps([_item(v) for v in val], ensure_ascii=False)
        if isinstance(val, str):
            return val
        return "[]"

    def _json_obj(val):
        if isinstance(val, dict):
            return json.dumps(sanitize_sse_payload(val), ensure_ascii=False)
        return None

    return BacktestHistory(
        id=str(record.get("id") or f"history_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"),
        strategy_id=record.get("strategy_id") or record.get("strategyId"),
        strategy_name=str(record.get("strategy_name") or record.get("strategyName") or "未命名策略"),
        strategy_type=str(record.get("strategy_type") or record.get("strategyType") or "unknown"),
        asset_type=str(record.get("asset_type") or record.get("assetType") or "stock"),
        stock_code=str(record.get("stock_code") or record.get("stockCode") or ""),
        stock_name=str(record.get("stock_name") or record.get("stockName") or record.get("stockCode") or ""),
        start_date=str(record.get("start_date") or record.get("startDate") or ""),
        end_date=str(record.get("end_date") or record.get("endDate") or ""),
        total_return=_num(record.get("total_return") or record.get("totalReturn")),
        annual_return=_num(record.get("annual_return") or record.get("annualReturn")),
        max_drawdown=_num(record.get("max_drawdown") or record.get("maxDrawdown")),
        sharpe_ratio=_num(record.get("sharpe_ratio") or record.get("sharpeRatio")),
        win_rate=_num(record.get("win_rate") or record.get("winRate")),
        profit_loss_ratio=_num(record.get("profit_loss_ratio") or record.get("profitLossRatio")),
        calmar_ratio=_num(record.get("calmar_ratio") or record.get("calmarRatio")),
        returns_json=_json_list(record.get("returns") or record.get("returns_json")),
        equity_curve_json=_json_list(record.get("equityCurve") or record.get("equity_curve_json")),
        timestamps_json=_json_list(record.get("timestamps") or record.get("timestamps_json")),
        trades_json=_json_list(record.get("trades") or record.get("trades_json")),
        summary_json=_json_obj(record.get("summary") or record.get("summary_json")),
        alpha=_num(record.get("alpha")),
        beta=_num(record.get("beta")),
        volatility=_num(record.get("volatility")),
        benchmark_symbol=str(record.get("benchmark_symbol") or record.get("benchmarkSymbol") or ""),
        benchmark_returns_json=_json_list(record.get("benchmarkReturns") or record.get("benchmark_returns_json")),
        relative_return=_num(record.get("relativeReturn") or record.get("relative_return")),
        note=str(record.get("note")) if record.get("note") is not None else None,
        created_at=str(
            record.get("created_at") or record.get("createdAt") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ),
    )


# ── CRUD API（签名兼容旧版）────────────────────────────────────────────────


def get_history(
    strategy_id: str | None = None,
    stock_code: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    """查询回测历史，支持策略/股票过滤 + 分页。返回格式与旧版一致。"""
    init_db()

    safe_limit = min(max(limit, 1), 500)
    safe_offset = max(offset, 0)

    with SessionLocal() as db:
        query = select(BacktestHistory)

        if strategy_id:
            query = query.where(BacktestHistory.strategy_id == strategy_id)
        if stock_code:
            query = query.where(func.upper(BacktestHistory.stock_code) == stock_code.strip().upper())

        # 计数
        count_stmt = select(func.count()).select_from(query.subquery())
        total = db.scalar(count_stmt) or 0

        # 分页查询
        query = query.order_by(BacktestHistory.created_at.desc())
        query = query.offset(safe_offset).limit(safe_limit)
        rows = db.scalars(query).all()

        records = [r.to_frontend_dict() for r in rows]
        return {
            "list": records,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
        }


def _history_keep_limit() -> int:
    """快照保留条数（ADR-057 R-03）。

    默认 500（与历史行为一致）；可用环境变量 ``ART_BACKTEST_HISTORY_KEEP`` 覆盖。
    """
    raw = os.environ.get("ART_BACKTEST_HISTORY_KEEP", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return 500


def save_history(record: dict[str, Any]) -> dict[str, Any]:
    """保存（INSERT OR REPLACE）一条回测历史记录。返回格式与旧版一致。"""
    init_db()

    with SessionLocal() as db:
        obj = _dict_to_orm(record)
        existing = db.get(BacktestHistory, obj.id)
        if existing:
            # merge 保留 id 不变
            for key, val in vars(obj).items():
                if key.startswith("_"):
                    continue
                setattr(existing, key, val)
        else:
            db.add(obj)

        db.commit()
        db.refresh(existing if existing else obj)

        # 保持最多 N 条记录
        # ADR-057 R-03：修剪策略原先硬编码 500 条（切读后读侧可见窗口即此值），
        # 现提为可配置：ART_BACKTEST_HISTORY_KEEP 覆盖，默认 500（行为不变）。
        keep = _history_keep_limit()
        sub = select(BacktestHistory.id).order_by(BacktestHistory.created_at.desc()).limit(keep)
        db.execute(sa_delete(BacktestHistory).where(BacktestHistory.id.notin_(sub)))
        db.commit()

        saved = existing if existing else obj
        return {"id": saved.id, "createdAt": saved.created_at}


def delete_history(record_id: str) -> bool:
    """删除一条回测历史记录。"""
    init_db()

    with SessionLocal() as db:
        obj = db.get(BacktestHistory, record_id)
        if obj is None:
            return False
        db.delete(obj)
        db.commit()
        return True


def get_history_by_ids(ids: list[str]) -> dict[str, Any]:
    """按 id 批量取回测记录（供绩效分析页「多回测对比」使用）。

    设计要点：
    - **保持传入顺序**，但不保证去重后的相对位置由调用方负责；这里按入参顺序返回命中记录。
    - 不存在的 id 直接忽略，**不抛错**：面板的 id 来自用户勾选，单个过期 id
      不应让整个对比面板失败。调用方可通过对比 len(list) 与入参数量判断缺失。
    """
    init_db()

    clean = [str(i).strip() for i in (ids or []) if str(i).strip()]
    if not clean:
        return {"list": [], "total": 0, "missing": []}

    with SessionLocal() as db:
        records: list[dict[str, Any]] = []
        missing: list[str] = []
        for rid in clean:
            obj = db.get(BacktestHistory, rid)
            if obj is None:
                missing.append(rid)
                continue
            records.append(obj.to_frontend_dict())

    return {"list": records, "total": len(records), "missing": missing}
