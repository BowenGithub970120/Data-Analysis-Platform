<template>
  <div class="page-content risk-page">
    <ElAlert
      title="客户风险管理面板"
      description="集中识别逾期、价格异常、履约异常与合作降温客户，并给出处置建议。"
      type="warning"
      :closable="false"
      show-icon
    />

    <ElRow :gutter="16">
      <ElCol :xs="24" :lg="7">
        <ElCard v-for="item in riskStats" :key="item.title" shadow="never" class="risk-card">
          <span class="risk-card__title">{{ item.title }}</span>
          <strong class="risk-card__value">{{ item.value }}</strong>
          <p>{{ item.desc }}</p>
        </ElCard>
      </ElCol>
      <ElCol :xs="24" :lg="17">
        <ElCard shadow="never" class="panel-card">
          <template #header>高风险客户名单</template>
          <ElTable :data="riskRows" stripe>
            <ElTableColumn prop="name" label="客户名称" min-width="180" />
            <ElTableColumn prop="type" label="风险类型" width="140" />
            <ElTableColumn prop="score" label="风险分" width="100" />
            <ElTableColumn prop="latestEvent" label="最新事件" min-width="220" />
            <ElTableColumn prop="action" label="建议动作" min-width="220" />
          </ElTable>
        </ElCard>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CustomerAnalysisRiskManagement' })

  const riskStats = [
    { title: '高风险客户', value: '7', desc: '需在本周内完成复核与跟进。' },
    { title: '履约异常', value: '3', desc: '近 14 天存在延迟提货或对账争议。' },
    { title: '价格敏感客户', value: '11', desc: '报价波动后成交率下降明显。' }
  ]

  const riskRows = [
    {
      name: '东南冷链贸易',
      type: '账期风险',
      score: '87',
      latestEvent: '连续 2 周回款晚于约定账期',
      action: '缩短账期并加入周度财务复核'
    },
    {
      name: '西南仓储联营体',
      type: '履约风险',
      score: '81',
      latestEvent: '本月 2 次延迟提货',
      action: '重签排仓计划并绑定仓储提醒'
    },
    {
      name: '北方分销网络',
      type: '价格风险',
      score: '76',
      latestEvent: '最新报价接受率下降至 42%',
      action: '优化报价带宽并复盘竞品价格'
    },
    {
      name: '中原食品采购中心',
      type: '合作降温',
      score: '70',
      latestEvent: '近 45 天无新增订单',
      action: '安排区域经理回访并推送促销组合'
    }
  ]
</script>

<style scoped>
  .risk-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .risk-card,
  .panel-card {
    border-radius: 16px;
  }

  .risk-card {
    margin-bottom: 16px;
  }

  .risk-card__title {
    display: block;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .risk-card__value {
    display: block;
    margin: 12px 0 10px;
    font-size: 30px;
    line-height: 1;
    color: var(--el-color-warning-dark-2);
  }

  .risk-card p {
    margin: 0;
    line-height: 1.7;
    color: var(--el-text-color-secondary);
  }
</style>
