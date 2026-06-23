"""代码生成器上下文 - API Schemas"""

from pydantic import BaseModel, Field

# ── 请求 Schemas ──────────────────────────────────────────────────────────


class SaveConfigRequest(BaseModel):
    """保存配置请求"""

    tableName: str = Field(..., description="表名")
    tableComment: str = Field(default="", description="表注释")
    className: str = Field(default="", description="类名")
    moduleName: str = Field(default="", description="模块名")
    businessName: str = Field(default="", description="业务名")
    functionName: str = Field(default="", description="功能名")
    author: str = Field(default="", description="作者")
    templateType: str = Field(default="fastapi", description="模板类型")
    columns: list[dict] = Field(default_factory=list, description="字段配置列表")


class DeleteConfigRequest(BaseModel):
    """删除配置请求"""

    id: str = Field(..., description="配置ID")


class PreviewRequest(BaseModel):
    """预览代码请求"""

    tableName: str = Field(..., description="表名")
    templateType: str = Field(default="fastapi", description="模板类型")


class BuildRequest(BaseModel):
    """执行生成请求"""

    tableName: str = Field(..., description="表名")
    templateType: str = Field(default="fastapi", description="模板类型")


class CreateTableRequest(BaseModel):
    """创建表请求"""

    tableName: str = Field(..., description="表名")
    tableComment: str = Field(default="", description="表注释")
    columns: list[dict] = Field(default_factory=list, description="字段列表")


class SyncFieldsRequest(BaseModel):
    """同步字段请求"""

    tableName: str = Field(..., description="表名")


class ExecuteDDLRequest(BaseModel):
    """执行 DDL 请求"""

    ddl: str = Field(..., description="DDL 语句")


# ── 响应 Schemas ──────────────────────────────────────────────────────────


class SelectsResponse(BaseModel):
    """选项响应"""

    data: dict
    success: bool = True


class TableListResponse(BaseModel):
    """表列表响应"""

    data: list[dict]
    success: bool = True


class ColumnListResponse(BaseModel):
    """字段列表响应"""

    data: list[dict]
    success: bool = True


class ConfigDetailResponse(BaseModel):
    """配置详情响应"""

    data: dict
    success: bool = True


class ConfigListResponse(BaseModel):
    """配置列表响应"""

    data: list[dict]
    total: int = 0
    page: int = 1
    pageSize: int = 20
    success: bool = True


class PreviewResponse(BaseModel):
    """预览响应"""

    data: dict
    success: bool = True


class BuildResponse(BaseModel):
    """生成响应"""

    data: dict
    message: str = ""
    success: bool = True


class HistoryListResponse(BaseModel):
    """历史列表响应"""

    data: list[dict]
    total: int = 0
    page: int = 1
    pageSize: int = 20
    success: bool = True
