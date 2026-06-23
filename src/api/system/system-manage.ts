/**
 * system-manage 模块
 * 拆分为 types / users / roles / menus 四个子模块
 */
export type {
  RoleItem,
  MenuItem,
  FrontendButtonPermissionRow,
  FrontendMenuPermissionSyncResult,
  SupabaseResult,
  MenuSyncPayload,
  RoleMenuRow
} from './system-manage.types'
export { fetchGetUserList, resetUser, deleteUser, addUser, editUser } from './system-manage-users'
export {
  fetchGetEnableRoleList,
  fetchGetRoleList,
  deleteRole,
  addRole,
  editRole,
  getCurrentRoleMenus
} from './system-manage-roles'
export {
  fetchGetEnableMenuList,
  saveRoleMenuList,
  fetchGetMenuList,
  syncMenusFromRoutes,
  syncFrontendRoutePermissions,
  deleteMenu,
  addMenu,
  addMenuToCurrentUserRole,
  editMenu,
  fetchCurrentUserMenu,
  getRoleButtonPermissions,
  saveRoleButtonPermissions,
  getCurrentUserButtonPermissions
} from './system-manage-menus'
