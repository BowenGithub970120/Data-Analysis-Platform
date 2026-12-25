<template>
  <div class="customs-crawler-panel">
    <div class="flex items-center justify-between mb-5">
      <div>
        <h3 class="text-sm font-semibold text-text-primary">海关数据爬虫</h3>
        <p class="text-xs text-text-muted mt-0.5">海关总署CIFER查询 · 输华肉类企业名单</p>
      </div>
      <button
        class="text-xs text-text-muted hover:text-primary transition-colors px-2 py-1 rounded"
        @click="refreshAll"
      >
        ↻ 刷新
      </button>
    </div>

    <div class="space-y-4">
      <!-- CIFER 查询 -->
      <div class="glass-card p-4">
        <div class="flex items-center justify-between mb-3" data-console-source-key="customs_cifer">
          <div class="flex items-center gap-2">
            <span class="text-xl">🏭</span>
            <div>
              <div class="text-sm font-medium text-text-primary">CIFER准入工厂</div>
              <div class="text-xs text-text-muted">customs.gjzwfw.gov.cn</div>
            </div>
          </div>
          <span
            class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
            :class="
              status.cifer?.running ? 'bg-primary/15 text-primary' : 'bg-white/8 text-text-muted'
            "
          >
            <span
              v-if="status.cifer?.running"
              class="w-1.5 h-1.5 rounded-full bg-primary animate-pulse"
            />
            {{ status.cifer?.running ? '运行中' : '空闲' }}
          </span>
        </div>

        <!-- 6px 进度条 -->
        <div v-if="status.cifer?.running" class="mb-3">
          <div class="flex items-center gap-2 text-xs text-text-muted mb-1">
            <span>{{ pageLabel(status.cifer) }}</span>
            <span>{{ percentLabel(status.cifer) }}</span>
          </div>
          <ElProgress
            :percentage="clampPercent(status.cifer.progress)"
            :stroke-width="6"
            :show-text="false"
            aria-label="CIFER 爬取进度"
          />
        </div>

        <div class="grid grid-cols-3 gap-2 mb-3">
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-text-primary">{{
              stats.cifer?.total?.toLocaleString() ?? '—'
            }}</div>
            <div class="text-xs text-text-muted">总记录</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-primary">+{{ stats.cifer?.today ?? 0 }}</div>
            <div class="text-xs text-text-muted">今日新增</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-xs font-medium text-text-secondary truncate">
              {{ stats.cifer?.last_update ? stats.cifer.last_update.slice(5, 16) : '—' }}
            </div>
            <div class="text-xs text-text-muted">最近更新</div>
          </div>
        </div>

        <div class="flex gap-2">
          <button
            v-if="status.cifer?.running"
            v-auth="'system:crawler-console:control'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
            @click="handleStop('cifer')"
          >
            ⏹ 停止
          </button>
          <button
            v-else
            v-auth="'system:crawler-console:control'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
            @click="handleStart('cifer')"
          >
            ▶ 立即爬取
          </button>
          <button
            class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
            @click="openCiferConfig"
          >
            ⚙
          </button>
        </div>
      </div>

      <!-- 输华肉类名单 -->
      <div class="glass-card p-4">
        <div class="flex items-center justify-between mb-3" data-console-source-key="customs_meat">
          <div class="flex items-center gap-2">
            <span class="text-xl">🥩</span>
            <div>
              <div class="text-sm font-medium text-text-primary">输华肉类名单</div>
              <div class="text-xs text-text-muted">customs.gjzwfw.gov.cn</div>
            </div>
          </div>
          <span
            class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
            :class="
              status.meat?.running ? 'bg-warning/15 text-warning' : 'bg-white/8 text-text-muted'
            "
          >
            <span
              v-if="status.meat?.running"
              class="w-1.5 h-1.5 rounded-full bg-warning animate-pulse"
            />
            {{ status.meat?.running ? '运行中' : '空闲' }}
          </span>
        </div>

        <!-- 6px 进度条 -->
        <div v-if="status.meat?.running" class="mb-3">
          <div class="flex items-center gap-2 text-xs text-text-muted mb-1">
            <span>{{ pageLabel(status.meat) }}</span>
            <span>{{ percentLabel(status.meat) }}</span>
          </div>
          <ElProgress
            :percentage="clampPercent(status.meat.progress)"
            :stroke-width="6"
            :show-text="false"
            aria-label="输华肉类名单爬取进度"
          />
        </div>

        <div class="grid grid-cols-3 gap-2 mb-3">
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-text-primary">{{
              stats.meat?.total?.toLocaleString() ?? '—'
            }}</div>
            <div class="text-xs text-text-muted">总记录</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-primary">+{{ stats.meat?.today ?? 0 }}</div>
            <div class="text-xs text-text-muted">今日新增</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-xs font-medium text-text-secondary truncate">
              {{ stats.meat?.last_update ? stats.meat.last_update.slice(5, 16) : '—' }}
            </div>
            <div class="text-xs text-text-muted">最近更新</div>
          </div>
        </div>

        <div class="flex gap-2">
          <button
            v-if="status.meat?.running"
            v-auth="'system:crawler-console:control'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
            @click="handleStop('meat')"
          >
            ⏹ 停止
          </button>
          <button
            v-else
            v-auth="'system:crawler-console:control'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-warning/15 text-warning border border-warning/30 hover:bg-warning/25"
            @click="handleStart('meat')"
          >
            ▶ 立即爬取
          </button>
          <button
            class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
            @click="openMeatConfig"
          >
            ⚙
          </button>
        </div>
      </div>
    </div>

    <!-- CIFER 配置弹窗 -->
    <Teleport to="body">
      <div
        v-if="ciferConfigVisible"
        style="
          position: fixed;
          top: 0;
          left: 0;
          z-index: 9999;
          display: flex;
          align-items: center;
          justify-content: center;
          width: 100vw;
          height: 100vh;
          background: rgb(0 0 0 / 50%);
          backdrop-filter: blur(4px);
        "
        @click.self="ciferConfigVisible = false"
      >
        <div class="glass-card w-[440px] max-h-[85vh] overflow-y-auto p-5">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h3 class="text-base font-semibold text-text-primary">🏭 CIFER爬虫配置</h3>
              <p class="text-xs text-text-muted mt-0.5">修改后点击保存生效</p>
            </div>
            <button
              class="text-text-muted hover:text-text-primary text-lg leading-none"
              @click="ciferConfigVisible = false"
              >✕</button
            >
          </div>

          <div class="space-y-4">
            <div class="flex items-center justify-between">
              <span class="text-sm text-text-secondary">启用定时监听</span>
              <el-switch v-model="ciferSchedule.enabled" />
            </div>
            <div>
              <label class="text-xs text-text-muted mb-1 block">监听间隔</label>
              <el-select v-model="ciferSchedule.interval_hours" size="small" class="w-full">
                <el-option label="30分钟" :value="0.5" />
                <el-option label="1小时" :value="1" />
                <el-option label="3小时" :value="3" />
                <el-option label="6小时" :value="6" />
                <el-option label="12小时" :value="12" />
                <el-option label="24小时" :value="24" />
              </el-select>
            </div>
            <div>
              <label class="text-xs text-text-muted mb-1 block">爬取类别</label>
              <el-checkbox-group v-model="ciferSchedule.categories" size="small" @change="() => {}">
                <el-checkbox-button
                  v-for="cat in ciferCategoryOptions"
                  :key="cat.code"
                  :label="cat.code"
                >
                  {{ cat.label }}
                </el-checkbox-button>
              </el-checkbox-group>
            </div>
            <div class="flex justify-end gap-2 pt-2 border-t border-white/8">
              <el-button size="small" @click="ciferConfigVisible = false">取消</el-button>
              <el-button size="small" type="primary" :loading="ciferSaving" @click="saveCiferConfig"
                >保存配置</el-button
              >
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 输华肉类配置弹窗 -->
    <Teleport to="body">
      <div
        v-if="meatConfigVisible"
        style="
          position: fixed;
          top: 0;
          left: 0;
          z-index: 9999;
          display: flex;
          align-items: center;
          justify-content: center;
          width: 100vw;
          height: 100vh;
          background: rgb(0 0 0 / 50%);
          backdrop-filter: blur(4px);
        "
        @click.self="meatConfigVisible = false"
      >
        <div class="glass-card w-[440px] max-h-[85vh] overflow-y-auto p-5">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h3 class="text-base font-semibold text-text-primary">🥩 输华肉类爬虫配置</h3>
              <p class="text-xs text-text-muted mt-0.5">修改后点击保存生效</p>
            </div>
            <button
              class="text-text-muted hover:text-text-primary text-lg leading-none"
              @click="meatConfigVisible = false"
              >✕</button
            >
          </div>

          <div class="space-y-4">
            <div class="flex items-center justify-between">
              <span class="text-sm text-text-secondary">启用定时监听</span>
              <el-switch v-model="meatSchedule.enabled" />
            </div>
            <div>
              <label class="text-xs text-text-muted mb-1 block">监听间隔</label>
              <el-select v-model="meatSchedule.interval_hours" size="small" class="w-full">
                <el-option label="30分钟" :value="0.5" />
                <el-option label="1小时" :value="1" />
                <el-option label="3小时" :value="3" />
                <el-option label="6小时" :value="6" />
                <el-option label="12小时" :value="12" />
                <el-option label="24小时" :value="24" />
              </el-select>
            </div>
            <div class="flex justify-end gap-2 pt-2 border-t border-white/8">
              <el-button size="small" @click="meatConfigVisible = false">取消</el-button>
              <el-button size="small" type="primary" :loading="meatSaving" @click="saveMeatConfig"
                >保存配置</el-button
              >
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
  import { ref, reactive, onMounted, onUnmounted, onActivated, onDeactivated, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import api from '@/api/beef/beef-cattle'
  import { useConsoleBridge } from './composables/useConsoleBridge'

  defineOptions({ name: 'CustomsCrawlerPanel' })

  interface CrawlerItem {
    running: boolean
    progress: number
    current_page: number
    total_pages: number
    last_run?: string | null
  }

  interface StatItem {
    total: number
    today: number
    last_update: string | null
  }

  const status = reactive<Record<string, CrawlerItem>>({
    cifer: { running: false, progress: 0, current_page: 0, total_pages: 0, last_run: null },
    meat: { running: false, progress: 0, current_page: 0, total_pages: 0, last_run: null }
  })

  function clampPercent(value: number | undefined): number {
    if (value === undefined || !Number.isFinite(value)) return 0
    return Math.max(0, Math.min(100, Math.round(value)))
  }

  function pageLabel(item?: CrawlerItem): string {
    if (!item || !item.total_pages || item.total_pages <= 0) return '—'
    return `${item.current_page}/${item.total_pages} 页`
  }

  function percentLabel(item?: CrawlerItem): string {
    if (!item || !item.total_pages || item.total_pages <= 0) return '—'
    return `${clampPercent(item.progress)}%`
  }

  const stats = reactive<Record<string, StatItem>>({
    cifer: { total: 0, today: 0, last_update: null },
    meat: { total: 0, today: 0, last_update: null }
  })

  const ciferConfigVisible = ref(false)
  const meatConfigVisible = ref(false)
  const ciferSaving = ref(false)
  const meatSaving = ref(false)

  const ciferSchedule = reactive({
    enabled: false,
    interval_hours: 24,
    categories: ['0101'] as string[]
  })

  const meatSchedule = reactive({
    enabled: false,
    interval_hours: 24
  })

  const ciferCategoryOptions = [
    { code: '0101', label: '牛肉产品' },
    { code: '0102', label: '猪肉产品' },
    { code: '0103', label: '羊肉产品' },
    { code: '18', label: '水产品' }
  ]

  async function refreshStatus() {
    try {
      const [ciferRes, meatRes] = await Promise.all([
        api.getMonitorStatus(),
        api.getMeatMonitorStatus()
      ])

      if (ciferRes.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = ciferRes.data as Record<string, any>
        const ciferStatus = data?.cifer || data || {}
        status.cifer = {
          running: !!ciferStatus.running,
          progress: ciferStatus.progress ?? 0,
          current_page: ciferStatus.current_page ?? 0,
          total_pages: ciferStatus.total_pages ?? 0,
          last_run: ciferStatus.last_run ?? null
        }
      }

      if (meatRes.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = meatRes.data as Record<string, any>
        status.meat = {
          running: !!data.running,
          progress: data.progress ?? 0,
          current_page: data.current_page ?? 0,
          total_pages: data.total_pages ?? 0,
          last_run: data.last_run ?? null
        }
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->data] error:', error)
      // 静默失败
    }
  }

  async function refreshStats() {
    try {
      const [ciferRes, meatRes] = await Promise.all([
        api.getMonitorEnterprises(),
        api.getMeatMonitorEnterprises()
      ])

      if (ciferRes.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = ciferRes.data as Record<string, any>
        const s = data?.stats || {}
        const enterprises = data?.enterprises || []
        stats.cifer = {
          total: s.cifer_count ?? enterprises.length ?? 0,
          today: s.today_new ?? 0,
          last_update: s.last_update ?? null
        }
      }

      if (meatRes.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = meatRes.data as Record<string, any>
        const s = data?.stats || {}
        const enterprises = data?.enterprises || []
        stats.meat = {
          total: s.meat_import_count ?? enterprises.length ?? 0,
          today: s.today_new ?? 0,
          last_update: s.last_update ?? null
        }
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->enterprises] error:', error)
      // 静默失败
    }
  }

  async function refreshAll() {
    await Promise.all([refreshStatus(), refreshStats()])
  }

  async function handleStart(type: 'cifer' | 'meat') {
    try {
      const res = type === 'cifer' ? await api.triggerMonitor() : await api.triggerMeatMonitor()
      if (res.code === 200) {
        ElMessage.success(type === 'cifer' ? 'CIFER爬取已启动' : '输华肉类爬取已启动')
        status[type].running = true
        wasRunning = true
      } else {
        ElMessage.warning(res.message || '启动失败')
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->res] error:', error)
      ElMessage.error('网络错误')
    }
  }

  async function handleStop(type: 'cifer' | 'meat') {
    try {
      const res = type === 'cifer' ? await api.cancelMonitor() : await api.cancelMeatMonitor()
      if (res.code === 200) {
        ElMessage.success('已发送停止信号')
        status[type].running = false
      } else {
        ElMessage.warning(res.message || '取消失败')
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->res] error:', error)
      ElMessage.error('网络错误')
    }
  }

  async function openCiferConfig() {
    try {
      const res = await api.getMonitorScheduleConfig()
      if (res.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = res.data as Record<string, any>
        ciferSchedule.enabled = data.enabled ?? false
        ciferSchedule.interval_hours = data.cifer_interval_hours ?? data.interval_hours ?? 24
        ciferSchedule.categories = data.cifer_categories ?? ['0101']
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->data] error:', error)
      // 使用默认值
    }
    ciferConfigVisible.value = true
  }

  async function saveCiferConfig() {
    ciferSaving.value = true
    try {
      const res = await api.saveMonitorScheduleConfig({
        enabled: ciferSchedule.enabled,
        interval_hours: ciferSchedule.interval_hours,
        cifer_enabled: ciferSchedule.enabled,
        cifer_interval_hours: ciferSchedule.interval_hours,
        cifer_categories: ciferSchedule.categories
      })
      if (res.code === 200) {
        ElMessage.success('CIFER配置已保存')
        ciferConfigVisible.value = false
      } else {
        ElMessage.warning(res.message || '保存失败')
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->res] error:', error)
      ElMessage.error('网络错误')
    } finally {
      ciferSaving.value = false
    }
  }

  async function openMeatConfig() {
    try {
      const res = await api.getMeatScheduleConfig()
      if (res.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const data = res.data as Record<string, any>
        meatSchedule.enabled = data.enabled ?? false
        meatSchedule.interval_hours = data.meat_interval_hours ?? data.interval_hours ?? 24
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->data] error:', error)
      // 使用默认值
    }
    meatConfigVisible.value = true
  }

  async function saveMeatConfig() {
    meatSaving.value = true
    try {
      const res = await api.saveMeatScheduleConfig({
        enabled: meatSchedule.enabled,
        interval_hours: meatSchedule.interval_hours,
        meat_enabled: meatSchedule.enabled,
        meat_interval_hours: meatSchedule.interval_hours
      })
      if (res.code === 200) {
        ElMessage.success('输华肉类配置已保存')
        meatConfigVisible.value = false
      } else {
        ElMessage.warning(res.message || '保存失败')
      }
    } catch (error: unknown) {
      console.error('[CustomsCrawlerPanel->res] error:', error)
      ElMessage.error('网络错误')
    } finally {
      meatSaving.value = false
    }
  }

  // B4：移除 2s 轮询，消费唯一调度器的 viewModel 进度数据
  const bridge = useConsoleBridge()
  let wasRunning = false

  function syncFromViewModel(): void {
    const sources = bridge?.viewModel.value.sources ?? []
    const cifer = sources.find((s) => s.nativeKey === 'customs_cifer')
    const meat = sources.find((s) => s.nativeKey === 'customs_meat')
    if (cifer) {
      status.cifer = {
        running: cifer.state === 'running',
        progress: cifer.progress?.percent ?? 0,
        current_page: cifer.progress?.current ?? 0,
        total_pages: cifer.progress?.total ?? 0,
        last_run: cifer.stats.lastUpdate
      }
    }
    if (meat) {
      status.meat = {
        running: meat.state === 'running',
        progress: meat.progress?.percent ?? 0,
        current_page: meat.progress?.current ?? 0,
        total_pages: meat.progress?.total ?? 0,
        last_run: meat.stats.lastUpdate
      }
    }
    const anyRunning = status.cifer?.running || status.meat?.running
    if (wasRunning && !anyRunning) {
      void refreshAll()
      ElMessage.success('爬取完成，数据已更新')
    }
    wasRunning = Boolean(anyRunning)
  }

  watch(() => bridge?.tickSeq.value ?? 0, syncFromViewModel)

  onMounted(async () => {
    await refreshAll()
    syncFromViewModel()
  })

  onActivated(async () => {
    await refreshAll()
    syncFromViewModel()
  })

  onDeactivated(() => {
    wasRunning = false
  })
  onUnmounted(() => {
    wasRunning = false
  })
</script>
