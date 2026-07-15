"""调试 searchbiz 返回结果"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from dotenv import load_dotenv

for _p in [_backend_dir / ".env.local", _backend_dir / ".env", _project_root / ".env.local", _project_root / ".env"]:
    if _p.exists():
        load_dotenv(_p)

import base64

import requests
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
    "Accept": "application/json, */*",
    "X-Requested-With": "XMLHttpRequest",
}

# 测试搜索这三个公众号
test_names = ["国际冷链", "天津宝润德", "中仓国际"]

for name in test_names:
    print(f"\n=== 搜索 '{name}' ===")
    # 尝试多个 query
    for q in [name, name.replace("国际", ""), name.replace("天津", ""), name.replace("冷链", "")]:
        q = q.strip()
        if not q:
            continue
        params = {
            "action": "search_biz",
            "begin": "0",
            "count": "5",
            "query": q,
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        resp = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=20)
        data = resp.json()
        print(f"  query='{q}' -> ret={data.get('base_resp', {}).get('ret')}, list={len(data.get('list', []))}")
        for item in data.get("list", []):
            print(
                f"    - {item.get('nickname')} | alias={item.get('alias', '')} | fakeid={item.get('fakeid', '')[:20]}..."
            )
