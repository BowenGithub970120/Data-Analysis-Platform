import sys
import os
sys.path.insert(0, os.path.abspath('.'))
from backend.services.market_insight.result_builder import _build_market_insight_result
from backend.services.market_insight.excel_parser import build_dataset
import pandas as pd
from backend.services.market_insight.config import get_market_insight_runtime_config

def main():
    excel_path = "C:/Users/Scarcity/Desktop/进口数据预测/牛肉进口数量当月值等.xlsx"
    df = pd.read_excel(excel_path)
    full_df, monthly_df, _, _ = build_dataset(df)
    
    runtime_config = get_market_insight_runtime_config()
    
    # 模拟历史窗口为 24
    res = _build_market_insight_result(
        monthly_df=monthly_df,
        used_columns=[],
        unused_columns=[],
        ranked_unused=pd.DataFrame(),
        history_window=24,
        horizon=6,
        model_mode="auto",
        target_month=None,
        backcast_targets=None,
        seasonal_period=12,
        seasonal_model="additive",
        source_config={},
        quality={},
    )
    
    print("totalSeriesRows length:", len(res["totalSeriesRows"]))
    # 应该等于 24 + 6 = 30
    # 但是因为 effective_horizon 是 max(horizon, 12)，所以可能是 24 + 12 = 36

if __name__ == '__main__':
    main()
