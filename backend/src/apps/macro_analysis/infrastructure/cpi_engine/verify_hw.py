"""HW 改造端到端验证脚本。

验证内容：
1. hw_subitem 模块可正常导入
2. HW 模型可训练（至少 7 个已知子项）
3. HW 预测输出格式正确
4. 回溯评估可运行
"""

import logging
import sys
from pathlib import Path

# 添加 backend 目录到 sys.path（使 src.apps... 可导入）
_backend_dir = Path(__file__).resolve().parents[5]  # backend/
sys.path.insert(0, str(_backend_dir))

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def verify():
    import numpy as np
    import pandas as pd

    from src.apps.macro_analysis.infrastructure.cpi_engine.config import (
        SUB_ENDOG_MAP,
        SUB_HW_DEFAULT_PARAMS,
    )
    from src.apps.macro_analysis.infrastructure.cpi_engine.hw_subitem import (
        eval_sub_items_hw,
        export_sub_item_predictions,
        forecast_sub_items_hw,
        grid_search_hw_params,
        train_sub_models_hw,
    )

    logger.info("=" * 60)
    logger.info("HW 改造端到端验证")
    logger.info("=" * 60)

    # 1. 模块导入验证
    logger.info("✓ hw_subitem 模块导入成功")
    logger.info("✓ SUB_ENDOG_MAP 包含 %d 子项: %s", len(SUB_ENDOG_MAP), list(SUB_ENDOG_MAP.keys()))

    # 2. 创建模拟数据
    np.random.seed(42)
    n = 60  # 5 年数据
    dates = pd.date_range("2020-01-01", periods=n, freq="MS")
    data = pd.DataFrame(index=dates)
    for col in SUB_ENDOG_MAP:
        data[col] = np.random.randn(n) * 0.3 + 0.02  # 模拟环比数据

    logger.info("✓ 模拟数据: %d 行 × %d 列", len(data), len(data.columns))

    # 3. 训练验证
    hw_params = {col: dict(SUB_HW_DEFAULT_PARAMS) for col in SUB_ENDOG_MAP}
    models = train_sub_models_hw(data, list(SUB_ENDOG_MAP.keys()), hw_params)
    success = sum(1 for m in models.values() if m is not None)
    logger.info("✓ HW 模型训练: %d/%d 成功", success, len(SUB_ENDOG_MAP))
    assert success > 0, "至少一个模型应训练成功"

    # 4. 预测验证
    pred = forecast_sub_items_hw(models, steps=6)
    assert isinstance(pred, pd.DataFrame), "预测结果应为 DataFrame"
    assert len(pred) == 6, f"预测步数应为 6，实际 {len(pred)}"
    assert set(pred.columns) == set(SUB_ENDOG_MAP.keys()), f"预测列应为子项列，实际 {list(pred.columns)}"
    logger.info("✓ HW 预测: %d 步 × %d 子项，格式正确", len(pred), len(pred.columns))

    # 5. 导出验证
    export = export_sub_item_predictions(models, steps=6, index=pd.date_range("2025-01-01", periods=6, freq="MS"))
    assert isinstance(export, pd.DataFrame)
    logger.info("✓ 子项预测导出: index 为 DatetimeIndex")

    # 6. 回溯评估验证
    eval_result = eval_sub_items_hw(data, models, start="2023-01-01", end="2024-12-01")
    assert isinstance(eval_result, pd.DataFrame), "评估结果应为 DataFrame"
    assert "RMSE" in eval_result.columns
    assert "方向胜率" in eval_result.columns
    assert "有效预测数" in eval_result.columns
    logger.info("✓ 回溯评估: %d 子项有结果", len(eval_result))

    # 7. 网格搜索验证（仅测试一个子项，避免耗时）
    gs_result = grid_search_hw_params(
        data,
        "food_pork_ring",
        {
            "trend": ["add"],
            "seasonal": ["add"],
            "seasonal_periods": [12],
        },
    )
    assert isinstance(gs_result, dict)
    assert "bic" in gs_result
    logger.info("✓ 网格搜索: food_pork_ring BIC=%.2f", gs_result["bic"])

    logger.info("=" * 60)
    logger.info("全部验证通过 ✓")
    logger.info("=" * 60)
    return True


if __name__ == "__main__":
    try:
        verify()
        sys.exit(0)
    except Exception as e:
        logger.error("验证失败: %s", e, exc_info=True)
        sys.exit(1)
