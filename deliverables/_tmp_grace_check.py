"""检查本地 GRACE CSV 的截止日期和牧区覆盖。"""
import csv

CSV = r"c:\Users\Scarcity\Desktop\Data-analysis\data\grace\GSFC.glb.200204_202603_RL06v2.0_OBP-ICE6GD.csv"

with open(CSV, newline="") as f:
    reader = csv.reader(f)
    header = next(reader)
    print(f"header cols={len(header)}")
    print(f"first date col: {header[2]}")
    print(f"last date col: {header[-1]}")
    rows = list(reader)
    print(f"data rows={len(rows)}")
    # 检查每个牧区
    regions = {}
    for r in rows:
        try:
            lat, lon = float(r[0]), float(r[1])
            for reg, (rl, rn) in {
                "brazil_cerrado": (-15, -50),
                "argentina_pampas": (-34, -62),
                "australia_qld": (-22, 144),
                "australia_nsw": (-32, 147),
                "us_central": (37, -98),
                "uruguay": (-33, -56),
                "paraguay": (-23, -58),
                "europe_france": (47, 2),
            }.items():
                if abs(lat - rl) <= 3 and abs(lon - rn) <= 3:
                    regions.setdefault(reg, 0)
                    regions[reg] += 1
        except (ValueError, IndexError):
            pass
    print(f"region coverage: {regions}")
