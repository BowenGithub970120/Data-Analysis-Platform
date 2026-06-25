import json
import sys
from pathlib import Path

ROOT = Path(r"c:/Users/Scarcity/Desktop/art-supabase-pro-master")
sys.path.insert(0, str(ROOT))

from backend.services.market_insight_service import (  # noqa: E402
    get_market_insight_history_table,
    get_market_insight_source_config,
    sync_market_insight_excel_to_sqlite,
)

excel_path = get_market_insight_source_config()["excel_path"]
print("SYNC", sync_market_insight_excel_to_sqlite(excel_path))
for sheet in ["商务部", "汇易网", "海关总署"]:
    data = get_market_insight_history_table(sheet_name=sheet)
    print("\nSHEET", sheet)
    print(
        json.dumps(
            {
                "sheet_name": data["sheet_name"],
                "sheet_options": data["sheet_options"],
                "pagination": data["pagination"],
                "first_pivot_row": (data["pivot_rows"] or [None])[0],
            },
            ensure_ascii=False,
        )[:2000]
    )
