"""
BaseWorkNode — 工作节点基类
============================

移植自 panda_plugins.base.base_work_node.py
改动：
  - 移除 UserLogger 依赖，改用 logging.getLogger
  - 移除 _setup_logging_context / _process_queued_logs 等异步日志方法
  - 保留所有类属性和抽象方法接口
  - 保留 LoggerWrapper 提供标准 logger 接口
  - 新增 timeout 类属性（默认 300 秒）
  - 新增 NodeTimeoutError 自定义异常
"""

import logging
from abc import ABC, abstractmethod

from pydantic import BaseModel


class NodeTimeoutError(Exception):
    """节点执行超时异常

    当节点执行时间超过其 timeout 类属性设定的秒数时抛出。
    """

    pass


class BaseWorkNode(ABC):
    """工作节点基类

    所有工作流节点必须继承此基类并实现：
    - input_model(): 返回输入 Pydantic 模型类
    - output_model(): 返回输出 Pydantic 模型类
    - run(input): 执行节点逻辑

    类属性（通过 @work_node 装饰器自动设置）：
    - __work_node_name__: 节点类名（唯一标识）
    - __work_node_display_name__: 节点显示名称
    - __work_node_group__: 节点分组（支持 "/" 分隔多级）
    - __work_node_order__: 节点排序（已废弃）
    - __work_node_type__: 节点类型
    - __work_node_box_color__: 节点颜色
    - __short_description__: 简短描述（HTML）
    - __long_description__: 详细描述（HTML）
    - timeout: 节点执行超时秒数，默认 300
    """

    # 类属性（由 @work_node 装饰器设置）
    __work_node_name__: str
    __work_node_display_name__: str
    __work_node_group__: str
    __work_node_order__: int
    __work_node_type__: str
    __work_node_box_color__: str
    __short_description__: str = ""
    __long_description__: str = ""

    # 节点执行超时秒数，子类可覆盖
    timeout: int = 300

    def __init__(self) -> None:
        self._sys_logger = logging.getLogger(self.__class__.__name__)
        self.logger = self.LoggerWrapper(self._sys_logger)

    class LoggerWrapper:
        """日志包装器，提供标准 logger 接口

        将日志调用代理到标准 logging.Logger，
        同时支持 **kwargs 附加元数据。
        """

        def __init__(self, logger: logging.Logger) -> None:
            self._logger = logger

        def debug(self, message: str, **kwargs: object) -> None:
            """记录调试级别日志"""
            extra = {"extra_info": kwargs} if kwargs else {}
            self._logger.debug(message, extra=extra)

        def info(self, message: str, **kwargs: object) -> None:
            """记录信息级别日志"""
            extra = {"extra_info": kwargs} if kwargs else {}
            self._logger.info(message, extra=extra)

        def warning(self, message: str, **kwargs: object) -> None:
            """记录警告级别日志"""
            extra = {"extra_info": kwargs} if kwargs else {}
            self._logger.warning(message, extra=extra)

        def warn(self, message: str, **kwargs: object) -> None:
            """记录警告级别日志（别名）"""
            self.warning(message, **kwargs)

        def error(self, message: str, **kwargs: object) -> None:
            """记录错误级别日志"""
            extra = {"extra_info": kwargs} if kwargs else {}
            self._logger.error(message, extra=extra)

        def critical(self, message: str, **kwargs: object) -> None:
            """记录严重错误级别日志"""
            extra = {"extra_info": kwargs} if kwargs else {}
            self._logger.critical(message, extra=extra)

        def fatal(self, message: str, **kwargs: object) -> None:
            """记录严重错误级别日志（别名）"""
            self.critical(message, **kwargs)

    def log_info(self, message: str, **kwargs: object) -> None:
        """记录信息级别日志（便捷方法）"""
        self.logger.info(message, **kwargs)

    def log_error(self, message: str, **kwargs: object) -> None:
        """记录错误级别日志（便捷方法）"""
        self.logger.error(message, **kwargs)

    @classmethod
    @abstractmethod
    def input_model(cls) -> type[BaseModel] | None:
        """返回输入 Pydantic 模型类

        子类必须实现此方法，定义节点接受的输入数据结构。
        返回 None 表示节点无输入。
        """
        ...

    @classmethod
    @abstractmethod
    def output_model(cls) -> type[BaseModel] | None:
        """返回输出 Pydantic 模型类

        子类必须实现此方法，定义节点产生的输出数据结构。
        返回 None 表示节点无输出。
        """
        ...

    @abstractmethod
    def run(self, input: BaseModel) -> BaseModel | None:
        """执行节点逻辑

        子类必须实现此方法，定义节点的核心处理逻辑。

        Args:
            input: 输入数据模型实例

        Returns:
            输出数据模型实例，或 None

        Example::

            def run(self, input: MyInputModel) -> MyOutputModel:
                self.log_info("开始处理数据", input_size=len(input.data))
                try:
                    result = process_data(input.data)
                    self.log_info("数据处理完成", output_size=len(result))
                    return MyOutputModel(data=result)
                except Exception as e:
                    self.log_error("数据处理失败", error=str(e))
                    raise
        """
        ...

    @classmethod
    def set_short_description(cls, html: str) -> None:
        """设置简短描述"""
        cls.__short_description__ = html.strip()

    @classmethod
    def set_long_description(cls, html: str) -> None:
        """设置详细描述"""
        cls.__long_description__ = html.strip()
