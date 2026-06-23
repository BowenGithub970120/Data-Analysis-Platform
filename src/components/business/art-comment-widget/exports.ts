/**
 * Art Comment Widget - 评论组件
 *
 * 提供评论列表和回复功能的组件
 *
 * ## 功能特性
 *
 * - 评论列表展示
 * - 评论发布功能
 * - 回复功能（支持嵌套回复）
 * - 自定义占位符文本
 *
 * ## 使用示例
 *
 * ```vue
 * <template>
 *   <ArtCommentWidget
 *     :comments="commentList"
 *     :show-form="true"
 *     @submit="handleSubmit"
 *     @reply="handleReply"
 *   />
 * </template>
 *
 * <script setup>
 * import { ArtCommentWidget } from '@/components/business/art-comment-widget'
 *
 * const commentList = ref([
 *   {
 *     id: 1,
 *     author: '张三',
 *     content: '这是一条评论',
 *     timestamp: '2024-01-01T00:00:00Z',
 *     replies: []
 *   }
 * ])
 *
 * const handleSubmit = (form) => {
 *   console.log('发布评论', form)
 * }
 *
 * const handleReply = (commentId, author, content) => {
 *   console.log('回复评论', commentId, author, content)
 * }
 * </script>
 * ```
 */

export { default as ArtCommentWidget } from './index.vue'
export type { CommentItem, NewCommentForm, ArtCommentWidgetProps } from './types'
