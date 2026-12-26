<template>
  <Teleport :disabled="embedded" to="body">
    <Transition name="mk-fade">
      <div
        v-if="visible"
        :class="embedded ? 'mk-login--embedded' : 'mk-login__backdrop'"
        @click.self="!embedded && emit('close', true)"
      >
        <div class="mk-login__shell" :class="{ 'mk-login__shell--embedded': embedded }">
          <div v-if="!embedded" class="mk-login__header">
            <div>
              <h2 class="mk-login__title">牧集登录</h2>
              <p class="mk-login__subtitle">扫码或短信登录牧集网站</p>
            </div>
            <button
              type="button"
              class="mk-login__icon-btn"
              title="关闭"
              @click="emit('close', true)"
            >
              <ArtSvgIcon icon="ri:close-line" aria-hidden="true" />
            </button>
          </div>

          <div class="mk-login__body">
            <div v-if="qrStatus.error" class="mk-login__error" role="alert">{{
              qrStatus.error
            }}</div>

            <!-- 登录方式选择（未开始时） -->
            <div v-if="!qrStatus.status" class="mk-login__choices">
              <button
                v-for="choice in CHOICES"
                :key="choice.key"
                type="button"
                class="mk-login__choice"
                :disabled="openingBrowser"
                @click="onChoice(choice.event)"
              >
                <span class="mk-login__choice-title">{{ choice.title }}</span>
                <span class="mk-login__choice-sub">{{ choice.sub }}</span>
              </button>
            </div>

            <!-- 登录状态 -->
            <div
              v-else-if="qrStatus.status !== 'waiting' && qrStatus.status !== 'scanned'"
              class="mk-login__status"
              role="status"
              aria-live="polite"
            >
              <p class="mk-login__status-title" :class="`mk-login__status-title--${statusTone}`">
                {{ statusText }}
              </p>
              <p class="mk-login__status-sub">{{ qrStatus.message }}</p>
              <button
                v-if="qrStatus.status === 'error'"
                type="button"
                class="mk-login__retry"
                :disabled="openingBrowser"
                @click="emit('openQrcode')"
              >
                重试
              </button>
            </div>

            <!-- 二维码区域 -->
            <div v-if="qrStatus.qrcode_image" class="mk-login__qr-zone">
              <img
                :src="qrStatus.qrcode_image"
                alt="牧集登录二维码"
                class="mk-login__qr"
                :class="{ 'is-dim': qrStatus.status === 'timeout' || qrStatus.status === 'error' }"
              />
              <span class="mk-login__qr-note">{{
                qrStatus.message || '请用牧集APP扫码，登录后会自动保存'
              }}</span>
            </div>

            <!-- 底部按钮 -->
            <div v-if="!embedded" class="mk-login__footer">
              <button type="button" class="mk-login__cancel" @click="emit('close', true)"
                >取消</button
              >
              <button
                type="button"
                class="mk-login__confirm"
                :class="{ 'is-ok': loginDone }"
                :disabled="!loginDone"
                @click="emit('confirmLogin')"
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
  /**
   * MooketLoginDialog — 牧集登录弹窗（改写：去 emoji / 旧视觉残留，props/emits 契约不变）
   * 双形态：standalone（ConsoleMooketPanel「授权」）与 embedded（ConsoleSettingsBody mooket-auth 域共用）。
   */
  import { computed } from 'vue'
  import type { PropType } from 'vue'
  import type { MooketQrcodeStatus } from '@/api/system/crawler-manage'

  interface QrStatus extends MooketQrcodeStatus {
    error?: string
  }

  const props = defineProps({
    visible: { type: Boolean, required: true },
    qrStatus: { type: Object as PropType<QrStatus>, default: () => ({}) },
    openingBrowser: { type: Boolean, default: false },
    generateQrError: { type: String, default: '' },
    embedded: { type: Boolean, default: false }
  })

  const emit = defineEmits<{
    (e: 'close', force: boolean): void
    (e: 'manualLogin'): void
    (e: 'openQrcode'): void
    (e: 'confirmLogin'): void
  }>()

  const CHOICES = [
    {
      key: 'manual',
      event: 'manualLogin' as const,
      title: '短信验证码登录',
      sub: '在浏览器中输入手机号和验证码'
    },
    {
      key: 'qr',
      event: 'openQrcode' as const,
      title: '牧集APP扫码登录',
      sub: '用牧集APP扫描浏览器中的二维码'
    }
  ]

  const loginDone = computed(
    () => props.qrStatus.status === 'completed' || props.qrStatus.status === 'logged_in'
  )

  function onChoice(event: 'manualLogin' | 'openQrcode'): void {
    if (event === 'manualLogin') emit('manualLogin')
    else emit('openQrcode')
  }

  const statusText = computed(() => {
    if (loginDone.value) return '登录成功'
    if (props.qrStatus.status === 'error') return '登录失败'
    return '等待登录...'
  })

  const statusTone = computed(() => {
    if (loginDone.value) return 'ok'
    if (props.qrStatus.status === 'error') return 'fail'
    return 'running'
  })
</script>

<style scoped lang="scss" src="./mooket-login-dialog.scss"></style>
<style scoped lang="scss" src="./mooket-login-dialog-status.scss"></style>
