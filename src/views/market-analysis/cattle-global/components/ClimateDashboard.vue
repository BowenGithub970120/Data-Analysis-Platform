<template>
  <div class="climate-dashboard">
    <!-- 加载中骨架屏 -->
    <div v-if="loading" class="climate-dashboard__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!hasData" class="climate-dashboard__empty">
      <el-empty description="暂无气候数据" />
    </div>

    <!-- 数据内容 -->
    <template v-else-if="data">
      <!-- 影响传导说明卡片 -->
      <div class="climate-dashboard__impact">
        <div class="climate-dashboard__impact-title">气候信号 → 牧区影响 速查</div>
        <div class="climate-dashboard__impact-grid">
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">ENSO</span>
            <span class="climate-dashboard__impact-region">巴西南部 / 阿根廷 / 澳洲东部</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">IOD</span>
            <span class="climate-dashboard__impact-region">澳洲全境 / 东非</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">PDO</span>
            <span class="climate-dashboard__impact-region">ENSO 放大/衰减</span>
          </div>
          <div class="climate-dashboard__impact-item">
            <span class="climate-dashboard__impact-signal">NAO / AO / AAO</span>
            <span class="climate-dashboard__impact-region">美国 / 欧洲 / 阿根廷</span>
          </div>
        </div>
      </div>

      <!-- A. ENSO主信号 — 默认展开 -->
      <EnsoSection v-model:open="openEnso" :data="data" />

      <!-- B. 放大/衰减 — 默认展开 -->
      <AmplifierSection v-model:open="openAmplifier" :data="data" />

      <!-- C. 区域冲击 — 默认展开 -->
      <RegionalSection v-model:open="openRegional" :data="data" />

      <!-- D. 背景趋势 — 默认展开 -->
      <BackgroundSection v-model:open="openBackground" :data="data" />

      <!-- E. 高频监测 — 默认折叠 -->
      <MonitorSection v-model:open="openMonitor" :data="data" />
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard - 气候数据仪表盘（v2.4 — 全量 20 张图）
   *
   * 5 个 ChainSection 拆分子组件：
   *   - EnsoSection         A 段 5 图（ENSO主信号）
   *   - AmplifierSection    B 段 3 图（PDO + 暖池）
   *   - RegionalSection     C 段 8 图（区域冲击信号）
   *   - BackgroundSection   D 段 2 图（全球温度背景）
   *   - MonitorSection      E 段 2 图（MJO + OLR 高频，默认折叠）
   *
   * 数据由父级 index.vue 加载后通过 props.data 传入。
   * 子组件按需计算各 builder option，懒渲染（ChainSection v-if 折叠时销毁子节点）。
   */
  defineOptions({ name: 'ClimateDashboard' })

  import { ref, computed } from 'vue'
  import type { ClimateData } from '@/types/cattle-global'
  import EnsoSection from './climate/EnsoSection.vue'
  import AmplifierSection from './climate/AmplifierSection.vue'
  import RegionalSection from './climate/RegionalSection.vue'
  import BackgroundSection from './climate/BackgroundSection.vue'
  import MonitorSection from './climate/MonitorSection.vue'

  // ── Props ──

  const props = defineProps<{
    /** 气候数据（已按 dateStart/dateEnd 在第一层过滤过） */
    data: ClimateData | null
    /** 是否加载中 */
    loading: boolean
    /** 数据周期起点（第一层过滤） */
    dateStart?: string | null
    /** 数据周期终点（第一层过滤） */
    dateEnd?: string | null
  }>()

  // ── 默认展开策略 ──

  // A/B/C/D 默认展开，E（高频监测）默认折叠
  const openEnso = ref(true)
  const openAmplifier = ref(true)
  const openRegional = ref(true)
  const openBackground = ref(true)
  const openMonitor = ref(false)

  // ── 是否有数据 ──

  const hasData = computed(() => {
    if (!props.data) return false
    return (
      props.data.oni.length > 0 ||
      props.data.soi.length > 0 ||
      props.data.pdo.length > 0 ||
      props.data.gistempMonthly.length > 0
    )
  })
</script>

<style scoped lang="scss">
  .climate-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;

    @media (max-width: 767.98px) {
      gap: 12px;
    }
  }

  .climate-dashboard__loading,
  .climate-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;

    @media (max-width: 767.98px) {
      min-height: 300px;
    }
  }

  .climate-dashboard__loading {
    padding: 24px;
  }

  .climate-dashboard__impact {
    padding: 12px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-left: 3px solid var(--art-primary, #5b8def);
    border-radius: var(--radius-md);
  }

  .climate-dashboard__impact-title {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary);
    margin-bottom: 8px;
  }

  .climate-dashboard__impact-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 6px 12px;

    @media (max-width: 767.98px) {
      grid-template-columns: 1fr;
    }
  }

  .climate-dashboard__impact-item {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
  }

  .climate-dashboard__impact-signal {
    font-weight: 600;
    color: var(--art-primary, #5b8def);
    min-width: 60px;
  }

  .climate-dashboard__impact-region {
    color: var(--text-secondary);
  }
</style>
