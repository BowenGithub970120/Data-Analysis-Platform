#!/bin/bash
# 绕过 Python SSL 代理问题，直接用 curl 修复 Supabase sys_menu component
# curl 会使用系统代理（http_proxy）

SUPABASE_URL="https://rchotgvcsbhfoubgfmlh.supabase.co"
SUPABASE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InJjaG90Z3Zjc2JoZm91YmdmNWxoIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc0NDg4MDgyMiwiZXhwIjoyMDYwNDU2ODIyfQ.uTNFPt0pYQ6o_ZPvhfGFyhN_uZ8cDDkscaxoPvrLY1M"

echo "=== 查询量化分析子菜单当前 component ==="
curl -s \
  -H "apikey: $SUPABASE_KEY" \
  -H "Authorization: Bearer $SUPABASE_KEY" \
  "$SUPABASE_URL/rest/v1/sys_menu?select=id,path,component,is_hide&parent_id=eq./quant-analysis&order=path.asc" \
  | "C:/ML/.venv/Scripts/python.exe" -c "
import sys, json
data = json.load(sys.stdin)
empty = []
for m in data:
    comp = m.get('component','')
    hide = m.get('is_hide', False)
    if not comp and not hide:
        empty.append(m)
    tag = '❌EMPTY' if (not comp and not hide) else ('HIDE' if hide else 'OK')
    print(f'  [{tag}] {m[\"path\"]:40s} component=\"{comp}\"  id={m[\"id\"]}')
print(f'\n需修复（空component且未隐藏）: {len(empty)} 条')
if empty:
    print('PATH_LIST=' + '|'.join([m['path'] for m in empty]))
    print('ID_LIST=' + '|'.join([m['id'] for m in empty]))
"
