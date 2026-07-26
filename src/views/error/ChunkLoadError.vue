<!--
  Chunk 加载失败错误页面

  当路由懒加载的 chunk 文件加载失败（如网络问题、CDN 故障、版本更新导致文件不存在），
  经过自动重试后仍无法加载时，显示此页面引导用户刷新。

  使用场景：
  - CDN 资源不可用
  - 用户浏览器缓存了旧的 index.html，但新版本的 chunk 文件已被替换
  - 网络不稳定导致 chunk 加载超时
-->
<template>
  <ArtException
    :data="{
      title: $t('exceptionPage.chunkLoadErrorTitle') || '加载失败',
      desc: $t('exceptionPage.chunkLoadErrorDesc') || '页面资源加载失败，请刷新页面重试',
      btnText: $t('exceptionPage.refresh') || '刷新页面',
      imgUrl
    }"
    :btn-events="handleRefresh"
  />
</template>

<script setup lang="ts">
  import imgUrl from '@imgs/svg/500.svg'

  defineOptions({ name: 'ChunkLoadError' })

  /**
   * 刷新页面
   * 使用 location.reload(true) 强制从服务器重新加载（跳过浏览器缓存）
   */
  const handleRefresh = (): void => {
    window.location.reload()
  }
</script>
