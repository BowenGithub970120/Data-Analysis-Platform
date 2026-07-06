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
    flex-wrap: wrap;
    gap: 0;
    align-items: center;
  }

  // ── 主线步骤：pill 容器 ──
  .apg-stage-group {
    display: inline-flex;
    gap: 2px;
    align-items: center;
    padding: 3px;
    background: rgb(248 250 252 / 90%);
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: 12px;
  }

  .apg-stage-sep {
    flex-shrink: 0;
    width: 1px;
    height: 14px;
    pointer-events: none;
    background: rgb(148 163 184 / 22%);
  }

  .apg-stage-btn {
    position: relative;
    display: inline-flex;
    gap: 5px;
    align-items: center;
    padding: 5px 13px;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-500);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 1px solid transparent;
    border-radius: var(--radius-md);
    transition: all 0.18s ease;

    &__num {
      display: inline-flex;
      flex-shrink: 0;
      align-items: center;
      justify-content: center;
      width: 18px;
      height: 18px;
      font-size: 10px;
      font-weight: 700;
      color: var(--art-gray-500);
      background: rgb(148 163 184 / 15%);
      border-radius: 50%;
      transition: all 0.18s ease;
    }

    &:hover:not(.is-active) {
      color: var(--el-color-primary);
      background: rgb(59 130 246 / 6%);

      .apg-stage-btn__num {
        color: var(--el-color-primary);
        background: rgb(59 130 246 / 14%);
      }
    }

    &.is-active {
      color: var(--text-inverse);
      background: linear-gradient(135deg, #2563eb, #3b82f6);
      border-color: rgb(37 99 235 / 20%);
      box-shadow: 0 2px 8px rgb(37 99 235 / 20%);

      .apg-stage-btn__num {
        color: var(--text-inverse);
        background: rgb(255 255 255 / 25%);
      }
    }

    &.is-done:not(.is-active) {
      color: #059669;

      .apg-stage-btn__num {
        color: #059669;
        background: rgb(16 185 129 / 14%);
      }
    }
  }

  // ── 扩展子项分隔竖线 ─────────────────────────────
  .apg-ext-sep {
    display: inline-block;
    flex-shrink: 0;
    width: 1px;
    height: 20px;
    margin: 0 10px;
    background: rgb(148 163 184 / 25%);
  }

  // ── 扩展子项列表（常驻，不折叠）────────────────────
  .apg-ext-list {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 3px;
    align-items: center;
  }

  .apg-ext-btn {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-500);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    transition: all 0.15s ease;

    i {
      font-size: 13px;
    }

    &:hover {
      color: var(--el-color-primary);
      background: rgb(59 130 246 / 6%);
    }

    &.is-active {
      color: var(--el-color-primary);
      background: rgb(59 130 246 / 8%);
      border-color: rgb(59 130 246 / 30%);
    }
  }

  // ── 暗色模式适配 ─────────────────────────────────────
  html.dark & {
    .apg-stage-group {
      background: rgb(30 41 59 / 70%);
      border-color: rgb(255 255 255 / 8%);
    }

    .apg-stage-sep {
      background: rgb(255 255 255 / 10%);
    }

    .apg-ext-sep {
      background: rgb(255 255 255 / 12%);
    }

    .apg-stage-btn {
      color: var(--art-gray-400);

      &__num {
        color: var(--art-gray-400);
        background: rgb(255 255 255 / 8%);
      }

      &:hover:not(.is-active) {
        background: rgb(59 130 246 / 10%);

        .apg-stage-btn__num {
          background: rgb(59 130 246 / 18%);
        }
      }

      &.is-done:not(.is-active) {
        color: #34d399;

        .apg-stage-btn__num {
          color: #34d399;
          background: rgb(52 211 153 / 15%);
        }
      }
    }

    .apg-ext-btn {
      color: var(--art-gray-400);

      &:hover {
        background: rgb(59 130 246 / 10%);
      }

      &.is-active {
        background: rgb(59 130 246 / 12%);
        border-color: rgb(59 130 246 / 35%);
      }
    }
  }
</style>
