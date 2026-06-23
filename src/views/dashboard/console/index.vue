<!-- 工作台页面 -->
<template>
  <div>
    <CardList />

    <ElRow :gutter="20">
      <ElCol :xs="24" :sm="24" :md="12" :lg="10">
        <ActiveUser />
      </ElCol>
      <ElCol :xs="24" :sm="24" :md="12" :lg="14">
        <SalesOverview />
      </ElCol>
    </ElRow>

    <ElRow :gutter="20">
      <ElCol :xs="24" :sm="24" :md="24" :lg="12">
        <NewUser />
      </ElCol>
      <ElCol :xs="24" :sm="24" :md="24" :lg="12">
        <Dynamic />
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  import CardList from './modules/card-list.vue'
  import ActiveUser from './modules/active-user.vue'
  import SalesOverview from './modules/sales-overview.vue'
  import NewUser from './modules/new-user.vue'
  import Dynamic from './modules/dynamic-stats.vue'

  defineOptions({ name: 'Console' })
</script>
