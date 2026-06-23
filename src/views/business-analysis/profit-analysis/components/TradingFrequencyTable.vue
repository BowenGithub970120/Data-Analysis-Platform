<template>
  <div class="profit-breakdown" style="margin-top: 20px">
    <div class="breakdown-title">分段明细</div>
    <div style="overflow-x: auto">
      <table
        style="
          width: 100%;
          border-collapse: collapse;
          font-size: 0.84rem;
          border-radius: 8px;
          overflow: hidden;
        "
      >
        <thead>
          <tr style="background: var(--el-fill-color-light)">
            <th
              style="
                padding: 10px 14px;
                text-align: left;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              交易次数 n
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              总交易成本 C(n)
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              净利润 P(n)
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              净利润率 η
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              资金利润率
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              毛利率
            </th>
            <th
              style="
                padding: 10px 14px;
                text-align: right;
                color: var(--el-color-primary);
                font-weight: 700;
                border-bottom: 2px solid var(--el-border-color-light);
              "
            >
              营业收入
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in tableRows"
            :key="row.n"
            :style="{
              background: row.isBreakEven
                ? 'var(--art-gray-100)'
                : row.isLoss
                  ? 'var(--el-color-danger-light-9)'
                  : '',
              color: row.isLoss
                ? 'var(--el-color-danger)'
                : row.isBreakEven
                  ? '#e07b00'
                  : 'inherit',
              fontWeight: row.isBreakEven ? 700 : 400,
              borderBottom: '1px solid var(--el-border-color-lighter)'
            }"
          >
            <td style="padding: 8px 14px; text-align: left"
              >{{ row.n }}{{ row.isBreakEven ? ' ★ 平衡点' : '' }}</td
            >
            <td style="padding: 8px 14px; text-align: right">¥{{ fmtN(row.tradingCost) }}</td>
            <td style="padding: 8px 14px; text-align: right">¥{{ fmtN(row.netProfit) }}</td>
            <td style="padding: 8px 14px; text-align: right"
              >{{ row.netProfitRate.toFixed(2) }}%</td
            >
            <td style="padding: 8px 14px; text-align: right"
              >{{ row.fundProfitRateScaled.toFixed(2) }}%</td
            >
            <td style="padding: 8px 14px; text-align: right">{{ row.grossMargin.toFixed(2) }}%</td>
            <td style="padding: 8px 14px; text-align: right">¥{{ fmtN(row.revenue) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface TableRow {
    n: number
    tradingCost: number
    netProfit: number
    netProfitRate: number
    fundProfitRateScaled: number
    grossMargin: number
    revenue: number
    isBreakEven: boolean
    isLoss: boolean
  }

  defineProps<{
    tableRows: TableRow[]
    fmtN: (v: number) => string
  }>()
</script>
