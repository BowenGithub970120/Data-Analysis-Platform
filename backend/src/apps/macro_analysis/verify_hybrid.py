"""CPI Hybrid 模式端到端验证脚本。

验证内容：
  1. 训练流程 — hybrid 模式初始化，train_long_model，验证 sub_model_types / hybrid_sub_models
  2. 预测流程 — forecast_long_cpi 返回结构 cpi_ring/cpi_yoy/lower/upper，数值合理性
  3. 拟合值 — get_prediction 返回 cpi_ring 列，行数 > 0
  4. hw_synthesis deprecated 警告 — 验证日志中 "hw_synthesis 模式已废弃" 出现
  5. Pytest 回归 — 运行 pytest tests/ -k "cpi" 并记录通过/失败
  6. 完整流程脚本（本文件）

用法:
    cd backend/
    python src/apps/macro_analysis/verify_hybrid.py
"""

import logging
import os
import subprocess
import sys
import time

import pandas as pd

from backend.src.shared.core.paths import BACKEND_DIR

# ── 确保 backend 在 sys.path 中（使 src.apps... 可导入）──
PROJECT_ROOT = BACKEND_DIR  # backend/
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 同时将 src/ 加入路径，支持两种导入方式
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# ── 日志设置 ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("verify_hybrid")

# ── 全局结果跟踪 ──
RESULTS = {"passed": 0, "failed": 0, "errors": []}


def record(step: str, passed: bool, detail: str = ""):
    """记录一个验证步骤的结果。"""
    RESULTS["passed" if passed else "failed"] += 1
    status = "✓ PASS" if passed else "✗ FAIL"
    msg = f"{status} | {step}"
    if detail:
        msg += f" | {detail}"
    logger.info(msg)
    if not passed:
        RESULTS["errors"].append((step, detail))


# ═══════════════════════════════════════════════════════════════
#  辅助：加载真实数据
# ═══════════════════════════════════════════════════════════════


def load_real_data():
    """使用 MacroSourceRepository 加载上传的宏观数据 Excel。"""
    data_path = PROJECT_ROOT.parent / "data" / "uploaded_macro_source.xlsx"
    if not data_path.exists():
        logger.error("数据文件不存在: %s", data_path)
        return None, None

    from src.apps.macro_analysis.infrastructure.repositories import MacroSourceRepository

    repo = MacroSourceRepository()
    try:
        df = repo.load_excel(str(data_path))
        logger.info("数据加载完成: %d 行, %d 列", len(df), len(df.columns))
        logger.info("日期范围: %s ~ %s", df.index.min().date(), df.index.max().date())
    except Exception as e:
        logger.error("数据加载失败: %s", e)
        return None, None

    # 构建 weight_df：从数据中提取权重列
    weight_cols_in_data = [
        "food_weight",
        "pork_weight",
        "meat_weight",
        "egg_weight",
        "aquatic_weight",
        "vegetable_weight",
        "fruit_weight",
    ]
    weight_data = {}
    data_cols_to_drop = []
    for wc in weight_cols_in_data:
        if wc in df.columns:
            weight_data[wc] = df[wc]
            data_cols_to_drop.append(wc)

    weight_df = pd.DataFrame(weight_data, index=df.index) if weight_data else None

    # 从数据中移除权重列（避免 load_data 时重复处理）
    df_clean = df.drop(columns=data_cols_to_drop, errors="ignore")

    # 确保关键列存在
    required_cols = ["cpi_ring", "non_food_ring", "food_ring"]
    missing = [c for c in required_cols if c not in df_clean.columns]
    if missing:
        logger.error("缺少关键列: %s", missing)
        return None, None

    return df_clean, weight_df


# ═══════════════════════════════════════════════════════════════
#  步骤 1: 训练流程验证
# ═══════════════════════════════════════════════════════════════


def verify_training():
    """验证 hybrid 模式训练流程。"""
    logger.info("=" * 60)
    logger.info("步骤 1: 训练流程验证")
    logger.info("=" * 60)

    from src.apps.macro_analysis.infrastructure.cpi_engine.engine import CPICpiForecast

    engine = CPICpiForecast()
    engine.food_sub_mode = "hybrid"

    # 加载数据
    data, weight_df = load_real_data()
    if data is None:
        record("1.0 数据加载", False, "无法加载数据文件")
        return engine, data, weight_df

    record("1.0 数据加载", True, f"{len(data)} 行, {len(data.columns)} 列")

    # 通过 services 层的方式加载（处理 spring 因子等）
    try:
        engine.load_data(data, weight_df)
        record("1.1 load_data", True)
    except Exception as e:
        record("1.1 load_data", False, str(e))
        return engine, data, weight_df

    # 验证数据预处理后的状态
    try:
        assert engine.data is not None, "engine.data 为 None"
        assert engine.data_raw is not None, "engine.data_raw 为 None"
        assert "spring_pre" in engine.data.columns, "缺少 spring_pre"
        record("1.2 数据预处理", True, f"data shape={engine.data.shape}")
    except AssertionError as e:
        record("1.2 数据预处理", False, str(e))
        return engine, data, weight_df

    # 训练 hybrid 模型
    try:
        engine.train_long_model(end_date=None)
        record("1.3 train_long_model(hybrid)", True, "训练完成")
    except Exception as e:
        record("1.3 train_long_model(hybrid)", False, str(e))
        return engine, data, weight_df

    # 验证 sub_model_types 非空
    try:
        assert engine.sub_model_types, "sub_model_types 为空"
        assert len(engine.sub_model_types) > 0, "sub_model_types 长度为 0"
        record("1.4 sub_model_types 非空", True, f"{len(engine.sub_model_types)} 个子项")
    except AssertionError as e:
        record("1.4 sub_model_types 非空", False, str(e))

    # 验证 hybrid_sub_models 非空
    try:
        assert engine.hybrid_sub_models, "hybrid_sub_models 为空"
        assert len(engine.hybrid_sub_models) > 0, "hybrid_sub_models 长度为 0"
        record("1.5 hybrid_sub_models 非空", True, f"{len(engine.hybrid_sub_models)} 个子项")
    except AssertionError as e:
        record("1.5 hybrid_sub_models 非空", False, str(e))

    # 打印 model_type 分布
    sarimax_count = sum(1 for v in engine.sub_model_types.values() if v == "sarimax")
    hw_count = sum(1 for v in engine.sub_model_types.values() if v == "hw")
    logger.info("  model_type 分布: SARIMAX=%d, HW=%d", sarimax_count, hw_count)
    for endog_col, mtype in sorted(engine.sub_model_types.items()):
        has_model = engine.hybrid_sub_models.get(endog_col) is not None
        logger.info("    %-25s → %-8s | model=%s", endog_col, mtype, "✓" if has_model else "✗")

    # 至少有一个 sarimax 或 hw
    try:
        assert sarimax_count + hw_count > 0, "没有任何成功训练的子项模型"
        record("1.6 至少一个子项模型训练成功", True, f"SARIMAX={sarimax_count}, HW={hw_count}")
    except AssertionError as e:
        record("1.6 至少一个子项模型训练成功", False, str(e))

    return engine, data, weight_df


# ═══════════════════════════════════════════════════════════════
#  步骤 2: 预测流程验证
# ═══════════════════════════════════════════════════════════════


def verify_forecast(engine):
    """验证 hybrid 模式预测流程。"""
    logger.info("=" * 60)
    logger.info("步骤 2: 预测流程验证")
    logger.info("=" * 60)

    if engine is None:
        record("2.0 引擎可用", False, "engine 为 None，跳过预测验证")
        return

    try:
        pred_df = engine.forecast_long_cpi(steps=6)
        record("2.1 forecast_long_cpi 调用成功", True, f"shape={pred_df.shape}")
    except Exception as e:
        record("2.1 forecast_long_cpi 调用", False, str(e))
        return

    # 验证必要列
    required_cols = ["cpi_ring", "cpi_yoy", "lower", "upper"]
    for col in required_cols:
        try:
            assert col in pred_df.columns, f"缺少列: {col}"
            record(f"2.2 列 {col} 存在", True)
        except AssertionError as e:
            record(f"2.2 列 {col} 存在", False, str(e))

    # 验证数值合理性：环比 -2~+2
    try:
        cpi_ring_vals = pred_df["cpi_ring"].dropna()
        if len(cpi_ring_vals) > 0:
            in_range = ((cpi_ring_vals >= -2.0) & (cpi_ring_vals <= 2.0)).all()
            record(
                "2.3 cpi_ring 环比范围 [-2, +2]",
                in_range,
                f"min={cpi_ring_vals.min():.4f}, max={cpi_ring_vals.max():.4f}",
            )
        else:
            record("2.3 cpi_ring 环比范围", False, "cpi_ring 全为 NaN")
    except Exception as e:
        record("2.3 cpi_ring 环比范围", False, str(e))

    # 验证数值合理性：同比 -10~+10
    try:
        cpi_yoy_vals = pred_df["cpi_yoy"].dropna()
        if len(cpi_yoy_vals) > 0:
            in_range = ((cpi_yoy_vals >= -10.0) & (cpi_yoy_vals <= 10.0)).all()
            record(
                "2.4 cpi_yoy 同比范围 [-10, +10]",
                in_range,
                f"min={cpi_yoy_vals.min():.4f}, max={cpi_yoy_vals.max():.4f}",
            )
        else:
            record("2.4 cpi_yoy 同比范围", False, "cpi_yoy 全为 NaN")
    except Exception as e:
        record("2.4 cpi_yoy 同比范围", False, str(e))

    # 验证 lower <= cpi_ring <= upper
    try:
        valid = pred_df[["cpi_ring", "lower", "upper"]].dropna()
        if len(valid) > 0:
            order_ok = (valid["lower"] <= valid["cpi_ring"]).all() and (valid["cpi_ring"] <= valid["upper"]).all()
            record("2.5 lower <= cpi_ring <= upper", order_ok)
        else:
            record("2.5 lower <= cpi_ring <= upper", False, "无有效数据行")
    except Exception as e:
        record("2.5 lower <= cpi_ring <= upper", False, str(e))

    # 打印预测摘要
    logger.info("预测摘要 (未来 %d 期):", len(pred_df))
    for col in ["cpi_ring", "cpi_yoy", "lower", "upper"]:
        if col in pred_df.columns:
            vals = pred_df[col].dropna()
            if len(vals) > 0:
                logger.info("  %-12s | mean=%.4f | min=%.4f | max=%.4f", col, vals.mean(), vals.min(), vals.max())

    return pred_df


# ═══════════════════════════════════════════════════════════════
#  步骤 3: 拟合值验证
# ═══════════════════════════════════════════════════════════════


def verify_fitted(engine):
    """验证 get_prediction 拟合值。"""
    logger.info("=" * 60)
    logger.info("步骤 3: 拟合值验证")
    logger.info("=" * 60)

    try:
        fitted_df = engine.get_prediction()
        record("3.1 get_prediction 调用成功", True, f"shape={fitted_df.shape}")
    except Exception as e:
        record("3.1 get_prediction 调用", False, str(e))
        return

    # 如果 fitted_df 为空
    if fitted_df.empty or len(fitted_df.columns) == 0:
        record("3.2 fitted 包含 cpi_ring 列", False, "DataFrame 为空")
        record("3.3 fitted 行数 > 0", False, "DataFrame 为空")
        return

    # 验证包含 cpi_ring 列
    try:
        assert "cpi_ring" in fitted_df.columns, f"缺少 cpi_ring 列，现有列: {fitted_df.columns.tolist()}"
        record("3.2 fitted 包含 cpi_ring 列", True)
    except AssertionError as e:
        record("3.2 fitted 包含 cpi_ring 列", False, str(e))

    # 验证行数 > 0
    try:
        assert len(fitted_df) > 0, f"fitted_df 行数为 {len(fitted_df)}"
        record("3.3 fitted 行数 > 0", True, f"{len(fitted_df)} 行")
    except AssertionError as e:
        record("3.3 fitted 行数 > 0", False, str(e))

    # 验证 cpi_ring 不全为 NaN
    if "cpi_ring" in fitted_df.columns:
        try:
            valid_count = fitted_df["cpi_ring"].notna().sum()
            assert valid_count > 0, "cpi_ring 全为 NaN"
            record("3.4 fitted cpi_ring 有有效值", True, f"{valid_count}/{len(fitted_df)} 有效")
        except AssertionError as e:
            record("3.4 fitted cpi_ring 有有效值", False, str(e))

    # 打印拟合值统计
    cpi_vals = fitted_df["cpi_ring"].dropna()
    if len(cpi_vals) > 0:
        logger.info(
            "拟合值统计: mean=%.4f, std=%.4f, min=%.4f, max=%.4f",
            cpi_vals.mean(),
            cpi_vals.std(),
            cpi_vals.min(),
            cpi_vals.max(),
        )

    return fitted_df


# ═══════════════════════════════════════════════════════════════
#  步骤 4: hw_synthesis deprecated 警告验证
# ═══════════════════════════════════════════════════════════════


def verify_hw_synthesis_deprecated():
    """验证 hw_synthesis 模式的 deprecated 警告。"""
    logger.info("=" * 60)
    logger.info("步骤 4: hw_synthesis deprecated 警告验证")
    logger.info("=" * 60)

    from src.apps.macro_analysis.infrastructure.cpi_engine.engine import CPICpiForecast

    engine = CPICpiForecast()
    engine.food_sub_mode = "hw_synthesis"

    # 加载数据
    data, weight_df = load_real_data()
    if data is None:
        record("4.0 hw_synthesis 数据加载", False, "无法加载数据")
        return

    try:
        engine.load_data(data, weight_df)
    except Exception as e:
        record("4.0 hw_synthesis load_data", False, str(e))
        return

    # 捕获日志
    import io

    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    handler.setLevel(logging.WARNING)
    hw_logger = logging.getLogger("backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine")
    hw_logger.addHandler(handler)
    original_level = hw_logger.level
    hw_logger.setLevel(logging.WARNING)

    try:
        engine.train_long_model(end_date=None)
        record("4.1 hw_synthesis train_long_model", True, "训练完成")
    except Exception as e:
        record("4.1 hw_synthesis train_long_model", False, str(e))
    finally:
        hw_logger.removeHandler(handler)
        hw_logger.setLevel(original_level)

    log_output = log_stream.getvalue()

    # 检查 deprecated 警告
    try:
        assert "hw_synthesis 模式已废弃" in log_output, f"未找到 deprecated 警告。日志内容: {log_output[:500]}"
        record("4.2 hw_synthesis deprecated 警告", True)
    except AssertionError as e:
        record("4.2 hw_synthesis deprecated 警告", False, str(e))


# ═══════════════════════════════════════════════════════════════
#  步骤 5: Pytest 回归
# ═══════════════════════════════════════════════════════════════


def run_pytest_regression():
    """运行现有 CPI 相关测试。"""
    logger.info("=" * 60)
    logger.info("步骤 5: Pytest 回归测试")
    logger.info("=" * 60)

    backend_dir = PROJECT_ROOT
    test_dir = backend_dir / "src" / "apps" / "macro_analysis" / "tests"

    # 查找 Python 可执行文件
    python_exe = os.environ.get("PYTHON_EXE", sys.executable)

    cmd = [
        python_exe,
        "-m",
        "pytest",
        str(test_dir),
        "-k",
        "cpi or test_forecaster or test_import",
        "--tb=short",
        "-q",
        "--timeout=300",
    ]

    logger.info("运行命令: %s", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            cwd=str(backend_dir),
            capture_output=True,
            text=True,
            timeout=600,  # 10 分钟超时
            env={**os.environ, "PYTHONPATH": str(backend_dir)},
        )
        logger.info("Pytest stdout:\n%s", result.stdout[-2000:])
        if result.stderr:
            logger.warning("Pytest stderr:\n%s", result.stderr[-1000:])

        # 解析结果
        passed = 0
        failed = 0
        for line in result.stdout.split("\n"):
            if "passed" in line and "failed" in line:
                logger.info("测试结果: %s", line.strip())
                # 尝试解析数字
                import re

                p = re.search(r"(\d+)\s+passed", line)
                f = re.search(r"(\d+)\s+failed", line)
                if p:
                    passed = int(p.group(1))
                if f:
                    failed = int(f.group(1))

        record("5.1 Pytest 运行完成", True, f"{passed} passed, {failed} failed")
        if failed > 0:
            record("5.2 无新增失败", False, f"有 {failed} 个测试失败，请检查")

    except subprocess.TimeoutExpired:
        record("5.1 Pytest 运行", False, "超时 (>600s)")
    except FileNotFoundError:
        record("5.1 Pytest 运行", False, f"找不到 pytest 或 Python: {python_exe}")
    except Exception as e:
        record("5.1 Pytest 运行", False, str(e))


# ═══════════════════════════════════════════════════════════════
#  主流程
# ═══════════════════════════════════════════════════════════════


def main():
    logger.info("=" * 60)
    logger.info("CPI Hybrid 模式端到端验证")
    logger.info("=" * 60)
    start_time = time.time()

    # ── 步骤 1: 训练流程 ──
    engine, data, weight_df = verify_training()

    # ── 步骤 2: 预测流程 ──
    if engine is not None:
        verify_forecast(engine)

    # ── 步骤 3: 拟合值 ──
    if engine is not None:
        verify_fitted(engine)

    # ── 步骤 4: hw_synthesis deprecated ──
    verify_hw_synthesis_deprecated()

    # ── 步骤 5: Pytest 回归 ──
    run_pytest_regression()

    # ── 汇总报告 ──
    elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info("验证汇总报告")
    logger.info("=" * 60)
    logger.info(
        "总步骤: %d | 通过: %d | 失败: %d", RESULTS["passed"] + RESULTS["failed"], RESULTS["passed"], RESULTS["failed"]
    )
    logger.info("耗时: %.1f 秒", elapsed)

    if RESULTS["errors"]:
        logger.info("失败详情:")
        for step, detail in RESULTS["errors"]:
            logger.info("  ✗ %s: %s", step, detail)

    if RESULTS["failed"] == 0:
        logger.info("✓ 所有验证步骤通过！")
    else:
        logger.warning("✗ 有 %d 个验证步骤失败", RESULTS["failed"])

    return RESULTS["failed"] == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
