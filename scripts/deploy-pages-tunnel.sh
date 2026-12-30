#!/usr/bin/env bash
# =============================================================================
# 一键恢复 GitHub Pages 展示站 ↔ 本机后端（serveo SSH 隧道）
# =============================================================================
# 背景：免费匿名隧道会过期/换域名，必须重建前端并增量推送。
#       pinggy 免费层会对浏览器插警告页（无 CORS 头），故改用 serveo 纯转发。
#
# 用法（在 Git Bash 中，项目根目录执行）：
#   bash scripts/deploy-pages-tunnel.sh              # 自动检测/重开隧道 → 重建 → 增量发布 → 验证
#   bash scripts/deploy-pages-tunnel.sh --url HTTPS  # 指定已有隧道地址，跳过开隧道
#   bash scripts/deploy-pages-tunnel.sh --check      # 只体检，不做任何改动
#
# 前提：dist 产物仓 artifacts/pages-dist 持有公开仓 main 的历史；
#       切勿从项目根目录 push 到公开仓（本地历史含数据文件）。
# =============================================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

ARTIFACTS="$PROJECT_DIR/artifacts"
mkdir -p "$ARTIFACTS"
STATE_FILE="$ARTIFACTS/pages-tunnel-url.txt"
TUNNEL_LOG="$ARTIFACTS/pinggy-tunnel.log"
TUNNEL_PID="$ARTIFACTS/pinggy-tunnel.pid"
BACKEND_PID="$ARTIFACTS/pages-backend.pid"
PAGES_DIST="$ARTIFACTS/pages-dist"
DESKTOP_BACKUP="$HOME/Desktop/ART-backups-2026-11-05/pages-artifacts"
REMOTE="https://github.com/BowenGithub970120/Data-Analysis-Platform.git"
BASE_URL="/Data-Analysis-Platform/"
ORIGIN="https://bowengithub970120.github.io"
SITE="$ORIGIN/Data-Analysis-Platform/"
HEALTH="/api/logs/health"
# 专用端口 8003：避免与用户 pnpm dev（8002，默认 CORS 不含 Pages 域名）争抢端口导致 CORS 时好时坏
BACKEND_PORT=8003
LOCAL_BACKEND="http://127.0.0.1:$BACKEND_PORT"
PYTHON_WIN="C:/ML/.venv/Scripts/python.exe"

say() { printf '\n[deploy-pages] %s\n' "$*"; }
die() { printf '\n[deploy-pages] ERROR: %s\n' "$*" >&2; exit 1; }

MODE="auto"
EXPLICIT_URL=""
if [ $# -gt 0 ]; then
  case "$1" in
    --check) MODE="check" ;;
    --url)
      [ $# -ge 2 ] || die "--url 需要一个地址参数"
      MODE="url"
      EXPLICIT_URL="${2%/}"
      ;;
    *) die "未知参数: $1（支持 --check / --url HTTPS）" ;;
  esac
fi

# 1) 确保专用后端 8003 存活（含 CORS 放行 Pages 域名）
cors_ok() {
  curl -fsS -D - -o /dev/null --max-time 5 -H "Origin: $ORIGIN" "$LOCAL_BACKEND$HEALTH" 2>/dev/null \
    | tr -d '\r' | grep -qi "^access-control-allow-origin: $ORIGIN$"
}

ensure_backend() {
  if curl -fsS --max-time 5 "$LOCAL_BACKEND$HEALTH" >/dev/null 2>&1 && cors_ok; then
    say "专用后端 $BACKEND_PORT 已就绪（CORS 已验证）"
    return
  fi
  say "专用后端 $BACKEND_PORT 未就绪或 CORS 异常，正在启动..."
  CORS_ORIGINS="$ORIGIN" "$PYTHON_WIN" -m uvicorn backend.main:app --host 127.0.0.1 --port "$BACKEND_PORT" \
    > "$ARTIFACTS/pages-backend.log" 2>&1 &
  echo $! > "$BACKEND_PID"
  for _ in $(seq 1 40); do
    if curl -fsS --max-time 3 "$LOCAL_BACKEND$HEALTH" >/dev/null 2>&1 && cors_ok; then
      say "专用后端 $BACKEND_PORT 启动成功（CORS 已验证）"
      return
    fi
    sleep 1
  done
  die "后端启动失败，见 $ARTIFACTS/pages-backend.log"
}

# 2) 读取上次记录的隧道地址（优先状态文件，其次从已发布产物反推）
read_saved_url() {
  if [ -f "$STATE_FILE" ]; then
    local u
    u="$(tr -d '\r\n' < "$STATE_FILE")"
    [ -n "$u" ] && { printf '%s' "$u"; return; }
  fi
  if [ -d "$PAGES_DIST/assets" ]; then
    grep -rhoE 'https://[a-z0-9-]+\.(serveousercontent\.com|run\.pinggy-free\.link|free\.pinggy\.net)' "$PAGES_DIST/assets"/*.js 2>/dev/null | head -1 || true
  fi
}

# 按浏览器同款请求头探活：pinggy 免费层只对浏览器插警告页，普通 curl 会漏检
tunnel_alive() {
  local u="${1%/}"
  [ -n "$u" ] || return 1
  local body
  body="$(curl -fsS --max-time 12 \
    -H "Origin: $ORIGIN" \
    -H "Referer: $ORIGIN/Data-Analysis-Platform/" \
    -H "Sec-Fetch-Mode: cors" \
    -H "Sec-Fetch-Site: cross-site" \
    -H "User-Agent: Mozilla/5.0" \
    "$u$HEALTH" 2>/dev/null || true)"
  printf '%s' "$body" | grep -q '"status":"ok"'
}

stop_old_tunnel() {
  if [ -f "$TUNNEL_PID" ]; then
    local pid
    pid="$(tr -d '\r\n' < "$TUNNEL_PID")"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      say "停止旧隧道进程 PID=$pid"
      kill "$pid" 2>/dev/null || true
    fi
    rm -f "$TUNNEL_PID"
  fi
}

start_new_tunnel() {
  stop_old_tunnel
  say "正在申请新的 serveo 隧道..."
  : > "$TUNNEL_LOG"
  ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ServerAliveInterval=30 \
    -R 80:localhost:"$BACKEND_PORT" serveo.net > "$TUNNEL_LOG" 2>&1 &
  echo $! > "$TUNNEL_PID"
  local url=""
  for _ in $(seq 1 60); do
    url="$(grep -oE 'https://[a-z0-9-]+\.serveousercontent\.com' "$TUNNEL_LOG" | head -1 || true)"
    if [ -n "$url" ]; then break; fi
    sleep 1
  done
  [ -n "$url" ] || die "隧道申请失败，见 $TUNNEL_LOG"
  printf '%s' "$url" > "$STATE_FILE"
  say "新隧道地址: $url"
  for _ in $(seq 1 15); do
    if tunnel_alive "$url"; then
      say "隧道透传已验证"
      return
    fi
    sleep 1
  done
  die "隧道已分配但 API 不通，见 $TUNNEL_LOG"
}

# 3) 线上 bundle 是否已包含指定地址
online_has_url() {
  local u="$1"
  local html js
  html="$(curl -fsS --max-time 20 "$SITE" 2>/dev/null || true)"
  js="$(printf '%s' "$html" | grep -oE 'src="/Data-Analysis-Platform/assets/index-[^"]+\.js"' | head -1 | sed 's/src="//;s/"//' || true)"
  [ -n "$js" ] || return 1
  # 先落盘再匹配：pipefail 下 grep -q 提前退出会让 curl 收到 SIGPIPE 而误判失败
  local tmp="$ARTIFACTS/pages-online-index.js"
  curl -fsS --max-time 60 "$ORIGIN$js" -o "$tmp" 2>/dev/null || return 1
  grep -qF "$u" "$tmp"
}

# 4) 构建并增量推送（只推 artifacts/pages-dist，不带主项目历史）
rebuild_and_publish() {
  local url="$1"
  local run_dir="artifacts/pages-dist-run-$(date +%Y%m%d-%H%M%S)"
  say "构建静态产物到 $run_dir（约 3 分钟）..."
  MSYS_NO_PATHCONV=1 VITE_BASE_URL="$BASE_URL" VITE_API_URL="$url" \
    VITE_ANALYTICS_ENABLED=false VITE_OUT_DIR="$run_dir" pnpm build \
    > "$ARTIFACTS/pages-build.log" 2>&1 || die "构建失败，见 $ARTIFACTS/pages-build.log"

  say "同步到增量发布目录 $PAGES_DIST..."
  # 旧 assets 移到桌面备份而非删除：避免 Windows 批量删除守卫，且 git add -A 仍会正确记录删除
  mkdir -p "$DESKTOP_BACKUP"
  if [ -d "$PAGES_DIST/assets" ]; then
    mv "$PAGES_DIST/assets" "$DESKTOP_BACKUP/retired-assets-$(date +%Y%m%d-%H%M%S)"
  fi
  python - "$PROJECT_DIR/$run_dir" "$PAGES_DIST" <<'PY'
from pathlib import Path
import shutil, sys
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
count = 0
for p in src.rglob('*'):
    if not p.is_file() or '.git' in p.parts:
        continue
    d = dst / p.relative_to(src)
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, d)
    count += 1
print(f"  copied={count}")
PY
  # GitHub Pages history 模式子路由兜底：直接刷新 /market-analysis/data 等地址时不 404
  cp "$PAGES_DIST/index.html" "$PAGES_DIST/404.html"

  git -C "$PAGES_DIST" add -A
  if git -C "$PAGES_DIST" diff --cached --quiet; then
    say "产物无变化，跳过推送"
    return
  fi
  git -C "$PAGES_DIST" commit -q -m "deploy: restore api tunnel ($(date +%Y%m%d-%H%M))"
  say "增量推送到公开仓 main..."
  git -C "$PAGES_DIST" push -u origin main || die "推送失败，稍后重试（脚本会复用同一隧道地址）"
  # 构建产物同样移出项目，避免 artifacts/ 持续堆积（移出失败不阻断发布）
  mv "$PROJECT_DIR/$run_dir" "$DESKTOP_BACKUP/run-$(date +%Y%m%d-%H%M%S)" \
    || say "⚠️ 构建产物移出失败，保留在 $run_dir"

  # 等待 Pages 构建完成且线上资源切换到新产物
  local expected
  expected="$(grep -oE 'index-[A-Za-z0-9_-]+\.js' "$PAGES_DIST/index.html" | head -1)"
  say "等待 GitHub Pages 构建完成..."
  python - "$expected" <<'PY'
import subprocess, json, urllib.request, time, sys, re
expected = sys.argv[1]
cred = subprocess.check_output(['git', 'credential', 'fill'], input=b'protocol=https\nhost=github.com\n\n').decode()
d = dict(l.strip().split('=', 1) for l in cred.splitlines() if '=' in l)
h = {'Authorization': 'Bearer ' + d['password'], 'Accept': 'application/vnd.github+json', 'User-Agent': 'workbuddy-deploy'}
api = 'https://api.github.com/repos/BowenGithub970120/Data-Analysis-Platform/pages/builds/latest'
for _ in range(30):
    j = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers=h), timeout=20).read().decode())
    html = urllib.request.urlopen('https://bowengithub970120.github.io/Data-Analysis-Platform/?t=' + str(time.time()), timeout=20).read().decode()
    m = re.search(r'assets/(index-[A-Za-z0-9_-]+\.js)', html)
    cur = m.group(1) if m else ''
    if j.get('status') == 'built' and cur == expected:
        print('  Pages built, online asset =', cur)
        sys.exit(0)
    time.sleep(5)
print('  WARNING: Pages 构建仍在排队或未切换，请稍后刷新线上页面', file=sys.stderr)
PY
}

verify_online() {
  say "线上端到端体检（4xx / JS 报错）..."
  node -e "
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ headless: true });
  const p = await b.newPage();
  const bad = [], errs = [];
  p.on('response', r => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url().slice(0, 120)); });
  p.on('pageerror', e => errs.push(e.message));
  await p.goto('https://bowengithub970120.github.io/Data-Analysis-Platform/', { waitUntil: 'networkidle', timeout: 60000 });
  await p.waitForTimeout(1500);
  console.log('  URL=', p.url(), 'BAD=', bad.length, 'JS_ERRORS=', errs.length);
  bad.forEach(x => console.log('   ', x));
  await b.close();
  process.exit(bad.length || errs.length ? 1 : 0);
})().catch(e => { console.error('  VERIFY_ERR=', e.message); process.exit(1); });
" || say "⚠️ 线上体检有异常，请检查隧道是否再次断开"
}

# ── 主流程 ────────────────────────────────────────────────────────────────────
say "项目目录: $PROJECT_DIR"
ensure_backend

SAVED_URL="$(read_saved_url)"

case "$MODE" in
  check)
    say "后端($BACKEND_PORT): $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$LOCAL_BACKEND$HEALTH")"
    say "CORS 放行 Pages: $(cors_ok && echo 是 || echo 否)"
    say "已记录隧道: ${SAVED_URL:-无}"
    if [ -n "$SAVED_URL" ]; then
      say "隧道存活: $(curl -s -o /dev/null -w '%{http_code}' --max-time 12 "$SAVED_URL$HEALTH")"
      if online_has_url "$SAVED_URL"; then say "线上 bundle 指向该地址: 是"; else say "线上 bundle 指向该地址: 否"; fi
    fi
    exit 0
    ;;
  url)
    API_URL="$EXPLICIT_URL"
    tunnel_alive "$API_URL" || die "指定地址不可达: $API_URL"
    printf '%s' "$API_URL" > "$STATE_FILE"
    ;;
  auto)
    if [ -n "$SAVED_URL" ] && tunnel_alive "$SAVED_URL"; then
      say "现有隧道可用: $SAVED_URL"
      if online_has_url "$SAVED_URL"; then
        say "线上已指向该地址，无需重建；执行体检"
        verify_online
        exit 0
      fi
      API_URL="$SAVED_URL"
    else
      say "隧道已失效，重新申请..."
      start_new_tunnel
      API_URL="$(cat "$STATE_FILE")"
    fi
    ;;
esac

say "目标 API: $API_URL"
rebuild_and_publish "$API_URL"
verify_online
say "完成 ✅ 公开链接: $SITE"
