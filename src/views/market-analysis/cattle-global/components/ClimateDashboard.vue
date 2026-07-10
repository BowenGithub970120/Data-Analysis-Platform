<!--
  ClimateDashboard — 气候 5 段仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + CLIMATE_CHAIN_SECTIONS 配置。
  impact 插槽：渲染"影响传导速查卡"（气候对牧业的影响）。
  Monitor 段 defaultOpen=false（既有行为）。

  重构后 5 段（A/B/C/D/E）由配置数组声明，新增/删除/重排只改 1 个常量。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="CLIMATE_CHAIN_SECTIONS"
    :skeleton-rows="5"
    empty-title="暂无气候数据"
    empty-description="气候聚合数据暂不可用"
    @retry="$emit('retry')"
  >
    <!-- 影响传导速查卡 — 透过 #impact 插槽注入（BaseDashboard 在 sections 之前渲染） -->
    <template #impact>
      <div class="cgv2-climate-impact">
        <div class="cgv2-climate-impact__title">气候信号 → 牧区影响 速查</div>
        <div class="cgv2-climate-impact__grid">
          <div class="cgv2-climate-impact__item">
            <span class="cgv2-climate-impact__signal">ENSO</span>
            <span class="cgv2-climate-impact__region">巴西南部 / 阿根廷 / 澳洲东部</span>
          </div>
          <div class="cgv2-climate-impact__item">
            <span class="cgv2-climate-impact__signal">IOD</span>
            <span class="cgv2-climate-impact__region">澳洲全境 / 东非</span>
          </div>
          <div class="cgv2-climate-impact__item">
            <span class="cgv2-climate-impact__signal">PDO</span>
            <span class="cgv2-climate-impact__region">ENSO 放大/衰减</span>
          </div>
          <div class="cgv2-climate-impact__item">
            <span class="cgv2-climate-impact__signal">NAO / AO / AAO</span>
            <span class="cgv2-climate-impact__region">美国 / 欧洲 / 阿根廷</span>
          </div>
        </div>
      </div>
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard — 气候 5 段仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + CLIMATE_CHAIN_SECTIONS 接管。
   * 影响传导速查卡 透过 #impact 插槽注入。
   * 5 段默认状态：enso/amplifier/regional/background=展开，monitor=折叠。
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import { CLIMATE_CHAIN_SECTIONS } from './dashboard/chain-sections'

  defineOptions({ name: 'ClimateDashboard' })

  defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .cgv2-climate-impact {
    padding: 12px 16px;
    margin-bottom: 4px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .cgv2-climate-impact__title {
    margin-bottom: 8px;
    font-size: 14px;
    font-weight: 600;
    color: var(--primary-text);
  }

  .cgv2-climate-impact__grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 8px 16px;
  }

  .cgv2-climate-impact__item {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 13px;
  }

  .cgv2-climate-impact__signal {
    flex-shrink: 0;
    font-weight: 600;
    color: var(--primary);
  }

  .cgv2-climate-impact__region {
    color: var(--regular-text);
  }
</style>
