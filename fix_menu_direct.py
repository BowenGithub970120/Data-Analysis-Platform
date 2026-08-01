"""
绕过代理直接修复 Supabase sys_menu 的 7 条空 component 记录
"""
import os
import json
import sys
from datetime import datetime

# 禁用代理
os.environ.pop('http_proxy', None)
os.environ.pop('https_proxy', None)
os.environ.pop('HTTP_PROXY', None)
os.environ.pop('HTTPS_PROXY', None)
os.environ.pop('no_proxy', None)
os.environ.pop('NO_PROXY', None)

import httpx

SUPABASE_URL = "https://rchotgvcsbhfoubgfmlh.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InJjaG90Z3Zjc2JoZm91YmdmNWxoIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc0NDg4MDgyMiwiZXhwIjoyMDYwNDU2ODIyfQ.uTNFPt0pYQ6o_ZPvhfGFyhN_uZ8cDDkscaxoPvrLY1M"

FIXES = {
    "/quant-analysis/dashboard": "/quant-analysis/dashboard",
    "/quant-analysis/data-center": "/quant-analysis/data-center",
    "/quant-analysis/performance": "/quant-analysis/performance",
    "/quant-analysis/strategy-workbench": "/quant-analysis/strategy-workbench",
    "/quant-analysis/trading": "/quant-analysis/trading",
    "/quant-analysis/paper-trade": "/quant-analysis/paper-trade",
    "/quant-analysis/strategy-template": "/quant-analysis/strategy-template",
}

def main():
    client = httpx.Client(timeout=30, verify=True, trust_env=False)
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    # 1. 先查当前状态
    print("=== 查询量化分析子菜单当前 component ===")
    r = client.get(
        f"{SUPABASE_URL}/rest/v1/sys_menu",
        headers=headers,
        params={"select": "id,path,component,is_hide", "order": "path.asc"},
    )
    if r.status_code != 200:
        print(f"❌ 查询失败: {r.status_code} {r.text}")
        sys.exit(1)

    all_menus = r.json()
    quant_id = None
    for m in all_menus:
        if m.get("path") == "/quant-analysis":
            quant_id = m["id"]
            break

    if not quant_id:
        print("❌ 未找到 /quant-analysis 根节点")
        sys.exit(1)

    empty_menus = []
    for m in all_menus:
        if m.get("path") in FIXES:
            comp = m.get("component", "")
            is_hide = m.get("is_hide", False)
            status = "✅" if comp else "❌ 空"
            print(f"  {status} {m['path']:45s} component=\"{comp}\"  is_hide={is_hide}")
            if not comp:
                empty_menus.append(m)

    if not empty_menus:
        print("\n✅ 所有菜单 component 已经正确，无需修复！")
        return

    # 2. 备份
    backup = {m["id"]: m for m in empty_menus}
    backup_file = f"sys_menu_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(backup_file, "w", encoding="utf-8") as f:
        json.dump(backup, f, ensure_ascii=False, indent=2)
    print(f"\n📦 备份已保存: {backup_file}")

    # 3. 逐个修复
    print(f"\n=== 修复 {len(empty_menus)} 条空 component ===")
    fixed = 0
    for m in empty_menus:
        new_component = FIXES[m["path"]]
        r = client.patch(
            f"{SUPABASE_URL}/rest/v1/sys_menu",
            headers={**headers, "Prefer": "return=representation"},
            params={"id": f"eq.{m['id']}"},
            json={"component": new_component},
        )
        if r.status_code == 200:
            print(f"  ✅ {m['path']} → component=\"{new_component}\"")
            fixed += 1
        else:
            print(f"  ❌ {m['path']} 修复失败: {r.status_code} {r.text}")

    # 4. 验证
    print(f"\n=== 验证修复结果 ===")
    r = client.get(
        f"{SUPABASE_URL}/rest/v1/sys_menu",
        headers=headers,
        params={"select": "path,component", "order": "path.asc"},
    )
    if r.status_code == 200:
        menus = r.json()
        still_empty = 0
        for m in menus:
            if m.get("path") in FIXES:
                comp = m.get("component", "")
                status = "✅" if comp else "❌ 仍是空!"
                print(f"  {status} {m['path']:45s} component=\"{comp}\"")
                if not comp:
                    still_empty += 1
        if still_empty == 0:
            print(f"\n🎉 全部 {fixed}/{len(empty_menus)} 条修复成功，验证通过！")
        else:
            print(f"\n⚠️ 仍有 {still_empty} 条为空")
    else:
        print(f"❌ 验证查询失败: {r.status_code}")

    client.close()

if __name__ == "__main__":
    main()
