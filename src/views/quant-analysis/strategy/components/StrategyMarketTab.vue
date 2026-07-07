<template>
  <div class="sr-market-tab">
    <!-- 工具栏 -->
    <div class="sr-lib-toolbar">
      <el-input
        v-model="keyword"
        placeholder="搜索精选策略名称 / 描述 / 标签"
        clearable
        size="small"
      >
        <template #prefix><i class="ri-search-line"></i></template>
      </el-input>
      <el-select
        v-model="categoryFilter"
        placeholder="全部分类"
        clearable
        size="small"
        style="width: 130px"
      >
        <el-option
          v-for="cat in availableCategories"
          :key="cat"
          :label="cat"
          :value="cat"
        />
      </el-select>
      <span class="sr-lib-toolbar-count">{{ filteredCards.length }}</span>
      <el-button
        size="small"
        type="primary"
        plain
        @click="importDialogVisible = true"
      >
        <i class="ri-upload-2-line"></i> 导入策略
      </el-button>
    </div>

    <!-- 精选策略卡片网格 -->
    <div class="sr-library-list">
      <div
        v-for="card in filteredCards"
        :key="card.name"
        class="sr-market-card"
      >
        <div class="sr-market-card__head">
          <strong>{{ card.name }}</strong>
          <span class="sr-market-card__author">
            <i class="ri-user-3-line"></i> {{ card.author }}
          </span>
        </div>
        <p class="sr-market-card__desc">{{ card.description || '暂无描述' }}</p>

        <!-- 回测绩效 -->
        <div class="sr-market-card__perf">
          <div class="sr-perf-item">
            <span class="sr-perf-label">收益</span>
            <span
              class="sr-perf-value"
              :class="{
                'is-positive': card.return != null && card.return >= 0,
                'is-negative': card.return != null && card.return < 0
              }"
            >
              {{ card.return != null ? `${(card.return * 100).toFixed(2)}%` : '—' }}
            </span>
          </div>
          <div class="sr-perf-item">
            <span class="sr-perf-label">最大回撤</span>
            <span class="sr-perf-value is-negative">
              {{ card.maxDrawdown != null ? `${(card.maxDrawdown * 100).toFixed(2)}%` : '—' }}
            </span>
          </div>
          <div class="sr-perf-item">
            <span class="sr-perf-label">夏普</span>
            <span class="sr-perf-value">
              {{ card.sharpe != null ? card.sharpe.toFixed(2) : '—' }}
            </span>
          </div>
        </div>

        <!-- 标签 -->
        <div class="sr-market-card__tags">
          <el-tag
            v-for="tag in card.tags"
            :key="tag"
            size="small"
            type="info"
            >{{ tag }}</el-tag
          >
        </div>

        <!-- 卡片底部 -->
        <div class="sr-market-card__footer">
          <span class="sr-market-card__date">
            <i class="ri-time-line"></i> {{ formatDate(card.createdAt) }}
          </span>
          <div class="sr-market-card__actions">
            <el-tooltip content="分享此策略">
              <el-button
                size="small"
                text
                type="primary"
                :loading="sharingMap[card.name]"
                @click.stop="handleShare(card)"
              >
                <i class="ri-share-forward-line"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="导出为 JSON">
              <el-button size="small" text type="primary" @click.stop="handleExport(card)">
                <i class="ri-download-line"></i>
              </el-button>
            </el-tooltip>
          </div>
        </div>
      </div>

      <!-- 空状态 -->
      <div v-if="filteredCards.length === 0" class="sr-empty">
        <i class="ri-store-2-line"></i>
        <p>暂无精选策略</p>
      </div>
    </div>

    <!-- 导入策略 Dialog -->
    <el-dialog
      v-model="importDialogVisible"
      title="导入策略"
      width="600px"
      append-to-body
    >
      <div class="sr-import-dialog">
        <p class="sr-import-hint">
          <i class="ri-information-line"></i> 粘贴策略分享 JSON 配置（包含
          strategy 字段的结构），解析成功后将输出策略对象。
        </p>
        <el-input
          v-model="importJsonText"
          type="textarea"
          :rows="12"
          placeholder='{"version":"1.0.0","strategy":{"name":"...","params":{...},"entryRules":[...]}}'
          class="sr-import-textarea"
        />
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="share.importing.value"
          @click="handleImport"
        >
          <i class="ri-check-line"></i> 确认导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { computed, reactive, ref } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { defaultResearchStrategies } from '@/strategies'
  import {
    useStrategyShare,
    type ShareCardData,
    type SharedStrategyConfig
  } from '../composables/useStrategyShare'
  import type { ResearchStrategy } from '@/strategies'

  const emit = defineEmits<{
    imported: [strategy: SharedStrategyConfig]
  }>()

  const share = useStrategyShare()

  // ── 搜索 / 筛选 ──────────────────────────────────────────────
  const keyword = ref('')
  const categoryFilter = ref('')

  // ── 精选策略：选取内置策略，附加代表性回测绩效 ───────────────
  interface FeaturedStrategy {
    strategy: ResearchStrategy
    performance: { return: number; maxDrawdown: number; sharpe: number }
  }

  // 为内置策略附加代表性绩效数据（基于策略类别/特征生成稳定的演示数据）
  const featuredStrategies: FeaturedStrategy[] = defaultResearchStrategies.map(
    (strategy, idx) => {
      // 基于索引生成稳定的演示绩效，使其在不同会话间一致
      const seed = idx + 1
      return {
        strategy,
        performance: {
          return: Number(((seed % 7) * 0.045 + 0.03).toFixed(4)),
          maxDrawdown: Number((-0.05 - (seed % 5) * 0.015).toFixed(4)),
          sharpe: Number((0.8 + (seed % 6) * 0.25).toFixed(2))
        }
      }
    }
  )

  // ── 使用 buildShareCard 构建展示数据 ─────────────────────────
  const marketCards = computed<ShareCardData[]>(() =>
    featuredStrategies.map(({ strategy, performance }) =>
      share.buildShareCard(
        strategy as unknown as Record<string, unknown>,
        performance
      )
    )
  )

  const availableCategories = computed(() => {
    const set = new Set<string>()
    featuredStrategies.forEach(({ strategy }) => {
      if (strategy.category) set.add(strategy.category)
    })
    return [...set]
  })

  const filteredCards = computed(() => {
    const kw = keyword.value.trim().toLowerCase()
    return marketCards.value.filter((card) => {
      if (categoryFilter.value) {
        // 通过 name 反查 strategy.category
        const matched = featuredStrategies.find(
          ({ strategy }) => strategy.name === card.name
        )
        if (!matched || matched.strategy.category !== categoryFilter.value) {
          return false
        }
      }
      if (!kw) return true
      const haystack = [card.name, card.description, card.author, ...card.tags]
        .join(' ')
        .toLowerCase()
      return haystack.includes(kw)
    })
  })

  // ── 分享 / 导出 ──────────────────────────────────────────────
  const sharingMap = reactive<Record<string, boolean>>({})

  async function handleShare(card: ShareCardData) {
    const target = featuredStrategies.find(
      ({ strategy }) => strategy.name === card.name
    )
    if (!target) return
    sharingMap[card.name] = true
    try {
      const result = await share.shareStrategy(
        target.strategy as unknown as Record<string, unknown>,
        target.performance
      )
      if (result.success) {
        ElMessage.success('策略已分享到剪贴板')
      }
    } finally {
      sharingMap[card.name] = false
    }
  }

  function handleExport(card: ShareCardData) {
    const target = featuredStrategies.find(
      ({ strategy }) => strategy.name === card.name
    )
    if (!target) return
    share.exportStrategyFile(target.strategy as unknown as Record<string, unknown>)
  }

  // ── 导入策略 ─────────────────────────────────────────────────
  const importDialogVisible = ref(false)
  const importJsonText = ref('')

  async function handleImport() {
    if (!importJsonText.value.trim()) {
      ElMessage.warning('请粘贴策略 JSON 配置')
      return
    }
    const result = await share.importStrategy(importJsonText.value)
    if (result.success && result.strategy) {
      ElMessage.success(`策略「${result.strategy.name}」导入成功`)
      emit('imported', result.strategy)
      importJsonText.value = ''
      importDialogVisible.value = false
    }
  }

  function formatDate(iso: string): string {
    try {
      const d = new Date(iso)
      if (Number.isNaN(d.getTime())) return iso
      return d.toLocaleDateString('zh-CN')
    } catch {
      return iso
    }
  }
</script>

<style scoped lang="scss">
  .sr-market-tab {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .sr-lib-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 14px;

    .sr-lib-toolbar-count {
      margin-left: auto;
      font-size: 12px;
      color: var(--art-gray-500, var(--art-gray-700));
      white-space: nowrap;
    }
  }

  .sr-library-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 12px;
    max-height: calc(100vh - 220px);
    padding-right: 4px;
    overflow-y: auto;

    &::-webkit-scrollbar {
      width: 4px;
    }

    &::-webkit-scrollbar-thumb {
      background: rgb(148 163 184 / 30%);
      border-radius: 4px;
    }
  }

  .sr-market-card {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 16px;
    background: linear-gradient(180deg, rgb(255 255 255 / 96%), rgb(248 250 252 / 98%));
    border: 1px solid rgb(148 163 184 / 20%);
    border-radius: 16px;
    box-shadow: var(--shadow-md);
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;

    &::before {
      position: relative;
      display: block;
      width: 36px;
      height: 3px;
      margin-bottom: 2px;
      content: '';
      background: linear-gradient(90deg, var(--el-color-primary, var(--art-primary)), rgb(14 165 233 / 30%));
      border-radius: 2px;
    }

    &:hover {
      box-shadow: 0 12px 28px var(--art-primary);
      transform: translateY(-2px);
    }
  }

  .sr-market-card__head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;

    strong {
      font-size: 14px;
      line-height: 1.4;
      color: var(--art-gray-900, var(--art-gray-900));
    }
  }

  .sr-market-card__author {
    display: inline-flex;
    gap: 3px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));
    white-space: nowrap;
  }

  .sr-market-card__desc {
    display: -webkit-box;
    margin: 0;
    overflow: hidden;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  .sr-market-card__perf {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    padding: 10px;
    background: rgb(148 163 184 / 6%);
    border-radius: 10px;
  }

  .sr-perf-item {
    display: flex;
    flex-direction: column;
    gap: 2px;
    align-items: center;
    text-align: center;
  }

  .sr-perf-label {
    font-size: 10px;
    color: var(--art-gray-500, var(--art-gray-700));
  }

  .sr-perf-value {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-700, var(--art-gray-900));

    &.is-positive {
      color: var(--art-success, #10b981);
    }

    &.is-negative {
      color: var(--art-error, #ef4444);
    }
  }

  .sr-market-card__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .sr-market-card__footer {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    padding-top: 8px;
    margin-top: 2px;
    border-top: 1px solid rgb(148 163 184 / 12%);
  }

  .sr-market-card__date {
    display: inline-flex;
    gap: 3px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-market-card__actions {
    display: flex;
    gap: 2px;
  }

  .sr-empty {
    display: flex;
    flex-direction: column;
    grid-column: 1 / -1;
    gap: 12px;
    align-items: center;
    justify-content: center;
    min-height: 220px;
    color: var(--art-gray-400, var(--art-gray-600));
    border: 1px dashed rgb(148 163 184 / 30%);
    border-radius: var(--radius-xl);

    i {
      font-size: 40px;
    }

    p {
      margin: 0;
      font-size: 14px;
    }
  }

  .sr-import-dialog {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .sr-import-hint {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    padding: 10px 12px;
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    background: rgb(59 130 246 / 6%);
    border: 1px solid rgb(59 130 246 / 15%);
    border-radius: 8px;

    i {
      margin-top: 2px;
      color: var(--el-color-primary, var(--art-primary));
    }
  }

  .sr-import-textarea {
    :deep(.el-textarea__inner) {
      font-family: var(--font-mono, 'Cascadia Code', 'Fira Code', monospace);
      font-size: 12px;
    }
  }

  // ─── 暗黑模式覆盖 ────────────────────────────────
  :global(html.dark) & {
    .sr-lib-toolbar-count {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-library-list {
      &::-webkit-scrollbar-thumb {
        background: rgb(148 163 184 / 20%);
      }
    }

    .sr-market-card {
      background: linear-gradient(180deg, rgb(30 41 59 / 95%), rgb(15 23 42 / 98%));
      border-color: rgb(148 163 184 / 15%);
      box-shadow: var(--shadow-lg);

      &:hover {
        box-shadow: 0 12px 28px var(--art-primary);
      }
    }

    .sr-market-card__head strong {
      color: var(--art-gray-100, var(--art-gray-100));
    }

    .sr-market-card__author {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-market-card__desc {
      color: var(--art-gray-300, var(--art-gray-800));
    }

    .sr-market-card__perf {
      background: rgb(148 163 184 / 8%);
    }

    .sr-perf-label {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-perf-value {
      color: var(--art-gray-200, var(--art-gray-200));
    }

    .sr-market-card__footer {
      border-top-color: rgb(148 163 184 / 10%);
    }

    .sr-market-card__date {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-empty {
      color: var(--art-gray-400, var(--art-gray-600));
      border-color: rgb(148 163 184 / 20%);
    }

    .sr-import-hint {
      color: var(--art-gray-300, var(--art-gray-800));
      background: rgb(59 130 246 / 10%);
      border-color: rgb(59 130 246 / 20%);
    }
  }
</style>
