<template>
  <ElDialog
    :model-value="visible"
    title="技术指标解读"
    width="680px"
    align-center
    top="6vh"
    @update:model-value="$emit('update:visible', $event)"
  >
    <div v-if="insights.length" class="insight-dialog">
      <!-- ========== 综合结论 ========== -->
      <div class="insight-hero">
        <div class="insight-hero__verdict">{{ summary.verdict }}</div>
        <div class="insight-hero__meter">
          <div class="meter-track">
            <div class="meter-fill meter-fill--up" :style="{ width: upPercent + '%' }" />
            <div class="meter-fill meter-fill--down" :style="{ width: downPercent + '%' }" />
          </div>
          <div class="meter-labels">
            <span class="meter-label meter-label--up">
              <span class="meter-dot" /> 看涨 {{ summary.bullish }}
            </span>
            <span class="meter-label meter-label--down">
              看跌 {{ summary.bearish }} <span class="meter-dot" />
            </span>
          </div>
        </div>
        <div class="insight-hero__meta">
          <span>已启用 {{ enabledCount }} / {{ insights.length }} 个指标</span>
        </div>
      </div>

      <!-- ========== 指标卡片列表 ========== -->
      <div class="insight-body">
        <!-- 主图 -->
        <div v-if="mainInsights.length" class="insight-group">
          <div class="group-title"> <span class="group-title__icon">◆</span> 主图叠加 </div>
          <InsightCard v-for="ins in mainInsights" :key="ins.key" :insight="ins" />
        </div>

        <!-- 副图 -->
        <div v-if="subInsights.length" class="insight-group">
          <div class="group-title"> <span class="group-title__icon">◇</span> 副图指标 </div>
          <InsightCard v-for="ins in subInsights" :key="ins.key" :insight="ins" />
        </div>

        <!-- 未启用 -->
        <div v-if="disabledInsights.length" class="insight-group insight-group--muted">
          <div class="group-title group-title--muted">尚未启用</div>
          <div class="disabled-tags">
            <span v-for="ins in disabledInsights" :key="ins.key" class="disabled-tag">{{
              ins.name
            }}</span>
          </div>
        </div>
      </div>

      <div class="insight-footer"> 以上解读基于历史价格数据，仅供参考学习，不构成投资建议。 </div>
    </div>

    <div v-else class="insight-empty">
      <span class="insight-empty__icon">📊</span>
      <span>请先在图表上方启用至少一个技术指标</span>
    </div>
  </ElDialog>
</template>

<script setup lang="ts">
  import { computed, defineComponent, h } from 'vue'
  import type { IndicatorInsight, IndicatorSignal } from '../composables/useKlineIndicators'

  // ── props / emits ──
  const props = defineProps<{
    visible: boolean
    insights: IndicatorInsight[]
    summary: { bullish: number; bearish: number; neutral: number; verdict: string }
  }>()

  defineEmits<{ (e: 'update:visible', v: boolean): void }>()

  // ── computed ──
  const mainInsights = computed(() =>
    props.insights.filter((i) => i.enabled && i.seriesType === 'main')
  )
  const subInsights = computed(() =>
    props.insights.filter((i) => i.enabled && i.seriesType === 'sub')
  )
  const disabledInsights = computed(() => props.insights.filter((i) => !i.enabled))
  const enabledCount = computed(() => props.insights.filter((i) => i.enabled).length)

  const total = computed(
    () => props.summary.bullish + props.summary.bearish + props.summary.neutral
  )
  const upPercent = computed(() => (total.value ? (props.summary.bullish / total.value) * 100 : 0))
  const downPercent = computed(() =>
    total.value ? (props.summary.bearish / total.value) * 100 : 0
  )

  // ── helpers ──
  function signalLabel(s: IndicatorSignal): string {
    return s === 'bullish' ? '看涨' : s === 'bearish' ? '看跌' : '中性'
  }

  // ── InsightCard（内联 functional，避免额外文件） ──
  const InsightCard = defineComponent({
    name: 'InsightCard',
    props: { insight: { type: Object as () => IndicatorInsight, required: true } },
    setup(p) {
      const ins = computed(() => p.insight)
      const cls = computed(() => 'insight-card insight-card--' + ins.value.signal)
      const sigIcon = computed(() =>
        ins.value.signal === 'bullish' ? '↑' : ins.value.signal === 'bearish' ? '↓' : '—'
      )
      return () =>
        h('div', { class: cls.value }, [
          h('div', { class: 'card-top' }, [
            h('span', { class: 'card-badge' }, ins.value.name),
            h('span', { class: 'card-sep' }, ':'),
            h('span', { class: 'card-value' }, ins.value.currentValue),
            h('span', { class: ['card-signal', 'card-signal--' + ins.value.signal] }, [
              h('span', { class: 'card-signal__icon' }, sigIcon.value),
              h('span', {}, signalLabel(ins.value.signal))
            ])
          ]),
          h('div', { class: 'card-detail' }, ins.value.detail),
          h('div', { class: 'card-params' }, '参数：' + ins.value.params)
        ])
    }
  })
</script>

<style scoped lang="scss">
  /* ============================================================
   指标解读弹窗 — 全新 UI
   ============================================================ */

  // ── Variables ──
  $up: var(--art-error);
  $upBg: #fef0f0;
  $down: var(--art-success);
  $downBg: #eafaf1;
  $flat: #909399;
  $flatBg: var(--bg-panel);

  // ── empty ──
  .insight-empty {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    padding: 48px 0;
    font-size: 14px;
    color: #c0c4cc;

    &__icon {
      font-size: 40px;
      opacity: 0.6;
    }
  }

  // ============================================================
  // HERO — 综合结论
  // ============================================================
  .insight-hero {
    padding: 24px 28px;
    margin-bottom: 20px;
    color: var(--text-inverse);
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    border-radius: 12px;

    &__verdict {
      margin-bottom: 14px;
      font-size: 17px;
      font-weight: 700;
      letter-spacing: 0.5px;
    }

    &__meter {
      margin-bottom: 10px;
    }

    &__meta {
      font-size: 12px;
      opacity: 0.55;
    }
  }

  .meter-track {
    display: flex;
    height: 8px;
    margin-bottom: 8px;
    overflow: hidden;
    background: rgb(255 255 255 / 12%);
    border-radius: 4px;
  }

  .meter-fill {
    transition: width 0.5s ease;

    &--up {
      background: $up;
    }

    &--down {
      background: $down;
    }
  }

  .meter-labels {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
  }

  .meter-label {
    display: flex;
    gap: 4px;
    align-items: center;
    opacity: 0.85;

    &--up {
      color: #f5a3a3;
    }

    &--down {
      color: #7dcea0;
    }
  }

  .meter-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;

    .meter-label--up & {
      background: $up;
    }

    .meter-label--down & {
      background: $down;
    }
  }

  // ============================================================
  // BODY
  // ============================================================
  .insight-body {
    max-height: 52vh;
    padding-right: 4px;
    overflow-y: auto;

    &::-webkit-scrollbar {
      width: 4px;
    }

    &::-webkit-scrollbar-thumb {
      background: #ddd;
      border-radius: var(--radius-xs);
    }
  }

  .insight-group {
    margin-bottom: 18px;

    &--muted {
      opacity: 0.45;
    }
  }

  .group-title {
    display: flex;
    gap: 6px;
    align-items: center;
    padding-bottom: 6px;
    margin-bottom: 10px;
    font-size: 12px;
    font-weight: 600;
    color: var(--el-text-color-regular);
    text-transform: uppercase;
    letter-spacing: 0.8px;
    border-bottom: 1px solid var(--el-border-color-light);

    &__icon {
      font-size: 8px;
      color: var(--el-color-primary);
    }

    &--muted {
      color: var(--el-text-color-placeholder);
      border-bottom-color: var(--el-border-color-lighter);
    }
  }

  // ============================================================
  // CARD
  // ============================================================
  .insight-card {
    padding: 14px 16px;
    margin-bottom: 10px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
    transition:
      box-shadow 0.2s,
      border-color 0.2s;

    &:hover {
      box-shadow: var(--shadow-sm);
    }

    // signal 颜色状态
    &--bullish {
      background: linear-gradient(90deg, $upBg 0%, var(--default-box-color) 15%);
      border-left: 4px solid $up;
    }

    &--bearish {
      background: linear-gradient(90deg, $downBg 0%, var(--default-box-color) 15%);
      border-left: 4px solid $down;
    }

    &--neutral {
      background: linear-gradient(90deg, $flatBg 0%, var(--default-box-color) 15%);
      border-left: 4px solid $flat;
    }
  }

  .card-top {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 8px;
  }

  .card-badge {
    min-width: 56px;
    font-size: 14px;
    font-weight: 800;
    color: var(--el-text-color-primary);
    letter-spacing: 0.3px;
  }

  .card-sep {
    margin: 0 2px 0 1px;
    font-size: 14px;
    font-weight: 600;
    color: var(--el-text-color-placeholder);
  }

  .card-value {
    padding: 3px 10px;
    font-family: var(--font-mono);
    font-size: 14px;
    font-weight: 700;
    color: var(--el-text-color-primary);
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color);
    border-radius: 6px;
  }

  .card-signal {
    display: flex;
    gap: 4px;
    align-items: center;
    padding: 3px 12px;
    margin-left: auto;
    font-size: 12px;
    font-weight: 600;
    border-radius: var(--radius-xl);

    &--bullish {
      color: var(--text-inverse);
      background: $up;
    }

    &--bearish {
      color: var(--text-inverse);
      background: $down;
    }

    &--neutral {
      color: $flat;
      background: var(--el-fill-color);

      html.dark & {
        background: rgb(107 114 128 / 20%);
      }
    }

    &__icon {
      font-size: 14px;
      font-weight: 700;
    }
  }

  .card-detail {
    padding-left: 2px;
    margin-bottom: 6px;
    font-size: 13px;
    line-height: 1.7;
    color: var(--el-text-color-regular);
  }

  .card-params {
    padding-left: 2px;
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  // ── Disabled tags ──
  .disabled-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .disabled-tag {
    display: inline-block;
    padding: 3px 10px;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--bg-panel);
    border-radius: 12px;
  }

  // ── Footer ──
  .insight-footer {
    padding-top: 12px;
    margin-top: 14px;
    font-size: 11px;
    color: #c8ccd4;
    text-align: center;
    border-top: 1px dashed #e8e8e8;
  }
</style>
