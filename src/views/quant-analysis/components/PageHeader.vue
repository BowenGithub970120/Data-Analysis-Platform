<template>
  <div class="qa-page-header" :class="{ 'qa-page-header--compact': compact }">
    <!-- ── 紧凑二级工具条：内嵌工作台用它替代 Hero，避免嵌套页头 ── -->
    <div v-if="compact" class="qa-compact-bar">
      <div class="qa-compact-bar__identity">
        <span v-if="eyebrow" class="qa-compact-bar__eyebrow">{{ eyebrow }}</span>
        <h2 class="qa-compact-bar__title">
          <i v-if="titleIcon" :class="titleIcon" aria-hidden="true"></i>
          {{ resolvedTitle }}
        </h2>
        <span v-if="status" class="qa-status" :class="`qa-status--${status}`">
          {{ statusLabel }}
        </span>
        <span
          v-if="dataSourceLabel"
          class="qa-ds"
          :class="`qa-ds--${dataSource}`"
          :title="dataSourceHint"
        >
          <i class="ri-database-2-line" aria-hidden="true"></i>
          {{ dataSourceLabel }}
        </span>
      </div>
      <div
        v-if="stats && stats.length > 0"
        class="qa-compact-bar__stats"
        role="group"
        aria-label="页面关键指标"
      >
        <span v-for="stat in stats" :key="stat.label" class="qa-compact-bar__stat">
          <span class="qa-compact-bar__stat-label">{{ stat.label }}</span>
          <strong
            :class="{
              'qa-compact-bar__stat-up': stat.tone === 'up' || stat.tone === 'alert',
              'qa-compact-bar__stat-down': stat.tone === 'down'
            }"
            >{{ stat.value }}</strong
          >
        </span>
      </div>
      <div v-if="$slots.actions" class="qa-compact-bar__actions">
        <slot name="actions" />
      </div>
    </div>

    <!-- ── Hero 区域（一级页面唯一实现）── -->
    <div v-else-if="!embedded || showHero" class="qa-hero glass-card">
      <div class="qa-hero__copy">
        <p v-if="eyebrow" class="qa-hero__eyebrow">{{ eyebrow }}</p>
        <h1 v-if="resolvedTitle" class="qa-hero__title">
          <i v-if="titleIcon" :class="titleIcon" aria-hidden="true"></i>
          {{ resolvedTitle }}
        </h1>
        <p v-if="resolvedDescription" class="qa-hero__desc">{{ resolvedDescription }}</p>

        <!-- 状态标签：Beta / 实盘真钱 + 数据源可信态，由配置表驱动，禁止页面手写 -->
        <div v-if="status || dataSourceLabel" class="qa-status-row">
          <span v-if="status" class="qa-status" :class="`qa-status--${status}`">{{
            statusLabel
          }}</span>
          <span v-if="status === 'live'" class="qa-status-row__hint">{{ statusHint }}</span>
          <span
            v-if="dataSourceLabel"
            class="qa-ds"
            :class="`qa-ds--${dataSource}`"
            :title="dataSourceHint"
          >
            <i class="ri-database-2-line" aria-hidden="true"></i>
            {{ dataSourceLabel }}
          </span>
        </div>

        <p v-if="showUpdatedAt && lastUpdated" class="qa-hero__updated">
          {{ updatedAtLabel }} {{ lastUpdated }}
        </p>

        <slot name="description-extra" />
      </div>

      <div class="qa-hero__right">
        <div
          v-if="stats && stats.length > 0"
          class="qa-stat-row"
          role="group"
          aria-label="页面关键指标"
        >
          <div v-for="stat in stats" :key="stat.label" class="qa-stat">
            <span class="qa-stat__label">{{ stat.label }}</span>
            <strong
              class="qa-stat__value"
              :class="{
                'qa-stat__value--up': stat.tone === 'up',
                'qa-stat__value--down': stat.tone === 'down',
                'qa-stat__value--active': stat.tone === 'active',
                'qa-stat__value--alert': stat.tone === 'alert'
              }"
            >
              {{ stat.value }}
            </strong>
          </div>
        </div>

        <div v-if="$slots.actions" class="qa-hero__actions">
          <slot name="actions" />
        </div>
      </div>
    </div>

    <!-- ── 页面级异步状态：加载条 / 可重试错误条 ── -->
    <div v-if="loading" class="qa-page-progress" role="status" aria-live="polite">
      <span class="qa-page-progress__bar"></span>
      <span class="qa-page-progress__text">正在加载数据…</span>
    </div>
    <div v-else-if="error" class="qa-page-error" role="alert">
      <i class="ri-error-warning-line" aria-hidden="true"></i>
      <span>{{ error }}</span>
      <el-button size="small" text type="primary" @click="emit('retry')">重试</el-button>
    </div>

    <!-- ── Tab 切换条：roving tabindex + 方向键导航 ── -->
    <div
      v-if="tabs && tabs.length > 0"
      class="qa-tab-bar"
      role="tablist"
      :aria-label="tablistLabel"
    >
      <button
        v-for="(tab, index) in tabs"
        :key="tab.key"
        :ref="(el) => setTabRef(el, index)"
        type="button"
        class="qa-tab"
        :class="{ 'is-active': modelValue === tab.key }"
        role="tab"
        :aria-selected="modelValue === tab.key"
        :tabindex="modelValue === tab.key ? 0 : -1"
        @click="handleTabClick(tab)"
        @keydown="onTabKeydown($event, index)"
      >
        <i v-if="tab.icon" :class="tab.icon" aria-hidden="true"></i>
        <span>{{ tab.label }}</span>
        <el-badge v-if="tab.badge" :value="tab.badge" :max="99" class="qa-tab-badge" />
      </button>
    </div>

    <slot />
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, ref, watch } from 'vue'
  import { useI18n } from 'vue-i18n'
  import i18n from '@/locales'
  import type { QuantDataSource } from '../page-config'

  export interface PageHeaderStat {
    label: string
    value: string | number
    tone?: 'up' | 'down' | 'active' | 'alert' | 'default'
  }

  export interface PageHeaderTab {
    key: string
    label: string
    icon?: string
    badge?: number | string
  }

  interface Props {
    /** Hero 配置：title/description 支持直接文案或 i18n key（推荐用 key） */
    eyebrow?: string
    title?: string
    titleKey?: string
    titleIcon?: string
    description?: string
    descriptionKey?: string
    /** 状态标签由本组件统一渲染 */
    status?: 'beta' | 'live' // eslint-disable-line vue/require-default-prop -- 可选状态标签，未配置时不渲染
    /** 数据源可信态（V0.2）：由 page-config 声明基线，页面可按运行时结果覆盖 */
    dataSource?: QuantDataSource // eslint-disable-line vue/require-default-prop -- 可选徽标，未配置时不渲染
    stats?: PageHeaderStat[]
    /** embedded：不渲染 Hero；compact：渲染紧凑二级工具条 */
    embedded?: boolean
    showHero?: boolean
    compact?: boolean
    /** 是否显示「最后更新」时间戳（stats 刷新时自动更新） */
    showUpdatedAt?: boolean
    /** 页面级加载 / 错误状态 */
    loading?: boolean
    error?: string
    tabs?: PageHeaderTab[]
    modelValue?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    eyebrow: '',
    title: '',
    titleKey: '',
    titleIcon: '',
    description: '',
    descriptionKey: '',
    stats: () => [],
    embedded: false,
    showHero: true,
    compact: false,
    showUpdatedAt: true,
    loading: false,
    error: '',
    tabs: () => [],
    modelValue: ''
  })

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string): void
    (e: 'tab-change', tab: PageHeaderTab): void
    (e: 'retry'): void
  }>()

  const { t } = useI18n()

  /** key 不存在时返回空串，避免把 i18n key 直接显示给用户 */
  function tr(key?: string): string {
    if (!key || !i18n.global.te(key)) return ''
    return String(t(key))
  }

  const resolvedTitle = computed(() => props.title || tr(props.titleKey))
  const resolvedDescription = computed(() => props.description || tr(props.descriptionKey))
  const statusLabel = computed(() =>
    props.status === 'live' ? tr('quantPages.status.live') : tr('quantPages.status.beta')
  )
  const statusHint = computed(() => tr('quantPages.status.liveHint'))
  const dataSourceLabel = computed(() =>
    props.dataSource ? tr(`quantPages.dataSource.${props.dataSource}.label`) : ''
  )
  const dataSourceHint = computed(() =>
    props.dataSource ? tr(`quantPages.dataSource.${props.dataSource}.hint`) : ''
  )
  const tablistLabel = computed(() =>
    resolvedTitle.value ? `${resolvedTitle.value} 视图切换` : '页面视图切换'
  )

  // ── 数据新鲜度：stats 变化即视为一次刷新，避免 keepAlive 切回看到旧数据却无提示 ──
  const updatedAtLabel = computed(() => tr('quantPages.status.updatedAt'))
  const lastUpdated = ref('')

  function touchUpdatedAt() {
    lastUpdated.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  }

  onMounted(touchUpdatedAt)
  watch(
    () => props.stats,
    () => touchUpdatedAt(),
    { deep: true }
  )

  function handleTabClick(tab: PageHeaderTab) {
    emit('update:modelValue', tab.key)
    emit('tab-change', tab)
  }

  // ── 键盘可达性：WAI-ARIA Tabs 模式（左右 / Home / End）──
  const tabRefs = ref<(HTMLButtonElement | null)[]>([])

  function setTabRef(el: unknown, index: number) {
    tabRefs.value[index] = (el as HTMLButtonElement) ?? null
  }

  function onTabKeydown(event: KeyboardEvent, index: number) {
    const list = props.tabs
    const count = list?.length ?? 0
    if (!count || !list) return

    let next = index
    switch (event.key) {
      case 'ArrowRight':
        next = (index + 1) % count
        break
      case 'ArrowLeft':
        next = (index - 1 + count) % count
        break
      case 'Home':
        next = 0
        break
      case 'End':
        next = count - 1
        break
      default:
        return
    }

    event.preventDefault()
    handleTabClick(list[next])
    void nextTick(() => tabRefs.value[next]?.focus())
  }
</script>

<style lang="scss" scoped>
  // 只引纯 mixin 文件，不重复注入 .quant-page 等全局规则
  @use '../quant-mixins' as *;

  .qa-page-header {
    display: flex;
    flex-direction: column;
    gap: var(--qa-space-4);

    &--compact {
      gap: var(--qa-space-3);
    }
  }

  // ── Hero：唯一实现来自 qa-hero mixin ──
  .qa-hero {
    @include qa-hero;
  }

  // ── 状态标签 ──
  .qa-page-progress {
    display: flex;
    gap: var(--qa-space-2);
    align-items: center;
    height: 4px;

    &__bar {
      position: relative;
      flex: 1;
      height: 4px;
      overflow: hidden;
      background: var(--art-hover-color);
      border-radius: var(--radius-sm);

      &::after {
        position: absolute;
        width: 35%;
        height: 100%;
        content: '';
        background: var(--art-primary);
        border-radius: inherit;
        animation: qa-progress-slide 1.2s ease-in-out infinite;
      }
    }

    &__text {
      font-size: var(--qa-font-xs);
      color: var(--quant-text-faint);
      white-space: nowrap;
    }
  }

  @keyframes qa-progress-slide {
    from {
      transform: translateX(-100%);
    }

    to {
      transform: translateX(320%);
    }
  }

  .qa-page-error {
    display: flex;
    gap: var(--qa-space-2);
    align-items: center;
    padding: var(--qa-space-2) var(--qa-space-3);
    font-size: var(--qa-font-sm);
    color: var(--art-error);
    background: color-mix(in srgb, var(--art-error) 8%, transparent);
    border: 1px solid color-mix(in srgb, var(--art-error) 24%, transparent);
    border-radius: var(--radius-md);
  }

  .qa-hero__updated {
    margin: var(--qa-space-2) 0 0;
    font-size: var(--qa-font-xs);
    font-variant-numeric: tabular-nums;
    color: var(--quant-text-faint);
  }

  .qa-status-row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--qa-space-2);
    align-items: center;
    margin-top: var(--qa-space-2);

    &__hint {
      font-size: var(--qa-font-xs);
      color: var(--art-error);
    }
  }

  .qa-status {
    display: inline-flex;
    align-items: center;
    padding: 2px var(--qa-space-2);
    font-size: var(--qa-font-xs);
    font-weight: 700;
    line-height: 18px;
    border: 1px solid transparent;
    border-radius: var(--radius-sm);

    &--beta {
      color: #a16207;
      background: rgb(234 179 8 / 16%);
      border-color: rgb(234 179 8 / 35%);
    }

    &--live {
      color: var(--art-error);
      background: color-mix(in srgb, var(--art-error) 14%, transparent);
      border-color: color-mix(in srgb, var(--art-error) 35%, transparent);
    }
  }

  html.dark .qa-status--beta {
    color: #fcd34d;
  }

  // ── V0.2 数据源可信态徽标（四态，与页面配置单一事实源）──
  .qa-ds {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 2px var(--qa-space-2);
    font-size: var(--qa-font-xs);
    font-weight: 600;
    line-height: 18px;
    border: 1px solid transparent;
    border-radius: var(--radius-sm);

    &--real {
      color: #15803d;
      background: rgb(34 197 94 / 12%);
      border-color: rgb(34 197 94 / 32%);
    }

    &--mock {
      color: var(--art-error);
      background: color-mix(in srgb, var(--art-error) 12%, transparent);
      border-color: color-mix(in srgb, var(--art-error) 32%, transparent);
    }

    &--fixture {
      color: #b45309;
      background: rgb(245 158 11 / 14%);
      border-color: rgb(245 158 11 / 32%);
    }

    &--unmeasured {
      color: var(--quant-text-faint);
      background: rgb(148 163 184 / 14%);
      border-color: rgb(148 163 184 / 32%);
    }
  }

  html.dark .qa-ds--real {
    color: #86efac;
  }

  html.dark .qa-ds--fixture {
    color: #fcd34d;
  }

  // ── 统计指标行 ──
  .qa-stat-row {
    display: flex;
    gap: var(--qa-space-6);
    align-self: center;
  }

  .qa-stat {
    display: flex;
    flex-direction: column;
    gap: 2px;
    align-items: center;
    min-width: 80px;

    &__label {
      font-size: var(--qa-font-xs);
      color: var(--quant-text-faint);
      white-space: nowrap;
    }

    &__value {
      font-size: var(--qa-font-xl);
      font-weight: 800;
      color: var(--quant-text-main);
      white-space: nowrap;
    }

    &__value--up,
    &__value--alert {
      color: var(--art-error); // A股：红涨
    }

    &__value--down,
    &__value--active {
      color: var(--art-success); // A股：绿跌
    }
  }

  // ── Tab：唯一实现来自 qa-tab / qa-tab-bar mixin ──
  .qa-tab-bar {
    @include qa-tab-bar;
  }

  .qa-tab {
    @include qa-tab;
  }

  .qa-tab-badge {
    margin-left: 2px;
  }

  // ── 紧凑二级工具条 ──
  .qa-compact-bar {
    display: flex;
    flex-wrap: wrap;
    gap: var(--qa-space-3);
    align-items: center;
    justify-content: space-between;
    padding: var(--qa-space-3) var(--qa-space-4);
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-md);

    &__identity {
      display: flex;
      flex-wrap: wrap;
      gap: var(--qa-space-2);
      align-items: center;
      min-width: 0;
    }

    &__eyebrow {
      font-size: var(--qa-font-xs);
      font-weight: 700;
      color: var(--art-primary);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    &__title {
      display: flex;
      gap: var(--qa-space-2);
      align-items: center;
      margin: 0;
      font-size: var(--qa-font-lg);
      font-weight: 700;
      color: var(--quant-text-main);

      i {
        color: var(--art-primary);
      }
    }

    &__actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--qa-space-2);
      align-items: center;
    }

    &__stats {
      display: flex;
      flex-wrap: wrap;
      gap: var(--qa-space-4);
      align-items: center;
    }

    &__stat {
      display: inline-flex;
      gap: var(--qa-space-1);
      align-items: baseline;
      font-size: var(--qa-font-xs);
      color: var(--quant-text-faint);

      strong {
        font-size: var(--qa-font-md);
        font-weight: 700;
        color: var(--quant-text-main);
      }
    }

    &__stat-up strong {
      color: var(--art-error);
    }

    &__stat-down strong {
      color: var(--art-success);
    }
  }

  // ── 响应式 ──
  @media (width <= 767.98px) {
    .qa-hero {
      flex-direction: column;
      align-items: stretch;

      .qa-hero__right {
        align-items: flex-start;
      }
    }

    .qa-stat-row {
      flex-wrap: wrap;
      gap: var(--qa-space-3);
    }

    .qa-stat {
      min-width: 60px;
    }

    .qa-compact-bar {
      flex-direction: column;
      align-items: stretch;
    }
  }
</style>
