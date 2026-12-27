<template>
  <div class="dc-source-panel">
    <div class="dc-source-panel__header">
      <h3 class="dc-source-panel__title">
        <i class="ri-database-2-line"></i>
        数据源配置
      </h3>
      <el-button size="small" text :loading="loading" @click="$emit('refresh')">
        <i class="ri-refresh-line"></i>
        刷新
      </el-button>
    </div>

    <div v-if="loading && sources.length === 0" class="dc-source-panel__loading">
      <el-icon class="is-loading"><i class="ri-loader-4-line"></i></el-icon>
      <span>加载数据源…</span>
    </div>

    <div v-else-if="!loading && sources.length === 0" class="dc-source-panel__empty">
      <i class="ri-inbox-line"></i>
      <span>暂无数据源</span>
    </div>

    <template v-else>
      <el-input
        v-model="searchKeyword"
        class="dc-source-panel__search"
        size="small"
        clearable
        placeholder="搜索数据源…"
      >
        <template #prefix>
          <i class="ri-search-line"></i>
        </template>
      </el-input>

      <div v-if="groupedSources.length === 0" class="dc-source-panel__empty">
        <i class="ri-search-eye-line"></i>
        <span>无匹配数据源</span>
      </div>

      <div v-else class="dc-source-panel__list">
        <section v-for="group in groupedSources" :key="group.name" class="dc-source-group">
          <div class="dc-source-group__title">
            <i class="ri-folder-3-line"></i>
            <span>{{ group.name }}</span>
            <span class="dc-source-group__count">{{ group.sources.length }}</span>
          </div>
          <div
            v-for="source in group.sources"
            :key="source.id"
            class="dc-source-card glass-card"
            :class="{ 'is-selected': selectedSourceId === source.id }"
            @click="$emit('select', source.id)"
          >
            <div class="dc-source-card__top">
              <span class="dc-source-card__name">
                {{ SOURCE_NAME_ZH[source.name] || source.name }}
              </span>
              <span class="dc-source-card__type-tag">
                {{ sourceTypeLabel(source.type) }}
              </span>
            </div>

            <p class="dc-source-card__desc">{{ source.description }}</p>

            <div class="dc-source-card__meta">
              <span class="dc-source-card__status" :class="`is-${source.status}`">
                <span class="dc-source-card__status-dot"></span>
                {{ statusLabel(source.status) }}
              </span>
              <span class="dc-source-card__tables">
                <i class="ri-table-line"></i>
                {{ source.tableCount }} 张表
              </span>
            </div>

            <div v-if="source.lastSyncAt" class="dc-source-card__sync-time">
              上次同步：{{ formatSyncTime(source.lastSyncAt) }}
            </div>

            <div class="dc-source-card__actions">
              <el-button
                size="small"
                text
                type="primary"
                :loading="syncingId === source.id"
                @click.stop="$emit('sync', source.id)"
              >
                <i class="ri-refresh-line"></i>
                同步
              </el-button>
              <el-button size="small" text @click.stop="$emit('view-tables', source.id)">
                <i class="ri-eye-line"></i>
                查看表
              </el-button>
            </div>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import type { DataSourceSummary } from '../types'

  const props = defineProps<{
    sources: DataSourceSummary[]
    loading: boolean
    selectedSourceId: string | null
    syncingId: string | null
  }>()

  defineEmits<{
    refresh: []
    select: [sourceId: string]
    sync: [sourceId: string]
    'view-tables': [sourceId: string]
  }>()

  /** 搜索关键字（按名称 / id / 描述过滤） */
  const searchKeyword = ref('')

  /** 按分组（数据库文件所在子目录）过滤 + 分组 */
  const groupedSources = computed(() => {
    const kw = searchKeyword.value.trim().toLowerCase()
    const filtered = kw
      ? props.sources.filter(
          (s) =>
            s.name.toLowerCase().includes(kw) ||
            s.id.toLowerCase().includes(kw) ||
            (s.description || '').toLowerCase().includes(kw)
        )
      : props.sources

    const map = new Map<string, DataSourceSummary[]>()
    for (const s of filtered) {
      const key = s.group || '其他'
      if (!map.has(key)) map.set(key, [])
      map.get(key)!.push(s)
    }
    return Array.from(map.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([name, list]) => ({
        name,
        sources: list.sort((a, b) => a.name.localeCompare(b.name))
      }))
  })

  /** 数据源类型中文标签 */
  function sourceTypeLabel(type: DataSourceSummary['type']): string {
    const map: Record<string, string> = {
      xtquant: 'XTQuant 迅投',
      akshare: 'AKShare',
      tushare: 'TuShare',
      csv: 'CSV 文件',
      mysql: 'MySQL',
      api: 'API 接口',
      sqlite: 'SQLite 数据库',
      crawler: '爬虫采集',
      market_data: '行情数据',
      shipping: '航运指数'
    }
    return map[type] || type
  }

  /** 数据源 name → 中文别名映射 */
  const SOURCE_NAME_ZH: Record<string, string> = {
    // app 组
    article_management: '文章管理',
    base_data: '基础数据',
    beef: '牛肉数据',
    customer_management: '客户管理',
    data_sources: '数据源配置',
    datacenter: '数据中心',
    global_psd: '全球 PSD',
    iam: '权限管理',
    logs: '日志',
    market_insight: '市场洞察',
    market_prices: '市场价格',
    overseas_live_cattle: '海外活牛',
    profit_analysis: '利润分析',
    shipping_freight: '航运运费',
    unified: '统一量化库',
    // cattle_global 组
    cattle_argentina: '阿根廷',
    cattle_australia: '澳大利亚(MLA)',
    cattle_brazil: '巴西',
    cattle_canada: '加拿大',
    cattle_climate: '气候数据',
    cattle_comtrade: 'Comtrade 贸易',
    cattle_europe: '欧洲',
    cattle_fao: 'FAO 粮农组织',
    cattle_global: '全球综合',
    cattle_japan: '日本',
    cattle_korea: '韩国',
    cattle_mexico: '墨西哥',
    cattle_new_zealand: '新西兰',
    cattle_paraguay: '巴拉圭',
    cattle_uk: '英国',
    cattle_uruguay: '乌拉圭(INAC)',
    cattle_usa: '美国(USDA)',
    cattle_global_jobs: '采集任务队列',
    // crawler 组
    beeftochina_prices: '必孚(BeefToChina)价格',
    industry_news: '行业新闻',
    mooket_products: '畜牧产品库',
    roujiaosuo_products: '肉交所产品',
    wechat_miniapp: '微信小程序',
    wechat_oa: '微信公众号',
    // scheduler
    scheduler: '调度器'
  }

  /** 状态中文标签 */
  function statusLabel(status: DataSourceSummary['status']): string {
    const map: Record<string, string> = {
      connected: '已连接',
      disconnected: '未连接',
      error: '异常',
      syncing: '同步中'
    }
    return map[status] || status
  }

  /** 格式化同步时间 */
  function formatSyncTime(iso: string): string {
    try {
      const date = new Date(iso)
      const pad = (n: number) => String(n).padStart(2, '0')
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
    } catch {
      return iso
    }
  }
</script>

<style lang="scss" scoped>
  .dc-source-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
  }

  .dc-source-panel__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .dc-source-panel__title {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-source-panel__loading,
  .dc-source-panel__empty {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 40px 20px;
    font-size: 14px;
    color: var(--text-secondary);
  }

  .dc-source-panel__search {
    flex-shrink: 0;

    :deep(.el-input__wrapper) {
      border-radius: 8px;
    }
  }

  .dc-source-panel__list {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 10px;
    overflow-y: auto;
  }

  .dc-source-group {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 10px;

    @media (width <= 1400px) {
      grid-template-columns: repeat(4, 1fr);
    }

    @media (width <= 1024px) {
      grid-template-columns: repeat(3, 1fr);
    }

    @media (width <= 768px) {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .dc-source-group__title {
    display: flex;
    grid-column: 1 / -1;
    gap: 6px;
    align-items: center;
    padding: 2px 4px;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.04em;

    .dc-source-group__count {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 20px;
      height: 18px;
      padding: 0 6px;
      font-size: 11px;
      font-weight: 500;
      color: var(--art-primary);
      background: oklch(70% 0.23 260deg / 12%);
      border-radius: 9px;
    }
  }

  .dc-source-card {
    display: flex;
    flex-direction: column;
    padding: 12px;
    cursor: pointer;
    transition: all 150ms ease;

    &.is-selected {
      background: oklch(70% 0.23 260deg / 6%);
      border-color: var(--art-primary);
    }

    &:hover {
      box-shadow: var(--shadow-md);
      transform: translateY(-1px);
    }
  }

  .dc-source-card__top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6px;
  }

  .dc-source-card__name {
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-source-card__type-tag {
    display: inline-flex;
    align-items: center;
    height: 22px;
    padding: 0 8px;
    font-size: 12px;
    font-weight: 500;
    color: var(--art-primary);
    background: oklch(70% 0.23 260deg / 12%);
    border-radius: 6px;
  }

  .dc-source-card__desc {
    margin: 0 0 10px;
    font-size: 13px;
    line-height: 1.5;
    color: var(--text-secondary);
  }

  .dc-source-card__meta {
    display: flex;
    gap: 16px;
    align-items: center;
    margin-bottom: 8px;
  }

  .dc-source-card__status {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    font-size: 13px;
    font-weight: 500;

    &.is-connected {
      color: var(--art-success);
    }

    &.is-disconnected {
      color: var(--art-gray-500);
    }

    &.is-error {
      color: var(--art-error);
    }

    &.is-syncing {
      color: var(--art-primary);
    }
  }

  .dc-source-card__status-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;

    .is-connected & {
      background: var(--art-success);
    }

    .is-disconnected & {
      background: var(--art-gray-400);
    }

    .is-error & {
      background: var(--art-error);
    }

    .is-syncing & {
      background: var(--art-primary);
      animation: pulse 1.2s ease-in-out infinite;
    }
  }

  @keyframes pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.4;
    }
  }

  .dc-source-card__tables {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    font-size: 13px;
    color: var(--text-secondary);
  }

  .dc-source-card__sync-time {
    margin-bottom: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }

  .dc-source-card__actions {
    display: flex;
    gap: 4px;
  }
</style>
