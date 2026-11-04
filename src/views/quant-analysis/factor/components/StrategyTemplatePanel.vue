<!-- ── StrategyTemplatePanel.vue ────────────────────────────────────────────
  策略模板市场（C1）
  内置 12 个经典因子策略模板，支持分类筛选、一键填充因子组合和参数
  ────────────────────────────────────────────────────────────────────────── -->
<template>
  <div class="fa-module">
    <!-- 顶部筛选 -->
    <div class="glass-card p-4 mb-4">
      <div class="flex items-center justify-between flex-wrap gap-3">
        <h3 class="fa-panel-title"> <i class="ri-lightbulb-flash-line"></i> 策略模板 </h3>
        <div class="flex items-center gap-3">
          <el-select
            v-model="filterCategory"
            size="default"
            style="width: 120px"
            clearable
            placeholder="策略类型"
          >
            <el-option
              v-for="cat in TEMPLATE_CATEGORIES"
              :key="cat.value"
              :label="cat.label"
              :value="cat.value"
            />
          </el-select>
          <el-select
            v-model="filterDifficulty"
            size="default"
            style="width: 100px"
            clearable
            placeholder="难度"
          >
            <el-option label="入门" value="beginner" />
            <el-option label="进阶" value="intermediate" />
            <el-option label="高级" value="advanced" />
          </el-select>
        </div>
      </div>
    </div>

    <!-- 模板卡片网格 -->
    <div class="stp-grid">
      <div
        v-for="tpl in filteredTemplates"
        :key="tpl.id"
        class="stp-card glass-card"
        @click="selectTemplate(tpl)"
      >
        <!-- 分类色带 -->
        <div class="stp-card__ribbon" :style="{ background: getCategoryColor(tpl.category) }"></div>

        <div class="stp-card__body">
          <!-- 头部：名称 + 标签 -->
          <div class="stp-card__header">
            <span class="stp-card__name">{{ tpl.name }}</span>
            <span
              class="stp-card__diff"
              :style="{ color: DIFFICULTY_LABELS[tpl.difficulty].color }"
            >
              {{ DIFFICULTY_LABELS[tpl.difficulty].label }}
            </span>
          </div>

          <!-- 描述 -->
          <p class="stp-card__desc">{{ tpl.description }}</p>

          <!-- 因子列表 -->
          <div class="stp-card__factors">
            <el-tag
              v-for="f in tpl.factors"
              :key="f.factorName"
              size="small"
              class="stp-factor-tag"
            >
              {{ f.factorName }}
              <span class="stp-factor-weight">{{ (f.weight * 100).toFixed(0) }}%</span>
              <span :class="f.direction === 'long' ? 'text-red-500' : 'text-green-500'">
                {{ f.direction === 'long' ? '多' : '空' }}
              </span>
            </el-tag>
          </div>

          <!-- 适用场景 -->
          <div class="stp-card__meta">
            <span class="stp-meta-label">适用:</span>
            <span>{{ tpl.suitableFor }}</span>
          </div>

          <!-- 操作 -->
          <div class="stp-card__actions">
            <el-button type="primary" size="small" @click.stop="applyTemplate(tpl)">
              <i class="ri-play-line"></i> 一键应用
            </el-button>
            <el-button
              v-if="canCreateStrategy"
              type="success"
              size="small"
              @click.stop="createStrategyFromTemplate(tpl)"
            >
              <i class="ri-code-box-line"></i> 生成策略
            </el-button>
            <el-button size="small" @click.stop="showDetail(tpl)">
              <i class="ri-eye-line"></i> 详情
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 详情弹窗 -->
    <el-dialog
      v-model="detailVisible"
      :title="detailTpl?.name"
      width="min(560px, calc(100vw - 32px))"
      append-to-body
    >
      <template v-if="detailTpl">
        <div class="stp-detail">
          <p class="stp-detail__desc">{{ detailTpl.description }}</p>

          <div class="stp-detail__section">
            <h4>策略逻辑</h4>
            <p>{{ detailTpl.logic }}</p>
          </div>

          <div class="stp-detail__section">
            <h4>因子组合</h4>
            <el-table :data="detailTpl.factors" size="small" border>
              <el-table-column prop="factorName" label="因子" />
              <el-table-column prop="weight" label="权重" width="80">
                <template #default="{ row }">{{ (row.weight * 100).toFixed(0) }}%</template>
              </el-table-column>
              <el-table-column prop="direction" label="方向" width="60">
                <template #default="{ row }">
                  <span :class="row.direction === 'long' ? 'text-red-500' : 'text-green-500'">
                    {{ row.direction === 'long' ? '多' : '空' }}
                  </span>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <div class="stp-detail__section">
            <h4>建议参数</h4>
            <div class="stp-detail__params">
              <span>周期: {{ detailTpl.params.period }}</span>
              <span>K线数: {{ detailTpl.params.count }}</span>
              <span>预测天数: {{ detailTpl.params.forwardDays }}</span>
              <span>分层数: {{ detailTpl.params.quantiles }}</span>
              <span>中性化: {{ neutralizeLabel(detailTpl.params.neutralize) }}</span>
            </div>
          </div>

          <div class="stp-detail__section">
            <h4>适用场景</h4>
            <p>{{ detailTpl.suitableFor }}</p>
          </div>

          <div class="stp-detail__section stp-detail__risk">
            <h4>⚠️ 风险提示</h4>
            <p>{{ detailTpl.riskNote }}</p>
          </div>
        </div>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button
          type="primary"
          @click="
            () => {
              applyTemplate(detailTpl!)
              detailVisible = false
            }
          "
          >一键应用</el-button
        >
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { useRouter } from 'vue-router'
  import { ElMessage } from '@/utils/element'
  import {
    STRATEGY_TEMPLATES,
    TEMPLATE_CATEGORIES,
    DIFFICULTY_LABELS,
    type StrategyTemplate
  } from '../constants/strategy-templates'
  import { NEUTRALIZE_OPTIONS } from '../constants/factor-ui'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useFactorComposition } from '../composables/analysis/useFactorComposition'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import { strategyApi } from '@/api/quant/strategy'
  import { useButtonPermission } from '@/composables/useButtonPermission'
  import { Colors } from '@/config/design-tokens'

  defineOptions({ name: 'StrategyTemplatePanel' })
  const router = useRouter()

  // 「生成策略」→ POST /api/strategy（后端挂 quant-analysis:strategy:add）
  const { hasPermission } = useButtonPermission()
  const canCreateStrategy = computed(() => hasPermission('quant-analysis:strategy:add'))

  const { state: globalState } = useGlobalParams()

  const filterCategory = ref<string>('')
  const filterDifficulty = ref<string>('')
  const detailVisible = ref(false)
  const detailTpl = ref<StrategyTemplate | null>(null)

  const filteredTemplates = computed(() => {
    let list = [...STRATEGY_TEMPLATES]
    if (filterCategory.value) {
      list = list.filter((t) => t.category === filterCategory.value)
    }
    if (filterDifficulty.value) {
      list = list.filter((t) => t.difficulty === filterDifficulty.value)
    }
    return list
  })

  function getCategoryColor(category: string): string {
    const found = TEMPLATE_CATEGORIES.find((c) => c.value === category)
    return found?.color ?? Colors.gray[500]
  }

  function neutralizeLabel(val: string): string {
    const found = NEUTRALIZE_OPTIONS.find((o) => o.value === val)
    return found?.label ?? val
  }

  function selectTemplate(tpl: StrategyTemplate) {
    detailTpl.value = tpl
    detailVisible.value = true
  }

  function showDetail(tpl: StrategyTemplate) {
    detailTpl.value = tpl
    detailVisible.value = true
  }

  function applyTemplate(tpl: StrategyTemplate) {
    // 应用因子参数
    globalState.factorName = tpl.factors[0]?.factorName ?? ''
    globalState.period = tpl.params.period as '1d' | '1w'
    globalState.count = tpl.params.count
    globalState.neutralize = tpl.params.neutralize as 'none' | 'cap' | 'indu' | 'cap_indu'

    // 多因子时填充加权合成面板（#6 #7 修复）
    if (tpl.factors.length > 1) {
      const { weightedFactors, schemeName, clearComposition } = useFactorComposition()
      clearComposition()
      schemeName.value = tpl.name
      for (const f of tpl.factors) {
        weightedFactors.value.push({
          factorName: f.factorName,
          label: f.factorName,
          weight: Math.round(f.weight * 100),
          category: tpl.category
        })
      }
      globalState.activeMode = 'composition'
    } else {
      globalState.activeMode = 'single'
    }

    ElMessage.success(
      `已应用策略模板「${tpl.name}」，因子: ${tpl.factors.map((f) => f.factorName).join(' + ')}`
    )
  }

  /** 从模板生成策略草稿，跳转到策略页面（P0-3 新增） */
  async function createStrategyFromTemplate(tpl: StrategyTemplate) {
    try {
      const factorNames = tpl.factors.map((f) => f.factorName).join(', ')
      const code = generateStubCode(tpl)
      // 创建策略草稿
      const newStrategy = await strategyApi.create({
        name: `模板: ${tpl.name}`,
        code: code,
        tags: ['from-factor', tpl.category]
      })
      // 广播事件
      quantEventBus.emit('factorToStrategy', {
        factorName: factorNames,
        factorExpression: code
      })
      ElMessage.success(`策略草稿「${newStrategy.name || tpl.name}」已创建`)
      await router.push({
        path: '/quant-analysis/strategy',
        query: { fromFactor: newStrategy.id }
      })
    } catch (error) {
      ElMessage.error('创建策略草稿失败: ' + (error instanceof Error ? error.message : '未知错误'))
    }
  }

  /** 生成策略模板桩代码 */
  function generateStubCode(tpl: StrategyTemplate): string {
    const factorExprs = tpl.factors
      .map(
        (f) =>
          `    # ${f.factorName} (权重: ${(f.weight * 100).toFixed(0)}%, 方向: ${f.direction === 'long' ? '做多' : '做空'})`
      )
      .join('\n')
    return `# -*- coding: utf-8 -*-
# 策略: ${tpl.name}
# 来源: 因子分析策略模板

class ${tpl.name.replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '_')}Strategy:
    """
    ${tpl.description}
    适用场景: ${tpl.suitableFor}
    """

    # 因子组合
    factors = [
${factorExprs}
    ]

    # 策略参数
    period = "${tpl.params.period}"
    count = ${tpl.params.count}
    forward_days = ${tpl.params.forwardDays}
    quantiles = ${tpl.params.quantiles}
    neutralize = "${tpl.params.neutralize}"

    def on_data(self, data):
        """策略逻辑入口 - 请根据实际需求实现"""
        pass
`
  }
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .stp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
  }

  .stp-card {
    position: relative;
    overflow: hidden;
    cursor: pointer;
    transition:
      transform 0.15s ease,
      box-shadow 0.15s ease;

    &:hover {
      box-shadow: var(--shadow-md);
      transform: translateY(-2px);
    }
  }

  .stp-card__ribbon {
    position: absolute;
    top: 0;
    left: 0;
    width: 4px;
    height: 100%;
    border-radius: var(--radius-xs) 0 0 var(--radius-xs);
  }

  .stp-card__body {
    padding: 16px;
  }

  .stp-card__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }

  .stp-card__name {
    font-size: 15px;
    font-weight: 700;
  }

  .stp-card__diff {
    font-size: 12px;
    font-weight: 600;
  }

  .stp-card__desc {
    margin: 0 0 10px;
    font-size: 13px;
    line-height: 1.5;
    color: var(--art-gray-600);
  }

  .stp-card__factors {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 10px;
  }

  .stp-factor-tag {
    font-size: 12px;
  }

  .stp-factor-weight {
    margin-left: 4px;
    font-weight: 700;
    color: var(--el-color-primary);
  }

  .stp-card__meta {
    margin-bottom: 12px;
    font-size: 12px;
    color: var(--art-gray-500);
  }

  .stp-meta-label {
    margin-right: 4px;
    font-weight: 600;
  }

  .stp-card__actions {
    display: flex;
    gap: 8px;
  }

  /* 详情弹窗 */
  .stp-detail {
    line-height: 1.7;
  }

  .stp-detail__desc {
    margin-bottom: 16px;
    color: var(--art-gray-600);
  }

  .stp-detail__section {
    margin-bottom: 16px;

    h4 {
      margin-bottom: 6px;
      font-size: 13px;
      font-weight: 700;
      color: var(--art-gray-700);
    }

    p {
      margin: 0;
      font-size: 13px;
      color: var(--art-gray-600);
    }
  }

  .stp-detail__params {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    font-size: 13px;
    color: var(--art-gray-600);
  }

  .stp-detail__risk {
    padding: 12px;
    background: rgb(239 68 68 / 5%);
    border: 1px solid rgb(239 68 68 / 10%);
    border-radius: 8px;

    h4 {
      color: var(--art-error);
    }
  }
</style>
