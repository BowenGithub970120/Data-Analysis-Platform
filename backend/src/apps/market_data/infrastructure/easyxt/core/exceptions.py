"""
EasyXT 异常定义
==============
统一的异常体系，与现有项目异常体系完全独立。
"""


class EasyXTError(Exception):
    """EasyXT 基础异常"""

    pass


class EasyXTConnectionError(EasyXTError):
    """QMT 连接异常（xtquant 未安装或 QMT 未启动）"""

    pass


class EasyXTDataError(EasyXTError):
    """数据获取/解析异常"""

    pass


class EasyXTTradeError(EasyXTError):
    """交易执行异常"""

    pass


class EasyXTConfigError(EasyXTError):
    """配置异常"""

    pass
