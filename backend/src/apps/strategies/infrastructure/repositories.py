"""策略研究上下文 - 仓储实现"""

from ..domain.entities import Strategy


class StrategyRepository:
    """
    策略仓储接口

    定义策略数据的持久化操作。
    """

    async def create(self, strategy: Strategy) -> Strategy:
        """创建策略"""
        raise NotImplementedError

    async def get_by_id(self, strategy_id: int) -> Strategy | None:
        """根据ID获取策略"""
        raise NotImplementedError

    async def update(self, strategy: Strategy) -> Strategy:
        """更新策略"""
        raise NotImplementedError

    async def delete(self, strategy_id: int) -> bool:
        """删除策略"""
        raise NotImplementedError

    async def list_all(
        self,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        strategy_type: str | None = None,
        created_by: int | None = None,
    ) -> list[Strategy]:
        """获取策略列表"""
        raise NotImplementedError

    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> list[Strategy]:
        """搜索策略"""
        raise NotImplementedError

    async def count(
        self, status: str | None = None, strategy_type: str | None = None, created_by: int | None = None
    ) -> int:
        """统计策略数量"""
        raise NotImplementedError


class InMemoryStrategyRepository(StrategyRepository):
    """
    内存实现的策略仓储

    仅用于测试和开发环境。
    """

    def __init__(self):
        self._strategies: dict[int, Strategy] = {}
        self._next_id = 1

    def create(self, strategy: Strategy) -> Strategy:
        strategy.id = self._next_id
        self._next_id += 1
        self._strategies[strategy.id] = strategy
        return strategy

    def get_by_id(self, strategy_id: int) -> Strategy | None:
        return self._strategies.get(strategy_id)

    def update(self, strategy: Strategy) -> Strategy:
        if strategy.id and strategy.id in self._strategies:
            self._strategies[strategy.id] = strategy
        return strategy

    def save(self, strategy: Strategy) -> Strategy:
        """统一保存接口：有 id 则 update，无 id 则 create"""
        if strategy.id is None:
            return self.create(strategy)
        return self.update(strategy)

    def delete(self, strategy_id: int) -> bool:
        if strategy_id in self._strategies:
            del self._strategies[strategy_id]
            return True
        return False

    def list_all(
        self,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        strategy_type: str | None = None,
        created_by: int | None = None,
    ) -> list[Strategy]:
        result = list(self._strategies.values())

        # 过滤
        if status:
            result = [s for s in result if s.status.value == status]
        if strategy_type:
            result = [s for s in result if s.strategy_type.value == strategy_type]
        if created_by:
            result = [s for s in result if s.created_by == created_by]

        # 分页
        start = (page - 1) * page_size
        end = start + page_size
        return result[start:end]

    def search(self, keyword: str, page: int = 1, page_size: int = 20) -> list[Strategy]:
        keyword = keyword.lower()
        result = [s for s in self._strategies.values() if keyword in s.name.lower() or keyword in s.code.lower()]
        start = (page - 1) * page_size
        end = start + page_size
        return result[start:end]

    def count(self, status: str | None = None, strategy_type: str | None = None, created_by: int | None = None) -> int:
        result = list(self._strategies.values())
        if status:
            result = [s for s in result if s.status.value == status]
        if strategy_type:
            result = [s for s in result if s.strategy_type.value == strategy_type]
        if created_by:
            result = [s for s in result if s.created_by == created_by]
        return len(result)
