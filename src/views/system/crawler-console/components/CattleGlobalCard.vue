<template>
  <div
    class="cg-card"
    :class="{ 'is-running': isRunning, 'is-error': hasError }"
    :data-console-source-key="config.key"
  >
    <!-- 顶部：状态灯 + 显示名 + 脚本名 + 目标DB（对齐 demo .card__top） -->
    <div class="cg-card__header">
      <span class="cg-card__state" :class="stateClass" :title="stateLabel" aria-hidden="true" />
      <div class="cg-card__title-row">
        <span class="cg-card__display-name" :title="config.displayName">
          {{ config.displayName }}
        </span>
        <span class="cg-card__script-name" :title="config.scriptName">
          {{ config.scriptName }}
        </span>
      </div>
      <span class="cg-card__db" :title="config.targetDb">{{ config.targetDb }}</span>
    </div>

    <!-- Badge 行 -->
    <div v-if="config.badges.length > 0" class="cg-card__badges">
      <span v-for="badge in config.badges" :key="badge" class="cg-card__badge">
        {{ badge }}
      </span>
    </div>

    <!-- 更新频率（去 emoji，与 demo 的纯文字语言一致） -->
    <div v-if="config.updateFrequency" class="cg-card__frequency">
      <span class="cg-card__frequency-text">{{ config.updateFrequency }}</span>
    </div>

    <!-- 覆盖范围提示（仅「美国」卡片：非侵入式说明，不改变触发逻辑） -->
    <div v-if="coverageHint" class="cg-card__coverage" :title="coverageHint.full">
      <span class="cg-card__coverage-icon">ⓘ</span>
      <span class="cg-card__coverage-text">{{ coverageHint.short }}</span>
    </div>

    <!-- 乌拉圭 PSD 提示（仅「乌拉圭」卡片：指引用户到上方 usda_psd 卡片更新平衡表） -->
    <div v-if="uruguayPsdHint" class="cg-card__coverage" :title="uruguayPsdHint.full">
      <span class="cg-card__coverage-icon">ⓘ</span>
      <span class="cg-card__coverage-text">{{ uruguayPsdHint.short }}</span>
    </div>

    <!-- 指标行 -->
    <div class="cg-card__metrics">
      <!-- DDD 模式进度条 -->
      <div v-if="isDddMode && dddStatus" class="cg-card__metric cg-card__metric--full">
        <span class="cg-card__metric-label">已采集</span>
        <div class="cg-card__progress-wrap cg-card__progress-wrap--slim">
          <ElProgress
            :percentage="dddProgressPercent"
            :stroke-width="4"
            :show-text="false"
            :aria-label="`${config.displayName} 已采集 ${dddStatus.tableCount ?? '—'} 表`"
          />
          <span class="cg-card__progress-text cg-card__progress-text--below">
            {{ dddStatus.tableCount ?? '—' }} 表 ·
            {{ dddStatus.totalRows != null ? dddStatus.totalRows.toLocaleString() : '—' }} 行
          </span>
        </div>
      </div>
      <!-- 旧模式指标 -->
      <template v-if="!isDddMode">
        <!-- 上次运行时间 -->
        <div class="cg-card__metric">
          <span class="cg-card__metric-label">上次运行</span>
          <span class="cg-card__metric-value">{{ lastRunText }}</span>
        </div>
        <!-- 耗时 -->
        <div class="cg-card__metric">
          <span class="cg-card__metric-label">耗时</span>
          <span class="cg-card__metric-value">{{ durationText }}</span>
        </div>
      </template>
      <!-- DDD 最后采集 / 旧模式预估 -->
      <div class="cg-card__metric">
        <span class="cg-card__metric-label">{{ isDddMode ? '最后采集' : '预估' }}</span>
        <span class="cg-card__metric-value cg-card__metric-value--muted">
          {{ isDddMode ? dddLastFetchedText : config.estimatedDuration }}
        </span>
      </div>
    </div>

    <!-- 强制全量刷新（仅 DDD 模式：UI 开关，影响 handleStart 传参，不 revert 既有 USA 改动） -->
    <label v-if="isDddMode" class="cg-card__force-refresh">
      <input v-model="forceFullRefresh" type="checkbox" />
      <span>强制全量刷新</span>
    </label>

    <!-- 按钮行 -->
    <div class="cg-card__actions">
      <button
        v-if="isRunning"
        class="cg-card__btn cg-card__btn--stop"
        :disabled="loading"
        @click="handleStop"
      >
        <span class="cg-card__btn-dot cg-card__btn-dot--stop" />
        {{ loading ? '停止中...' : '停止' }}
      </button>
      <button
        v-else
        class="cg-card__btn cg-card__btn--run"
        :disabled="loading"
        @click="handleStart"
      >
        <span class="cg-card__btn-dot cg-card__btn-dot--run" />
        {{ loading ? '启动中...' : '运行' }}
      </button>
      <button
        class="cg-card__btn cg-card__btn--ghost"
        :class="{ 'is-active': logExpanded }"
        @click="toggleLogs"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="16" y1="13" x2="8" y2="13" />
          <line x1="16" y1="17" x2="8" y2="17" />
          <polyline points="10 9 9 9 8 9" />
        </svg>
        日志
        <span v-if="logLines.length > 0" class="cg-card__log-count">{{ logLines.length }}</span>
      </button>
      <button
        v-if="logLines.length > 0"
        class="cg-card__btn cg-card__btn--ghost cg-card__btn--clear"
        title="清空日志"
        @click="handleClearLogs"
      >
        <svg
          width="12"
          height="12"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <polyline points="3 6 5 6 21 6" />
          <path
            d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"
          />
        </svg>
      </button>
      <span class="cg-card__state-pill" :class="stateClass" :title="`状态：${stateLabel}`">
        {{ stateLabel }}
      </span>
    </div>

    <!-- 底部 2px 真实进度条：仅 DDD 模式有 tableCount 实测占比时填充 -->
    <div class="cg-card__progress" aria-hidden="true">
      <i v-if="isDddMode && dddStatus" :style="{ width: `${dddProgressPercent}%` }" />
    </div>

    <!-- 日志面板 -->
    <div v-if="logExpanded" class="cg-card__log-panel">
      <div v-if="logLines.length === 0" class="cg-card__log-empty">暂无日志</div>
      <div v-else ref="logBoxRef" class="cg-card__log-box">
        <div v-for="(line, i) in logLines" :key="i" class="cg-card__log-line">
          {{ line }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, nextTick, watch } from 'vue'
  import {
    startCattleGlobalScript,
    stopCattleGlobalScript,
    getCattleGlobalLogs,
    clearCattleGlobalLogs,
    startCGDDDFetch,
    startShippingCrawl,
    stopCGDDDFetch,
    SHIPPING_SCRIPT_KEYS,
    type CattleGlobalCardConfig,
    type CattleGlobalStatus,
    type CGDDDSourceStatus
  } from '@/api/system/crawler-manage'
  import { triggerUsdaPsdPull, getUsdaPsdPullLogs } from '@/api/market/global-balance'
  import { ElMessage } from '@/utils/element'

  interface Props {
    config: CattleGlobalCardConfig
    status: CattleGlobalStatus | null
    dddStatus?: CGDDDSourceStatus | null
    isDddMode?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    dddStatus: null,
    isDddMode: false
  })

  const emit = defineEmits<{
    (e: 'start', key: string): void
    (e: 'stop', key: string): void
    (e: 'clear-logs', key: string): void
  }>()

  // ── DDD 模式派生状态 ──
  const dddProgressPercent = computed(() => {
    const count = props.dddStatus?.tableCount
    if (count == null) return 0
    // 基于 tableCount 估算进度（最多 50 张表 = 100%）
    const maxTables = 50
    return Math.min(100, Math.round((count / maxTables) * 100))
  })

  const dddLastFetchedText = computed(() => {
    const t = props.dddStatus?.lastFetched
    if (!t) return '—'
    return relativeTime(t)
  })

  // ── 覆盖范围提示（仅「美国」卡片）──
  // 修复 D：美国卡仅更新 usda_* 系列（约 37 表）；美国产业 tab（USADashboard S1-S5 链）
  // 还依赖大量独立采集源（AMS-LMR / MARS / 冷库 / CFTC COT / ERS / NASS 存栏 / 干旱 / WASDE /
  // pasture 等），这些源不随「美国」卡片联动，需用户在控制台单独触发。
  // 此处仅加文案提示，不改动卡片触发逻辑、不新增聚合调度、不触碰后端。
  const USA_COVERAGE_HINT = Object.freeze({
    short: '仅覆盖美国 USDA 系列（约 37 表）；美国产业 tab 还依赖独立源，需单独触发',
    full:
      '此卡片仅更新美国 USDA 系列（约 37 表）。美国产业 tab 还依赖以下独立源，需在控制台单独触发：' +
      'AMS 牲畜市场报告、MARS 农业监测、美国冷库库存、CFTC 持仓报告、' +
      'ERS 饲料谷物、ERS 牲畜展望、NASS 牛群存栏、美国干旱监测、WASDE 供需报告、牧场气象与土壤湿度等'
  }) as Readonly<{ short: string; full: string }>

  const coverageHint = computed<Readonly<{ short: string; full: string }> | null>(() =>
    props.config.key === 'usa' ? USA_COVERAGE_HINT : null
  )

  // ── 乌拉圭 PSD 提示（仅「乌拉圭」卡片）──
  // 乌拉圭的 USDA PSD 供需平衡表（产量/消费/贸易/库存）由独立的 usda_psd 卡片统一采集，
  // 此卡片（uruguay）仅更新 INAC 源，故加文案指引用户到上方 usda_psd 卡片触发更新。
  // 仅加文案提示，不改动 uruguay 卡片触发逻辑。
  const URUGUAY_PSD_HINT = Object.freeze({
    short: '乌拉圭 USDA PSD 平衡表请点上方「USDA PSD 平衡表」卡片更新',
    full:
      '乌拉圭的 USDA PSD 供需平衡表（产量/消费量/贸易/库存）由「USDA PSD 平衡表」卡片统一采集，' +
      '请点上方「USDA PSD 平衡表」卡片触发更新'
  }) as Readonly<{ short: string; full: string }>

  const uruguayPsdHint = computed<Readonly<{ short: string; full: string }> | null>(() =>
    props.config.key === 'uruguay' ? URUGUAY_PSD_HINT : null
  )

  // ── 旧模式派生状态 ──
  // ── 旧模式派生状态 ──
  const isRunning = computed(() => props.status?.running ?? false)
  const hasError = computed(() => Boolean(props.status?.start_error))

  const lastRunText = computed(() => {
    const t = props.status?.last_run
    if (!t) return '—'
    return relativeTime(t)
  })

  const durationText = computed(() => {
    const d = props.status?.last_duration
    if (d == null) return '—'
    if (d < 60) return `${Math.round(d)}s`
    const m = Math.floor(d / 60)
    const s = Math.round(d % 60)
    return s > 0 ? `${m}min ${s}s` : `${m}min`
  })

  const stateLabel = computed(() => {
    if (props.isDddMode && props.dddStatus) {
      if (props.dddStatus.status === 'running') return 'RUNNING'
      if (props.dddStatus.status === 'error') return 'ERROR'
      if ((props.dddStatus.tableCount ?? 0) > 0) return 'DONE'
      return 'IDLE'
    }
    if (isRunning.value) return 'RUNNING'
    if (hasError.value) return 'ERROR'
    return 'IDLE'
  })

  const stateClass = computed(() => {
    if (props.isDddMode && props.dddStatus) {
      if (props.dddStatus.status === 'running') return 'is-running'
      if (props.dddStatus.status === 'error') return 'is-error'
      if ((props.dddStatus.tableCount ?? 0) > 0) return 'is-done'
      return 'is-idle'
    }
    if (isRunning.value) return 'is-running'
    if (hasError.value) return 'is-error'
    return 'is-idle'
  })

  // ── 日志 ──
  const logExpanded = ref(false)
  const logLines = ref<string[]>([])
  const loading = ref(false)
  const logBoxRef = ref<HTMLElement | null>(null)
  // 强制全量刷新开关（仅 DDD 模式生效）：勾选时 handleStart 对非 usda_psd 卡片传 fullRefresh=true。
  // 仅影响 UI 开关，不 revert 既有 USA 改动（审计 #27 默认 false 逻辑保留）。
  const forceFullRefresh = ref(false)

  async function toggleLogs() {
    logExpanded.value = !logExpanded.value
    if (logExpanded.value && logLines.value.length === 0) {
      await fetchLogs()
    }
    await nextTick()
    scrollLogToBottom()
  }

  async function fetchLogs() {
    try {
      if (props.config.key === 'usda_psd') {
        const entries = await getUsdaPsdPullLogs(50)
        // entries 形如 [{startedAt, status, records, error}, ...] → 拼成可读行
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        logLines.value = entries.map((e: any) => {
          const when = (e.startedAt || e.started_at || '').slice(0, 19).replace('T', ' ')
          const status = e.status || 'unknown'
          const recs =
            e.recordsInserted != null || e.records_inserted != null
              ? `ins=${e.recordsInserted ?? e.records_inserted} upd=${e.recordsUpdated ?? e.records_updated ?? 0}`
              : e.records != null
                ? `rows=${e.records}`
                : ''
          const err = e.errorMessage || e.error_message || e.error || ''
          return `${when}  ${status}  ${recs}${err ? '  ERR: ' + err : ''}`
        })
        return
      }
      const lines = await getCattleGlobalLogs(props.config.key)
      logLines.value = lines
    } catch {
      // 静默失败
    }
  }

  function scrollLogToBottom() {
    nextTick(() => {
      if (logBoxRef.value) {
        logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight
      }
    })
  }

  watch(logLines, scrollLogToBottom)

  // ── 操作 ──
  async function handleStart() {
    loading.value = true
    try {
      if (props.config.key === 'usda_psd') {
        // 走 admin 端点,无需 isDddMode 判断
        await triggerUsdaPsdPull('crawler-console', null)
      } else if (props.isDddMode) {
        // 审计 #27：不再硬编码 fullRefresh=true。默认 false 让后端按更新窗口判断
        // （japan_estat monthly:15 等非更新窗口源会 SKIPPED，而不是每次强制全量刷新）。
        // 仅当用户显式选择"强制全量"时才传 true（当前 UI 无此选项，保持简单）。
        if (SHIPPING_SCRIPT_KEYS.has(props.config.key)) {
          // 海运 5 源走独立 shipping 模块路由（cattle-global /fetch 无对应 collector）
          await startShippingCrawl(props.config.key)
        } else {
          await startCGDDDFetch(props.config.key, forceFullRefresh.value)
        }
      } else {
        await startCattleGlobalScript(props.config.key)
      }
      emit('start', props.config.key)
    } catch (error: unknown) {
      // 错误由父级轮询状态感知，同时提示用户
      const err = error as { status?: number; message?: string } | undefined
      if (err?.status === 409) {
        // 审计 #11：fetch-all 运行中时单源请求返回 409
        ElMessage.warning('已有采集任务在运行，请等待完成后再试')
      } else {
        ElMessage.error('启动采集失败: ' + (err?.message || '未知错误'))
      }
    } finally {
      loading.value = false
    }
  }

  async function handleStop() {
    loading.value = true
    try {
      if (props.isDddMode) {
        if (SHIPPING_SCRIPT_KEYS.has(props.config.key)) {
          // 海运采集为同步端点，无独立 stop 接口，无需停止
          ElMessage.info('海运采集为同步任务，无需停止')
        } else {
          await stopCGDDDFetch(props.config.key)
        }
      } else {
        await stopCattleGlobalScript(props.config.key)
      }
      emit('stop', props.config.key)
    } catch {
      // 同上
    } finally {
      loading.value = false
    }
  }

  async function handleClearLogs() {
    try {
      await clearCattleGlobalLogs(props.config.key)
      logLines.value = []
      emit('clear-logs', props.config.key)
    } catch {
      // 静默
    }
  }

  // ── 工具 ──
  function relativeTime(iso: string): string {
    const diff = Date.now() - new Date(iso).getTime()
    const sec = Math.floor(diff / 1000)
    if (sec < 60) return `${sec}秒前`
    const min = Math.floor(sec / 60)
    if (min < 60) return `${min}分钟前`
    const hr = Math.floor(min / 60)
    if (hr < 24) return `${hr}小时前`
    const day = Math.floor(hr / 24)
    if (day < 30) return `${day}天前`
    return iso.slice(0, 10)
  }
</script>

<style scoped lang="scss" src="./CattleGlobalCard.scss"></style>

<style scoped lang="scss">
  .cg-card__progress-wrap--slim {
    display: flex;
    flex-direction: column;
    gap: 4px;
    height: auto;
    overflow: visible;
    background: transparent;
  }

  .cg-card__progress-text--below {
    position: static;
    inset: auto;
    justify-content: flex-start;
    font-size: 11px;
    line-height: 16px;
  }
</style>
