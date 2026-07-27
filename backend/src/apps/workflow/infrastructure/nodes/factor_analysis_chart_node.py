"""
因子分析图表节点

接收上游因子分析节点的分析结果（analysis_result JSON 字符串），
调用 factor_engine.analysis.chart_serializer 将结构化数据转换为
前端 ECharts 可直接使用的图表 JSON 配置。

工作流典型接法：
  [因子构建] → [因子预处理] → [因子分析] → [因子分析图表]

输入：
  analysis_result: 因子分析节点输出的 JSON 字符串（含 ic_summary / group_stats /
                   group_return_chart / ic_sequential_chart / ic_density_chart /
                   ic_decay_chart / ic_autocorr_chart 等字段）

输出：
  charts_json:   完整图表配置 JSON（供前端直接渲染）
  summary_table: 关键指标汇总 JSON（IC均值/ICIR/Rank_IC/分组统计）
  chart_count:   生成的图表数量

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import json
import logging

import pandas as pd
from pydantic import BaseModel, Field

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.chart_serializer import (
    serialize_group_return,
    serialize_ic_autocorr,
    serialize_ic_decay,
    serialize_ic_density,
    serialize_ic_sequential,
    serialize_stats_tables,
)
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


@ui(
    analysis_result={"input_type": "None"},
    show_ic_chart={"input_type": "combobox", "options": ["true", "false"], "allow_link": False},
    show_group_chart={"input_type": "combobox", "options": ["true", "false"], "allow_link": False},
    show_decay_chart={"input_type": "combobox", "options": ["true", "false"], "allow_link": False},
    show_autocorr_chart={"input_type": "combobox", "options": ["true", "false"], "allow_link": False},
)
class FactorAnalysisChartInputModel(BaseModel):
    """因子分析图表输入"""

    analysis_result: str = Field(default="{}", title="因子分析结果(JSON)")
    show_ic_chart: str = Field(default="true", title="显示IC时序图")
    show_group_chart: str = Field(default="true", title="显示分组收益图")
    show_decay_chart: str = Field(default="true", title="显示IC衰减图")
    show_autocorr_chart: str = Field(default="true", title="显示IC自相关图")


class FactorAnalysisChartOutputModel(BaseModel):
    """因子分析图表输出"""

    charts_json: str = Field(default="{}", title="图表配置(JSON)")
    summary_table: str = Field(default="{}", title="指标汇总(JSON)")
    chart_count: str = Field(default="0", title="图表数量")


@work_node(name="因子分析图表", group="04-因子相关", type="factor_analysis", box_color="purple")
class FactorAnalysisChartControl(BaseWorkNode):
    """因子分析图表节点 — 将分析结果序列化为 ECharts 图表 JSON"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorAnalysisChartInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorAnalysisChartOutputModel

    def run(self, input: FactorAnalysisChartInputModel) -> FactorAnalysisChartOutputModel:
        # ── 解析上游分析结果 ───────────────────────────────────────────
        try:
            analysis: dict = json.loads(input.analysis_result or "{}")
        except (json.JSONDecodeError, TypeError):
            logger.warning("因子分析图表节点: analysis_result 解析失败，使用空字典")
            analysis = {}

        if not analysis:
            logger.warning("因子分析图表节点: 分析结果为空，无图表可生成")
            return FactorAnalysisChartOutputModel(
                charts_json="{}",
                summary_table="{}",
                chart_count="0",
            )

        # ── 按需序列化各图表 ──────────────────────────────────────────
        charts: dict = {}
        show_ic = input.show_ic_chart == "true"
        show_group = input.show_group_chart == "true"
        show_decay = input.show_decay_chart == "true"
        show_autocorr = input.show_autocorr_chart == "true"

        # 1. 分组收益图（柱状图）
        if show_group and "group_return_chart" in analysis:
            charts["group_return"] = analysis["group_return_chart"]
            logger.debug("图表序列化: group_return 来自上游")
        elif show_group:
            group_stats = analysis.get("group_stats", [])
            if group_stats:
                try:
                    df_gs = pd.DataFrame(group_stats) if isinstance(group_stats, list) else pd.DataFrame()
                    if not df_gs.empty:
                        charts["group_return"] = serialize_group_return(df_gs)
                        logger.debug("图表序列化: group_return 重新计算")
                except Exception as e:
                    logger.warning("group_return 序列化失败: %s", e)

        # 2. IC 时序图（折线图）
        if show_ic and "ic_sequential_chart" in analysis:
            charts["ic_sequential"] = analysis["ic_sequential_chart"]
        elif show_ic:
            ic_series = analysis.get("ic_series", [])
            if ic_series:
                try:
                    df_ic = pd.DataFrame(ic_series) if isinstance(ic_series, list) else None
                    if df_ic is not None and not df_ic.empty:
                        charts["ic_sequential"] = serialize_ic_sequential(df_ic)
                except Exception as e:
                    logger.warning("ic_sequential 序列化失败: %s", e)

        # 3. IC 密度分布图（直方图）
        if show_ic and "ic_density_chart" in analysis:
            charts["ic_density"] = analysis["ic_density_chart"]
        elif show_ic:
            ic_series = analysis.get("ic_series", [])
            if ic_series:
                try:
                    df_ic = pd.DataFrame(ic_series) if isinstance(ic_series, list) else None
                    if df_ic is not None and not df_ic.empty and "ic" in df_ic.columns:
                        # serialize_ic_density 接收 pd.Series（IC 值序列）
                        charts["ic_density"] = serialize_ic_density(df_ic["ic"].dropna())
                except Exception as e:
                    logger.warning("ic_density 序列化失败: %s", e)

        # 4. IC 衰减图（折线图）
        if show_decay and "ic_decay_chart" in analysis:
            charts["ic_decay"] = analysis["ic_decay_chart"]
        elif show_decay:
            ic_decay = analysis.get("ic_decay", {})
            if ic_decay:
                try:
                    if isinstance(ic_decay, list):
                        df_decay = pd.DataFrame(ic_decay)
                    elif isinstance(ic_decay, dict):
                        df_decay = pd.DataFrame(ic_decay) if ic_decay else pd.DataFrame()
                    else:
                        df_decay = pd.DataFrame()
                    if not df_decay.empty:
                        charts["ic_decay"] = serialize_ic_decay(df_decay)
                except Exception as e:
                    logger.warning("ic_decay 序列化失败: %s", e)

        # 5. IC 自相关图（柱状图 + 置信区间线）
        if show_autocorr and "ic_autocorr_chart" in analysis:
            charts["ic_autocorr"] = analysis["ic_autocorr_chart"]
        elif show_autocorr:
            ic_autocorr = analysis.get("ic_autocorr", {})
            if ic_autocorr:
                try:
                    charts["ic_autocorr"] = serialize_ic_autocorr(ic_autocorr)
                except Exception as e:
                    logger.warning("ic_autocorr 序列化失败: %s", e)

        # ── 汇总指标表格 ──────────────────────────────────────────────
        summary: dict = {}
        try:
            ic_summary = analysis.get("ic_summary", {})
            group_stats_raw = analysis.get("group_stats", [])
            if isinstance(group_stats_raw, list) and group_stats_raw:
                df_gs = pd.DataFrame(group_stats_raw)
            elif isinstance(group_stats_raw, pd.DataFrame):
                df_gs = group_stats_raw
            else:
                df_gs = pd.DataFrame()

            factor_name = ic_summary.get("factor_name", "factor")
            summary = serialize_stats_tables(
                group_stats=df_gs,
                ic_summary=ic_summary,
                factor_name=factor_name,
            )
        except Exception as e:
            logger.warning("汇总表格序列化失败: %s", e)
            # 降级：直接返回 ic_summary
            summary = {"ic_summary": analysis.get("ic_summary", {})}

        chart_count = len(charts)
        logger.info(
            "因子分析图表节点完成: %d 个图表, IC均值=%s",
            chart_count,
            analysis.get("ic_summary", {}).get("IC_mean", "N/A"),
        )

        return FactorAnalysisChartOutputModel(
            charts_json=json.dumps(charts, ensure_ascii=False, default=str),
            summary_table=json.dumps(summary, ensure_ascii=False, default=str),
            chart_count=str(chart_count),
        )
