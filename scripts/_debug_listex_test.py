"""测试 list_ex 接口是否还能工作，用已知的公众号"""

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

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

print(f"token (前20): {token[:20]}...")

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, */*",
    "X-Requested-With": "XMLHttpRequest",
}

# 先试试searchbiz，用已知的公众号
test_names = ["领鲜云冻品", "牧集终端", "冻品行情", "鑫雪"]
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
    data = r.json()
    biz_list = data.get("list", [])
    print(f"searchbiz '{name}': ret={data.get('base_resp', {}).get('ret')}, count={len(biz_list)}")
    if biz_list:
        for b in biz_list[:3]:
            print(f"  - {b.get('nickname')} | fakeid={b.get('fakeid', '')}")
    print()

# 如果找不到，用数据库中的公众号名/alias 来直接搜索
# 我们试试直接用数据库里的alias直接调用 list_ex 行不行
# 数据库里有: 牧集终端(Mooket2022), 领鲜云冻品(gh_370c168b9fae)等
# 但是 list_ex 需要 fakeid, 不是 alias
