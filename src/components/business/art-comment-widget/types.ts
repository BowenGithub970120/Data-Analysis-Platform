/**
 * 评论组件类型定义
 */

/** 评论数据项 */
export interface CommentItem {
  /** 评论 ID */
  id: number
  /** 评论者名称 */
  author: string
  /** 评论内容 */
  content: string
  /** 评论时间戳 */
  timestamp: string
  /** 回复列表 */
  replies: CommentItem[]
}

/** 新评论表单 */
export interface NewCommentForm {
  /** 评论者名称 */
  author: string
  /** 评论内容 */
  content: string
}

/** 评论组件 Props */
export interface ArtCommentWidgetProps {
  /** 评论列表 */
  comments?: CommentItem[]
  /** 是否显示评论表单 */
  showForm?: boolean
  /** 占位符文本 - 作者 */
  authorPlaceholder?: string
  /** 占位符文本 - 内容 */
  contentPlaceholder?: string
  /** 发布按钮文本 */
  submitText?: string
}
