"""{{ module_name }} 上下文 - 领域服务"""

from .entities import {{ class_name }}


class {{ class_name }}DomainService:
    """
    {{ table_comment }}领域服务

    处理{{ business_name }}相关的领域逻辑。
    """

    @staticmethod
    def validate({{ class_name|lower }}: {{ class_name }}) -> list[str]:
        """验证实体，返回错误列表"""
        errors: list[str] = []
        if not {{ class_name|lower }}.name:
            errors.append("名称不能为空")
        return errors
