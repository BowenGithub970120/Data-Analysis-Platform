<template>
  <div class="wf-toolbar glass-card">
    <div class="wf-toolbar__info">
      <span>节点: {{ nodeCount }}</span>
      <span>连接: {{ edgeCount }}</span>
      <span v-if="queueStatus" class="wf-toolbar__queue">
        <el-tooltip
          :content="`全局运行中: ${queueStatus.global_running} / ${queueStatus.user.max_concurrent}`"
        >
          <i class="ri-cpu-line"></i>
        </el-tooltip>
        {{ queueStatus.user.running }}运行 / {{ queueStatus.user.queued }}排队
      </span>
      <div v-if="isRunning" class="wf-toolbar__progress">
        <el-progress
          :percentage="runProgressPercent"
          :format="() => runProgressText"
          :stroke-width="6"
          style="width: 200px"
        />
      </div>
      <span v-if="isRunning" class="wf-toolbar__running">
        <i class="ri-loader-4-line spin"></i> 运行中...
      </span>
      <span
        v-else-if="lastRunStatus"
        class="wf-toolbar__run-result"
        :class="lastRunStatus === 'completed' ? 'is-ok' : 'is-fail'"
      >
        <i
          :class="
            lastRunStatus === 'completed' ? 'ri-checkbox-circle-line' : 'ri-error-warning-line'
          "
        ></i>
        {{ lastRunStatus === 'completed' ? '运行完成' : '运行失败' }}
      </span>
      <div v-if="lastRunStatus === 'failed' && lastRunError" class="wf-toolbar__error-msg">
        <i class="ri-error-warning-line"></i> {{ lastRunError }}
      </div>
      <el-button
        v-if="lastRunStatus === 'completed'"
        size="small"
        text
        type="primary"
        @click="$emit('view-last-run-output')"
      >
        <i class="ri-eye-line"></i> 查看结果
      </el-button>
    </div>
    <div class="wf-toolbar__actions">
      <el-button size="small" :loading="isValidating" @click="$emit('validate')">
        <i class="ri-shield-check-line"></i> 校验
      </el-button>
      <el-button size="small" @click="$emit('save')">
        <i class="ri-save-line"></i> 保存
      </el-button>
      <el-button v-if="isRunning" size="small" type="danger" @click="$emit('cancel-run')">
        <i class="ri-stop-circle-line"></i> 停止
      </el-button>
      <el-button
        v-else
        size="small"
        type="primary"
        :loading="storeLoading"
        @click="$emit('run')"
      >
        <i class="ri-play-line"></i> 运行
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { QueueStatus } from '../types'

  interface Props {
    nodeCount: number
    edgeCount: number
    queueStatus: QueueStatus | null
    isRunning: boolean
    runProgressPercent: number
    runProgressText: string
    lastRunStatus: string | null
    lastRunError: string | null
    isValidating: boolean
    storeLoading: boolean
  }

  defineProps<Props>()

  defineEmits<{
    validate: []
    save: []
    'cancel-run': []
    run: []
    'view-last-run-output': []
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;

    &__info {
      display: flex;
      gap: 16px;
      align-items: center;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    &__running {
      display: flex;
      gap: 4px;
      align-items: center;
      color: var(--el-color-warning, var(--art-warning));
    }

    &__progress {
      display: flex;
      align-items: center;
    }

    &__run-result {
      display: flex;
      gap: 4px;
      align-items: center;

      &.is-ok {
        color: var(--el-color-success, var(--art-success));
      }

      &.is-fail {
        color: var(--el-color-danger, var(--art-error));
      }
    }

    &__error-msg {
      display: flex;
      gap: 4px;
      align-items: center;
      max-width: 400px;
      overflow: hidden;
      font-size: 12px;
      color: var(--el-color-danger, var(--art-error));
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    &__actions {
      display: flex;
      gap: 8px;
    }
  }

  .wf-toolbar__queue {
    display: flex;
    gap: 4px;
    align-items: center;
    color: var(--quant-text-muted, var(--art-gray-700));

    i {
      font-size: 14px;
    }
  }
</style>
