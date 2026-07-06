<template>
  <!-- 版本历史：紧凑横向时间线布局 -->
  <div v-if="history.length > 0" id="version-history" class="sr-version-strip glass-card">
    <!-- 头部 -->
    <div class="sr-version-strip__header">
      <div class="sr-version-strip__title">
        <i class="ri-git-commit-line"></i>
        <span>版本历史</span>
        <span class="sr-version-strip__count">{{ history.length }}</span>
      </div>
      <button
        v-if="history.length > 0"
        class="sr-version-strip__save-btn"
        @click="$emit('save-version')"
      >
        <i class="ri-git-branch-line"></i>
        另存新版本
      </button>
    </div>

    <!-- 时间线（横向滚动） -->
    <div class="sr-version-strip__timeline">
      <div
        v-for="(ver, index) in history"
        :key="`${ver.version}-${ver.date}-${index}`"
        class="sr-version-node"
        :class="{
          'is-current': ver.version === currentVersion,
          'is-passed': ver.evaluation === 'pass',
          'is-failed': ver.evaluation === 'fail'
        }"
      >
        <!-- 连接线 -->
        <div v-if="index > 0" class="sr-version-node__connector"></div>

        <!-- 节点圆点 -->
        <div class="sr-version-node__dot">
          <div class="sr-version-node__dot-inner">
            <i v-if="ver.version === currentVersion" class="ri-check-line"></i>
            <i v-else-if="ver.evaluation === 'pass'" class="ri-checkbox-circle-line"></i>
            <i v-else-if="ver.evaluation === 'fail'" class="ri-close-circle-line"></i>
            <i v-else class="ri-time-line"></i>
          </div>
        </div>

        <!-- 版本卡片 -->
        <div class="sr-version-node__card">
          <div class="sr-version-node__meta">
            <span
              class="sr-version-node__tag"
              :class="{
                'is-current': ver.version === currentVersion,
                'is-pass': ver.evaluation === 'pass',
                'is-fail': ver.evaluation === 'fail'
              }"
            >
              {{ ver.version === currentVersion ? '当前' : ver.version }}
            </span>
            <span class="sr-version-node__date">{{ ver.date }}</span>
          </div>

          <div v-if="ver.score !== undefined" class="sr-version-node__score">
            <span
              class="sr-version-node__score-value"
              :class="{
                'is-pass': ver.evaluation === 'pass',
                'is-fail': ver.evaluation === 'fail'
              }"
            >
              {{ ver.score }}分
            </span>
          </div>

          <div v-if="ver.summary" class="sr-version-node__summary">{{ ver.summary }}</div>

          <!-- 操作按钮（仅非当前版本显示） -->
          <div v-if="ver.version !== currentVersion" class="sr-version-node__actions">
            <el-tooltip content="对比" placement="top">
              <el-button size="small" text type="primary" @click.stop="$emit('compare', ver)">
                <i class="ri-git-compare-line"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="回滚" placement="top">
              <el-button size="small" text @click.stop="$emit('rollback', ver)">
                <i class="ri-history-line"></i>
              </el-button>
            </el-tooltip>
            <el-tooltip content="删除" placement="top">
              <el-button size="small" text type="danger" @click.stop="$emit('delete', ver)">
                <i class="ri-delete-bin-line"></i>
              </el-button>
            </el-tooltip>
          </div>
          <div v-else class="sr-version-node__status">
            <i class="ri-edit-3-line"></i>
            编辑中
          </div>
        </div>
      </div>
    </div>

    <!-- 空提示（仅1个版本时） -->
    <div v-if="history.length === 1" class="sr-version-strip__hint">
      <i class="ri-information-line"></i>
      策略保存后，点击「另存新版本」可创建快照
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
    'save-version': []
    compare: [ver: StrategyVersionRecord]
  }>()
</script>

<style lang="scss" scoped>
  // ─── 版本历史横向条 ───
  .sr-version-strip {
    margin-bottom: 14px;
    overflow: hidden;
    border-radius: var(--radius-lg);
    transition: box-shadow 0.25s ease;

    &:hover {
      box-shadow: 0 4px 16px rgb(0 0 0 / 6%);

      html.dark & {
        box-shadow: 0 4px 16px rgb(0 0 0 / 20%);
      }
    }
  }

  // ─── 头部 ───
  .sr-version-strip__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    border-bottom: 1px solid rgb(226 232 240 / 50%);

    html.dark & {
      border-color: rgb(71 85 105 / 30%);
    }
  }

  .sr-version-strip__title {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-900);

    html.dark & {
      color: var(--art-gray-800);
    }

    i {
      font-size: 15px;
      color: var(--art-gray-700);

      html.dark & {
        color: var(--art-gray-700);
      }
    }
  }

  .sr-version-strip__count {
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
    color: var(--art-gray-600);
    background: rgb(148 163 184 / 12%);
    border-radius: var(--radius-lg);

    html.dark & {
      color: var(--art-gray-600);
      background: rgb(71 85 105 / 30%);
    }
  }

  .sr-version-strip__save-btn {
    display: inline-flex;
    gap: 5px;
    align-items: center;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
    color: var(--art-primary);
    cursor: pointer;
    background: rgb(37 99 235 / 8%);
    border: 1px solid rgb(37 99 235 / 15%);
    border-radius: 8px;
    transition: all 0.2s ease;

    i {
      font-size: 13px;
    }

    &:hover {
      background: rgb(37 99 235 / 14%);
      border-color: rgb(37 99 235 / 25%);
      box-shadow: 0 2px 6px rgb(37 99 235 / 12%);
      transform: translateY(-1px);
    }

    &:active {
      transform: translateY(0);
    }

    html.dark & {
      color: var(--art-primary);
      background: rgb(59 130 246 / 10%);
      border-color: rgb(59 130 246 / 20%);

      &:hover {
        background: rgb(59 130 246 / 16%);
        border-color: rgb(59 130 246 / 30%);
      }
    }
  }

  // ─── 时间线 ───
  .sr-version-strip__timeline {
    display: flex;
    gap: 0;
    align-items: flex-start;
    padding: 16px;
    overflow-x: auto;
    scroll-behavior: smooth;

    // 隐藏滚动条但保持功能
    scrollbar-width: thin;
    scrollbar-color: rgb(148 163 184 / 30%) transparent;

    &::-webkit-scrollbar {
      height: 4px;
    }

    &::-webkit-scrollbar-track {
      background: transparent;
    }

    &::-webkit-scrollbar-thumb {
      background: rgb(148 163 184 / 30%);
      border-radius: var(--radius-xs);
    }
  }

  // ─── 版本节点 ───
  .sr-version-node {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 160px;
    max-width: 200px;

    &:first-child {
      .sr-version-node__connector {
        display: none;
      }
    }

    // 连接线
    &__connector {
      position: absolute;
      top: 15px;
      right: 100%;
      width: 20px;
      height: 2px;
      background: linear-gradient(to right, rgb(203 213 225 / 50%), rgb(203 213 225 / 20%));

      html.dark & {
        background: linear-gradient(to right, rgb(71 85 105 / 50%), rgb(71 85 105 / 20%));
      }
    }

    // 圆点
    &__dot {
      position: relative;
      z-index: 1;
    }

    &__dot-inner {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      background: var(--art-gray-100);
      border: 2px solid var(--default-border);
      border-radius: 50%;
      transition: all 0.2s ease;

      html.dark & {
        background: var(--art-gray-200);
        border-color: var(--art-gray-900);
      }

      i {
        font-size: 13px;
        color: var(--art-gray-600);
      }
    }

    // 当前版本高亮
    &.is-current {
      .sr-version-node__dot-inner {
        background: rgb(59 130 246 / 10%);
        border-color: var(--art-primary);
        box-shadow: 0 0 0 4px rgb(59 130 246 / 12%);

        html.dark & {
          background: rgb(59 130 246 / 15%);
          border-color: var(--art-primary);
          box-shadow: 0 0 0 4px rgb(59 130 246 / 15%);
        }

        i {
          color: var(--art-primary);
        }
      }
    }

    // 通过状态
    &.is-passed {
      .sr-version-node__dot-inner {
        background: rgb(103 194 58 / 10%);
        border-color: var(--art-success);

        i {
          color: var(--art-success);
        }

        html.dark & {
          background: rgb(103 194 58 / 12%);
          border-color: var(--art-success);

          i {
            color: var(--art-success);
          }
        }
      }
    }

    // 失败状态
    &.is-failed {
      .sr-version-node__dot-inner {
        background: rgb(245 108 108 / 10%);
        border-color: var(--art-error);

        i {
          color: var(--art-error);
        }

        html.dark & {
          background: rgb(245 108 108 / 12%);
          border-color: var(--art-error);

          i {
            color: var(--art-error);
          }
        }
      }
    }

    // 版本卡片
    &__card {
      width: 100%;
      padding: 10px 12px;
      margin-top: 10px;
      text-align: center;
      background: var(--art-gray-100);
      border: 1px solid rgb(226 232 240 / 60%);
      border-radius: var(--radius-lg);
      transition: all 0.2s ease;

      html.dark & {
        background: rgb(30 41 59 / 50%);
        border-color: rgb(71 85 105 / 30%);
      }

      &:hover {
        border-color: rgb(59 130 246 / 30%);
        box-shadow: 0 2px 8px rgb(0 0 0 / 4%);

        html.dark & {
          border-color: rgb(59 130 246 / 30%);
          box-shadow: 0 2px 8px rgb(0 0 0 / 15%);
        }
      }
    }

    &.is-current &__card {
      background: rgb(59 130 246 / 4%);
      border-color: rgb(59 130 246 / 20%);

      html.dark & {
        background: rgb(59 130 246 / 8%);
        border-color: rgb(59 130 246 / 30%);
      }
    }

    // 元信息
    &__meta {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
      justify-content: center;
    }

    &__tag {
      padding: 2px 8px;
      font-size: 11px;
      font-weight: 600;
      color: var(--art-gray-700);
      background: var(--default-border);
      border-radius: 6px;

      html.dark & {
        color: var(--art-gray-600);
        background: var(--art-gray-900);
      }

      &.is-current {
        color: var(--art-primary);
        background: rgb(59 130 246 / 12%);

        html.dark & {
          color: var(--art-primary);
          background: rgb(59 130 246 / 20%);
        }
      }

      &.is-pass {
        color: var(--art-success);
        background: rgb(103 194 58 / 12%);

        html.dark & {
          color: var(--art-success);
          background: rgb(103 194 58 / 20%);
        }
      }

      &.is-fail {
        color: var(--art-error);
        background: rgb(245 108 108 / 12%);

        html.dark & {
          color: var(--art-error);
          background: rgb(245 108 108 / 20%);
        }
      }
    }

    &__date {
      font-family: var(--quant-font-mono, 'JetBrains Mono', monospace);
      font-size: 11px;
      color: var(--art-gray-600);

      html.dark & {
        color: var(--art-gray-700);
      }
    }

    // 评分
    &__score {
      margin-top: 4px;
    }

    &__score-value {
      font-size: 12px;
      font-weight: 600;
      color: var(--art-gray-600);

      html.dark & {
        color: var(--art-gray-700);
      }

      &.is-pass {
        color: var(--art-success);

        html.dark & {
          color: var(--art-success);
        }
      }

      &.is-fail {
        color: var(--art-error);

        html.dark & {
          color: var(--art-error);
        }
      }
    }

    // 摘要
    &__summary {
      display: -webkit-box;
      margin-top: 4px;
      overflow: hidden;
      font-size: 11px;
      line-height: 1.4;
      color: var(--art-gray-600);
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;

      html.dark & {
        color: var(--art-gray-700);
      }
    }

    // 操作
    &__actions {
      display: flex;
      gap: 2px;
      justify-content: center;
      margin-top: 6px;
    }

    &__status {
      display: inline-flex;
      gap: 3px;
      align-items: center;
      justify-content: center;
      margin-top: 6px;
      font-size: 10px;
      color: var(--art-gray-600);

      i {
        font-size: 11px;
      }

      html.dark & {
        color: var(--art-gray-700);
      }
    }
  }

  // ─── 提示 ───
  .sr-version-strip__hint {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 8px 16px;
    font-size: 11px;
    color: var(--art-gray-600);
    background: rgb(148 163 184 / 5%);
    border-top: 1px solid rgb(226 232 240 / 30%);

    html.dark & {
      color: var(--art-gray-700);
      background: rgb(30 41 59 / 30%);
      border-color: rgb(71 85 105 / 20%);
    }

    i {
      font-size: 12px;
    }
  }
</style>
