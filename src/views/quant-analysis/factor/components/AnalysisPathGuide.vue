<template>
  <div class="apg-wrap" role="navigation" aria-label="研究模式切换">
    <!-- ── 一行布局：4 步主线 + 当前阶段扩展子项 ───────── -->
    <div class="apg-row">
      <!-- 4 步主线 pill 容器 -->
      <div class="apg-stage-group">
        <template v-for="(stage, idx) in RESEARCH_STAGES" :key="stage.key">
          <button
            class="apg-stage-btn"
            :class="{
              'is-active': activeMode === stage.key,
              'is-done': completedSteps.has(stage.key)
            }"
            :title="stage.description"
            @click="emit('jump', stage.key)"
          >
            <span class="apg-stage-btn__num">
              <i v-if="completedSteps.has(stage.key)" class="ri-check-line" />
              <template v-else>{{ idx + 1 }}</template>
            </span>
            <span class="apg-stage-btn__label">{{ stage.label }}</span>
          </button>
          <span v-if="idx < RESEARCH_STAGES.length - 1" class="apg-stage-sep" />
        </template>
      </div>

      <!-- 分隔竖线 + 当前阶段扩展子项 -->
      <template v-if="extensions.length > 0">
        <span class="apg-ext-sep" />
        <div class="apg-ext-list">
          <button
            v-for="ext in extensions"
            :key="ext.key"
            class="apg-ext-btn"
            :class="{ 'is-active': activeMode === ext.key }"
            :title="ext.description"
            @click="emit('jump', ext.key)"
          >
            <i :class="ext.icon" />
            {{ ext.label }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { RESEARCH_STAGES, RESEARCH_MODES } from '../constants/factor-ui'
  import type { ResearchModeKey } from '../constants/factor-ui'

  const props = defineProps<{
    activeMode: ResearchModeKey
    completedSteps: Set<string>
  }>()

  const emit = defineEmits<{
    jump: [key: ResearchModeKey]
  }>()

  /** 当前活跃阶段 */
  const activeStage = computed(() => {
    const mode = RESEARCH_MODES.find((m) => m.key === props.activeMode)
    return mode?.stage ?? 'single'
  })

  /** 当前阶段的扩展面板列表（常驻显示，不折叠） */
  const extensions = computed(() =>
    RESEARCH_MODES.filter((m) => m.stage === activeStage.value && m.isExtension)
  )
</script>

<style lang="scss" scoped>
  .apg-wrap {
    display: flex;
    align-items: center;
  }

  // ── 一行横向布局 ────────────────────────
  .apg-row {
    display: inline-flex;
    align-items: center;
    gap: 0;
    flex-wrap: wrap;
  }

  // ── 主线步骤：pill 容器 ──
  .apg-stage-group {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid rgba(148, 163, 184, 0.16);
    background: rgba(248, 250, 252, 0.9);
  }

  .apg-stage-sep {
    width: 1px;
    height: 14px;
    background: rgba(148, 163, 184, 0.22);
    flex-shrink: 0;
    pointer-events: none;
  }

  .apg-stage-btn {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 13px;
    border-radius: 9px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--art-gray-500);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.18s ease;
    white-space: nowrap;

    &__num {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 18px;
      height: 18px;
      border-radius: 50%;
      font-size: 10px;
      font-weight: 700;
      background: rgba(148, 163, 184, 0.15);
      color: var(--art-gray-500);
      transition: all 0.18s ease;
      flex-shrink: 0;
    }

    &:hover:not(.is-active) {
      color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.06);

      .apg-stage-btn__num {
        background: rgba(59, 130, 246, 0.14);
        color: var(--el-color-primary);
      }
    }

    &.is-active {
      color: #fff;
      background: linear-gradient(135deg, #2563eb, #3b82f6);
      border-color: rgba(37, 99, 235, 0.2);
      box-shadow: 0 2px 8px rgba(37, 99, 235, 0.2);

      .apg-stage-btn__num {
        background: rgba(255, 255, 255, 0.25);
        color: #fff;
      }
    }

    &.is-done:not(.is-active) {
      color: #059669;

      .apg-stage-btn__num {
        background: rgba(16, 185, 129, 0.14);
        color: #059669;
      }
    }
  }

  // ── 扩展子项分隔竖线 ─────────────────────────────
  .apg-ext-sep {
    display: inline-block;
    width: 1px;
    height: 20px;
    margin: 0 10px;
    background: rgba(148, 163, 184, 0.25);
    flex-shrink: 0;
  }

  // ── 扩展子项列表（常驻，不折叠）────────────────────
  .apg-ext-list {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    flex-wrap: wrap;
  }

  .apg-ext-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 8px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--art-gray-500);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
    white-space: nowrap;

    i {
      font-size: 13px;
    }

    &:hover {
      color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.06);
    }

    &.is-active {
      color: var(--el-color-primary);
      border-color: rgba(59, 130, 246, 0.3);
      background: rgba(59, 130, 246, 0.08);
    }
  }

  // ── 暗色模式适配 ─────────────────────────────────────
  html.dark & {
    .apg-stage-group {
      background: rgba(30, 41, 59, 0.7);
      border-color: rgba(255, 255, 255, 0.08);
    }

    .apg-stage-sep {
      background: rgba(255, 255, 255, 0.1);
    }

    .apg-ext-sep {
      background: rgba(255, 255, 255, 0.12);
    }

    .apg-stage-btn {
      color: var(--art-gray-400);

      &__num {
        background: rgba(255, 255, 255, 0.08);
        color: var(--art-gray-400);
      }

      &:hover:not(.is-active) {
        background: rgba(59, 130, 246, 0.1);

        .apg-stage-btn__num {
          background: rgba(59, 130, 246, 0.18);
        }
      }

      &.is-done:not(.is-active) {
        color: #34d399;

        .apg-stage-btn__num {
          background: rgba(52, 211, 153, 0.15);
          color: #34d399;
        }
      }
    }

    .apg-ext-btn {
      color: var(--art-gray-400);

      &:hover {
        background: rgba(59, 130, 246, 0.1);
      }

      &.is-active {
        border-color: rgba(59, 130, 246, 0.35);
        background: rgba(59, 130, 246, 0.12);
      }
    }
  }
</style>
