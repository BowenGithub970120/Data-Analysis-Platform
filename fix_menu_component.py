#!/usr/bin/env python3
"""
直接通过 Supabase REST API 修复 sys_menu 中 5 条空 component 的 quant-analysis 菜单。
不需要手动跑 SQL，不需要后端运行。
"""
import json
import urllib.request
import urllib.error
import sys
from datetime import datetime

# ── 配置 ──
SUPABASE_URL = "https://cmrenqrorgrgebmbbcjr.supabase.co"
SERVICE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNtcmVucXJvcmdyZ2VibWJiY2pyIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc3MDcxOTE1MCwiZXhwIjoyMDg2Mjk1MTUwfQ.M-DRb1rdn7dM-mLHBL2VOJvioEdzpad7PBlHTWXUiKI"

# 需要修复的 7 条菜单（id → 正确的 component 值）
FIX_MAP = {
    "/quant-analysis/dashboard":          "/quant-analysis/dashboard",
    "/quant-analysis/data-center":        "/quant-analysis/data-center",
    "/quant-analysis/strategy-template":  "/quant-analysis/strategy-template",
    "/quant-analysis/performance":        "/quant-analysis/performance",
    "/quant-analysis/strategy-workbench": "/quant-analysis/strategy-workbench",
    "/quant-analysis/trading":            "/quant-analysis/trading",
    "/quant-analysis/paper-trade":        "/quant-analysis/paper-trade",
}

HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}


def api_request(method, path, body=None):
    url = f"{SUPABASE_URL}/rest/v1/{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else []
    except urllib.error.HTTPError as e:
        err_body = e.read().decode()
        print(f"  [HTTP {e.code}] {err_body[:300]}")
        return None
    except Exception as e:
        print(f"  [ERROR] {e}")
        return None


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    ids = list(FIX_MAP.keys())
    id_filter = ",".join(ids)

    print("=" * 60)
    print("  Supabase sys_menu component 修复工具")
    print(f"  时间: {datetime.now().isoformat()}")
    print("=" * 60)

    # ── 段 1: 修复前快照 ──
    print("\n[1/4] 修复前快照 — 检查当前 component 状态...")
    rows = api_request("GET", f"sys_menu?id=in.({id_filter})&select=id,path,component,type,sort")
    if rows is None:
        print("  ❌ 查询失败，请检查网络或 Supabase 状态")
        sys.exit(1)

    empty_rows = [r for r in rows if not r.get("component")]
    print(f"  总计 {len(rows)} 行，其中 component 为空: {len(empty_rows)} 行")
    for r in empty_rows:
        print(f"    ❌ {r['id']}  component='{r.get('component', '')}'")

    if not empty_rows:
        print("  ✅ 没有空 component 的行，无需修复！")
        # 但还是检查一下 component 值是否正确
        wrong = [r for r in rows if r.get("component") != FIX_MAP.get(r["id"])]
        if wrong:
            print(f"  ⚠️  有 {len(wrong)} 行 component 值不匹配预期：")
            for r in wrong:
                print(f"    {r['id']}  current='{r.get('component')}'  expected='{FIX_MAP.get(r['id'])}'")
        else:
            print("  ✅ 所有 component 值已正确，无需修复")
            return

    # ── 段 2: 备份 ──
    print(f"\n[2/4] 备份受影响行到 sys_menu_backup_{ts} ...")
    backup_rows = api_request("GET", f"sys_menu?id=in.({id_filter})&select=*")
    if backup_rows is None:
        print("  ❌ 备份查询失败，终止")
        sys.exit(1)

    # 创建备份表 (通过 RPC)
    # PostgREST 不支持 CREATE TABLE，用 SQL via rpc
    # 改用：直接把备份存到本地 JSON 文件
    backup_file = f"sys_menu_backup_{ts}.json"
    with open(backup_file, "w", encoding="utf-8") as f:
        json.dump(backup_rows, f, ensure_ascii=False, indent=2)
    print(f"  ✅ 备份已保存: {backup_file} ({len(backup_rows)} 行)")

    # ── 段 3: 逐行更新 ──
    print(f"\n[3/4] 逐行修复 component...")
    fixed = 0
    for menu_id, correct_component in FIX_MAP.items():
        # 只更新 component 为空的行（幂等）
        patch_body = {"component": correct_component}
        result = api_request(
            "PATCH",
            f"sys_menu?id=eq.{urllib.parse.quote(menu_id, safe='')}&component=is.null",
            patch_body
        )
        if result is not None:
            if result:  # 有行被更新
                print(f"  ✅ {menu_id}  →  component='{correct_component}'")
                fixed += 1
            else:
                # 可能 component 不为 null 而是空串
                result2 = api_request(
                    "PATCH",
                    f"sys_menu?id=eq.{urllib.parse.quote(menu_id, safe='')}&component=eq.",
                    patch_body
                )
                if result2 is not None and result2:
                    print(f"  ✅ {menu_id}  →  component='{correct_component}' (was empty string)")
                    fixed += 1
                else:
                    # 检查是否已经正确
                    check = api_request("GET", f"sys_menu?id=eq.{urllib.parse.quote(menu_id, safe='')}&select=id,component")
                    if check and check[0].get("component") == correct_component:
                        print(f"  ⏭️  {menu_id}  已是正确值，跳过")
                    else:
                        print(f"  ⚠️  {menu_id}  未更新（可能行不存在或 component 非空非空串）")
        else:
            print(f"  ❌ {menu_id}  更新失败")

    print(f"\n  修复完成: {fixed}/{len(FIX_MAP)} 行已更新")

    # ── 段 4: 修复后验证 ──
    print(f"\n[4/4] 修复后验证...")
    verify = api_request("GET", f"sys_menu?id=in.({id_filter})&select=id,path,component,type,sort&order=id.asc")
    if verify:
        print(f"  {'ID':<45} {'component':<40} {'type':<8}")
        print(f"  {'-'*45} {'-'*40} {'-'*8}")
        all_ok = True
        for r in verify:
            comp = r.get("component", "")
            expected = FIX_MAP.get(r["id"], "")
            status = "✅" if comp == expected else "❌"
            if comp != expected:
                all_ok = False
            print(f"  {status} {r['id']:<42} {comp:<40} {r.get('type',''):<8}")

        if all_ok:
            print(f"\n{'='*60}")
            print("  ✅ 全部修复成功！")
            print(f"{'='*60}")
            print("\n  下一步：")
            print("  1. 浏览器强刷（Ctrl+Shift+R）清掉菜单缓存")
            print("  2. R_SUPER 重新登录")
            print("  3. 量化分析分组下应显示全部 10 个菜单")
        else:
            print(f"\n  ⚠️  部分行未修复，请检查上方 ❌ 标记的行")
    else:
        print("  ❌ 验证查询失败")


# 需要 urllib.parse
import urllib.parse

if __name__ == "__main__":
    main()
