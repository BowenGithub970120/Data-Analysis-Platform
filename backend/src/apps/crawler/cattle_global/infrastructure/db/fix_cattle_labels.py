"""修复 psd_raw 表中活牛 (0011000) 的 attribute_label。

问题: 之前 _PSD_ATTRIBUTE_MAP 将牛肉(0111000)和活牛(0011000)的 attribute_id
映射混在一起,导致活牛数据的 attribute_label 全部使用了牛肉的错误名称。

用法: python fix_cattle_labels.py

映射基于 USDA GAIN Report BR2024-0023 反推验证。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

# 活牛 (0011000) attribute_id → 正确 label 映射
CATTLE_LABEL_FIX: dict[int, str] = {
    20: "Total Cattle Beg. Stocks",
    23: "Dairy Cows Beg. Stocks",
    25: "Beef Cows Beg. Stocks",
    28: "Production (Calf Crop)",
    57: "Total Imports",
    86: "Total Supply",
    88: "Total Exports",
    117: "Total Slaughter",
    118: "Cow Slaughter",
    122: "Calf Slaughter",
    172: "Loss and Residual",
    176: "Ending Inventories",
    178: "Total Distribution",
}

# 旧 label → 新 label 的兼容映射 (用于按 label 匹配更新,作为 attr_id 更新的补充)
OLD_TO_NEW_LABEL: dict[str, str] = {
    "Area Harvested": "Total Cattle Beg. Stocks",
    "Animal Numbers": "Dairy Cows Beg. Stocks",
    "Yield": "Beef Cows Beg. Stocks",
    "Production": "Production (Calf Crop)",
    "Imports": "Total Imports",
    "Total Domestic Consumption": "Total Supply",
    "Exports": "Total Exports",
    "Slaughter": "Total Slaughter",
    "Imports for Slaughter": "Cow Slaughter",
    "Exports for Slaughter": "Calf Slaughter",
    "Losses": "Loss and Residual",
    "Ending Stocks": "Ending Inventories",
    "Total Distribution": "Total Distribution",
}


def get_db_path() -> Path:
    """获取全球 PSD 数据库路径。"""
    # 尝试从 settings 读取
    try:
        from backend.core.config import settings

        return settings.DB_PATH_GLOBAL_PSD
    except (ImportError, AttributeError):
        pass

    # 回退: 相对于项目根
    candidate = (
        Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
        / "database"
        / "data"
        / "global_psd.db"
    )
    if candidate.exists():
        return candidate

    raise FileNotFoundError("无法定位 global_psd.db,请确保 backend 在 Python path 中")


def main() -> None:
    db_path = get_db_path()
    print(f"数据库路径: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    try:
        # 先查看当前活牛数据的 label 分布
        print("\n=== 修复前: 活牛 (0011000) attribute_label 分布 ===")
        before = conn.execute(
            "SELECT attribute_id, attribute_label, COUNT(*) AS cnt "
            "FROM psd_raw WHERE commodity_code='0011000' "
            "GROUP BY attribute_id, attribute_label ORDER BY attribute_id"
        ).fetchall()
        for r in before:
            print(f"  attr_id={r['attribute_id']:>4}  label='{r['attribute_label']:<30}'  count={r['cnt']}")

        # 按 attribute_id 更新 label
        total_updated = 0
        for attr_id, new_label in CATTLE_LABEL_FIX.items():
            cur = conn.execute(
                "UPDATE psd_raw SET attribute_label = ? "
                "WHERE commodity_code = '0011000' AND attribute_id = ? AND attribute_label != ?",
                (new_label, attr_id, new_label),
            )
            if cur.rowcount > 0:
                print(f"  attr_id={attr_id}: {cur.rowcount} 条记录更新为 '{new_label}'")
                total_updated += cur.rowcount

        # 也按旧 label 更新 (补充: 捕获 attr_id 可能为 None 的情况)
        for old_label, new_label in OLD_TO_NEW_LABEL.items():
            cur = conn.execute(
                "UPDATE psd_raw SET attribute_label = ? "
                "WHERE commodity_code = '0011000' AND attribute_label = ? AND attribute_label != ?",
                (new_label, old_label, new_label),
            )
            if cur.rowcount > 0:
                print(f"  label: '{old_label}' -> '{new_label}': {cur.rowcount} 条记录更新")
                total_updated += cur.rowcount

        conn.commit()

        print(f"\n共更新 {total_updated} 条记录")

        # 修复后验证
        print("\n=== 修复后: 活牛 (0011000) attribute_label 分布 ===")
        after = conn.execute(
            "SELECT attribute_id, attribute_label, COUNT(*) AS cnt "
            "FROM psd_raw WHERE commodity_code='0011000' "
            "GROUP BY attribute_id, attribute_label ORDER BY attribute_id"
        ).fetchall()
        for r in after:
            print(f"  attr_id={r['attribute_id']:>4}  label='{r['attribute_label']:<30}'  count={r['cnt']}")

        # 验证: BR 2023 数据是否匹配预期
        print("\n=== 验证: BR 2023 活牛数据 (应与 USDA GAIN Report BR2024-0023 一致) ===")
        verify = conn.execute(
            "SELECT attribute_id, attribute_label, value "
            "FROM psd_raw WHERE commodity_code='0011000' AND country_code='BR' AND market_year=2023 "
            "ORDER BY attribute_id"
        ).fetchall()
        expected = {
            20: 194365.0,
            23: 38960.0,
            25: 55280.0,
            28: 48000.0,
            57: 0.0,
            86: 242365.0,
            88: 582.0,
            117: 44410.0,
            118: 11540.0,
            122: 310.0,
            172: 4801.0,
            176: 192572.0,
            178: 242365.0,
        }
        all_ok = True
        for r in verify:
            exp_val = expected.get(r["attribute_id"])
            match = "✓" if exp_val is not None and abs(r["value"] - exp_val) < 0.01 else "✗"
            if match == "✗":
                all_ok = False
            print(
                f"  attr_id={r['attribute_id']:>4}  label='{r['attribute_label']:<30}'  value={r['value']:>10}  expected={exp_val}  {match}"
            )

        if all_ok:
            print("\n✅ 所有验证通过!")
        else:
            print("\n⚠️ 部分值不匹配，请检查 (可能是 API 数据已更新)")

    except Exception as exc:
        conn.rollback()
        print(f"❌ 修复失败: {exc}")
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
