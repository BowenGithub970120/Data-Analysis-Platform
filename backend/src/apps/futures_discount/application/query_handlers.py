"""期货折价现货模型 - 查询处理器"""

from __future__ import annotations

from ..domain.interfaces import IFuturesDiscountRepository


class FuturesDiscountQueryHandler:
    def __init__(self, repository: IFuturesDiscountRepository):
        self._repo = repository
