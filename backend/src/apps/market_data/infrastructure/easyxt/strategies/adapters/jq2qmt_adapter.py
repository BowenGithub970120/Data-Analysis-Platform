"""
JQ2QMT 适配器
=============
将聚宽(JQData)策略转换为 EasyXT/QMT 可执行的策略。

功能：
- 持仓数据同步
- 交易指令转换
- 绩效数据对比

Examples:
    from backend.src.apps.market_data.infrastructure.easyxt.strategies.adapters.jq2qmt_adapter import JQ2QMTAdapter

    adapter = JQ2QMTAdapter(
        jq_account="your_jq_account",
        jq_password="your_jq_password",
        qmt_account_id="your_qmt_account",
    )

    # 同步持仓
    adapter.sync_positions()

    # 迁移策略
    adapter.migrate_strategy(jq_strategy_code)
"""

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

# ── 聚宽动态导入 ──────────────────────────────────────────────────────────────
try:
    import jqdatasdk as _jq

    _JQDATA_AVAILABLE = True
except ImportError:
    _jq = None
    _JQDATA_AVAILABLE = False


class JQ2QMTAdapter:
    """
    聚宽到 QMT 策略迁移适配器。

    提供持仓同步、交易指令转换、策略迁移等功能。
    """

    def __init__(
        self,
        jq_account: str | None = None,
        jq_password: str | None = None,
        qmt_account_id: str | None = None,
    ):
        """
        Args:
            jq_account:   聚宽账号
            jq_password: 聚宽密码
            qmt_account_id: QMT 账户 ID
        """
        self._jq_account = jq_account or ""
        self._jq_password = jq_password or ""
        self._qmt_account_id = qmt_account_id
        self._jq_authenticated = False

        if _JQDATA_AVAILABLE and self._jq_account and self._jq_password:
            self._authenticate_jqdata()

    def _authenticate_jqdata(self):
        """认证聚宽账号"""
        if not _JQDATA_AVAILABLE:
            logger.warning("[JQ2QMT] jqdatasdk 未安装")
            return False
        try:
            _jq.auth(self._jq_account, self._jq_password)
            self._jq_authenticated = True
            logger.info("[JQ2QMT] 聚宽认证成功")
            return True
        except Exception as e:
            logger.error("[JQ2QMT] 聚宽认证失败: %s", e)
            return False

    def get_jq_positions(self) -> list[dict[str, Any]]:
        """
        获取聚宽当前持仓。

        Returns:
            持仓列表，每个 dict 包含:
            symbol, volume, cost, market_value 等字段
        """
        if not self._jq_authenticated:
            logger.warning("[JQ2QMT] 聚宽未认证，无法获取持仓")
            return []
        try:
            positions = _jq.get_account_positions(account=self._jq_account)
            result = []
            for pos in positions:
                result.append(
                    {
                        "symbol": self._normalize_symbol(pos["security"]),
                        "volume": pos["volume"],
                        "cost": pos["avg_cost"],
                        "market_value": pos["market_value"],
                        "pnl": pos.get("pnl", 0),
                        "pnl_ratio": pos.get("return", 0),
                    }
                )
            return result
        except Exception as e:
            logger.error("[JQ2QMT] 获取聚宽持仓失败: %s", e)
            return []

    def get_qmt_positions(self) -> list[dict[str, Any]]:
        """
        获取 QMT 当前持仓（需要传入 trade_api）。

        Returns:
            持仓列表
        """
        # 实际使用时需要传入 trade_api
        # 这里返回空列表占位
        return []

    def sync_positions(
        self,
        trade_api=None,
    ) -> dict[str, Any]:
        """
        同步持仓（从聚宽到 QMT）。

        对比两个账户的持仓差异，返回需要调整的订单列表。

        Args:
            trade_api: EasyXT 交易 API 实例

        Returns:
            对比结果 dict，包含 jq_positions, qmt_positions, differences
        """
        jq_positions = self.get_jq_positions()

        if trade_api:
            qmt_positions = trade_api.get_positions()
        else:
            qmt_positions = self.get_qmt_positions()

        # 计算差异
        jq_dict = {p["symbol"]: p for p in jq_positions}
        qmt_dict = {p["symbol"]: p for p in qmt_positions}

        all_symbols = set(jq_dict.keys()) | set(qmt_dict.keys())
        differences = []

        for symbol in all_symbols:
            jq_vol = jq_dict.get(symbol, {}).get("volume", 0)
            qmt_vol = qmt_dict.get(symbol, {}).get("volume", 0)
            diff = jq_vol - qmt_vol

            if diff != 0:
                differences.append(
                    {
                        "symbol": symbol,
                        "jq_volume": jq_vol,
                        "qmt_volume": qmt_vol,
                        "diff": diff,
                        "action": "BUY" if diff > 0 else "SELL",
                        "volume": abs(diff),
                    }
                )

        result = {
            "timestamp": datetime.now().isoformat(),
            "jq_account": self._jq_account,
            "jq_positions": jq_positions,
            "qmt_positions": qmt_positions,
            "differences": differences,
            "total_diff": len(differences),
        }

        logger.info("[JQ2QMT] 持仓同步完成，差异数量: %d", len(differences))
        return result

    def generate_sync_orders(
        self,
        differences: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        根据持仓差异生成同步订单。

        Args:
            differences: sync_positions 返回的 differences 列表

        Returns:
            订单列表
        """
        orders = []
        for diff in differences:
            orders.append(
                {
                    "symbol": diff["symbol"],
                    "side": diff["action"],
                    "volume": diff["volume"],
                    "order_type": "MARKET",
                    "reason": f"JQ2QMT同步: {diff['jq_volume']} -> {diff['qmt_volume']}",
                }
            )
        return orders

    def execute_sync_orders(
        self,
        differences: list[dict[str, Any]],
        trade_api=None,
    ) -> dict[str, Any]:
        """
        执行持仓同步（买入/卖出差异部分）。

        Args:
            differences: sync_positions 返回的 differences 列表
            trade_api:  EasyXT 交易 API 实例

        Returns:
            执行结果
        """
        if not trade_api:
            logger.warning("[JQ2QMT] 未提供 trade_api，无法执行同步")
            return {"success": False, "error": "trade_api is required"}

        orders = self.generate_sync_orders(differences)
        results = trade_api.batch_order(orders)

        return {
            "total_orders": len(orders),
            "success_count": sum(1 for r in results if r.get("success")),
            "failed_count": sum(1 for r in results if not r.get("success")),
            "results": results,
        }

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        """
        规范化股票代码格式。

        Examples:
            "000001.XSHE" -> "000001.SZ"
            "600036.XSHG" -> "600036.SH"
        """
        if not symbol or "." not in symbol:
            return symbol

        code, market = symbol.split(".")
        market_map = {
            "XSHG": "SH",  # 上海
            "XSHE": "SZ",  # 深圳
            "BJ": "BJ",  # 北交所
        }
        return f"{code}.{market_map.get(market, market)}"

    def convert_jq_strategy(
        self,
        jq_strategy_code: str,
    ) -> str:
        """
        将聚宽策略代码转换为 EasyXT 格式（实验性）。

        这是一个基础的代码转换器，只能处理简单的策略结构。
        复杂策略需要手动调整。

        Args:
            jq_strategy_code: 聚宽策略代码字符串

        Returns:
            EasyXT 格式的策略代码
        """
        # 基础转换规则
        replacements = [
            # 导入语句
            (
                "import jqdatasdk",
                "from backend.src.apps.market_data.infrastructure.easyxt.core import EasyXT",
            ),
            (
                "from jqdatasdk import",
                "from backend.src.apps.market_data.infrastructure.easyxt.core import",
            ),
            # 初始化
            ("jq.auth(", "# xt.auth("),
            # 上下文
            ("context.security", "symbol"),
            ("context.portfolio", "position"),
            # 下单
            ("jq.order_target_value(", "self.buy(  # NOTE: 需要手动调整下单逻辑"),
            ("jq.order_target_percent(", "self.buy(  # NOTE: 需要手动调整下单逻辑"),
            # 获取数据
            ("jq.get_price(", "self.get_kline("),
            ("jq.get_fundamentals(", "# self.get_fundamentals(  # NOTE: QMT 暂不支持财务数据接口，需替换"),
        ]

        converted = jq_strategy_code
        for old, new in replacements:
            converted = converted.replace(old, new)

        return converted
