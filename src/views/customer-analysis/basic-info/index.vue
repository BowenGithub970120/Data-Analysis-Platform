<template>
  <div class="page-content customer-analysis-page">
    <ElCard shadow="never" class="hero-card">
      <template #header>
        <div class="hero-header">
          <div>
            <h2>客户基础信息总览</h2>
            <p>统一查看客户分层、跟进状态、区域分布与档案完整度。</p>
          </div>
          <ElTag type="primary" effect="dark">已上线</ElTag>
        </div>
      </template>

      <ElRow :gutter="16" class="stats-grid">
        <ElCol v-for="item in stats" :key="item.label" :xs="24" :sm="12" :lg="6">
          <div class="stat-card">
            <span class="stat-label">{{ item.label }}</span>
            <strong class="stat-value">{{ item.value }}</strong>
            <span class="stat-desc">{{ item.desc }}</span>
          </div>
        </ElCol>
      </ElRow>
    </ElCard>

    <ElRow :gutter="16">
      <ElCol :xs="24" :lg="14">
        <ElCard shadow="never" class="panel-card h-full">
          <template #header>核心客户档案</template>
          <ElTable :data="customers" stripe>
            <ElTableColumn prop="name" label="客户名称" min-width="180" />
            <ElTableColumn prop="level" label="分层" width="100" />
            <ElTableColumn prop="region" label="区域" width="120" />
            <ElTableColumn prop="owner" label="负责人" width="120" />
            <ElTableColumn prop="completeness" label="档案完整度" min-width="180">
              <template #default="{ row }">
                <ElProgress :percentage="row.completeness" :stroke-width="10" />
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>
      <ElCol :xs="24" :lg="10">
        <ElCard shadow="never" class="panel-card h-full">
          <template #header>维护建议</template>
          <ElTimeline>
            <ElTimelineItem
              v-for="item in suggestions"
              :key="item.title"
              :timestamp="item.tag"
              placement="top"
            >
              <h4>{{ item.title }}</h4>
              <p>{{ item.content }}</p>
            </ElTimelineItem>
          </ElTimeline>
        </ElCard>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CustomerAnalysisBasicInfo' })

  const stats = [
    { label: '活跃客户', value: '128', desc: '近 30 天内存在有效互动' },
    { label: '重点客户', value: '36', desc: '已进入高优先级维护名单' },
    { label: '沉默客户', value: '14', desc: '超过 60 天未产生跟进记录' },
    { label: '档案完整率', value: '92%', desc: '客户基础字段已完成补录' }
  ]

  const customers = [
    { name: '华北供应链集团', level: 'A', region: '华北', owner: '张宁', completeness: 96 },
    { name: '东南冷链贸易', level: 'A', region: '华东', owner: '李晨', completeness: 91 },
    { name: '中原食品采购中心', level: 'B', region: '华中', owner: '王锐', completeness: 88 },
    { name: '西南仓储联营体', level: 'B', region: '西南', owner: '赵青', completeness: 84 }
  ]

  const suggestions = [
    {
      title: '补齐营业资质信息',
      tag: '资料治理',
      content: '仍有 8 家重点客户缺少营业执照与税号字段，建议优先补录。'
    },
    {
      title: '沉默客户唤醒',
      tag: '客户运营',
      content: '对超过 60 天未成交的客户建立回访任务，并绑定区域负责人。'
    },
    {
      title: '区域画像更新',
      tag: '数据维护',
      content: '西南区域客户近期新增较快，建议重新校准客户标签与仓储偏好。'
    }
  ]
</script>

<style scoped>
  .customer-analysis-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .hero-card,
  .panel-card {
    border-radius: 16px;
  }

  .hero-header {
    display: flex;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
  }

  .hero-header h2 {
    margin: 0;
    font-size: 22px;
    font-weight: 700;
  }

  .hero-header p {
    margin: 6px 0 0;
    color: var(--el-text-color-secondary);
  }

  .stats-grid {
    margin-top: 4px;
  }

  .stat-card {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 18px;
    background: linear-gradient(135deg, rgb(64 158 255 / 12%), rgb(64 158 255 / 2%));
    border-radius: var(--radius-lg);
  }

  .stat-label {
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .stat-value {
    font-size: 28px;
    line-height: 1;
  }

  .stat-desc {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .h-full {
    height: 100%;
  }
</style>
