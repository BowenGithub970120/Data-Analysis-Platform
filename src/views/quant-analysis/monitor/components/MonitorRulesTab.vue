<template>
  <div class="mon-section glass-card">
    <div class="mon-section__header">
      <h2><i class="ri-alarm-warning-line"></i> 告警规则</h2>
      <AuthButton
        explain
        type="primary"
        size="small"
        action="add"
        @click="$emit('open-create-dialog')"
      >
        <i class="ri-add-line"></i> 新建规则
      </AuthButton>
    </div>

    <QuantEmptyState v-if="loadingRules" type="loading" />

    <QuantEmptyState
      v-else-if="rules.length === 0"
      type="no-data"
      title="暂无告警规则"
      description="点击「新建规则」开始添加"
      icon="ri-alarm-line"
      :primary-action="'新建规则'"
      :show-default-action="true"
      @primary-action="$emit('open-create-dialog')"
    />

    <el-table v-else :data="rules" size="small" stripe class="mon-rules-table">
      <el-table-column label="规则名称" min-width="160">
        <template #default="{ row }">
          <div class="mon-rule-name">
            <span class="mon-status-dot" :class="row.enabled ? 'is-active' : 'is-inactive'"></span>
            {{ row.name }}
          </div>
        </template>
      </el-table-column>
      <el-table-column label="指标" min-width="120">
        <template #default="{ row }">
          <span class="mon-metric-tag">{{ metricLabel(row.metric) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="触发条件" min-width="140">
        <template #default="{ row }">
          <code class="mon-condition">{{ row.operator }} {{ row.threshold }}</code>
        </template>
      </el-table-column>
      <el-table-column label="频率" width="80">
        <template #default="{ row }">
          <span class="mon-freq-tag">{{ freqLabel(row.frequency) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="通知渠道" min-width="120">
        <template #default="{ row }">
          <span v-for="ch in row.channels" :key="ch" class="mon-channel-tag">
            <i :class="channelIcon(ch)"></i> {{ channelLabel(ch) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="触发次数" width="80" align="center">
        <template #default="{ row }">
          <el-badge :value="row.trigger_count" :max="99" :hidden="!row.trigger_count" />
        </template>
      </el-table-column>
      <el-table-column label="最后触发" min-width="130">
        <template #default="{ row }">
          <span class="mon-time">{{ formatQuantTime(row.last_triggered) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="190" fixed="right">
        <template #default="{ row }">
          <div class="mon-actions">
            <el-tooltip :content="row.enabled ? '禁用' : '启用'">
              <el-button size="small" text @click="$emit('toggle-rule', row)">
                <i :class="row.enabled ? 'ri-pause-circle-line' : 'ri-play-circle-line'"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="编辑">
              <el-button
                v-auth.explain="'quant:monitor:edit'"
                size="small"
                text
                @click="$emit('open-edit-dialog', row)"
              >
                <i class="ri-edit-line"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="测试触发">
              <el-button size="small" text type="warning" @click="$emit('open-test-dialog', row)">
                <i class="ri-test-tube-line"></i>
              </el-button>
            </el-tooltip>
            <el-popconfirm title="确定删除此规则？" @confirm="$emit('delete-rule', String(row.id))">
              <template #reference>
                <el-button
                  v-auth.explain="'quant:monitor:delete'"
                  size="small"
                  text
                  type="danger"
                  @click.stop
                >
                  <i class="ri-delete-bin-line"></i>
                </el-button>
              </template>
            </el-popconfirm>
          </div>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  import type { AlertRule } from '@/api/other/alerts'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  interface Props {
    rules: AlertRule[]
    loadingRules: boolean
    metricLabel: (metric: string) => string
    freqLabel: (freq: string) => string
    channelLabel: (ch: string) => string
    channelIcon: (ch: string) => string
    formatQuantTime: (time: string) => string
  }

  defineProps<Props>()

  defineEmits([
    'open-create-dialog',
    'toggle-rule',
    'open-edit-dialog',
    'open-test-dialog',
    'delete-rule'
  ])
</script>
