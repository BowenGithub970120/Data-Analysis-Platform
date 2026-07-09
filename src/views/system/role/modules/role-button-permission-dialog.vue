<template>
  <!--
    role-button-permission-dialog.vue（阶段 3.2）

    按钮权限分配对话框
    改造点：
    1. 左侧菜单树 / 右侧该菜单下的按钮清单
    2. 按钮清单从后端动态拉取（GET /iam/permissions/list?menu_path=...），
       不再读静态 BUTTON_PERMISSION_CONFIG
    3. 全选 / 反选 / 按 action 过滤
  -->
  <ElDialog
    v-model="visible"
    title="分配按钮权限"
    width="880px"
    :close-on-click-modal="false"
    @open="onOpen"
    @close="onClose"
  >
    <div class="rb-layout">
      <!-- 左侧菜单树 -->
      <aside class="rb-aside">
        <ElInput v-model="menuKeyword" placeholder="搜索菜单" clearable size="small" class="rb-search" />
        <ElTree
          ref="menuTreeRef"
          :data="menuTree"
          :props="{ label: 'title' }"
          node-key="id"
          highlight-current
          :filter-node-method="filterMenuNode"
          @node-click="onMenuClick"
          class="rb-menu-tree"
        />
      </aside>

      <!-- 右侧按钮清单 -->
      <main class="rb-main">
        <div class="rb-toolbar">
          <div class="rb-toolbar__left">
            <span class="rb-current-menu">{{ currentMenu?.title || "请选择左侧菜单" }}</span>
            <ElTag v-if="currentMenu" type="info" size="small">{{ currentMenu.path }}</ElTag>
          </div>
          <div class="rb-toolbar__right">
            <ElSelect v-model="actionFilter" placeholder="按 action 过滤" clearable size="small" class="rb-action-filter">
              <ElOption v-for="a in allActions" :key="a" :label="a" :value="a" />
            </ElSelect>
            <ElButton size="small" @click="onSelectAll">全选</ElButton>
            <ElButton size="small" @click="onSelectNone">反选</ElButton>
          </div>
        </div>

        <ElTable
          ref="tableRef"
          :data="filteredPerms"
          border
          stripe
          height="440"
          @selection-change="onSelectionChange"
          class="rb-table"
        >
          <ElTableColumn type="selection" width="48" />
          <ElTableColumn prop="code" label="权限码" min-width="220">
            <template #default="{ row }">
              <code class="rb-code">{{ row.code }}</code>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="name" label="说明" min-width="140" />
          <ElTableColumn prop="action" label="action" width="100">
            <template #default="{ row }">
              <ElTag size="small">{{ row.action }}</ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="method" label="method" width="90" />
        </ElTable>

        <div class="rb-footer">
          <span>已选 <b>{{ selectedPerms.length }}</b> / {{ filteredPerms.length }} 个权限</span>
        </div>
      </main>
    </div>

    <template #footer>
      <ElButton @click="onClose">取消</ElButton>
      <ElButton type="primary" :loading="saving" @click="onSave">保存</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
/**
 * 按钮权限对话框
 *
 * 数据流：
 *  1. onOpen → 加载菜单树 + 全量 iam_permissions
 *  2. 用户点击菜单 → 过滤出该菜单下的权限（按 path 前缀）
 *  3. onSave → 把所有已选 button_key 回写 sys_role_button_permissions
 *
 * 关键设计：
 *  - 按钮清单从后端动态拉取（iam_permissions 表），不再读静态 TS 配置
 *  - 全选 / 反选只针对当前菜单下的按钮
 *  - action 过滤支持跨菜单筛选
 */
import { ref, computed, nextTick } from "vue";
import {
  ElDialog,
  ElTree,
  ElButton,
  ElInput,
  ElTag,
  ElSelect,
  ElOption,
  ElTable,
  ElTableColumn,
  ElMessage,
} from "element-plus";
import { fetchGetEnableMenuList, getRoleButtonPermissions, saveRoleButtonPermissions } from "@/api/system/system-manage-menus";
import { fetchAllPermissions, fetchPermissionsByMenu } from "@/api/system/system-manage-permissions";

interface MenuNode {
  id: string;
  title: string;
  path: string;
  type: "menu" | "folder" | "button";
  parent_id?: string | null;
  children?: MenuNode[];
}

interface PermItem {
  code: string;
  name: string;
  domain: string;
  resource: string;
  action: string;
  method: string;
  path: string;
}

const props = defineProps<{
  modelValue: boolean;
  roleId: string;
  roleCode?: string;
}>();

const isSuperAdmin = computed(() => props.roleCode === 'R_SUPER');

const emit = defineEmits<{
  (e: "update:modelValue", v: boolean): void;
  (e: "saved"): void;
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const menuTree = ref<MenuNode[]>([]);
const menuKeyword = ref<string>("");
const allPerms = ref<PermItem[]>([]);
const currentMenu = ref<MenuNode | null>(null);
const actionFilter = ref<string>("");
const selectedPerms = ref<PermItem[]>([]);
const saving = ref<boolean>(false);

const menuTreeRef = ref<InstanceType<typeof ElTree>>();
const tableRef = ref<InstanceType<typeof ElTable>>();

const allActions = computed<string[]>(() => {
  return [...new Set(allPerms.value.map((p) => p.action))].sort();
});

const filteredPerms = computed<PermItem[]>(() => {
  let list = allPerms.value;
  if (currentMenu.value) {
    // 按 path 前缀过滤
    const prefix = currentMenu.value.path;
    list = list.filter((p) => p.path.startsWith(prefix));
  }
  if (actionFilter.value) {
    list = list.filter((p) => p.action === actionFilter.value);
  }
  return list;
});

function filterMenuNode(value: string, data: MenuNode): boolean {
  if (!value) return true;
  return data.title.toLowerCase().includes(value.toLowerCase());
}

async function onOpen(): Promise<void> {
  menuKeyword.value = "";
  actionFilter.value = "";
  currentMenu.value = null;
  try {
    // 复用现有 API：菜单用 fetchGetEnableMenuList，权限用 fetchAllPermissions
    const [treeRes, permsRes] = await Promise.all([
      fetchGetEnableMenuList(),
      fetchAllPermissions(),
    ]);
    const rawList = (treeRes.data || []) as any[];
    menuTree.value = buildTree(rawList);
    allPerms.value = (permsRes.data || []) as PermItem[];

    if (isSuperAdmin.value) {
      // R_SUPER 默认全选所有权限
      preSelected.value = new Set(allPerms.value.map((p) => p.code));
    } else {
      // 拉取当前角色已选的 button_key
      preSelected.value = new Set(
        ((await getRoleButtonPermissions({ roleId: props.roleId })).data || []) as string[],
      );
    }

    // 默认选中第一个菜单并回填勾选状态
    if (menuTree.value.length > 0) {
      currentMenu.value = menuTree.value[0];
      restoreSelections();
    }
  } catch (err) {
    console.error("[role-button-permission-dialog] load failed:", err);
    ElMessage.error("加载失败");
  }
}

const preSelected = ref<Set<string>>(new Set());

function buildTree(list: any[]): MenuNode[] {
  const map = new Map<string, MenuNode>();
  list.forEach((m) => {
    map.set(m.id, {
      id: m.id,
      title: m.name || m.title || m.path,
      path: m.path || "",
      type: (m.parent_id ? "menu" : "folder") as "menu" | "folder",
      children: [],
    });
  });
  const roots: MenuNode[] = [];
  map.forEach((node) => {
    if (node.parent_id && map.has(node.parent_id)) {
      map.get(node.parent_id)!.children!.push(node);
    } else {
      roots.push(node);
    }
  });
  return roots;
}

function onMenuClick(node: MenuNode): void {
  currentMenu.value = node;
  // 切换菜单后回填已选中的权限
  restoreSelections();
}

function restoreSelections(): void {
  nextTick(() => {
    filteredPerms.value.forEach((row) => {
      const shouldSelect = preSelected.value.has(row.code);
      tableRef.value?.toggleRowSelection(row, shouldSelect);
    });
  });
}

function onSelectionChange(rows: PermItem[]): void {
  selectedPerms.value = rows;
}

function onSelectAll(): void {
  tableRef.value?.toggleAllSelection();
}

function onSelectNone(): void {
  filteredPerms.value.forEach((row) => {
    tableRef.value?.toggleRowSelection(row, false);
  });
}

function onClose(): void {
  visible.value = false;
  currentMenu.value = null;
  selectedPerms.value = [];
  preSelected.value = new Set();
}

async function onSave(): Promise<void> {
  saving.value = true;
  try {
    const keys = selectedPerms.value.map((p) => p.code);
    // 复用现有 saveRoleButtonPermissions
    await saveRoleButtonPermissions({ roleId: props.roleId, buttonPermissions: keys });
    // 强制刷新后端权限缓存（避免该角色下用户仍持有旧 buttonPermissions）
    try {
      const { refreshUserButtonPermissions } = await import("@/api/auth/auth");
      await refreshUserButtonPermissions();
    } catch (refreshErr) {
      console.warn("[role-button-permission-dialog] refresh-perms skipped:", refreshErr);
    }
    ElMessage.success("按钮权限已保存");
    emit("saved");
    onClose();
  } catch (err) {
    console.error("[role-button-permission-dialog] save failed:", err);
    ElMessage.error("保存失败");
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped lang="scss">
.rb-layout {
  display: flex;
  gap: 16px;
  height: 520px;
}
.rb-aside {
  width: 260px;
  flex-shrink: 0;
  border-right: 1px solid var(--el-border-color-lighter, #ebeef5);
  padding-right: 12px;
  display: flex;
  flex-direction: column;
}
.rb-search {
  margin-bottom: 8px;
}
.rb-menu-tree {
  flex: 1;
  overflow-y: auto;
}
.rb-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.rb-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  &__left {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  &__right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
}
.rb-current-menu {
  font-weight: 600;
  font-size: 14px;
}
.rb-action-filter {
  width: 140px;
}
.rb-table {
  flex: 1;
}
.rb-code {
  font-family: "SFMono-Regular", Consolas, monospace;
  font-size: 12px;
  color: var(--el-color-primary, #409eff);
}
.rb-footer {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-secondary, #606266);
  text-align: right;
  b {
    color: var(--el-color-primary, #409eff);
  }
}
</style>
