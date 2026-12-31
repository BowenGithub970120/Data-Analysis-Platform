<!-- 目标利润反算结果 - 目标/达成对比 + 建议方案 + 收益明细 + 验证表 -->
<template>
  <div v-if="result" class="result-section">
    <div v-if="result.success" class="result-stack">
      <!-- 概览：目标 vs 达成 + 建议方案 -->
      <section class="r-card">
        <div class="result-header">
          <span class="badge badge--success">
            <i class="ri-checkbox-circle-line"></i>
            反算成功
          </span>
          <h3 class="result-title">{{
            isMultiVariable ? '多变量优化 · 坐标下降' : '单变量数值求解'
          }}</h3>
          <ElTag :type="resolveTagType(result.status)" size="small">{{
            getStatusText(result.status)
          }}</ElTag>
          <span class="spacer"></span>
          <span class="header-meta">
            迭代 {{ result.solverInfo?.iterations ?? 0 }} 次 · 耗时
            {{ (result.solverInfo?.elapsedTime ?? 0).toFixed(2) }} ms
          </span>
        </div>

        <div class="target-row">
          <div class="target-card">
            <div class="target-label">{{ targetMeta.label }}</div>
            <div class="target-value">
              {{ formatNumber(targetMeta.target) }}
              <small>{{ targetMeta.unit }}</small>
            </div>
          </div>
          <div class="target-card target-card--hit">
            <div class="target-label">优化后达成</div>
            <div class="target-value">
              {{ formatNumber(targetMeta.value) }}
              <small>{{ targetMeta.unit }}</small>
            </div>
            <ElProgress
              class="target-bar"
              :percentage="achievementPercent"
              :show-text="false"
              :stroke-width="6"
            />
          </div>
        </div>

        <div class="scheme">
          <template v-if="isMultiVariable">
            <div v-if="result.calculatedClientServiceFeeRate !== undefined" class="scheme-card">
              <div class="scheme-label"><i class="ri-percent-line"></i>客户服务费率</div>
              <div class="scheme-value">
                {{ formatNumber(result.calculatedClientServiceFeeRate) }}
                <small>% 年化</small>
              </div>
            </div>
            <div
              v-if="result.calculatedClientWarehouseUnitPrice !== undefined"
              class="scheme-card scheme-card--p2"
            >
              <div class="scheme-label"><i class="ri-building-2-line"></i>客户仓储单价</div>
              <div class="scheme-value">
                {{ formatNumber(result.calculatedClientWarehouseUnitPrice) }}
                <small>元/吨/天</small>
              </div>
            </div>
            <div
              v-if="result.calculatedClientInOutFee !== undefined"
              class="scheme-card scheme-card--p3"
            >
              <div class="scheme-label"><i class="ri-truck-line"></i>客户出入库费</div>
              <div class="scheme-value">
                {{ formatNumber(result.calculatedClientInOutFee) }}
                <small>元/吨</small>
              </div>
            </div>
            <div
              v-if="result.calculatedClientOtherFees !== undefined"
              class="scheme-card scheme-card--p4"
            >
              <div class="scheme-label"><i class="ri-file-list-3-line"></i>客户其他费用</div>
              <div class="scheme-value">
                {{ formatNumber(result.calculatedClientOtherFees) }}
                <small>元</small>
              </div>
            </div>
          </template>
          <div v-else class="scheme-card">
            <div class="scheme-label"
              ><i class="ri-price-tag-3-line"></i>{{ singleVariableLabel }}</div
            >
            <div class="scheme-value">
              {{ formatNumber(singleVariableValue) }}
              <small>{{ singleVariableUnit }}</small>
            </div>
          </div>
        </div>
      </section>

      <!-- 收益明细：单行指标带 -->
      <section v-if="isAgentMode && result.verification" class="r-card">
        <div class="result-header">
          <h3 class="result-title">收益明细</h3>
          <span class="spacer"></span>
          <span class="header-meta">单位：元</span>
        </div>
        <div class="revenue-grid">
          <div class="revenue-cell">
            <div class="revenue-label">服务费收益</div>
            <div class="revenue-value">
              {{ formatNumber(result.verification?.clientServiceFeeRevenue) }}
            </div>
          </div>
          <div class="revenue-cell">
            <div class="revenue-label">仓储费收益</div>
            <div class="revenue-value">
              {{ formatNumber(result.verification?.warehouseFeesRevenue) }}
            </div>
          </div>
          <div class="revenue-cell">
            <div class="revenue-label">其他费收益</div>
            <div class="revenue-value">{{
              formatNumber(result.verification?.otherFeesRevenue)
            }}</div>
          </div>
          <div class="revenue-cell">
            <div class="revenue-label">汇率优惠</div>
            <div class="revenue-value">
              {{ formatNumber(result.verification?.exchangeRateBenefit) }}
            </div>
          </div>
          <div class="revenue-cell is-total">
            <div class="revenue-label">总收益</div>
            <div class="revenue-value">{{ formatNumber(result.verification?.totalRevenue) }}</div>
          </div>
        </div>
      </section>

      <!-- 验证结果：目标 / 达成 / 差异 / 状态 -->
      <section class="r-card">
        <div class="result-header">
          <h3 class="result-title">验证结果</h3>
          <span class="spacer"></span>
        </div>
        <table class="verify-table">
          <thead>
            <tr>
              <th>指标</th>
              <th>目标值</th>
              <th>达成值</th>
              <th>差异</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in verifyRows" :key="row.key">
              <td>{{ row.label }}</td>
              <td>{{ formatTarget(row) }}</td>
              <td>{{ formatAchieved(row) }}</td>
              <td :class="rowClass(row)">{{ formatDelta(row) }}</td>
              <td :class="rowClass(row)">{{ rowStatusText(row) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="result.phaseTimings" class="verify-meta">
          阶段耗时：建模 {{ result.phaseTimings.setup?.toFixed(1) || '0.0' }} ms · 搜索
          {{
            (result.phaseTimings.search ?? result.phaseTimings.mainOptimization)?.toFixed(1) ||
            '0.0'
          }}
          ms · 验证 {{ result.phaseTimings.verification?.toFixed(1) || '0.0' }} ms · 约束
          {{ result.phaseTimings.constraints?.toFixed(1) || '0.0' }} ms
          <template v-if="result.phaseTimings.multipleOptima !== undefined">
            · 多解 {{ result.phaseTimings.multipleOptima.toFixed(1) }} ms
          </template>
        </p>
      </section>

      <!-- 约束检查 -->
      <section v-if="result.constraintChecks && result.constraintChecks.length > 0" class="r-card">
        <h3 class="card-title"><i class="ri-shield-check-line"></i>约束检查</h3>
        <div v-for="(check, index) in result.constraintChecks" :key="index" class="check-item">
          <i :class="getCheckIcon(check.status)"></i>
          <span>{{ check.message }}</span>
        </div>
      </section>

      <!-- 备选方案 -->
      <section v-if="result.multipleOptima && result.multipleOptima.length > 1" class="r-card">
        <h3 class="card-title">
          <i class="ri-list-check-2"></i>备选方案（共 {{ result.multipleOptima.length }} 个）
        </h3>
        <div
          v-for="(opt, idx) in result.multipleOptima"
          :key="idx"
          class="optima-item"
          :class="{ 'is-recommended': idx === 0 }"
        >
          <div class="optima-head">
            <i :class="idx === 0 ? 'ri-star-fill' : 'ri-bookmark-line'"></i>
            <span>{{ idx === 0 ? '推荐' : '方案' + (idx + 1) }}</span>
          </div>
          <div class="optima-line">
            <span v-if="opt.values.clientServiceFeeRate !== undefined"
              >服务费率 {{ formatNumber(opt.values.clientServiceFeeRate) }}%</span
            >
            <span v-if="opt.values.clientWarehouseUnitPrice !== undefined"
              >仓储单价 {{ formatNumber(opt.values.clientWarehouseUnitPrice) }} 元/吨/天</span
            >
            <span v-if="opt.values.clientInOutFee !== undefined"
              >出入库费 {{ formatNumber(opt.values.clientInOutFee) }} 元/吨</span
            >
            <span v-if="opt.values.clientOtherFees !== undefined"
              >其他费用 {{ formatNumber(opt.values.clientOtherFees) }} 元</span
            >
          </div>
          <div class="optima-line">
            <span>净利率 {{ formatNumber(opt.verification?.profitRate) }}%</span>
            <span>净利润 {{ formatNumber(opt.verification?.netProfit) }} 元</span>
            <span class="optima-priority">优先度 {{ (opt.dominance * 100).toFixed(1) }}%</span>
          </div>
        </div>
      </section>

      <div class="result-actions">
        <ElButton type="primary" size="large" @click="$emit('apply')">
          <i class="ri-check-line"></i>准备应用
        </ElButton>
        <ElButton size="large" @click="$emit('reset')">
          <i class="ri-refresh-line"></i>重新计算
        </ElButton>
      </div>
    </div>

    <div v-else class="result-error">
      <div class="result-header">
        <span class="badge badge--error"><i class="ri-error-warning-line"></i>反算失败</span>
        <h3 class="result-title">{{ getStatusText(result.status) }}</h3>
      </div>
      <div class="error-message">
        <i class="ri-information-line"></i>
        <span>{{ result.message }}</span>
      </div>
      <div class="error-actions">
        <ElButton type="primary" @click="$emit('reset')">
          <i class="ri-refresh-line"></i>重新尝试
        </ElButton>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  interface ReverseResult {
    success?: boolean
    status?: string
    message?: string
    calculatedClientServiceFeeRate?: number
    calculatedClientWarehouseUnitPrice?: number
    calculatedClientInOutFee?: number
    calculatedClientOtherFees?: number
    verification?: Record<string, number>
    solverInfo?: { iterations?: number; elapsedTime?: number }
    phaseTimings?: Record<string, number>
    multipleOptima?: Array<{
      values: Record<string, number>
      verification?: Record<string, number>
      dominance: number
    }>
    constraintChecks?: Array<{ status: string; message: string }>
  }

  interface Targets {
    netProfit: number
    profitRate: number
    fundProfitRate: number
  }

  interface VerifyRow {
    key: string
    label: string
    mode: string
    percent: boolean
    target: number | null
    value: number | undefined
  }

  const props = defineProps<{
    result: ReverseResult | null
    isMultiVariable: boolean
    isAgentMode: boolean
    reverseMode: string
    targets: Targets
    formatNumber: (v: number | undefined) => string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getStatusType: (status: any) => string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getStatusText: (status: any) => string
    getCheckIcon: (status: string) => string
    singleVariableLabel: string
    singleVariableValue: number
    singleVariableUnit: string
    getValueClass: (value: number, target: number, isTarget: boolean) => string
  }>()

  defineEmits<{
    (e: 'apply'): void
    (e: 'reset'): void
  }>()

  type ElTagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

  /** 把 getStatusType 返回的字符串收敛为 ElTag 允许的枚举，避免 any 逃逸（ADR-003） */
  function resolveTagType(status: unknown): ElTagType {
    switch (props.getStatusType(status)) {
      case 'primary':
        return 'primary'
      case 'success':
        return 'success'
      case 'warning':
        return 'warning'
      case 'danger':
        return 'danger'
      default:
        return 'info'
    }
  }

  /** 当前反算模式对应的目标值与达成值（并排卡使用） */
  const targetMeta = computed(() => {
    const verification = props.result?.verification
    switch (props.reverseMode) {
      case 'profitRate':
        return {
          label: '目标净利率',
          unit: '%',
          target: props.targets.profitRate,
          value: verification?.profitRate ?? 0
        }
      case 'fundProfitRate':
        return {
          label: '目标资金利润率',
          unit: '%',
          target: props.targets.fundProfitRate,
          value: verification?.fundProfitRate ?? 0
        }
      default:
        return {
          label: '目标净利润',
          unit: '元',
          target: props.targets.netProfit,
          value: verification?.netProfit ?? 0
        }
    }
  })

  /** 达成进度：仅用于展示，不参与命中判定 */
  const achievementPercent = computed(() => {
    const { target, value } = targetMeta.value
    if (!target || target <= 0) return 0
    return Math.max(0, Math.min(100, Math.round((value / target) * 100)))
  })

  const verifyRows = computed<VerifyRow[]>(() => {
    const verification = props.result?.verification
    return [
      {
        key: 'netProfit',
        label: '净利润（元）',
        mode: 'netProfit',
        percent: false,
        target: props.targets.netProfit,
        value: verification?.netProfit
      },
      {
        key: 'profitRate',
        label: '净利率',
        mode: 'profitRate',
        percent: true,
        target: props.targets.profitRate,
        value: verification?.profitRate
      },
      {
        key: 'fundProfitRate',
        label: '资金利润率（年化）',
        mode: 'fundProfitRate',
        percent: true,
        target: props.targets.fundProfitRate,
        value: verification?.fundProfitRate
      },
      {
        key: 'profitPerTon',
        label: '单吨利润（元/吨）',
        mode: 'profitPerTon',
        percent: false,
        target: null,
        value: verification?.profitPerTon
      }
    ]
  })

  /** 只有当前反算模式的指标才有目标值，其余仅作参考 */
  function rowTarget(row: VerifyRow) {
    return row.target !== null && row.mode === props.reverseMode ? row.target : null
  }

  /** 命中判定沿用外部传入的 getValueClass，不在此处新写规则 */
  function rowValueClass(row: VerifyRow) {
    const target = rowTarget(row)
    if (target === null) return ''
    return props.getValueClass(row.value ?? 0, target, true)
  }

  function rowClass(row: VerifyRow) {
    return rowValueClass(row) || 'is-reference'
  }

  function rowStatusText(row: VerifyRow) {
    if (rowTarget(row) === null) return '参考'
    return rowValueClass(row) === 'value-match' ? '命中' : '未命中'
  }

  function formatWithUnit(value: number, percent: boolean) {
    return props.formatNumber(value) + (percent ? '%' : '')
  }

  function formatTarget(row: VerifyRow) {
    const target = rowTarget(row)
    return target === null ? '—' : formatWithUnit(target, row.percent)
  }

  function formatAchieved(row: VerifyRow) {
    return row.value === undefined ? '—' : formatWithUnit(row.value, row.percent)
  }

  function formatDelta(row: VerifyRow) {
    const target = rowTarget(row)
    if (target === null || row.value === undefined) return '—'
    const delta = row.value - target
    return (delta > 0 ? '+' : '') + props.formatNumber(delta)
  }
</script>

<style scoped lang="scss">
  .result-section {
    margin-top: 32px;
    animation: result-in 0.35s ease;
  }

  @keyframes result-in {
    from {
      opacity: 0;
      transform: translateY(12px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .result-stack {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .r-card {
    padding: 16px 18px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .result-header {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 14px;

    .result-title {
      margin: 0;
      font-size: 14.5px;
      font-weight: 600;
      color: var(--art-gray-900);
    }

    .spacer {
      flex: 1;
    }

    .header-meta {
      font-size: 11.5px;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-400);
    }
  }

  .badge {
    display: inline-flex;
    gap: 5px;
    align-items: center;
    height: 22px;
    padding: 0 9px;
    font-size: 11.5px;
    border-radius: 999px;

    &.badge--success {
      color: var(--state-success);
      background: color-mix(in oklch, var(--art-success) 16%, transparent);
    }

    &.badge--error {
      color: var(--state-error);
      background: color-mix(in oklch, var(--art-error) 14%, transparent);
    }
  }

  /* 目标 vs 达成 */
  .target-row {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 16px;
  }

  .target-card {
    padding: 14px 16px;
    background: var(--art-gray-100);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    .target-label {
      font-size: 12px;
      color: var(--art-gray-600);
    }

    .target-value {
      margin-top: 6px;
      font-size: 22px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-900);
      letter-spacing: -0.4px;

      small {
        margin-left: 4px;
        font-size: 12px;
        font-weight: 400;
        color: var(--art-gray-400);
      }
    }
  }

  .target-card--hit {
    background: color-mix(in oklch, var(--art-success) 8%, var(--default-box-color));
    border-color: color-mix(in oklch, var(--art-success) 35%, transparent);

    .target-value {
      color: var(--state-success);
    }

    :deep(.el-progress-bar__inner) {
      background: var(--art-success);
    }
  }

  .target-bar {
    margin-top: 12px;
  }

  /* 建议方案变量卡 */
  .scheme {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  .scheme-card {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 13px 14px;
    overflow: hidden;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    &::before {
      position: absolute;
      top: 0;
      bottom: 0;
      left: 0;
      width: 3px;
      content: '';
      background: var(--art-primary);
    }

    &.scheme-card--p2::before {
      background: var(--art-success);
    }

    &.scheme-card--p3::before {
      background: var(--art-warning);
    }

    &.scheme-card--p4::before {
      background: var(--art-secondary);
    }

    .scheme-label {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 12px;
      color: var(--art-gray-600);
    }

    .scheme-value {
      font-size: 20px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-900);
      letter-spacing: -0.3px;

      small {
        margin-left: 4px;
        font-size: 11.5px;
        font-weight: 400;
        color: var(--art-gray-400);
      }
    }
  }

  /* 收益明细指标带 */
  .revenue-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 10px;
  }

  .revenue-cell {
    padding: 11px 12px;
    background: var(--art-gray-100);
    border: 1px solid var(--default-border);
    border-radius: 6px;

    .revenue-label {
      font-size: 11.5px;
      color: var(--art-gray-600);
    }

    .revenue-value {
      margin-top: 5px;
      font-size: 15px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-900);
    }

    &.is-total {
      background: color-mix(in oklch, var(--art-primary) 10%, transparent);
      border-color: color-mix(in oklch, var(--art-primary) 32%, transparent);

      .revenue-value {
        color: var(--el-color-primary-text);
      }
    }
  }

  /* 验证结果表 */
  .verify-table {
    width: 100%;
    font-size: 12.5px;
    border-collapse: collapse;

    th {
      padding: 8px 10px;
      font-size: 11.5px;
      font-weight: 500;
      color: var(--art-gray-600);
      text-align: left;
      background: var(--art-gray-100);
      border-bottom: 1px solid var(--default-border);
    }

    td {
      padding: 9px 10px;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-700);
      border-bottom: 1px solid var(--default-border);
    }

    tr:last-child td {
      border-bottom: 0;
    }
  }

  .value-match {
    font-weight: 600;
    color: var(--state-success);
  }

  .value-mismatch {
    font-weight: 600;
    color: var(--state-error);
  }

  .is-reference {
    color: var(--art-gray-400);
  }

  .verify-meta {
    margin: 10px 0 0;
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-400);
  }

  /* 约束检查 / 备选方案 */
  .card-title {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--art-gray-900);

    i {
      color: var(--art-gray-500);
    }
  }

  .check-item {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 4px 0;
    font-size: 12.5px;
    color: var(--art-gray-700);
  }

  .check-pass {
    color: var(--state-success);
  }

  .check-warning {
    color: var(--state-warning);
  }

  .check-fail {
    color: var(--state-error);
  }

  .optima-item {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px 14px;
    margin-bottom: 8px;
    background: var(--art-gray-100);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    &:last-child {
      margin-bottom: 0;
    }

    &.is-recommended {
      background: color-mix(in oklch, var(--art-primary) 8%, transparent);
      border-color: color-mix(in oklch, var(--art-primary) 32%, transparent);
    }

    .optima-head {
      display: flex;
      gap: 4px;
      align-items: center;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--art-gray-900);

      i {
        color: var(--art-warning);
      }
    }

    .optima-line {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 12.5px;
      color: var(--art-gray-600);
    }

    .optima-priority {
      font-weight: 600;
      color: var(--el-color-primary-text);
    }
  }

  .result-actions {
    display: flex;
    gap: 12px;
    justify-content: flex-end;
    padding: 14px 18px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  /* 失败态 */
  .result-error {
    padding: 16px 18px;
    background: var(--default-box-color);
    border: 1px solid color-mix(in oklch, var(--art-error) 35%, transparent);
    border-radius: 8px;

    .error-message {
      display: flex;
      gap: 8px;
      align-items: flex-start;
      padding: 4px 0 16px;
      font-size: 13px;
      color: var(--art-gray-700);

      i {
        margin-top: 2px;
        color: var(--state-warning);
      }
    }

    .error-actions {
      display: flex;
      gap: 12px;
      justify-content: flex-end;
    }
  }

  @media (width <= 1180px) {
    .revenue-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
</style>
