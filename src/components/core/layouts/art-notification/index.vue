<!-- 通知组件 -->
<template>
  <div
    v-show="visible"
    class="art-notification-panel art-card-sm !shadow-xl"
    :style="{
      transform: show ? 'scaleY(1)' : 'scaleY(0.9)',
      opacity: show ? 1 : 0
    }"
    @click.stop
  >
    <div class="flex-cb px-3.5 mt-3.5">
      <span class="text-base font-medium text-g-800">{{ $t('notice.title') }}</span>
      <span
        v-if="currentTabUnreadCount > 0"
        class="text-xs text-g-800 px-1.5 py-1 c-p select-none rounded hover:bg-g-200 transition-colors"
        @click="handleMarkAllRead"
      >
        {{ $t('notice.btnRead') }}
      </span>
    </div>

    <ul class="box-border flex items-end w-full h-12.5 px-3.5 border-b-d">
      <li
        v-for="(item, index) in barList"
        :key="index"
        class="h-12 leading-12 mr-5 overflow-hidden text-[13px] text-g-700 c-p select-none relative"
        :class="{ 'bar-active': barActiveIndex === index }"
        @click="changeBar(index)"
      >
        {{ item.name }}
        <span
          v-if="item.unreadNum > 0"
          class="ml-1 inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 text-[11px] text-white bg-danger rounded-full"
        >
          {{ item.unreadNum > 99 ? '99+' : item.unreadNum }}
        </span>
        <span v-else class="ml-1 text-g-500">({{ item.num }})</span>
      </li>
    </ul>

    <div class="w-full h-[calc(100%-95px)]">
      <div class="h-[calc(100%-60px)] overflow-y-scroll scrollbar-thin">
        <!-- 通知 -->
        <ul v-show="barActiveIndex === 0">
          <li
            v-for="(item, index) in noticeList"
            :key="item.id || index"
            class="box-border flex-c px-3.5 py-3.5 c-p last:border-b-0 hover:bg-g-200/60 transition-all relative group"
            :class="{ 'bg-theme/5': !item.read }"
            @click="handleNoticeClick(item)"
          >
            <div
              class="size-9 leading-9 text-center rounded-lg flex-cc flex-shrink-0"
              :class="[getNoticeStyle(item.type).iconClass]"
            >
              <ArtSvgIcon class="text-lg !bg-transparent" :icon="getNoticeStyle(item.type).icon" />
            </div>
            <div class="flex-1 ml-3.5 min-w-0">
              <div class="flex items-center justify-between">
                <h4
                  class="text-sm font-normal leading-5.5 text-g-900 flex-1 truncate"
                  :class="{ 'font-medium': !item.read }"
                >
                  {{ item.title }}
                </h4>
                <div
                  v-if="!item.read"
                  class="size-2 bg-danger rounded-full ml-2 flex-shrink-0"
                ></div>
              </div>
              <p class="mt-1.5 text-xs text-g-500">{{ item.time }}</p>
            </div>
            <ArtSvgIcon
              icon="ri:close-line"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-base text-g-400 hover:text-danger opacity-0 group-hover:opacity-100 transition-opacity"
              @click.stop="handleDelete(item.id)"
            />
          </li>
        </ul>

        <!-- 消息 -->
        <ul v-show="barActiveIndex === 1">
          <li
            v-for="(item, index) in msgList"
            :key="item.id || index"
            class="box-border flex-c px-3.5 py-3.5 c-p last:border-b-0 hover:bg-g-200/60 transition-all relative group"
            :class="{ 'bg-theme/5': !item.read }"
            @click="handleMessageClick(item)"
          >
            <div class="w-9 h-9 flex-shrink-0 relative">
              <img :src="item.avatar" class="w-full h-full rounded-lg" />
              <div
                v-if="!item.read"
                class="absolute -top-0.5 -right-0.5 size-2 bg-danger rounded-full border-2 border-white"
              ></div>
            </div>
            <div class="flex-1 ml-3.5 min-w-0">
              <h4
                class="text-xs font-normal leading-5.5 truncate"
                :class="{ 'font-medium': !item.read }"
                >{{ item.title }}</h4
              >
              <p class="mt-1.5 text-xs text-g-500">{{ item.time }}</p>
            </div>
            <ArtSvgIcon
              icon="ri:close-line"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-base text-g-400 hover:text-danger opacity-0 group-hover:opacity-100 transition-opacity"
              @click.stop="handleDelete(item.id)"
            />
          </li>
        </ul>

        <!-- 待办 -->
        <ul v-show="barActiveIndex === 2">
          <li
            v-for="(item, index) in pendingList"
            :key="item.id || index"
            class="box-border px-5 py-3.5 last:border-b-0 hover:bg-g-200/60 transition-all c-p relative group"
            :class="{ 'bg-theme/5': !item.read }"
            @click="handlePendingClick(item)"
          >
            <div class="flex items-start justify-between">
              <div class="flex-1 min-w-0">
                <h4 class="text-sm" :class="{ 'font-medium': !item.read }">{{ item.title }}</h4>
                <p class="text-xs text-g-500 mt-1">{{ item.time }}</p>
              </div>
              <div
                v-if="!item.read"
                class="size-2 bg-danger rounded-full ml-2 mt-1.5 flex-shrink-0"
              ></div>
            </div>
            <ArtSvgIcon
              icon="ri:close-line"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-base text-g-400 hover:text-danger opacity-0 group-hover:opacity-100 transition-opacity"
              @click.stop="handleDelete(item.id)"
            />
          </li>
        </ul>

        <!-- 空状态 -->
        <div
          v-show="currentTabIsEmpty"
          class="relative top-25 h-full text-g-500 text-center !bg-transparent"
        >
          <ArtSvgIcon icon="system-uicons:inbox" class="text-5xl" />
          <p class="mt-3.5 text-xs !bg-transparent"
            >{{ $t('notice.text[0]') }}{{ barList[barActiveIndex].name }}</p
          >
        </div>
      </div>

      <div class="relative box-border w-full px-3.5">
        <ElButton v-ripple class="w-full mt-3" @click="handleViewAll">
          {{ $t('notice.viewAll') }}
        </ElButton>
      </div>
    </div>

    <div class="h-25"></div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, watch, type Ref, type ComputedRef } from 'vue'
  import { useI18n } from 'vue-i18n'
  import { useNotificationStore } from '@/store/modules/notification'
  import type { NotificationItem } from '@/utils/storage/notification-storage'
  import { ElMessage } from '@/utils/element'

  // 导入头像图片
  import avatar1 from '@/assets/images/avatar/avatar1.webp'
  import avatar2 from '@/assets/images/avatar/avatar2.webp'
  import avatar3 from '@/assets/images/avatar/avatar3.webp'
  import avatar4 from '@/assets/images/avatar/avatar4.webp'
  import avatar5 from '@/assets/images/avatar/avatar5.webp'
  import avatar6 from '@/assets/images/avatar/avatar6.webp'

  defineOptions({ name: 'ArtNotification' })

  interface NoticeItem extends Omit<NotificationItem, 'type'> {
    type: NoticeType
  }

  interface MessageItem extends NotificationItem {
    avatar: string
  }

  interface PendingItem extends NotificationItem {}

  interface BarItem {
    /** 名称 */
    name: ComputedRef<string>
    /** 总数量 */
    num: number
    /** 未读数量 */
    unreadNum: number
  }

  interface NoticeStyle {
    /** 图标 */
    icon: string
    /** icon 样式 */
    iconClass: string
  }

  type NoticeType = 'email' | 'message' | 'collection' | 'user' | 'notice'

  const { t } = useI18n()
  const notificationStore = useNotificationStore()

  const props = defineProps<{
    value: boolean
  }>()

  const emit = defineEmits<{
    'update:value': [value: boolean]
  }>()

  const show = ref(false)
  const visible = ref(false)
  const barActiveIndex = ref(0)

  const useNotificationData = () => {
    // 通知数据
    const noticeList = ref<NoticeItem[]>([])

    // 消息数据
    const msgList = ref<MessageItem[]>([])

    // 待办数据
    const pendingList = ref<PendingItem[]>([])

    // 标签栏数据
    const barList = computed<BarItem[]>(() => [
      {
        name: computed(() => t('notice.bar[0]')),
        num: noticeList.value.length,
        unreadNum: noticeList.value.filter((item) => !item.read).length
      },
      {
        name: computed(() => t('notice.bar[1]')),
        num: msgList.value.length,
        unreadNum: msgList.value.filter((item) => !item.read).length
      },
      {
        name: computed(() => t('notice.bar[2]')),
        num: pendingList.value.length,
        unreadNum: pendingList.value.filter((item) => !item.read).length
      }
    ])

    // 当前标签页未读数量
    const currentTabUnreadCount = computed(() => {
      return barList.value[barActiveIndex.value]?.unreadNum || 0
    })

    // 从本地存储加载数据
    const loadNotifications = async () => {
      try {
        const { notificationStorage } = await import('@/utils/storage/notification-storage')

        // 加载通知
        const notices = await notificationStorage.getAll('notice')
        noticeList.value = notices.map((item) => ({
          ...item,
          type: (item.subType || 'notice') as NoticeType
        })) as NoticeItem[]

        // 加载消息
        const messages = await notificationStorage.getAll('message')
        msgList.value = messages.map((item) => ({
          ...item,
          avatar: item.avatar || avatar1
        })) as MessageItem[]

        // 加载待办
        const pendings = await notificationStorage.getAll('pending')
        pendingList.value = pendings as PendingItem[]

        // 刷新未读数量
        await notificationStore.refreshUnreadCount()
      } catch (error) {
        console.error('[Notification] 加载通知失败:', error)
      }
    }

    return {
      noticeList,
      msgList,
      pendingList,
      barList,
      currentTabUnreadCount,
      loadNotifications
    }
  }

  // 样式管理
  const useNotificationStyles = () => {
    const noticeStyleMap: Record<NoticeType, NoticeStyle> = {
      email: {
        icon: 'ri:mail-line',
        iconClass: 'bg-warning/12 text-warning'
      },
      message: {
        icon: 'ri:volume-down-line',
        iconClass: 'bg-success/12 text-success'
      },
      collection: {
        icon: 'ri:heart-3-line',
        iconClass: 'bg-danger/12 text-danger'
      },
      user: {
        icon: 'ri:volume-down-line',
        iconClass: 'bg-info/12 text-info'
      },
      notice: {
        icon: 'ri:notification-3-line',
        iconClass: 'bg-theme/12 text-theme'
      }
    }

    const getNoticeStyle = (type: NoticeType): NoticeStyle => {
      const defaultStyle: NoticeStyle = {
        icon: 'ri:arrow-right-circle-line',
        iconClass: 'bg-theme/12 text-theme'
      }

      return noticeStyleMap[type] || defaultStyle
    }

    return {
      getNoticeStyle
    }
  }

  // 动画管理
  const useNotificationAnimation = () => {
    const showNotice = (open: boolean) => {
      if (open) {
        visible.value = true
        setTimeout(() => {
          show.value = true
        }, 5)
      } else {
        show.value = false
        setTimeout(() => {
          visible.value = false
        }, 350)
      }
    }

    return {
      showNotice
    }
  }

  // 标签页管理
  const useTabManagement = (
    noticeList: Ref<NoticeItem[]>,
    msgList: Ref<MessageItem[]>,
    pendingList: Ref<PendingItem[]>,
    businessHandlers: {
      handleNoticeAll: () => void
      handleMsgAll: () => void
      handlePendingAll: () => void
    }
  ) => {
    const changeBar = (index: number) => {
      barActiveIndex.value = index
    }

    // 检查当前标签页是否为空
    const currentTabIsEmpty = computed(() => {
      const tabDataMap = [noticeList.value, msgList.value, pendingList.value]

      const currentData = tabDataMap[barActiveIndex.value]
      return currentData && currentData.length === 0
    })

    const handleViewAll = () => {
      // 查看全部处理器映射
      const viewAllHandlers: Record<number, () => void> = {
        0: businessHandlers.handleNoticeAll,
        1: businessHandlers.handleMsgAll,
        2: businessHandlers.handlePendingAll
      }

      const handler = viewAllHandlers[barActiveIndex.value]
      handler?.()

      // 关闭通知面板
      emit('update:value', false)
    }

    return {
      changeBar,
      currentTabIsEmpty,
      handleViewAll
    }
  }

  // 业务逻辑处理
  const useBusinessLogic = () => {
    const handleNoticeAll = () => {
      // 处理查看全部通知
    }

    const handleMsgAll = () => {
      // 处理查看全部消息
    }

    const handlePendingAll = () => {
      // 处理查看全部待办
    }

    // 标记当前标签页全部已读
    const handleMarkAllRead = async () => {
      const typeMap = ['notice', 'message', 'pending'] as const
      const type = typeMap[barActiveIndex.value]

      try {
        await notificationStore.markAllAsRead(type)
        await loadNotifications()
        ElMessage.success(t('notice.markAllReadSuccess'))
      } catch (error) {
        console.error('[Notification] 标记全部已读失败:', error)
        ElMessage.error(t('notice.markAllReadFailed'))
      }
    }

    // 点击通知项
    const handleNoticeClick = async (item: NoticeItem) => {
      if (!item.read) {
        await notificationStore.markAsRead(item.id)
        await loadNotifications()
      }
      // 这里可以添加跳转逻辑
    }

    // 点击消息项
    const handleMessageClick = async (item: MessageItem) => {
      if (!item.read) {
        await notificationStore.markAsRead(item.id)
        await loadNotifications()
      }
      // 这里可以添加跳转逻辑
    }

    // 点击待办项
    const handlePendingClick = async (item: PendingItem) => {
      if (!item.read) {
        await notificationStore.markAsRead(item.id)
        await loadNotifications()
      }
      // 这里可以添加跳转逻辑
    }

    // 删除通知
    const handleDelete = async (id: string) => {
      try {
        await notificationStore.deleteNotification(id)
        await loadNotifications()
        ElMessage.success(t('notice.deleteSuccess'))
      } catch (error) {
        console.error('[Notification] 删除失败:', error)
        ElMessage.error(t('notice.deleteFailed'))
      }
    }

    return {
      handleNoticeAll,
      handleMsgAll,
      handlePendingAll,
      handleMarkAllRead,
      handleNoticeClick,
      handleMessageClick,
      handlePendingClick,
      handleDelete
    }
  }

  // 组合所有逻辑
  const { noticeList, msgList, pendingList, barList, currentTabUnreadCount, loadNotifications } =
    useNotificationData()
  const { getNoticeStyle } = useNotificationStyles()
  const { showNotice } = useNotificationAnimation()
  const {
    handleNoticeAll,
    handleMsgAll,
    handlePendingAll,
    handleMarkAllRead,
    handleNoticeClick,
    handleMessageClick,
    handlePendingClick,
    handleDelete
  } = useBusinessLogic()
  const { changeBar, currentTabIsEmpty, handleViewAll } = useTabManagement(
    noticeList,
    msgList,
    pendingList,
    { handleNoticeAll, handleMsgAll, handlePendingAll }
  )

  // 监听属性变化
  watch(
    () => props.value,
    (newValue) => {
      showNotice(newValue)
      if (newValue) {
        // 打开通知面板时重新加载数据
        loadNotifications()
      }
    }
  )

  // 组件挂载时加载通知
  onMounted(() => {
    loadNotifications()
  })
</script>

<style scoped>
  @reference '@styles/core/tailwind.css';

  .art-notification-panel {
    @apply absolute 
    top-14.5 
    right-5 
    w-90 
    h-125 
    overflow-hidden 
    transition-all 
    duration-300
    origin-top 
    will-change-[top,left] 
    max-[640px]:top-[65px]
    max-[640px]:right-0
    max-[640px]:w-full 
    max-[640px]:h-[80vh];
  }

  .bar-active {
    color: var(--theme-color) !important;
    border-bottom: 2px solid var(--theme-color);
  }

  .scrollbar-thin::-webkit-scrollbar {
    width: 5px !important;
  }

  .dark .scrollbar-thin::-webkit-scrollbar-track {
    background-color: var(--default-box-color);
  }

  .dark .scrollbar-thin::-webkit-scrollbar-thumb {
    background-color: var(--art-gray-300) !important;
  }
</style>
