#!/usr/bin/env bash
# =============================================================================
# GitHub Pages 展示站 ↔ 本机后端（Cloudflare Quick Tunnel）
# =============================================================================
# 数据始终留在本地 SQLite，公开仓只推静态产物。
# 与 serveo 方案相比：
#   - 优先 Cloudflare Quick Tunnel（无 60 分钟过期）；出口 IP 被 429 限流时自动降级 localhost.run
#   - 两条通道均纯转发，数据不经过第三方存储
#   - API 域名写入 index.html 的 <meta name="art-api-origin">，运行时读取
#   - 域名变化时只需替换 index.html / 404.html 的一行并推送，无需重建 bundle
#
# 用法（Git Bash，项目根目录）：
#   bash scripts/deploy-pages-cf.sh              # 自动检测/新建隧道 → 同步线上 → 体检
#   bash scripts/deploy-pages-cf.sh --check      # 只读体检，不启动任何进程
#   bash scripts/deploy-pages-cf.sh --url HTTPS  # 复用已有 quick tunnel 地址
#
# 应急：浏览器控制台执行 localStorage.setItem('art_api_origin','https://xxx.trycloudflare.com')
#       即可立即切换后端，不必等部署。
# =============================================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

ARTIFACTS="$PROJECT_DIR/artifacts"
mkdir -p "$ARTIFACTS"
STATE_FILE="$ARTIFACTS/cf-tunnel-url.txt"
TUNNEL_LOG="$ARTIFACTS/cf-tunnel.log"
TUNNEL_PID="$ARTIFACTS/cf-tunnel.pid"
BACKEND_PID="$ARTIFACTS/pages-backend.pid"
PAGES_DIST="$ARTIFACTS/pages-dist"
CLOUDFLARED="$ARTIFACTS/bin/cloudflared.exe"
DESKTOP_BACKUP="$HOME/Desktop/ART-backups-2026-11-05/pages-artifacts"
ORIGIN="https://bowengithub970120.github.io"
BASE_URL="/Data-Analysis-Platform/"
SITE="$ORIGIN/Data-Analysis-Platform/"
HEALTH="/api/logs/health"
BACKEND_PORT=8003
LOCAL_BACKEND="http://127.0.0.1:$BACKEND_PORT"
PYTHON_WIN="C:/ML/.venv/Scripts/python.exe"

say() { printf '\n[pages-cf] %s\n' "$*"; }
die() { printf '\n[pages-cf] ERROR: %s\n' "$*" >&2; exit 1; }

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

cors_ok() {
  curl -fsS -D - -o /dev/null --max-time 5 -H "Origin: $ORIGIN" "$LOCAL_BACKEND$HEALTH" 2>/dev/null \
    | tr -d '\r' | grep -qi "^access-control-allow-origin: $ORIGIN$"
}

ensure_backend() {
  if curl -fsS --max-time 5 "$LOCAL_BACKEND$HEALTH" >/dev/null 2>&1 && cors_ok; then
    say "本机后端 $BACKEND_PORT 已就绪（CORS 已验证）"
    return
  fi
  say "本机后端 $BACKEND_PORT 未就绪或 CORS 异常，正在启动..."
  CORS_ORIGINS="$ORIGIN" "$PYTHON_WIN" -m uvicorn backend.main:app --host 127.0.0.1 --port "$BACKEND_PORT" \
    > "$ARTIFACTS/pages-backend.log" 2>&1 &
  echo $! > "$BACKEND_PID"
  for _ in $(seq 1 40); do
    if curl -fsS --max-time 3 "$LOCAL_BACKEND$HEALTH" >/dev/null 2>&1 && cors_ok; then
      say "本机后端 $BACKEND_PORT 启动成功（CORS 已验证）"
      return
    fi
    sleep 1
  done
  die "后端启动失败，见 $ARTIFACTS/pages-backend.log"
}

read_saved_url() {
  if [ -f "$STATE_FILE" ]; then
    local u
    u="$(tr -d '\r\n' < "$STATE_FILE")"
    [ -n "$u" ] && { printf '%s' "$u"; return; }
  fi
  if [ -f "$PAGES_DIST/index.html" ]; then
    grep -oE 'https://[a-z0-9-]+\.(trycloudflare\.com|serveousercontent\.com|app\.lhr\.life|localhost\.run)' "$PAGES_DIST/index.html" | head -1 || true
  fi
}

tunnel_alive() {
  local u="${1%/}"
  [ -n "$u" ] || return 1
  local headers body
  headers="$(curl -sS -D - -o /dev/null --max-time 15 \
    -H "Origin: $ORIGIN" \
    -H "Referer: $SITE" \
    -H "Sec-Fetch-Mode: cors" \
    -H "Sec-Fetch-Site: cross-site" \
    -H "User-Agent: Mozilla/5.0" \
    "$u$HEALTH" 2>/dev/null || true)"
  body="$(curl -fsS --max-time 15 -H "Origin: $ORIGIN" "$u$HEALTH" 2>/dev/null || true)"
  printf '%s' "$body" | grep -q '"status":"ok"' || return 1
  printf '%s' "$headers" | tr -d '\r' | grep -qi "^access-control-allow-origin: $ORIGIN$" || return 1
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

wait_tunnel_url() {
  local pattern="$1" tries="$2" url=""
  for _ in $(seq 1 "$tries"); do
    url="$(grep -oE "$pattern" "$TUNNEL_LOG" | head -1 || true)"
    if [ -n "$url" ]; then break; fi
    sleep 1
  done
  printf '%s' "$url"
}

verify_tunnel_url() {
  local url="$1"
  for _ in $(seq 1 20); do
    if tunnel_alive "$url"; then
      say "隧道透传 + CORS 已验证: $url"
      printf '%s' "$url" > "$STATE_FILE"
      return 0
    fi
    sleep 1
  done
  return 1
}

start_cloudflare_tunnel() {
  [ -f "$CLOUDFLARED" ] || return 1
  say "正在申请 Cloudflare Quick Tunnel..."
  : > "$TUNNEL_LOG"
  "$CLOUDFLARED" tunnel --url "http://127.0.0.1:$BACKEND_PORT" --no-autoupdate \
    > "$TUNNEL_LOG" 2>&1 &
  echo $! > "$TUNNEL_PID"
  local url
  url="$(wait_tunnel_url 'https://[a-z0-9-]+\.trycloudflare\.com' 30)"
  [ -n "$url" ] || { say "Cloudflare 申请失败（见 $TUNNEL_LOG）"; return 1; }
  verify_tunnel_url "$url"
}

start_localhost_run_tunnel() {
  say "降级申请 localhost.run SSH 隧道..."
  : > "$TUNNEL_LOG"
  ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ServerAliveInterval=30 \
    -R 80:localhost:"$BACKEND_PORT" nokey@localhost.run > "$TUNNEL_LOG" 2>&1 &
  echo $! > "$TUNNEL_PID"
  local url
  url="$(wait_tunnel_url 'https://[a-z0-9-]+\.(app\.lhr\.life|localhost\.run)' 40)"
  [ -n "$url" ] || { say "localhost.run 申请失败（见 $TUNNEL_LOG）"; return 1; }
  verify_tunnel_url "$url"
}

start_serveo_tunnel() {
  say "降级申请 serveo SSH 隧道..."
  : > "$TUNNEL_LOG"
  ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ServerAliveInterval=30 \
    -R 80:localhost:"$BACKEND_PORT" serveo.net > "$TUNNEL_LOG" 2>&1 &
  echo $! > "$TUNNEL_PID"
  local url
  url="$(wait_tunnel_url 'https://[a-z0-9-]+\.serveousercontent\.com' 60)"
  [ -n "$url" ] || { say "serveo 申请失败（见 $TUNNEL_LOG）"; return 1; }
  verify_tunnel_url "$url"
}

start_new_tunnel() {
  stop_old_tunnel
  start_cloudflare_tunnel \
    || { stop_old_tunnel; start_serveo_tunnel; } \
    || { stop_old_tunnel; start_localhost_run_tunnel; } \
    || die "所有隧道通道均不可用，见 $TUNNEL_LOG"
}

online_index() {
  curl -fsS --max-time 25 "$SITE" 2>/dev/null || true
}

online_has_url() {
  local u="$1"
  online_index | grep -qF "$u"
}

wait_pages_built() {
  local expected="$1"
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
    if j.get('status') == 'built' and expected in html:
        print('  Pages built, meta =', expected)
        sys.exit(0)
    time.sleep(5)
print('  WARNING: Pages 构建仍在排队或未切换，请稍后刷新线上页面', file=sys.stderr)
PY
}

# 只替换 index.html / 404.html 中的 meta content，不触碰任何业务数据
patch_pages_meta() {
  local u="$1"
  python - "$PAGES_DIST" "$u" <<'PY'
from pathlib import Path
import re, sys
dist, url = Path(sys.argv[1]), sys.argv[2]
pat = re.compile(r'(<meta\s+name="art-api-origin"\s+content=")[^"]*(")')
for name in ('index.html', '404.html'):
    p = dist / name
    text = p.read_text(encoding='utf-8')
    new, n = pat.subn(lambda m: m.group(1) + url + m.group(2), text, count=1)
    if n != 1:
        raise SystemExit(f'{name} 缺少 art-api-origin meta，需要首次全量构建')
    p.write_bytes(new.encode('utf-8'))
print(f'  patched index.html + 404.html -> {url}')
PY
}

sync_tunnel_url() {
  local url="$1"
  say "同步 API 域名到线上（仅改 index.html / 404.html）..."
  patch_pages_meta "$url"
  git -C "$PAGES_DIST" add index.html 404.html
  if git -C "$PAGES_DIST" diff --cached --quiet; then
    say "产物 meta 无变化"
  else
    git -C "$PAGES_DIST" commit -q -m "deploy: point to cf tunnel ($(date +%Y%m%d-%H%M))"
    git -C "$PAGES_DIST" push -u origin main || die "推送失败"
  fi
  wait_pages_built "$url"
}

rebuild_and_publish() {
  local url="$1"
  local run_dir="artifacts/pages-dist-run-$(date +%Y%m%d-%H%M%S)"
  say "首次构建静态产物到 $run_dir（约 3 分钟）..."
  MSYS_NO_PATHCONV=1 VITE_BASE_URL="$BASE_URL" VITE_API_URL="$url" \
    VITE_ANALYTICS_ENABLED=false VITE_OUT_DIR="$run_dir" pnpm build \
    > "$ARTIFACTS/pages-build.log" 2>&1 || die "构建失败，见 $ARTIFACTS/pages-build.log"

  say "同步到增量发布目录 $PAGES_DIST..."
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
print(f'  copied={count}')
PY
  cp "$PAGES_DIST/index.html" "$PAGES_DIST/404.html"
  git -C "$PAGES_DIST" add -A
  if git -C "$PAGES_DIST" diff --cached --quiet; then
    say "产物无变化，跳过推送"
    return
  fi
  git -C "$PAGES_DIST" commit -q -m "deploy: cf tunnel runtime api ($(date +%Y%m%d-%H%M))"
  git -C "$PAGES_DIST" push -u origin main || die "推送失败"
  mv "$PROJECT_DIR/$run_dir" "$DESKTOP_BACKUP/run-$(date +%Y%m%d-%H%M%S)" \
    || say "⚠️ 构建产物移出失败，保留在 $run_dir"
  wait_pages_built "$url"
}

verify_online() {
  say "线上端到端体检..."
  node -e "
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ headless: true });
  const p = await b.newPage();
  const bad = [], errs = [];
  p.on('response', r => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url().slice(0, 120)); });
  p.on('pageerror', e => errs.push(e.message));
  await p.goto('https://bowengithub970120.github.io/Data-Analysis-Platform/market-analysis/data', { waitUntil: 'networkidle', timeout: 60000 });
  await p.waitForTimeout(2000);
  const corsBad = bad.filter(x => /trycloudflare|serveousercontent|\/api\//.test(x));
  console.log('  URL=', p.url(), 'BAD=', bad.length, 'API_BAD=', corsBad.length, 'JS_ERRORS=', errs.length);
  bad.forEach(x => console.log('   ', x));
  await b.close();
  process.exit(corsBad.length || errs.length ? 1 : 0);
})().catch(e => { console.error('  VERIFY_ERR=', e.message); process.exit(1); });
" || say "⚠️ 线上体检有异常，请检查本机后端与隧道"
}

# ── 主流程 ────────────────────────────────────────────────────────────────────
say "项目目录: $PROJECT_DIR"

case "$MODE" in
  check)
    say "本机后端($BACKEND_PORT): $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$LOCAL_BACKEND$HEALTH")"
    say "CORS 放行 Pages: $(cors_ok && echo 是 || echo 否)"
    say "已记录隧道: $(read_saved_url)"
    say "cloudflared: $([ -f "$CLOUDFLARED" ] && "$CLOUDFLARED" --version || echo 未安装)"
    local_url="$(read_saved_url || true)"
    if [ -n "$local_url" ]; then
      say "隧道存活且 CORS 正常: $(tunnel_alive "$local_url" && echo 是 || echo 否)"
    fi
    exit 0
    ;;
  url)
    API_URL="$EXPLICIT_URL"
    tunnel_alive "$API_URL" || die "指定地址不可达或 CORS 异常: $API_URL"
    printf '%s' "$API_URL" > "$STATE_FILE"
    ;;
  auto)
    ensure_backend
    SAVED_URL="$(read_saved_url || true)"
    if [ -n "$SAVED_URL" ] && tunnel_alive "$SAVED_URL"; then
      say "现有隧道可用: $SAVED_URL"
      API_URL="$SAVED_URL"
    else
      say "隧道已失效，重新申请..."
      start_new_tunnel
      API_URL="$(cat "$STATE_FILE")"
    fi
    ;;
esac

say "目标 API: $API_URL"
if online_has_url "$API_URL"; then
  say "线上已指向该地址，执行体检"
  verify_online
  exit 0
fi

if grep -q 'name="art-api-origin"' "$PAGES_DIST/index.html" 2>/dev/null; then
  sync_tunnel_url "$API_URL"
else
  rebuild_and_publish "$API_URL"
fi
verify_online
say "完成 ✅ 公开链接: $SITE"
