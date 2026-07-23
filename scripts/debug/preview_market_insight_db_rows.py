import sqlite3
from pathlib import Path

import pandas as pd

conn = sqlite3.connect(str(Path(__file__).resolve().parent.parent.parent / "database/data/market_insight.db"))
for table in ["market_insight_mofcom", "market_insight_huiyi", "market_insight_customs"]:
    df = pd.read_sql_query(f'SELECT * FROM "{table}" LIMIT 3', conn)
    print("\nTABLE", table)
    print(df.head().to_string())
