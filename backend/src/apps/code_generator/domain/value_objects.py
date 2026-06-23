"""代码生成器上下文 - 值对象"""

from dataclasses import dataclass
from typing import Any, ClassVar


@dataclass(frozen=True)
class FieldType:
    """
    字段类型值对象

    定义代码生成中使用的字段类型映射。

    Attributes:
        db_type: 数据库类型
        python_type: Python 类型
        ts_type: TypeScript 类型
    """

    db_type: str
    python_type: str = "str"
    ts_type: str = "string"

    _TYPE_MAP: ClassVar[dict[str, tuple[str, str]]] = {
        "int": ("int", "number"),
        "integer": ("int", "number"),
        "bigint": ("int", "number"),
        "smallint": ("int", "number"),
        "float": ("float", "number"),
        "double": ("float", "number"),
        "decimal": ("Decimal", "number"),
        "numeric": ("Decimal", "number"),
        "varchar": ("str", "string"),
        "text": ("str", "string"),
        "char": ("str", "string"),
        "boolean": ("bool", "boolean"),
        "bool": ("bool", "boolean"),
        "date": ("date", "string"),
        "datetime": ("datetime", "string"),
        "timestamp": ("datetime", "string"),
        "json": ("dict", "any"),
        "jsonb": ("dict", "any"),
        "uuid": ("str", "string"),
        "bytea": ("bytes", "string"),
    }

    @classmethod
    def from_db_type(cls, db_type: str) -> "FieldType":
        """根据数据库类型创建"""
        normalized = db_type.lower().split("(")[0].strip()
        py_type, ts_type = cls._TYPE_MAP.get(normalized, ("str", "string"))
        return cls(db_type=db_type, python_type=py_type, ts_type=ts_type)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dbType": self.db_type,
            "pythonType": self.python_type,
            "tsType": self.ts_type,
        }


@dataclass(frozen=True)
class GenType:
    """
    生成类型值对象

    定义支持的目标代码类型。

    Attributes:
        value: 类型标识（fastapi/vue）
        label: 显示名称
    """

    value: str
    label: str = ""

    # 预定义类型
    FASTAPI: ClassVar[str] = "fastapi"
    VUE: ClassVar[str] = "vue"

    _LABELS: ClassVar[dict[str, str]] = {
        "fastapi": "FastAPI (Python DDD)",
        "vue": "Vue3 + TypeScript",
    }

    def __post_init__(self) -> None:
        valid = {"fastapi", "vue"}
        if self.value not in valid:
            raise ValueError(f"Invalid GenType: {self.value}. Must be one of {valid}")

    @classmethod
    def fastapi(cls) -> "GenType":
        return cls(value="fastapi", label="FastAPI (Python DDD)")

    @classmethod
    def vue(cls) -> "GenType":
        return cls(value="vue", label="Vue3 + TypeScript")

    @classmethod
    def all_types(cls) -> list["GenType"]:
        return [cls(value=k, label=v) for k, v in cls._LABELS.items()]

    @classmethod
    def get_label(cls, value: str) -> str:
        return cls._LABELS.get(value, value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "label": self.label or self.__class__._LABELS.get(self.value, self.value),
        }


@dataclass(frozen=True)
class TemplateName:
    """
    模板名称值对象

    定义各生成类型下的可用模板。

    Attributes:
        name: 模板名称
        gen_type: 生成类型
        description: 模板描述
    """

    name: str
    gen_type: str
    description: str = ""

    _FASTAPI_TEMPLATES: ClassVar[list[tuple[str, str]]] = [
        ("domain__init__.py", "领域层入口"),
        ("domain__entities.py", "领域实体"),
        ("domain__value_objects.py", "值对象"),
        ("domain__repositories.py", "仓储接口"),
        ("domain__services.py", "领域服务"),
        ("application__init__.py", "应用层入口"),
        ("application__commands.py", "CQRS 命令"),
        ("application__queries.py", "CQRS 查询"),
        ("application__command_handlers.py", "命令处理器"),
        ("application__query_handlers.py", "查询处理器"),
        ("infrastructure__init__.py", "基础设施层入口"),
        ("infrastructure__repositories.py", "仓储实现"),
        ("api__init__.py", "API 层入口"),
        ("api__controllers.py", "API 控制器"),
        ("api__schemas.py", "API Schemas"),
        ("module__init__.py", "模块入口"),
    ]

    _VUE_TEMPLATES: ClassVar[list[tuple[str, str]]] = [
        ("api.ts", "API 接口定义"),
        ("types.ts", "TypeScript 类型定义"),
        ("index.vue", "列表页面"),
        ("edit.vue", "编辑页面"),
    ]

    @classmethod
    def get_templates(cls, gen_type: str) -> list["TemplateName"]:
        """获取指定类型的所有模板"""
        templates = cls._FASTAPI_TEMPLATES if gen_type == "fastapi" else cls._VUE_TEMPLATES
        return [cls(name=n, gen_type=gen_type, description=d) for n, d in templates]

    @classmethod
    def get_template_names(cls, gen_type: str) -> list[str]:
        """获取指定类型的模板名称列表"""
        templates = cls._FASTAPI_TEMPLATES if gen_type == "fastapi" else cls._VUE_TEMPLATES
        return [n for n, _ in templates]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "genType": self.gen_type,
            "description": self.description,
        }
