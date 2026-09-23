"""代码生成器上下文 - API 控制器

12 个端点，统一前缀 /api/v1/code-gen/
"""

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "code_gen_router": {"domain": "CodeGen"},
}

from fastapi import APIRouter, Depends, Query

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm
from backend.src.shared.core.safe_api import safe_api_call

from ..application.command_handlers import CodeGenCommandHandler
from ..application.commands import (
    BuildCodeCommand,
    CreateGenConfigCommand,
    CreateTableCommand,
    DeleteGenConfigCommand,
    ExecuteDDLCommand,
    SyncFieldsCommand,
)
from ..application.queries import (
    GetColumnListQuery,
    GetGenConfigQuery,
    GetSelectsQuery,
    GetTableListQuery,
)
from ..application.query_handlers import CodeGenQueryHandler
from ..infrastructure.repositories import (
    SQLiteGenConfigRepository,
    SQLiteGenHistoryRepository,
)
from .schemas import (
    BuildRequest,
    CreateTableRequest,
    DeleteConfigRequest,
    ExecuteDDLRequest,
    PreviewRequest,
    SaveConfigRequest,
    SyncFieldsRequest,
)

code_gen_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/code-gen", tags=["代码生成器"], dependencies=[Depends(get_current_user)]
)


def _get_handlers():
    """获取命令/查询处理器"""
    config_repo = SQLiteGenConfigRepository()
    history_repo = SQLiteGenHistoryRepository()
    cmd_handler = CodeGenCommandHandler(config_repo, history_repo)
    query_handler = CodeGenQueryHandler(config_repo, history_repo)
    return cmd_handler, query_handler


# ── 查询端点 ─────────────────────────────────────────────────────────────


@code_gen_router.get("/selects")
def get_selects():
    """获取选项（生成类型、表单类型、模板列表）"""
    return safe_api_call(
        lambda: _get_handlers()[1].handle_get_selects(GetSelectsQuery()),
        error_msg="获取选项失败",
    )


@code_gen_router.get("/table-select")
def get_table_select(
    keyword: str | None = Query(None, description="搜索关键词"),
):
    """获取表列表"""
    return safe_api_call(
        lambda: _get_handlers()[1].handle_get_table_list(GetTableListQuery(keyword=keyword)),
        error_msg="获取表列表失败",
    )


@code_gen_router.get("/column-list")
def get_column_list(
    tableName: str = Query(..., description="表名"),
):
    """获取字段列表"""
    return safe_api_call(
        lambda: _get_handlers()[1].handle_get_column_list(GetColumnListQuery(table_name=tableName)),
        error_msg="获取字段列表失败",
    )


@code_gen_router.get("/list")
def get_config_list(
    keyword: str | None = Query(None, description="搜索关键词"),
    page: int = Query(1, description="页码"),
    pageSize: int = Query(20, description="每页数量"),
):
    """获取生成记录列表"""

    def _do():
        config_repo = SQLiteGenConfigRepository()
        configs, total = config_repo.list_configs(keyword=keyword, page=page, page_size=pageSize)
        return {
            "data": [c.to_dict() for c in configs],
            "total": total,
            "page": page,
            "pageSize": pageSize,
            "success": True,
        }

    return safe_api_call(_do, error_msg="获取配置列表失败")


@code_gen_router.get("/view")
def get_config_view(
    id: str = Query(..., description="配置ID"),
):
    """获取配置详情"""
    return safe_api_call(
        lambda: _get_handlers()[1].handle_get_config(GetGenConfigQuery(config_id=id)),
        error_msg="获取配置详情失败",
    )


# ── 命令端点 ─────────────────────────────────────────────────────────────


@code_gen_router.post("/edit")
@require_perm("code_generator:api:save")
def save_config(data: SaveConfigRequest):
    """保存配置（创建或更新）"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_create(
            CreateGenConfigCommand(
                table_name=data.tableName,
                table_comment=data.tableComment,
                class_name=data.className,
                module_name=data.moduleName,
                business_name=data.businessName,
                function_name=data.functionName,
                author=data.author,
                template_type=data.templateType,
                columns=data.columns,
            )
        ),
        error_msg="保存配置失败",
    )


@code_gen_router.post("/delete")
@require_perm("code_generator:api:delete")
def delete_config(data: DeleteConfigRequest):
    """删除配置"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_delete(DeleteGenConfigCommand(config_id=data.id)),
        error_msg="删除配置失败",
    )


@code_gen_router.post("/preview")
@require_perm("code_generator:api:preview")
def preview_code(data: PreviewRequest):
    """预览代码"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_preview(
            BuildCodeCommand(table_name=data.tableName, template_type=data.templateType)
        ),
        error_msg="预览代码失败",
    )


@code_gen_router.post("/build")
@require_perm("code_generator:api:build")
def build_code(data: BuildRequest):
    """执行生成"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_build(
            BuildCodeCommand(table_name=data.tableName, template_type=data.templateType)
        ),
        error_msg="代码生成失败",
    )


@code_gen_router.post("/create-table")
@require_perm("code_generator:api:add")
def create_table(data: CreateTableRequest):
    """创建表"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_create_table(
            CreateTableCommand(
                table_name=data.tableName,
                table_comment=data.tableComment,
                columns=data.columns,
            )
        ),
        error_msg="创建表失败",
    )


@code_gen_router.post("/sync-fields")
@require_perm("code_generator:api:syncFields")
def sync_fields(data: SyncFieldsRequest):
    """同步字段"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_sync_fields(SyncFieldsCommand(table_name=data.tableName)),
        error_msg="同步字段失败",
    )


@code_gen_router.post("/execute-ddl")
@require_perm("code_generator:api:executeDDL")
def execute_ddl(data: ExecuteDDLRequest):
    """执行 DDL"""
    return safe_api_call(
        lambda: _get_handlers()[0].handle_execute_ddl(ExecuteDDLCommand(ddl=data.ddl)),
        error_msg="执行 DDL 失败",
    )
