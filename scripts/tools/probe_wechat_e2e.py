"""
端到端验证：直接用 wechat_mp 中重写后的 _get_ticket / _fetch_articles / _parse_msg
不依赖 Scrapy 调度，只验新的微信发布平台接口能跑通。
"""

import sqlite3
import sys
import time

sys.path.insert(0, "backend/beef_crawler/scrapy_spiders/beef_project/spiders")

# 直接读 wechat_mp 的方法，绕开 Scrapy 框架
sys.path.insert(0, "backend")
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders.wechat_mp import (
    BASE_HEADERS,
    WechatMpScrapySpider,
)

db = "C:/Users/Scarcity/Desktop/Data-analysis/data/crawler/beef_cattle_articles.db"
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row
row = c.execute("SELECT cookie, token FROM wechat_config WHERE id=1").fetchone()
cookie = row["cookie"]
token = row["token"]
acct_row = c.execute("SELECT id, name, gh_id FROM wechat_accounts WHERE enabled=1 LIMIT 1").fetchone()
account = dict(acct_row)
account.setdefault("search_name", account["name"])
print(f"测试公众号: {account['name']} (gh_id={account['gh_id']})")


class QuickSpider(WechatMpScrapySpider):
    """去掉 Scrapy 父类依赖，直接实例化以复用方法（覆盖父类 init）"""

    def __init__(self):
        self.crawler = None
        self._global_limit = 0


spider = QuickSpider()
H = {**BASE_HEADERS, "Cookie": cookie}

# 步骤 1：_search_fakeid（沿用旧端点，复用旧方法）
fakeid = spider._search_fakeid(account, token, H)
print(f"fakeid: {fakeid}")

# 步骤 2：_get_ticket（新版核心）
time.sleep(4)
ticket = spider._get_ticket(token, H)
print(f"ticket: {(ticket or '')[:30]}..." if ticket else "ticket: None")

if not ticket:
    print("ticket 提取失败，无法继续。")
    sys.exit(1)

# 步骤 3：_fetch_articles（新版核心，调用 appmsgpublish）
time.sleep(4)
items = spider._fetch_articles(account, fakeid or "", token, H, ticket)
print(f"\n=== 抓取结果：{len(items)} 篇 ===")
for it in items[:10]:
    print(f"  [{it.get('publish_time')}] {it.get('title')[:50]}")
    print(f"      {it.get('url')[:80]}")

# 步骤 4：看一下 _parse_msg 走过的过滤日志（统计跳过/入库）
# （上面 fetch_articles 已包含 parse_msg 调用；日志会显示 "跳过图片/相册"、"跳过无关" 等）
