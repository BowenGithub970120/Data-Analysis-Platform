<template>
  <el-card v-loading="!!loading" class="pdo-amo-label" shadow="hover">
    <!-- 头部：标题 -->
    <div class="pdo-amo-label__header">
      <span class="pdo-amo-label__title">年代际背景（PDO / AMO）</span>
    </div>

    <template v-if="diagnosis">
      <!-- 指标区：grid 2列 -->
      <div class="pdo-amo-label__metrics">
        <div class="pdo-amo-label__metric-card">
          <span class="pdo-amo-label__metric-label">PDO 指数</span>
          <span class="pdo-amo-label__metric-value">{{ formatValue(diagnosis.pdoValue) }}</span>
          <el-tag :type="pdoTagType" size="small" effect="dark" class="pdo-amo-label__metric-tag">
            {{ diagnosis.pdoPhase === 'Positive' ? '正相位' : '负相位' }}
          </el-tag>
        </div>
        <div class="pdo-amo-label__metric-card">
          <span class="pdo-amo-label__metric-label">AMO 指数</span>
          <span class="pdo-amo-label__metric-value">{{ formatValue(diagnosis.amoValue) }}</span>
          <el-tag :type="amoTagType" size="small" effect="dark" class="pdo-amo-label__metric-tag">
            {{ diagnosis.amoPhase === 'Warm' ? '暖相位' : '冷相位' }}
          </el-tag>
        </div>
      </div>

      <!-- 综合信号一行 -->
      <div class="pdo-amo-label__signal">{{ diagnosis.combinedSignal }}</div>

      <!-- 指标解读：el-collapse 可折叠（默认展开） -->
      <el-collapse v-model="interpretationOpen" class="pdo-amo-label__collapse">
        <el-collapse-item title="📖 指标解读" name="interpretation">
          <div class="pdo-amo-label__knowledge">
            <!-- 当前组合解读（左边框高亮块） -->
            <div class="pdo-amo-label__interpretation">
              <strong>当前组合解读：</strong>{{ currentInterpretation }}
            </div>
            <!-- 科学原理 -->
            <div class="pdo-amo-label__science">
              <h4>科学原理</h4>
              <p
                ><strong>PDO（太平洋年代际振荡）：</strong
                >北太平洋（20°N以北）海表温度异常的年代际主导模态，周期约 20-30
                年。正相位（PDO+）：北太平洋中部偏冷、北美西海岸偏暖；负相位（PDO−）相反。PDO
                不直接产生 ENSO 事件，但通过调节热带-温带海洋耦合影响 ENSO 振幅和空间落区。</p
              >
              <p
                ><strong>AMO（大西洋多年代际振荡）：</strong>北大西洋海表温度异常的长期振荡，周期约
                60-80 年。暖相位（AMO+）增强大西洋经向翻转环流，影响全球季风系统和热带气旋活动。</p
              >
            </div>
            <!-- 放大器作用 -->
            <div class="pdo-amo-label__amplifier">
              <h4>放大器作用</h4>
              <p
                >PDO 正相位叠加厄尔尼诺时，ENSO
                遥相关被放大，美国南部干旱和南美降水异常更为显著。AMO
                暖相位通过跨洋盆遥相关增强印度洋-太平洋海温梯度，间接强化 ENSO 信号。二者共同构成
                ENSO 事件的年代际背景调制。</p
              >
            </div>
            <!-- 畜牧业影响 -->
            <div class="pdo-amo-label__impact">
              <h4>畜牧业影响</h4>
              <p
                >PDO 负相位叠加拉尼娜 → 北美大平原降水偏少 → 牧场干旱风险增加 →
                美国肉牛养殖成本上升。PDO 正相位 → 北美西部降水偏多 → 加州/俄勒冈牧场条件改善。AMO
                暖相位 → 萨赫勒和南美降水增加 → 巴西/阿根廷牧草产量利好。</p
              >
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </template>

    <span v-else-if="!loading" class="pdo-amo-label__empty">暂无年代际背景数据</span>
  </el-card>
</template>

<script setup lang="ts">
  defineOptions({ name: 'PdoAmoLabel' })

  import { computed, ref } from 'vue'
  import type { PdoAmoDiagnosis } from '@/utils/cattle-global/climate-aggregator'

  const props = defineProps<{
    diagnosis: PdoAmoDiagnosis | null
    loading?: boolean
  }>()

  // el-collapse 展开状态（默认展开）
  const interpretationOpen = ref(['interpretation'])

  const pdoTagType = computed(() => {
    if (!props.diagnosis) return 'info'
    return props.diagnosis.pdoPhase === 'Positive' ? 'danger' : 'primary'
  })
  const amoTagType = computed(() => {
    if (!props.diagnosis) return 'info'
    return props.diagnosis.amoPhase === 'Warm' ? 'warning' : 'info'
  })

  const currentInterpretation = computed(() => {
    const pdo = props.diagnosis?.pdoValue
    const amo = props.diagnosis?.amoValue
    if (pdo == null && amo == null) return '暂无年代际振荡数据'
    const pdoStr =
      pdo != null
        ? `PDO=${pdo >= 0 ? '+' : ''}${pdo.toFixed(2)}（${pdo >= 0 ? '正' : '负'}相位）`
        : 'PDO 数据缺失'
    const amoStr =
      amo != null
        ? `AMO=${amo >= 0 ? '+' : ''}${amo.toFixed(2)}（${amo >= 0 ? '暖' : '冷'}相位）`
        : 'AMO 数据缺失'
    const combo = props.diagnosis?.combinedSignal ?? ''
    return `${pdoStr}，${amoStr}。${combo ? '综合信号：' + combo : ''}`
  })

  function formatValue(v: number): string {
    if (v == null || isNaN(v)) return '—'
    return v >= 0 ? `+${v.toFixed(2)}` : v.toFixed(2)
  }
</script>

<style scoped>
  .pdo-amo-label {
    margin-bottom: 8px;
    border-radius: 8px;
    background: var(--card-bg, var(--el-bg-color));
    border: 1px solid var(--border-color, var(--el-border-color-lighter));
  }

  :deep(.el-card__body) {
    padding: 12px 16px;
  }

  /* ── 头部 ── */
  .pdo-amo-label__header {
    margin-bottom: 12px;
  }
  .pdo-amo-label__title {
    font-size: 1.05rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    color: var(--text-primary, var(--el-text-color-primary));
  }

  /* ── 指标区：grid 2列 ── */
  .pdo-amo-label__metrics {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }
  .pdo-amo-label__metric-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    padding: 8px 6px;
    border-radius: 8px;
    background: var(--card-bg-metric, var(--el-fill-color-lighter));
    border: 1px solid var(--border-color, var(--el-border-color-lighter));
  }
  .pdo-amo-label__metric-label {
    font-size: 0.68rem;
    font-weight: 600;
    color: var(--text-muted, var(--el-text-color-placeholder));
  }
  .pdo-amo-label__metric-value {
    font-size: 1.1rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
  }
  .pdo-amo-label__metric-tag {
    font-size: 0.65rem;
  }

  /* ── 综合信号 ── */
  .pdo-amo-label__signal {
    font-size: 0.78rem;
    color: var(--text-secondary, #cbd5e1);
    line-height: 1.4;
    padding-top: 8px;
    border-top: 1px solid var(--border-color, rgba(255, 255, 255, 0.06));
    margin-bottom: 8px;
  }

  .pdo-amo-label__empty {
    color: var(--text-muted, #9ca3af);
    font-size: 0.78rem;
  }

  /* ── el-collapse 去边框透明背景 ── */
  .pdo-amo-label__collapse {
    margin-top: 0;
    border: none;
  }
  .pdo-amo-label__collapse :deep(.el-collapse-item__header) {
    height: 36px;
    line-height: 36px;
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--text-primary, #f1f5f9);
    background: transparent;
    border: none;
    padding: 0 4px;
  }
  .pdo-amo-label__collapse :deep(.el-collapse-item__wrap) {
    background: transparent;
    border: none;
  }
  .pdo-amo-label__collapse :deep(.el-collapse-item__content) {
    padding: 0 4px 4px;
    color: var(--text-secondary, #cbd5e1);
    font-size: 0.78rem;
    line-height: 1.55;
  }

  /* ── 解读区内部 ── */
  .pdo-amo-label__knowledge {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .pdo-amo-label__knowledge h4 {
    margin: 0 0 4px;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--text-primary, var(--el-text-color-primary));
  }
  .pdo-amo-label__knowledge p {
    margin: 0 0 3px;
  }
  .pdo-amo-label__interpretation {
    padding: 8px 12px;
    border-radius: 4px;
    background: rgba(139, 92, 246, 0.05);
    border-left: 3px solid rgba(139, 92, 246, 0.4);
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-primary, var(--el-text-color-primary));
  }
</style>
