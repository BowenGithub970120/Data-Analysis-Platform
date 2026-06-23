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
    border-radius: 14px;
    transition: box-shadow 0.25s ease;

    &:hover {
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
      html.dark & {
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
      }
    }
  }

  // ─── 头部 ───
  .sr-version-strip__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    border-bottom: 1px solid rgba(226, 232, 240, 0.5);
    html.dark & {
      border-color: rgba(71, 85, 105, 0.3);
    }
  }

  .sr-version-strip__title {
    display: flex;
    align-items: center;
    gap: 8px;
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
    font-size: 11px;
    font-weight: 500;
    color: var(--art-gray-600);
    background: rgba(148, 163, 184, 0.12);
    padding: 2px 8px;
    border-radius: 10px;
    html.dark & {
      color: var(--art-gray-600);
      background: rgba(71, 85, 105, 0.3);
    }
  }

  .sr-version-strip__save-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 12px;
    background: rgba(37, 99, 235, 0.08);
    border: 1px solid rgba(37, 99, 235, 0.15);
    border-radius: 8px;
    font-size: 12px;
    font-weight: 500;
    color: var(--art-primary);
    cursor: pointer;
    transition: all 0.2s ease;

    i {
      font-size: 13px;
    }

    &:hover {
      background: rgba(37, 99, 235, 0.14);
      border-color: rgba(37, 99, 235, 0.25);
      transform: translateY(-1px);
      box-shadow: 0 2px 6px rgba(37, 99, 235, 0.12);
    }
    &:active {
      transform: translateY(0);
    }

    html.dark & {
      background: rgba(59, 130, 246, 0.1);
      border-color: rgba(59, 130, 246, 0.2);
      color: var(--art-primary);
      &:hover {
        background: rgba(59, 130, 246, 0.16);
        border-color: rgba(59, 130, 246, 0.3);
      }
    }
  }

  // ─── 时间线 ───
  .sr-version-strip__timeline {
    display: flex;
    align-items: flex-start;
    gap: 0;
    padding: 16px;
    overflow-x: auto;
    scroll-behavior: smooth;

    // 隐藏滚动条但保持功能
    scrollbar-width: thin;
    scrollbar-color: rgba(148, 163, 184, 0.3) transparent;
    &::-webkit-scrollbar {
      height: 4px;
    }
    &::-webkit-scrollbar-track {
      background: transparent;
    }
    &::-webkit-scrollbar-thumb {
      background: rgba(148, 163, 184, 0.3);
      border-radius: 2px;
    }
  }

  // ─── 版本节点 ───
  .sr-version-node {
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 160px;
    max-width: 200px;
    position: relative;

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
      background: linear-gradient(to right, rgba(203, 213, 225, 0.5), rgba(203, 213, 225, 0.2));
      html.dark & {
        background: linear-gradient(to right, rgba(71, 85, 105, 0.5), rgba(71, 85, 105, 0.2));
      }
    }

    // 圆点
    &__dot {
      position: relative;
      z-index: 1;
    }

    &__dot-inner {
      width: 28px;
      height: 28px;
      border-radius: 50%;
      background: var(--art-gray-100);
      border: 2px solid var(--default-border);
      display: flex;
      align-items: center;
      justify-content: center;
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
        background: rgba(59, 130, 246, 0.1);
        border-color: var(--art-primary);
        box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.12);
        html.dark & {
          background: rgba(59, 130, 246, 0.15);
          border-color: var(--art-primary);
          box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.15);
        }
        i {
          color: var(--art-primary);
        }
      }
    }

    // 通过状态
    &.is-passed {
      .sr-version-node__dot-inner {
        background: rgba(103, 194, 58, 0.1);
        border-color: var(--art-success);
        i {
          color: var(--art-success);
        }
        html.dark & {
          background: rgba(103, 194, 58, 0.12);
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
        background: rgba(245, 108, 108, 0.1);
        border-color: var(--art-error);
        i {
          color: var(--art-error);
        }
        html.dark & {
          background: rgba(245, 108, 108, 0.12);
          border-color: var(--art-error);
          i {
            color: var(--art-error);
          }
        }
      }
    }

    // 版本卡片
    &__card {
      margin-top: 10px;
      padding: 10px 12px;
      background: var(--art-gray-100);
      border: 1px solid rgba(226, 232, 240, 0.6);
      border-radius: 10px;
      width: 100%;
      text-align: center;
      transition: all 0.2s ease;
      html.dark & {
        background: rgba(30, 41, 59, 0.5);
        border-color: rgba(71, 85, 105, 0.3);
      }

      &:hover {
        border-color: rgba(59, 130, 246, 0.3);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
        html.dark & {
          border-color: rgba(59, 130, 246, 0.3);
          box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
        }
      }
    }

    &.is-current &__card {
      background: rgba(59, 130, 246, 0.04);
      border-color: rgba(59, 130, 246, 0.2);
      html.dark & {
        background: rgba(59, 130, 246, 0.08);
        border-color: rgba(59, 130, 246, 0.3);
      }
    }

    // 元信息
    &__meta {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      flex-wrap: wrap;
    }

    &__tag {
      font-size: 11px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 6px;
      background: var(--default-border);
      color: var(--art-gray-700);
      html.dark & {
        background: var(--art-gray-900);
        color: var(--art-gray-600);
      }

      &.is-current {
        background: rgba(59, 130, 246, 0.12);
        color: var(--art-primary);
        html.dark & {
          background: rgba(59, 130, 246, 0.2);
          color: var(--art-primary);
        }
      }
      &.is-pass {
        background: rgba(103, 194, 58, 0.12);
        color: var(--art-success);
        html.dark & {
          background: rgba(103, 194, 58, 0.2);
          color: var(--art-success);
        }
      }
      &.is-fail {
        background: rgba(245, 108, 108, 0.12);
        color: var(--art-error);
        html.dark & {
          background: rgba(245, 108, 108, 0.2);
          color: var(--art-error);
        }
      }
    }

    &__date {
      font-size: 11px;
      color: var(--art-gray-600);
      font-family: var(--quant-font-mono, 'JetBrains Mono', monospace);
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
      margin-top: 4px;
      font-size: 11px;
      color: var(--art-gray-600);
      line-height: 1.4;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
      html.dark & {
        color: var(--art-gray-700);
      }
    }

    // 操作
    &__actions {
      display: flex;
      justify-content: center;
      gap: 2px;
      margin-top: 6px;
    }

    &__status {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 3px;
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
    align-items: center;
    gap: 6px;
    padding: 8px 16px;
    font-size: 11px;
    color: var(--art-gray-600);
    background: rgba(148, 163, 184, 0.05);
    border-top: 1px solid rgba(226, 232, 240, 0.3);
    html.dark & {
      color: var(--art-gray-700);
      background: rgba(30, 41, 59, 0.3);
      border-color: rgba(71, 85, 105, 0.2);
    }

    i {
      font-size: 12px;
    }
  }
</style>
