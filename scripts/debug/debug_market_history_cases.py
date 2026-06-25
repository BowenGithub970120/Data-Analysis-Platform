import json
import sys
from pathlib import Path

ROOT = Path(r"c:/Users/Scarcity/Desktop/art-supabase-pro-master")
sys.path.insert(0, str(ROOT))

from backend.services.market_insight_service import get_market_insight_history_table  # noqa: E402

cases = [
    {},
    {"sheet_name": "商务部"},
    {"sheet_name": "汇易网"},
    {"sheet_name": "海关总署"},
    {"sheet_name": "汇易网", "filters": {"region_scope": ["country"]}},
    {"sheet_name": "海关总署", "filters": {"metric_name": ["进口数量"]}},
    {
        "sheet_name": "商务部",
        "filters": {"product_category": ["牛肉"], "metric_name": ["到港数量"], "caliber": ["当期值"]},
    },
]

for case in cases:
    print("\nCASE", case)
    try:
        data = get_market_insight_history_table(**case)
        print("OK sheet=", data.get("sheet_name"))
        print("pivot_rows=", len(data.get("pivot_rows") or []))
        print("filter_options=", json.dumps(data.get("filter_options"), ensure_ascii=False)[:600])
        print("pivot_config=", json.dumps(data.get("pivot_config"), ensure_ascii=False)[:600])
    except Exception as exc:
        print("ERR", type(exc).__name__, str(exc))
