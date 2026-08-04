<!--
  FeedlotCostChart — 育肥成本占位组件

  USDA AMS MARS Feedlot Cost 数据（Total Cost of Gain / Feed Cost / Interest 等）。
  需要 MARS_API_KEY 环境变量配置后才能获取数据。

  当前状态：MARS API Key 未配置，显示空态占位。
-->
<template>
  <div class="feedlot-cost-section-content">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态（MARS API Key 未配置） -->
    <div v-else class="section-empty">
      <div class="empty-card">
        <div class="empty-header">
          <span class="empty-title">育肥成本</span>
          <span class="empty-meta">USDA AMS MARS · 月度</span>
        </div>
        <div class="empty-body">
          <p class="empty-desc"
            >需要配置 USDA AMS MARS API Key（<code>MARS_API_KEY</code> 环境变量）后获取以下数据：</p
          >
          <ul class="empty-list">
            <li>总增重成本（Total Cost of Gain）</li>
            <li>饲料成本（Feed Cost）</li>
            <li>利息（Interest）· 场地费（Yardage）</li>
            <li>兽医费（Veterinary）· 死淘损失（Death Loss）</li>
            <li>其他成本（Other Costs）</li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { FeedlotCostPoint } from '@/types/cattle-global'

  defineOptions({ name: 'FeedlotCostChart' })

  defineProps<{
    data?: FeedlotCostPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()
</script>

<style scoped lang="scss">
  .feedlot-cost-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .section-loading,
  .section-error {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 8px;
  }

  .empty-card {
    width: 100%;
    overflow: hidden;
    background: var(--bg-secondary, #fafafa);
    border: 1px dashed var(--border-color, #dcdfe6);
    border-radius: 8px;
  }

  .empty-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 20px;
    background: var(--bg-primary, #fff);
    border-bottom: 1px solid var(--border-light, #ebeef5);
  }

  .empty-title {
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #333);
  }

  .empty-meta {
    font-size: 12px;
    color: var(--text-muted, #999);
  }

  .empty-body {
    padding: 24px 20px;
    text-align: center;
  }

  .empty-desc {
    margin-bottom: 14px;
    font-size: 13px;
    color: var(--text-muted, #999);

    code {
      padding: 1px 5px;
      font-size: 12px;
      background: var(--bg-tertiary, #f0f0f0);
      border-radius: 3px;
    }
  }

  .empty-list {
    display: inline-block;
    margin: 0 auto;
    font-size: 13px;
    line-height: 2;
    color: var(--text-secondary, #666);
    text-align: left;
  }
</style>
