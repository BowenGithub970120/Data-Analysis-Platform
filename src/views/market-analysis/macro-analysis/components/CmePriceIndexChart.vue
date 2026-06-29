<template>
  <div class="cme-chart-card">
    <div class="chart-actions">
      <ElButton size="small" text type="primary" title="设置" @click="settingsVisible = true">
        <ElIcon :size="14"><Setting /></ElIcon>
      </ElButton>
    </div>

    <div class="chart-stage">
      <div v-if="loading && !records.length" class="chart-stage__center">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="!records.length" class="chart-stage__center">
        <span class="chart-stage__hint">暂无数据，请上传 CME Excel 文件</span>
      </div>
      <div v-else class="chart-stage__chart-container">
        <ChartTableCard :option="chartOption" :height="300" />
      </div>
    </div>

    <!-- 设置弹窗 -->
    <ElDialog
      v-model="settingsVisible"
      title="美国芝加哥交易所活牛期货价 (CME) 数据配置"
      width="500px"
      align-center
      top="8vh"
      :close-on-click-modal="false"
    >
      <div class="minerva-dialog-body">
        <div class="minerva-dialog-info">
          <span
            >已入库: <strong>{{ records.length }}</strong> 条</span
          >
        </div>
        <ElDivider />
        <div class="minerva-dialog-actions">
          <ElButton size="small" type="success" :loading="loading" @click="fetchRecords"
            >一键刷新数据</ElButton
          >
          <ElUpload
            :auto-upload="false"
            :show-file-list="false"
            accept=".xlsx,.xls"
            :on-change="onFileChange"
          >
            <ElButton size="small" :loading="uploadLoading">上传Excel导入</ElButton>
          </ElUpload>
        </div>

        <ElDivider />
        <div class="minerva-dialog-notes">
          <div class="minerva-dialog-notes__toggle" @click="notesExpanded = !notesExpanded">
            <span>附注</span>
            <ElIcon :size="14"><component :is="notesExpanded ? ArrowUp : ArrowDown" /></ElIcon>
          </div>
          <div v-show="notesExpanded" class="minerva-dialog-notes__body">
            <p class="notes-hint">结算价，1 手 = 40,000 磅（lbs）活牛</p>
            <div class="notes-section">
              <div class="notes-title">一、数据来源</div>
              <div class="notes-text">CME (Chicago Mercantile Exchange)</div>
            </div>
            <div class="notes-section">
              <div class="notes-title">二、指标说明</div>
              <div class="notes-text">
                反映美国芝加哥商业交易所活牛期货的每日结算价格及成交量。
              </div>
            </div>
          </div>
        </div>
      </div>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import { useCmePriceIndex } from '../composables/useCmePriceIndex'
  import type { UploadFile } from 'element-plus'
  import ChartTableCard from './ChartTableCard.vue'
  import { Setting, ArrowDown, ArrowUp } from '@element-plus/icons-vue'

  defineOptions({ name: 'CmePriceIndexChart' })

  const { loading, uploadLoading, records, chartOption, fetchRecords, handleUpload } =
    useCmePriceIndex()

  const settingsVisible = ref(false)
  const notesExpanded = ref(false)

  function onFileChange(file: UploadFile) {
    if (file.raw) {
      handleUpload(file.raw)
    }
  }
</script>

<style scoped lang="scss">
  .cme-chart-card {
    position: relative;
    padding: 0;
    background: transparent;
    border: none;

    .chart-actions {
      position: absolute;
      top: 6px;
      right: 36px; /* 避开 ChartTableCard 的放大按钮 */
      z-index: 10;
      display: flex;
      gap: 4px;
      align-items: center;
    }

    .chart-stage {
      position: relative;
      width: 100%;
      min-height: 300px;

      &__center {
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 300px;
      }

      &__hint {
        font-size: 14px;
        color: var(--el-text-color-placeholder, #c0c4cc);
      }

      &__chart-container {
        position: relative;
        width: 100%;
      }
    }
  }

  // ── 弹窗内样式 (与 Minerva 保持一致) ──
  .minerva-dialog-body {
    .minerva-dialog-info {
      display: flex;
      gap: 20px;
      margin-bottom: 14px;
      font-size: 13px;
      color: #909399;

      strong {
        margin-left: 3px;
        color: #303133;
      }
    }

    .minerva-dialog-actions {
      display: flex;
      gap: 10px;
    }

    // 附注
    .minerva-dialog-notes {
      .minerva-dialog-notes__toggle {
        display: flex;
        gap: 4px;
        align-items: center;
        justify-content: flex-end;
        padding: 2px 0;
        font-size: 12px;
        color: #909399;
        cursor: pointer;
        user-select: none;

        &:hover {
          color: #409eff;
        }
      }

      &__body {
        padding: 8px 10px;
        margin-top: 6px;
        font-size: 11px;
        line-height: 1.8;
        color: #606266;
        background: #fafafa;
        border: 1px solid #ebeef5;
        border-radius: 4px;
      }

      .notes-hint {
        padding-bottom: 4px;
        margin: 0 0 6px;
        font-size: 11px;
        font-style: italic;
        color: #409eff;
        border-bottom: 1px dashed #d9ecff;
      }

      .notes-section {
        margin-bottom: 6px;

        &:last-child {
          margin-bottom: 0;
        }
      }

      .notes-title {
        margin-bottom: 2px;
        font-weight: 600;
        color: #303133;
      }

      .notes-text {
        color: #606266;
      }
    }
  }
</style>
