<template>
  <div class="page-content market-overview-page">
    <ElRow :gutter="16">
      <ElCol v-for="item in overviewStats" :key="item.title" :xs="24" :md="12" :xl="6">
        <ElCard shadow="never" class="overview-stat-card">
          <span class="overview-stat-card__title">{{ item.title }}</span>
          <strong class="overview-stat-card__value">{{ item.value }}</strong>
          <p>{{ item.desc }}</p>
        </ElCard>
      </ElCol>
    </ElRow>

    <ElRow :gutter="16">
      <ElCol :xs="24" :lg="14">
        <ElCard shadow="never" class="panel-card">
          <template #header>市场摘要</template>
          <ElTimeline>
            <ElTimelineItem
              v-for="item in marketHighlights"
              :key="item.title"
              :timestamp="item.time"
              placement="top"
            >
              <h4>{{ item.title }}</h4>
              <p>{{ item.content }}</p>
            </ElTimelineItem>
          </ElTimeline>
        </ElCard>
      </ElCol>
      <ElCol :xs="24" :lg="10">
        <ElCard shadow="never" class="panel-card">
          <template #header>重点关注</template>
          <ElTable :data="focusRows" stripe>
            <ElTableColumn prop="item" label="观察项" min-width="150" />
            <ElTableColumn prop="status" label="状态" width="100">
              <template #default="{ row }">
                <ElTag :type="row.type">{{ row.status }}</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="note" label="说明" min-width="180" />
          </ElTable>
        </ElCard>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'MarketOverview' })

  const overviewStats = [
    { title: '现货报价样本', value: '1,286', desc: '今日已更新有效样本量' },
    { title: '重点产地', value: '18', desc: '核心进口与国产产地跟踪中' },
    { title: '价格异动', value: '9', desc: '近 24 小时波动超过阈值的品项' },
    { title: '爬虫状态', value: '稳定', desc: '市场数据采集任务运行正常' }
  ]

  const marketHighlights = [
    {
      title: '巴西进口报价小幅回升',
      time: '09:30',
      content: '主流分割品报价较昨日上浮约 1.2%，华东仓库变化最明显。'
    },
    {
      title: '现货成交以补库需求为主',
      time: '11:10',
      content: '经销商补库动作集中在中高周转品类，成交节奏平稳。'
    },
    {
      title: '海关数据库新增批次入库',
      time: '14:20',
      content: '新增批次已进入监控池，可联动海关数据库菜单继续钻取明细。'
    }
  ]

  const focusRows = [
    { item: '华东冻品仓储', status: '偏紧', type: 'warning', note: '部分库位已接近安全库存线。' },
    {
      item: '进口批次稳定性',
      status: '正常',
      type: 'success',
      note: '本周新增批次符合历史波动区间。'
    },
    {
      item: '终端报价接受度',
      status: '观察中',
      type: 'info',
      note: '下游对高价带产品接受度略有回落。'
    }
  ]
</script>

<style scoped>
  .market-overview-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .overview-stat-card,
  .panel-card {
    border-radius: 16px;
  }

  .overview-stat-card__title {
    display: block;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .overview-stat-card__value {
    display: block;
    margin: 10px 0 8px;
    font-size: 28px;
    line-height: 1;
  }

  .overview-stat-card p {
    margin: 0;
    line-height: 1.7;
    color: var(--el-text-color-secondary);
  }
</style>
