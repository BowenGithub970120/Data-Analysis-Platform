"""临时脚本：直接运行 CPI 预测并输出结果，不依赖 HTTP 服务器"""

import sys
import os
import json
import traceback

sys.path.insert(0, "C:/Users/Scarcity/Desktop/Data-analysis")

from backend.src.apps.macro_analysis.api.controllers import (
    _service, _repository, _command_handler, _report_to_response,
)
from backend.src.apps.macro_analysis.domain.entities import MacroForecastConfig
from backend.src.apps.macro_analysis.application.commands import TrainAndForecastCommand


def run_forecast():
    print("=" * 60)
    print("CPI 预测引擎 — 直接运行测试")
    print("=" * 60)

    # Step 1: 加载数据
    print("\n[1] 加载数据...")
    if not _service.is_data_loaded:
        ok = _repository.load_from_db()
        if not ok:
            ok = _repository.auto_load_from_disk()
        if _repository.dataframe is not None:
            _service.load_data(_repository.dataframe)
            print(f"    数据加载成功: {_repository.dataframe.shape}")
        else:
            print("    数据加载失败: 无可用数据源")
            return
    else:
        print(f"    数据已加载: {len(_service.data)} 行")

    # Step 2: 执行预测
    print("\n[2] 执行预测...")
    config = MacroForecastConfig()
    command = TrainAndForecastCommand(config=config)
    try:
        report = _command_handler.handle_train_and_forecast(command)
        response = _report_to_response(report)
    except Exception as e:
        print(f"    预测失败: {e}")
        traceback.print_exc()
        return

    # Step 3: 输出结果
    print("\n[3] 预测结果:")
    print(f"    预测点数: {len(response.forecast)}")
    print(f"    CPI同比点数: {len(response.cpi_yoy)}")
    print(f"    子项预测数: {len(response.sub_item_forecasts)}")
    print(f"    子项指标数: {response.sub_item_metrics}")
    print(f"    全年累计涨幅: {response.annual_growth}")
    print(f"    方向准确率: {response.direction_accuracy}")
    print(f"    有效方向数: {response.valid_count}")

    # 详细输出每个预测点
    print("\n[4] 预测明细 (date | cpi_ring | food_ring | nonfood_ring | forecast | fitted | lower | upper):")
    for p in response.forecast:
        f_val = f"{p.forecast:.4f}" if p.forecast is not None else "None"
        f_fit = f"{p.fitted:.4f}" if p.fitted is not None else "None"
        print(f"    {p.date} | {p.cpi_ring:+.4f} | {p.food_ring:+.4f} | {p.nonfood_ring:+.4f} | {f_val} | {f_fit}")

    # 子项预测
    if response.sub_item_forecasts:
        print("\n[5] 子项预测明细:")
        sub_items = {}
        for sf in response.sub_item_forecasts:
            if sf.sub_item not in sub_items:
                sub_items[sf.sub_item] = []
            sub_items[sf.sub_item].append(sf)

        for item_name, points in sub_items.items():
            has_forecast = any(p.forecast is not None for p in points)
            status = "✓ 有预测" if has_forecast else "✗ 无预测"
            print(f"    {item_name}: {len(points)} 个点, {status}")
            if has_forecast:
                for p in points[:3]:
                    fv = f"{p.forecast:.4f}" if p.forecast is not None else "None"
                    print(f"        {p.date} | actual={p.actual} fitted={p.fitted} forecast={fv}")

    # 子项指标
    if response.sub_item_metrics:
        print("\n[6] 子项模型指标:")
        for m in response.sub_item_metrics:
            print(f"    {m.sub_item}: RMSE={m.rmse} DA={m.direction_accuracy} N={m.valid_count}")

    # NaN 检查
    print("\n[7] NaN 检查:")
    nan_dates = [p for p in response.forecast if p.forecast is None and p.date > p.fitted]
    nan_food = [p for p in response.forecast if p.food_ring is None]
    nan_nonfood = [p for p in response.forecast if p.nonfood_ring is None]
    print(f"    forecast=NaN 的日期: {len(nan_dates)} ({[p.date for p in nan_dates]})")
    print(f"    food_ring=NaN 的日期: {len(nan_food)}")
    print(f"    nonfood_ring=NaN 的日期: {len(nan_nonfood)}")

    print("\n" + "=" * 60)
    print("预测完成!")
    print("=" * 60)


if __name__ == "__main__":
    run_forecast()
