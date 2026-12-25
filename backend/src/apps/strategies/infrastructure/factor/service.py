"""
因子服务 — FactorService 门面类 + 单例
======================================
从 factor_service.py 提取的 FactorService 类，委托给子模块。
保留原有公开接口，确保向后兼容。
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor.analysis import (
    run_correlation_analysis,
    run_multi_factor_analysis,
    run_orthogonal_analysis,
    run_real_factor_series,
    run_single_tear_sheet,
)
from backend.src.apps.strategies.infrastructure.factor.combination import (
    run_factor_loadings,
    run_factor_score,
    run_suitability_check,
)
from backend.src.apps.strategies.infrastructure.factor.executor import (
    exec_python_factor,
    register_custom_factor,
    sync_factor_to_file,
)
from backend.src.apps.strategies.infrastructure.factor.pdf_export import export_factor_pdf
from backend.src.apps.strategies.infrastructure.factor.utils import safe_float

logger = logging.getLogger(__name__)


class FactorService:
    """Factor 业务逻辑层 — 封装因子分析核心逻辑，支持 FastAPI 依赖注入。"""

    # ── 因子目录 & 引擎状态 ──────────────────────────────────────────────────

    def get_factor_catalog(self) -> dict[str, Any]:
        """获取后端当前支持的因子目录（统一注册表 + 用户自定义合并）"""
        from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

        registry = get_unified_registry()
        catalog = registry.get_catalog()

        seen_values = {item["value"] for item in catalog}
        try:
            user_defs = self.list_factor_definitions()
            for item in user_defs.get("items", []):
                value = item.get("name", "").strip().lower()
                if value and value not in seen_values:
                    catalog.append(
                        {
                            "value": value,
                            "label": item.get("name", value),
                            "description": item.get("description", ""),
                            "category": item.get("category", "custom"),
                            "implemented": True,
                            "source": "custom",
                            "code_type": item.get("code_type", "公式"),
                        }
                    )
                    seen_values.add(value)
        except Exception as e:
            logger.debug("[FactorService] 获取用户因子列表失败（不影响内置目录）: %s", e)

        return {
            "data": {
                "items": catalog,
                "total": len(catalog),
                "implemented": sum(1 for item in catalog if item.get("implemented")),
                "target_total": len(catalog),
            },
            "error": None,
            "message": "因子目录获取成功",
        }

    def get_engine_status(self) -> dict[str, Any]:
        """检查 Alphalens 引擎是否可用"""
        from backend.src.shared.core.alphalens_engine import AlphalensEngine, _alphalens_available

        try:
            engine = AlphalensEngine()
            return {
                "data": {"available": engine.available, "alphalens_loaded": _alphalens_available},
                "error": None,
                "message": "OK" if engine.available else "Alphalens 库不可用",
            }
        except Exception as e:
            logger.error("[FactorService] 引擎状态检查失败: %s", e, exc_info=True)
            return {"data": {"available": False}, "error": "引擎初始化失败", "message": "引擎初始化失败"}

    def get_demo_data(self, n_assets: int = 20, n_dates: int = 250) -> dict[str, Any]:
        """生成演示用截面因子数据"""
        from backend.src.shared.core.alphalens_engine import get_alphalens_engine

        engine = get_alphalens_engine()
        if not engine.available:
            raise RuntimeError("Alphalens 库未安装")
        prices, factors = engine.generate_demo_data(n_assets=n_assets, n_dates=n_dates)
        return {
            "prices": prices,
            "factors": factors,
            "n_prices": len(prices),
            "n_factors": len(factors),
            "assets": list(set(p["asset"] for p in prices[: n_assets * max(1, len(prices) // n_assets)])),
        }

    # ── 核心分析（委托给子模块）─────────────────────────────────────────────

    def run_real_factor_series(
        self,
        symbols: list[str],
        period: str,
        count: int,
        factor_name: str,
        source: str | None = "akshare",
    ) -> dict[str, Any]:
        return run_real_factor_series(symbols, period, count, factor_name, source)

    def run_tear_sheet(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        quantiles: int = 5,
        periods: tuple[int, ...] = (1, 5, 10),
        demeaned: bool = True,
        group_adjust: bool = False,
        zero_aware: bool = False,
    ) -> dict[str, Any]:
        from backend.src.shared.core.alphalens_engine import get_alphalens_engine

        engine = get_alphalens_engine(quantiles=quantiles, periods=periods)
        return engine.run_full_tear_sheet(
            prices, factors, demeaned=demeaned, group_adjust=group_adjust, zero_aware=zero_aware
        )

    def run_single_tear_sheet(
        self,
        symbol: str,
        period: str,
        count: int,
        factor_name: str,
        forward_days: int,
        quantiles: int,
        periods: list[int],
        source: str | None,
        n_peers: int,
    ) -> dict[str, Any]:
        return run_single_tear_sheet(
            symbol, period, count, factor_name, forward_days, quantiles, periods, source, n_peers
        )

    def run_multi_factor_analysis(
        self,
        prices_raw: list[dict[str, Any]],
        factors: list[Any],
        method: str,
        quantiles: int,
        periods: list[int],
        demeaned: bool,
        group_adjust: bool,
        zero_aware: bool,
    ) -> dict[str, Any]:
        return run_multi_factor_analysis(
            prices_raw, factors, method, quantiles, periods, demeaned, group_adjust, zero_aware
        )

    def run_correlation_analysis(self, factors: list[Any], method: str = "spearman") -> dict[str, Any]:
        return run_correlation_analysis(factors, method)

    def run_orthogonal_analysis(
        self,
        target_factor: str,
        control_factors: list[str],
        symbols: list[str],
        period: str,
        count: int,
        source: str | None,
        method: str,
        quantiles: int,
    ) -> dict[str, Any]:
        return run_orthogonal_analysis(
            target_factor, control_factors, symbols, period, count, source, method, quantiles
        )

    # ── 因子组合模型 ────────────────────────────────────────────────────────

    def run_suitability_check(
        self,
        symbols: list[str],
        factor_name: str,
        period: str,
        count: int,
        source: str | None = "akshare",
    ) -> dict[str, Any]:
        return run_suitability_check(symbols, factor_name, period, count, source)

    def run_factor_loadings(
        self,
        symbols: list[str],
        factor_name: str,
        period: str,
        count: int,
        extract_method: str = "pca",
        rotation: str = "varimax",
        source: str | None = "akshare",
    ) -> dict[str, Any]:
        return run_factor_loadings(symbols, factor_name, period, count, extract_method, rotation, source)

    def run_factor_score(
        self,
        symbols: list[str],
        factor_name: str,
        period: str,
        count: int,
        score_method: str = "variance_weighted",
        loadings: list[list[float]] | None = None,
        explained_variance: list[float] | None = None,
        source: str | None = "akshare",
    ) -> dict[str, Any]:
        return run_factor_score(symbols, factor_name, period, count, score_method, loadings, explained_variance, source)

    # ── PDF 导出 ────────────────────────────────────────────────────────────

    def export_factor_pdf(
        self,
        factor_name: str,
        symbol: str,
        period: str,
        ic_stats: dict[str, Any] | None = None,
        factor_stats: list[dict[str, Any]] | None = None,
        ic_series: list[float] | None = None,
    ) -> dict[str, Any]:
        return export_factor_pdf(factor_name, symbol, period, ic_stats, factor_stats, ic_series)

    # ── 因子编辑器方法 ──────────────────────────────────────────────────────

    def get_operators(self, level: int | None = None) -> dict[str, Any]:
        """返回算子注册表元数据"""
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import (
            LEVEL0_REGISTRY,
            LEVEL1_REGISTRY,
            LEVEL2_REGISTRY,
            list_operators,
        )

        ops_dict = list_operators(level)
        level_labels = {0: "core", 1: "apply", 2: "indicator"}

        operators = []
        for name in sorted(ops_dict.keys()):
            if level == 0 or (level is None and name in LEVEL0_REGISTRY):
                op_level = 0
            elif level == 1 or (level is None and name in LEVEL1_REGISTRY):
                op_level = 1
            elif level == 2 or (level is None and name in LEVEL2_REGISTRY):
                op_level = 2
            else:
                op_level = 0

            if level is not None and op_level != level:
                continue

            operators.append({"name": name, "level": op_level, "category": level_labels.get(op_level, "core")})

        return {"operators": operators, "total": len(operators)}

    def test_formula(self, formula: str, asset_class: str = "stock", code_type: str = "公式") -> dict[str, Any]:
        """测试因子公式：AST 安全校验 + 演示数据评估 + IC 统计。"""
        from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
            ASTSandboxError,
            check_class_code,
            check_formula,
        )
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY

        if code_type == "Python":
            try:
                check_class_code(formula)
            except (SyntaxError, ASTSandboxError) as e:
                return {
                    "valid": False,
                    "error": str(e),
                    "validation_errors": [
                        {"rule_id": "python_safety", "severity": "error", "message": str(e), "line": 1, "column": 0}
                    ],
                }
        else:
            operator_names = set(FULL_REGISTRY.keys())
            try:
                check_formula(formula, allowed_names=operator_names)
            except (SyntaxError, ASTSandboxError) as e:
                return {
                    "valid": False,
                    "error": str(e),
                    "validation_errors": [
                        {"rule_id": "formula_safety", "severity": "error", "message": str(e), "line": 1, "column": 0}
                    ],
                }

        try:
            demo = self.get_demo_data(n_assets=30, n_dates=250)
            prices_df = pd.DataFrame(demo["prices"])

            if "date" in prices_df.columns and "asset" in prices_df.columns:
                first_asset = prices_df["asset"].iloc[0] if len(prices_df) > 0 else None
                if first_asset is None:
                    return {"valid": False, "error": "演示数据为空"}
                asset_df = prices_df[prices_df["asset"] == first_asset].copy()
                asset_df = asset_df.sort_values("date").reset_index(drop=True)
                asset_df["close"] = asset_df["close"].astype(float)
                asset_df["open"] = asset_df["close"] * (1 + np.random.uniform(-0.01, 0.01, len(asset_df)))
                asset_df["high"] = asset_df["close"] * (1 + np.random.uniform(0, 0.02, len(asset_df)))
                asset_df["low"] = asset_df["close"] * (1 - np.random.uniform(0, 0.02, len(asset_df)))
                asset_df["volume"] = np.random.uniform(1e6, 1e8, len(asset_df))
                asset_df["amount"] = asset_df["volume"] * asset_df["close"]
                asset_df["vol"] = asset_df["volume"]
            else:
                return {"valid": False, "error": "演示数据格式异常"}

            if code_type == "Python":
                factor_values = exec_python_factor(formula, asset_df)
            else:
                from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import (
                    FormulaEngine,
                )

                engine = FormulaEngine()
                factor_values = engine.eval(asset_df, formula)

            if factor_values is None or len(factor_values) == 0:
                return {"valid": False, "error": "公式返回空结果"}
            valid_values = factor_values.dropna()
            if len(valid_values) == 0:
                return {"valid": False, "error": "公式结果全为 NaN"}

            forward_returns = asset_df["close"].pct_change(5).shift(-5)
            combined = pd.DataFrame({"factor": factor_values, "forward_return": forward_returns}).dropna()
            combined = combined[np.isfinite(combined["factor"])]
            ic_mean = icir = ic_win_rate = 0.0
            if len(combined) >= 20:
                from scipy.stats import spearmanr

                ic_series = []
                window = 20
                for i in range(window, len(combined)):
                    corr, _ = spearmanr(combined.iloc[i - window : i, 0], combined.iloc[i - window : i, 1])
                    if not np.isnan(corr):
                        ic_series.append(corr)
                if ic_series:
                    ic_arr = np.array(ic_series)
                    ic_mean = safe_float(np.mean(ic_arr), default=0.0)
                    ic_std = safe_float(np.std(ic_arr), default=0.0)
                    icir = safe_float(ic_mean / ic_std, default=0.0) if ic_std > 0 else 0.0
                    ic_win_rate = safe_float(np.mean(ic_arr > 0), default=0.0)

            return {
                "valid": True,
                "ic_mean": safe_float(round(ic_mean, 6), default=0.0),
                "icir": safe_float(round(icir, 4), default=0.0),
                "ic_win_rate": safe_float(round(ic_win_rate, 4), default=0.0),
                "sample_size": len(valid_values),
                "factor_stats": {
                    "mean": safe_float(round(valid_values.mean(), 6), default=0.0),
                    "std": safe_float(round(valid_values.std(), 6), default=0.0),
                    "min": safe_float(round(valid_values.min(), 6), default=0.0),
                    "max": safe_float(round(valid_values.max(), 6), default=0.0),
                },
            }
        except Exception as e:
            logger.warning("[FactorService] 公式测试执行失败: %s", e, exc_info=True)
            return {"valid": False, "error": str(e)}

    def save_factor_definition(self, data: dict[str, Any]) -> dict[str, Any]:
        """创建或更新因子定义，持久化到数据库。"""
        from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition
        from backend.src.db.engine import get_sync_session

        name = data.get("name", "")
        user_id = data.get("user_id", "default")
        category = data.get("category", "custom")
        code_type = data.get("code_type", "公式")
        code = data.get("code", "")
        direction = data.get("direction", "正向")
        asset_class = data.get("asset_class", "stock")
        description = data.get("description", "")
        tags = data.get("tags", [])
        builtin_name = data.get("builtin_name")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        with get_sync_session() as session:
            existing = (
                session.query(FactorDefinition)
                .filter(FactorDefinition.user_id == user_id, FactorDefinition.name == name)
                .first()
            )

            if existing:
                existing.code = code
                existing.code_type = code_type
                existing.category = category
                existing.direction = direction
                existing.asset_class = asset_class
                existing.description = description
                existing.tags = json.dumps(tags, ensure_ascii=False)
                existing.builtin_name = builtin_name
                existing.version = (existing.version or 0) + 1
                existing.updated_at = now
                session.flush()

                try:
                    sync_factor_to_file(name, code, code_type, category, description)
                except Exception as e:
                    logger.warning("[FactorService] 因子文件同步失败: %s", e)
                try:
                    register_custom_factor(name, code, code_type)
                except Exception as e:
                    logger.warning("[FactorService] 因子动态注册失败: %s", e)

                return {"id": existing.id, "name": existing.name, "version": existing.version, "updated": True}
            else:
                factor_id = f"fac_{name}_{int(datetime.now().timestamp())}"
                new_def = FactorDefinition(
                    id=factor_id,
                    user_id=user_id,
                    name=name,
                    description=description,
                    category=category,
                    code_type=code_type,
                    code=code,
                    direction=direction,
                    asset_class=asset_class,
                    tags=json.dumps(tags, ensure_ascii=False),
                    builtin_name=builtin_name,
                    created_at=now,
                    updated_at=now,
                )
                session.add(new_def)
                session.flush()

                try:
                    sync_factor_to_file(name, code, code_type, category, description)
                except Exception as e:
                    logger.warning("[FactorService] 因子文件同步失败: %s", e)
                try:
                    register_custom_factor(name, code, code_type)
                except Exception as e:
                    logger.warning("[FactorService] 因子动态注册失败: %s", e)

                return {"id": new_def.id, "name": new_def.name, "version": 1, "updated": False}

    def list_factor_definitions(self, category: str | None = None) -> dict[str, Any]:
        """列出用户因子定义。"""
        from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition
        from backend.src.db.engine import get_sync_session

        with get_sync_session() as session:
            query = session.query(FactorDefinition)
            if category:
                query = query.filter(FactorDefinition.category == category)
            query = query.order_by(FactorDefinition.updated_at.desc())

            items = []
            for row in query.all():
                raw_tags = row.tags
                if isinstance(raw_tags, str):
                    try:
                        raw_tags = json.loads(raw_tags)
                    except (ValueError, TypeError):
                        raw_tags = []
                elif raw_tags is None:
                    raw_tags = []
                items.append(
                    {
                        "id": row.id,
                        "name": row.name,
                        "description": row.description,
                        "category": row.category,
                        "code_type": row.code_type,
                        "code": row.code,
                        "direction": row.direction,
                        "asset_class": row.asset_class,
                        "tags": raw_tags,
                        "version": row.version,
                        "latest_ic_mean": row.latest_ic_mean,
                        "latest_icir": row.latest_icir,
                        "latest_grade": row.latest_grade,
                        "created_at": row.created_at,
                        "updated_at": row.updated_at,
                    }
                )
            return {"items": items, "total": len(items)}

    def get_factor_definition(self, factor_id: str) -> dict[str, Any] | None:
        """获取单个因子定义。"""
        from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition
        from backend.src.db.engine import get_sync_session

        with get_sync_session() as session:
            row = session.query(FactorDefinition).filter(FactorDefinition.id == factor_id).first()
            if row is None:
                return None
            raw_tags = row.tags
            if isinstance(raw_tags, str):
                try:
                    raw_tags = json.loads(raw_tags)
                except (ValueError, TypeError):
                    raw_tags = []
            elif raw_tags is None:
                raw_tags = []
            return {
                "id": row.id,
                "name": row.name,
                "description": row.description,
                "category": row.category,
                "code_type": row.code_type,
                "code": row.code,
                "direction": row.direction,
                "asset_class": row.asset_class,
                "version": row.version,
                "tags": raw_tags,
                "builtin_name": row.builtin_name,
                "latest_ic_mean": row.latest_ic_mean,
                "latest_icir": row.latest_icir,
                "latest_grade": row.latest_grade,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }

    def delete_factor_definition(self, factor_id: str) -> None:
        """删除因子定义。"""
        from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition
        from backend.src.db.engine import get_sync_session

        with get_sync_session() as session:
            row = session.query(FactorDefinition).filter(FactorDefinition.id == factor_id).first()
            if row is not None:
                session.delete(row)
                session.flush()

    def exec_python_factor(self, code: str, df: pd.DataFrame) -> pd.Series:
        return exec_python_factor(code, df)

    def get_editing_rules(self) -> dict[str, Any]:
        """从注册表自动生成编辑规则（单一事实来源）"""
        import inspect

        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import (
            FULL_REGISTRY,
            LEVEL0_REGISTRY,
            LEVEL1_REGISTRY,
            LEVEL2_REGISTRY,
        )

        level_labels = {0: "core", 1: "apply", 2: "indicator"}
        allowed_ops = []
        for op_name in sorted(FULL_REGISTRY.keys()):
            func = FULL_REGISTRY[op_name]
            if op_name in LEVEL0_REGISTRY:
                op_level = 0
            elif op_name in LEVEL1_REGISTRY:
                op_level = 1
            elif op_name in LEVEL2_REGISTRY:
                op_level = 2
            else:
                op_level = 0
            try:
                sig = inspect.signature(func)
                params = []
                for p_name, param in sig.parameters.items():
                    params.append(
                        {
                            "name": p_name,
                            "type": "Series"
                            if p_name.lower()
                            in ("s", "series", "close", "open", "high", "low", "volume", "vol", "amount")
                            else "int"
                            if "n" in p_name.lower() or "window" in p_name.lower() or "period" in p_name.lower()
                            else "float",
                            "required": param.default is inspect.Parameter.empty,
                            "default": str(param.default) if param.default is not inspect.Parameter.empty else None,
                            "description": "",
                        }
                    )
            except (ValueError, TypeError):
                params = []
            allowed_ops.append(
                {
                    "name": op_name,
                    "syntax": f"{op_name}({', '.join(p['name'] for p in params)})" if params else f"{op_name}(...)",
                    "parameters": params,
                    "return_type": "Series",
                    "category": level_labels.get(op_level, "core"),
                    "level": op_level,
                    "description": func.__doc__.strip().split("\n")[0] if func.__doc__ else op_name,
                    "example": "",
                }
            )

        formula_rules = {
            "allowed_operators": allowed_ops,
            "allowed_columns": [
                {"name": "CLOSE", "type": "Series[float]", "description": "收盘价"},
                {"name": "OPEN", "type": "Series[float]", "description": "开盘价"},
                {"name": "HIGH", "type": "Series[float]", "description": "最高价"},
                {"name": "LOW", "type": "Series[float]", "description": "最低价"},
                {"name": "VOLUME", "type": "Series[float]", "description": "成交量"},
                {"name": "AMOUNT", "type": "Series[float]", "description": "成交额"},
                {"name": "VOL", "type": "Series[float]", "description": "成交量（别名）"},
                {"name": "CAP", "type": "Series[float]", "description": "总市值"},
                {"name": "DATE", "type": "Series[str]", "description": "日期"},
                {"name": "CODE", "type": "Series[str]", "description": "证券代码"},
            ],
            "allowed_constants": [
                {"name": "nan", "type": "float", "value": "float('nan')"},
                {"name": "inf", "type": "float", "value": "float('inf')"},
                {"name": "True", "type": "bool", "value": "True"},
                {"name": "False", "type": "bool", "value": "False"},
                {"name": "None", "type": "NoneType", "value": "None"},
            ],
            "forbidden_patterns": [
                {"name": "no_import", "severity": "error", "message": "公式模式禁止 import 语句", "suggestion": None},
                {"name": "no_class_def", "severity": "error", "message": "公式模式禁止 class 定义", "suggestion": None},
                {
                    "name": "no_function_def",
                    "severity": "error",
                    "message": "公式模式禁止 def 定义",
                    "suggestion": "请使用内置算子组合",
                },
                {
                    "name": "no_unregistered_call",
                    "severity": "error",
                    "message": "使用了未注册的函数: {name}",
                    "suggestion": "查看可用算子列表",
                },
            ],
            "type_rules": [
                {"rule": "output_must_be_series", "message": "因子输出必须为数值序列", "check_method": "runtime"},
            ],
        }

        python_rules = {
            "allowed_imports": ["pandas", "numpy", "math", "statistics"],
            "forbidden_imports": [
                {"name": "no_os", "severity": "error", "message": "禁止导入 os 模块", "suggestion": "无需文件系统操作"},
                {"name": "no_sys", "severity": "error", "message": "禁止导入 sys 模块", "suggestion": None},
                {"name": "no_subprocess", "severity": "error", "message": "禁止导入 subprocess", "suggestion": None},
                {
                    "name": "no_socket",
                    "severity": "error",
                    "message": "禁止导入 socket/http",
                    "suggestion": "无需网络访问",
                },
                {"name": "no_pickle", "severity": "error", "message": "禁止导入 pickle", "suggestion": "安全限制"},
            ],
            "required_class_structure": {
                "base_class": "FactorBase",
                "required_methods": ["compute"],
                "compute_signature": "compute(self, df: pd.DataFrame) -> pd.Series",
            },
            "allowed_base_methods": ["compute"],
            "forbidden_builtins": [
                {"name": "no_exec", "severity": "error", "message": "禁止调用 exec()", "suggestion": None},
                {"name": "no_eval", "severity": "error", "message": "禁止调用 eval()", "suggestion": None},
                {"name": "no_open", "severity": "error", "message": "禁止调用 open()", "suggestion": "禁止文件操作"},
                {
                    "name": "no_globals",
                    "severity": "error",
                    "message": "禁止访问 globals()/locals()",
                    "suggestion": None,
                },
                {
                    "name": "no_getattr",
                    "severity": "warning",
                    "message": "不建议使用 getattr()",
                    "suggestion": "请直接访问属性",
                },
            ],
            "output_type_rule": {
                "rule": "compute_must_return_series",
                "message": "compute() 必须返回 pd.Series，长度与输入 DataFrame 一致",
                "check_method": "runtime",
            },
        }

        return {"formula": formula_rules, "python": python_rules}


# ── 单例获取 ──────────────────────────────────────────────────────────────────

_factor_service_instance: FactorService | None = None
_factor_service_lock = threading.Lock()


def get_factor_service() -> FactorService:
    """获取 FactorService 单例（线程安全，避免并发重入初始化）。"""
    global _factor_service_instance
    if _factor_service_instance is None:
        with _factor_service_lock:
            if _factor_service_instance is None:
                _factor_service_instance = FactorService()
    return _factor_service_instance
