<template>
  <div class="bh-datasource-group">
    <span class="bh-datasource-label">数据源</span>
    <div class="bh-datasource-pills" role="tablist" aria-label="数据源选择">
      <button
        v-for="source in dataSources"
        :key="source.key"
        type="button"
        class="bh-ds-pill"
        :class="{
          'is-active': modelValue === source.key,
          'is-disabled':
            source.key !== 'auto' && source.key !== 'csv' && source.availability === 'unavailable'
        }"
        :title="source.tooltip"
        @click="handleSwitch(source.key)"
      >
        <i :class="source.icon"></i>
        {{ source.label }}
        <span
          v-if="source.key !== 'auto' && source.key !== 'csv'"
          class="bh-ds-dot"
          :class="{
            'is-available': source.availability === 'available',
            'is-unavailable': source.availability === 'unavailable',
            'is-unchecked': source.availability === 'unchecked'
          }"
        ></span>
      </button>
    </div>

    <button
      class="bh-ds-refresh"
      type="button"
      title="检测数据源状态"
      @click="$emit('sync-sources')"
    >
      <i class="ri-refresh-line" :class="{ spin: refreshing }"></i>
    </button>

    <!-- CSV 上传入口（仅在 allowCsvUpload=true 且当前选了 csv 时显示） -->
    <div v-if="allowCsvUpload && modelValue === 'csv'" class="bh-ds-csv-area">
      <el-upload
        :show-file-list="false"
        :auto-upload="false"
        :on-change="handleCsvSelect"
        accept=".csv"
      >
        <el-button type="primary" plain size="small">
          <i class="ri-upload-2-line"></i>
          选择 CSV
        </el-button>
      </el-upload>
      <div v-if="uploadedCsvInfo" class="bh-ds-csv-meta">
        <span>{{ uploadedCsvInfo.filename }}</span>
        <span>{{ uploadedCsvInfo.row_count }} 行</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { UploadFile } from '@/utils/element'
  import type { DataSource, SourceAvailability } from '@/types/quant-analysis'
  import type { UploadedCsvInfo } from '@/api/quant/backtrader'

  export interface DataSourceOption {
    key: DataSource
    label: string
    icon: string
    tooltip: string
    availability: SourceAvailability
  }

  defineProps<{
    /** 当前选中数据源（v-model） */
    modelValue: DataSource
    /** 数据源选项列表 */
    dataSources: DataSourceOption[]
    /** 是否显示 CSV 上传入口 */
    allowCsvUpload?: boolean
    /** 已上传的 CSV 文件信息 */
    uploadedCsvInfo?: UploadedCsvInfo | null
    /** 刷新按钮旋转状态 */
    refreshing?: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: DataSource]
    'sync-sources': []
    'csv-select': [file: File]
  }>()

  function handleSwitch(key: DataSource) {
    emit('update:modelValue', key)
  }

  function handleCsvSelect(uploadFile: UploadFile) {
    if (uploadFile?.raw) {
      emit('csv-select', uploadFile.raw)
    }
  }
</script>

<style lang="scss" scoped>
  @use '../../views/quant-analysis/quant-common' as *;

  .bh-datasource-group {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }

  .bh-datasource-label {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--art-gray-500);
  }

  .bh-datasource-pills {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 3px;
    border-radius: calc(var(--custom-radius) + 2px);
    border: 1px solid var(--art-card-border);
    background: var(--art-gray-100);
  }

  .bh-ds-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 14px;
    border-radius: calc(var(--custom-radius) - 1px);
    border: 1px solid transparent;
    background: transparent;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-600);
    cursor: pointer;
    transition: all 0.2s ease;

    &:hover {
      color: var(--quant-accent);
      background: color-mix(in srgb, var(--quant-accent) 8%, transparent);
    }

    &.is-active {
      color: var(--el-color-success);
      background: color-mix(in srgb, var(--el-color-success) 12%, transparent);
      border-color: color-mix(in srgb, var(--el-color-success) 25%, transparent);
    }

    &.is-disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
  }

  .bh-ds-dot {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    margin-left: 2px;
    display: inline-block;

    &.is-available {
      background: #22c55e;
      box-shadow: 0 0 4px rgba(34, 197, 94, 0.5);
    }

    &.is-unavailable {
      background: #9ca3af;
    }

    &.is-unchecked {
      background: #eab308;
    }
  }

  .bh-ds-refresh {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border: 1px solid var(--art-card-border);
    border-radius: calc(var(--custom-radius) + 2px);
    background: color-mix(in srgb, var(--art-gray-0) 88%, transparent);
    color: var(--art-gray-600);
    cursor: pointer;
    transition: all 0.2s ease;

    &:hover {
      color: var(--quant-accent);
      border-color: color-mix(in srgb, var(--quant-accent) 24%, transparent);
    }

    .spin {
      animation: fa-spin 0.9s linear infinite;
    }
  }

  .bh-ds-csv-area {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin-left: 4px;
  }

  .bh-ds-csv-meta {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--art-gray-500);

    span + span::before {
      content: '·';
      margin-right: 6px;
      color: var(--art-gray-400);
    }
  }
</style>
