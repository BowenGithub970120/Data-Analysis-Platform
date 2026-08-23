<template>
  <div v-if="result" class="result-section">
    <div v-if="result.success" class="result-success">
      <div class="result-header">
        <i class="ri-checkbox-circle-line"></i>
        <span>反算成功</span>
        <el-tag :type="getStatusType(result.status) as any" size="small">{{
          getStatusText(result.status)
        }}</el-tag>
      </div>

      <div v-if="!isMultiVariable" class="result-main">
        <div class="result-price">
          <div class="price-label">{{ singleVariableLabel }}</div>
          <div class="price-value"
            >{{ formatNumber(singleVariableValue) }} {{ singleVariableUnit }}</div
          >
        </div>
      </div>

      <div v-else class="result-multi">
        <div class="multi-header">
          <i class="ri-trophy-line"></i>
          <span>建议收费方案</span>
        </div>
        <div class="multi-grid">
          <div v-if="result.calculatedClientServiceFeeRate !== undefined" class="multi-item">
            <div class="item-icon"><i class="ri-percent-line"></i></div>
            <div class="item-content">
              <div class="item-label">客户服务费率</div>
              <div class="item-value"
                >{{ formatNumber(result.calculatedClientServiceFeeRate) }}%</div
              >
              <div class="item-desc">年化费率</div>
            </div>
          </div>
          <div v-if="result.calculatedClientWarehouseUnitPrice !== undefined" class="multi-item">
            <div class="item-icon"><i class="ri-building-2-line"></i></div>
            <div class="item-content">
              <div class="item-label">客户仓储单价</div>
              <div class="item-value">{{
                formatNumber(result.calculatedClientWarehouseUnitPrice)
              }}</div>
              <div class="item-desc">元/吨/天</div>
            </div>
          </div>
          <div v-if="result.calculatedClientInOutFee !== undefined" class="multi-item">
            <div class="item-icon"><i class="ri-truck-line"></i></div>
            <div class="item-content">
              <div class="item-label">客户出入库费</div>
              <div class="item-value">{{ formatNumber(result.calculatedClientInOutFee) }}</div>
              <div class="item-desc">元/吨</div>
            </div>
          </div>
          <div v-if="result.calculatedClientOtherFees !== undefined" class="multi-item">
            <div class="item-icon"><i class="ri-file-list-3-line"></i></div>
            <div class="item-content">
              <div class="item-label">客户其他费用</div>
              <div class="item-value">{{ formatNumber(result.calculatedClientOtherFees) }}</div>
              <div class="item-desc">元</div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="isAgentMode && result.verification" class="revenue-details">
        <div class="details-header">
          <i class="ri-money-cny-box-line"></i>
          <span>收益明细</span>
        </div>
        <div class="details-grid">
          <div class="detail-card">
            <div class="card-icon service-fee"><i class="ri-service-line"></i></div>
            <div class="card-content">
              <div class="card-label">服务费收益</div>
              <div class="card-value">{{
                formatNumber(result.verification.clientServiceFeeRevenue)
              }}</div>
              <div class="card-unit">元</div>
            </div>
          </div>
          <div class="detail-card">
            <div class="card-icon warehouse"><i class="ri-building-2-line"></i></div>
            <div class="card-content">
              <div class="card-label">仓储费收益</div>
              <div class="card-value">{{
                formatNumber(result.verification.warehouseFeesRevenue)
              }}</div>
              <div class="card-unit">元</div>
            </div>
          </div>
          <div class="detail-card">
            <div class="card-icon other"><i class="ri-file-list-line"></i></div>
            <div class="card-content">
              <div class="card-label">其他费收益</div>
              <div class="card-value">{{ formatNumber(result.verification.otherFeesRevenue) }}</div>
              <div class="card-unit">元</div>
            </div>
          </div>
          <div class="detail-card">
            <div class="card-icon exchange"><i class="ri-exchange-dollar-line"></i></div>
            <div class="card-content">
              <div class="card-label">汇率优惠</div>
              <div class="card-value">{{
                formatNumber(result.verification.exchangeRateBenefit)
              }}</div>
              <div class="card-unit">元</div>
            </div>
          </div>
          <div class="detail-card total">
            <div class="card-icon"><i class="ri-funds-box-line"></i></div>
            <div class="card-content">
              <div class="card-label">总收益</div>
              <div class="card-value">{{ formatNumber(result.verification.totalRevenue) }}</div>
              <div class="card-unit">元</div>
            </div>
          </div>
        </div>
      </div>

      <div class="result-details">
        <div class="details-title">
          <i class="ri-check-double-line"></i>
          <span>验证结果</span>
        </div>
        <div class="detail-item">
          <span>净利润：</span>
          <strong
            :class="
              getValueClass(
                result.verification?.netProfit ?? 0,
                targets.netProfit,
                reverseMode === 'netProfit'
              )
            "
          >
            {{ formatNumber(result.verification?.netProfit ?? 0) }} 元
          </strong>
        </div>
        <div class="detail-item">
          <span>净利率：</span>
          <strong
            :class="
              getValueClass(
                result.verification?.profitRate ?? 0,
                targets.profitRate,
                reverseMode === 'profitRate'
              )
            "
          >
            {{ formatNumber(result.verification?.profitRate ?? 0) }}%
          </strong>
        </div>
        <div class="detail-item">
          <span>资金利润率：</span>
          <strong
            :class="
              getValueClass(
                result.verification?.fundProfitRate ?? 0,
                targets.fundProfitRate,
                reverseMode === 'fundProfitRate'
              )
            "
          >
            {{ formatNumber(result.verification?.fundProfitRate ?? 0) }}%
          </strong>
        </div>
        <div class="detail-item">
          <span>单吨利润：</span>
          <strong>{{ formatNumber(result.verification?.profitPerTon ?? 0) }} 元/吨</strong>
        </div>
        <div class="detail-item">
          <span>迭代次数：</span>
          <strong
            >{{ result.solverInfo?.iterations ?? 0 }} {{ isMultiVariable ? '轮' : '次' }}</strong
          >
        </div>
        <div class="detail-item">
          <span>计算耗时：</span>
          <strong
            >{{
              result.solverInfo?.elapsedTime ? result.solverInfo.elapsedTime.toFixed(2) : '0'
            }}
            ms</strong
          >
        </div>
        <div v-if="result.phaseTimings" class="detail-item detail-item--timings">
          <span>阶段耗时：</span>
          <strong>
            建模 {{ result.phaseTimings.setup?.toFixed(1) || '0.0' }} ms · 搜索
            {{
              (result.phaseTimings.search ?? result.phaseTimings.mainOptimization)?.toFixed(1) ||
              '0.0'
            }}
            ms · 验证 {{ result.phaseTimings.verification?.toFixed(1) || '0.0' }} ms · 约束
            {{ result.phaseTimings.constraints?.toFixed(1) || '0.0' }} ms
            <template v-if="result.phaseTimings.multipleOptima !== undefined">
              · 多解 {{ result.phaseTimings.multipleOptima.toFixed(1) }} ms
            </template>
          </strong>
        </div>
      </div>

      <div v-if="result.multipleOptima && result.multipleOptima.length > 1" class="multiple-optima">
        <div class="optima-header">
          <i class="ri-list-check-2"></i>
          <span>备选方案（共 {{ result.multipleOptima.length }} 个）</span>
        </div>
        <div
          v-for="(opt, idx) in result.multipleOptima"
          :key="idx"
          class="optima-item"
          :class="{ 'optima-recommended': idx === 0 }"
        >
          <div class="optima-badge">
            <i :class="idx === 0 ? 'ri-star-fill' : 'ri-bookmark-line'"></i>
            <span>{{ idx === 0 ? '推荐' : '方案' + (idx + 1) }}</span>
          </div>
          <div class="optima-values">
            <span v-if="opt.values.clientServiceFeeRate !== undefined"
              >服务费率 {{ formatNumber(opt.values.clientServiceFeeRate) }}%</span
            >
            <span v-if="opt.values.clientWarehouseUnitPrice !== undefined"
              >仓储单价 {{ formatNumber(opt.values.clientWarehouseUnitPrice) }} 元/吨/天</span
            >
            <span v-if="opt.values.clientInOutFee !== undefined"
              >出入库费 {{ formatNumber(opt.values.clientInOutFee) }} 元/吨</span
            >
            <span v-if="opt.values.clientOtherFees !== undefined"
              >其他费用 {{ formatNumber(opt.values.clientOtherFees) }} 元</span
            >
          </div>
          <div class="optima-metrics">
            <span>净利率 {{ formatNumber(opt.verification?.profitRate) }}%</span>
            <span>净利润 {{ formatNumber(opt.verification?.netProfit) }} 元</span>
            <span class="optima-priority">优先度 {{ (opt.dominance * 100).toFixed(1) }}%</span>
          </div>
        </div>
      </div>

      <div
        v-if="result.constraintChecks && result.constraintChecks.length > 0"
        class="constraints-check"
      >
        <div class="check-title">
          <i class="ri-shield-check-line"></i>
          <span>约束检查</span>
        </div>
        <div v-for="(check, index) in result.constraintChecks" :key="index" class="check-item">
          <i :class="getCheckIcon(check.status)"></i>
          <span>{{ check.message }}</span>
        </div>
      </div>

      <div class="result-actions">
        <el-button type="primary" size="large" @click="$emit('apply')">
          <i class="ri-check-line"></i>准备应用
        </el-button>
        <el-button size="large" @click="$emit('reset')">
          <i class="ri-refresh-line"></i>重新计算
        </el-button>
      </div>
    </div>

    <div v-else class="result-error">
      <div class="result-header">
        <i class="ri-error-warning-line"></i>
        <span>反算失败</span>
        <el-tag type="danger" size="small">{{ getStatusText(result.status) }}</el-tag>
      </div>
      <div class="error-message">
        <i class="ri-information-line"></i>
        <span>{{ result.message }}</span>
      </div>
      <div class="error-actions">
        <el-button type="primary" @click="$emit('reset')">
          <i class="ri-refresh-line"></i>重新尝试
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface ReverseResult {
    success?: boolean
    status?: string
    message?: string
    calculatedClientServiceFeeRate?: number
    calculatedClientWarehouseUnitPrice?: number
    calculatedClientInOutFee?: number
    calculatedClientOtherFees?: number
    verification?: Record<string, number>
    solverInfo?: { iterations?: number; elapsedTime?: number }
    phaseTimings?: Record<string, number>
    multipleOptima?: Array<{
      values: Record<string, number>
      verification?: Record<string, number>
      dominance: number
    }>
    constraintChecks?: Array<{ status: string; message: string }>
  }

  interface Targets {
    netProfit: number
    profitRate: number
    fundProfitRate: number
  }

  defineProps<{
    result: ReverseResult | null
    isMultiVariable: boolean
    isAgentMode: boolean
    reverseMode: string
    targets: Targets
    formatNumber: (v: number | undefined) => string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getStatusType: (status: any) => string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getStatusText: (status: any) => string
    getCheckIcon: (status: string) => string
    singleVariableLabel: string
    singleVariableValue: number
    singleVariableUnit: string
    getValueClass: (value: number, target: number, isTarget: boolean) => string
  }>()

  defineEmits<{
    (e: 'apply'): void
    (e: 'reset'): void
  }>()
</script>

<style scoped lang="scss">
  .result-section {
    margin-top: 32px;
    animation: fadeIn 0.5s ease-in-out;

    @keyframes fadeIn {
      from {
        opacity: 0;
        transform: translateY(20px);
      }

      to {
        opacity: 1;
        transform: translateY(0);
      }
    }

    .result-success {
      overflow: hidden;
      border: 2px solid var(--el-color-success);
      border-radius: 12px;
      box-shadow: 0 4px 16px var(--art-success);

      .result-header {
        display: flex;
        gap: 12px;
        align-items: center;
        padding: 16px 20px;
        font-weight: 600;
        color: var(--el-color-success);
        background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);

        i {
          font-size: 24px;
        }

        span {
          flex: 1;
        }
      }

      .result-main {
        padding: 32px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);

        .result-price {
          color: white;
          text-align: center;

          .price-label {
            margin-bottom: 12px;
            font-size: 15px;
            letter-spacing: 0.5px;
            opacity: 0.95;
          }

          .price-value {
            font-size: 42px;
            font-weight: 700;
            text-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
            letter-spacing: 1px;
          }
        }
      }

      .result-multi {
        padding: 24px;
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);

        .multi-header {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 20px;
          font-size: 16px;
          font-weight: 600;

          i {
            font-size: 22px;
            color: #f59e0b;
          }
        }

        .multi-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
          gap: 16px;

          .multi-item {
            display: flex;
            gap: 12px;
            padding: 16px;
            background: var(--el-bg-color);
            border: 2px solid var(--el-border-color-light);
            border-radius: var(--radius-lg);
            transition: all 0.3s;

            &:hover {
              border-color: var(--el-color-primary);
              box-shadow: 0 4px 12px var(--art-primary);
              transform: translateY(-2px);
            }

            .item-icon {
              display: flex;
              flex-shrink: 0;
              align-items: center;
              justify-content: center;
              width: 48px;
              height: 48px;
              background: linear-gradient(
                135deg,
                var(--el-color-primary-light-9) 0%,
                var(--el-color-primary-light-8) 100%
              );
              border-radius: var(--radius-lg);

              i {
                font-size: 24px;
                color: var(--el-color-primary);
              }
            }

            .item-content {
              flex: 1;
              min-width: 0;

              .item-label {
                margin-bottom: 4px;
                font-size: 13px;
                color: var(--el-text-color-secondary);
              }

              .item-value {
                margin-bottom: 2px;
                font-size: 20px;
                font-weight: 700;
                color: var(--el-text-color-primary);
                word-break: break-all;
              }

              .item-desc {
                font-size: 12px;
                color: var(--el-text-color-placeholder);
              }
            }
          }
        }
      }

      .revenue-details {
        padding: 24px;
        background: var(--art-gray-100);
        border-top: 1px solid var(--el-border-color-lighter);

        .details-header {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 16px;
          font-size: 16px;
          font-weight: 600;

          i {
            font-size: 20px;
            color: var(--art-success);
          }
        }

        .details-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
          gap: 12px;

          .detail-card {
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 16px;
            background: var(--el-bg-color);
            border: 1px solid var(--el-border-color-light);
            border-radius: 8px;
            transition: all 0.3s;

            &:hover {
              box-shadow: var(--shadow-sm);
              transform: translateY(-2px);
            }

            .card-icon {
              display: flex;
              align-items: center;
              justify-content: center;
              width: 40px;
              height: 40px;
              margin-bottom: 8px;
              border-radius: 50%;

              i {
                font-size: 20px;
                color: white;
              }

              &.service-fee {
                background: var(--art-primary, #3b82f6);
              }

              &.warehouse {
                background: var(--art-success);
              }

              &.other {
                background: #8b5cf6;
              }

              &.exchange {
                background: #f59e0b;
              }
            }

            .card-content {
              text-align: center;

              .card-label {
                margin-bottom: 4px;
                font-size: 12px;
                color: var(--el-text-color-secondary);
              }

              .card-value {
                font-size: 18px;
                font-weight: 700;
                color: var(--el-text-color-primary);
              }

              .card-unit {
                font-size: 11px;
                color: var(--el-text-color-placeholder);
              }
            }

            &.total {
              background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%);
              border-color: #93c5fd;

              .card-value {
                color: #2563eb;
              }
            }
          }
        }
      }

      .result-details {
        padding: 20px 24px;
        border-top: 1px solid var(--el-border-color-lighter);

        .details-title {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 12px;
          font-size: 15px;
          font-weight: 600;

          i {
            font-size: 18px;
            color: var(--el-color-primary);
          }
        }

        .detail-item {
          display: flex;
          align-items: center;
          padding: 8px 0;
          font-size: 14px;

          span {
            min-width: 100px;
            color: var(--el-text-color-secondary);
          }

          strong {
            margin-left: 8px;
            color: var(--el-text-color-primary);
          }

          .value-match {
            color: var(--el-color-success);
          }

          .value-mismatch {
            color: var(--el-color-warning);
          }
        }
      }

      .multiple-optima {
        padding: 20px 24px;
        border-top: 1px solid var(--el-border-color-lighter);

        .optima-header {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 12px;
          font-size: 15px;
          font-weight: 600;

          i {
            font-size: 18px;
            color: #8b5cf6;
          }
        }

        .optima-item {
          display: flex;
          flex-direction: column;
          gap: 8px;
          padding: 12px 16px;
          margin-bottom: 8px;
          background: var(--art-gray-100);
          border: 1px solid var(--el-border-color-light);
          border-radius: 8px;

          &.optima-recommended {
            background: var(--el-color-warning-light-9);
            border-color: var(--el-color-warning);

            html.dark & {
              background: rgb(245 158 11 / 15%);
            }
          }

          .optima-badge {
            display: flex;
            gap: 4px;
            align-items: center;
            font-size: 13px;
            font-weight: 600;

            i {
              color: #f59e0b;
            }
          }

          .optima-values,
          .optima-metrics {
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            font-size: 13px;
            color: var(--el-text-color-regular);

            .optima-priority {
              font-weight: 600;
              color: #8b5cf6;
            }
          }
        }
      }

      .constraints-check {
        padding: 16px 24px;
        border-top: 1px solid var(--el-border-color-lighter);

        .check-title {
          display: flex;
          gap: 8px;
          align-items: center;
          margin-bottom: 8px;
          font-size: 14px;
          font-weight: 600;

          i {
            color: var(--el-color-success);
          }
        }

        .check-item {
          display: flex;
          gap: 6px;
          align-items: center;
          padding: 4px 0;
          font-size: 13px;
          color: var(--el-text-color-regular);
        }
      }

      .result-actions {
        display: flex;
        gap: 12px;
        justify-content: center;
        padding: 20px;
        background: var(--art-gray-100);
        border-top: 1px solid var(--el-border-color-lighter);
      }
    }

    .result-error {
      overflow: hidden;
      border: 2px solid var(--el-color-danger);
      border-radius: 12px;

      .result-header {
        display: flex;
        gap: 12px;
        align-items: center;
        padding: 16px 20px;
        font-weight: 600;
        color: var(--el-color-danger);
        background: var(--el-color-danger-light-9);

        html.dark & {
          background: rgb(239 68 68 / 12%);
        }

        i {
          font-size: 24px;
        }

        span {
          flex: 1;
        }
      }

      .error-message {
        display: flex;
        gap: 8px;
        align-items: flex-start;
        padding: 20px 24px;
        font-size: 14px;
        color: var(--el-text-color-regular);

        i {
          margin-top: 2px;
          color: var(--el-color-warning);
        }
      }

      .error-actions {
        display: flex;
        gap: 12px;
        justify-content: center;
        padding: 16px;
        background: var(--art-gray-100);
      }
    }
  }
</style>
