/**
 * 清理端口脚本
 * 在启动服务前自动杀掉占用端口的进程
 */

const { execSync } = require('child_process')
const { createConnection } = require('net')
const os = require('os')

// 需要清理的端口列表
// 注意：端口 3000 在 Windows 排除范围 2967-3066 内（EACCES 权限拒绝），无法使用
// 当前前端使用 5173（不在排除范围内）
const PORTS = [5173, 5174, 8002, 5000, 8889, 3001, 3002]

function killPortWindows(port) {
  try {
    // 用 netstat 找所有本地监听该端口的 PID（兼容 IPv4/IPv6）
    const result = execSync(`netstat -ano`, { encoding: 'utf-8' })
    const lines = result.split('\n').filter((line) => {
      // 匹配 0.0.0.0:PORT 或 127.0.0.1:PORT 或 [::]:PORT，且状态为 LISTENING
      return line.includes(`:${port}`) && line.includes('LISTENING')
    })

    if (lines.length === 0) {
      return
    }

    const killed = new Set()
    lines.forEach((line) => {
      const parts = line.trim().split(/\s+/)
      const pid = parts[parts.length - 1]
      if (pid && !isNaN(pid) && pid !== '0' && !killed.has(pid)) {
        killed.add(pid)
        try {
          execSync(`taskkill /F /PID ${pid}`, { stdio: 'ignore' })
        } catch (e) {
          // 进程可能已经结束
        }
      }
    })
  } catch (error) {
    // 端口未被占用或查询失败
  }
}

function killPortUnix(port) {
  try {
    // 查找占用端口的进程
    const result = execSync(`lsof -ti:${port}`, { encoding: 'utf-8' })
    const pids = result
      .trim()
      .split('\n')
      .filter((pid) => pid)

    if (pids.length === 0) {
      return
    }

    // 杀掉进程
    pids.forEach((pid) => {
      try {
        execSync(`kill -9 ${pid}`, { stdio: 'ignore' })
      } catch (e) {
        // 进程可能已经结束
      }
    })
  } catch (error) {
    // 端口未被占用或查询失败
  }
}

function killPort(port) {
  if (os.platform() === 'win32') {
    killPortWindows(port)
  } else {
    killPortUnix(port)
  }
}

/**
 * 检测端口是否真正可用（ECONNREFUSED = 空闲，其他 = 被占用）
 * @returns {Promise<boolean>} true = 可用，false = 仍被占用
 */
function isPortAvailable(port) {
  return new Promise((resolve) => {
    const sock = createConnection({ port, host: '127.0.0.1', timeout: 500 }, () => {
      sock.destroy()
      resolve(false) // 连接成功 = 端口被占用
    })
    sock.on('error', (err) => {
      if (err.code === 'ECONNREFUSED') {
        resolve(true) // 拒绝连接 = 端口空闲
      } else {
        resolve(false) // 其他错误 = 端口被占用
      }
    })
    sock.on('timeout', () => {
      sock.destroy()
      resolve(false)
    })
  })
}

// ── quiet 模式：通过 --quiet 参数控制输出 ────────────────────────────────
const isQuiet = process.argv.includes('--quiet')
PORTS.forEach((port) => {
  killPort(port)
})

if (!isQuiet) {
  console.log('✅ 端口清理完成')
}

// 等待端口真正释放（最多 30 秒）
async function waitForPorts() {
  const MAX_WAIT = 30000
  const CHECK_INTERVAL = 1000
  const start = Date.now()

  for (const port of PORTS) {
    while (Date.now() - start < MAX_WAIT) {
      const available = await isPortAvailable(port)
      if (available) {
        break
      }
      await new Promise((r) => setTimeout(r, CHECK_INTERVAL))
    }
  }

  const elapsed = Date.now() - start
  if (!isQuiet) {
    console.log(`⏱  等待端口释放耗时: ${elapsed}ms`)
  }
  process.exit(0)
}

waitForPorts()
