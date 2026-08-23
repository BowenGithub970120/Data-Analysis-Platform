<template>
  <div class="miniapp-crawler-panel">
    <div class="flex items-center justify-between mb-5">
      <div>
        <h3 class="text-sm font-semibold text-text-primary">小程序爬虫</h3>
        <p class="text-xs text-text-muted mt-0.5">微信小程序 · 酷快 + 阿巴圭</p>
      </div>
      <button
        class="text-xs text-text-muted hover:text-primary transition-colors px-2 py-1 rounded"
        @click="refreshAll"
      >
        ↻ 刷新
      </button>
    </div>

    <div class="space-y-4">
      <!-- 统一控制行 -->
      <div class="flex gap-2">
        <button
          v-if="running"
          v-auth="'system:crawler-console:control'"
          class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
          @click="handleToggle"
        >
          ⏹ 停止全部
        </button>
        <button
          v-else
          v-auth="'system:crawler-console:control'"
          class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
          @click="handleToggle"
        >
          ▶ 立即爬取全部
        </button>
        <button
          class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
          @click="openConfig"
        >
          ⚙
        </button>
      </div>

      <!-- 汇总统计 -->
      <div class="grid grid-cols-3 gap-3">
        <div class="bg-bg-panel rounded-lg p-3 text-center">
          <div class="text-base font-bold text-text-primary">{{
            totalRecords.toLocaleString()
          }}</div>
          <div class="text-xs text-text-muted">总记录</div>
        </div>
        <div class="bg-bg-panel rounded-lg p-3 text-center">
          <div class="text-base font-bold text-primary-green">+{{ totalToday }}</div>
          <div class="text-xs text-text-muted">今日新增</div>
        </div>
        <div class="bg-bg-panel rounded-lg p-3 text-center">
          <div class="text-xs font-medium text-text-secondary truncate">{{
            lastUpdate || '—'
          }}</div>
          <div class="text-xs text-text-muted">最近更新</div>
        </div>
      </div>

      <!-- 各小程序卡片（合并） -->
      <div class="glass-card p-3 space-y-2">
        <div v-for="mp in miniPrograms" :key="mp.id" class="flex items-center justify-between py-1">
          <div class="flex items-center gap-2 min-w-0">
            <span class="text-base flex-shrink-0">{{ mp.emoji }}</span>
            <div class="min-w-0">
              <div class="text-xs font-medium text-text-primary truncate">{{ mp.name }}</div>
              <div class="text-2xs text-text-muted truncate">{{ mp.description }}</div>
            </div>
          </div>
          <div class="flex items-center gap-2 flex-shrink-0">
            <span
              class="inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded-full"
              :class="
                runningMpId === mp.id
                  ? 'bg-primary/15 text-primary border border-primary/25'
                  : 'bg-white/8 text-text-muted'
              "
            >
              <span
                v-if="runningMpId === mp.id"
                class="w-1.5 h-1.5 rounded-full bg-primary animate-pulse"
              />
              {{ runningMpId === mp.id ? '运行中' : '空闲' }}
            </span>
            <button
              v-if="runningMpId === mp.id"
              v-auth="'system:crawler-console:control'"
              class="text-xs px-2 py-1 rounded transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
              @click="handleStopMp(mp)"
            >
              ⏹
            </button>
            <button
              v-else
              v-auth="'system:crawler-console:control'"
              class="text-xs px-2 py-1 rounded transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
              :disabled="!!runningMpId && runningMpId !== mp.id"
              @click="handleStartOne(mp)"
            >
              ▶
            </button>
          </div>
        </div>
      </div>

      <!-- 日志 -->
      <div v-if="logLines.length > 0" class="mt-1">
        <div class="flex items-center justify-between mb-1">
          <span class="text-xs text-text-muted">最近日志</span>
          <span class="text-xs text-text-muted">{{ logLines.length }} 条</span>
        </div>
        <div
          ref="logBoxRef"
          class="bg-bg-panel rounded-lg p-2 max-h-48 overflow-y-auto space-y-0.5"
        >
          <div
            v-for="(line, i) in logLines.slice(-50)"
            :key="i"
            class="text-xs text-text-secondary font-mono leading-relaxed"
          >
            {{ line }}
          </div>
        </div>
      </div>
    </div>

    <!-- 配置弹窗 -->
    <Teleport to="body">
      <Transition name="dialog-fade">
        <div v-if="showConfigDialog" class="config-backdrop" @click.self="showConfigDialog = false">
          <div class="config-dialog">
            <div class="config-dialog-header">
              <div>
                <h3 class="text-sm font-semibold text-text-primary">小程序爬虫配置</h3>
                <p class="text-xs text-text-muted mt-0.5">配置所有小程序的 API 地址和认证信息</p>
              </div>
              <button class="config-close" @click="showConfigDialog = false">✕</button>
            </div>
            <div class="config-dialog-body">
              <div v-for="(mp, idx) in configList" :key="mp.id" class="config-mp-card">
                <div class="flex items-center gap-2 mb-3">
                  <span class="text-base">{{ mp.emoji }}</span>
                  <span class="text-sm font-medium text-text-primary">{{ mp.name }}</span>
                </div>
                <div class="space-y-2">
                  <div>
                    <label class="block text-xs text-text-muted mb-1">API URL</label>
                    <input
                      v-model="configList[idx].api_url"
                      class="w-full bg-white/5 border border-white/10 rounded px-2 py-1.5 text-xs text-text-primary outline-none focus:border-primary/40"
                      :placeholder="`https://admin.cokuai.com/api/xxx`"
                    />
                  </div>
                  <div v-if="mp.id !== 'cokuai'" class="grid grid-cols-2 gap-2 mt-2">
                    <div>
                      <label class="block text-xs text-text-muted mb-1">最大翻页数</label>
                      <input
                        v-model.number="configList[idx].max_pages"
                        type="number"
                        min="1"
                        max="50"
                        class="w-full bg-white/5 border border-white/10 rounded px-2 py-1.5 text-xs text-text-primary outline-none focus:border-primary/40"
                      />
                    </div>
                    <div class="flex items-center gap-2 pt-5">
                      <label class="text-xs text-text-muted">增量爬取</label>
                      <label class="inline-flex items-center cursor-pointer">
                        <input
                          v-model="configList[idx].incremental"
                          type="checkbox"
                          class="sr-only peer"
                        />
                        <div
                          class="relative w-7 h-4 bg-white/10 peer-checked:bg-primary/40 rounded-full after:content-[''] after:absolute after:top-0.5 after:start-[2px] after:bg-white after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:after:translate-x-full"
                        />
                      </label>
                    </div>
                  </div>
                </div>
              </div>
            </div>
            <div class="config-dialog-footer">
              <button class="config-btn-cancel" @click="showConfigDialog = false">取消</button>
              <button class="config-btn-save" :disabled="saving" @click="saveAllConfig">
                {{ saving ? '保存中...' : '保存配置' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import { ref, computed, reactive, onMounted, onUnmounted } from 'vue'
  import { ElMessage } from '@/utils/element'
  import {
    getAllMiniProgramStatus,
    getAllMiniProgramStats,
    getMiniProgramLogs,
    type MiniProgramInfo,
    type MiniProgramCrawlerStats,
    createMiniProgramLogWs
  } from '@/api/system/crawler-miniapp'
  import {
    startCrawler,
    stopCrawler,
    getCrawlerConfig,
    updateCrawlerConfig
  } from '@/api/system/crawler-manage'
  import { getAccessToken } from '@/services/auth/auth-service'

  defineOptions({ name: 'MiniProgramCrawlerPanel' })

  const miniPrograms = ref<(MiniProgramInfo & { collapsed: boolean })[]>([
    {
      id: 'cokuai',
      name: '酷快',
      emoji: '📱',
      description: 'admin.cokuai.com · 肉类价格',
      enabled: true,
      api_url: '',
      auth_config: { tenant_id: 'cokuai', token: '' },
      collapsed: false
    },
    {
      id: 'abagui',
      name: '阿巴圭',
      emoji: '📦',
      description: 'api.abagui.com · 肉类价格',
      enabled: true,
      api_url: '',
      auth_config: {},
      collapsed: false
    }
  ])

  const running = ref(false)
  const runningMpId = ref<string | null>(null)
  const stats = reactive<Record<string, MiniProgramCrawlerStats>>({})
  const logLines = ref<string[]>([])
  const logBoxRef = ref<HTMLElement | null>(null)

  let pollTimer: ReturnType<typeof setInterval> | null = null
  let ws: WebSocket | null = null

  // ── 配置弹窗 ──
  const showConfigDialog = ref(false)
  const saving = ref(false)
  const configList = ref<
    {
      id: string
      name: string
      emoji: string
      api_url: string
      tenant_id: string
      token: string
      max_pages: number
      incremental: boolean
    }[]
  >([])

  async function openConfig() {
    configList.value = miniPrograms.value.map((mp) => ({
      id: mp.id,
      name: mp.name,
      emoji: mp.emoji,
      api_url: '',
      tenant_id: mp.id === 'cokuai' ? 'cokuai' : '',
      token: '',
      max_pages: 5,
      incremental: true
    }))

    try {
      const cfg = await getCrawlerConfig()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const miniappCfg = cfg.wechat_miniapp || ({} as any)
      const miniapps = miniappCfg.miniapps || {}
      configList.value = configList.value.map((item) => {
        const saved = miniapps[item.id] || {}
        return {
          ...item,
          api_url: saved.api_url || '',
          tenant_id: (saved.auth_config || {}).tenant_id || (item.id === 'cokuai' ? 'cokuai' : ''),
          token: (saved.auth_config || {}).token || '',
          max_pages: saved.max_pages ?? item.max_pages,
          incremental: saved.incremental ?? true
        }
      })
    } catch (error) {
      console.error('[MiniProgramCrawlerPanel->saved] error:', error)
    }

    showConfigDialog.value = true
  }

  async function saveAllConfig() {
    saving.value = true
    try {
      const fullConfig = await getCrawlerConfig()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const miniappCfg = fullConfig.wechat_miniapp || ({} as any)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const miniapps: Record<string, any> = {}

      for (const item of configList.value) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const entry: Record<string, any> = {
          enabled: true,
          name: item.name,
          api_url: item.api_url,
          max_pages: item.max_pages,
          incremental: item.incremental,
          auth_config: {
            tenant_id: item.tenant_id,
            token: item.token
          },
          headers: {}
        }
        miniapps[item.id] = entry
      }

      miniappCfg.miniapps = miniapps
      fullConfig.wechat_miniapp = miniappCfg
      await updateCrawlerConfig(fullConfig)
      ElMessage.success('配置已保存')
      showConfigDialog.value = false
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '保存失败')
    } finally {
      saving.value = false
    }
  }

  const totalRecords = computed(() =>
    miniPrograms.value.reduce((sum, mp) => sum + (stats[mp.id]?.total ?? 0), 0)
  )
  const totalToday = computed(() =>
    miniPrograms.value.reduce((sum, mp) => sum + (stats[mp.id]?.today ?? 0), 0)
  )
  const lastUpdate = computed(() => {
    const dates = miniPrograms.value
      .map((mp) => stats[mp.id]?.last_update)
      .filter(Boolean) as string[]
    return dates.sort().reverse()[0]?.slice(5, 16) ?? null
  })

  async function refreshAll() {
    try {
      const [s, st] = await Promise.all([getAllMiniProgramStatus(), getAllMiniProgramStats()])
      running.value = Object.values(s).some((v) => v?.running)
      // 追踪当前运行的小程序
      for (const [id, status] of Object.entries(s)) {
        if (status.running) runningMpId.value = id
      }
      if (!running.value) runningMpId.value = null
      Object.assign(stats, st)
      const logs = await getMiniProgramLogs(200)
      logLines.value = logs
    } catch (error) {
      console.error('[MiniProgramCrawlerPanel->logs] error:', error)
    }
  }

  async function handleToggle() {
    if (running.value) {
      await handleStop()
    } else {
      await handleStartAll()
    }
  }

  async function handleStartAll() {
    // "全部启动"按钮：依次启动所有启用的小程序
    for (const mp of miniPrograms.value.filter((m) => m.enabled)) {
      await handleStartOne(mp)
      // 等待完成再启动下一个
      while (runningMpId.value) {
        await new Promise((r) => setTimeout(r, 2000))
      }
    }
  }

  async function handleStartOne(mp: MiniProgramInfo) {
    try {
      const res = await startCrawler('wechat_miniapp', {
        miniapp_id: mp.id,
        page_size: 600,
        max_pages: mp.id === 'abagui' ? 5 : 1,
        incremental: true
      })
      if (res.success) {
        ElMessage.success(`${mp.name} 爬虫已启动`)
        running.value = true
        runningMpId.value = mp.id
        connectWs()
      } else {
        ElMessage.warning(res.message || '启动失败')
      }
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '启动失败')
    }
  }

  async function handleStopMp(mp: MiniProgramInfo) {
    try {
      const res = await stopCrawler('wechat_miniapp', mp.id)
      if (res.success) {
        ElMessage.success(`${mp.name} 爬虫已停止`)
      }
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '停止失败')
    }
  }

  async function handleStop() {
    try {
      const mpId = runningMpId.value
      const res = await stopCrawler('wechat_miniapp', mpId || undefined)
      if (res.success) {
        ElMessage.success('小程序爬虫已停止')
        running.value = false
        runningMpId.value = null
      }
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '停止失败')
    }
  }

  async function connectWs() {
    if (ws && ws.readyState === WebSocket.OPEN) return
    const accessToken = (await getAccessToken()) ?? ''
    if (!accessToken) {
      console.warn('[MiniProgramCrawler] 无 access token，跳过 WebSocket')
      return
    }
    ws = createMiniProgramLogWs(
      accessToken,
      (data) => {
        if (data.log) {
          logLines.value.push(data.log)
          if (logLines.value.length > 500) logLines.value = logLines.value.slice(-500)
        }
        if (data.status) {
          running.value = data.status.running ?? running.value
        }
      },
      () => {
        ws = null
      },
      () => {
        ws = null
      }
    )
  }

  onMounted(async () => {
    await refreshAll()
    pollTimer = setInterval(async () => {
      try {
        const s = await getAllMiniProgramStatus()
        running.value = Object.values(s).some((v) => v?.running)
        if (!running.value) runningMpId.value = null
        if (running.value && !ws) connectWs()
      } catch (error) {
        console.error('[MiniProgramCrawlerPanel->s] error:', error)
      }
    }, 5000)
  })

  onUnmounted(() => {
    if (pollTimer) clearInterval(pollTimer)
    if (ws) ws.close()
  })
</script>

<style scoped>
  .text-2xs {
    font-size: 10px;
  }

  .config-backdrop {
    position: fixed;
    inset: 0;
    z-index: 200;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgb(0 0 0 / 55%);
    backdrop-filter: blur(4px);
  }

  .config-dialog {
    display: flex;
    flex-direction: column;
    width: 520px;
    max-height: 80vh;
    overflow: hidden;
    background: var(--bg-panel, var(--default-box-color, #fff));
    border: 1px solid rgb(255 255 255 / 8%);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xl);
  }

  .config-dialog-header {
    display: flex;
    flex-shrink: 0;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
    padding: 20px 20px 14px;
    border-bottom: 1px solid rgb(255 255 255 / 6%);
  }

  .config-close {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    font-size: 14px;
    color: var(--text-muted);
    cursor: pointer;
    background: rgb(255 255 255 / 4%);
    border: none;
    border-radius: 6px;
    transition: all 0.15s;
  }

  .config-close:hover {
    color: var(--el-color-danger);
    background: rgb(245 108 108 / 15%);
  }

  .config-dialog-body {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 12px;
    padding: 16px 20px;
    overflow-y: auto;
  }

  .config-mp-card {
    padding: 14px;
    background: rgb(255 255 255 / 2%);
    border: 1px solid rgb(255 255 255 / 6%);
    border-radius: var(--radius-lg);
  }

  .config-dialog-footer {
    display: flex;
    flex-shrink: 0;
    gap: 10px;
    justify-content: flex-end;
    padding: 14px 20px;
    border-top: 1px solid rgb(255 255 255 / 6%);
  }

  .config-btn-cancel {
    padding: 7px 18px;
    font-size: 13px;
    color: var(--text-muted);
    cursor: pointer;
    background: transparent;
    border: 0.5px solid rgb(255 255 255 / 10%);
    border-radius: 8px;
    transition: all 0.15s;
  }

  .config-btn-cancel:hover {
    background: rgb(255 255 255 / 4%);
  }

  .config-btn-save {
    padding: 7px 18px;
    font-size: 13px;
    color: var(--el-color-primary);
    cursor: pointer;
    background: rgb(64 158 255 / 18%);
    border: none;
    border-radius: 8px;
    transition: all 0.15s;
  }

  .config-btn-save:hover {
    background: rgb(64 158 255 / 28%);
  }

  .config-btn-save:disabled {
    cursor: not-allowed;
    opacity: 0.5;
  }

  .dialog-fade-enter-active,
  .dialog-fade-leave-active {
    transition: opacity 0.2s ease;
  }

  .dialog-fade-enter-active .config-dialog,
  .dialog-fade-leave-active .config-dialog {
    transition:
      transform 0.2s ease,
      opacity 0.2s ease;
  }

  .dialog-fade-enter-from,
  .dialog-fade-leave-to {
    opacity: 0;
  }

  .dialog-fade-enter-from .config-dialog,
  .dialog-fade-leave-to .config-dialog {
    opacity: 0;
    transform: scale(0.97);
  }
</style>
