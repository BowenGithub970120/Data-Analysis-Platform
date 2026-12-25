<template>
  <Teleport :disabled="embedded" to="body">
    <Transition name="modal-fade">
      <div
        v-if="visible"
        :class="embedded ? 'mooket-embedded' : 'filter-modal-backdrop'"
        @click.self="!embedded && $emit('close', true)"
      >
        <div
          class="filter-modal-shell"
          :style="
            embedded
              ? 'max-width: 100%; height: auto; min-height: 0;'
              : 'max-width: 480px; height: auto; min-height: 300px;'
          "
        >
          <div v-if="!embedded" class="filter-modal-header">
            <div>
              <h2 class="text-base font-semibold text-text-primary">牧集登录</h2>
              <p class="text-xs text-text-muted mt-0.5">扫码或短信登录牧集网站</p>
            </div>
            <button class="filter-modal-close" title="关闭" @click="$emit('close', true)">
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
              >
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          </div>

          <div class="filter-modal-body" style="overflow-y: visible">
            <!-- 错误提示 -->
            <div v-if="qrStatus.error" class="mb-4 text-xs text-danger">
              {{ qrStatus.error }}
            </div>

            <!-- 登录方式选择（未开始时显示） -->
            <div v-if="!qrStatus.status" class="mt-5 flex flex-col gap-3">
              <button
                class="w-full flex items-center gap-3 p-4 rounded-xl border border-primary/30 bg-primary/5 hover:bg-primary/10 transition-all text-left"
                :disabled="openingBrowser"
                @click="$emit('manualLogin')"
              >
                <div class="text-2xl">📱</div>
                <div>
                  <div class="text-sm font-medium text-primary">短信验证码登录</div>
                  <div class="text-xs text-text-muted mt-0.5">在浏览器中输入手机号和验证码</div>
                </div>
              </button>

              <button
                class="w-full flex items-center gap-3 p-4 rounded-xl border border-white/10 bg-white/5 hover:bg-white/10 transition-all text-left"
                :disabled="openingBrowser"
                @click="$emit('openQrcode')"
              >
                <div class="text-2xl">📷</div>
                <div>
                  <div class="text-sm font-medium text-text-primary">牧集APP扫码登录</div>
                  <div class="text-xs text-text-muted mt-0.5">用牧集APP扫描浏览器中的二维码</div>
                </div>
              </button>
            </div>

            <!-- 登录状态显示 -->
            <div v-else class="mt-5 flex flex-col items-center py-4">
              <!-- 等待登录中 -->
              <div v-if="qrStatus.status === 'running'" class="flex flex-col items-center">
                <div class="text-4xl mb-3 animate-pulse">🔔</div>
                <div class="text-sm font-medium text-primary">等待登录...</div>
                <div class="text-xs text-text-muted mt-1 text-center max-w-[300px]">
                  {{ qrStatus.message || '请在浏览器中完成登录' }}
                </div>
                <div class="mt-3 text-xs text-text-muted/60">登录成功后会自动保存认证数据</div>
              </div>

              <!-- 登录成功 -->
              <div
                v-else-if="qrStatus.status === 'completed' || qrStatus.status === 'logged_in'"
                class="flex flex-col items-center"
              >
                <div class="text-5xl mb-3">✅</div>
                <div class="text-sm font-medium text-success">登录成功！</div>
                <div class="text-xs text-text-muted mt-1">{{ qrStatus.message }}</div>
              </div>

              <!-- 错误 -->
              <div v-else-if="qrStatus.status === 'error'" class="flex flex-col items-center">
                <div class="text-4xl mb-3">❌</div>
                <div class="text-sm font-medium text-danger">登录失败</div>
                <div class="text-xs text-text-muted mt-1 text-center">{{ qrStatus.message }}</div>
                <button
                  class="mt-3 px-4 py-1.5 rounded-lg text-xs text-primary border border-primary/30 hover:bg-primary/10"
                  @click="$emit('openQrcode')"
                >
                  重试
                </button>
              </div>
            </div>

            <!-- 二维码展示区域 -->
            <div class="mt-4 flex flex-col items-center">
              <div
                v-if="!qrStatus.qrcode_image && !qrStatus.status"
                class="flex flex-col items-center py-2"
              >
                <div v-if="generateQrError" class="mt-3 text-xs text-danger">
                  {{ generateQrError }}
                </div>
              </div>

              <div v-else class="flex flex-col items-center">
                <div class="relative">
                  <img
                    v-if="qrStatus.qrcode_image"
                    :src="qrStatus.qrcode_image"
                    alt="牧集登录二维码"
                    class="w-52 h-52 rounded-xl border-2 border-white/10 shadow-lg"
                    :class="{
                      'opacity-60': qrStatus.status === 'timeout' || qrStatus.status === 'error'
                    }"
                  />
                  <div
                    v-else
                    class="w-52 h-52 flex items-center justify-center bg-white/5 rounded-xl border-2 border-white/10"
                  >
                    <div class="text-3xl animate-pulse">🔔</div>
                  </div>

                  <!-- 已完成遮罩 -->
                  <div
                    v-if="qrStatus.status === 'completed'"
                    class="absolute inset-0 flex items-center justify-center bg-black/50 rounded-xl"
                  >
                    <div class="text-5xl">✅</div>
                  </div>
                  <!-- 过期遮罩 -->
                  <div
                    v-if="qrStatus.status === 'timeout'"
                    class="absolute inset-0 flex items-center justify-center bg-black/50 rounded-xl"
                  >
                    <div class="text-center">
                      <div class="text-3xl mb-1">⏰</div>
                      <div class="text-xs text-white/80">已过期</div>
                    </div>
                  </div>
                </div>

                <!-- 状态提示 -->
                <div class="mt-3 flex items-center gap-2">
                  <span
                    class="inline-block w-2.5 h-2.5 rounded-full animate-pulse"
                    :class="{
                      'bg-warning':
                        !qrStatus.status ||
                        qrStatus.status === 'waiting' ||
                        qrStatus.status === 'running',
                      'bg-primary': qrStatus.status === 'scanned',
                      'bg-success':
                        qrStatus.status === 'confirmed' ||
                        qrStatus.status === 'completed' ||
                        qrStatus.status === 'logged_in',
                      'bg-danger': qrStatus.status === 'timeout' || qrStatus.status === 'error'
                    }"
                  />
                  <span
                    class="text-xs"
                    :class="{
                      'text-warning':
                        !qrStatus.status ||
                        qrStatus.status === 'waiting' ||
                        qrStatus.status === 'running',
                      'text-primary': qrStatus.status === 'scanned',
                      'text-success':
                        qrStatus.status === 'confirmed' ||
                        qrStatus.status === 'completed' ||
                        qrStatus.status === 'logged_in',
                      'text-danger': qrStatus.status === 'timeout' || qrStatus.status === 'error'
                    }"
                  >
                    {{
                      qrStatus.message ||
                      (!qrStatus.status ||
                      qrStatus.status === 'waiting' ||
                      qrStatus.status === 'running'
                        ? '请用牧集APP扫码...'
                        : '扫码登录进行中')
                    }}
                  </span>
                </div>

                <!-- 重新扫码按钮 -->
                <button
                  v-if="qrStatus.status === 'timeout' || qrStatus.status === 'error'"
                  class="mt-3 px-4 py-1.5 rounded-lg text-xs text-primary border border-primary/30 hover:bg-primary/10 transition-all"
                  :disabled="openingBrowser"
                  @click="$emit('openQrcode')"
                >
                  {{ openingBrowser ? '启动中...' : '重新扫码' }}
                </button>
              </div>
            </div>

            <!-- 底部按钮 -->
            <div v-if="!embedded" class="mt-5 flex justify-end gap-2">
              <button
                class="px-3 py-1.5 rounded text-xs text-text-muted border border-white/15 hover:border-white/30"
                @click="$emit('close', true)"
              >
                取消
              </button>
              <button
                class="px-3 py-1.5 rounded text-xs border transition-all"
                :class="
                  qrStatus.status === 'completed' || qrStatus.status === 'logged_in'
                    ? 'text-success border-success/40 bg-success/15 hover:bg-success/25'
                    : 'text-text-muted border-white/15 cursor-not-allowed opacity-50'
                "
                :disabled="qrStatus.status !== 'completed' && qrStatus.status !== 'logged_in'"
                @click="$emit('confirmLogin')"
              >
                确认登录
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
  import { type PropType } from 'vue'
  import type { MooketQrcodeStatus } from '@/api/system/crawler-manage'

  interface QrStatus extends MooketQrcodeStatus {
    error?: string
  }

  defineProps({
    visible: { type: Boolean, required: true },
    qrStatus: { type: Object as PropType<QrStatus>, default: () => ({}) },
    openingBrowser: { type: Boolean, default: false },
    generateQrError: { type: String, default: '' },
    embedded: { type: Boolean, default: false }
  })

  defineEmits<{
    (e: 'close', force: boolean): void
    (e: 'manualLogin'): void
    (e: 'openQrcode'): void
    (e: 'confirmLogin'): void
  }>()
</script>

<style scoped lang="scss">
  .mooket-embedded {
    width: 100%;
  }

  .mooket-embedded .filter-modal-shell {
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  .filter-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 200;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgb(0 0 0 / 55%);
    backdrop-filter: blur(4px);
  }

  .filter-modal-shell {
    display: flex;
    flex-direction: column;
    width: 92vw;
    max-width: 1400px;
    height: 88vh;
    overflow: hidden;
    background: var(--bg-panel, var(--default-box-color, #fff));
    border: 1px solid rgb(255 255 255 / 8%);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-xl);
  }

  .filter-modal-header {
    display: flex;
    flex-shrink: 0;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
    padding: 20px 24px 16px;
    border-bottom: 1px solid rgb(255 255 255 / 6%);
  }

  .filter-modal-close {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    color: var(--text-muted);
    cursor: pointer;
    background: rgb(255 255 255 / 4%);
    border: none;
    border-radius: 8px;
    transition: all 0.15s;
  }

  .filter-modal-close:hover {
    color: var(--el-color-danger);
    background: rgb(245 108 108 / 15%);
  }

  .filter-modal-body {
    flex: 1;
    padding: 20px 24px 24px;
    overflow-y: auto;
  }

  /* 模态过渡动画 */
  .modal-fade-enter-active,
  .modal-fade-leave-active {
    transition: opacity 0.22s ease;
  }

  .modal-fade-enter-active .filter-modal-shell,
  .modal-fade-leave-active .filter-modal-shell {
    transition:
      transform 0.22s ease,
      opacity 0.22s ease;
  }

  .modal-fade-enter-from,
  .modal-fade-leave-to {
    opacity: 0;
  }

  .modal-fade-enter-from .filter-modal-shell,
  .modal-fade-leave-to .filter-modal-shell {
    opacity: 0;
    transform: scale(0.97);
  }
</style>
