"""
@ui 装饰器 — Pydantic 模型字段 UI 元数据
============================================

移植自 panda_plugins.base.ui_control.py
改动：
  - 无功能性改动，仅添加类型注解和文档

为 InputModel 的 Pydantic 模型字段添加 UI 元数据，
用于控制前端工作流节点配置面板的 UI 样式。

Example::

    @ui(code={"widget": "monaco", "language": "python"})
    class CodeInputModel(BaseModel):
        code: str = ""
"""

from collections.abc import Callable
from functools import wraps

from pydantic import BaseModel


def ui(**kwargs: dict) -> Callable[[type[BaseModel]], type[BaseModel]]:
    """UI 元数据装饰器

    为 Pydantic 模型的特定字段添加 UI 元数据，
    控制工作节点的 UI 样式。

    装饰器会在 model_json_schema() 输出的 JSON Schema 中
    为对应字段注入 "ui" 属性。

    Args:
        **kwargs: 字段名到 UI 选项的映射。
            key = 字段名, value = UI 选项字典

    Returns:
        类装饰器函数

    Example::

        @ui(code={"widget": "monaco", "language": "python"})
        class CodeInputModel(BaseModel):
            code: str = ""

        # model_json_schema() 输出中 code 字段会包含：
        # {"properties": {"code": {"type": "string", "ui": {"widget": "monaco", "language": "python"}}}}
    """

    def decorator(cls: type[BaseModel]) -> type[BaseModel]:
        original_schema_method = cls.model_json_schema

        @wraps(original_schema_method)
        def updated_schema(*args, **schema_kwargs):
            schema = original_schema_method(*args, **schema_kwargs)

            for field_name, ui_options in kwargs.items():
                if "properties" in schema and field_name in schema["properties"]:
                    props = schema["properties"][field_name]
                    props["ui"] = {**props.get("ui", {}), **ui_options}

            return schema

        cls.model_json_schema = updated_schema

        return cls

    return decorator


class UIControlSpec:
    """UI 控件规格模型

    描述前端工作流节点配置面板中一个字段的 UI 呈现方式。

    Attributes:
        widget: 控件类型（如 "monaco", "slider", "select" 等）
        language: 代码编辑器语言（仅 monaco 控件使用）
        min_value: 数值最小值（仅 slider/range 控件使用）
        max_value: 数值最大值（仅 slider/range 控件使用）
        step: 数值步长（仅 slider/range 控件使用）
        options: 下拉选项列表（仅 select 控件使用）
        placeholder: 占位文本
        description: 字段描述
    """

    def __init__(
        self,
        widget: str = "input",
        language: str | None = None,
        min_value: float | None = None,
        max_value: float | None = None,
        step: float | None = None,
        options: list[dict] | None = None,
        placeholder: str | None = None,
        description: str | None = None,
    ) -> None:
        self.widget = widget
        self.language = language
        self.min_value = min_value
        self.max_value = max_value
        self.step = step
        self.options = options
        self.placeholder = placeholder
        self.description = description

    def to_dict(self) -> dict:
        """转换为字典，用于 JSON Schema ui 属性"""
        result = {"widget": self.widget}
        if self.language is not None:
            result["language"] = self.language
        if self.min_value is not None:
            result["min"] = self.min_value
        if self.max_value is not None:
            result["max"] = self.max_value
        if self.step is not None:
            result["step"] = self.step
        if self.options is not None:
            result["options"] = self.options
        if self.placeholder is not None:
            result["placeholder"] = self.placeholder
        if self.description is not None:
            result["description"] = self.description
        return result
