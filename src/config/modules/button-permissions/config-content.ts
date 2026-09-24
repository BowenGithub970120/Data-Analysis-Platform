/**
 * 静态按钮权限配置 — 内容域（article 文章管理）。
 */

import type { UnifiedButtonPermissionModule } from './shared'

export const ARTICLE_BUTTON_PERMISSION_MODULES: UnifiedButtonPermissionModule[] = [
  {
    key: 'article',
    label: '文章管理',
    groups: [
      {
        key: 'article:list',
        label: '文章列表',
        buttons: [
          { key: 'article:add', label: '新增文章', icon: 'ri:add-line' },
          { key: 'article:edit', label: '编辑文章', icon: 'ri:edit-line' },
          { key: 'article:delete', label: '删除文章', icon: 'ri:delete-bin-line' },
          { key: 'article:export', label: '导出PDF', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'article:category',
        label: '分类管理',
        buttons: [
          { key: 'article:category:add', label: '新增分类', icon: 'ri:add-line' },
          { key: 'article:category:edit', label: '编辑分类', icon: 'ri:edit-line' },
          { key: 'article:category:delete', label: '删除分类', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:tag',
        label: '标签管理',
        buttons: [
          { key: 'article:tag:add', label: '新增标签', icon: 'ri:price-tag-3-line' },
          { key: 'article:tag:edit', label: '编辑标签', icon: 'ri:edit-line' },
          { key: 'article:tag:delete', label: '删除标签', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:recycle',
        label: '回收站',
        buttons: [
          { key: 'article:recycle:clear', label: '清空回收站', icon: 'ri:delete-bin-line' },
          { key: 'article:recycle:restore', label: '恢复文章', icon: 'ri:arrow-go-back-line' },
          { key: 'article:recycle:delete', label: '永久删除', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:detail',
        label: '文章详情',
        buttons: [
          { key: 'article:detail:edit', label: '编辑文章', icon: 'ri:edit-line' },
          { key: 'article:detail:export-pdf', label: '导出PDF', icon: 'ri:file-pdf-line' }
        ]
      }
    ]
  }
]
