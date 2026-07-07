<template>
  <div class="mon-section glass-card">
    <div class="mon-section__header">
      <h2><i class="ri-shield-flash-line"></i> 熔断器状态</h2>
      <div style="display: flex; gap: 12px; align-items: center">
        <el-tag :type="breakerOpenCount > 0 ? 'danger' : 'success'" size="small">
          {{ breakerOpenCount > 0 ? `${breakerOpenCount} 个已熔断` : '全部正常' }}
        </el-tag>
        <el-button size="small" @click="loadCircuitBreakers">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>
    </div>

    <QuantEmptyState v-if="breakerLoading" type="loading" />

    <QuantEmptyState
      v-else-if="breakers.length === 0"
      type="no-data"
      title="暂无熔断器数据"
      description="后端端点可能尚未就绪"
      icon="ri-information-line"
    />

    <div v-else class="mon-breaker-grid">
      <div
        v-for="breaker in breakers"
        :key="breaker.name"
        class="mon-breaker-card"
        :class="{
          'is-open': breaker.state === 'OPEN',
          'is-half-open': breaker.state === 'HALF_OPEN',
          'is-closed': breaker.state === 'CLOSED'
        }"
      >
        <div class="mon-breaker-card__header">
          <span class="mon-breaker-card__name">{{ breaker.name }}</span>
          <el-tag :type="breakerStateTagType(breaker.state)" size="small" effect="dark">
            {{ breakerStateLabel(breaker.state) }}
          </el-tag>
        </div>
        <div class="mon-breaker-card__stats">
          <div class="mon-breaker-stat">
            <span class="mon-breaker-stat__label">熔断次数</span>
            <strong class="mon-breaker-stat__value">{{ breaker.trip_count }}</strong>
          </div>
          <div class="mon-breaker-stat">
            <span class="mon-breaker-stat__label">拒绝次数</span>
            <strong class="mon-breaker-stat__value">{{ breaker.reject_count }}</strong>
          </div>
          <div class="mon-breaker-stat">
            <span class="mon-breaker-stat__label">失败计数</span>
            <strong
              class="mon-breaker-stat__value"
              :class="{ 'is-danger': breaker.failure_count > 0 }"
            >
              {{ breaker.failure_count }}
            </strong>
          </div>
          <div class="mon-breaker-stat">
            <span class="mon-breaker-stat__label">成功计数</span>
            <strong class="mon-breaker-stat__value">{{ breaker.success_count }}</strong>
          </div>
        </div>
        <div v-if="breaker.last_failure_time" class="mon-breaker-card__last-failure">
          <i class="ri-error-warning-line"></i>
          最近失败: {{ breaker.last_failure_time }}
        </div>
        <div class="mon-breaker-card__actions">
          <el-button
            v-if="breaker.state === 'CLOSED'"
            size="small"
            type="danger"
            plain
            @click="triggerBreaker(breaker.name)"
          >
            <i class="ri-shield-off-line"></i> 手动熔断
          </el-button>
          <el-button v-else size="small" type="success" plain @click="resetBreaker(breaker.name)">
            <i class="ri-shield-check-line"></i> 手动恢复
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { useMonitorBreakers } from '../composables/useMonitorBreakers'

  const {
    breakers,
    breakerLoading,
    breakerOpenCount,
    breakerStateTagType,
    breakerStateLabel,
    loadCircuitBreakers,
    triggerBreaker,
    resetBreaker
  } = useMonitorBreakers()

  onMounted(() => {
    loadCircuitBreakers()
  })
</script>

<style lang="scss" scoped>
  .mon-breaker-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }

  .mon-breaker-card {
    padding: 16px;
    background: var(--el-bg-color-page, var(--art-gray-200));
    border: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    border-radius: 8px;
    transition: all 0.3s;

    &.is-closed {
      border-left: 4px solid var(--el-color-success, var(--art-success));
    }

    &.is-half-open {
      border-left: 4px solid var(--el-color-warning, var(--art-warning));
    }

    &.is-open {
      background: var(--el-color-danger-light-9, var(--art-gray-100));
      border-left: 4px solid var(--el-color-danger, var(--art-error));
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
    }

    &__name {
      font-size: 14px;
      font-weight: 600;
      text-transform: uppercase;
    }

    &__stats {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }

    &__last-failure {
      display: flex;
      gap: 4px;
      align-items: center;
      margin-top: 10px;
      font-size: 12px;
      color: var(--el-text-color-placeholder);
    }

    &__actions {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      padding-top: 10px;
      margin-top: 12px;
      border-top: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    }
  }

  .mon-breaker-stat {
    &__label {
      display: block;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }

    &__value {
      font-size: 18px;
      font-weight: 700;

      &.is-danger {
        color: var(--el-color-danger, var(--art-error));
      }
    }
  }
</style>
