"""代码生成器上下文 - 领域服务"""

from .entities import GenConfig
from .value_objects import FieldType, GenType, TemplateName


class CodeGenDomainService:
    """
    代码生成领域服务

    处理代码生成相关的领域逻辑。
    """

    @staticmethod
    def infer_column_types(columns: list[dict]) -> list[dict]:
        """
        根据数据库类型推断 Python/TS 类型

        Args:
            columns: 原始列信息列表，每个元素包含 column_name, column_type 等

        Returns:
            填充了 python_type 和 ts_type 的列信息列表
        """
        result = []
        for col in columns:
            field_type = FieldType.from_db_type(col.get("columnType", col.get("column_type", "varchar")))
            col_copy = dict(col)
            col_copy["pythonType"] = field_type.python_type
            col_copy["tsType"] = field_type.ts_type
            result.append(col_copy)
        return result

    @staticmethod
    def build_class_name(table_name: str) -> str:
        """根据表名生成类名"""
        return "".join(part.capitalize() for part in table_name.split("_") if part)

    @staticmethod
    def build_module_name(table_name: str) -> str:
        """根据表名生成模块名"""
        parts = table_name.split("_")
        return parts[0] if parts else table_name

    @staticmethod
    def get_select_options() -> dict:
        """获取所有下拉选项"""
        return {
            "genTypes": [gt.to_dict() for gt in GenType.all_types()],
            "formTypes": [
                {"value": "input", "label": "输入框"},
                {"value": "textarea", "label": "文本域"},
                {"value": "select", "label": "下拉框"},
                {"value": "radio", "label": "单选框"},
                {"value": "checkbox", "label": "复选框"},
                {"value": "date", "label": "日期"},
                {"value": "datetime", "label": "日期时间"},
                {"value": "number", "label": "数字"},
                {"value": "switch", "label": "开关"},
            ],
            "templates": {
                "fastapi": TemplateName.get_template_names("fastapi"),
                "vue": TemplateName.get_template_names("vue"),
            },
        }

    @staticmethod
    def validate_config(config: GenConfig) -> list[str]:
        """验证配置，返回错误列表"""
        errors: list[str] = []
        if not config.table_name:
            errors.append("表名不能为空")
        if not config.class_name:
            errors.append("类名不能为空")
        if config.template_type not in {"fastapi", "vue"}:
            errors.append("不支持的模板类型")
        return errors
