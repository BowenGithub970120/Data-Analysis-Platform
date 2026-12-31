<!-- 利润分析表格组件 -->
<template>
  <ElTable
    ref="tableRef"
    v-loading="loading"
    :data="pagedData"
    :border="isBorder"
    :stripe="isZebra"
    :size="tableSize"
    :header-cell-style="isHeaderBackground ? { background: 'var(--art-gray-200)' } : {}"
    class="mt-4"
  >
    <!-- 基础信息分组 -->
    <ElTableColumn label="基础信息" align="center">
      <ElTableColumn
        v-if="isAdmin && getColumnVisible('userName')"
        prop="userName"
        label="创建人"
        width="150"
      />
      <ElTableColumn
        v-if="getColumnVisible('createTime')"
        prop="createTime"
        label="创建时间"
        width="180"
      />
      <ElTableColumn
        v-if="getColumnVisible('goodsFactoryNumber')"
        prop="goodsFactoryNumber"
        label="厂号"
        width="120"
      />
      <ElTableColumn
        v-if="getColumnVisible('goodsCategory')"
        prop="goodsCategory"
        label="品类"
        width="100"
      />
      <ElTableColumn
        v-if="getColumnVisible('businessMode')"
        prop="businessMode"
        label="业务模式"
        width="100"
      >
        <template #default="{ row }">
          <ElTag :type="row.businessMode === 'self' ? 'success' : 'info'" size="small">
            {{ row.businessMode === 'self' ? '自营' : '代理' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('purchaseWeight')"
        prop="purchaseWeight"
        label="重量(吨)"
        width="100"
      />
    </ElTableColumn>

    <!-- 成本分类分组 -->
    <ElTableColumn label="成本分类" align="center">
      <ElTableColumn
        v-if="getColumnVisible('purchaseCost')"
        prop="purchaseCost"
        label="采购成本"
        width="120"
        show-overflow-tooltip
      >
        <template #header>
          <el-tooltip content="所有付款金额(RMB) + 关税" placement="top">
            <span>采购成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.purchaseCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('otherTaxCost')"
        prop="otherTaxCost"
        label="其他税费成本"
        width="130"
      >
        <template #header>
          <el-tooltip content="城建税及教育费附加 + 清关费用(清关费+滞纳金)" placement="top">
            <span>其他税费成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.otherTaxCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('stampTaxCost')"
        prop="stampTaxCost"
        label="印花税成本"
        width="120"
      >
        <template #header>
          <el-tooltip
            content="印花税(采购) + 印花税(销售)，自营和代理均计入总成本（不区分承担方式）"
            placement="top"
          >
            <span>印花税成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.stampTaxCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('warehouseCost')"
        prop="warehouseCost"
        label="仓储成本"
        width="120"
      >
        <template #header>
          <el-tooltip content="仓储费 + 出入库费" placement="top">
            <span>仓储成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.warehouseCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('fundCost')"
        prop="fundCost"
        label="资金成本"
        width="120"
      >
        <template #header>
          <el-tooltip
            content="关税 + 进口增值税 + 清关费滞纳金 + 城建税 + 印花税 + 付款 + 仓储 + 银行费用的资金成本"
            placement="top"
          >
            <span>资金成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.fundCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('bankFeesCost')"
        prop="bankFeesCost"
        label="银行费用"
        width="120"
      >
        <template #header>
          <el-tooltip content="Σ(手续费 + 电报费 + 其他手续费)" placement="top">
            <span>银行费用</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.bankFeesCost }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('totalCost')"
        prop="totalCost"
        label="总成本"
        width="120"
      >
        <template #header>
          <el-tooltip
            content="采购成本(含关税) + 其他税费(城建税+清关费用) + 印花税 + 仓储 + 资金 + 银行费用"
            placement="top"
          >
            <span>总成本</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.totalCost }}
        </template>
      </ElTableColumn>
    </ElTableColumn>

    <!-- 利润计算分组 -->
    <ElTableColumn label="利润计算" align="center">
      <ElTableColumn
        v-if="getColumnVisible('revenueBase')"
        prop="revenueBase"
        label="营业收入"
        width="120"
      >
        <template #header>
          <el-tooltip placement="top">
            <template #content>
              <div style="max-width: 300px">
                <div style="margin-bottom: 8px; font-weight: bold">营业收入</div>
                <div style="margin-bottom: 4px">
                  • 自营模式：销售单价(含税) / (1 + 增值税率) × 合同重量<br />
                  • 代理模式：客户实际付出的全额费用（不含税）<br />
                  &nbsp;&nbsp;= 总成本 - 资金成本 + 服务费收益 + 汇率优惠收益<br />
                  &nbsp;&nbsp;+ 客户其他费用全额 + 客户仓储费全额 - 转嫁印花税<br />
                  &nbsp;&nbsp;（不勾选我司承担时，印花税从营业收入中扣除）
                </div>
              </div>
            </template>
            <span>营业收入</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          {{ row.revenueBase }}
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('minSalesPrice')"
        prop="minSalesPrice"
        label="最低销售单价"
        width="140"
      >
        <template #header>
          <el-tooltip placement="top">
            <template #content>
              <div style="max-width: 300px">
                <div style="margin-bottom: 8px; font-weight: bold">最低销售单价（保本价）</div>
                <div style="margin-bottom: 4px"
                  >公式：[总成本(含资金成本) × (1 + 增值税率)] / 合同重量</div
                >
                <div style="margin-top: 8px; font-size: 12px; color: var(--art-gray-500)">
                  • 销售单价至少要达到此价格才能覆盖所有成本（含资金成本）<br />
                  • 含税价格（RMB/吨）<br />
                  • 不包含收款资金收益<br />
                  • 当销售价 = 保本价时，净利润 = 0
                </div>
              </div>
            </template>
            <span>最低销售单价</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          <span class="text-warning">{{ row.minSalesPrice }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('fundRevenue')"
        prop="fundRevenue"
        label="资金收益"
        width="120"
      >
        <template #header>
          <el-tooltip content="Σ(收款金额 × 资金考核费率 × 加权天数)" placement="top">
            <span>资金收益</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          <span class="text-success">{{ row.fundRevenue }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('netProfit')"
        prop="netProfit"
        label="净利润"
        width="120"
      >
        <template #header>
          <el-tooltip placement="top">
            <template #content>
              <div style="max-width: 350px">
                <div style="margin-bottom: 8px; font-weight: bold">净利润</div>
                <div style="margin-bottom: 4px">
                  • 自营模式：营业收入 - 总成本（含资金成本）<br />
                  • 代理模式：服务费收益 - 资金成本 + 汇率优惠收益 + 其他费用净收益 + 仓储费用净收益
                  - 我司承担的印花税
                </div>
                <div style="margin-top: 8px; font-size: 12px; color: var(--art-gray-500)">
                  注：不含资金收益（收款资金占用收益）
                </div>
              </div>
            </template>
            <span>净利润</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          <span
            :class="{
              'text-danger': parseFloat(row.netProfit) > 0,
              'text-success': parseFloat(row.netProfit) < 0
            }"
          >
            {{ row.netProfit }}
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('profitRate')"
        prop="profitRate"
        label="净利率(%)"
        width="110"
      >
        <template #header>
          <el-tooltip placement="top">
            <template #content>
              <div style="max-width: 300px">
                <div style="margin-bottom: 8px; font-weight: bold">净利率</div>
                <div>净利润 / 营业收入 × 100%</div>
                <div style="margin-top: 8px; font-size: 12px; color: var(--art-gray-500)">
                  • 自营：净利润 / 不含税销售收入<br />
                  • 代理：净利润 / (总成本 - 资金成本 + 服务费收益 + 汇率优惠<br />
                  &nbsp;&nbsp;+ 客户其他费用全额 + 客户仓储费全额 - 转嫁印花税)
                </div>
              </div>
            </template>
            <span>净利率(%)</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          <span
            :class="{
              'text-success': parseFloat(row.profitRate) > 0,
              'text-danger': parseFloat(row.profitRate) < 0
            }"
          >
            {{ row.profitRate }}%
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn
        v-if="getColumnVisible('fundProfitRate')"
        prop="fundProfitRate"
        label="资金利润率(%)"
        width="140"
      >
        <template #header>
          <el-tooltip placement="top">
            <template #content>
              <div style="max-width: 400px">
                <div style="margin-bottom: 8px; font-weight: bold"
                  >资金利润率（复利年化收益率）</div
                >
                <div style="margin-bottom: 4px"
                  >公式：(1 + 净利润 / 平均资金占用) ^ (365或366 / 加权平均占用天数) - 1</div
                >
                <div style="margin-top: 8px; font-size: 12px; color: var(--art-gray-500)">
                  • 净利润：自营 = 营业收入 - 总成本；代理 = 服务费收益 - 资金成本 + 各项净收益 -
                  我司承担印花税<br />
                  • 平均资金占用 = 总资金占用（元·天）/ 持有期天数<br />
                  • 资金占用不减去收款金额<br />
                  • 使用复利计算，更准确反映年化收益率
                </div>
              </div>
            </template>
            <span>资金利润率(%)</span>
          </el-tooltip>
        </template>
        <template #default="{ row }">
          <span
            :class="{
              'text-success': parseFloat(row.fundProfitRate) > 0,
              'text-danger': parseFloat(row.fundProfitRate) < 0
            }"
          >
            {{ row.fundProfitRate }}%
          </span>
        </template>
      </ElTableColumn>
    </ElTableColumn>

    <!-- 操作列 -->
    <ElTableColumn label="操作" min-width="200" align="center">
      <template #default="{ row }">
        <AuthButton
          type="primary"
          size="small"
          text
          page-auth-mark="business-analysis:profit-analysis"
          action="edit"
          @click="emit('edit', row)"
          >编辑</AuthButton
        >
        <AuthButton
          type="danger"
          size="small"
          text
          page-auth-mark="business-analysis:profit-analysis"
          action="delete"
          @click="emit('delete', row)"
          >删除</AuthButton
        >
        <AuthButton
          type="success"
          size="small"
          text
          page-auth-mark="business-analysis:profit-analysis"
          action="analyze"
          @click="emit('analyze', row)"
        >
          <i class="ri-bar-chart-line"></i>
          分析
        </AuthButton>
      </template>
    </ElTableColumn>
  </ElTable>

  <!-- 客户端分页：数据已全量加载，这里只做展示分页，搜索仍覆盖全部已加载记录 -->
  <div v-if="tableData.length > pageSize" class="profit-pagination">
    <ElPagination
      v-model:current-page="currentPage"
      v-model:page-size="pageSize"
      :page-sizes="[20, 50, 100]"
      :total="tableData.length"
      layout="total, sizes, prev, pager, next, jumper"
      background
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'
  import type { ComponentSize } from '@/utils/element'
  import AuthButton from '@/components/AuthButton.vue'

  /** 列检查项类型 */
  interface ColumnCheck {
    prop: string
    label: string
    checked: boolean
    visible: boolean
  }

  /** 组件 props */
  const props = defineProps<{
    tableData: Record<string, unknown>[]
    loading: boolean
    isBorder: boolean
    isZebra: boolean
    tableSize: ComponentSize
    isHeaderBackground: boolean
    columnChecks: ColumnCheck[]
    isAdmin: boolean
  }>()

  /** 组件 emits */
  const emit = defineEmits<{
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    (e: 'edit', row: any): void
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    (e: 'delete', row: any): void
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    (e: 'analyze', row: any): void
  }>()

  /** 表格 ref，通过 defineExpose 暴露给父组件 */
  const tableRef = ref()

  /** 客户端分页状态 */
  const currentPage = ref(1)
  const pageSize = ref(20)

  /** 当前页数据 */
  const pagedData = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    return props.tableData.slice(start, start + pageSize.value)
  })

  // 数据变化（搜索/刷新/日期重算）后回到第一页，避免停留在越界页码
  watch(
    () => props.tableData,
    () => {
      currentPage.value = 1
    }
  )

  /** 获取列的显示状态 */
  const getColumnVisible = computed(() => (prop: string): boolean => {
    const col = props.columnChecks.find((c) => c.prop === prop)
    return col ? (col.visible ?? col.checked ?? true) : true
  })

  defineExpose({ tableRef })
</script>

<style scoped lang="scss">
  .text-success {
    font-weight: 600;
    color: var(--art-success);
  }

  .text-warning {
    font-weight: 600;
    color: var(--art-warning);
  }

  .text-danger {
    font-weight: 600;
    color: var(--art-error);
  }

  .profit-pagination {
    display: flex;
    justify-content: flex-end;
    margin-top: 12px;
  }

  // 确保表头背景样式正确应用
  :deep(.el-table) {
    .el-table__header-wrapper {
      .el-table__header {
        th {
          &.el-table__cell {
            background-color: var(--art-gray-200);
          }
        }
      }
    }
  }
</style>
