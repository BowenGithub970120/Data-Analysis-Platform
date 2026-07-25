/**
 * IAM (Identity and Access Management) 类型导出
 *
 * 原 useIamStore 已移除（零引用死代码）。
 * 保留类型重导出，供其他模块通过 @/store/modules/iam 引用 IAM 相关类型。
 */
export type {
  User,
  Role,
  Permission,
  LoginParams,
  RegisterParams,
  CreateUserParams,
  UpdateUserParams,
  AssignRoleParams
} from '@/repositories/iam'
