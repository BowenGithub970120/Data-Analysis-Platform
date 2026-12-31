"""回测交易上下文 - SQLAlchemy 仓储实现"""

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.src.db.engine import get_db
from backend.src.db.models.backtest_ddd import Backtest as BacktestModel

from ..domain.entities import Backtest, BacktestStatus
from ..domain.repositories import BacktestRepository


def _to_entity(model: BacktestModel) -> Backtest:
    """SQLAlchemy model -> domain entity"""
    b = Backtest(
        id=model.id,
        strategy_id=int(model.strategy_id) if model.strategy_id and model.strategy_id.isdigit() else 0,
        name=model.name,
        start_date=_parse_date(model.start_date),
        end_date=_parse_date(model.end_date),
        initial_capital=model.initial_capital,
        commission=model.commission,
        status=_status_to_enum(model.status),
        final_value=model.final_value,
        total_return=model.total_return,
        annual_return=model.annual_return,
        sharpe_ratio=model.sharpe_ratio,
        max_drawdown=model.max_drawdown,
        max_drawdown_duration=model.max_drawdown_duration,
        win_rate=model.win_rate,
        profit_loss_ratio=model.profit_loss_ratio,
        total_trades=model.total_trades,
    )
    if model.created_at:
        b.created_at = datetime.strptime(model.created_at, "%Y-%m-%d %H:%M:%S")
    return b


def _to_model(entity: Backtest) -> BacktestModel:
    """Domain entity -> SQLAlchemy model"""
    return BacktestModel(
        id=entity.id,
        strategy_id=str(entity.strategy_id),
        name=entity.name,
        start_date=entity.start_date.isoformat() if entity.start_date else "",
        end_date=entity.end_date.isoformat() if entity.end_date else "",
        initial_capital=entity.initial_capital,
        commission=entity.commission,
        status=entity.status.value,
        final_value=entity.final_value,
        total_return=entity.total_return,
        annual_return=entity.annual_return,
        sharpe_ratio=entity.sharpe_ratio,
        max_drawdown=entity.max_drawdown,
        max_drawdown_duration=entity.max_drawdown_duration,
        win_rate=entity.win_rate,
        profit_loss_ratio=entity.profit_loss_ratio,
        total_trades=entity.total_trades,
        created_at=entity.created_at.strftime("%Y-%m-%d %H:%M:%S") if entity.created_at else None,
        updated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


def _status_to_enum(status_str: str) -> BacktestStatus:
    try:
        return BacktestStatus(status_str)
    except ValueError:
        return BacktestStatus.PENDING


def _parse_date(s: str) -> Any:
    from datetime import date

    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return date.today()


class SQLAlchemyBacktestRepository(BacktestRepository):
    """回测 SQLAlchemy 仓储"""

    def __init__(self, db: Session = None):
        self._db = db

    def _get_db(self) -> Session:
        if self._db is not None:
            return self._db
        # 每次获取新 session（用于非注入场景）
        return next(get_db())

    def save(self, backtest: Backtest) -> Backtest:
        """写路径已物理封死（ADR-057 D1 Step 3「停旧写」，2026-12-31）。

        回测写入的唯一落点是 ``backtest_history``（生产活路径 ``POST /api/backtrader/run``）；
        本仓储对应的 ``quant_backtests`` 是**归档空表**（A6 已清 0 行）。
        D3 已把这 4 个写端点封成 410，此处再把写方法封死 → **即便有人绕过 D3 门禁
        直接调仓储，也写不进第二处真相源**（R-08 的根治点）。
        读方法仍保留（读侧已切到 ``HistoryBacktestReadRepository``，此处的读仅供
        command handler 构造与历史兼容）。
        """
        raise NotImplementedError("ADR-057 D1：回测写入已收敛到 backtest_history；quant_backtests 为归档禁写表")

    def _save_legacy(self, backtest: Backtest) -> Backtest:
        """旧实现（保留供 diff 追溯，**不可达**：调用已封死）。"""
        db = self._get_db()
        if backtest.id:
            model = db.query(BacktestModel).filter(BacktestModel.id == backtest.id).first()
            if model:
                model.strategy_id = str(backtest.strategy_id)
                model.name = backtest.name
                model.start_date = backtest.start_date.isoformat() if backtest.start_date else ""
                model.end_date = backtest.end_date.isoformat() if backtest.end_date else ""
                model.initial_capital = backtest.initial_capital
                model.commission = backtest.commission
                model.status = backtest.status.value
                model.final_value = backtest.final_value
                model.total_return = backtest.total_return
                model.annual_return = backtest.annual_return
                model.sharpe_ratio = backtest.sharpe_ratio
                model.max_drawdown = backtest.max_drawdown
                model.max_drawdown_duration = backtest.max_drawdown_duration
                model.win_rate = backtest.win_rate
                model.profit_loss_ratio = backtest.profit_loss_ratio
                model.total_trades = backtest.total_trades
                model.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db.commit()
                db.refresh(model)
                backtest.id = model.id
                return backtest
        # 新建
        model = _to_model(backtest)
        db.add(model)
        db.commit()
        db.refresh(model)
        backtest.id = model.id
        return backtest

    def get_by_id(self, backtest_id: int) -> Backtest | None:
        db = self._get_db()
        model = db.query(BacktestModel).filter(BacktestModel.id == backtest_id).first()
        return _to_entity(model) if model else None

    def list(
        self,
        page: int = 1,
        page_size: int = 20,
        strategy_id: int | None = None,
        status: BacktestStatus | None = None,
    ) -> tuple[list[Backtest], int]:
        db = self._get_db()
        q = db.query(BacktestModel)
        if strategy_id is not None:
            q = q.filter(BacktestModel.strategy_id == str(strategy_id))
        if status is not None:
            q = q.filter(BacktestModel.status == status.value)
        total = q.count()
        items = q.order_by(BacktestModel.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return [_to_entity(m) for m in items], total

    def delete(self, backtest_id: int) -> bool:
        """禁写表不允许删除（ADR-057 D1 Step 3）。"""
        raise NotImplementedError("ADR-057 D1：quant_backtests 为归档禁写表；如需清理历史行请走 ADR-052 的归档流程")

    def _delete_legacy(self, backtest_id: int) -> bool:
        db = self._get_db()
        model = db.query(BacktestModel).filter(BacktestModel.id == backtest_id).first()
        if not model:
            return False
        db.delete(model)
        db.commit()
        return True

    def update_status(self, backtest_id: int, status: BacktestStatus) -> bool:
        """禁写表不允许改状态（ADR-057 D1 Step 3）。"""
        raise NotImplementedError("ADR-057 D1：quant_backtests 为归档禁写表，回测状态只存在于 backtest_history")

    def _update_status_legacy(self, backtest_id: int, status: BacktestStatus) -> bool:
        db = self._get_db()
        model = db.query(BacktestModel).filter(BacktestModel.id == backtest_id).first()
        if not model:
            return False
        model.status = status.value
        model.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.commit()
        return True
