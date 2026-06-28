/** * ResponsivePageWrapper — 响应式页面容器 * * 提供统一的响应式页面布局: * - 自适应内边距（移动端
12px → 桌面端 32px） * - 安全区域适配（刘海屏/药丸屏） * - 最大宽度限制（1440px） * -
可选的流体排版（opt-in） * * @example *
<ResponsivePageWrapper fluid-type>
 *   <h1>标题自动流体缩放</h1>
 *   <p>正文也自动适应视口</p>
 * </ResponsivePageWrapper>
*/

<template>
  <div
    class="responsive-page-wrapper"
    :class="{
      'art-fluid-type': fluidType,
      'is-full-width': fullWidth
    }"
  >
    <slot />
  </div>
</template>

<script setup lang="ts">
  withDefaults(
    defineProps<{
      /** 启用流体排版 */
      fluidType?: boolean
      /** 禁用 max-width 限制 */
      fullWidth?: boolean
    }>(),
    {
      fluidType: false,
      fullWidth: false
    }
  )
</script>

<style scoped lang="scss">
  @use '@styles/core/variables' as *;
  @use '@styles/core/responsive-mixins' as *;

  .responsive-page-wrapper {
    box-sizing: border-box;
    display: flex;
    flex: 1;
    flex-direction: column;
    width: 100%;
    min-width: 0;
    max-width: $page-max-width;
    min-height: 0;

    // 4 级内边距
    padding: $page-padding-sm;
    margin: 0 auto;

    @include safe-area-padding('horizontal', 0);

    @include respond-above(sm) {
      padding: $page-padding-md;
    }

    @include respond-above(lg) {
      padding: $page-padding-lg;
    }

    @include respond-above(xl) {
      padding: $page-padding-xl;
    }

    &.is-full-width {
      max-width: none;
    }
  }
</style>
