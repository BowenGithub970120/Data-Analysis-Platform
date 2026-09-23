"""
因子分析路由 — 编辑器 + 导出端点
==================================
路由前缀: /api/v1/factor

端点:
  POST /export/pdf            导出 PDF 报告
  POST /export/python         导出因子定义为 Python 文件
  GET  /operators             获取因子算子注册表
  GET  /editing-rules         获取因子编辑规则
  POST /test-formula          测试因子公式（AST 安全校验）
  POST /definitions           创建或更新因子定义
  GET  /definitions           列出用户因子定义
  GET  /definitions/{id}      获取单个因子定义
  POST /definitions/{id}/delete  删除因子定义
"""

import logging
import textwrap

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.apps.strategies.api._factor_models import ExportPythonRequest
from backend.src.apps.strategies.infrastructure.factor.service import FactorService, get_factor_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.safe_api import safe_api_call
from backend.src.shared.schemas.factor import (
    ExportPDFRequest,
    FactorDefinitionRequest,
    TestFormulaRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["因子分析 — 编辑器/导出"],
    dependencies=[Depends(get_current_user)],
)


# ── 导出端点 ──────────────────────────────────────────────────────────────────


@router.post("/export/pdf")
async def export_pdf(
    req: ExportPDFRequest,
    service: FactorService = Depends(get_factor_service),
):
    """导出因子分析 PDF 报告。"""

    def _export_pdf():
        data = service.export_factor_pdf(
            factor_name=req.factor_name,
            symbol=req.symbol,
            period=req.period,
            ic_stats=req.ic_stats,
            factor_stats=req.factor_stats,
            ic_series=req.ic_series,
        )
        return {"data": data, "error": None, "message": "PDF 导出成功"}

    return safe_api_call(_export_pdf, error_msg="PDF 导出失败")


@router.post("/export/python", summary="导出因子定义为 Python 文件")
async def export_python(
    req: ExportPythonRequest,
):
    """
    将因子定义导出为可直接使用的 Python 文件。
    返回文件内容，前端下载为 .py 文件。
    """

    def _export():
        filename = f"factor_{req.factor_name.replace(' ', '_').lower()}.py"
        class_name = "".join(w.capitalize() for w in req.factor_name.replace("_", " ").split())

        if req.code_type == "python":
            code_body = textwrap.indent(req.code, "    ")
        else:
            code_body = textwrap.indent(f'"""Formula: {req.code}"""\n    # 请将公式翻译为 Python 代码', "    ")

        content = f'''"""
因子定义: {req.factor_name}
分类: {req.category}
描述: {req.description}
生成时间: {__import__("datetime").datetime.now().isoformat()}
来源: art-supabase-pro 因子研究平台
"""


class {class_name}Factor:
    """{req.description}"""

    name = "{req.factor_name}"
    category = "{req.category}"

    @staticmethod
    def calculate(df):
        """
        计算因子值

        Args:
            df: pandas DataFrame，包含 open/high/low/close/volume 等列

        Returns:
            pandas Series: 因子值
        """
{code_body}
        # return factor_values
        raise NotImplementedError("请实现因子计算逻辑")
'''
        return {
            "filename": filename,
            "content": content,
        }

    data = safe_api_call(_export, error_msg="Python 导出失败")
    return {"data": data, "error": None, "message": "Python 导出成功"}


# ── 编辑器端点 ────────────────────────────────────────────────────────────────


@router.get("/operators")
async def get_operators(
    level: int | None = Query(None, ge=0, le=2),
    service: FactorService = Depends(get_factor_service),
):
    """获取因子算子注册表（供编辑器自动补全）。"""

    def _get():
        data = service.get_operators(level)
        return data

    return safe_api_call(_get, error_msg="获取算子列表失败")


@router.get("/editing-rules")
async def get_editing_rules(service: FactorService = Depends(get_factor_service)):
    """获取因子编辑规则（单一事实来源：算子注册表 + 安全策略）"""
    data = service.get_editing_rules()
    return {"data": data, "error": None, "message": "编辑规则获取成功"}


@router.post("/test-formula")
async def test_formula(
    req: TestFormulaRequest,
    service: FactorService = Depends(get_factor_service),
):
    """测试因子公式：AST 安全校验 + 演示数据评估 + IC 统计。"""

    def _test():
        result = service.test_formula(formula=req.formula, asset_class=req.asset_class, code_type=req.code_type)
        return {"data": result, "error": None, "message": "公式测试完成"}

    return safe_api_call(_test, error_msg="公式测试失败")


# ── 因子定义 CRUD ─────────────────────────────────────────────────────────────


@router.post("/definitions")
async def save_factor_definition(
    req: FactorDefinitionRequest,
    service: FactorService = Depends(get_factor_service),
):
    """创建或更新因子定义。"""

    def _save():
        data = service.save_factor_definition(req.model_dump())
        return {"data": data, "error": None, "message": "因子定义已保存"}

    return safe_api_call(_save, error_msg="保存因子定义失败")


@router.get("/definitions")
async def list_factor_definitions(
    category: str | None = Query(None),
    service: FactorService = Depends(get_factor_service),
):
    """列出用户因子定义。"""

    def _list():
        data = service.list_factor_definitions(category=category)
        return {"data": data, "error": None, "message": f"共 {data['total']} 个因子定义"}

    return safe_api_call(_list, error_msg="获取因子定义列表失败")


@router.get("/definitions/{factor_id}")
async def get_factor_definition(
    factor_id: str,
    service: FactorService = Depends(get_factor_service),
):
    """获取单个因子定义。"""

    def _get():
        data = service.get_factor_definition(factor_id)
        if data is None:
            raise HTTPException(status_code=404, detail="因子定义不存在")
        return {"data": data, "error": None, "message": "获取成功"}

    return safe_api_call(_get, error_msg="获取因子定义失败", reraise=(HTTPException,))


@router.post("/definitions/{factor_id}/delete")
async def delete_factor_definition(
    factor_id: str,
    service: FactorService = Depends(get_factor_service),
):
    """删除因子定义。"""

    def _delete():
        service.delete_factor_definition(factor_id)
        return {"data": None, "error": None, "message": "因子定义已删除"}

    return safe_api_call(_delete, error_msg="删除因子定义失败")
