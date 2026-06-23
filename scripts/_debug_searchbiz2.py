"""直接测试搜索公众号 —— 从数据库读取"""

import sys
from pathlib import Path

import requests

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import base64

from beef_crawler.db_modules.wechat_db import get_wechat_config

# 手动解密 —— 走标准路径
from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

print(f"cookie (前60): {cookie[:60]}")
print(f"token: {token}")

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

test_names = ["国际冷链", "天津宝润德", "中仓国际", "鑫雪", "牧集终端"]

for name in test_names:
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": "5",
        "query": name,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=20)
    try:
        data = r.json()
    except Exception:
        print(f"{name}: 非JSON响应: {r.text[:200]}")
        continue
    biz_list = data.get("list", [])
    ret = data.get("base_resp", {}).get("ret")
    print(f"\n'{name}': ret={ret}, 结果数={len(biz_list)}")
    for b in biz_list[:5]:
        print(f"  - {b.get('nickname')} | alias={b.get('alias', '')} | fakeid={b.get('fakeid', '')}")
