<template>
  <div class="strategy-workbench-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      :eyebrow="'Strategy Workbench'"
      :title="'策略工作台'"
      :description="'统一策略研发与验证入口：集成工作流编排与实验管理，一站式完成策略设计、回测验证与批量对比'"
      :stats="workbenchStats"
    />

    <!-- Tabs -->
    <div class="sw-tabs glass-card">
      <el-tabs v-model="activeTab" class="sw-tabs__inner">
        <el-tab-pane label="工作流编排" name="workflow">
          <template #label>
            <span class="sw-tab-label"> <i class="ri-flow-chart"></i> 工作流编排 </span>
          </template>
        </el-tab-pane>
        <el-tab-pane label="实验管理" name="experiment">
          <template #label>
            <span class="sw-tab-label"> <i class="ri-test-tube-line"></i> 实验管理 </span>
          </template>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- Tab 1: 工作流编排 -->
    <template v-if="activeTab === 'workflow'">
      <div class="sw-section glass-card">
        <div class="sw-section-header">
          <h3><i class="ri-flow-chart"></i> 工作流列表</h3>
          <div class="sw-section-header__actions">
            <el-button size="small" type="primary" disabled>
              <i class="ri-add-line"></i> 新建工作流
            </el-button>
          </div>
        </div>

        <QuantEmptyState
          type="no-data"
          title="工作流编排功能开发中"
          description="可视化 DAG 编辑器即将上线，支持拖拽节点构建量化策略工作流。当前可前往原「工作流编辑器」使用完整功能。"
          icon="ri-flow-chart"
        >
          <template #extra>
            <el-button type="primary" @click="goToWorkflow">
              <i class="ri-external-link-line"></i> 前往工作流编辑器
            </el-button>
          </template>
        </QuantEmptyState>

        <!-- 快速操作卡片 -->
        <div class="sw-quick-actions">
          <div class="sw-quick-action-card" @click="goToWorkflow">
            <i class="ri-flow-chart"></i>
            <div>
              <strong>工作流编辑器</strong>
              <p>可视化拖拽编排量化策略流程</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
          <div class="sw-quick-action-card" @click="goToStrategyTemplate">
            <i class="ri-file-code-line"></i>
            <div>
              <strong>策略模板库</strong>
              <p>从预设模板快速开始策略开发</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
          <div class="sw-quick-action-card" @click="goToBacktest">
            <i class="ri-flask-line"></i>
            <div>
              <strong>策略回测</strong>
              <p>运行回测验证策略表现</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
        </div>
      </div>
    </template>

    <!-- Tab 2: 实验管理 -->
    <template v-if="activeTab === 'experiment'">
      <div class="sw-section glass-card">
        <div class="sw-section-header">
          <h3><i class="ri-test-tube-line"></i> 实验列表</h3>
          <div class="sw-section-header__actions">
            <el-button size="small" type="primary" disabled>
              <i class="ri-add-line"></i> 新建实验
            </el-button>
          </div>
        </div>

        <QuantEmptyState
          type="no-data"
          title="实验管理功能开发中"
          description="多策略批量对比实验平台即将上线，支持从策略库或工作流导入，批量运行回测并排名对比。当前可前往原「实验管道」使用完整功能。"
          icon="ri-test-tube-line"
        >
          <template #extra>
            <el-button type="primary" @click="goToExperiment">
              <i class="ri-external-link-line"></i> 前往实验管道
            </el-button>
          </template>
        </QuantEmptyState>

        <!-- 快速操作卡片 -->
        <div class="sw-quick-actions">
          <div class="sw-quick-action-card" @click="goToExperiment">
            <i class="ri-test-tube-line"></i>
            <div>
              <strong>实验管道</strong>
              <p>多策略批量对比与排名</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
          <div class="sw-quick-action-card" @click="goToBacktest">
            <i class="ri-flask-line"></i>
            <div>
              <strong>策略回测</strong>
              <p>单策略回测与参数优化</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
          <div class="sw-quick-action-card" @click="goToPerformance">
            <i class="ri-bar-chart-grouped-line"></i>
            <div>
              <strong>绩效分析</strong>
              <p>查看策略绩效指标与归因分析</p>
            </div>
            <i class="ri-arrow-right-s-line sw-quick-action-card__arrow"></i>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { useRouter } from 'vue-router'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  defineOptions({ name: 'QuantStrategyWorkbench' })

  const router = useRouter()

  // ── Tab ──
  const activeTab = ref<'workflow' | 'experiment'>('workflow')

  const workbenchStats = computed(() => [
    { label: '状态', value: '功能开发中', tone: 'alert' as const }
  ])

  // ── 导航 ──
  function goToWorkflow(): void {
    router.push('/quant-analysis/workflow')
  }

  function goToExperiment(): void {
    router.push('/quant-analysis/experiment')
  }

  function goToStrategyTemplate(): void {
    router.push('/quant-analysis/strategy-template')
  }

  function goToBacktest(): void {
    router.push('/quant-analysis/backtest')
  }

  function goToPerformance(): void {
    router.push('/quant-analysis/performance')
  }
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .sw-tabs {
    padding: 0 16px;

    &__inner {
      --el-tabs-header-height: 44px;
    }
  }

  .sw-tab-label {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 14px;
    font-weight: 500;

    i {
      font-size: 16px;
    }
  }

  .sw-section {
    padding: 16px;
  }

  .sw-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;

    h3 {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
    }

    &__actions {
      display: flex;
      gap: 8px;
    }
  }

  // 快速操作卡片
  .sw-quick-actions {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-top: 20px;
  }

  .sw-quick-action-card {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 16px;
    cursor: pointer;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);
    transition: all 0.2s;

    &:hover {
      background: var(--quant-surface-4);
      border-color: var(--art-primary);
      transform: translateY(-1px);
    }

    > i:first-child {
      font-size: 24px;
      color: var(--art-primary);
    }

    div {
      flex: 1;
      min-width: 0;

      strong {
        display: block;
        margin-bottom: 2px;
        font-size: 14px;
        font-weight: 600;
        color: var(--text-primary);
      }

      p {
        margin: 0;
        font-size: 12px;
        color: var(--quant-text-muted, var(--art-gray-700));
      }
    }

    &__arrow {
      font-size: 18px;
      color: var(--quant-text-muted, var(--art-gray-700));
      opacity: 0.5;
    }
  }

  @media (max-width: 767px) {
    .sw-quick-actions {
      grid-template-columns: 1fr;
    }
  }
</style>
