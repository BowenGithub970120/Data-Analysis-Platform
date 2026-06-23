"""代码生成器上下文 - 领域实体"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ColumnConfig:
    """
    字段配置实体

    描述数据库表中的一个列及其生成配置。

    Attributes:
        column_name: 列名
        column_comment: 列注释
        column_type: 数据库列类型
        column_key: 键类型（PRI/UNI/MUL）
        is_nullable: 是否可空
        is_pk: 是否主键
        is_required: 是否必填
        is_list: 是否列表展示
        is_query: 是否查询条件
        is_edit: 是否可编辑
        form_type: 表单类型
        dict_type: 字典类型
        gen_type: 生成类型
        go_field: Go 字段名（预留）
        ts_type: TypeScript 类型
        java_type: Java 类型（预留）
        cpp_type: C++ 类型（预留）
    """

    column_name: str
    column_comment: str = ""
    column_type: str = "varchar"
    column_key: str = ""
    is_nullable: bool = True
    is_pk: bool = False
    is_required: bool = False
    is_list: bool = True
    is_query: bool = False
    is_edit: bool = True
    form_type: str = "input"
    dict_type: str = ""
    gen_type: str = ""
    go_field: str = ""
    ts_type: str = ""
    java_type: str = ""
    cpp_type: str = ""

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "columnName": self.column_name,
            "columnComment": self.column_comment,
            "columnType": self.column_type,
            "columnKey": self.column_key,
            "isNullable": self.is_nullable,
            "isPk": self.is_pk,
            "isRequired": self.is_required,
            "isList": self.is_list,
            "isQuery": self.is_query,
            "isEdit": self.is_edit,
            "formType": self.form_type,
            "dictType": self.dict_type,
            "genType": self.gen_type,
            "goField": self.go_field,
            "tsType": self.ts_type,
            "javaType": self.java_type,
            "cppType": self.cpp_type,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ColumnConfig":
        """从字典创建"""
        return cls(
            column_name=data.get("columnName", data.get("column_name", "")),
            column_comment=data.get("columnComment", data.get("column_comment", "")),
            column_type=data.get("columnType", data.get("column_type", "varchar")),
            column_key=data.get("columnKey", data.get("column_key", "")),
            is_nullable=data.get("isNullable", data.get("is_nullable", True)),
            is_pk=data.get("isPk", data.get("is_pk", False)),
            is_required=data.get("isRequired", data.get("is_required", False)),
            is_list=data.get("isList", data.get("is_list", True)),
            is_query=data.get("isQuery", data.get("is_query", False)),
            is_edit=data.get("isEdit", data.get("is_edit", True)),
            form_type=data.get("formType", data.get("form_type", "input")),
            dict_type=data.get("dictType", data.get("dict_type", "")),
            gen_type=data.get("genType", data.get("gen_type", "")),
            go_field=data.get("goField", data.get("go_field", "")),
            ts_type=data.get("tsType", data.get("ts_type", "")),
            java_type=data.get("javaType", data.get("java_type", "")),
            cpp_type=data.get("cppType", data.get("cpp_type", "")),
        )


@dataclass
class GenConfig:
    """
    生成配置实体（聚合根）

    描述一张表的代码生成配置。

    Attributes:
        table_name: 表名
        table_comment: 表注释
        class_name: 类名
        module_name: 模块名
        business_name: 业务名
        function_name: 功能名
        author: 作者
        columns: 字段配置列表
    """

    table_name: str
    table_comment: str = ""
    class_name: str = ""
    module_name: str = ""
    business_name: str = ""
    function_name: str = ""
    author: str = ""
    id: str | None = None
    columns: list[ColumnConfig] = field(default_factory=list)
    template_type: str = "fastapi"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        """自动填充默认值"""
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.class_name and self.table_name:
            self.class_name = "".join(part.capitalize() for part in self.table_name.split("_") if part)
        if not self.module_name and self.table_name:
            parts = self.table_name.split("_")
            self.module_name = parts[0] if parts else self.table_name
        if not self.business_name and self.table_name:
            self.business_name = self.table_name.replace("_", " ")
        if not self.function_name and self.table_name:
            self.function_name = self.table_name.replace("_", " ").title()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "tableName": self.table_name,
            "tableComment": self.table_comment,
            "className": self.class_name,
            "moduleName": self.module_name,
            "businessName": self.business_name,
            "functionName": self.function_name,
            "author": self.author,
            "templateType": self.template_type,
            "columns": [c.to_dict() for c in self.columns],
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenConfig":
        """从字典创建"""
        columns = [ColumnConfig.from_dict(c) for c in data.get("columns", []) if isinstance(c, dict)]
        return cls(
            table_name=data.get("tableName", data.get("table_name", "")),
            table_comment=data.get("tableComment", data.get("table_comment", "")),
            class_name=data.get("className", data.get("class_name", "")),
            module_name=data.get("moduleName", data.get("module_name", "")),
            business_name=data.get("businessName", data.get("business_name", "")),
            function_name=data.get("functionName", data.get("function_name", "")),
            author=data.get("author", ""),
            id=data.get("id"),
            columns=columns,
            template_type=data.get("templateType", data.get("template_type", "fastapi")),
        )


@dataclass
class GenHistory:
    """
    生成历史实体

    记录每次代码生成的历史。

    Attributes:
        table_name: 表名
        gen_type: 生成类型（fastapi/vue）
        file_list: 生成的文件列表
    """

    table_name: str
    gen_type: str = "fastapi"
    id: str | None = None
    file_list: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if not self.id:
            self.id = str(uuid.uuid4())

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "tableName": self.table_name,
            "genType": self.gen_type,
            "fileList": self.file_list,
            "createdAt": self.created_at.isoformat(),
        }
