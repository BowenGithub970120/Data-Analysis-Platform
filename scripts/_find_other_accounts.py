"""找出数据库和现有文件中除目标4个之外的所有公众号"""

import os
import random
import sys
import time
from pathlib import Path

import requests

os.environ.setdefault("FERNET_KEY", "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q=")
_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
for p in [str(_backend_dir), str(_project_root)]:
    if p not in sys.path:
        sys.path.insert(0, p)

import base64

from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

# 排除的4个公众号（精确名称）
EXCLUDE = {
    "国际冷链",
    "中仓国际",
    "天津宝润德",
    "鑫雪进出口",
    "tianjinbaorunde",
    "baorunde",
    "宝润德",
    "xinxue",
    "鑫雪",
    "guojilengduan",
    "zhongcangguanji",
    "zhongcang",
}


def search_account(query, max_results=20):
    """搜索公众号账号"""
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": str(max_results),
        "query": query,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    try:
        r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=20)
        data = r.json()
        return data.get("list", [])
    except:
        return []


# 1. 先看数据库里有没有其他账号
try:
    from beef_crawler.db_modules.wechat_db import WechatDB

    db = WechatDB()
    cursor = db.conn.cursor()
    # 查所有公众号
    cursor.execute("SELECT DISTINCT nickname, alias FROM wechat_accounts")
    rows = cursor.fetchall()
    print(f"数据库 wechat_accounts 中共 {len(rows)} 个账号:")
    for r in rows:
        name = r[0] or ""
        alias = r[1] or ""
        if name not in EXCLUDE and alias not in EXCLUDE and not any(e in name for e in EXCLUDE):
            print(f"  {name} (alias={alias})")
    cursor.close()
except Exception as e:
    print(f"数据库查询失败: {e}")

# 2. 已知相关关键词账号搜索
print("\n=== 通过关键词搜索相关公众号 ===")
account_keywords = [
    "进口肉类",
    "进口牛肉",
    "进口猪肉",
    "冻品",
    "冷链",
    "肉食",
    "肉类",
    "畜禽",
    "食品",
    "牛羊肉",
    "进口食品",
    "中粮",
    "肉品",
    "生鲜",
    "食材",
    "批发",
    "肉业",
    "肉联",
    "食品",
    "牧业",
    "畜牧",
]

found_accounts = {}  # fakeid -> {nickname, alias}

for kw in account_keywords:
    time.sleep(random.uniform(0.3, 0.6))
    results = search_account(kw, 20)
    for b in results:
        nickname = b.get("nickname", "")
        alias = b.get("alias", "")
        fakeid = b.get("fakeid", "")
        # 排除目标4个
        if nickname in EXCLUDE or alias in EXCLUDE:
            continue
        # 排除明显无关的
        skip = any(
            x in nickname
            for x in [
                "美食",
                "烹饪",
                "餐厅",
                "食谱",
                "外卖",
                "吃播",
                "视频",
                "小说",
                "娱乐",
                "八卦",
                "影视",
                "旅游",
                "时尚",
                "美妆",
                "搞笑",
                "星座",
                "情感",
                "段子",
                "笑话",
                "搞笑",
                "汽车",
                "房产",
                "科技",
                "数码",
                "手机",
                "财经",
                "股票",
                "基金",
                "投资",
                "理财",
                "教育",
                "培训",
                "学校",
                "学院",
                "大学",
            ]
        )
        if skip:
            continue
        key = fakeid
        if key not in found_accounts:
            found_accounts[key] = {"nickname": nickname, "alias": alias}
            print(f"  + {nickname} (alias={alias})")

print(f"\n共发现 {len(found_accounts)} 个非目标公众号")

# 3. 保存发现的所有公众号
import json

OUTPUT_ROOT = Path(__file__).resolve().parent / "output"
OUTPUT_ROOT.mkdir(exist_ok=True)
accounts_path = OUTPUT_ROOT / "发现的其他公众号.json"
with open(accounts_path, "w", encoding="utf-8") as f:
    json.dump(list(found_accounts.values()), f, ensure_ascii=False, indent=2)
print(f"公众号列表已保存: {accounts_path}")
