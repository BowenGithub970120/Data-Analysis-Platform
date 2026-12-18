<!-- 403页面 -->
<template>
  <ArtException :btn-events="btnEvents" :data="exceptionData" />
</template>

<script setup lang="ts">
  import imgUrl from '@imgs/svg/403.svg'
  import { computed } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { useUserStore } from '@/store/modules/user'
  import { useI18n } from 'vue-i18n'

  const route = useRoute()
  const router = useRouter()
  const userStore = useUserStore()
  const { t } = useI18n()

  defineOptions({ name: 'Exception403' })

  // P1-3：守卫（beforeEach.ts）可通过 query.msg 透传业务定制文案。
  // 例如 /quant-analysis/trading 无权限时显示 QUANT_TRADING_DENIED_MSG，
  // 让用户理解"为什么这个菜单消失了"，而不是看到通用 403 文案困惑。
  // 未携带 msg 时使用默认异常页文案（exceptionPage.403）。
  const customMsg = computed(() => {
    const m = route.query.msg
    return typeof m === 'string' && m.trim() ? m : ''
  })

  const exceptionData = computed(() => ({
    title: '403',
    desc: customMsg.value || t('exceptionPage.403'),
    btnText: customMsg.value ? '返回首页' : t('exceptionPage.goLogin'),
    imgUrl
  }))

  // 定制文案场景：用户已登录，只是没权限 → 按钮回到首页
  // 默认 403：用户可能未登录 → 按钮登出
  const btnEvents = customMsg.value ? () => router.push('/') : userStore.logOut
</script>
