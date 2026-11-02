<template>
  <!-- ── 策略概览卡片：整合状态栏 + 洞察卡片 + 版本历史 ── -->
  <div v-if="strategy || draft?.id" class="sr-overview-card">
    <!-- 左侧状态色边条 -->
    <div
      class="sr-overview-card__edge"
      :style="{ '--edge-color': statusMeta?.color || 'var(--art-gray-600)' }"
    ></div>

    <div class="sr-overview-card__body">
      <!-- 上半区：名称 + 徽章 + 操作 -->
      <div class="sr-overview-card__top">
        <div class="sr-overview-card__identity">
          <h1 class="sr-overview-card__name">
            {{ strategy?.name || draft?.name || '未命名策略' }}
          </h1>
          <div class="sr-overview-card__badges">
            <span
              v-if="statusMeta"
              class="sr-overview-card__status"
              :class="`is-${statusMeta.type}`"
            >
              <i :class="statusMeta.icon"></i>
              {{ statusMeta.label }}
            </span>
            <span v-if="regimeTag" class="sr-overview-card__status" :class="`is-${regimeTag.type}`">
              <i :class="regimeTag.icon"></i>
              市场: {{ regimeTag.label }}
            </span>
            <span class="sr-overview-card__source">
              <i class="ri-folder-3-line"></i>
              {{ strategy?.sourceLabel || draft?.sourceLabel || '我的策略' }}
            </span>
          </div>
        </div>

        <div class="sr-overview-card__actions">
          <el-button size="default" class="sr-overview-card__ai-btn" @click="$emit('open-copilot')">
            <i class="ri-robot-2-line"></i>
            AI 助手
          </el-button>
          <el-button
            type="primary"
            size="default"
            :disabled="!draft?.id"
            @click="$emit('go-to-backtest')"
          >
            <i class="ri-flask-line"></i>
            去回测
          </el-button>
          <el-button
            v-if="canPromote && canPromoteStrategy"
            size="default"
            type="success"
            :disabled="!draft?.id"
            @click="$emit('promote')"
          >
            <i class="ri-arrow-right-circle-line"></i>
            {{ promoteLabel }}
          </el-button>
          <el-button size="default" @click="$emit('open-library')">
            <i class="ri-layout-right-line"></i>
            策略库
          </el-button>
          <el-dropdown trigger="click" @command="handleCommand">
            <el-button size="default" class="sr-overview-card__more-btn">
              <i class="ri-more-2-line"></i>
              <span v-if="versionCount > 0" class="sr-overview-card__version-dot">{{
                versionCount
              }}</span>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-if="canSaveVersion"
                  command="save-version"
                  :disabled="!draft?.id"
                >
                  <i class="ri-git-branch-line"></i>
                  另存新版本
                </el-dropdown-item>
                <el-dropdown-item command="preview-code">
                  <i class="ri-code-view"></i>
                  查看代码
                </el-dropdown-item>
                <el-dropdown-item
                  v-if="!draft?.isArchived"
                  command="archive"
                  :disabled="!draft?.id"
                >
                  <i class="ri-archive-line"></i>
                  归档策略
                </el-dropdown-item>
                <el-dropdown-item v-else command="unarchive" :disabled="!draft?.id">
                  <i class="ri-inbox-archive-line"></i>
                  取消归档
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <!-- 下半区：指标 + 回测参数 + 版本历史 单行排列 -->
      <div class="sr-overview-card__info-row">
        <!-- 指标卡片组 -->
        <div class="sr-overview-card__metrics">
          <div class="sr-metric-card" :class="evalClass">
            <div class="sr-metric-card__icon"><i class="ri-medal-2-line"></i></div>
            <div class="sr-metric-card__body">
              <div class="sr-metric-card__label">评分</div>
              <div class="sr-metric-card__value">{{ scoreText }}</div>
            </div>
          </div>

          <div v-if="strategy?.latestBacktestId" class="sr-metric-card">
            <div class="sr-metric-card__icon"><i class="ri-flashlight-line"></i></div>
            <div class="sr-metric-card__body">
              <div class="sr-metric-card__label">回测</div>
              <div class="sr-metric-card__value sr-metric-card__value--mono">{{
                strategy.latestBacktestId
              }}</div>
            </div>
          </div>

          <div v-if="factorCount > 0" class="sr-metric-card">
            <div class="sr-metric-card__icon"><i class="ri-links-line"></i></div>
            <div class="sr-metric-card__body">
              <div class="sr-metric-card__label">因子</div>
              <div class="sr-metric-card__value">{{ factorCount }} 个</div>
            </div>
          </div>

          <!-- P3-2：回测速览 -->
          <template v-if="btPreview">
            <div
              class="sr-metric-card"
              :class="btPreview.totalReturn.startsWith('-') ? 'is-down' : 'is-up'"
            >
              <div class="sr-metric-card__icon"><i class="ri-funds-line"></i></div>
              <div class="sr-metric-card__body">
                <div class="sr-metric-card__label">总收益</div>
                <div class="sr-metric-card__value">{{ btPreview.totalReturn }}</div>
              </div>
            </div>
            <div class="sr-metric-card">
              <div class="sr-metric-card__icon"><i class="ri-scales-3-line"></i></div>
              <div class="sr-metric-card__body">
                <div class="sr-metric-card__label">夏普</div>
                <div class="sr-metric-card__value">{{ btPreview.sharpe }}</div>
              </div>
            </div>
            <div class="sr-metric-card">
              <div class="sr-metric-card__icon"><i class="ri-arrow-down-line"></i></div>
              <div class="sr-metric-card__body">
                <div class="sr-metric-card__label">最大回撤</div>
                <div class="sr-metric-card__value">{{ btPreview.maxDrawdown }}</div>
              </div>
            </div>
            <div class="sr-metric-card">
              <div class="sr-metric-card__icon"><i class="ri-percent-line"></i></div>
              <div class="sr-metric-card__body">
                <div class="sr-metric-card__label">胜率</div>
                <div class="sr-metric-card__value">{{ btPreview.winRate }}</div>
              </div>
            </div>
          </template>
        </div>

        <!-- 回测参数条 -->
        <div class="sr-overview-card__params" @click="$emit('open-backtest-params')">
          <span class="sr-params-tag sr-params-tag--primary">
            <i class="ri-settings-3-line"></i>
            <span>回测参数</span>
          </span>
          <span class="sr-params-divider"></span>
          <span class="sr-params-value">{{ btParams.startDate }} ~ {{ btParams.endDate }}</span>
          <span class="sr-params-badge">{{ btParams.period }}</span>
          <span
            v-if="draft?.advancedConfig?.useMultiTimeframe"
            class="sr-params-badge sr-params-badge--secondary"
          >
            参考 {{ draft?.advancedConfig?.referencePeriod || '1d' }}
          </span>
          <i class="ri-arrow-right-s-line sr-params-arrow"></i>
        </div>

        <!-- 版本历史 -->
        <div v-if="versionHistory.length > 0" class="sr-versions sr-versions--inline">
          <div class="sr-versions__header">
            <div class="sr-versions__title">
              <i class="ri-git-commit-line"></i>
              <span>版本历史</span>
            </div>
            <button v-if="canSaveVersion" class="sr-versions__save" @click="$emit('save-version')">
              <i class="ri-add-line"></i>
              存新版本
            </button>
          </div>

          <div class="sr-versions__list">
            <div
              v-for="(ver, index) in versionHistory"
              :key="`${ver.version}-${ver.date}-${index}`"
              class="sr-version-row"
              :class="{
                'is-current': ver.version === currentVersion,
                'is-passed': ver.evaluation === 'pass',
                'is-failed': ver.evaluation === 'fail'
              }"
            >
              <div class="sr-version-row__edge"></div>
              <div class="sr-version-row__body">
                <div class="sr-version-row__main">
                  <span
                    class="sr-version-row__tag"
                    :class="{
                      'is-current': ver.version === currentVersion,
                      'is-pass': ver.evaluation === 'pass',
                      'is-fail': ver.evaluation === 'fail'
                    }"
                  >
                    {{ ver.version === currentVersion ? '当前' : ver.version }}
                  </span>
                  <span class="sr-version-row__date">
                    <i class="ri-time-line"></i>{{ ver.date }}
                  </span>
                  <span
                    v-if="ver.score !== undefined"
                    class="sr-version-row__score"
                    :class="{
                      'is-pass': ver.evaluation === 'pass',
                      'is-fail': ver.evaluation === 'fail'
                    }"
                  >
                    {{ ver.score }}分
                  </span>
                  <span v-if="ver.summary" class="sr-version-row__summary" :title="ver.summary">
                    {{ ver.summary }}
                  </span>
                </div>

                <div v-if="ver.version !== currentVersion" class="sr-version-row__ops">
                  <el-tooltip content="对比当前版本" placement="top">
                    <button class="sr-version-row__btn" @click.stop="$emit('compare', ver)">
                      <i class="ri-git-compare-line"></i>
                    </button>
                  </el-tooltip>
                  <el-tooltip content="回滚到此版本" placement="top">
                    <button
                      v-if="canManageVersion"
                      class="sr-version-row__btn"
                      @click.stop="$emit('rollback', ver)"
                    >
                      <i class="ri-history-line"></i>
                    </button>
                  </el-tooltip>
                  <el-tooltip content="删除" placement="top">
                    <button
                      v-if="canManageVersion"
                      class="sr-version-row__btn sr-version-row__btn--danger"
                      @click.stop="$emit('delete', ver)"
                    >
                      <i class="ri-delete-bin-line"></i>
                    </button>
                  </el-tooltip>
                </div>
                <div v-else class="sr-version-row__ops">
                  <span class="sr-version-row__editing">
                    <i class="ri-edit-circle-line"></i>编辑中
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- 空状态 -->
  <div v-else class="sr-overview-card sr-overview-card--empty">
    <div class="sr-overview-card__edge sr-overview-card__edge--muted"></div>
    <div class="sr-overview-card__body">
      <div class="sr-empty-state">
        <div class="sr-empty-state__icon"><i class="ri-file-list-3-line"></i></div>
        <div class="sr-empty-state__title">从左侧选择策略开始编辑</div>
        <div class="sr-empty-state__hint">或点击"新建策略"创建你的第一个量化策略</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { ResearchStrategy, StrategyVersionRecord } from '@/strategies'
  import {
    canPromoteFrom,
    normalizeStrategyStatus,
    PROMOTE_ACTION_LABEL
  } from '@/strategies/lifecycle'
  import { strategyStatusMeta } from '../utils/strategyTransformers'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { useButtonPermission } from '@/composables/useButtonPermission'

  const props = defineProps<{
    score: string
    strategy: ResearchStrategy | null
    draft: ResearchStrategy
    btParams: { startDate: string; endDate: string; period: string }
    versionCount: number
    versionHistory: StrategyVersionRecord[]
    currentVersion?: string
  }>()

  const sharedStore = useQuantSharedStore()

  // ─── 写操作权限门控（2026-11-02）────────────────────────────────────────
  // 与后端 strategy_router.py 的 @require_perm_async 一一对应：
  //   promote        → edit     （POST /promote：生命周期推进）
  //   另存/存新版本  → save     （POST /versions）
  //   回滚/删除版本  → version  （POST /rollback、DELETE /versions/{vid}）
  // 「对比当前版本」走的是 GET /versions/{vid}/code（读端点），不设门控。
  const { hasPermission } = useButtonPermission()
  const canPromoteStrategy = computed(() => hasPermission('quant-analysis:strategy:edit'))
  const canSaveVersion = computed(() => hasPermission('quant-analysis:strategy:save'))
  const canManageVersion = computed(() => hasPermission('quant-analysis:strategy:version'))

  /** 市场环境标签（P1-2：市场环境→策略联动） */
  const regimeTag = computed(() => {
    const r = sharedStore.currentRegime
    if (!r?.regime) return null
    const map: Record<
      string,
      { label: string; icon: string; type: 'success' | 'danger' | 'warning' | 'info' }
    > = {
      up: { label: '趋势上涨', icon: 'ri-arrow-up-line', type: 'danger' },
      down: { label: '趋势下跌', icon: 'ri-arrow-down-line', type: 'success' },
      range: { label: '震荡市', icon: 'ri-swap-line', type: 'warning' },
      volatile: { label: '高波动', icon: 'ri-pulse-line', type: 'info' }
    }
    return map[r.regime] || { label: r.regime, icon: 'ri-pulse-line', type: 'info' as const }
  })

  /** 回测速览（P3-2：跨页面工作区） */
  const btPreview = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const r = sharedStore.lastBacktestResult as any
    if (!r?.sharpeRatio && !r?.totalReturn) return null
    return {
      sharpe: typeof r.sharpeRatio === 'number' ? r.sharpeRatio.toFixed(2) : '—',
      totalReturn: typeof r.totalReturn === 'number' ? `${(r.totalReturn * 100).toFixed(1)}%` : '—',
      maxDrawdown: typeof r.maxDrawdown === 'number' ? `${(r.maxDrawdown * 100).toFixed(1)}%` : '—',
      winRate: typeof r.winRate === 'number' ? `${(r.winRate * 100).toFixed(0)}%` : '—'
    }
  })

  const emit = defineEmits<{
    'go-to-backtest': []
    'open-library': []
    'open-backtest-params': []
    'open-copilot': []
    'save-version': []
    command: [cmd: string]
    rollback: [ver: StrategyVersionRecord]
    delete: [ver: StrategyVersionRecord]
    compare: [ver: StrategyVersionRecord]
    promote: []
  }>()

  const handleCommand = (cmd: string) => emit('command', cmd)

  const statusMeta = computed(() =>
    props.draft?.status ? strategyStatusMeta(props.draft.status) : null
  )

  const evalClass = computed(() => {
    if (props.strategy?.latestEvaluation === 'pass') return 'is-up'
    if (props.strategy?.latestEvaluation === 'fail') return 'is-down'
    return ''
  })

  const scoreText = computed(() => {
    if (!props.strategy?.latestBacktestScore && props.strategy?.latestBacktestScore !== 0)
      return '待评估'
    const grade = props.strategy?.scoreGrade ? `${props.strategy.scoreGrade} · ` : ''
    return `${grade}${props.strategy.latestBacktestScore} 分`
  })

  const factorCount = computed(() => props.strategy?.factorResearchLinks?.length || 0)

  /** 策略是否可推进状态（由状态机表驱动，见 strategies/lifecycle.ts） */
  const canPromote = computed(() => canPromoteFrom(props.draft?.status))

  /** 推进按钮文案（由状态机表驱动） */
  const promoteLabel = computed(() => {
    const s = normalizeStrategyStatus(props.draft?.status)
    return PROMOTE_ACTION_LABEL[s]
  })
</script>
