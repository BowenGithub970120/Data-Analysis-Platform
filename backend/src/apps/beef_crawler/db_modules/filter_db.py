"""
过滤规则数据模块
负责 keyword_groups 和 spider_filter_config 表的 CRUD 操作
"""

import json
import logging
import sqlite3

from backend.src.apps.beef_crawler.db_modules import get_conn

logger = logging.getLogger(__name__)


def init_filter_db():
    """初始化过滤规则相关表，并写入默认数据"""

    from backend.src.apps.beef_crawler.config import DB_PATH

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS keyword_groups (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT UNIQUE NOT NULL,
            description TEXT DEFAULT '',
            keywords    TEXT DEFAULT '[]',   -- JSON 数组
            weight      INTEGER DEFAULT 2,   -- 命中加分（排除词组用负值）
            is_exclude  INTEGER DEFAULT 0,   -- 1=排除词组
            enabled     INTEGER DEFAULT 1,
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS spider_filter_config (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            spider_name  TEXT UNIQUE NOT NULL,
            spider_title TEXT NOT NULL DEFAULT '',
            enabled      INTEGER DEFAULT 1,   -- 0=跳过过滤直接通过
            min_score    INTEGER DEFAULT 1,   -- 通过阈值
            group_ids    TEXT DEFAULT '[]',   -- 引用的 keyword_groups.id 列表（JSON）
            created_at   TEXT DEFAULT (datetime('now','localtime')),
            updated_at   TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()
    conn.close()

    _seed_defaults()


def _seed_defaults():
    """写入默认关键词组和爬虫配置（仅首次，已存在则跳过）"""
    default_groups = [
        {
            "name": "牛肉核心词-中文",
            "description": "中文牛肉产业链核心关键词，权重最高",
            "keywords": [
                "肉牛",
                "牛肉",
                "牛羊",
                "反刍",
                "奶牛",
                "犊牛",
                "肉用牛",
                "架子牛",
                "活牛",
                "冻牛肉",
                "鲜牛肉",
                "进口牛肉",
                "牛肉进口",
                "牛肉出口",
                "牛胴体",
                "牛副产品",
                "屠宰",
                "冷链",
                "畜牧",
                "养殖",
                "牧场",
                "育肥",
                "口蹄疫",
                "疯牛病",
                "检疫",
            ],
            "weight": 3,
            "is_exclude": 0,
        },
        {
            "name": "牛肉核心词-英文",
            "description": "英文牛肉产业链核心关键词",
            "keywords": [
                "beef",
                "cattle",
                "bovine",
                "veal",
                "cow",
                "bull",
                "steer",
                "heifer",
                "calf",
                "calves",
                "carcass",
                "hide",
                "tallow",
                "offal",
                "feedlot",
                "grazing",
                "pasture",
                "slaughter",
                "abattoir",
                "live cattle",
                "feeder cattle",
                "meat export",
                "meat import",
                "beef export",
                "beef import",
                "foot-and-mouth",
                "fmd",
                "mad cow",
                "bse",
            ],
            "weight": 3,
            "is_exclude": 0,
        },
        {
            "name": "牛肉核心词-葡萄牙语",
            "description": "葡萄牙语（巴西）牛肉产业链关键词",
            "keywords": [
                "boi",
                "bovino",
                "gado",
                "novilho",
                "novilha",
                "vaca",
                "touro",
                "bezerro",
                "carne bovina",
                "carne de boi",
                "arroba",
                "carcaça",
                "frigorífico",
                "frigorifico",
                "matadouro",
                "pecuária",
                "pecuaria",
                "fazenda",
                "confinamento",
                "boi gordo",
                "boi magro",
                "preço do boi",
                "exportação de carne",
                "febre aftosa",
                "aftosa",
                "nelore",
                "abiec",
                "cepea",
            ],
            "weight": 3,
            "is_exclude": 0,
        },
        {
            "name": "牛肉核心词-西班牙语",
            "description": "西班牙语（阿根廷/乌拉圭）牛肉产业链关键词",
            "keywords": [
                "bovino",
                "vacuno",
                "res",
                "vaca",
                "toro",
                "novillo",
                "novillito",
                "ternero",
                "carne vacuna",
                "carne bovina",
                "media res",
                "ganadería",
                "ganaderia",
                "estancia",
                "feedlot",
                "engorde",
                "frigorífico",
                "frigorifico",
                "matadero",
                "faena",
                "exportación de carne",
                "fiebre aftosa",
                "aftosa",
                "liniers",
                "senasa",
                "inac",
                "ipcva",
            ],
            "weight": 3,
            "is_exclude": 0,
        },
        {
            "name": "市场行情词",
            "description": "价格、市场、贸易相关词，多语言",
            "keywords": [
                "价格",
                "报价",
                "行情",
                "市场",
                "进出口",
                "出口",
                "进口",
                "供应",
                "需求",
                "price",
                "market",
                "trade",
                "export",
                "import",
                "supply",
                "demand",
                "preço",
                "mercado",
                "exportação",
                "importação",
                "cotação",
                "precio",
                "mercado",
                "exportación",
                "importación",
            ],
            "weight": 2,
            "is_exclude": 0,
        },
        {
            "name": "报告数据词",
            "description": "报告、统计、分析相关词，多语言",
            "keywords": [
                "报告",
                "数据",
                "统计",
                "分析",
                "研究",
                "预测",
                "展望",
                "趋势",
                "report",
                "data",
                "statistics",
                "analysis",
                "forecast",
                "outlook",
                "relatório",
                "dados",
                "estatísticas",
                "análise",
                "previsão",
                "informe",
                "estadísticas",
                "pronóstico",
            ],
            "weight": 2,
            "is_exclude": 0,
        },
        {
            "name": "广告排除词",
            "description": "广告/推广/招商内容，命中则扣分",
            "keywords": [
                "烹饪",
                "食谱",
                "做法",
                "配方",
                "加盟",
                "代理",
                "招商",
                "转让",
                "促销",
                "特价",
                "限时",
                "优惠",
                "出售",
                "直销",
                "厂家",
                "cooking",
                "recipe",
                "how to cook",
                "franchise",
                "distributor",
                "for sale",
                "wholesale price",
                "buy now",
                "limited time",
            ],
            "weight": -2,
            "is_exclude": 1,
        },
    ]

    # 所有普通文章爬虫及其标题
    spider_list = [
        ("usda_fas", "USDA外国农业服务局"),
        ("globo_rural", "Globo Rural（巴西）"),
        ("mla_au", "MLA澳大利亚肉类与畜牧业"),
        ("nahs_cattle", "全国畜牧总站"),
        ("mofcom_meat", "商务部大宗农产品进口（肉类）"),
        ("mofcom_trade_remedy", "商务部贸易救济调查"),
        ("moa_data", "农业农村部数据中心"),
        ("wechat_mp", "微信公众号"),
        ("yuhu_baiying", "玉湖百应"),
        ("la_nacion", "La Nación（阿根廷）"),
        ("infobae", "Infobae（阿根廷）"),
        ("bls", "BLS（美国劳工统计局）"),
        ("rss_beef", "RSS订阅源"),
        ("drovers", "Drovers（美国）"),
        ("inac", "INAC（乌拉圭）"),
        ("fegasacruz", "Fegasacruz（玻利维亚）"),
        ("scot_consultoria", "Scot Consultoria（巴西）"),
        ("pfsc_analysis_report", "全国农产品批发市场价格信息系统（PFSC）"),
    ]

    with get_conn() as conn:
        # 写入默认关键词组
        for g in default_groups:
            conn.execute(
                """
                INSERT OR IGNORE INTO keyword_groups
                    (name, description, keywords, weight, is_exclude, enabled)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (
                    g["name"],
                    g["description"],
                    json.dumps(g["keywords"], ensure_ascii=False),
                    g["weight"],
                    g["is_exclude"],
                ),
            )

        # 查询默认组 ID（除广告排除词外全部默认引用）
        rows = conn.execute("SELECT id, name FROM keyword_groups").fetchall()
        id_map = {r["name"]: r["id"] for r in rows}
        default_group_ids = [
            id_map[n]
            for n in [
                "牛肉核心词-中文",
                "牛肉核心词-英文",
                "牛肉核心词-葡萄牙语",
                "牛肉核心词-西班牙语",
                "市场行情词",
                "报告数据词",
                "广告排除词",
            ]
            if n in id_map
        ]

        # 写入默认爬虫配置
        for spider_name, spider_title in spider_list:
            conn.execute(
                """
                INSERT OR IGNORE INTO spider_filter_config
                    (spider_name, spider_title, enabled, min_score, group_ids)
                VALUES (?, ?, 1, 1, ?)
                """,
                (spider_name, spider_title, json.dumps(default_group_ids, ensure_ascii=False)),
            )


# ─────────────────────────────────────────────
# 关键词组 CRUD
# ─────────────────────────────────────────────


def get_all_groups() -> list:
    """获取所有关键词组"""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM keyword_groups ORDER BY is_exclude ASC, id ASC").fetchall()
        return [_row_to_group(r) for r in rows]


def get_group(group_id: int) -> dict | None:
    """获取单个关键词组"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM keyword_groups WHERE id=?", (group_id,)).fetchone()
        return _row_to_group(row) if row else None


def create_group(name: str, description: str, keywords: list, weight: int, is_exclude: bool) -> dict:
    """新建关键词组"""
    with get_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO keyword_groups (name, description, keywords, weight, is_exclude)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, description, json.dumps(keywords, ensure_ascii=False), weight, 1 if is_exclude else 0),
        )
        return get_group(c.lastrowid)


def update_group(group_id: int, **kwargs) -> dict | None:
    """更新关键词组（只更新传入的字段）"""
    allowed = {"name", "description", "keywords", "weight", "is_exclude", "enabled"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return get_group(group_id)

    if "keywords" in fields and isinstance(fields["keywords"], list):
        fields["keywords"] = json.dumps(fields["keywords"], ensure_ascii=False)
    if "is_exclude" in fields:
        fields["is_exclude"] = 1 if fields["is_exclude"] else 0
    if "enabled" in fields:
        fields["enabled"] = 1 if fields["enabled"] else 0

    set_clause = ", ".join(f"{k}=?" for k in fields)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE keyword_groups SET {set_clause}, updated_at=datetime('now','localtime') WHERE id=?",
            list(fields.values()) + [group_id],
        )
    _invalidate_filter_cache()
    return get_group(group_id)


def delete_group(group_id: int) -> bool:
    """删除关键词组（同时从爬虫配置中移除引用）"""
    with get_conn() as conn:
        rows = conn.execute("SELECT id, group_ids FROM spider_filter_config").fetchall()
        for row in rows:
            ids = json.loads(row["group_ids"] or "[]")
            if group_id in ids:
                ids.remove(group_id)
                conn.execute(
                    "UPDATE spider_filter_config SET group_ids=?, updated_at=datetime('now','localtime') WHERE id=?",
                    (json.dumps(ids), row["id"]),
                )
        c = conn.cursor()
        c.execute("DELETE FROM keyword_groups WHERE id=?", (group_id,))
        deleted = c.rowcount > 0
    _invalidate_filter_cache()
    return deleted


def _row_to_group(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"] or "",
        "keywords": json.loads(row["keywords"] or "[]"),
        "weight": row["weight"],
        "is_exclude": bool(row["is_exclude"]),
        "enabled": bool(row["enabled"]),
        "created_at": row["created_at"] or "",
        "updated_at": row["updated_at"] or "",
    }


# ─────────────────────────────────────────────
# 爬虫过滤配置 CRUD
# ─────────────────────────────────────────────


def get_all_spider_configs() -> list:
    """获取所有爬虫的过滤配置"""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM spider_filter_config ORDER BY id ASC").fetchall()
        return [_row_to_spider_config(r) for r in rows]


def get_spider_config(spider_name: str) -> dict | None:
    """获取单个爬虫的过滤配置"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM spider_filter_config WHERE spider_name=?", (spider_name,)).fetchone()
        return _row_to_spider_config(row) if row else None


def update_spider_config(spider_name: str, enabled: bool, min_score: int, group_ids: list) -> dict | None:
    """更新爬虫的过滤配置"""
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE spider_filter_config
            SET enabled=?, min_score=?, group_ids=?,
                updated_at=datetime('now','localtime')
            WHERE spider_name=?
            """,
            (1 if enabled else 0, min_score, json.dumps(group_ids, ensure_ascii=False), spider_name),
        )
    _invalidate_filter_cache()
    return get_spider_config(spider_name)


def _row_to_spider_config(row) -> dict:
    return {
        "id": row["id"],
        "spider_name": row["spider_name"],
        "spider_title": row["spider_title"] or "",
        "enabled": bool(row["enabled"]),
        "min_score": row["min_score"],
        "group_ids": json.loads(row["group_ids"] or "[]"),
        "updated_at": row["updated_at"] or "",
    }


# ─────────────────────────────────────────────
# 运行时规则加载（带内存缓存）
# ─────────────────────────────────────────────

_filter_cache: dict = {}
_filter_cache_time: float = 0.0
_FILTER_CACHE_TTL = 60  # 秒


def _invalidate_filter_cache():
    global _filter_cache_time
    _filter_cache_time = 0.0


def load_filter_rules() -> dict:
    """
    加载完整过滤规则（60秒缓存）。
    返回结构：
    {
      "groups": {id: {weight, is_exclude, keywords: [...]}},
      "spiders": {spider_name: {enabled, min_score, group_ids: [...]}}
    }
    """
    global _filter_cache, _filter_cache_time
    import time

    now = time.time()
    if _filter_cache and (now - _filter_cache_time) < _FILTER_CACHE_TTL:
        return _filter_cache

    with get_conn() as conn:
        group_rows = conn.execute(
            "SELECT id, weight, is_exclude, keywords FROM keyword_groups WHERE enabled=1"
        ).fetchall()
        spider_rows = conn.execute(
            "SELECT spider_name, enabled, min_score, group_ids FROM spider_filter_config"
        ).fetchall()

    groups = {}
    for r in group_rows:
        groups[r["id"]] = {
            "weight": r["weight"],
            "is_exclude": bool(r["is_exclude"]),
            "keywords": json.loads(r["keywords"] or "[]"),
        }

    spiders = {}
    for r in spider_rows:
        spiders[r["spider_name"]] = {
            "enabled": bool(r["enabled"]),
            "min_score": r["min_score"],
            "group_ids": json.loads(r["group_ids"] or "[]"),
        }

    _filter_cache = {"groups": groups, "spiders": spiders}
    _filter_cache_time = now
    return _filter_cache
