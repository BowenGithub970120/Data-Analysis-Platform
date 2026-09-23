"""添加6个新公众号到数据库并获取它们的ID"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# 加载 .env 文件（FERNET_KEY 用于解密验证）
try:
    from dotenv import load_dotenv

    _env_candidates = [
        _backend_dir / ".env.local",
        _backend_dir / ".env",
        _project_root / ".env.local",
        _project_root / ".env",
    ]
    for _p in _env_candidates:
        if _p.exists():
            load_dotenv(_p)
except ImportError:
    pass

from backend.src.apps.beef_crawler.db_modules.wechat_db import add_wechat_account, get_wechat_accounts

new_accounts = [
    ("国际冷链", "gh_37ec4a8c28f8"),
    ("临鋆国际", "gh_c17aee80b06d"),
    ("鑫雪进出口", "xinxuetrading"),
    ("中仓国际", "gh_93f70f91ebe0"),
    ("天津宝润德", "tianjinbaorunde"),
    ("上海一骥", "gh_99ad6eacf9c4"),
]

new_ids = []
for name, gh_id in new_accounts:
    try:
        add_wechat_account(name, gh_id)
        print(f"[OK] {name} ({gh_id})")
    except ValueError:
        print(f"[已存在] {name} ({gh_id})")

# 重新获取全部账号，打印新加入的ID
all_accounts = get_wechat_accounts()
print(f"\n当前共 {len(all_accounts)} 个公众号")
print("\n新添加的账号 ID:")
for a in all_accounts:
    if a["name"] in [x[0] for x in new_accounts]:
        print(f"  [{a['id']}] {a['name']} ({a['gh_id']}) enabled={a['enabled']}")
        new_ids.append(a["id"])

print("\n批量爬取命令:")
print(f"  python scripts/wechat_price_crawler.py --batch --accounts {','.join(str(i) for i in new_ids)}")
