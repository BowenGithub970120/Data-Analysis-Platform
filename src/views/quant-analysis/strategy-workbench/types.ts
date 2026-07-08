/**
 * Strategy Workbench 类型定义
 * ==============================
 * 重新导出 workflow / experiment 类型 + WorkbenchTab 联合类型
 */

import type { Workflow } from '@/views/quant-analysis/workflow/types'
import type { Experiment } from '@/views/quant-analysis/experiment/types'

export type WorkbenchTab = 'workflow' | 'experiment'

export type { Workflow, Experiment }
