"""添加7个公众号到数据库"""

import sys

sys.path.insert(0, "backend")

from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db import (
    add_wechat_account,
    get_wechat_accounts,
)

accounts = [
    ("牛小号", "Cokuai666"),
    ("食心食意刘舸ge", "gh_0671413128d5"),
    ("福瑞牛供应链", "WenRcj"),
    ("冻师傅牧和-徐帅", "gh_cfa58a7f017b"),
    ("冻师傅-查理", "DSF-CL"),
    ("蔡金素 牧和牛羊肉", "gh_f2ba7d14a644"),
    ("乔先生-某食品公司", "gh_f567fa93cf8c"),
]

for name, gh_id in accounts:
    try:
        add_wechat_account(name, gh_id)
        print(f"OK: {name} ({gh_id})")
    except ValueError as e:
        print(f"SKIP: {name} ({gh_id}) - {e}")

print()
print("当前所有公众号:")
for a in get_wechat_accounts():
    print(f"  [{a['id']}] {a['name']} ({a['gh_id']}) enabled={a['enabled']}")
