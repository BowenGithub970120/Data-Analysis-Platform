"""CPI 预测全链路验证脚本: Excel -> DB -> Engine -> Forecast"""
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")

import pandas as pd

# 阶段1: Excel -> 解析 -> save_to_db
print("=" * 70)
print("阶段1: Excel 解析 + 数据库写入")
print("=" * 70)

from backend.src.apps.macro_analysis.infrastructure.repositories import MacroSourceRepository

repo = MacroSourceRepository()
with open(r"C:\Users\Scarcity\Desktop\CPI预测数据.xlsx", "rb") as f:
    content = f.read()

df = repo.load_excel_from_bytes(content, "CPI预测数据.xlsx")
print(f"  解析: {df.shape[0]} 月 x {df.shape[1]} 列")
print(f"  日期范围: {df.index[0].date()} ~ {df.index[-1].date()}")

# 非空统计
print()
print("  各列非空数据量:")
for col in df.columns:
    cnt = df[col].notna().sum()
    pct = cnt / len(df) * 100
    bar = "#" * int(pct / 5) + "." * (20 - int(pct / 5))
    print(f"    {col:20s} {cnt:4d}/{len(df):4d} ({pct:5.1f}%) {bar}")

# 写入数据库
print()
print("  写入数据库...")
try:
    repo.save_to_db()
    print("  [OK] save_to_db 成功")
except Exception as e:
    print(f"  [FAIL] save_to_db 失败: {e}")
    sys.exit(1)

# 阶段2: load_from_db -> 往返一致性
print()
print("=" * 70)
print("阶段2: 数据库读取 + 往返一致性")
print("=" * 70)

repo2 = MacroSourceRepository()
success = repo2.load_from_db()
print(f"  load_from_db: {'成功' if success else '失败'}")
if not success:
    print("  [FAIL] 数据库无数据")
    sys.exit(1)

df_db = repo2.dataframe
print(f"  数据库数据: {df_db.shape[0]} 月 x {df_db.shape[1]} 列")

orig_cols = set(df.columns)
db_cols = set(df_db.columns)
missing_in_db = orig_cols - db_cols
if missing_in_db:
    print(f"  [WARN] 往返丢失列: {missing_in_db}")
else:
    print(f"  [OK] 往返列一致性通过 ({len(orig_cols & db_cols)} 列匹配)")

orig_rows = len(df)
db_rows = len(df_db)
if orig_rows == db_rows:
    print(f"  [OK] 往返行数一致: {orig_rows} 行")
else:
    print(f"  [WARN] 行数差异: 解析={orig_rows}, 数据库={db_rows}")

# 阶段3: 模型预测链路验证
print()
print("=" * 70)
print("阶段3: 模型预测链路验证")
print("=" * 70)

from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import CPICpiForecast
from backend.src.apps.macro_analysis.domain.services import MacroAnalysisService

engine = CPICpiForecast()
service = MacroAnalysisService(engine=engine)

print("  调用 service.load_data()...")
try:
    service.load_data(df_db)
    print("  [OK] load_data 成功")
except Exception as e:
    print(f"  [FAIL] load_data 失败: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)

print(f"  引擎数据: {engine.data.shape[0]} 月 x {engine.data.shape[1]} 列")
fw_nn = engine.food_weight.notna().sum() if engine.food_weight is not None else 0
print(f"  food_weight: {engine.food_weight is not None} (非空={fw_nn})")
print(f"  sub_weights: {len(engine.sub_weights)} 个子项权重")
for k, v in engine.sub_weights.items():
    non_null = v.dropna().shape[0] if v is not None else 0
    last_val = v.dropna().iloc[-1] if v is not None and non_null > 0 else None
    print(f"    {k}: {non_null} 个有效值, 最后值={last_val}")

# 检查关键外生变量
print()
print("  外生变量检查:")
required_exog = ["veg_l3", "pork_l3", "crb_l1", "pmi_l1", "veg_l1", "pork_l1", "sow_l6"]
for col in required_exog:
    exists = col in engine.data.columns
    non_null = engine.data[col].notna().sum() if exists else 0
    status = "[OK]" if exists and non_null > 0 else "[WARN]"
    print(f"    {col:15s} {'存在' if exists else '缺失'} ({non_null} 非空) {status}")

# 检查子项模型所需数据
print()
print("  子项模型数据检查:")
from backend.src.apps.macro_analysis.infrastructure.cpi_engine.config import (
    SUB_ENDOG_MAP,
    SUB_EXOG_FALLBACK,
)

for endog_col, exog_col in SUB_ENDOG_MAP.items():
    endog_exists = endog_col in engine.data.columns
    endog_nn = engine.data[endog_col].notna().sum() if endog_exists else 0
    resolved = exog_col
    if exog_col not in engine.data.columns:
        resolved = SUB_EXOG_FALLBACK.get(exog_col, exog_col)
    exog_exists = resolved in engine.data.columns
    exog_nn = engine.data[resolved].notna().sum() if exog_exists else 0
    status = "[OK]" if endog_exists and endog_nn > 0 else "[WARN]"
    fb = f" -> 回退 {resolved}" if resolved != exog_col else ""
    print(f"    {endog_col:20s} ({endog_nn:3d} 非空) <- {exog_col}{fb} ({exog_nn} 非空) {status}")

# 阶段4: 模型训练
print()
print("=" * 70)
print("阶段4: 模型训练测试 (方案A sub_synthesis)")
print("=" * 70)

engine.food_sub_mode = "sub_synthesis"
engine.best_long_exog = {
    "food": ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"],
    "nonfood": ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"],
}

print("  训练长期模型...")
try:
    engine.train_long_model(end_date=None)
    mf = "已训练" if engine.model_food_long else "失败"
    mn = "已训练" if engine.model_nonfood_long else "失败"
    print(f"  [OK] train_long_model 成功")
    print(f"    model_food_long: {mf}")
    print(f"    model_nonfood_long: {mn}")
    print(f"    train_end_date: {engine.train_end_date}")
except Exception as e:
    print(f"  [FAIL] train_long_model 失败: {e}")
    import traceback

    traceback.print_exc()

# 子项模型
print()
print("  训练子项模型...")
try:
    engine.grid_search_sub_orders()
    engine.train_sub_models()
    trained = {k: v is not None for k, v in engine.sub_models.items()}
    ok_cnt = sum(trained.values())
    print(f"  [OK] 子项模型: {ok_cnt}/{len(trained)} 已训练")
    for k, v in trained.items():
        print(f"    {k}: {'[OK]' if v else '[FAIL]'}")
except Exception as e:
    print(f"  [FAIL] 子项模型失败: {e}")
    import traceback

    traceback.print_exc()

# 阶段5: 预测执行
print()
print("=" * 70)
print("阶段5: 预测执行 (12步前瞻)")
print("=" * 70)

try:
    exog_fut = engine.predict_exog_future(steps=12)
    nan_cnt = exog_fut.isna().sum().sum()
    print(f"  [OK] predict_exog_future: {exog_fut.shape[0]} 行 x {exog_fut.shape[1]} 列")
    print(f"    列: {list(exog_fut.columns)}")
    print(f"    NaN检查: {nan_cnt} 个NaN")
except Exception as e:
    print(f"  [FAIL] predict_exog_future 失败: {e}")
    import traceback

    traceback.print_exc()

try:
    pred_df = engine.forecast_long_cpi(steps=12, exog_fut=exog_fut)
    print(f"  [OK] forecast_long_cpi 成功: {pred_df.shape[0]} 月")
    print(f"    列: {list(pred_df.columns)}")
    print()
    print("    预测结果预览:")
    for dt in pred_df.index[:6]:
        cpi = pred_df.loc[dt, "cpi_ring"]
        yoy = pred_df.loc[dt, "cpi_yoy"]
        print(f"      {dt.strftime('%Y-%m')}: CPI环比={cpi:.4f}%  CPI同比={yoy:.2f}%")
    print("      ...")
    for dt in pred_df.index[-3:]:
        cpi = pred_df.loc[dt, "cpi_ring"]
        yoy = pred_df.loc[dt, "cpi_yoy"]
        print(f"      {dt.strftime('%Y-%m')}: CPI环比={cpi:.4f}%  CPI同比={yoy:.2f}%")
except Exception as e:
    print(f"  [FAIL] forecast_long_cpi 失败: {e}")
    import traceback

    traceback.print_exc()

print()
print("=" * 70)
print("验证完成")
print("=" * 70)
