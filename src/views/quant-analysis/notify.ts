/**
 * 长任务结果通知（与纯工具函数 quant-common.ts 分离，避免工具模块引入 UI 库副作用）
 *
 * ElMessage 会随页面切换消失，且 toast 层级太弱；批量回测 / 参数扫描 /
 * 工作流运行这类长任务用可驻留的 Notification，切页后仍能看到结果与失败原因。
 */
import { ElNotification } from 'element-plus'

export function notifyLongTask(
  title: string,
  message: string,
  type: 'success' | 'error' | 'warning' | 'info' = 'info'
): void {
  ElNotification({ title, message, type, duration: 6000, position: 'bottom-right' })
}
