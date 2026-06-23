<template>
  <div class="auth-cosmos-page relative w-full h-screen overflow-hidden">
    <div class="auth-cosmos-bg" />
    <LoginParticlesBg />
    <AuthTopBar class="auth-topbar-dark" />

    <div class="auth-right-wrap">
        <div class="form">
          <h3 class="title">{{ $t('forgetPassword.title') }}</h3>
          <p class="sub-title">{{ $t('forgetPassword.subTitle') }}</p>
          <div class="mt-5">
            <span v-if="showInputLabel" class="input-label">账号</span>
            <ElInput
              v-model.trim="username"
              class="custom-height"
              :placeholder="$t('forgetPassword.placeholder')"
            />
          </div>

          <div style="margin-top: 15px">
            <ElButton
              v-ripple
              class="w-full custom-height"
              type="primary"
              :loading="loading"
              @click="register"
            >
              {{ $t('forgetPassword.submitBtnText') }}
            </ElButton>
          </div>

          <div style="margin-top: 15px">
            <ElButton class="w-full custom-height" plain @click="toLogin">
              {{ $t('forgetPassword.backBtnText') }}
            </ElButton>
          </div>
        </div>
      </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ForgetPassword' })

  const router = useRouter()
  const showInputLabel = ref(false)

  const username = ref('')
  const loading = ref(false)

  const register = async () => {}

  const toLogin = () => {
    router.push({ name: 'Login' })
  }
</script>

<style scoped>
  @import '../login/style.css';
</style>

<style lang="scss">
  @import '../cosmos-form.css';
</style>
