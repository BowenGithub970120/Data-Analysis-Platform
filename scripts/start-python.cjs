/**
 * start-python.cjs
 * ─────────────────────────────────────────────────────────────────
 * Resolve the Python executable from the environment, then spawn
 * the backend entry-point with the remaining CLI arguments.
 *
 * Resolution order:
 *   1. PYTHON_PATH env variable
 *   2. .env.local  → PYTHON_PATH key
 *   3. .env        → PYTHON_PATH key
 *   4. Fallback: "python"
 *
 * Usage (in package.json scripts):
 *   "node scripts/start-python.cjs backend/start_simple.py 8002"
 */

const { spawn } = require('child_process')
const path = require('path')
const fs = require('fs')

// ── 编码安全的 stdio 转发（Windows GBK 终端兼容）────────────────────
// 问题：Python 输出含 emoji/中文时，直接 inherit stdio 会触发 GBK UnicodeEncodeError
// 解法：用 pipe 接收 UTF-8 字节流，再用 process.stdout.write(Buffer) 绕过编码
function pipeStdio(child) {
  const enc = 'utf8'

  if (child.stdout) {
    child.stdout.on('data', (chunk) => {
      const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, 'utf8')
      process.stdout.write(buf)
    })
  }
  if (child.stderr) {
    child.stderr.on('data', (chunk) => {
      const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, 'utf8')
      process.stderr.write(buf)
    })
  }

  // 缓存未被 consumed 的 stdin（如果父进程有输入）
  if (child.stdin && process.stdin.isTTY) {
    process.stdin.pipe(child.stdin)
  }
}

// ── .env parser (minimal, no deps) ─────────────────────────────────────────
function parseEnvFile(filePath) {
  if (!fs.existsSync(filePath)) return {}
  const result = {}
  for (const line of fs.readFileSync(filePath, 'utf8').split('\n')) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) continue
    const idx = trimmed.indexOf('=')
    if (idx === -1) continue
    const key = trimmed.slice(0, idx).trim()
    const value = trimmed
      .slice(idx + 1)
      .trim()
      .replace(/^['"]|['"]$/g, '')
    result[key] = value
  }
  return result
}

const root = path.resolve(__dirname, '..')
const envLocal = parseEnvFile(path.join(root, '.env.local'))
const envDefault = parseEnvFile(path.join(root, '.env'))

const pythonExe =
  process.env.PYTHON_PATH || envLocal.PYTHON_PATH || envDefault.PYTHON_PATH || 'python'

// Resolve backend port: CLI arg > BACKEND_PORT env > .env.local > default 8002
const backendPort =
  process.env.BACKEND_PORT || envLocal.BACKEND_PORT || envDefault.BACKEND_PORT || '8002'

const args = process.argv.slice(2)
const isQuiet = args.includes('--quiet')
const filteredArgs = args
  .filter((a) => a !== '--quiet')
  // Replace hardcoded port arg (pure digits) with resolved port
  .map((a) => (/^\d+$/.test(a) ? backendPort : a))

if (!isQuiet) {
  console.log(`[start-python] Using: ${pythonExe}`)
  console.log(`[start-python] Args : ${filteredArgs.join(' ')}`)
}

const child = spawn(pythonExe, filteredArgs, {
  stdio: ['ignore', 'pipe', 'pipe'],
  cwd: root,
  env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' }
})

// 编码安全转发：以 UTF-8 读取 Python 输出，Buffer 直写 stdout 绕过 GBK 编码
if (child.stdout) {
  child.stdout.on('data', (chunk) => {
    process.stdout.write(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, 'utf8'))
  })
}
if (child.stderr) {
  child.stderr.on('data', (chunk) => {
    process.stderr.write(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, 'utf8'))
  })
}

child.on('error', (err) => {
  console.error(`[start-python] Failed to start Python: ${err.message}`)
  console.error(
    '[start-python] Hint: Set PYTHON_PATH in .env.local, e.g. PYTHON_PATH=C:/ML/.venv/Scripts/python.exe'
  )
  process.exit(1)
})

child.on('close', (code) => {
  process.exit(code ?? 0)
})
