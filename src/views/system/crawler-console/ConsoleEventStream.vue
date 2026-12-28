<template>
  <section class="cc-stream" aria-label="实时事件流">
    <header class="cc-stream__head">
      <span class="cc-stream__title">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          aria-hidden="true"
        >
          <polyline points="4 17 10 11 4 5" />
          <line x1="12" y1="19" x2="20" y2="19" />
        </svg>
        实时事件流
      </span>
      <span class="cc-stream__badge">STREAM</span>
    </header>
    <div class="cc-stream__body">
      <div v-if="events.length === 0" class="cc-stream__empty">
        <span class="cc-stream__dot" />
        就绪 · 操作后在此实时回显
      </div>
      <div v-for="event in events" :key="event.id" class="cc-stream__item">
        <span class="cc-stream__time mono">{{ event.time }}</span>
        <span class="cc-stream__msg">{{ event.text }}</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleEventStream — 左栏底部实时事件流（重设计新增）
   * 消费 index.vue 的真实 echoMessage（所有操作指令回显），不新增接口、不伪造状态；
   * 既填充左栏剩余高度、消除左右失衡空白，又提供可追溯的操作反馈。
   */
  import { ref, watch } from 'vue'

  interface StreamEvent {
    id: number
    time: string
    text: string
  }

  const props = withDefaults(
    defineProps<{
      message?: string | null
    }>(),
    { message: null }
  )

  const events = ref<StreamEvent[]>([])
  let seq = 0

  watch(
    () => props.message,
    (text) => {
      if (!text) return
      const now = new Date()
      events.value.unshift({
        id: ++seq,
        time: now.toTimeString().slice(0, 8),
        text
      })
      if (events.value.length > 30) events.value.length = 30
    }
  )
</script>

<style scoped lang="scss">
  .cc-stream {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-height: 0;
    overflow: hidden;
    background: linear-gradient(180deg, var(--cc-surface-1), var(--cc-surface-2));
    border: 1px solid var(--cc-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--cc-shadow);
  }

  .cc-stream__head {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: space-between;
    padding: 12px 12px 8px;
    border-bottom: 1px solid var(--cc-border-soft);
  }

  .cc-stream__title {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 12px;
    font-weight: 700;
    color: var(--cc-ink-1);

    svg {
      width: 14px;
      height: 14px;
      color: var(--cc-accent);
    }
  }

  .cc-stream__badge {
    font-family: var(--cc-font-mono);
    font-size: 10px;
    font-weight: 700;
    color: var(--cc-ink-3);
    letter-spacing: 0.12em;
  }

  .cc-stream__body {
    flex: 1;
    min-height: 0;
    padding: 8px 12px 12px;
    overflow-y: auto;
  }

  .cc-stream__empty {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 20px 0;
    font-size: 12px;
    color: var(--cc-ink-3);
  }

  .cc-stream__dot {
    width: 6px;
    height: 6px;
    background: var(--cc-success);
    border-radius: 50%;
    box-shadow: 0 0 8px var(--cc-success);
  }

  .cc-stream__item {
    display: grid;
    grid-template-columns: 54px minmax(0, 1fr);
    gap: 8px;
    padding: 8px 0;
    font-size: 11px;
    line-height: 1.45;
    border-bottom: 1px dashed var(--cc-border-soft);
  }

  .cc-stream__time {
    font-size: 10px;
    font-variant-numeric: tabular-nums;
    color: var(--cc-ink-4);
  }

  .cc-stream__msg {
    color: var(--cc-ink-2);
    word-break: break-word;
  }
</style>
