<template>
  <div class="page-content customer-analysis-page">
    <ElRow :gutter="16">
      <ElCol v-for="item in summaryCards" :key="item.title" :xs="24" :lg="8">
        <ElCard shadow="never" class="summary-card">
          <span class="summary-title">{{ item.title }}</span>
          <strong class="summary-value">{{ item.value }}</strong>
          <p>{{ item.desc }}</p>
        </ElCard>
      </ElCol>
    </ElRow>

    <ElRow :gutter="16">
      <ElCol :xs="24" :lg="15">
        <ElCard shadow="never" class="panel-card">
          <template #header>客户业务贡献排行</template>
          <ElTable :data="businessRows" stripe>
            <ElTableColumn type="index" width="60" label="#" />
            <ElTableColumn prop="name" label="客户名称" min-width="180" />
            <ElTableColumn prop="monthlyAmount" label="月均采购额" min-width="140" />
            <ElTableColumn prop="grossMargin" label="毛利率" min-width="120" />
            <ElTableColumn prop="frequency" label="交易频次" min-width="120" />
            <ElTableColumn prop="trend" label="趋势" min-width="120">
              <template #default="{ row }">
                <ElTag :type="row.trendType">{{ row.trend }}</ElTag>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>
      <ElCol :xs="24" :lg="9">
        <ElCard shadow="never" class="panel-card">
          <template #header>业务结构观察</template>
          <div class="insight-list">
            <div v-for="item in insights" :key="item.title" class="insight-item">
              <strong>{{ item.title }}</strong>
              <p>{{ item.content }}</p>
            </div>
          </div>
        </ElCard>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CustomerAnalysisBusinessAnalysis' })

  const summaryCards = [
    { title: '本月成交客户', value: '42', desc: '较上月增加 6 家' },
    { title: '复购率', value: '68%', desc: '重点客户复购稳定提升' },
    { title: '平均毛利率', value: '13.6%', desc: '高于目标线 1.8 个百分点' }
  ]

  const businessRows = [
    {
      name: '华北供应链集团',
      monthlyAmount: '¥ 2,860,000',
      grossMargin: '15.2%',
      frequency: '12 次/月',
      trend: '增长',
      trendType: 'success'
    },
    {
      name: '东南冷链贸易',
      monthlyAmount: '¥ 2,140,000',
      grossMargin: '13.8%',
      frequency: '9 次/月',
      trend: '稳定',
      trendType: 'info'
    },
    {
      name: '中原食品采购中心',
      monthlyAmount: '¥ 1,760,000',
      grossMargin: '12.4%',
      frequency: '8 次/月',
      trend: '增长',
      trendType: 'success'
    },
    {
      name: '西南仓储联营体',
      monthlyAmount: '¥ 1,220,000',
      grossMargin: '10.9%',
      frequency: '5 次/月',
      trend: '回落',
      trendType: 'warning'
    }
  ]

  const insights = [
    {
      title: '高毛利客户集中于华北',
      content: '华北区域贡献了近 47% 的利润空间，应继续维持供货稳定性。'
    },
    {
      title: '西南区域交易频次下降',
      content: '西南客户交易频次下降到 5 次/月，建议排查物流与价格波动因素。'
    },
    {
      title: '重点客户存在单品集中度偏高',
      content: '前 5 名客户的主采购品类高度集中，建议推动套餐与组合销售。'
    }
  ]
</script>

<style scoped>
  .customer-analysis-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .summary-card,
  .panel-card {
    border-radius: 16px;
  }

  .summary-card {
    min-height: 148px;
  }

  .summary-title {
    display: block;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .summary-value {
    display: block;
    margin: 12px 0 10px;
    font-size: 30px;
    line-height: 1;
  }

  .summary-card p,
  .insight-item p {
    margin: 0;
    line-height: 1.7;
    color: var(--el-text-color-secondary);
  }

  .insight-list {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .insight-item {
    padding: 14px 16px;
    background: var(--el-fill-color-light);
    border-radius: var(--radius-lg);
  }
</style>
