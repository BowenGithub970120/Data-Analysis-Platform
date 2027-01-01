<template>
  <div class="market-insight-page bg-bg-secondary text-text-primary p-6">
    <!-- ══ 页头：标题 + 训练状态 + 元信息 + 分级操作 ══ -->
    <header class="page-head">
      <div class="ph-main">
        <div class="ph-title">
          <h2>进口量预测</h2>
          <span class="state-pill" :class="statusPillClass">
            <span class="pdot"></span>{{ statusText }}
          </span>
        </div>
        <div class="ph-sub">
          <span>数据截止 {{ latestActualMonth || '—' }}</span>
          <span class="sep"></span>
          <span>目标月份 {{ store.summary?.target_month || '—' }}</span>
          <span class="sep"></span>
          <span
            >{{ bottomUpSuccessCount }}/{{ bottomUpTotalCountries }} 国 Bottom-Up · 加权集成</span
          >
          <span class="sep"></span>
          <span class="num">上次训练 {{ draftCreatedAt }}</span>
        </div>
      </div>
      <div class="ph-actions">
        <button
          v-auth="'market-analysis:insight:train'"
          class="btn btn--primary"
          type="button"
          :disabled="store.trainingActive"
          @click.prevent="runTraining"
        >
          <span v-if="store.trainingActive" class="trainbar__spinner"></span>
          {{ store.trainingActive ? '训练中…' : '训练模型' }}
        </button>
        <button
          v-auth="'market-analysis:insight:config'"
          class="btn btn--ghost"
          type="button"
          @click="store.settingsPanelVisible = true"
        >
          设置
        </button>
        <button
          v-auth="'market-analysis:insight:version'"
          class="btn btn--ghost"
          type="button"
          @click="store.versionDialogVisible = true"
        >
          版本
        </button>
        <ElDropdown trigger="click" @command="onMoreCommand">
          <button class="btn btn--quiet" type="button">更多</button>
          <template #dropdown>
            <ElDropdownMenu>
              <ElDropdownItem command="exog" :disabled="!store.summary">
                查看外部变量
              </ElDropdownItem>
              <ElDropdownItem command="clear" :disabled="store.trainingActive">
                清除缓存
              </ElDropdownItem>
            </ElDropdownMenu>
          </template>
        </ElDropdown>
      </div>
    </header>

    <!-- ══ 结论条：全页唯一结论 ══ -->
    <section v-if="store.summary" class="verdict">
      <p class="verdict__text">
        预计 <b>{{ store.summary?.target_month || '—' }}</b> 进口量
        <b>{{ formatTon(effectiveTotalForecast) }}</b
        >，较上期预测
        <b
          >{{ forecastDelta >= 0 ? '+' : '−'
          }}{{ formatPercent(Math.abs(absoluteForecastChangeRatio)) }}</b
        >，置信区间 <b>{{ intervalRangeText }}</b
        >；{{ verdictStructureText }}
      </p>
      <div class="verdict__chips">
        <div class="vchip">
          <span class="vchip__key">预测总量</span>
          <span class="vchip__value">{{ formatTon(effectiveTotalForecast) }}</span>
        </div>
        <div class="vchip">
          <span class="vchip__key">较上期</span>
          <span class="vchip__value" :class="forecastDelta >= 0 ? 'is-up' : 'is-down'"
            >{{ forecastDelta >= 0 ? '+' : '−'
            }}{{ formatPercent(Math.abs(absoluteForecastChangeRatio)) }}</span
          >
        </div>
        <div class="vchip">
          <span class="vchip__key">加权 MAPE</span>
          <span class="vchip__value">{{ formatPercent(bottomUpWeightedMape) }}</span>
        </div>
      </div>
    </section>

    <!-- ══ 四 Tab ══ -->
    <nav class="insight-tabs mb-4" role="tablist" aria-label="行情洞察视图切换">
      <button
        v-for="item in sectionTabs"
        :key="item.value"
        type="button"
        role="tab"
        class="insight-tab"
        :class="{ 'is-active': store.activeSection === item.value }"
        :aria-selected="store.activeSection === item.value"
        :aria-controls="`insight-pane-${item.value}`"
        @click="store.activeSection = item.value"
      >
        <span>{{ item.label }}</span>
        <small>{{ item.desc }}</small>
      </button>
    </nav>

    <div class="insight-data-area">
      <!-- 训练进行中：分国进度（已完成国家可先出结论） -->
      <section v-if="store.trainingActive" class="panel">
        <div class="panel-body panel-body--tight">
          <div class="trainbar">
            <span class="trainbar__spinner"></span>
            <span class="trainbar__text">{{ trainingProgressText }}</span>
            <div class="progress"><i :style="{ width: `${trainingPercent}%` }"></i></div>
            <span class="trainbar__pct">{{ trainingPercent }}%</span>
            <button class="btn btn--quiet" type="button" @click="actionsModule.resetTrainingLock()">
              放弃等待
            </button>
          </div>
          <div class="country-prog">
            <span
              v-for="item in trainingCountryStates"
              :key="item.key"
              class="cprog"
              :class="{ 'is-done': item.state === 'done', 'is-run': item.state === 'run' }"
            >
              <i></i>{{ item.label }}<template v-if="item.state === 'run'"> · 训练中</template>
              <template v-else-if="item.state === 'done'"> · 已完成</template>
            </span>
          </div>
        </div>
      </section>

      <!-- 加载态（非训练） -->
      <div v-else-if="store.loading" class="notice">
        <span>{{ store.loadingText || '正在加载数据…' }}</span>
      </div>

      <!-- 首次进入：三步引导 -->
      <section v-else-if="!store.summary" class="insight-empty">
        <div class="insight-empty__mark">01</div>
        <h4>还没有可用的预测结果</h4>
        <p> 完成下面三步即可生成第一份预测。训练约需 1-2 分钟，结果会缓存，下次进入秒开。 </p>
        <div class="steps">
          <div class="step" :class="{ 'is-done': dataSourceReady }">
            <em>STEP 1</em><strong>确认数据源</strong>
            <span class="step__evidence">{{ dataSourceEvidence }}</span>
          </div>
          <div class="step" :class="{ 'is-done': modelConfigReady }">
            <em>STEP 2</em><strong>配置分国模型</strong>
            <span class="step__evidence">{{ modelConfigEvidence }}</span>
          </div>
          <div class="step"><em>STEP 3</em><strong>开始训练</strong></div>
        </div>
        <div class="ph-actions">
          <button class="btn btn--ghost" type="button" @click="store.settingsPanelVisible = true">
            打开设置
          </button>
          <button class="btn btn--primary" type="button" @click="runTraining">开始训练</button>
        </div>
      </section>

      <div
        v-else
        :id="`insight-pane-${store.activeSection}`"
        role="tabpanel"
        :aria-label="activeTabLabel"
      >
        <ConclusionTab v-if="store.activeSection === 'conclusion'" />
        <TrendTab v-else-if="store.activeSection === 'trend'" />
        <StructureTab v-else-if="store.activeSection === 'structure'" />
        <ModelDiagnosticTab v-else />
      </div>
    </div>

    <!-- ══ 版本管理 Drawer：差异值 + 回滚 ══ -->
    <ElDrawer
      v-model="store.versionDialogVisible"
      title="预测版本管理"
      size="600px"
      direction="rtl"
      class="market-insight-version-drawer"
    >
      <div class="pane-stack">
        <section class="panel">
          <div class="panel-head">
            <div class="panel-head__title">
              <strong>当前草稿</strong>
              <span>保存后即成为可回滚的历史版本</span>
            </div>
          </div>
          <div class="panel-body panel-body--tight">
            <div class="vlist">
              <div class="vitem">
                <div class="vitem__main">
                  <div class="vitem__meta">
                    <span class="vpill is-current">当前</span>
                    {{ draftMetaText }}
                  </div>
                </div>
                <span class="vdiff">{{ formatTon(draftPointForecast) }}</span>
              </div>
            </div>
            <div class="notice">
              <span>预测数值以最新一次训练结果为准，回滚只切换「采用版本」标记。</span>
              <button
                class="dlink"
                type="button"
                :disabled="!store.forecastVersion || store.savingVersion"
                @click="actionsModule.saveCurrentVersion"
              >
                {{ store.savingVersion ? '保存中…' : '保存为版本' }}
              </button>
            </div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-head">
            <div class="panel-head__title">
              <strong>已保存版本</strong>
              <span>共 {{ store.forecastVersionList.length }} 条 · 差异相对当前草稿</span>
            </div>
          </div>
          <div class="panel-body panel-body--tight">
            <div v-if="store.forecastVersionList.length" class="vlist">
              <div v-for="row in store.forecastVersionList" :key="row.version_id" class="vitem">
                <div class="vitem__main">
                  <div class="vitem__meta">
                    <span class="vpill">{{ row.version_label }}</span>
                    {{ row.target_month }} · {{ row.model_summary?.model_name || '—' }} ·
                    {{ row.created_at || '—' }}
                  </div>
                  <div class="vitem__actions">
                    <button
                      type="button"
                      :disabled="store.savingVersion"
                      @click="restoreVersion(row.version_id)"
                    >
                      回滚
                    </button>
                    <button
                      type="button"
                      :disabled="store.deletingVersionId === row.version_id"
                      @click="
                        actionsModule.deleteForecastVersion(row.version_id, row.version_label)
                      "
                    >
                      {{ store.deletingVersionId === row.version_id ? '删除中…' : '删除' }}
                    </button>
                  </div>
                </div>
                <span class="vdiff" :class="versionDiffClass(row)">{{ versionDiffText(row) }}</span>
              </div>
            </div>
            <ElEmpty v-else description="暂无已保存版本" />
          </div>
        </section>
      </div>
    </ElDrawer>

    <!-- 统一设置抽屉 -->
    <InsightSettingsPanel v-model:visible="store.settingsPanelVisible" @saved="onSettingsSaved" />

    <!-- 外部变量只读弹窗 -->
    <ExogVariablesDialog />
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, ref, watch } from 'vue'
  import { ElDropdown, ElDropdownItem, ElDropdownMenu, ElDrawer, ElEmpty } from 'element-plus'
  import type { ForecastVersionPayload } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { COUNTRY_KEYS, COUNTRY_SUMMARY_LABELS, sectionTabs } from './composables/useInsightState'
  import { useInsightFormatters } from './composables/useInsightFormatters'
  import { useInsightComputed } from './composables/useInsightComputed'
  import { useInsightActions } from './composables/useInsightActions'
  import { useInsightLifecycle } from './composables/useInsightLifecycle'
  import { clearUserState } from '@/api/market/market-insight-state'
  import { ElMessage } from 'element-plus'
  import ConclusionTab from './components/ConclusionTab.vue'
  import TrendTab from './components/TrendTab.vue'
  import StructureTab from './components/StructureTab.vue'
  import ModelDiagnosticTab from './components/ModelDiagnosticTab.vue'
  import InsightSettingsPanel from './components/InsightSettingsPanel.vue'
  import ExogVariablesDialog from './components/ExogVariablesDialog.vue'

  defineOptions({ name: 'MarketInsight' })

  const store = useMarketInsightStore()
  const formatters = useInsightFormatters()
  const { formatTon, formatPercent, buildMonthRangeFromList } = formatters

  // ── Computed ──────────────────────────────────────────────────
  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => Math.max(1, store.forecastHorizon || 1)
  })
  const {
    forecastDelta,
    absoluteForecastChangeRatio,
    bottomUpSuccessCount,
    bottomUpTotalCountries,
    bottomUpWeightedMape,
    countryForecastRanking
  } = computedResults

  // ── Actions（图表改为各 Tab 自持实例，refreshCharts 仅触发 resize）──
  const actionsModule = useInsightActions({
    refreshCharts: async () => {
      await nextTick()
      window.dispatchEvent(new Event('resize'))
    }
  })

  useInsightLifecycle({ actionsModule, computedResults, formatters })

  // ── 页头状态 ──────────────────────────────────────────────────
  const statusText = computed(() => {
    if (store.trainingActive) return '训练中'
    return store.summary ? '模型就绪' : '未训练'
  })
  const statusPillClass = computed(() => {
    if (store.trainingActive) return 'is-warn'
    return store.summary ? '' : 'is-idle'
  })
  const latestActualMonth = computed(
    () =>
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      store.insightControls?.latest_actual_month ||
      ''
  )
  const draftCreatedAt = computed(() => store.forecastVersion?.created_at || '—')

  // ── 结论条 ────────────────────────────────────────────────────
  const effectiveTotalForecast = computed(() => {
    const reconciled = store.reconciliationResults?.[store.reconciliationAlgorithm]
    if (reconciled?.status === 'success') return Number(reconciled.reconciled_total)
    return Number(store.summary?.total_forecast || 0)
  })
  const intervalRangeText = computed(() => {
    const interval = store.forecastInterval
    if (!interval) return '—'
    return `${formatTon(interval.lower_bound)} ~ ${formatTon(interval.upper_bound)}`
  })
  const verdictStructureText = computed(() => {
    const ranking = countryForecastRanking.value
    if (ranking.length < 2) return '分国结构数据待返回。'
    const top = ranking[0]
    const second = ranking[1]
    return `${top.label}与${second.label}合计贡献 ${formatPercent(top.share + second.share)}，占比最高为${top.label}。`
  })

  // ── 训练分国进度 ──────────────────────────────────────────────
  const trainingPercent = computed(() => {
    const progress = store.countryProgress
    if (!progress || !progress.total) return 0
    return Math.min(100, Math.round((progress.finished / progress.total) * 100))
  })
  const trainingProgressText = computed(() => {
    const progress = store.countryProgress
    if (!progress) return store.loadingText || '正在训练模型…'
    return `正在训练 ${progress.finished}/${progress.total} 国`
  })
  // 已观测到的「完成」国别：以进度回传的 current 变化为准，避免用序号猜测顺序
  const observedDoneCountries = ref<string[]>([])

  watch(
    () => store.countryProgress?.current,
    (current, previous) => {
      if (previous && previous !== current && !observedDoneCountries.value.includes(previous)) {
        observedDoneCountries.value.push(previous)
      }
      if (!current) observedDoneCountries.value = []
    }
  )
  watch(
    () => store.trainingActive,
    (active) => {
      if (active) observedDoneCountries.value = []
    }
  )

  const trainingCountryStates = computed(() =>
    COUNTRY_KEYS.map((key) => {
      const progress = store.countryProgress
      let state: 'done' | 'run' | 'pending' = 'pending'
      if (progress) {
        if (key === progress.current) state = 'run'
        else if (observedDoneCountries.value.includes(key)) state = 'done'
      }
      return { key, label: COUNTRY_SUMMARY_LABELS[key] || key, state }
    })
  )

  // ── Tab 面板可读名称 ──────────────────────────────────────────
  const activeTabLabel = computed(
    () => sectionTabs.find((item) => item.value === store.activeSection)?.label || '行情洞察'
  )

  // ── 空状态步骤完成度 ──────────────────────────────────────────
  const dataSourceReady = computed(() => store.availableColumns.length > 0)
  const modelConfigReady = computed(() => Object.keys(store.countryModels || {}).length > 0)
  const dataSourceEvidence = computed(() =>
    dataSourceReady.value
      ? `已识别 ${store.availableColumns.length} 个指标列`
      : '尚未识别任何指标列，请在设置中上传数据源'
  )
  const modelConfigEvidence = computed(() =>
    modelConfigReady.value
      ? `已单独指定 ${Object.keys(store.countryModels || {}).length} 个国家的模型`
      : '沿用系统推荐的默认模型'
  )

  // ── 版本差异与回滚 ────────────────────────────────────────────
  const draftPointForecast = computed(
    () => store.forecastVersion?.forecast_snapshot?.point_forecast
  )
  const draftMetaText = computed(() => {
    const version = store.forecastVersion
    if (!version) return '尚未生成草稿'
    return `${version.target_month || store.summary?.target_month || '—'} · ${version.model_summary?.model_name || '—'} · ${version.created_at || '—'}`
  })
  const versionDiffValue = (row: ForecastVersionPayload): number | null => {
    const point = row.forecast_snapshot?.point_forecast
    const draft = draftPointForecast.value
    if (!point || !draft) return null
    return ((point - draft) / draft) * 100
  }
  const versionDiffText = (row: ForecastVersionPayload): string => {
    const pct = versionDiffValue(row)
    if (pct === null) return formatTon(row.forecast_snapshot?.point_forecast)
    return `${pct >= 0 ? '+' : '−'}${Math.abs(pct).toFixed(1)}%`
  }
  const versionDiffClass = (row: ForecastVersionPayload): string => {
    const pct = versionDiffValue(row)
    if (pct === null) return ''
    return pct >= 0 ? 'is-up' : 'is-down'
  }
  const restoreVersion = (versionId: string) => actionsModule.restoreForecastVersion(versionId)

  // ── 更多菜单 ──────────────────────────────────────────────────
  const onMoreCommand = (command: string | number | object) => {
    const action = String(command)
    if (action === 'exog') {
      store.exogDialogVisible = true
      return
    }
    if (action === 'clear') clearCache()
  }

  const clearCache = async () => {
    try {
      await clearUserState()
      ElMessage.success('缓存已清除，下次进入将重新训练')
      window.location.reload()
    } catch {
      ElMessage.error('清除缓存失败')
    }
  }

  const onSettingsSaved = () => actionsModule.onSettingsSaved()
  const runTraining = () => actionsModule.runTraining()
</script>

<style lang="scss">
  @use './styles/insight-theme' as *;

  .market-insight-page {
    @include insight-variables;
    @include insight-tabs;
    @include insight-redesign;
  }
</style>
