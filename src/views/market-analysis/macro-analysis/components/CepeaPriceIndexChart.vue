<template>
  <div class="cepea-chart-card">
    <ChartTableCard :option="chartOption ?? {}" :height="300" />

    <div class="cepea-chart-actions">
      <ElButton
        v-auth="'market-analysis:macro-analysis:config'"
        size="small"
        text
        type="primary"
        title="设置"
        @click="settingsVisible = true"
      >
        <ElIcon :size="14"><Setting /></ElIcon>
      </ElButton>
    </div>

    <!-- 设置弹窗 -->
    <ElDialog
      v-model="settingsVisible"
      title="巴西活牛价格指数 (CEPEA) 数据配置"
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
            v-auth="'market-analysis:macro-analysis:upload'"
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
            <p class="notes-hint">结算现金价，单位为每 arroba (15kg)</p>
            <div class="notes-section">
              <div class="notes-title">一、数据来源</div>
              <div class="notes-text">CEPEA (Centro de Estudos Avançados em Economia Aplicada)</div>
            </div>
            <div class="notes-section">
              <div class="notes-title">二、指标说明</div>
              <div class="notes-text">
                反映巴西圣保罗州活牛现货市场的结算价格，提供雷亚尔 (BRL) 和美元 (USD) 两种计价方式。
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
  import { useCepeaPriceIndex } from '../composables/useCepeaPriceIndex'
  import type { UploadFile } from 'element-plus'
  import ChartTableCard from './ChartTableCard.vue'
  import { Setting, ArrowDown, ArrowUp } from '@element-plus/icons-vue'

  defineOptions({ name: 'CepeaPriceIndexChart' })

  const { loading, uploadLoading, records, chartOption, fetchRecords, handleUpload } =
    useCepeaPriceIndex()

  const settingsVisible = ref(false)
  const notesExpanded = ref(false)

  function onFileChange(file: UploadFile) {
    if (file.raw) {
      handleUpload(file.raw)
    }
  }
</script>

<style scoped lang="scss">
  .cepea-chart-card {
    position: relative;

    .cepea-chart-actions {
      position: absolute;
      top: 6px;
      right: 8px;
      z-index: 10;
      display: flex;
      gap: 4px;
      align-items: center;
    }

    .cepea-loading-area {
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 300px;
      padding: 16px;
    }
  }

  // ── 弹窗内样式 (与 Minerva 保持一致) ──
  .minerva-dialog-body {
    .minerva-dialog-info {
      display: flex;
      gap: 20px;
      margin-bottom: 14px;
      font-size: 13px;
      color: var(--el-text-color-secondary);

      strong {
        margin-left: 3px;
        color: var(--el-text-color-primary);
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
        color: var(--el-text-color-secondary);
        cursor: pointer;
        user-select: none;

        &:hover {
          color: var(--el-color-primary);
        }
      }

      &__body {
        padding: 8px 10px;
        margin-top: 6px;
        font-size: 11px;
        line-height: 1.8;
        color: var(--el-text-color-regular);
        background: var(--bg-panel);
        border: 1px solid var(--default-border);
        border-radius: 4px;
      }

      .notes-hint {
        padding-bottom: 4px;
        margin: 0 0 6px;
        font-size: 11px;
        font-style: italic;
        color: var(--el-color-primary);
        border-bottom: 1px dashed var(--el-color-primary-light-7);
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
        color: var(--el-text-color-primary);
      }

      .notes-text {
        color: var(--el-text-color-regular);
      }
    }
  }
</style>
