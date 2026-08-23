<template>
  <el-drawer
    :model-value="nodeOutputDrawerVisible"
    title="节点输出"
    size="560px"
    @update:model-value="$emit('update:nodeOutputDrawerVisible', $event)"
  >
    <el-alert
      v-if="nodeOutputData?.error_msg"
      :title="String(nodeOutputData.error_msg)"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 12px"
    />
    <div v-if="!nodeOutputData" class="wf-empty-history">
      <i class="ri-loader-4-line spin"></i>
      <p>加载中...</p>
    </div>
    <div v-else-if="nodeOutputItems.length === 0" class="wf-empty-history">
      <i class="ri-inbox-line"></i>
      <p>暂无节点输出数据</p>
    </div>
    <div v-else class="wf-node-output-list">
      <div v-for="(item, index) in nodeOutputItems" :key="index" class="wf-node-output-card">
        <div class="wf-node-output-card__header">
          <strong>{{ item.name }}</strong>
          <div style="display: flex; gap: 6px; align-items: center">
            <el-tag v-if="item.nodeType" size="small" type="info">{{ item.nodeType }}</el-tag>
            <el-tag
              :type="
                item.status === 'completed'
                  ? 'success'
                  : item.status === 'failed'
                    ? 'danger'
                    : 'info'
              "
              size="small"
            >
              {{
                item.status === 'completed'
                  ? '完成'
                  : item.status === 'failed'
                    ? '失败'
                    : item.status
              }}
            </el-tag>
          </div>
        </div>
        <!-- 结构化指标卡片 -->
        <div v-if="item.metrics && item.metrics.length > 0" class="wf-metrics-bar">
          <div
            v-for="(m, mi) in item.metrics"
            :key="mi"
            class="wf-metric-chip"
            :class="{ 'is-profit': m.type === 'profit', 'is-loss': m.type === 'loss' }"
          >
            <span class="wf-metric-label">{{ m.label }}</span>
            <strong class="wf-metric-value">{{ m.value }}</strong>
          </div>
        </div>
        <!-- ECharts 图表 -->
        <div
          v-if="item.chartData"
          :ref="
            (el) => {
              if (el) nodeOutputChartEls[index] = el as HTMLElement
            }
          "
          class="wf-node-output-chart"
        ></div>
        <!-- 纯文本 / 对象展示 -->
        <template v-else>
          <el-descriptions v-if="isObjectOutput(item.output)" :column="1" border size="small">
            <el-descriptions-item
              v-for="(val, key) in flattenOutput(item.output)"
              :key="String(key)"
              :label="String(key)"
            >
              {{ formatOutputValue(val) }}
            </el-descriptions-item>
          </el-descriptions>
          <pre v-else class="wf-node-output-pre">{{ formatJsonOutput(item.output) }}</pre>
        </template>
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  import type { NodeOutputItem } from '../types'

  interface Props {
    nodeOutputDrawerVisible: boolean
    nodeOutputData: Record<string, unknown> | null
    nodeOutputItems: NodeOutputItem[]
    isObjectOutput: (output: unknown) => boolean
    flattenOutput: (output: unknown) => Record<string, unknown>
    formatOutputValue: (val: unknown) => string
    formatJsonOutput: (output: unknown) => string
  }

  defineProps<Props>()

  // 图表 DOM 引用容器：组件内部实现细节（原为 prop，属误设计，已下沉本地）
  const nodeOutputChartEls: Record<number, HTMLElement> = {}

  defineEmits<{
    'update:nodeOutputDrawerVisible': [value: boolean]
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-empty-history {
    padding: 40px 0;
    color: var(--quant-text-muted, var(--art-gray-700));
    text-align: center;

    i {
      display: block;
      margin-bottom: 8px;
      font-size: 36px;
      opacity: 0.4;
    }

    p {
      font-size: 13px;
    }
  }

  .wf-node-output-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .wf-node-output-card {
    padding: 14px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
      font-size: 14px;
    }
  }

  .wf-metrics-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 10px;
  }

  .wf-metric-chip {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    min-width: 90px;
    padding: 6px 14px;
    background: var(--quant-surface-2);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;

    &.is-profit .wf-metric-value {
      color: var(--el-color-danger, var(--art-error));
    }

    &.is-loss .wf-metric-value {
      color: var(--el-color-success, var(--art-success));
    }
  }

  .wf-metric-label {
    margin-bottom: 2px;
    font-size: 11px;
    color: var(--quant-text-muted, var(--art-gray-700));
  }

  .wf-metric-value {
    font-size: 16px;
    font-weight: 600;
  }

  .wf-node-output-chart {
    width: 100%;
    height: 280px;
    background: var(--quant-surface-1);
    border-radius: 6px;
  }

  .wf-node-output-pre {
    max-height: 240px;
    padding: 10px;
    margin: 0;
    overflow: auto;
    font-size: 12px;
    line-height: 1.5;
    word-break: break-all;
    white-space: pre-wrap;
    background: rgb(0 0 0 / 4%);
    border-radius: 6px;
  }
</style>
