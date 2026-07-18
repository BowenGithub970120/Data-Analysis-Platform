"""领域值对象定义。

包含海运运价模块使用的枚举类型。
"""

from enum import Enum


class DataSource(str, Enum):
    """海运运价数据来源枚举。

    Attributes:
        CICFI: 中国进口集装箱运价指数（China Import Containerized Freight Index）
        XSIC: 新华·泛亚航运中国内贸集装箱运价指数
        FBX: Freightos Baltic Index（波罗的海货运指数）
        WCI: Drewry World Container Index（德鲁里世界集装箱指数）
        SEARATES: SeaRates 运价指数
        BDI: Baltic Dry Index（波罗的海干散货指数）
        SCFI: Shanghai Containerized Freight Index（上海出口集装箱运价指数）
        CCFI: China Containerized Freight Index（中国出口集装箱运价指数）
        SIGNAL_OCEAN: Signal Ocean 运价平台
        COMPASS_MARITIME: Compass Maritime 运价平台
        NEW_CONTEX: New ConTex 集装箱运价指数
        HARPEX: Harper Petersen Charter Rates Index（哈珀·彼得森租船费率指数）
        BDTI: Baltic Dirty Tanker Index（波罗的海原油油轮指数）
    """

    CICFI = "CICFI"
    XSIC = "XSIC"
    FBX = "FBX"
    WCI = "WCI"
    SEARATES = "SEARATES"
    BDI = "BDI"
    SCFI = "SCFI"
    CCFI = "CCFI"
    SIGNAL_OCEAN = "SIGNAL_OCEAN"
    COMPASS_MARITIME = "COMPASS_MARITIME"
    NEW_CONTEX = "NEW_CONTEX"
    HARPEX = "HARPEX"
    BDTI = "BDTI"


class CrawlStatus(str, Enum):
    """采集任务执行状态。

    Attributes:
        SUCCESS: 全部成功
        PARTIAL: 部分成功（部分航线采集失败）
        FAILED: 全部失败
    """

    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
