"""股票代码值对象"""

from dataclasses import dataclass


@dataclass(frozen=True)
class StockCode:
    """
    股票代码值对象

    验证股票代码格式，确保数据完整性。

    Example:
        >>> code = StockCode("000001")
        >>> print(code.exchange)
        SZ
    """

    code: str

    def __post_init__(self):
        if not self.code:
            raise ValueError("股票代码不能为空")

        # 验证格式: 6位数字
        if not self.code.isdigit() or len(self.code) != 6:
            raise ValueError(f"无效的股票代码格式: {self.code}")

    def __str__(self) -> str:
        return self.code

    def __repr__(self) -> str:
        return f"StockCode('{self.code}')"

    def __hash__(self) -> int:
        return hash(self.code)

    def __eq__(self, other) -> bool:
        if isinstance(other, StockCode):
            return self.code == other.code
        return False

    @property
    def exchange(self) -> str:
        """获取交易所代码

        Returns:
            str: SZ(深圳), SH(上海), BJ(北交所), UNKNOWN(未知)
        """
        prefix = self.code[0]
        if prefix in ["0", "1", "2", "3"]:
            return "SZ"  # 深圳
        elif prefix in ["5", "6", "7", "8", "9"]:
            return "SH"  # 上海
        elif prefix in ["4", "8"]:
            return "BJ"  # 北交所
        return "UNKNOWN"

    @property
    def full_code(self) -> str:
        """获取完整代码（含交易所）"""
        return f"{self.exchange}.{self.code}"

    def is_shanghai(self) -> bool:
        """是否上海股票"""
        return self.exchange == "SH"

    def is_shenzhen(self) -> bool:
        """是否深圳股票"""
        return self.exchange == "SZ"

    def is_beijing(self) -> bool:
        """是否北交所股票"""
        return self.exchange == "BJ"
