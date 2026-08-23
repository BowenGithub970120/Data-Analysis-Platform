<!-- 通知管理页面 -->
<template>
  <div class="notification-manage-page art-full-height">
    <!-- 搜索栏 -->
    <ElCard shadow="never" class="mb-4">
      <ElRow :gutter="16">
        <ElCol :span="6">
          <ElInput
            v-model="searchForm.title"
            placeholder="搜索标题"
            clearable
            @keyup.enter="handleSearch"
          />
        </ElCol>
        <ElCol :span="6">
          <ElSelect v-model="searchForm.type" placeholder="通知类型" clearable>
            <ElOption label="通知" value="notice" />
            <ElOption label="消息" value="message" />
            <ElOption label="待办" value="pending" />
          </ElSelect>
        </ElCol>
        <ElCol :span="12">
          <ElSpace>
            <ElButton @click="handleReset">重置</ElButton>
            <ElButton type="primary" @click="handleSearch">查询</ElButton>
            <ElButton
              v-ripple
              v-auth="'iam:notification:add'"
              type="success"
              @click="showDialog('add')"
            >
              <ArtSvgIcon icon="ri:add-line" class="mr-1" />
              发布通知
            </ElButton>
            <ElButton v-auth="'iam:notification:clear'" type="danger" @click="handleClearAll"
              >清空所有通知</ElButton
            >
          </ElSpace>
        </ElCol>
      </ElRow>
    </ElCard>

    <ElCard class="art-table-card" shadow="never">
      <!-- 表格 -->
      <ElTable
        v-loading="loading"
        :data="filteredList"
        :stripe="tableStore.isZebra"
        :border="tableStore.isBorder"
        :size="tableStore.tableSize"
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <ElTableColumn prop="content" label="内容" min-width="300" show-overflow-tooltip />
        <ElTableColumn prop="type" label="类型" width="100">
          <template #default="{ row }">
            <ElTag :type="getTypeTag(row.type)">{{ getTypeLabel(row.type) }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="subType" label="子类型" width="120">
          <template #default="{ row }">
            <ElTag v-if="row.subType" size="small">{{ getSubTypeLabel(row.subType) }}</ElTag>
            <span v-else>-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="time" label="时间" width="160" />
        <ElTableColumn prop="read" label="状态" width="100">
          <template #default="{ row }">
            <ElTag :type="row.read ? 'info' : 'success'">
              {{ row.read ? '已读' : '未读' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="150">
          <template #default="{ row }">
            <ArtButtonTable
              type="edit"
              permission="iam:notification:edit"
              @click="showDialog('edit', row as any)"
            />
            <ArtButtonTable
              type="delete"
              permission="iam:notification:delete"
              @click="handleDelete(row as any)"
            />
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <!-- 通知弹窗 -->
    <ElDialog
      v-model="dialogVisible"
      :title="dialogType === 'add' ? '发布通知' : '编辑通知'"
      width="600px"
      @close="handleDialogClose"
    >
      <ElForm ref="formRef" :model="formData" :rules="rules" label-width="100px">
        <ElFormItem label="标题" prop="title">
          <ElInput v-model="formData.title" placeholder="请输入标题" />
        </ElFormItem>
        <ElFormItem label="内容" prop="content">
          <ElInput v-model="formData.content" type="textarea" :rows="4" placeholder="请输入内容" />
        </ElFormItem>
        <ElFormItem label="类型" prop="type">
          <ElSelect v-model="formData.type" placeholder="请选择类型" style="width: 100%">
            <ElOption label="通知" value="notice" />
            <ElOption label="消息" value="message" />
            <ElOption label="待办" value="pending" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="formData.type === 'notice'" label="子类型" prop="subType">
          <ElSelect v-model="formData.subType" placeholder="请选择子类型" style="width: 100%">
            <ElOption label="邮件" value="email" />
            <ElOption label="消息" value="message" />
            <ElOption label="收藏" value="collection" />
            <ElOption label="用户" value="user" />
            <ElOption label="通知" value="notice" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="时间" prop="time">
          <ElDatePicker
            v-model="formData.time"
            type="datetime"
            placeholder="选择时间"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DD HH:mm"
            style="width: 100%"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="handleSubmit"> 确定 </ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from '@/utils/element'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import { useTableStore } from '@/store/modules/table'
  import { notificationStorage, type NotificationItem } from '@/utils/storage/notification-storage'
  import dayjs from 'dayjs'

  defineOptions({ name: 'SystemNotification' })

  const tableStore = useTableStore()

  const loading = ref(false)
  const submitting = ref(false)
  const dialogVisible = ref(false)
  const dialogType = ref<'add' | 'edit'>('add')
  const formRef = ref<FormInstance>()

  const searchForm = reactive({
    title: '',
    type: ''
  })

  const formData = reactive({
    id: '',
    title: '',
    content: '',
    type: 'notice' as 'notice' | 'message' | 'pending',
    subType: 'notice' as 'email' | 'message' | 'collection' | 'user' | 'notice',
    time: ''
  })

  const rules: FormRules = {
    title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
    type: [{ required: true, message: '请选择类型', trigger: 'change' }],
    time: [{ required: true, message: '请选择时间', trigger: 'change' }]
  }

  const notificationList = ref<NotificationItem[]>([])

  const filteredList = computed(() => {
    let list = notificationList.value
    if (searchForm.title) {
      list = list.filter((item) => item.title.includes(searchForm.title))
    }
    if (searchForm.type) {
      list = list.filter((item) => item.type === searchForm.type)
    }
    return list
  })

  const getTypeTag = (type: string) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const map: Record<string, any> = {
      notice: 'primary',
      message: 'success',
      pending: 'warning'
    }
    return map[type] || 'info'
  }

  const getTypeLabel = (type: string) => {
    const map: Record<string, string> = {
      notice: '通知',
      message: '消息',
      pending: '待办'
    }
    return map[type] || type
  }

  const getSubTypeLabel = (subType: string) => {
    const map: Record<string, string> = {
      email: '邮件',
      message: '消息',
      collection: '收藏',
      user: '用户',
      notice: '通知'
    }
    return map[subType] || subType
  }

  const loadData = async () => {
    loading.value = true
    try {
      notificationList.value = await notificationStorage.getAll()
    } catch (error) {
      console.error('加载通知失败:', error)
      ElMessage.error('加载通知失败')
    } finally {
      loading.value = false
    }
  }

  const handleSearch = () => {
    // 搜索由 computed 自动处理
  }

  const handleReset = () => {
    searchForm.title = ''
    searchForm.type = ''
  }

  const showDialog = (type: 'add' | 'edit', row?: NotificationItem) => {
    dialogType.value = type
    if (type === 'edit' && row) {
      formData.id = row.id
      formData.title = row.title
      formData.content = row.content || ''
      formData.type = row.type
      formData.subType = row.subType || 'notice'
      formData.time = row.time
    } else {
      formData.id = ''
      formData.title = ''
      formData.content = ''
      formData.type = 'notice'
      formData.subType = 'notice'
      formData.time = dayjs().format('YYYY-MM-DD HH:mm')
    }
    dialogVisible.value = true
  }

  const handleDialogClose = () => {
    formRef.value?.resetFields()
  }

  const handleSubmit = async () => {
    if (!formRef.value) return

    try {
      await formRef.value.validate()
      submitting.value = true

      if (dialogType.value === 'add') {
        await notificationStorage.add({
          title: formData.title,
          content: formData.content,
          type: formData.type,
          subType: formData.subType,
          time: formData.time
        })
        ElMessage.success('发布成功')
      } else {
        // 编辑：先删除再添加
        await notificationStorage.delete(formData.id)
        await notificationStorage.add({
          title: formData.title,
          content: formData.content,
          type: formData.type,
          subType: formData.subType,
          time: formData.time
        })
        ElMessage.success('更新成功')
      }

      dialogVisible.value = false
      await loadData()
    } catch (error) {
      console.error('提交失败:', error)
    } finally {
      submitting.value = false
    }
  }

  const handleDelete = async (row: NotificationItem) => {
    try {
      await ElMessageBox.confirm('确定要删除这条通知吗？', '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      await notificationStorage.delete(row.id)
      ElMessage.success('删除成功')
      await loadData()
    } catch (error) {
      if (error !== 'cancel') {
        console.error('删除失败:', error)
      }
    }
  }

  const handleClearAll = async () => {
    try {
      await ElMessageBox.confirm('确定要清空所有通知吗？此操作不可恢复！', '清空确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      await notificationStorage.clear()
      ElMessage.success('清空成功')
      await loadData()
    } catch (error) {
      if (error !== 'cancel') {
        console.error('清空失败:', error)
      }
    }
  }

  onMounted(() => {
    loadData()
  })
</script>

<style scoped lang="scss">
  .notification-manage-page {
    padding: 20px;
  }
</style>
