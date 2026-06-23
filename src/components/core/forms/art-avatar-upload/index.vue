<template>
  <div class="art-avatar-upload">
    <div class="avatar-preview" @click="openFileSelector">
      <img
        :src="displaySrc"
        class="avatar-image"
        :class="{ 'is-uploading': uploading }"
        alt="avatar"
        @error="handleImgError"
      />
      <div class="avatar-mask">
        <ArtSvgIcon v-if="!uploading" icon="ri:camera-line" class="camera-icon" />
        <span v-if="!uploading" class="upload-text">更换头像</span>
        <div v-else class="uploading-spinner">
          <ArtSvgIcon icon="ri:loader-4-line" class="animate-spin" />
        </div>
      </div>
    </div>
    <input
      ref="fileInputRef"
      type="file"
      accept="image/*"
      style="display: none"
      @change="handleFileChange"
    />
    <div v-if="showTip" class="upload-tip">
      <slot name="tip">
        <span class="text-xs text-g-500">支持 JPG、PNG、WEBP 格式，自动压缩至 500KB 以内</span>
      </slot>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { uploadAttachment } from '@/api/system/common'
  import { compressImage } from '@/utils/file'

  interface UploadAttachmentResult {
    url: string
    objectName: string
    originName: string
    suffix: string
  }

  const getErrorMessage = (error: unknown): string => {
    if (error instanceof Error) return error.message
    return String(error)
  }

  const props = defineProps<{
    modelValue?: string
    defaultAvatar?: string
    showTip?: boolean
    maxSize?: number // KB
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string): void
    (e: 'change', value: string): void
    (e: 'upload-success', data: UploadAttachmentResult): void
  }>()

  const fileInputRef = ref<HTMLInputElement>()
  const uploading = ref(false)
  const imgLoadFailed = ref(false)

  const displayAvatar = computed(() => {
    return props.modelValue || props.defaultAvatar || ''
  })

  const displaySrc = computed(() => {
    return imgLoadFailed.value ? props.defaultAvatar || '' : displayAvatar.value
  })

  const handleImgError = () => {
    imgLoadFailed.value = true
  }

  // modelValue 变化时重置加载失败状态
  watch(
    () => props.modelValue,
    () => {
      imgLoadFailed.value = false
    }
  )

  const openFileSelector = () => {
    if (uploading.value) return
    fileInputRef.value?.click()
  }

  const handleFileChange = async (e: Event) => {
    const input = e.target as HTMLInputElement
    const file = input.files?.[0]

    if (!file) return

    // 验证文件类型
    if (!file.type.startsWith('image/')) {
      ElMessage.warning('请选择图片文件')
      input.value = ''
      return
    }

    // 验证文件大小（原始文件不超过 10MB）
    if (file.size > 10 * 1024 * 1024) {
      ElMessage.warning('图片文件不能超过 10MB')
      input.value = ''
      return
    }

    uploading.value = true

    try {
      // 压缩图片
      const maxSizeKB = props.maxSize || 500
      const compressedFile = await compressImage(file, maxSizeKB)

      // 上传到 Supabase Storage
      // uploadAttachment 直接返回 { url, objectName, originName, suffix }
      const result = await uploadAttachment(compressedFile)

      if (result?.url) {
        emit('update:modelValue', result.url)
        emit('change', result.url)
        emit('upload-success', result)
        ElMessage.success('头像上传成功')
      } else {
        throw new Error('上传成功但未返回 URL')
      }
    } catch (err: unknown) {
      console.error('头像上传失败:', err)
      ElMessage.error(getErrorMessage(err) || '头像上传失败，请重试')
    } finally {
      uploading.value = false
      input.value = ''
    }
  }
</script>

<style scoped lang="scss">
  .art-avatar-upload {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
  }

  .avatar-preview {
    position: relative;
    width: 100px;
    height: 100px;
    overflow: hidden;
    cursor: pointer;
    border: 3px solid var(--el-border-color-lighter);
    border-radius: 50%;
    transition: all 0.3s ease;

    &:hover {
      border-color: var(--el-color-primary);
      transform: scale(1.05);

      .avatar-mask {
        opacity: 1;
      }
    }
  }

  .avatar-image {
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: all 0.3s ease;

    &.is-uploading {
      filter: blur(2px);
    }
  }

  .avatar-mask {
    position: absolute;
    top: 0;
    left: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 100%;
    color: white;
    background: rgb(0 0 0 / 60%);
    opacity: 0;
    transition: opacity 0.3s ease;
  }

  .camera-icon {
    margin-bottom: 4px;
    font-size: 24px;
  }

  .upload-text {
    font-size: 12px;
  }

  .uploading-spinner {
    font-size: 28px;
    color: white;
  }

  .upload-tip {
    max-width: 200px;
    text-align: center;
  }

  .animate-spin {
    animation: spin 1s linear infinite;
  }

  @keyframes spin {
    from {
      transform: rotate(0deg);
    }

    to {
      transform: rotate(360deg);
    }
  }
</style>
