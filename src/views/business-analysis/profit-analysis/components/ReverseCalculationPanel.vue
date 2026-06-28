<!-- 目标利润反算面板 - 支持多变量优化 -->
<template>
  <div class="reverse-panel">
    <!-- 标题 -->
    <div class="panel-header">
      <i class="ri-calculator-line"></i>
      <span>目标利润反算</span>
      <el-tag type="info" size="small">{{ isAgentMode ? '多变量优化' : '数值求解' }}</el-tag>
    </div>

    <!-- 反算模式选择 -->
    <div class="mode-selector">
      <el-radio-group v-model="reverseMode" size="large">
        <el-radio-button value="netProfit">目标净利润</el-radio-button>
        <el-radio-button value="profitRate">目标净利率</el-radio-button>
        <el-radio-button value="fundProfitRate">目标资金利润率</el-radio-button>
      </el-radio-group>
    </div>

    <!-- 目标值输入 -->
    <div class="target-input">
      <el-form-item v-if="reverseMode === 'netProfit'" label="目标净利润（元）" required>
        <el-input-number
          v-model="targetNetProfit"
          :precision="2"
          :controls="false"
          :min="0"
          class="w-full"
          placeholder="请输入目标净利润"
          size="large"
        >
          <template #prefix>
            <i class="ri-money-cny-circle-line"></i>
          </template>
        </el-input-number>
      </el-form-item>

      <el-form-item v-if="reverseMode === 'profitRate'" label="目标净利率（%）" required>
        <el-input-number
          v-model="targetProfitRate"
          :precision="2"
          :controls="false"
          :min="0"
          :max="100"
          class="w-full"
          placeholder="请输入目标净利率"
          size="large"
        >
          <template #prefix>
            <i class="ri-percent-line"></i>
          </template>
        </el-input-number>
      </el-form-item>

      <el-form-item
        v-if="reverseMode === 'fundProfitRate'"
        label="目标资金利润率（年化%）"
        required
      >
        <el-input-number
          v-model="targetFundProfitRate"
          :precision="2"
          :controls="false"
          :min="0"
          class="w-full"
          placeholder="请输入目标资金利润率"
          size="large"
        >
          <template #prefix>
            <i class="ri-funds-line"></i>
          </template>
        </el-input-number>
      </el-form-item>
    </div>

    <!-- 代理模式：变量选择 -->
    <div v-if="isAgentMode" class="variable-selector">
      <div class="selector-header">
        <i class="ri-list-check-2"></i>
        <span>选择要反算的收费项</span>
        <el-tooltip
          content="可选择是否使用面板中的服务费率；其他收费项仍按扣除服务费收益后的目标反算"
          placement="top"
        >
          <i class="ri-question-line help-icon"></i>
        </el-tooltip>
      </div>

      <div class="variable-options">
        <el-checkbox-group v-model="selectedVariables">
          <div class="variable-item">
            <el-checkbox value="clientServiceFeeRate">
              <div class="variable-label">
                <span class="label-text">客户服务费率</span>
                <el-tag size="small" type="info">参与计算</el-tag>
              </div>
              <div class="variable-desc"
                >勾选时使用下方设定费率；不勾选时沿用当前记录中的服务费率</div
              >
            </el-checkbox>
          </div>

          <div class="variable-item">
            <el-checkbox value="clientWarehouseUnitPrice">
              <div class="variable-label">
                <span class="label-text">客户仓储单价</span>
                <el-tag size="small">按天</el-tag>
              </div>
              <div class="variable-desc">元/吨/天，基于实际成本加价</div>
            </el-checkbox>
          </div>

          <div class="variable-item">
            <el-checkbox value="clientInOutFee">
              <div class="variable-label">
                <span class="label-text">客户出入库费</span>
                <el-tag size="small">按次</el-tag>
              </div>
              <div class="variable-desc">元/吨，基于实际成本加价</div>
            </el-checkbox>
          </div>

          <div class="variable-item">
            <el-checkbox value="clientOtherFees">
              <div class="variable-label">
                <span class="label-text">客户其他费用</span>
                <el-tag size="small">按次</el-tag>
              </div>
              <div class="variable-desc">
                元，向客户收取的其他费用总额
                <el-tooltip placement="top" effect="light">
                  <template #content>
                    <div style="max-width: 300px; line-height: 1.6">
                      <div style="font-weight: 600; margin-bottom: 8px">包含以下费用：</div>
                      <div>• 银行费用（电汇费、手续费等）</div>
                      <div>• 清关费用（报关费、商检费等）</div>
                      <div>• 滞纳金（如有）</div>
                      <div style="margin-top: 8px; color: #909399">
                        收益 = 客户其他费用 - 实际成本
                      </div>
                    </div>
                  </template>
                  <i
                    class="ri-question-line"
                    style="margin-left: 4px; cursor: help; color: var(--el-color-info)"
                  ></i>
                </el-tooltip>
              </div>
            </el-checkbox>
          </div>
        </el-checkbox-group>
      </div>

      <!-- 多变量提示 -->
      <el-alert
        v-if="selectedVariables.length > 1"
        type="info"
        :closable="false"
        show-icon
        class="multi-variable-tip"
      >
        <template #title>
          已选择 {{ selectedVariables.length }} 个变量，将使用坐标下降法进行综合优化
        </template>
      </el-alert>
    </div>

    <!-- 约束条件（可选） -->
    <el-collapse v-model="activeCollapse" class="constraints-collapse">
      <el-collapse-item name="constraints">
        <template #title>
          <div class="collapse-title">
            <i class="ri-settings-3-line"></i>
            <span>约束条件（可选）</span>
          </div>
        </template>

        <div class="constraints-content">
          <!-- 自营模式约束 -->
          <template v-if="!isAgentMode">
            <el-form-item label="销售单价范围（元/吨）">
              <div class="range-input">
                <el-input-number
                  v-model="constraints.salesPrice.min"
                  :precision="2"
                  placeholder="最小值"
                  size="default"
                />
                <span>~</span>
                <el-input-number
                  v-model="constraints.salesPrice.max"
                  :precision="2"
                  placeholder="最大值"
                  size="default"
                />
              </div>
            </el-form-item>
          </template>

          <!-- 代理模式约束 -->
          <template v-else>
            <el-alert
              type="info"
              :closable="false"
              show-icon
              class="multi-variable-tip"
              style="margin-bottom: 16px"
            >
              <template #title>
                服务费率不作为反算变量；勾选时使用面板设定值，不勾选时沿用当前记录值，其他收费项按扣除服务费收益后的目标反算
              </template>
            </el-alert>

            <el-form-item
              v-if="selectedVariables.includes('clientServiceFeeRate')"
              label="客户服务费率（%）"
            >
              <div class="range-input">
                <el-input-number
                  v-model="constraints.clientServiceFeeRate.min"
                  :precision="2"
                  :min="0"
                  :max="50"
                  placeholder="使用费率"
                  size="default"
                />
              </div>
            </el-form-item>

            <el-form-item label="客户仓储单价范围（元/吨/天）">
              <div class="range-input">
                <el-input-number
                  v-model="constraints.clientWarehouseUnitPrice.min"
                  :precision="2"
                  :min="0"
                  placeholder="最小值"
                  size="default"
                />
                <span>~</span>
                <el-input-number
                  v-model="constraints.clientWarehouseUnitPrice.max"
                  :precision="2"
                  :min="0"
                  placeholder="最大值"
                  size="default"
                />
              </div>
            </el-form-item>

            <el-form-item
              v-if="selectedVariables.includes('clientInOutFee')"
              label="客户出入库费范围（元/吨）"
            >
              <div class="range-input">
                <el-input-number
                  v-model="constraints.clientInOutFee.min"
                  :precision="2"
                  :min="0"
                  placeholder="最小值"
                  size="default"
                />
                <span>~</span>
                <el-input-number
                  v-model="constraints.clientInOutFee.max"
                  :precision="2"
                  :min="0"
                  placeholder="最大值"
                  size="default"
                />
              </div>
            </el-form-item>

            <el-form-item
              v-if="selectedVariables.includes('clientOtherFees')"
              label="客户其他费用范围（元）"
            >
              <template #label>
                <span>客户其他费用范围（元）</span>
                <el-tooltip placement="top" effect="light">
                  <template #content>
                    <div style="max-width: 300px; line-height: 1.6">
                      <div style="font-weight: 600; margin-bottom: 8px">包含以下费用：</div>
                      <div>• 银行费用：电汇费、手续费等</div>
                      <div>• 清关费用：报关费、商检费等</div>
                      <div>• 滞纳金：如有延期产生的费用</div>
                      <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #eee">
                        <div style="color: #67c23a">收益计算：</div>
                        <div style="color: #909399; font-size: 12px">
                          客户其他费用 - (银行费用成本 + 清关费用成本)
                        </div>
                      </div>
                    </div>
                  </template>
                  <i
                    class="ri-question-line"
                    style="margin-left: 4px; cursor: help; color: var(--el-color-info)"
                  ></i>
                </el-tooltip>
              </template>
              <div class="range-input">
                <el-input-number
                  v-model="constraints.clientOtherFees.min"
                  :precision="2"
                  :min="0"
                  placeholder="最小值"
                  size="default"
                />
                <span>~</span>
                <el-input-number
                  v-model="constraints.clientOtherFees.max"
                  :precision="2"
                  :min="0"
                  placeholder="最大值"
                  size="default"
                />
              </div>
            </el-form-item>

            <el-divider />

            <el-form-item label="总收益约束">
              <el-checkbox v-model="constraints.totalRevenue.enabled"> 总收益不能为负 </el-checkbox>
            </el-form-item>
          </template>
        </div>
      </el-collapse-item>
    </el-collapse>

    <!-- 计算按钮 -->
    <div class="action-buttons">
      <el-button
        type="primary"
        size="large"
        :loading="calculating"
        :disabled="!canCalculate"
        class="calculate-btn"
        @click="handleCalculate"
      >
        <i class="ri-calculator-line"></i>
        {{ calculating ? '计算中...' : '开始反算' }}
      </el-button>
    </div>

    <!-- 结果展示 -->
    <ReverseResult
      :result="result"
      :is-multi-variable="isMultiVariable"
      :is-agent-mode="isAgentMode"
      :reverse-mode="reverseMode"
      :targets="{
        netProfit: targetNetProfit ?? 0,
        profitRate: targetProfitRate ?? 0,
        fundProfitRate: targetFundProfitRate ?? 0
      }"
      :format-number="formatNumber"
      :get-status-type="getStatusType as any"
      :get-status-text="getStatusText as any"
      :get-check-icon="getCheckIcon"
      :single-variable-label="getSingleVariableLabel"
      :single-variable-value="getSingleVariableValue"
      :single-variable-unit="getSingleVariableUnit"
      :get-value-class="getValueClass"
      @apply="handleApply(emit)"
      @reset="handleReset"
    />
  </div>
</template>

<script setup lang="ts">
  import { useReverseCalculationState } from '../composables/useReverseCalculationState'
  import { useReverseCalculationFormatters } from '../composables/useReverseCalculationFormatters'
  import { useReverseCalculation } from '../composables/useReverseCalculation'
  import type { ProfitFormData } from '../utils/types'
  import ReverseResult from './ReverseResult.vue'

  const props = defineProps<{
    formData: Partial<ProfitFormData>
  }>()

  const emit = defineEmits(['apply'])

  // --- 状态层 ---
  const state = useReverseCalculationState(() => props.formData)

  // --- 计算层 ---
  const calc = useReverseCalculation({
    formData: () => props.formData,
    reverseMode: () => state.reverseMode.value,
    targetNetProfit: () => state.targetNetProfit.value,
    targetProfitRate: () => state.targetProfitRate.value,
    targetFundProfitRate: () => state.targetFundProfitRate.value,
    isAgentMode: () => state.isAgentMode.value,
    isMultiVariable: () => state.isMultiVariable.value,
    selectedVariables: () => state.selectedVariables.value,
    constraints: () => state.constraints.value as Record<string, unknown>
  })

  // --- 格式化层 ---
  const formatters = useReverseCalculationFormatters({
    isAgentMode: () => state.isAgentMode.value,
    selectedVariables: () => state.selectedVariables.value,
    result: () => calc.result.value
  })

  // --- 模板可见变量（解构 ref，script setup 自动暴露） ---
  const {
    reverseMode,
    targetNetProfit,
    targetProfitRate,
    targetFundProfitRate,
    activeCollapse,
    selectedVariables,
    constraints,
    isAgentMode,
    isMultiVariable,
    canCalculate
  } = state

  const { calculating, result, handleCalculate, handleApply, handleReset } = calc

  const {
    formatNumber,
    getStatusType,
    getStatusText,
    getCheckIcon,
    getSingleVariableLabel,
    getSingleVariableValue,
    getSingleVariableUnit,
    getValueClass
  } = formatters
</script>

<style scoped lang="scss">
  .reverse-panel {
    padding: 24px;
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  }

  .panel-header {
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 20px;
    font-weight: 600;
    margin-bottom: 24px;
    color: var(--el-text-color-primary);

    i {
      font-size: 28px;
      color: var(--el-color-primary);
    }
  }

  .mode-selector {
    margin-bottom: 24px;

    :deep(.el-radio-group) {
      width: 100%;
      display: flex;

      .el-radio-button {
        flex: 1;

        .el-radio-button__inner {
          width: 100%;
          font-weight: 500;
        }
      }
    }
  }

  .target-input {
    margin-bottom: 24px;

    :deep(.el-input-number) {
      width: 100%;

      .el-input__inner {
        text-align: left;
        font-size: 16px;
        font-weight: 500;
      }

      .el-input__prefix {
        font-size: 18px;
        color: var(--el-color-primary);
      }
    }
  }

  // 变量选择器
  .variable-selector {
    margin-bottom: 24px;
    padding: 20px;
    background: linear-gradient(135deg, #f5f7fa 0%, #e8eef5 100%);
    border-radius: 12px;
    border: 2px solid var(--el-border-color-light);

    .selector-header {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 16px;
      font-weight: 600;
      margin-bottom: 16px;
      color: var(--el-text-color-primary);

      i {
        font-size: 20px;
        color: var(--el-color-primary);
      }

      .help-icon {
        margin-left: auto;
        font-size: 18px;
        color: var(--el-text-color-secondary);
        cursor: help;

        &:hover {
          color: var(--el-color-primary);
        }
      }
    }

    .variable-options {
      :deep(.el-checkbox-group) {
        width: 100%;
        display: flex;
        flex-direction: column;
        gap: 12px;
      }

      .variable-item {
        padding: 16px;
        background: white;
        border-radius: 8px;
        border: 2px solid var(--el-border-color);
        transition: all 0.3s;

        &:hover {
          border-color: var(--el-color-primary-light-5);
          box-shadow: 0 2px 8px rgba(64, 158, 255, 0.1);
        }

        :deep(.el-checkbox) {
          width: 100%;
          height: auto;

          .el-checkbox__label {
            width: 100%;
            padding-left: 12px;
          }

          &.is-checked {
            .variable-item {
              border-color: var(--el-color-primary);
              background: var(--el-color-primary-light-9);
            }
          }
        }

        .variable-label {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 4px;

          .label-text {
            font-size: 15px;
            font-weight: 600;
            color: var(--el-text-color-primary);
          }
        }

        .variable-desc {
          font-size: 13px;
          color: var(--el-text-color-secondary);
          line-height: 1.5;
        }
      }
    }

    .multi-variable-tip {
      margin-top: 16px;
    }
  }

  // 约束条件
  .constraints-collapse {
    margin-bottom: 24px;
    border: 1px solid var(--el-border-color);
    border-radius: 8px;

    :deep(.el-collapse-item__header) {
      padding: 0 16px;
      height: 48px;
      font-weight: 500;
    }

    :deep(.el-collapse-item__content) {
      padding: 0 16px 16px;
    }

    .collapse-title {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 500;

      i {
        font-size: 18px;
        color: var(--el-color-primary);
      }
    }

    .constraints-content {
      padding-top: 16px;

      .el-form-item {
        margin-bottom: 16px;
      }
    }

    .range-input {
      display: flex;
      align-items: center;
      gap: 12px;

      .el-input-number {
        flex: 1;
      }

      span {
        color: var(--el-text-color-secondary);
        font-weight: 500;
      }
    }
  }

  // 操作按钮
  .action-buttons {
    text-align: center;
    margin-bottom: 24px;

    .calculate-btn {
      min-width: 200px;
      height: 52px;
      font-size: 16px;
      font-weight: 600;
      border-radius: 26px;
      box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
      transition: all 0.3s;

      &:hover:not(:disabled) {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(64, 158, 255, 0.4);
      }

      &:active:not(:disabled) {
        transform: translateY(0);
      }

      i {
        margin-right: 8px;
        font-size: 18px;
      }
    }
  }

  // 结果区域
</style>
