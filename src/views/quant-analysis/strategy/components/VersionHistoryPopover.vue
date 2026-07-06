<template>
  <div class="sr-version-popover glass-card">
    <div class="sr-version-popover__head">
      <strong>版本时间线</strong>
      <span>{{ history.length }} 条记录</span>
    </div>
    <div v-if="history.length === 1" class="sr-version-popover__hint">
      当前只有 1 个版本，点击"另存新版本"后可在这里继续管理历史版本。
    </div>
    <div class="sr-version-popover__list">
      <div
        v-for="(ver, index) in history"
        :key="`${ver.version}-${ver.date}-${index}`"
        class="sr-version-row"
        :class="{
          'is-current': ver.version === currentVersion,
          'is-passed': ver.evaluation === 'pass',
          'is-failed': ver.evaluation === 'fail'
        }"
      >
        <div class="sr-version-row__badge">
          <el-tag v-if="ver.version === currentVersion" size="small" type="success">当前</el-tag>
          <el-tag v-else size="small" type="info">{{ ver.version }}</el-tag>
        </div>
        <div class="sr-version-row__info" @click="$emit('rollback', ver)">
          <div class="sr-version-row__meta">
            <span class="sr-version-row__date">{{ ver.date }}</span>
            <span
              v-if="ver.score !== undefined"
              class="sr-version-row__score"
              :class="ver.evaluation === 'pass' ? 'up' : ver.evaluation === 'fail' ? 'down' : ''"
            >
              {{ ver.score }}分 ·
              {{
                ver.evaluation === 'pass' ? '通过' : ver.evaluation === 'fail' ? '未通过' : '待评估'
              }}
            </span>
          </div>
          <div v-if="ver.summary" class="sr-version-row__summary">{{ ver.summary }}</div>
        </div>
        <div class="sr-version-row__actions">
          <span v-if="ver.version === currentVersion" class="sr-version-row__state"
            >当前编辑中 · 不可删除</span
          >
          <template v-else>
            <el-tooltip content="回滚到此版本">
              <el-button size="small" text @click.stop="$emit('rollback', ver)">
                <i class="ri-history-line"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="删除该历史版本">
              <el-button size="small" text type="danger" @click.stop="$emit('delete', ver)">
                <i class="ri-delete-bin-line"></i>
              </el-button>
            </el-tooltip>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { StrategyVersionRecord } from '@/strategies'

  defineProps<{
    history: StrategyVersionRecord[]
    currentVersion?: string
  }>()

  defineEmits<{
    rollback: [ver: StrategyVersionRecord]
    delete: [ver: StrategyVersionRecord]
  }>()
</script>

<style lang="scss" scoped>
  .sr-version-popover {
    position: absolute;
    top: calc(100% + 8px);
    right: 0;
    z-index: 100;
    width: 480px;
    max-width: calc(100vw - 48px);
    overflow: hidden;
    background: var(--quant-surface-1, rgb(255 255 255 / 95%));
    backdrop-filter: blur(20px);
    border: 1px solid rgba(var(--quant-accent-rgb, 64, 158, 255), 0.2);
    border-radius: var(--radius-lg);
    box-shadow: 0 12px 40px rgb(0 0 0 / 15%);

    &__head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 14px 16px 10px;
      border-bottom: 1px solid rgb(148 163 184 / 12%);

      strong {
        font-size: 14px;
        font-weight: 600;
        color: var(--art-gray-800, var(--art-gray-800));
      }

      span {
        font-size: 12px;
        color: var(--art-gray-400, var(--art-gray-600));
      }
    }

    &__hint {
      padding: 10px 16px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--art-gray-500, var(--art-gray-700));
      background: rgb(148 163 184 / 5%);
      border-bottom: 1px solid rgb(148 163 184 / 8%);
    }

    &__list {
      max-height: 320px;
      padding: 8px 0;
      overflow-y: auto;

      &::-webkit-scrollbar {
        width: 4px;
      }

      &::-webkit-scrollbar-thumb {
        background: rgb(148 163 184 / 20%);
        border-radius: var(--radius-xs);
      }
    }
  }

  .sr-version-row {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 16px;
    transition: background 0.15s ease;

    &:hover {
      background: rgb(148 163 184 / 6%);
    }

    &.is-current {
      padding-left: 13px;
      background: rgba(var(--quant-accent-rgb, 64, 158, 255), 0.05);
      border-left: 3px solid var(--quant-accent, var(--el-color-primary, var(--art-primary)));
    }

    &__badge {
      flex-shrink: 0;
      padding-top: 2px;
    }

    &__info {
      flex: 1;
      min-width: 0;
      cursor: pointer;

      &:hover .sr-version-row__summary {
        color: var(--quant-accent, var(--el-color-primary, var(--art-primary)));
      }
    }

    &__meta {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }

    &__date {
      font-family: var(--quant-font-mono, 'Fira Code', monospace);
      font-size: 12px;
      color: var(--art-gray-500, var(--art-gray-700));
    }

    &__score {
      font-size: 12px;
      color: var(--art-gray-400, var(--art-gray-600));

      &.up {
        color: var(--el-color-danger, var(--art-error));
      }

      &.down {
        color: var(--el-color-success, var(--art-success));
      }
    }

    &__summary {
      margin-top: 4px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--art-gray-500, var(--art-gray-700));
      transition: color 0.15s;
    }

    &__actions {
      display: flex;
      flex-shrink: 0;
      gap: 4px;
      align-items: center;
    }

    &__state {
      font-size: 11px;
      color: var(--art-gray-400, var(--art-gray-600));
      white-space: nowrap;
    }
  }

  // 暗黑模式
  :global(html.dark) {
    .sr-version-popover {
      background: rgb(15 23 42 / 98%);
      border-color: rgb(148 163 184 / 12%);
      box-shadow: 0 12px 40px rgb(0 0 0 / 40%);

      &__head {
        border-color: rgb(148 163 184 / 10%);

        strong {
          color: var(--art-gray-100, var(--art-gray-100));
        }
      }

      &__hint {
        color: var(--art-gray-400, var(--art-gray-600));
        background: rgb(15 23 42 / 40%);
        border-color: rgb(148 163 184 / 8%);
      }
    }

    .sr-version-row {
      &:hover {
        background: rgb(148 163 184 / 6%);
      }

      &.is-current {
        background: rgb(59 130 246 / 8%);
      }

      &__date {
        color: var(--art-gray-400, var(--art-gray-600));
      }

      &__summary {
        color: var(--art-gray-300, var(--art-gray-800));
      }

      &__state {
        color: var(--art-gray-500, var(--art-gray-700));
      }
    }
  }
</style>
