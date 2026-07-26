<template>
  <div
    class="sr-library-item sr-library-item--engine"
    :class="{
      'is-active': isActive,
      'is-special-data': entry.item.requires_special_data
    }"
  >
    <button
      type="button"
      class="sr-library-item__main"
      @click="emit('click', entry.item)"
    >
      <div class="sr-library-item__banner">
        <span class="sr-source-badge sr-source-badge--engine"
          ><i class="ri-cpu-line"></i> 引擎策略</span
        >
        <span
          v-if="entry.item.requires_special_data"
          class="sr-source-badge sr-source-badge--special"
          ><i class="ri-database-2-line"></i> 需特殊数据</span
        >
        <span v-else class="sr-source-badge sr-source-badge--ready"
          ><i class="ri-line-chart-line"></i> 标准 OHLCV</span
        >
      </div>
      <div class="sr-library-item__head sr-library-item__head--content">
        <strong>{{ entry.item.name }}</strong>
      </div>
      <p class="sr-library-item__summary">{{ entry.item.description || '暂无描述' }}</p>
      <div class="sr-library-item__meta sr-library-item__meta--summary">
        <span><i class="ri-folder-line"></i> {{ lib.getDisplayCategory(entry.item) }}</span>
        <span><i class="ri-stock-line"></i> {{ lib.getDisplayAssetType(entry.item) }}</span>
        <span><i class="ri-time-line"></i> {{ lib.getDisplayUpdatedAt(entry.item) }}</span>
        <span
          ><i class="ri-settings-3-line"></i>
          {{ lib.getDisplayParamCount(entry.item) }} 个参数</span
        >
      </div>
      <div
        v-if="entry.item.requires_special_data"
        class="sr-library-item__notice sr-library-item__notice--warning"
      >
        <i class="ri-alert-line"></i>
        <span>依赖扩展数据列，普通行情数据下会被阻止回测。</span>
      </div>
      <div v-else class="sr-library-item__notice sr-library-item__notice--normal">
        <i class="ri-checkbox-circle-line"></i>
        <span>可直接使用常规 OHLCV 数据执行回测。</span>
      </div>
      <div class="sr-library-item__meta sr-library-item__meta--actions">
        <el-tag size="small" type="success">可进入回测</el-tag>
        <span class="sr-library-item__version">{{ lib.getDisplayVersion(entry.item) }}</span>
        <div v-if="mode === 'research'" class="sr-library-item__actions">
          <el-tooltip content="直接回测">
            <el-button
              size="small"
              text
              type="primary"
              @click.stop="lib.goBacktestWithEngine(entry.item)"
            >
              <i class="ri-play-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="查看代码">
            <el-button
              size="small"
              text
              :loading="lib.codePreviewLoading.value === entry.item.id"
              @click.stop="emit('preview-code', entry.item)"
            >
              <i class="ri-eye-line"></i>
            </el-button>
          </el-tooltip>
          <el-tooltip content="复制到我的策略">
            <el-button
              size="small"
              text
              @click.stop="lib.duplicateEngineStrategy(entry.item)"
            >
              <i class="ri-file-copy-line"></i>
            </el-button>
          </el-tooltip>
        </div>
        <div v-else class="sr-library-item__actions">
          <el-tag size="small" type="info">在策略研究页导入</el-tag>
        </div>
      </div>
    </button>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EngineStrategyMeta } from '@/constants/engine-strategies'
  import type { EngineLibraryEntry } from '../composables/useStrategyLibrary'
  import type { useStrategyLibrary } from '../composables/useStrategyLibrary'

  type StrategyLibrary = ReturnType<typeof useStrategyLibrary>

  interface Props {
    entry: EngineLibraryEntry
    lib: StrategyLibrary
    mode: 'research' | 'chooser'
  }

  const props = defineProps<Props>()

  const emit = defineEmits<{
    click: [item: EngineStrategyMeta]
    'preview-code': [item: EngineStrategyMeta]
  }>()

  const isActive = computed(() => props.lib.engineSelectedId.value === props.entry.item.id)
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
    }

    &--engine::before {
      background: linear-gradient(180deg, rgb(37 99 235 / 35%), rgb(6 182 212 / 12%));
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

    &.is-special-data {
      background: linear-gradient(180deg, rgb(255 251 235 / 98%), rgb(255 247 237 / 94%));
      border-color: rgb(217 119 6 / 25%);

      &::before {
        background: linear-gradient(180deg, var(--art-warning), #ea580c);
      }

      &:hover {
        box-shadow: 0 12px 28px var(--art-warning);
      }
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

  .sr-library-item__banner {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 4px;
  }

  .sr-source-badge {
    display: inline-flex;
    gap: 5px;
    align-items: center;
    min-height: 26px;
    padding: 0 9px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.02em;
    border: 1px solid transparent;
    border-radius: 999px;

    &--engine {
      color: var(--el-color-primary, var(--art-primary));
      background: rgb(37 99 235 / 10%);
      border-color: rgb(37 99 235 / 18%);
    }

    &--special {
      color: var(--el-color-warning, var(--art-warning));
      background: rgb(245 158 11 / 14%);
      border-color: rgb(245 158 11 / 24%);
    }

    &--ready {
      color: var(--el-color-success, var(--art-success));
      background: rgb(34 197 94 / 10%);
      border-color: rgb(34 197 94 / 20%);
    }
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

  .sr-library-item__notice {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 6px 10px;
    font-size: 11px;
    border-radius: 8px;

    &--warning {
      color: var(--el-color-warning, var(--art-warning));
      background: rgb(245 158 11 / 8%);
      border: 1px solid rgb(245 158 11 / 15%);
    }

    &--normal {
      color: var(--el-color-success, var(--art-success));
      background: rgb(34 197 94 / 6%);
      border: 1px solid rgb(34 197 94 / 12%);
    }
  }

  .sr-library-item__version {
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-library-item__actions {
    display: flex;
    gap: 2px;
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

      &--engine::before {
        background: linear-gradient(180deg, rgb(59 130 246 / 40%), rgb(6 182 212 / 15%));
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

    .sr-source-badge {
      &--engine {
        color: var(--el-color-primary, var(--art-primary));
        background: rgb(59 130 246 / 15%);
        border-color: rgb(59 130 246 / 25%);
      }

      &--special {
        color: var(--el-color-warning, var(--art-warning));
        background: rgb(245 158 11 / 15%);
        border-color: rgb(245 158 11 / 25%);
      }

      &--ready {
        color: var(--el-color-success, var(--art-success));
        background: rgb(34 197 94 / 15%);
        border-color: rgb(34 197 94 / 25%);
      }
    }

    .sr-library-item__notice {
      &--warning {
        color: var(--el-color-warning, var(--art-warning));
        background: rgb(245 158 11 / 12%);
        border-color: rgb(245 158 11 / 20%);
      }

      &--normal {
        color: var(--el-color-success, var(--art-success));
        background: rgb(34 197 94 / 10%);
        border-color: rgb(34 197 94 / 20%);
      }
    }
  }
</style>
