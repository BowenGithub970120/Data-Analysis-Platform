<template>
  <div class="tq-panel">
    <div class="tq-panel__header">
      <h4><i class="ri-stack-line"></i> 异步任务队列</h4>
      <p class="tq-panel__desc">Celery-like 进程内任务队列，支持优先级与重试</p>
    </div>

    <el-form :inline="true" class="tq-panel__form">
      <el-form-item label="Handler 名称">
        <el-input v-model="handlerName" placeholder="如 backtest_runner" style="width: 200px" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="registering" @click="handleRegister">
          <i class="ri-add-line"></i> 注册 Handler
        </el-button>
        <el-button @click="loadStats">
          <i class="ri-refresh-line"></i> 刷新统计
        </el-button>
      </el-form-item>
    </el-form>

    <div v-if="loading" class="tq-panel__loading">
      <el-skeleton :rows="3" animated />
    </div>

    <div v-else-if="stats" class="tq-panel__result">
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">等待中</div>
            <div class="metric-card__value">{{ stats.by_status.pending || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">运行中</div>
            <div class="metric-card__value">{{ stats.by_status.running || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">已完成</div>
            <div class="metric-card__value">{{ stats.by_status.success || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">已失败</div>
            <div class="metric-card__value">{{ stats.by_status.failed || 0 }}</div>
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="16" class="tq-panel__row">
        <el-col :span="12">
          <div class="metric-card">
            <div class="metric-card__label">最大并发</div>
            <div class="metric-card__value metric-card__value--small">
              {{ stats.max_concurrent }}
            </div>
          </div>
        </el-col>
        <el-col :span="12">
          <div class="metric-card">
            <div class="metric-card__label">队列总任务</div>
            <div class="metric-card__value metric-card__value--small">
              {{ stats.total }}
            </div>
          </div>
        </el-col>
      </el-row>

      <el-alert
        class="tq-panel__hint"
        :title="`当前队列深度 ${stats.queue_size}，处理器数 ${stats.max_concurrent}`"
        type="info"
        :closable="false"
        show-icon
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * TaskQueueTab — 异步任务队列 Tab
   * T3 增强：默认使用 dispatchTask 派发真实回测任务（携带演示用 returns），
   *          替代之前的 registerTestHandler 调用。
   */
  import { ref, onMounted } from 'vue'
  import { ElMessage } from 'element-plus'
  import { getQueueStats, registerTestHandler, dispatchTask } from '@/api/quant/advanced'
  import type { TaskQueueStats } from '@/api/quant/advanced'

  const handlerName = ref('backtest_runner')
  const stats = ref<TaskQueueStats | null>(null)
  const loading = ref(false)
  const registering = ref(false)

  const loadStats = async () => {
    loading.value = true
    try {
      stats.value = await getQueueStats()
    } catch (e) {
      ElMessage.error(`加载队列统计失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }

  // 生成一段确定性演示数据（仅用于派发任务验证链路；真实生产请传入实际回测数据）
  const buildDemoParams = (): Record<string, unknown> => {
    const n = 60
    const returns: number[] = []
    let seed = 1
    for (let i = 0; i < n; i++) {
      seed = (seed * 9301 + 49297) % 233280
      const r = ((seed / 233280) - 0.5) * 0.04 // 约 ±2% 随机收益
      returns.push(Number(r.toFixed(6)))
    }
    return { returns }
  }

  const handleRegister = async () => {
    if (!handlerName.value.trim()) {
      ElMessage.warning('请输入 Handler 名称')
      return
    }
    registering.value = true
    try {
      // 1. 确保 handler 已注册（首次派发时注册）
      await registerTestHandler({ name: handlerName.value.trim() })
      // 2. T3: 派发真实任务（携带演示参数）以验证完整链路
      const dispatched = await dispatchTask({
        name: handlerName.value.trim(),
        params: buildDemoParams(),
        priority: 3
      })
      ElMessage.success(`已派发任务：${dispatched.task_id.slice(0, 8)}…`)
      await loadStats()
    } catch (e) {
      ElMessage.error(`派发失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      registering.value = false
    }
  }

  onMounted(() => {
    loadStats()
  })
</script>

<style lang="scss" scoped>
  .tq-panel {
    padding: var(--space-md);

    &__header h4 {
      display: flex;
      align-items: center;
      gap: var(--space-xs);
      font-size: 16px;
      font-weight: 600;
    }

    &__desc {
      margin: var(--space-xs) 0 var(--space-md);
      color: var(--text-secondary);
      font-size: 13px;
    }

    &__form {
      margin-bottom: var(--space-md);
    }

    &__loading {
      padding: var(--space-xl) 0;
    }

    &__row {
      margin-top: var(--space-md);
    }

    &__hint {
      margin-top: var(--space-md);
    }
  }

  .metric-card {
    padding: var(--space-md);
    border-radius: var(--radius-md);
    background: var(--bg-card, var(--art-gray-100, #f5f7fa));
    border: 1px solid var(--art-border-color, var(--art-gray-200, #ebeef5));

    &__label {
      color: var(--text-secondary);
      font-size: 12px;
    }

    &__value {
      margin-top: var(--space-xs);
      color: var(--text-primary);
      font-size: 20px;
      font-weight: 600;

      &--small {
        font-size: 18px;
      }
    }
  }
</style>
