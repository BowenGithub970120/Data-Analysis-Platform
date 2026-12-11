<template>
  <Teleport to="body">
    <div
      style="
        position: fixed;
        top: 0;
        left: 0;
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
        width: 100vw;
        height: 100vh;
        background: rgb(0 0 0 / 50%);
        backdrop-filter: blur(4px);
      "
      @click.self="$emit('close')"
    >
      <div class="glass-card w-[580px] max-h-[85vh] overflow-y-auto p-6 relative">
        <!-- Header -->
        <div class="flex items-center justify-between mb-5">
          <div>
            <h3 class="text-base font-semibold text-text-primary">⚙ 爬虫调度设置</h3>
            <p class="text-xs text-text-muted mt-0.5">定时任务、条数限制与翻译配置</p>
          </div>
          <button
            class="text-text-muted hover:text-text-primary text-lg leading-none"
            @click="$emit('close')"
          >
            ✕
          </button>
        </div>

        <!-- 基础调度配置 -->
        <div class="space-y-4">
          <div class="text-xs font-semibold text-text-muted uppercase tracking-widest mb-2">
            基础调度
          </div>

          <div class="bg-bg-panel rounded-lg p-4 space-y-4">
            <div class="flex items-center justify-between">
              <div>
                <div class="text-sm text-text-primary">启用自动定时爬取</div>
                <div class="text-xs text-text-muted mt-0.5">开启后按设定间隔自动触发</div>
              </div>
              <el-switch v-model="localConfig.enabled" />
            </div>

            <div v-if="localConfig.enabled">
              <label class="text-xs text-text-muted mb-1 block">爬取间隔（小时）</label>
              <el-input-number
                v-model="localConfig.interval_hours"
                :min="1"
                :max="168"
                class="w-full"
              />
              <div class="text-xs text-text-muted mt-1">每隔多少小时自动执行一次全量爬取</div>
            </div>
          </div>

          <!-- 全局条数限制 -->
          <div class="text-xs font-semibold text-text-muted uppercase tracking-widest mt-4 mb-2">
            条数限制
          </div>

          <div class="bg-bg-panel rounded-lg p-4 space-y-4">
            <div>
              <label class="text-xs text-text-muted mb-1 block">全局单次爬取上限（条）</label>
              <el-input-number
                v-model="localConfig.global_limit"
                :min="10"
                :max="1000"
                :step="10"
                class="w-full"
                @change="handleGlobalLimitChange"
              />
              <div class="text-xs text-text-muted mt-1"> 将同步覆盖下方所有数据源的单独限制 </div>
            </div>

            <!-- 各数据源单独限制 -->
            <div v-if="localConfig.show_limit_settings">
              <div class="text-xs text-text-muted mb-2">各数据源单独限制（留空则使用全局值）</div>
              <div class="space-y-2 max-h-[220px] overflow-y-auto pr-1">
                <div
                  v-for="spider in spiderList"
                  :key="spider.key"
                  class="flex items-center justify-between gap-3"
                >
                  <span class="text-sm text-text-secondary truncate flex-1">{{ spider.name }}</span>
                  <el-input-number
                    :model-value="localConfig.per_spider_limits?.[spider.key]"
                    :min="1"
                    :max="1000"
                    :placeholder="`${localConfig.global_limit}`"
                    size="small"
                    style="width: 110px"
                    :controls="false"
                    @change="(val: number | undefined) => handleSpiderLimitChange(spider.key, val)"
                  />
                </div>
              </div>
            </div>

            <div class="flex items-center justify-between">
              <span class="text-sm text-text-secondary">展开各数据源单独设置</span>
              <el-switch v-model="localConfig.show_limit_settings" />
            </div>
          </div>

          <!-- 定时爬取计划（各数据源） -->
          <div class="text-xs font-semibold text-text-muted uppercase tracking-widest mt-4 mb-2">
            数据源定时计划
          </div>

          <div class="bg-bg-panel rounded-lg p-4 space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-sm text-text-secondary">展开各数据源定时配置</span>
              <el-switch v-model="localConfig.show_spider_schedules" />
            </div>

            <template v-if="localConfig.show_spider_schedules">
              <div v-if="spiderSchedules.length === 0" class="text-center py-4">
                <span class="text-xs text-text-muted">暂无定时配置，</span>
                <button
                  class="text-xs text-primary hover:underline"
                  @click="$emit('init-spider-schedules')"
                >
                  点击初始化
                </button>
              </div>

              <div v-else class="space-y-2 max-h-[260px] overflow-y-auto pr-1">
                <div
                  v-for="schedule in spiderSchedules"
                  :key="schedule.spider_name"
                  class="flex items-center justify-between gap-3 py-1.5 border-b border-white/5 last:border-0"
                >
                  <div class="flex items-center gap-2 flex-1 min-w-0">
                    <el-switch
                      :model-value="schedule.enabled"
                      size="small"
                      @change="
                        (val: string | number | boolean) =>
                          $emit('update-spider-schedule', { ...schedule, enabled: Boolean(val) })
                      "
                    />
                    <span class="text-sm text-text-secondary truncate">{{
                      schedule.spider_title
                    }}</span>
                  </div>
                  <div class="flex items-center gap-1.5 shrink-0">
                    <span class="text-xs text-text-muted">每</span>
                    <el-input-number
                      :model-value="schedule.interval_hours"
                      :min="1"
                      :max="168"
                      size="small"
                      style="width: 80px"
                      :controls="false"
                      @change="
                        (val: number | undefined) =>
                          $emit('update-spider-schedule', {
                            ...schedule,
                            interval_hours: val ?? schedule.interval_hours
                          })
                      "
                    />
                    <span class="text-xs text-text-muted">小时</span>
                  </div>
                </div>
              </div>

              <div class="flex justify-end pt-1">
                <el-button size="small" text type="primary" @click="$emit('init-spider-schedules')">
                  重置为默认配置
                </el-button>
              </div>
            </template>
          </div>

          <!-- 翻译配置 -->
          <div class="text-xs font-semibold text-text-muted uppercase tracking-widest mt-4 mb-2">
            翻译服务
          </div>

          <div class="bg-bg-panel rounded-lg p-4 space-y-3">
            <div class="flex items-center justify-between">
              <div>
                <div class="text-sm text-text-primary">翻译引擎</div>
                <div class="text-xs text-text-muted mt-0.5">用于将外文资讯自动翻译为中文</div>
              </div>
              <el-radio-group v-model="localTranslate.engine" size="small">
                <el-radio-button value="baidu">百度</el-radio-button>
                <el-radio-button value="tencent">腾讯</el-radio-button>
              </el-radio-group>
            </div>

            <!-- 百度翻译 -->
            <template v-if="localTranslate.engine === 'baidu'">
              <div>
                <label class="text-xs text-text-muted mb-1 block">百度 APP ID</label>
                <el-input
                  v-model="localTranslate.baidu_app_id"
                  placeholder="从 https://fanyi-api.baidu.com/ 获取"
                  size="small"
                  clearable
                />
              </div>
              <div>
                <label class="text-xs text-text-muted mb-1 block">百度 Secret Key</label>
                <el-input
                  v-model="localTranslate.baidu_secret"
                  type="password"
                  show-password
                  placeholder="百度翻译 Secret Key"
                  size="small"
                  clearable
                />
              </div>
              <div class="text-xs text-text-muted bg-primary/5 rounded p-2">
                每月免费 5 万字符，QPS=1，注册地址：
                <a
                  href="https://fanyi-api.baidu.com/"
                  target="_blank"
                  class="text-primary underline"
                  >fanyi-api.baidu.com</a
                >
              </div>
            </template>

            <!-- 腾讯翻译 -->
            <template v-else>
              <div>
                <label class="text-xs text-text-muted mb-1 block">腾讯 Secret ID</label>
                <el-input
                  v-model="localTranslate.tencent_secret_id"
                  placeholder="从腾讯云控制台获取"
                  size="small"
                  clearable
                />
              </div>
              <div>
                <label class="text-xs text-text-muted mb-1 block">腾讯 Secret Key</label>
                <el-input
                  v-model="localTranslate.tencent_secret_key"
                  type="password"
                  show-password
                  placeholder="腾讯云 Secret Key"
                  size="small"
                  clearable
                />
              </div>
              <div class="text-xs text-text-muted bg-primary/5 rounded p-2">
                每月免费 500 万字符，注册地址：
                <a
                  href="https://cloud.tencent.com/product/tmt"
                  target="_blank"
                  class="text-primary underline"
                  >cloud.tencent.com/product/tmt</a
                >
              </div>
            </template>

            <div class="flex items-center justify-between pt-1">
              <span
                class="inline-flex items-center gap-1.5 text-xs px-2 py-0.5 rounded"
                :class="translateStatusClass"
              >
                <span class="w-1.5 h-1.5 rounded-full" :class="translateDotClass" />
                {{ translateStatusLabel }}
              </span>
              <el-button
                size="small"
                type="primary"
                :loading="savingTranslate"
                @click="handleSaveTranslate"
              >
                保存翻译密钥
              </el-button>
            </div>
            <div
              v-if="translateSaveMsg"
              class="text-xs px-2.5 py-1.5 rounded"
              :class="
                translateSaveMsgType === 'success'
                  ? 'bg-success/10 text-success'
                  : 'bg-warning/10 text-warning'
              "
            >
              {{ translateSaveMsg }}
            </div>
          </div>
        </div>

        <!-- 微信公众号配置 -->
        <div class="text-xs font-semibold text-text-muted uppercase tracking-widest mt-4 mb-2">
          微信公众号凭据
        </div>

        <WechatPanel embedded />

        <!-- 底部操作按钮 -->
        <div class="flex justify-end gap-3 mt-6 border-t border-white/8 pt-4">
          <el-button size="small" @click="$emit('close')">取消</el-button>
          <el-button size="small" type="primary" @click="handleSave">保存配置</el-button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import { reactive, computed, watch, ref } from 'vue'
  import type { SchedulerConfig } from '@/store/modules/industry-news'
  import WechatPanel from './WechatPanel.vue'

  defineOptions({ name: 'CrawlerPanelSettings' })

  interface SpiderInfo {
    key: string
    name: string
    icon?: string
  }

  interface SpiderSchedule {
    spider_name: string
    spider_title: string
    enabled: boolean
    interval_hours: number
    last_run_time: string | null
  }

  interface TranslateConfig {
    engine: string
    baidu_app_id: string
    baidu_secret: string
    tencent_secret_id: string
    tencent_secret_key: string
  }

  const props = defineProps<{
    schedulerConfig: SchedulerConfig
    spiderSchedules: SpiderSchedule[]
    spiderList: SpiderInfo[]
    translateStatus: 'loading' | 'configured' | 'not_configured'
    translateConfig: TranslateConfig
  }>()

  const emit = defineEmits<{
    close: []
    'save-base-config': []
    'init-spider-schedules': []
    'update-spider-schedule': [schedule: SpiderSchedule]
    'update-spider-limit': [spiderKey: string, value: number | undefined]
    'sync-global-limit': [value: number | undefined]
    'save-translate-config': [config: TranslateConfig]
  }>()

  // 本地副本，避免直接 mutate store reactive 对象
  const localConfig = reactive<SchedulerConfig>({ ...props.schedulerConfig })

  watch(
    () => props.schedulerConfig,
    (v) => Object.assign(localConfig, v),
    { deep: true }
  )

  function handleGlobalLimitChange(val: number | undefined) {
    emit('sync-global-limit', val)
  }

  function handleSpiderLimitChange(spiderKey: string, val: number | undefined) {
    emit('update-spider-limit', spiderKey, val)
  }

  function handleSave() {
    // 将本地修改同步回 store（通过父组件）
    Object.assign(props.schedulerConfig, localConfig)
    emit('save-base-config')
    emit('close')
  }

  // 翻译配置本地副本
  const localTranslate = reactive<TranslateConfig>({ ...props.translateConfig })
  watch(
    () => props.translateConfig,
    (v) => Object.assign(localTranslate, v),
    { deep: true }
  )

  const savingTranslate = ref(false)
  const translateSaveMsg = ref('')
  const translateSaveMsgType = ref<'success' | 'warning'>('success')

  function handleSaveTranslate() {
    emit('save-translate-config', { ...localTranslate })
  }

  // 父组件通过 expose 设置保存结果
  function setTranslateSaveResult(success: boolean, msg: string) {
    translateSaveMsg.value = msg
    translateSaveMsgType.value = success ? 'success' : 'warning'
    savingTranslate.value = false
    if (success) {
      setTimeout(() => {
        translateSaveMsg.value = ''
      }, 3000)
    }
  }

  defineExpose({ setTranslateSaveResult })

  const translateStatusLabel = computed(() => {
    if (props.translateStatus === 'loading') return '检测中'
    if (props.translateStatus === 'configured') return '已配置'
    return '未配置'
  })

  const translateStatusClass = computed(() => {
    if (props.translateStatus === 'configured') return 'bg-success/15 text-success'
    if (props.translateStatus === 'not_configured') return 'bg-warning/15 text-warning'
    return 'bg-white/8 text-text-muted'
  })

  const translateDotClass = computed(() => {
    if (props.translateStatus === 'configured') return 'bg-success'
    if (props.translateStatus === 'not_configured') return 'bg-warning'
    return 'bg-white/40'
  })
</script>
