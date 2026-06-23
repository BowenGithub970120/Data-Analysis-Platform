"""期货折价现货模型 - 查询处理器"""

from __future__ import annotations

from ..domain.interfaces import IFuturesDiscountRepository


class FuturesDiscountQueryHandler:
    def __init__(self, repository: IFuturesDiscountRepository):
        self._repo = repository

    def handle_list_origins(self, query) -> dict:
        """获取指定供货类型的产地列表"""
        return {"data": self._repo.get_origins(query.supply_type), "success": True}
