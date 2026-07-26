"""
数据字典增补脚本 — 三阶段全部执行
===================================
P0: productCategory, meatType, articleSource
P1: businessType, region, monitorStatus, spiderType, strategyStatus, notificationType
P2: monitorChangeType, assetClass, genTemplateType + 双DB清理

从各业务 DB 提取 DISTINCT 值，生成 dict_types + dict_items 记录，
写入 unified.db，并清理 logs.db 中的 dict 表数据和 unified.db 的脏数据。
"""

import os
import sqlite3
import time
import uuid

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

UNIFIED_DB = os.path.join(BASE, "data", "app", "unified.db")
LOGS_DB = os.path.join(BASE, "data", "app", "logs.db")
BASE_DATA_DB = os.path.join(BASE, "data", "app", "base_data.db")
BEEF_CATTLE_DB = os.path.join(BASE, "data", "crawler", "beef_cattle_articles.db")
IAM_DB = os.path.join(BASE, "data", "app", "iam.db")


def gen_id() -> str:
    """生成与现有格式一致的唯一 ID：timestamp-randomhex"""
    return f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"


def ensure_conn(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_existing_dict_codes(unified: sqlite3.Connection) -> set:
    """获取 unified.db 中已有的 dict type code"""
    cur = unified.execute("SELECT code FROM dict_types")
    return {r[0] for r in cur.fetchall()}


# ─── 数据提取函数 ────────────────────────────────────────────────────────────


def extract_categories():
    """从 base_data.db 提取品类列表（column: category_name）"""
    conn = ensure_conn(BASE_DATA_DB)
    cur = conn.execute(
        "SELECT DISTINCT category_name FROM categories WHERE category_name IS NOT NULL AND category_name != '' ORDER BY category_name"
    )
    result = [r[0] for r in cur.fetchall()]
    conn.close()
    return result


def extract_meat_types():
    """从 base_data.db 提取肉品种类（部位）— 从 categories.meat_type 和 products.meat_type 合并"""
    conn = ensure_conn(BASE_DATA_DB)
    values = set()
    # categories.meat_type
    try:
        cur = conn.execute("SELECT DISTINCT meat_type FROM categories WHERE meat_type IS NOT NULL AND meat_type != ''")
        for r in cur.fetchall():
            values.add(r[0])
    except sqlite3.OperationalError:
        pass
    # products.meat_type
    try:
        cur = conn.execute("SELECT DISTINCT meat_type FROM products WHERE meat_type IS NOT NULL AND meat_type != ''")
        for r in cur.fetchall():
            values.add(r[0])
    except sqlite3.OperationalError:
        pass
    # products.product_type
    try:
        cur = conn.execute(
            "SELECT DISTINCT product_type FROM products WHERE product_type IS NOT NULL AND product_type != ''"
        )
        for r in cur.fetchall():
            values.add(r[0])
    except sqlite3.OperationalError:
        pass
    conn.close()
    return sorted(values)


def extract_article_sources():
    """从 beef_cattle.db 提取文章来源"""
    conn = ensure_conn(BEEF_CATTLE_DB)
    try:
        cur = conn.execute(
            "SELECT DISTINCT source FROM articles WHERE source IS NOT NULL AND source != '' ORDER BY source"
        )
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.OperationalError:
        conn.close()
        return []


def extract_monitor_statuses():
    """从 beef_cattle.db 提取企业监控状态"""
    conn = ensure_conn(BEEF_CATTLE_DB)
    try:
        cur = conn.execute(
            "SELECT DISTINCT status FROM monitor_enterprises WHERE status IS NOT NULL AND status != '' ORDER BY status"
        )
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.OperationalError:
        conn.close()
        return []


def extract_monitor_change_types():
    """从 beef_cattle.db 提取企业变更类型"""
    conn = ensure_conn(BEEF_CATTLE_DB)
    try:
        cur = conn.execute(
            "SELECT DISTINCT change_type FROM monitor_change_records WHERE change_type IS NOT NULL AND change_type != '' ORDER BY change_type"
        )
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.OperationalError:
        conn.close()
        return []


def extract_spider_names():
    """从 beef_cattle.db 提取爬虫名称"""
    conn = ensure_conn(BEEF_CATTLE_DB)
    try:
        cur = conn.execute(
            "SELECT DISTINCT spider_name FROM spider_schedule WHERE spider_name IS NOT NULL AND spider_name != '' ORDER BY spider_name"
        )
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.OperationalError:
        conn.close()
        return []


def extract_strategy_statuses():
    """从 unified.db 提取策略状态（quant_strategies 表）"""
    conn = ensure_conn(UNIFIED_DB)
    try:
        cur = conn.execute(
            "SELECT DISTINCT status FROM quant_strategies WHERE status IS NOT NULL AND status != '' ORDER BY status"
        )
        rows = cur.fetchall()
        conn.close()
        if rows:
            return [r[0] for r in rows]
    except sqlite3.OperationalError:
        pass
    conn.close()
    return []


# ─── 字典定义 ────────────────────────────────────────────────────────────────

# 格式: (code, name, items_preset_or_source_fn, priority)
# items_preset: 如果是 list → 直接用；如果是 callable → 调用提取
DICT_DEFINITIONS = {
    # P0
    "productCategory": ("产品品类", extract_categories, "P0"),
    "meatType": ("肉品种类", extract_meat_types, "P0"),
    "articleSource": ("文章来源", extract_article_sources, "P0"),
    # P1
    "businessType": ("业务类型", ["牛肉进口", "牛肉出口", "国内贸易", "加工制造", "服务贸易"], "P1"),
    "region": (
        "区域",
        ["亚洲", "欧洲", "北美洲", "南美洲", "大洋洲", "非洲", "中国大陆", "香港", "澳门", "台湾"],
        "P1",
    ),
    "monitorStatus": ("企业监控状态", extract_monitor_statuses, "P1"),
    "spiderType": ("爬虫类型", extract_spider_names, "P1"),
    "strategyStatus": ("策略状态", ["草稿", "已发布", "运行中", "已完成", "失败", "已归档"], "P1"),
    "notificationType": ("通知类型", ["系统通知", "业务提醒", "告警通知", "公告", "任务通知"], "P1"),
    # P2
    "monitorChangeType": ("企业变更类型", extract_monitor_change_types, "P2"),
    "assetClass": ("资产类别", ["股票", "债券", "期货", "外汇", "加密货币", "大宗商品"], "P2"),
    "genTemplateType": ("代码生成模板", ["CRUD完整", "仅查询", "仅表单", "树形结构", "列表+详情"], "P2"),
}

# 手动预设值（不需要从 DB 提取的）
PRESET_VALUES = {
    "businessType": ["牛肉进口", "牛肉出口", "国内贸易", "加工制造", "服务贸易"],
    "region": ["亚洲", "欧洲", "北美洲", "南美洲", "大洋洲", "非洲", "中国大陆", "香港", "澳门", "台湾"],
    "strategyStatus": ["草稿", "已发布", "运行中", "已完成", "失败", "已归档"],
    "notificationType": ["系统通知", "业务提醒", "告警通知", "公告", "任务通知"],
    "assetClass": ["股票", "债券", "期货", "外汇", "加密货币", "大宗商品"],
    "genTemplateType": ["CRUD完整", "仅查询", "仅表单", "树形结构", "列表+详情"],
}


def value_to_label(value: str) -> str:
    """将值作为 label 显示"""
    return value.strip()


def value_to_code(value: str) -> str:
    """将中文值转换为英文 code（简单映射）"""
    # 保留原值作为 value，不做额外转换
    return value.strip()


def insert_dict(unified: sqlite3.Connection, code: str, name: str, items: list[str]):
    """插入一个字典类型及其字典项到 unified.db"""
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())

    # 检查是否已存在
    cur = unified.execute("SELECT id FROM dict_types WHERE code = ?", (code,))
    existing = cur.fetchone()
    if existing:
        type_id = existing[0]
        print(f"  [SKIP] dict_type {code} 已存在 (id={type_id})，跳过创建")
    else:
        type_id = gen_id()
        unified.execute(
            """INSERT INTO dict_types (id, name, code, status, remark, created_at, updated_at)
               VALUES (?, ?, ?, '1', '', ?, ?)""",
            (type_id, name, code, now, now),
        )
        print(f"  [OK] dict_type {code} → id={type_id}")

    # 插入字典项（跳过已存在的 label+value 组合）
    for sort, val in enumerate(items, 1):
        label = value_to_label(val)
        # 检查是否已存在同 type_id + label + value 的记录
        cur2 = unified.execute(
            "SELECT id FROM dict_items WHERE type_id = ? AND label = ? AND value = ?",
            (type_id, label, val),
        )
        if cur2.fetchone():
            print(f"    [SKIP] item label='{label}' value='{val}' 已存在")
            continue

        item_id = gen_id()
        unified.execute(
            """INSERT INTO dict_items (id, type_id, label, value, color, sort, status, remark, i18n_scope, created_at, updated_at)
               VALUES (?, ?, ?, ?, '', ?, '1', '', '', ?, ?)""",
            (item_id, type_id, label, val, sort, now, now),
        )
        print(f"    [OK] item label='{label}' value='{val}' sort={sort}")

    return type_id


def clean_dirty_data(unified: sqlite3.Connection):
    """清理 unified.db 中的脏数据（test_value/updated 重复记录等）"""
    print("\n=== 清理脏数据 ===")

    # 删除 test_type 字典类型（测试数据）
    unified.execute("DELETE FROM dict_items WHERE type_id = 'test_type'")
    print("  [OK] 删除 test_type 的 dict_items")

    unified.execute("DELETE FROM dict_types WHERE code = 'test_type'")
    print("  [OK] 删除 test_type dict_type")

    # 删除 test 类型
    unified.execute("DELETE FROM dict_items WHERE type_id = 'test'")
    print("  [OK] 删除 test 的 dict_items")

    # 删除 update_test 类型
    unified.execute(
        "DELETE FROM dict_items WHERE type_id = (SELECT id FROM dict_types WHERE code = 'update_test' LIMIT 1)"
    )
    unified.execute("DELETE FROM dict_types WHERE code = 'update_test'")
    print("  [OK] 删除 update_test dict_type")

    # 删除 status 类型中的脏数据（test_value, updated 重复 3 次）
    # 保留 id 最小的那条
    unified.execute("""
        DELETE FROM dict_items WHERE type_id = (
            SELECT id FROM dict_types WHERE code = 'status' LIMIT 1
        ) AND label = '测试项' AND id NOT IN (
            SELECT id FROM dict_items WHERE type_id = (
                SELECT id FROM dict_types WHERE code = 'status' LIMIT 1
            ) AND label = '测试项' ORDER BY rowid ASC LIMIT 1
        )
    """)
    print("  [OK] 清理 status 类型的测试项脏数据（保留 1 条）")

    unified.execute("""
        DELETE FROM dict_items WHERE type_id = (
            SELECT id FROM dict_types WHERE code = 'status' LIMIT 1
        ) AND label = '已更新'
    """)
    print("  [OK] 删除 status 类型的 '已更新' 脏数据")

    unified.commit()


def migrate_logs_dict_to_unified(unified: sqlite3.Connection):
    """将 logs.db 中的 dict 数据合并到 unified.db"""
    print("\n=== 迁移 logs.db dict → unified.db ===")

    if not os.path.exists(LOGS_DB):
        print("  [WARN] logs.db 不存在，跳过")
        return

    logs = ensure_conn(LOGS_DB)

    # 检查 logs.db 是否有 dict 表
    cur = logs.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('dict_types', 'dict_items')")
    tables = {r[0] for r in cur.fetchall()}
    if "dict_types" not in tables:
        print("  [INFO] logs.db 无 dict_types 表，跳过")
        logs.close()
        return

    # 读取 logs.db 的 dict_types
    logs_types = logs.execute(
        "SELECT id, name, code, status, remark, created_at, updated_at FROM dict_types"
    ).fetchall()
    unified_existing = {r[0] for r in unified.execute("SELECT code FROM dict_types").fetchall()}

    migrated = 0
    for lt in logs_types:
        type_id, name, code, status, remark, created_at, updated_at = lt
        if code in unified_existing:
            # 已存在于 unified.db，检查 items
            pass
        else:
            # 新类型，插入
            unified.execute(
                """INSERT INTO dict_types (id, name, code, status, remark, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (type_id, name, code, status or "1", remark or "", created_at or "", updated_at or ""),
            )
            migrated += 1

    # 读取 logs.db 的 dict_items（只迁移 unified.db 不存在的）
    if "dict_items" in tables:
        logs_items = logs.execute(
            "SELECT id, type_id, label, value, color, sort, status, remark, i18n_scope, created_at, updated_at FROM dict_items"
        ).fetchall()
        unified_items = {
            (r[0], r[1])  # (type_id, label+value combo)
            for r in unified.execute("SELECT type_id, label || '|' || value FROM dict_items").fetchall()
        }
        items_migrated = 0
        for li in logs_items:
            item_id, type_id, label, value, color, sort, status, remark, i18n_scope, created_at, updated_at = li
            combo = f"{label}|{value}"
            if (type_id, combo) not in unified_items:
                unified.execute(
                    """INSERT INTO dict_items (id, type_id, label, value, color, sort, status, remark, i18n_scope, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        item_id,
                        type_id,
                        label,
                        value,
                        color or "",
                        sort or 0,
                        status or "1",
                        remark or "",
                        i18n_scope or "",
                        created_at or "",
                        updated_at or "",
                    ),
                )
                items_migrated += 1
        print(f"  [OK] 迁移 {migrated} 个类型 + {items_migrated} 个字典项")

    unified.commit()
    logs.close()


def cleanup_logs_dict(logs_conn: sqlite3.Connection):
    """清理 logs.db 中的 dict 表（迁移完成后）"""
    try:
        logs_conn.execute("DROP TABLE IF EXISTS dict_items")
        logs_conn.execute("DROP TABLE IF EXISTS dict_types")
        logs_conn.commit()
        print("  [OK] 删除 logs.db 的 dict_items/dict_types 表")
    except sqlite3.OperationalError as e:
        print(f"  [WARN] 清理 logs.db dict 表失败: {e}")


def verify(unified: sqlite3.Connection, codes: set[str]):
    """验证插入结果"""
    print("\n=== 验证结果 ===")
    cur = unified.execute(
        "SELECT code, name, (SELECT COUNT(*) FROM dict_items WHERE type_id = dict_types.id) as item_count FROM dict_types WHERE code IN ({}) ORDER BY code".format(
            ",".join(f"'{c}'" for c in codes)
        )
    )
    for row in cur.fetchall():
        print(f"  {row[0]:25s} | {row[1]:15s} | {row[2]} items")


def main():
    print("=" * 70)
    print("数据字典增补脚本 — 三阶段全部执行")
    print("=" * 70)

    unified = ensure_conn(UNIFIED_DB)
    existing_codes = get_existing_dict_codes(unified)

    # 阶段1: 清理脏数据
    clean_dirty_data(unified)

    # 阶段2: 迁移 logs.db → unified.db
    migrate_logs_dict_to_unified(unified)

    # 阶段3: 新增所有字典
    inserted_codes = set()
    phases = {"P0": [], "P1": [], "P2": []}

    for code, (name, source_fn, priority) in DICT_DEFINITIONS.items():
        if code in existing_codes:
            print(f"\n[{priority}] {code} — 已存在，跳过类型创建")
            # 但仍尝试补充 items（如果 items 为空）
            cur = unified.execute(
                "SELECT COUNT(*) FROM dict_items WHERE type_id = (SELECT id FROM dict_types WHERE code = ?)",
                (code,),
            )
            if cur.fetchone()[0] == 0 and code in PRESET_VALUES:
                print("  → 补充 preset items...")
                for val in PRESET_VALUES[code]:
                    existing_type_id = unified.execute("SELECT id FROM dict_types WHERE code = ?", (code,)).fetchone()[
                        0
                    ]
                    item_id = gen_id()
                    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
                    try:
                        unified.execute(
                            """INSERT INTO dict_items (id, type_id, label, value, color, sort, status, remark, i18n_scope, created_at, updated_at)
                               VALUES (?, ?, ?, ?, '', ?, '1', '', '', ?, ?)""",
                            (item_id, existing_type_id, val, val, len(PRESET_VALUES[code]), now, now),
                        )
                    except sqlite3.IntegrityError:
                        pass
            continue

        print(f"\n[{priority}] {code} — {name}")
        phases[priority].append(code)

        if code in PRESET_VALUES:
            items = PRESET_VALUES[code]
            print(f"  → 使用预设值 ({len(items)} 条)")
        else:
            print("  → 从 DB 提取...")
            items = source_fn()
            print(f"  → 提取到 {len(items)} 条")

        if items:
            insert_dict(unified, code, name, items)
            inserted_codes.add(code)
        else:
            print("  [WARN] 无数据可插入")

    unified.commit()

    # 验证
    verify(unified, set(DICT_DEFINITIONS.keys()))

    # 阶段4: 清理 logs.db 的 dict 表
    print("\n=== 清理 logs.db dict 表 ===")
    if os.path.exists(LOGS_DB):
        logs = ensure_conn(LOGS_DB)
        cleanup_logs_dict(logs)
        logs.close()

    # 最终统计
    print("\n" + "=" * 70)
    total_added = len(inserted_codes)
    print(f"新增字典类型: {total_added} 个")
    for p in ["P0", "P1", "P2"]:
        print(f"  {p}: {len(phases[p])} 个 — {', '.join(phases[p]) or '无新增'}")
    print(f"\n总计: unified.db dict_types = {unified.execute('SELECT COUNT(*) FROM dict_types').fetchone()[0]} 个")
    print(f"      unified.db dict_items = {unified.execute('SELECT COUNT(*) FROM dict_items').fetchone()[0]} 条")
    print("=" * 70)

    unified.close()


if __name__ == "__main__":
    main()
