<template>
  <div class="ai-rec-shell">
    <!-- 当前因子状态 -->
    <div class="ai-rec-status glass-card">
      <h4 class="ai-rec-title">
        <i class="ri-links-line"></i>
        关联因子推荐
      </h4>
      <p class="ai-rec-subtitle">基于当前选中因子，推荐同类与互补因子</p>
      <div v-if="currentFactor" class="ai-rec-current">
        <span class="ai-rec-current-label">当前因子</span>
        <el-tag type="primary" size="large">{{ currentFactor.label }}</el-tag>
        <span class="ai-rec-current-cat">{{ currentFactor.category }}</span>
      </div>
      <div v-else class="ai-rec-empty">
        <i class="ri-information-line"></i>
        请先在全局参数条中选择一个因子
      </div>
    </div>

    <!-- 推荐结果 -->
    <template v-if="currentFactor">
      <!-- 同类因子 -->
      <div v-if="sameCategoryFactors.length > 0" class="ai-rec-section glass-card">
        <h5 class="ai-rec-section-title">
          <i class="ri-links-line"></i>
          同类因子推荐
          <span class="ai-rec-count">{{ sameCategoryFactors.length }}</span>
        </h5>
        <p class="ai-rec-section-desc"
          >与当前因子同属 {{ currentFactor.category }}，逻辑相似可互验</p
        >
        <div class="ai-rec-factor-grid">
          <div
            v-for="f in sameCategoryFactors"
            :key="f.value"
            class="ai-rec-factor-card"
            @click="applyFactor(f.value)"
          >
            <div class="ai-rec-factor-name">{{ f.label }}</div>
            <div class="ai-rec-factor-desc">{{ f.description }}</div>
            <el-tag v-if="f.implemented" type="success" size="small">已实现</el-tag>
            <el-tag v-else type="info" size="small">规划中</el-tag>
          </div>
        </div>
      </div>

      <!-- 互补因子 -->
      <div v-if="complementaryFactors.length > 0" class="ai-rec-section glass-card">
        <h5 class="ai-rec-section-title">
          <i class="ri-swap-line"></i>
          互补因子推荐
          <span class="ai-rec-count">{{ complementaryFactors.length }}</span>
        </h5>
        <p class="ai-rec-section-desc">不同类别因子，组合使用可分散风险、提升 ICIR</p>
        <div class="ai-rec-factor-grid">
          <div
            v-for="f in complementaryFactors"
            :key="f.value"
            class="ai-rec-factor-card"
            @click="applyFactor(f.value)"
          >
            <div class="ai-rec-factor-name">{{ f.label }}</div>
            <div class="ai-rec-factor-desc">{{ f.description }}</div>
            <el-tag type="warning" size="small">{{ f.category }}</el-tag>
          </div>
        </div>
      </div>

      <!-- 推荐策略模板 -->
      <div v-if="relatedTemplates.length > 0" class="ai-rec-section glass-card">
        <h5 class="ai-rec-section-title">
          <i class="ri-lightbulb-flash-line"></i>
          相关策略模板
          <span class="ai-rec-count">{{ relatedTemplates.length }}</span>
        </h5>
        <p class="ai-rec-section-desc">包含当前因子或同类因子的策略模板</p>
        <div class="ai-rec-tpl-grid">
          <div
            v-for="tpl in relatedTemplates"
            :key="tpl.id"
            class="ai-rec-tpl-card"
            @click="applyTemplate(tpl)"
          >
            <div class="ai-rec-tpl-header">
              <span class="ai-rec-tpl-name">{{ tpl.name }}</span>
              <el-tag :type="categoryTagType(tpl.category)" size="small">{{ tpl.category }}</el-tag>
            </div>
            <div class="ai-rec-tpl-desc">{{ tpl.description }}</div>
            <div class="ai-rec-tpl-factors">
              <el-tag
                v-for="ff in tpl.factors"
                :key="ff.factorName"
                size="small"
                :type="ff.factorName === currentFactor?.value ? 'primary' : 'info'"
              >
                {{ ff.factorName }}
                <span v-if="ff.direction === 'short'" class="ai-rec-dir-tag">空</span>
              </el-tag>
            </div>
          </div>
        </div>
      </div>

      <!-- 一键组合 -->
      <div class="ai-rec-action glass-card">
        <h5 class="ai-rec-section-title">
          <i class="ri-magic-line"></i>
          一键构建组合
        </h5>
        <p class="ai-rec-section-desc"> 将当前因子 + Top 2 互补因子自动构建多因子组合 </p>
        <el-button type="primary" :disabled="!canBuildCombo" @click="buildCombo">
          <i class="ri-node-tree"></i>
          构建组合并跳转
        </el-button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { factorCatalog, factorList } from '../composables/core/useFactorState'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { STRATEGY_TEMPLATES, type StrategyTemplate } from '../constants/strategy-templates'
  import type { FactorCatalogItem } from '@/api/quant/factor'

  defineOptions({ name: 'RecommendPanel' })

  // ── 当前因子 ────────────────────────────────────────────────────────────────
  const { state: globalParams, modeParams } = useGlobalParams()

  const currentFactor = computed<FactorCatalogItem | null>(() => {
    const name = globalParams.factorName
    if (!name) return null
    return factorCatalog.value.find((f) => f.value === name) ?? null
  })

  // ── 同类因子推荐 ────────────────────────────────────────────────────────────
  const sameCategoryFactors = computed(() => {
    if (!currentFactor.value) return []
    return factorList.value
      .filter(
        (f) =>
          f.category === currentFactor.value!.category && f.value !== currentFactor.value!.value
      )
      .slice(0, 6)
  })

  // ── 互补因子推荐 ────────────────────────────────────────────────────────────
  const COMPLEMENT_MAP: Record<string, string[]> = {
    动量类: ['波动类', '趋势类'],
    量价类: ['动量类', '趋势类'],
    波动类: ['动量类', '量价类'],
    趋势类: ['量价类', '波动类'],
    风险类: ['动量类', '量价类']
  }

  const complementaryFactors = computed(() => {
    if (!currentFactor.value) return []
    const targetCats = COMPLEMENT_MAP[currentFactor.value.category] ?? []
    if (targetCats.length === 0) return []
    // 每个互补类别取 2 个已实现因子
    const result: FactorCatalogItem[] = []
    for (const cat of targetCats) {
      const items = factorList.value.filter((f) => f.category === cat && f.implemented).slice(0, 2)
      result.push(...items)
    }
    return result.slice(0, 6)
  })

  // ── 相关策略模板 ────────────────────────────────────────────────────────────
  const relatedTemplates = computed(() => {
    if (!currentFactor.value) return []
    const name = currentFactor.value.value
    return STRATEGY_TEMPLATES.filter(
      (tpl) =>
        tpl.factors.some((f) => f.factorName === name) ||
        tpl.factors.some((f) => {
          const fItem = factorCatalog.value.find((c) => c.value === f.factorName)
          return fItem?.category === currentFactor.value!.category
        })
    ).slice(0, 4)
  })

  // ── 一键组合 ────────────────────────────────────────────────────────────────
  const canBuildCombo = computed(() => {
    if (!currentFactor.value) return false
    return complementaryFactors.value.length >= 1
  })

  function applyFactor(factorName: string) {
    globalParams.factorName = factorName
    globalParams.activeMode = 'single'
    ElMessage.success(`已切换到因子 ${factorName}`)
  }

  function applyTemplate(tpl: StrategyTemplate) {
    // 填充第一个因子的参数到全局
    if (tpl.factors.length > 0) {
      globalParams.factorName = tpl.factors[0].factorName
    }
    globalParams.period = tpl.params.period as '1d' | '1w'
    globalParams.count = tpl.params.count
    modeParams.single.forwardDays = tpl.params.forwardDays
    modeParams.single.quantiles = tpl.params.quantiles
    globalParams.neutralize = tpl.params.neutralize as 'none' | 'cap' | 'indu' | 'cap_indu'
    globalParams.activeMode = 'factorModel'
    ElMessage.success(`已应用策略模板「${tpl.name}」`)
  }

  function buildCombo() {
    if (!currentFactor.value) return
    // 跳转到因子组合模式，全局参数保持当前因子
    globalParams.activeMode = 'factorModel'
    ElMessage.success('已跳转到因子组合模式，请添加互补因子')
  }

  function categoryTagType(cat: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' {
    const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
      value: 'primary',
      momentum: 'danger',
      quality: 'success',
      volatility: 'warning',
      composite: 'info'
    }
    return map[cat] ?? 'info'
  }
</script>

<style lang="scss" scoped>
  @use '../factor-common';

  .ai-rec-shell {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 0 4px;
  }

  .ai-rec-status {
    padding: 16px;
  }

  .ai-rec-title {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 0 0 6px;
    font-size: 18px;
    font-weight: 800;
    color: var(--qa-text, var(--art-gray-900));
  }

  .ai-rec-subtitle {
    margin: 0 0 14px;
    font-size: 13px;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .ai-rec-current {
    display: flex;
    gap: 10px;
    align-items: center;
    padding: 12px 16px;
    background: rgb(59 130 246 / 6%);
    border: 1px solid rgb(59 130 246 / 12%);
    border-radius: var(--radius-lg);
  }

  .ai-rec-current-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .ai-rec-current-cat {
    font-size: 12px;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .ai-rec-empty {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 18px;
    font-size: 13px;
    color: var(--qa-text-sub, var(--art-gray-700));
    background: rgb(148 163 184 / 6%);
    border-radius: var(--radius-lg);
  }

  // ── 推荐区块 ─────────────────────────────────────────────────────────────────

  .ai-rec-section {
    padding: 16px;
  }

  .ai-rec-section-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 4px;
    font-size: 15px;
    font-weight: 700;
    color: var(--qa-text, var(--art-gray-900));
  }

  .ai-rec-section-desc {
    margin: 0 0 14px;
    font-size: 12px;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .ai-rec-count {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 20px;
    height: 20px;
    padding: 0 6px;
    font-size: 11px;
    font-weight: 700;
    color: var(--text-inverse);
    background: var(--chart-8);
    border-radius: var(--radius-lg);
  }

  // ── 因子卡片 ─────────────────────────────────────────────────────────────────

  .ai-rec-factor-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 10px;
  }

  .ai-rec-factor-card {
    padding: 12px;
    cursor: pointer;
    background: rgb(255 255 255 / 60%);
    border: 1px solid var(--qa-border, rgb(148 163 184 / 16%));
    border-radius: var(--radius-lg);
    transition: all 0.2s ease;

    &:hover {
      background: rgb(59 130 246 / 4%);
      border-color: rgb(59 130 246 / 36%);
      transform: translateY(-1px);
    }
  }

  .ai-rec-factor-name {
    margin-bottom: 4px;
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text, var(--art-gray-900));
  }

  .ai-rec-factor-desc {
    display: -webkit-box;
    margin-bottom: 8px;
    overflow: hidden;
    font-size: 11px;
    line-height: 1.4;
    color: var(--qa-text-sub, var(--art-gray-700));
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  // ── 策略模板卡片 ──────────────────────────────────────────────────────────────

  .ai-rec-tpl-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 10px;
  }

  .ai-rec-tpl-card {
    padding: 16px;
    cursor: pointer;
    background: rgb(255 255 255 / 60%);
    border: 1px solid var(--qa-border, rgb(148 163 184 / 16%));
    border-radius: var(--radius-lg);
    transition: all 0.2s ease;

    &:hover {
      background: rgb(99 102 241 / 4%);
      border-color: rgb(99 102 241 / 36%);
    }
  }

  .ai-rec-tpl-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6px;
  }

  .ai-rec-tpl-name {
    font-size: 14px;
    font-weight: 700;
    color: var(--qa-text, var(--art-gray-900));
  }

  .ai-rec-tpl-desc {
    margin-bottom: 10px;
    font-size: 12px;
    line-height: 1.4;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .ai-rec-tpl-factors {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .ai-rec-dir-tag {
    margin-left: 2px;
    font-size: 10px;
    opacity: 0.7;
  }

  // ── 一键组合 ─────────────────────────────────────────────────────────────────

  .ai-rec-action {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: flex-start;
    padding: 16px;
  }
</style>
