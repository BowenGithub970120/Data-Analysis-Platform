<template>
  <div
    class="page-content responsive-page-shell"
    :class="[
      wrapperClass,
      {
        'is-mobile': isMobile,
        'is-tablet': isTablet,
        'is-desktop': isDesktop,
        'is-full-width': fullWidth
      }
    ]"
  >
    <slot />
  </div>
</template>

<script setup lang="ts">
  import { useResponsive } from '@/composables/useResponsive'

  defineOptions({ name: 'ArtResponsivePage' })

  interface Props {
    /** 自定义 wrapper class */
    wrapperClass?: string
    /** 禁用 max-width 限制（全宽仪表盘页面） */
    fullWidth?: boolean
  }

  withDefaults(defineProps<Props>(), {
    wrapperClass: '',
    fullWidth: false
  })

  // ── 使用统一的响应式检测（断点全局一致）──
  const { isMobile, isTablet, isDesktop, isWide, breakpoint, width } = useResponsive()

  // 提供 responsive context 给子组件
  provide('responsiveDevice', {
    isMobile: readonly(isMobile),
    isTablet: readonly(isTablet),
    isDesktop: readonly(isDesktop),
    isWide: readonly(isWide),
    breakpoint: readonly(breakpoint),
    width: readonly(width)
  })

  /**
   * 子组件中可 inject 此 context：
   * const { isMobile } = inject('responsiveDevice')
   * 或直接使用 useResponsive() composable（推荐，代码更简洁）
   */
</script>

<style scoped lang="scss">
  @use '@styles/core/variables' as *;
  @use '@styles/core/responsive-mixins' as *;

  .responsive-page-shell {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    width: 100%;
    min-width: 0;
    max-width: $page-max-width; // 1440px
    margin: 0 auto;
    box-sizing: border-box;

    // 4 级 fluid padding（移动优先）
    padding: $page-padding-sm; // 12px

    // 安全区域水平适配（刘海屏/药丸屏）
    @include safe-area-padding('horizontal', 0px);

    // ≥ 640px: 16px
    @include respond-above(sm) {
      padding: $page-padding-md;
    }

    // ≥ 1024px: 24px
    @include respond-above(lg) {
      padding: $page-padding-lg;
    }

    // ≥ 1280px: 32px
    @include respond-above(xl) {
      padding: $page-padding-xl;
    }

    // 全宽模式：移除 max-width
    &.is-full-width {
      max-width: none;
    }
  }
</style>
