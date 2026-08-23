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
      <div class="glass-card w-[520px] max-h-[85vh] overflow-y-auto p-6 relative">
        <div class="flex items-center justify-between mb-5">
          <div>
            <h3 class="text-base font-semibold text-text-primary">
              {{
                name === 'roujiaosuo'
                  ? '🥩 肉交所爬虫配置'
                  : name === 'beeftochina'
                    ? '🐄 必孚爬虫配置'
                    : name === 'wechat_price'
                      ? '📱 公众号价格爬虫配置'
                      : name === 'niuxiaohao'
                        ? '🐂 牛小号爬虫配置'
                        : '🐂 牧集爬虫配置'
              }}
            </h3>
            <p class="text-xs text-text-muted mt-0.5">修改后点击保存生效</p>
          </div>
          <button
            class="text-text-muted hover:text-text-primary text-lg leading-none"
            @click="$emit('close')"
          >
            ✕
          </button>
        </div>

        <template v-if="form">
          <template v-if="name === 'roujiaosuo'">
            <div class="space-y-4">
              <div class="flex items-center justify-between py-1">
                <span class="text-sm text-text-secondary">启用爬虫</span>
                <el-switch
                  v-model="form.roujiaosuo.enabled"
                  v-auth="'system:crawler-console:config'"
                />
              </div>

              <div>
                <label class="text-xs text-text-muted mb-1 block">爬取页数上限</label>
                <el-input-number
                  v-model="form.roujiaosuo.max_pages"
                  :min="1"
                  :max="5000"
                  class="w-full"
                />
              </div>

              <div>
                <label class="text-xs text-text-muted mb-1 block"
                  >爬取分类（可多选/输入搜索，留空则爬全部）</label
                >
                <el-select
                  v-model="form.roujiaosuo.catid"
                  placeholder="全部分类"
                  clearable
                  multiple
                  filterable
                  collapse-tags
                  :max-collapse-tags="3"
                  collapse-tags-tooltip
                  size="small"
                  class="w-full"
                  :teleported="false"
                >
                  <el-option :value="1" label="猪产品" />
                  <el-option :value="4" label="牛产品" />
                  <el-option :value="5" label="羊产品" />
                  <el-option :value="6" label="鸡产品" />
                  <el-option :value="7" label="鸭产品" />
                  <el-option :value="8" label="水产品" />
                  <el-option :value="1805" label="其它肉类" />
                  <el-option :value="2707" label="加工调理" />
                  <el-option :value="2747" label="机械设备" />
                </el-select>
              </div>

              <div>
                <label class="text-xs text-text-muted mb-2 block">定时任务（每天执行时间）</label>
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="t in form.roujiaosuo.schedule"
                    :key="t"
                    closable
                    size="small"
                    @close="removeSchedule('roujiaosuo', t)"
                    >{{ t }}</el-tag
                  >
                  <el-input
                    v-model="newRjTime"
                    placeholder="09:00"
                    style="width: 80px"
                    size="small"
                    @keyup.enter="addSchedule('roujiaosuo')"
                  />
                  <el-button size="small" @click="addSchedule('roujiaosuo')">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">代理设置</label>
                <div class="flex items-center justify-between mb-2">
                  <span class="text-sm text-text-secondary">启用代理</span>
                  <el-switch v-model="form.roujiaosuo.proxy.enabled" />
                </div>
                <el-input
                  v-if="form.roujiaosuo.proxy.enabled"
                  v-model="form.roujiaosuo.proxy.address"
                  placeholder="http://user:pass@host:port"
                  size="small"
                />
              </div>

              <div class="border-t border-white/8 pt-4">
                <div class="flex items-center justify-between">
                  <span class="text-sm text-text-secondary">多线程并发爬取</span>
                  <el-switch v-model="form.roujiaosuo.concurrent" />
                </div>
                <div v-if="form.roujiaosuo.concurrent" class="mt-3">
                  <label class="text-xs text-text-muted mb-1 block">并发线程数（1-20）</label>
                  <el-input-number
                    v-model="form.roujiaosuo.workers"
                    :min="1"
                    :max="20"
                    class="w-full"
                  />
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-1 block">请求超时（秒）</label>
                <el-input-number
                  v-model="form.roujiaosuo.timeout"
                  :min="5"
                  :max="120"
                  class="w-full"
                />
                <div class="text-xs text-text-muted mt-1">单次HTTP请求超时时间，超时后自动重试</div>
              </div>
            </div>
          </template>

          <template v-else-if="name === 'beeftochina'">
            <div class="space-y-4">
              <div class="flex items-center justify-between py-1">
                <span class="text-sm text-text-secondary">启用爬虫</span>
                <el-switch
                  v-model="form.beeftochina.enabled"
                  v-auth="'system:crawler-console:config'"
                />
              </div>

              <div class="border-t border-white/8 pt-4">
                <div class="text-xs text-text-muted bg-bg-panel rounded-lg p-3 leading-relaxed">
                  必孚账号密码已改为后端环境变量读取，当前面板不再支持填写登录凭据。请在项目运行环境中配置
                  <code>BTC_USERNAME</code>
                  与
                  <code>BTC_PASSWORD</code>
                  后再启动爬虫。
                </div>
              </div>

              <div>
                <label class="text-xs text-text-muted mb-2 block">定时任务（每天执行时间）</label>
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="t in form.beeftochina.schedule"
                    :key="t"
                    closable
                    size="small"
                    @close="removeSchedule('beeftochina', t)"
                    >{{ t }}</el-tag
                  >
                  <el-input
                    v-model="newBtcTime"
                    placeholder="09:00"
                    style="width: 80px"
                    size="small"
                    @keyup.enter="addSchedule('beeftochina')"
                  />
                  <el-button size="small" @click="addSchedule('beeftochina')">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">日期范围限制</label>
                <div class="grid grid-cols-2 gap-2">
                  <el-date-picker
                    v-model="form.beeftochina.start_date"
                    type="date"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    placeholder="开始日期"
                    size="small"
                    class="w-full"
                    :teleported="false"
                  />
                  <el-date-picker
                    v-model="form.beeftochina.end_date"
                    type="date"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    placeholder="结束日期"
                    size="small"
                    class="w-full"
                    :teleported="false"
                  />
                </div>
                <div class="text-xs text-text-muted mt-2"
                  >仅爬取指定日期范围内发布的价格，留空则不限制（格式：YYYY-MM-DD）</div
                >
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">代理设置</label>
                <div class="flex items-center justify-between mb-2">
                  <span class="text-sm text-text-secondary">启用代理</span>
                  <el-switch v-model="form.beeftochina.proxy.enabled" />
                </div>
                <el-input
                  v-if="form.beeftochina.proxy.enabled"
                  v-model="form.beeftochina.proxy.address"
                  placeholder="http://user:pass@host:port"
                  size="small"
                />
                <div
                  v-if="form.beeftochina.proxy.enabled"
                  class="flex items-center justify-between mt-2"
                >
                  <span class="text-xs text-text-muted">爬取时使用代理（登录不用）</span>
                  <el-switch v-model="form.beeftochina.use_proxy_for_crawling" size="small" />
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">浏览器超时设置</label>
                <div class="grid grid-cols-2 gap-2">
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">页面加载超时（秒）</label>
                    <el-input-number
                      v-model="form.beeftochina.page_timeout"
                      :min="10"
                      :max="120"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">隐式等待（秒）</label>
                    <el-input-number
                      v-model="form.beeftochina.implicit_wait"
                      :min="0"
                      :max="60"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="text-xs text-text-muted mt-1"
                  >页面加载超时控制网页最大加载时间；隐式等待控制元素查找的轮询间隔</div
                >
              </div>
            </div>
          </template>

          <template v-else-if="name === 'wechat_price'">
            <div class="space-y-4">
              <div class="flex items-center justify-between py-1">
                <span class="text-sm text-text-secondary">启用爬虫</span>
                <el-switch
                  v-model="form.wechat_price.enabled"
                  v-auth="'system:crawler-console:config'"
                />
              </div>

              <div>
                <label class="text-xs text-text-muted mb-2 block">定时任务（每天执行时间）</label>
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="t in form.wechat_price.schedule"
                    :key="t"
                    closable
                    size="small"
                    @close="removeSchedule('wechat_price', t)"
                    >{{ t }}</el-tag
                  >
                  <el-input
                    v-model="newWechatPriceTime"
                    placeholder="09:00"
                    style="width: 80px"
                    size="small"
                    @keyup.enter="addSchedule('wechat_price')"
                  />
                  <el-button size="small" @click="addSchedule('wechat_price')">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block"
                  >公众号来源（留空使用脚本内置 13 个公众号）</label
                >
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="(a, i) in form.wechat_price.accounts"
                    :key="i"
                    closable
                    size="small"
                    @close="form.wechat_price.accounts.splice(i, 1)"
                    >{{ a }}</el-tag
                  >
                  <el-input
                    v-model="newAccount"
                    placeholder="公众号名称"
                    style="width: 130px"
                    size="small"
                    @keyup.enter="addAccount"
                  />
                  <el-button size="small" @click="addAccount">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block"
                  >筛选关键词（留空使用默认 20 个关键词）</label
                >
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="(k, i) in form.wechat_price.keywords"
                    :key="i"
                    closable
                    size="small"
                    @close="form.wechat_price.keywords.splice(i, 1)"
                    >{{ k }}</el-tag
                  >
                  <el-input
                    v-model="newKeyword"
                    placeholder="关键词"
                    style="width: 100px"
                    size="small"
                    @keyup.enter="addKeyword"
                  />
                  <el-button size="small" @click="addKeyword">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">抓取参数</label>
                <div class="space-y-4">
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">每账号最大文章数</label>
                    <el-input-number
                      v-model="form.wechat_price.max_articles"
                      :min="100"
                      :max="10000"
                      :step="500"
                      class="w-full"
                    />
                  </div>

                  <div>
                    <label class="text-xs text-text-muted mb-1 block">仅爬取该日期之后的文章</label>
                    <el-input
                      v-model="form.wechat_price.after_date"
                      placeholder="2026-06-20"
                      size="small"
                      class="w-full"
                    />
                    <div class="text-xs text-text-muted mt-1"
                      >格式: YYYY-MM-DD，默认 2026-06-20</div
                    >
                  </div>

                  <div>
                    <label class="text-xs text-text-muted mb-1 block"
                      >输出目录（留空则输出到桌面）</label
                    >
                    <el-input
                      v-model="form.wechat_price.output_dir"
                      placeholder="C:/Users/Scarcity/Desktop/公众号报价爬虫"
                      size="small"
                      class="w-full"
                    />
                  </div>

                  <div class="flex items-center justify-between py-1">
                    <span class="text-sm text-text-secondary">增量模式</span>
                    <el-switch v-model="form.wechat_price.incremental" />
                  </div>
                  <div class="text-xs text-text-muted bg-bg-panel rounded-lg p-3 leading-relaxed">
                    增量模式：启用后会跳过已爬取的文章（通过状态文件记录）。首次运行建议关闭，后续定时任务建议开启。
                  </div>
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="name === 'niuxiaohao'">
            <div class="space-y-4">
              <div class="flex items-center justify-between py-1">
                <span class="text-sm text-text-secondary">启用爬虫</span>
                <el-switch
                  v-model="form.niuxiaohao.enabled"
                  v-auth="'system:crawler-console:config'"
                />
              </div>

              <div>
                <label class="text-xs text-text-muted mb-1 block">最大记录数（0 = 不限制）</label>
                <el-input-number v-model="form.niuxiaohao.max_records" :min="0" class="w-full" />
                <div class="text-xs text-text-muted mt-1"
                  >控制每次爬取最多保存多少条记录，设为 0 则爬取全量</div
                >
              </div>

              <div>
                <label class="text-xs text-text-muted mb-2 block">定时任务（每天执行时间）</label>
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="t in form.niuxiaohao.schedule"
                    :key="t"
                    closable
                    size="small"
                    @close="removeSchedule('niuxiaohao', t)"
                    >{{ t }}</el-tag
                  >
                  <el-input
                    v-model="newNiuxiaohaoTime"
                    placeholder="09:00"
                    style="width: 80px"
                    size="small"
                    @keyup.enter="addSchedule('niuxiaohao')"
                  />
                  <el-button size="small" @click="addSchedule('niuxiaohao')">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">日期范围限制</label>
                <div class="grid grid-cols-2 gap-2">
                  <el-date-picker
                    v-model="form.niuxiaohao.start_date"
                    type="date"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    placeholder="开始日期"
                    size="small"
                    class="w-full"
                    :teleported="false"
                  />
                  <el-date-picker
                    v-model="form.niuxiaohao.end_date"
                    type="date"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    placeholder="结束日期"
                    size="small"
                    class="w-full"
                    :teleported="false"
                  />
                </div>
                <div class="text-xs text-text-muted mt-2"
                  >仅爬取指定日期范围内发布的报盘，留空则不限制（格式：YYYY-MM-DD）</div
                >
              </div>
            </div>
          </template>

          <template v-else>
            <div class="space-y-4">
              <div class="flex items-center justify-between py-1">
                <span class="text-sm text-text-secondary">启用价格爬虫</span>
                <el-switch v-model="form.mooket.enabled" v-auth="'system:crawler-console:config'" />
              </div>

              <div>
                <label class="text-xs text-text-muted mb-2 block"
                  >价格爬虫定时任务（每天执行时间）</label
                >
                <div class="flex flex-wrap gap-2 items-center">
                  <el-tag
                    v-for="t in form.mooket.schedule"
                    :key="t"
                    closable
                    size="small"
                    @close="removeSchedule('mooket', t)"
                    >{{ t }}</el-tag
                  >
                  <el-input
                    v-model="newMooketTime"
                    placeholder="09:00"
                    style="width: 80px"
                    size="small"
                    @keyup.enter="addSchedule('mooket')"
                  />
                  <el-button size="small" @click="addSchedule('mooket')">+</el-button>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">代理设置</label>
                <div class="flex items-center justify-between mb-2">
                  <span class="text-sm text-text-secondary">启用代理</span>
                  <el-switch v-model="form.mooket.proxy.enabled" />
                </div>
                <el-input
                  v-if="form.mooket.proxy.enabled"
                  v-model="form.mooket.proxy.address"
                  placeholder="http://user:pass@host:port"
                  size="small"
                />
              </div>

              <div class="border-t border-white/8 pt-4">
                <label class="text-xs text-text-muted mb-2 block">并发与超时</label>
                <div class="grid grid-cols-2 gap-2">
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">并发数（1-10）</label>
                    <el-input-number
                      v-model="form.mooket.concurrency"
                      :min="1"
                      :max="10"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">操作超时（秒）</label>
                    <el-input-number
                      v-model="form.mooket.timeout"
                      :min="5"
                      :max="120"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="text-xs text-text-muted mt-1"
                  >并发数当前仅预留（牧集为单浏览器操作）；超时控制 Playwright
                  页面操作的最大等待时间</div
                >
              </div>

              <div class="border-t border-white/8 pt-4 space-y-4">
                <div class="flex items-center justify-between py-1">
                  <span class="text-sm text-text-secondary">启用宏观数据定时同步</span>
                  <el-switch
                    v-model="form.mooket_macro.enabled"
                    v-auth="'system:crawler-console:config'"
                  />
                </div>

                <div>
                  <label class="text-xs text-text-muted mb-2 block"
                    >宏观数据同步时间（每天执行时间）</label
                  >
                  <div class="flex flex-wrap gap-2 items-center">
                    <el-tag
                      v-for="t in form.mooket_macro.schedule"
                      :key="t"
                      closable
                      size="small"
                      type="warning"
                      @close="removeSchedule('mooket_macro', t)"
                      >{{ t }}</el-tag
                    >
                    <el-input
                      v-model="newMacroTime"
                      placeholder="09:30"
                      style="width: 80px"
                      size="small"
                      @keyup.enter="addSchedule('mooket_macro')"
                    />
                    <el-button size="small" @click="addSchedule('mooket_macro')">+</el-button>
                  </div>
                </div>

                <div class="grid grid-cols-3 gap-2">
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">关键词</label>
                    <el-input
                      v-model="form.mooket_macro.keyword"
                      placeholder="留空=全部"
                      size="small"
                    />
                  </div>
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">指标数量（0=全部）</label>
                    <el-input-number
                      v-model="form.mooket_macro.limit"
                      :min="0"
                      :max="200"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs text-text-muted mb-1 block">单指标记录数</label>
                    <el-input-number
                      v-model="form.mooket_macro.page_size"
                      :min="1"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>

              <div class="border-t border-white/8 pt-4">
                <div class="text-xs text-text-muted bg-bg-panel rounded-lg p-3 leading-relaxed">
                  牧集站点当前为当日行情，不提供"爬取页数上限"和"日期范围限制"。
                </div>
              </div>
            </div>
          </template>

          <div class="flex justify-end gap-3 mt-6 border-t border-white/8 pt-4">
            <el-button size="small" @click="$emit('close')">取消</el-button>
            <el-button size="small" type="primary" :loading="saving" @click="handleSave"
              >保存配置</el-button
            >
          </div>
        </template>

        <div v-else class="py-12 text-center text-text-muted text-sm">加载中...</div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import { ref, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import {
    updateCrawlerConfig,
    type CrawlerConfig as CrawlerConfigType,
    type CrawlerName
  } from '@/api/system/crawler-manage'

  defineOptions({ name: 'CrawlerConfig' })

  // 公众号价格爬虫默认配置（首次打开弹窗时预填）
  // 注意：此列表仅包含公司/品牌名称，不包含个人身份信息 (PII)
  const DEFAULT_WECHAT_ACCOUNTS = [
    '国际冷链',
    '临鋆国际',
    '鑫雪进出口',
    '中仓国际',
    '天津宝润德',
    '上海一骥',
    '牛小号',
    '食心食意刘舸ge',
    '福瑞牛供应链',
    '冻师傅牧和-徐帅',
    '冻师傅-查理',
    '蔡金素牧和牛羊肉',
    '牧伦食心食意'
  ]
  const DEFAULT_WECHAT_KEYWORDS = [
    '期货',
    '现货',
    '报盘',
    '报价',
    '价格表',
    '价格单',
    '报价单',
    '成交价',
    '参考价',
    '指导价',
    '市场价',
    '出厂价',
    '批发价',
    '调价',
    '涨价',
    '跌价',
    '降价',
    '今日价',
    '最新价',
    '行情价'
  ]

  const props = defineProps<{
    name: CrawlerName
    config: CrawlerConfigType
  }>()

  const emit = defineEmits<{
    close: []
    saved: [config: CrawlerConfigType]
  }>()

  const form = ref<CrawlerConfigType | null>(null)
  const saving = ref(false)
  const newRjTime = ref('')
  const newBtcTime = ref('')
  const newMooketTime = ref('')
  const newMacroTime = ref('')
  const newWechatPriceTime = ref('')
  const newNiuxiaohaoTime = ref('')
  const newAccount = ref('')
  const newKeyword = ref('')

  function addAccount() {
    const v = newAccount.value.trim()
    if (!v) return
    if (!form.value) return
    if (!form.value.wechat_price) return
    if (form.value.wechat_price.accounts.includes(v)) {
      ElMessage.warning('该公众号已存在')
      return
    }
    form.value.wechat_price.accounts.push(v)
    newAccount.value = ''
  }

  function addKeyword() {
    const v = newKeyword.value.trim()
    if (!v) return
    if (!form.value) return
    if (!form.value.wechat_price) return
    if (form.value.wechat_price.keywords.includes(v)) {
      ElMessage.warning('该关键词已存在')
      return
    }
    form.value.wechat_price.keywords.push(v)
    newKeyword.value = ''
  }

  watch(
    () => props.config,
    (v) => {
      if (v) {
        const cloned = JSON.parse(JSON.stringify(v)) as CrawlerConfigType
        // 兼容旧 config.json 缺失 wechat_price key
        // 首次打开时预填脚本内置账号和关键词
        if (!cloned.wechat_price) {
          cloned.wechat_price = {
            enabled: false,
            schedule: ['09:30', '14:00', '18:00'],
            accounts: [...DEFAULT_WECHAT_ACCOUNTS],
            keywords: [...DEFAULT_WECHAT_KEYWORDS],
            max_articles: 5000,
            after_date: '2026-06-20',
            output_dir: '',
            incremental: false
          }
        }
        // 兼容旧 config.json 缺失 niuxiaohao key
        if (!cloned.niuxiaohao) {
          cloned.niuxiaohao = {
            enabled: false,
            schedule: ['09:00', '12:00', '15:00', '18:00'],
            max_records: 0,
            start_date: '',
            end_date: ''
          }
        }
        // 兼容旧字段 max_pages → max_records
        if (
          cloned.niuxiaohao &&
          cloned.niuxiaohao.max_pages !== undefined &&
          cloned.niuxiaohao.max_records === undefined
        ) {
          cloned.niuxiaohao.max_records = cloned.niuxiaohao.max_pages * 20
          delete cloned.niuxiaohao.max_pages
        }
        form.value = cloned
      }
    },
    { immediate: true }
  )

  function removeSchedule(name: CrawlerName, t: string) {
    if (!form.value) return
    const arr = form.value[name].schedule
    const idx = arr.indexOf(t)
    if (idx !== -1) arr.splice(idx, 1)
  }

  function addSchedule(name: CrawlerName) {
    if (!form.value) return
    const raw =
      name === 'roujiaosuo'
        ? newRjTime.value.trim()
        : name === 'beeftochina'
          ? newBtcTime.value.trim()
          : name === 'mooket'
            ? newMooketTime.value.trim()
            : name === 'wechat_price'
              ? newWechatPriceTime.value.trim()
              : name === 'niuxiaohao'
                ? newNiuxiaohaoTime.value.trim()
                : newMacroTime.value.trim()

    if (!raw.match(/^\d{2}:\d{2}$/)) {
      ElMessage.warning('时间格式应为 HH:MM，例如 09:00')
      return
    }

    if (!form.value[name].schedule.includes(raw)) {
      form.value[name].schedule.push(raw)
      form.value[name].schedule.sort()
    }

    if (name === 'roujiaosuo') newRjTime.value = ''
    else if (name === 'beeftochina') newBtcTime.value = ''
    else if (name === 'mooket') newMooketTime.value = ''
    else if (name === 'wechat_price') newWechatPriceTime.value = ''
    else if (name === 'niuxiaohao') newNiuxiaohaoTime.value = ''
    else newMacroTime.value = ''
  }

  async function handleSave() {
    if (!form.value) return
    saving.value = true
    try {
      await updateCrawlerConfig(form.value)
      emit('saved', form.value)
    } catch (e: unknown) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ElMessage.error((e as any)?.response?.data?.detail || '保存失败')
    } finally {
      saving.value = false
    }
  }
</script>
