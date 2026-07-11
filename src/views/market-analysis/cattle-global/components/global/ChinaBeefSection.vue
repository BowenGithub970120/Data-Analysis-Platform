<!--
  ChinaBeefSection — 中国专属 4 段公式表

  上方：4 段切换 Tab(理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算)
  下方：1 个大表(对应 C:\Users\Scarcity\Desktop\projects\BalanceTable.vue 风格)

  数据源: data.chinaTable.{theoreticalCycle/excessCulling/endingInventory/supplyDemand}
  数据特点:
    - 每行带 isCalculated 标记(公式计算 / 输入参数)
    - 每行带 formula 文案(用户点击行可看公式)
-->
<template>
  <ChainSection
    chain="china"
    title="中国牛肉供需平衡表"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div class="cgv2-china-beef">
      <!-- 4 段切换 Tab -->
      <div class="cgv2-china-beef__tabs">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          class="cgv2-china-beef__tab"
          :class="{ 'cgv2-china-beef__tab--active': activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          {{ tab.label }}
          <span class="cgv2-china-beef__count">{{ tab.rowCount }} 行</span>
        </button>
      </div>

      <!-- 公式表 -->
      <div class="cgv2-china-beef__table-scroll">
        <table class="cgv2-china-beef__table">
          <thead>
            <tr>
              <th>指标</th>
              <th v-for="year in years" :key="year">{{ year }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, idx) in activeRows" :key="`${row.label}-${idx}`">
              <td class="cgv2-china-beef__label">
                <span
                  class="indicator-dot"
                  :class="row.isCalculated ? 'calculated' : 'input'"
                ></span>
                <span>{{ row.label }}</span>
                <p v-if="row.isCalculated" class="formula-cell">{{ row.formula }}</p>
              </td>
              <td v-for="year in years" :key="year" :class="{ 'percent-cell': row.isPercent }">
                {{ formatValue(row.data[year], row.isPercent) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * ChinaBeefSection — 中国 4 段公式表
   *
   * 设计要点：
   *   - 4 段切换：理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算
   *   - 每行带 isCalculated 标记（公式/输入），点击 formula 可查看
   *   - 数据由后端 china_beef_calculator.py 实时计算
   *   - 复刻 projects/BalanceTable.vue 的视觉风格但集成到本项目
   */
  defineOptions({ name: 'ChinaBeefSection' })

  import { ref, computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import type { ChinaTableRow } from '@/types/cattle-global'

  const props = defineProps<{ data: any; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  type TabKey = 'theoreticalCycle' | 'excessCulling' | 'endingInventory' | 'supplyDemand'

  const tabs: { key: TabKey; label: string; rowCount: number }[] = [
    { key: 'theoreticalCycle', label: '理论产能循环', rowCount: 0 },
    { key: 'excessCulling', label: '多余淘汰测算', rowCount: 0 },
    { key: 'endingInventory', label: '期末存栏', rowCount: 0 },
    { key: 'supplyDemand', label: '牛肉供需测算', rowCount: 0 }
  ]

  const activeTab = ref<TabKey>('supplyDemand')

  const chinaTable = computed(() => props.data?.chinaTable)
  const years = computed<string[]>(() => chinaTable.value?.years ?? [])

  const activeRows = computed<ChinaTableRow[]>(() => {
    return (chinaTable.value?.[activeTab.value] ?? []) as ChinaTableRow[]
  })

  // 给 tabs 加 rowCount
  const tabsWithCount = computed(() =>
    tabs.map((t) => ({
      ...t,
      rowCount: (chinaTable.value?.[t.key] ?? []).length
    }))
  )

  function formatValue(value: number | undefined, isPercent: boolean): string {
    if (value == null) return '—'
    if (isPercent) return `${(value * 100).toFixed(2)}%`
    const isNeg = value < 0
    const abs = Math.abs(value)
    const fixed = abs.toFixed(2)
    const cleaned = fixed.includes('.') ? fixed.replace(/\.?0+$/, '') : fixed
    const [intPart, decPart] = cleaned.split('.')
    const withSep = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
    const result = decPart ? `${withSep}.${decPart}` : withSep
    return isNeg ? `-${result}` : result
  }
</script>

<style scoped lang="scss">
  .cgv2-china-beef {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .cgv2-china-beef__tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding-bottom: 4px;
    border-bottom: 1px solid var(--default-border);
  }

  .cgv2-china-beef__tab {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary);
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.15s;

    &:hover {
      color: var(--art-primary, #5b8def);
    }

    &--active {
      font-weight: 600;
      color: var(--art-primary, #5b8def);
      border-bottom-color: var(--art-primary, #5b8def);
    }
  }

  .cgv2-china-beef__count {
    font-size: 11px;
    color: var(--text-muted);
  }

  .cgv2-china-beef__table-scroll {
    overflow-x: auto;
  }

  .cgv2-china-beef__table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;
  }

  .cgv2-china-beef__table th,
  .cgv2-china-beef__table td {
    padding: 6px 10px;
    border-bottom: 1px solid var(--default-border);
  }

  .cgv2-china-beef__table th {
    font-weight: 600;
    color: var(--regular-text);
    text-align: right;
    white-space: nowrap;
    background: var(--bg-secondary, #f5f7fa);
  }

  .cgv2-china-beef__table th:first-child {
    min-width: 280px;
    text-align: left;
  }

  .cgv2-china-beef__table td {
    font-variant-numeric: tabular-nums;
    text-align: right;
    white-space: nowrap;
  }

  .cgv2-china-beef__label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    text-align: left !important;
  }

  .indicator-dot {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: 4px;
    vertical-align: middle;
    border-radius: 50%;

    &.calculated {
      background: var(--art-primary, #5b8def);
    }

    &.input {
      background: var(--text-muted, #999);
    }
  }

  .formula-cell {
    margin: 2px 0 0 14px;
    font-family: ui-monospace, SFMono-Regular, monospace;
    font-size: 10px;
    color: var(--text-muted);
  }

  .percent-cell {
    color: var(--art-warning, #f59e0b);
  }
</style>
