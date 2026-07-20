"""领域值对象定义。

包含海运运价模块使用的枚举类型。
"""

from enum import Enum


class DataSource(str, Enum):
    """海运运价数据来源枚举。

    Attributes:
        CICFI: 中国进口集装箱运价指数（China Import Containerized Freight Index）
        SCFI: Shanghai Containerized Freight Index（上海出口集装箱运价指数）
        CCFI: China Containerized Freight Index（中国出口集装箱运价指数）
        BDI: Baltic Dry Index（波罗的海干散货指数）— investing.com
        BDTI: Baltic Dirty Tanker Index（波罗的海原油油轮指数）— investing.com
    """

    CICFI = "CICFI"
    SCFI = "SCFI"
    CCFI = "CCFI"
    BDI = "BDI"
    BDTI = "BDTI"
