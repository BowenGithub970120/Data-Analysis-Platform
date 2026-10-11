<!-- 用户管理页面 -->
<!-- art-full-height 自动计算出页面剩余高度 -->
<!-- art-table-card 一个符合系统样式的 class，同时自动撑满剩余高度 -->
<!-- 更多 useTable 使用示例请移步至 功能示例 下面的高级表格示例或者查看官方文档 -->
<!-- useTable 文档：https://www.artd.pro/docs/zh/guide/hooks/use-table.html -->
<template>
  <div class="user-page art-full-height">
    <!-- 搜索栏 -->
    <UserSearch v-model="searchForm" @search="handleSearch" @reset="resetSearchParams"></UserSearch>

    <ElCard class="art-table-card" shadow="never">
      <!-- 表格头部 -->
      <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="refreshData">
        <template #left>
          <ElSpace wrap>
            <ElButton v-ripple v-auth="'iam:user:add'" @click="showDialog('add')"
              >新增用户</ElButton
            >
          </ElSpace>
        </template>
      </ArtTableHeader>

      <!-- 表格 -->
      <ArtTable
        table-layout="fixed"
        :loading="loading"
        :data="data as any"
        :columns="columns"
        :pagination="pagination"
        @selection-change="handleSelectionChange"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      >
      </ArtTable>

      <!-- 用户弹窗 -->
      <UserDialog
        v-model:visible="dialogVisible"
        :type="dialogType"
        :user-data="currentUserData"
        @submit="handleDialogSubmit"
      />

      <UserRoleDialog ref="userRoleRef" @success="getData" />
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import ArtDictTag from '@/components/core/dict/art-dict-tag/index.vue'
  import { DictType } from '@/enums/dictEnum'
  import { useTable, useAuth } from '@/composables'
  import UserSearch from './modules/user-search.vue'
  import UserDialog from './modules/user-dialog.vue'
  import { ElTag, ElMessageBox, ElImage } from 'element-plus'
  import { type ColumnOption, type DialogType } from '@/types'
  import defaultAvatar from '@imgs/user/avatar.webp'

  import { formatWithDayjs } from '@/utils/time'
  import { pageInfoHandler } from '@/utils/table/table-utils'
  import { useUserStore } from '@/store/modules/user'
  import { deleteUser, fetchGetUserList, resetUser } from '@/api/system/system-manage'
  import ArtButtonMore, {
    type ButtonMoreItem
  } from '@/components/core/forms/art-button-more/index.vue'
  import UserRoleDialog from '@views/system/user/modules/user-role-dialog.vue'

  defineOptions({ name: 'SystemUser' })

  type UserListItem = Api.SystemManage.UserListItem

  const userStore = useUserStore()
  const { isAdmin } = useAuth()

  // 弹窗相关
  const dialogType = ref<DialogType>('add')
  const dialogVisible = ref(false)
  const currentUserData = ref<Partial<UserListItem>>({})

  const userRoleRef = ref()

  // 选中行
  const selectedRows = ref<UserListItem[]>([])

  // 搜索表单
  const searchForm = ref({
    userName: undefined,
    userGender: undefined,
    userPhone: undefined,
    userEmail: undefined,
    status: ''
  })

  const {
    columns,
    columnChecks,
    data,
    loading,
    pagination,
    getData,
    searchParams,
    resetSearchParams,
    handleSizeChange,
    handleCurrentChange,
    refreshData
  } = useTable({
    // 核心配置
    core: {
      apiFn: () => handleGetUserList(),
      apiParams: {
        current: 1,
        size: 20,
        ...searchForm.value
      },
      // 自定义分页字段映射，未设置时将使用全局配置 tableConfig.ts 中的 paginationKey
      // paginationKey: {
      //   current: 'pageNum',
      //   size: 'pageSize'
      // },
      columnsFactory: (): ColumnOption[] => [
        { type: 'selection' }, // 勾选列
        { type: 'globalIndex', width: 60, label: '序号' }, // 全局序号（考虑分页）
        {
          prop: 'userInfo',
          label: '用户名',
          width: 280,
          formatter: (row: UserListItem & { __avatarFailed?: boolean }) => {
            // per-row error flag for avatar load failure
            if (!row.__avatarFailed) row.__avatarFailed = false
            const src = row.__avatarFailed ? defaultAvatar : row.avatar || defaultAvatar
            return h('div', { class: 'user flex-c' }, [
              h(ElImage, {
                class: 'size-9.5 rounded-md',
                src,
                previewSrcList: row.avatar ? [row.avatar] : [],
                previewTeleported: true,
                fit: 'cover',
                onError: () => {
                  row.__avatarFailed = true
                }
              }),
              h('div', { class: 'ml-2' }, [
                h('p', { class: 'user-name' }, row.userName || row.nickName || '-'),
                h('p', { class: 'email' }, row.userEmail || '-')
              ])
            ])
          }
        },
        {
          prop: 'roles',
          label: '角色',
          width: 120,
          formatter: (
            row: UserListItem & {
              roles?:
                | { roleName?: string; roleCode?: string }
                | Array<{ roleName?: string; roleCode?: string }>
            }
          ) => {
            const r = row.roles
            const roleName = Array.isArray(r)
              ? r[0]?.roleName
              : (r as { roleName?: string })?.roleName
            const roleCode = Array.isArray(r)
              ? r[0]?.roleCode
              : (r as { roleCode?: string })?.roleCode
            const text = roleName ?? roleCode ?? '-'
            return text ? h(ElTag, { type: 'primary', size: 'small' }, () => text) : '-'
          }
        },
        {
          prop: 'department',
          label: '部门',
          width: 150,
          formatter: (
            row: UserListItem & {
              departments?: { deptName?: string } | Array<{ deptName?: string }>
            }
          ) => {
            const dept = row.departments
            const deptName = Array.isArray(dept)
              ? dept[0]?.deptName
              : (dept as { deptName?: string })?.deptName
            return deptName ? h(ElTag, { type: 'info', size: 'small' }, () => deptName) : '-'
          }
        },
        {
          prop: 'userGender',
          label: '性别',
          sortable: true,
          formatter: (row: UserListItem) =>
            h(ArtDictTag, {
              dictType: DictType.SEX,
              value: row.userGender
            })
        },
        { prop: 'userPhone', label: '手机号' },
        {
          prop: 'status',
          label: '状态',
          formatter: (row: UserListItem) => {
            return h(ArtDictTag, {
              dictType: DictType.STATUS,
              value: row.status
            })
          }
        },
        {
          prop: 'createTime',
          label: '创建日期',
          sortable: true,
          width: 180,
          formatter: (row: UserListItem) => formatWithDayjs(row.createTime)
        },
        ...(isAdmin()
          ? [
              {
                prop: 'operation',
                label: '操作',
                width: 120,
                formatter: (row: UserListItem) =>
                  h(
                    'div',
                    {
                      class: 'flex '
                    },
                    [
                      h(ArtButtonTable, {
                        type: 'edit',
                        permission: 'iam:user:edit',
                        onClick: () => showDialog('edit', row)
                      }),
                      h(ArtButtonMore, {
                        list: () => {
                          const { info } = userStore
                          const selfExcludeButtonKeys = ['assignRoles', 'delete']
                          let buttonList: ButtonMoreItem[] = [
                            {
                              key: 'assignRoles',
                              label: '赋予角色',
                              icon: 'ri-user-add-line',
                              auth: 'iam:user:edit'
                            },
                            {
                              key: 'reset',
                              label: '初始化密码',
                              icon: 'ri-user-received-line',
                              auth: 'iam:user:resetPassword'
                            },
                            {
                              key: 'delete',
                              label: '删除用户',
                              icon: 'ri:delete-bin-4-line',
                              color: '#f56c6c',
                              auth: 'iam:user:delete'
                            }
                          ]
                          if (info.email === row.userEmail) {
                            buttonList = buttonList.filter(
                              (item: ButtonMoreItem) =>
                                !selfExcludeButtonKeys.includes(item.key as string)
                            )
                          }
                          return buttonList
                        },
                        onClick: (item: ButtonMoreItem) => handleButtonMoreClick(item, row)
                      })
                    ]
                  )
              }
            ]
          : [])
      ]
    }
  })

  /**
   * 搜索处理
   * @param params 参数
   */
  const handleSearch = (params: Record<string, unknown>) => {
    // 搜索参数赋值
    Object.assign(searchParams, params)
    getData()
  }

  /**
   * 显示用户弹窗
   */
  const showDialog = (type: DialogType, row?: UserListItem): void => {
    dialogType.value = type
    currentUserData.value = row || {}
    nextTick(() => {
      dialogVisible.value = true
    })
  }

  const handleButtonMoreClick = (item: ButtonMoreItem, row: UserListItem) => {
    switch (item.key) {
      case 'assignRoles':
        userRoleRef.value.handleOpen(row)
        break
      case 'reset':
        handleResetPassword(row)
        break
      case 'delete':
        handleDeleteUser(row)
        break
    }
  }

  /**
   * 删除用户
   */
  const handleResetPassword = (row: UserListItem): void => {
    ElMessageBox.confirm(`是否将用户密码重置为[123456]?`, '系统提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
      beforeClose: async (action, instance, done) => {
        if (action !== 'confirm') {
          done()
          return
        }

        instance.confirmButtonLoading = true
        instance.confirmButtonText = '处理中...'

        try {
          const params: Pick<UserListItem, 'userEmail' | 'password'> = {
            userEmail: row.userEmail,
            password: '123456'
          }

          await resetUser(params as UserListItem)

          done() // ✅ 成功才关闭
        } finally {
          instance.confirmButtonLoading = false
          instance.confirmButtonText = '确定'
        }
      }
    })
  }

  /**
   * 删除用户
   */
  const handleDeleteUser = (row: UserListItem): void => {
    ElMessageBox.confirm(`确定要注销该用户吗?`, '注销用户', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }).then(async () => {
      await deleteUser(row)
      await getData()
    })
  }

  /**
   * 处理弹窗提交事件
   */
  const handleDialogSubmit = async () => {
    // 重置当前用户数据
    currentUserData.value = {}
    // 刷新列表数据
    await getData()
  }

  /**
   * 处理表格行选择变化
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const handleSelectionChange = (selection: any[]): void => {
    selectedRows.value = selection
  }

  const handleGetUserList = async () => {
    const { userName, userPhone, userEmail, userGender, status } = searchParams as UserListItem
    const { from, to } = pageInfoHandler(pagination)
    return await fetchGetUserList({
      userName,
      userPhone,
      userEmail,
      userGender,
      status,
      from,
      to
    })
  }
</script>
