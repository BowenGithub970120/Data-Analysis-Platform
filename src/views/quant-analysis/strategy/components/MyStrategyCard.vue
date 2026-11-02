<template>
  <div
    class="sr-library-item"
    :class="{
      'is-active': isActive,
      'is-selected': isSelected
    }"
  >
    <button type="button" class="sr-library-item__main" @click="emit('click', entry.item)">
      <div class="sr-library-item__head sr-library-item__head--content">
        <strong>{{ entry.item.name }}</strong>
      </div>
      <p class="sr-library-item__summary">{{ entry.item.summary || '暂无描述' }}</p>
      <div class="sr-library-item__tags">
        <el-tag
          v-for="tag in (entry.item.tags || []).slice(0, 3)"
          :key="tag"
          size="small"
          type="info"
          >{{ tag }}</el-tag
        >
        <span v-if="(entry.item.tags || []).length > 3" class="sr-tags-more"
          >+{{ (entry.item.tags || []).length - 3 }}</span
        >
      </div>
      <div class="sr-library-item__meta sr-library-item__meta--summary">
        <span><i class="ri-folder-line"></i> {{ lib.getDisplayCategory(entry.item) }}</span>
        <span><i class="ri-price-tag-3-line"></i> {{ lib.getDisplaySourceLabel(entry.item) }}</span>
        <span><i class="ri-stock-line"></i> {{ lib.getDisplayAssetType(entry.item) }}</span>
        <span><i class="ri-time-line"></i> {{ lib.getDisplayUpdatedAt(entry.item) }}</span>
        <span
          ><i class="ri-settings-3-line"></i>
          {{ lib.getDisplayParamCount(entry.item) }} 个参数</span
        >
        <span
          class="sr-score-tag"
          :style="{
            color: lib.getScoreGradeColor(entry.item.scoreGrade),
            background: lib.getScoreGradeBg(entry.item.scoreGrade)
          }"
        >
          <i class="ri-medal-line"></i>
          {{ entry.item.scoreGrade ? `${entry.item.scoreGrade}` : '' }}
          {{
            entry.item.latestBacktestScore !== undefined && entry.item.latestBacktestScore !== null
              ? `${entry.item.latestBacktestScore}分`
              : '待评估'
          }}
        </span>
      </div>
      <div class="sr-library-item__meta sr-library-item__meta--actions">
        <el-tag size="small" :type="getStrategyStatusType(entry.item)">
          {{ getStrategyStatusLabel(entry.item) }}
        </el-tag>
        <span v-if="entry.item.isArchived" class="sr-archived-badge"
          ><i class="ri-archive-line"></i> 已归档</span
        >
        <span class="sr-library-item__version">{{ lib.getDisplayVersion(entry.item) }}</span>
        <div v-if="mode === 'research'" class="sr-library-item__actions">
          <el-tooltip v-if="entry.item.latestBacktestId" content="API 评分">
            <el-button
              size="small"
              text
              type="warning"
              :loading="lib.apiScoringLoading.value === entry.item.id"
              @click.stop="lib.fetchApiScore(entry.item)"
            >
              <i class="ri-star-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="选中到回测">
            <el-button
              size="small"
              text
              type="primary"
              @click.stop="lib.selectForBacktest(entry.item)"
            >
              <i class="ri-play-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="查看代码">
            <el-button size="small" text @click.stop="emit('preview-code', entry.item)">
              <i class="ri-eye-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="复制">
            <el-button size="small" text @click.stop="lib.duplicateStrategy(entry.item)">
              <i class="ri-file-copy-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="分享策略">
            <el-button
              size="small"
              text
              type="primary"
              :loading="share.sharing.value"
              @click.stop="handleShare"
            >
              <i class="ri-share-forward-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="导出策略文件">
            <el-button size="small" text type="primary" @click.stop="handleExport">
              <i class="ri-download-line"></i>
            </el-button>
          </el-tooltip>
          <span v-if="canDeleteStrategy" @click.stop>
            <el-popconfirm
              title="确定永久删除？策略代码和版本历史将不可恢复！"
              confirm-button-text="确认删除"
              cancel-button-text="取消"
              @confirm="lib.removeStrategy(entry.item.id)"
            >
              <template #reference>
                <el-button size="small" text type="danger"
                  ><i class="ri-delete-bin-line"></i
                ></el-button>
              </template>
            </el-popconfirm>
          </span>
        </div>
      </div>
      <div
        v-if="entry.item.latestBacktestId || entry.item.factorResearchLinks?.length"
        class="sr-library-item__extra"
      >
        <span v-if="entry.item.latestBacktestId"
          ><i class="ri-flask-line"></i> 最近回测：{{ entry.item.latestBacktestId }}</span
        >
        <span v-if="entry.item.factorResearchLinks?.length"
          ><i class="ri-flashlight-line"></i> 关联因子：{{
            entry.item.factorResearchLinks.length
          }}</span
        >
      </div>
    </button>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { strategyStatusMeta } from '../utils/strategyTransformers'
  import { useStrategyShare } from '../composables/useStrategyShare'
  import { useButtonPermission } from '@/composables/useButtonPermission'
  import type { ResearchStrategy } from '@/strategies'
  import type { MineLibraryEntry } from '../composables/useStrategyLibrary'
  import type { useStrategyLibrary } from '../composables/useStrategyLibrary'

  type StrategyLibrary = ReturnType<typeof useStrategyLibrary>

  interface Props {
    entry: MineLibraryEntry
    lib: StrategyLibrary
    mode: 'research' | 'chooser'
  }

  const props = defineProps<Props>()

  const emit = defineEmits<{
    click: [item: ResearchStrategy]
    'preview-code': [item: ResearchStrategy]
  }>()

  const share = useStrategyShare()

  // 删除策略 → DELETE /api/strategy/{id}（后端已挂 quant-analysis:strategy:delete）
  // ⚠️ 用 v-if 整体包裹 el-popconfirm，而不是用 v-auth 移除 reference 里的按钮 ——
  // v-auth 是 DOM 移除，会让 popconfirm 的 reference 失联。
  const { hasPermission } = useButtonPermission()
  const canDeleteStrategy = computed(() => hasPermission('quant-analysis:strategy:delete'))

  const isActive = computed(() => props.lib.selectedId.value === props.entry.item.id)
  const isSelected = computed(() =>
    props.lib.selectedStrategies.value.includes(props.entry.item.id)
  )

  function getStrategyStatusType(item: ResearchStrategy) {
    return strategyStatusMeta(item.status).type
  }

  function getStrategyStatusLabel(item: ResearchStrategy) {
    return strategyStatusMeta(item.status).label
  }

  // ── 分享策略：复制摘要到剪贴板 ──────────────────────────────
  async function handleShare() {
    const result = await share.shareStrategy(props.entry.item as unknown as Record<string, unknown>)
    if (result.success) {
      ElMessage.success('策略已分享到剪贴板')
    }
  }

  // ── 导出策略为 .json 文件 ────────────────────────────────────
  function handleExport() {
    share.exportStrategyFile(props.entry.item as unknown as Record<string, unknown>)
  }
</script>

<style scoped lang="scss">
  .sr-library-item {
    position: relative;
    overflow: hidden;
    background: linear-gradient(180deg, rgb(255 255 255 / 96%), rgb(248 250 252 / 98%));
    border: 1px solid rgb(148 163 184 / 20%);
    border-radius: 16px;
    box-shadow: var(--shadow-md);
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;

    &::before {
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      content: '';
      background: linear-gradient(180deg, rgb(37 99 235 / 25%), rgb(14 165 233 / 6%));
    }

    &:hover {
      box-shadow: 0 12px 28px var(--art-primary);
      transform: translateY(-2px);
    }

    &.is-active {
      background: linear-gradient(180deg, rgb(239 246 255 / 98%), rgb(219 234 254 / 95%));
      border-color: rgb(37 99 235 / 45%);
      box-shadow: 0 12px 28px var(--art-primary);
    }
  }

  .sr-library-item__main {
    display: flex;
    flex-direction: column;
    gap: 8px;
    width: 100%;
    padding: 14px 16px 14px 20px;
    text-align: left;
    cursor: pointer;
    background: transparent;
    border: none;
  }

  .sr-library-item__head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .sr-library-item__head strong {
    font-size: 14px;
    line-height: 1.4;
    color: var(--art-gray-900, var(--art-gray-900));
  }

  .sr-library-item__summary {
    display: -webkit-box;
    margin: 0;
    overflow: hidden;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  .sr-library-item__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .sr-tags-more {
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));
  }

  .sr-library-item__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));

    i {
      margin-right: 2px;
    }

    &--actions {
      justify-content: space-between;
      padding-top: 8px;
      margin-top: 2px;
      border-top: 1px solid rgb(148 163 184 / 12%);
    }
  }

  .sr-score-tag {
    display: inline-flex;
    gap: 3px;
    align-items: center;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
    border-radius: 8px;
    transition: background 0.2s ease;
  }

  .sr-library-item__version {
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-library-item__actions {
    display: flex;
    gap: 2px;
  }

  .sr-archived-badge {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-library-item__extra {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  // ─── 暗黑模式覆盖 ────────────────────────────────
  :global(html.dark) & {
    .sr-library-item {
      background: linear-gradient(180deg, rgb(30 41 59 / 95%), rgb(15 23 42 / 98%));
      border-color: rgb(148 163 184 / 15%);
      box-shadow: var(--shadow-lg);

      &::before {
        background: linear-gradient(180deg, rgb(59 130 246 / 30%), rgb(14 165 233 / 8%));
      }

      &:hover {
        box-shadow: 0 12px 28px var(--art-primary);
      }

      &.is-active {
        background: linear-gradient(180deg, rgb(30 58 138 / 50%), rgb(30 41 59 / 95%));
        border-color: rgb(59 130 246 / 50%);
        box-shadow: 0 12px 28px var(--art-primary);
      }
    }

    .sr-library-item__head strong {
      color: var(--art-gray-100, var(--art-gray-100));
    }

    .sr-library-item__summary {
      color: var(--art-gray-300, var(--art-gray-800));
    }

    .sr-library-item__meta {
      color: var(--art-gray-400, var(--art-gray-600));
      border-top-color: rgb(148 163 184 / 10%);
    }

    .sr-library-item__version {
      color: var(--art-gray-500, var(--art-gray-700));
    }

    .sr-tags-more {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-archived-badge {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-score-tag {
      opacity: 0.9;
    }
  }
</style>
