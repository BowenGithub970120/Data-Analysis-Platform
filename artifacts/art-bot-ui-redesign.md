# Art Bot 聊天窗口 UI 优化报告

## 改动文件

`src/components/core/layouts/art-chat-window/index.vue`

## 优化维度

### 1. 头部 (Header)

| Before                     | After                                               |
| -------------------------- | --------------------------------------------------- |
| 纯文字标题，无品牌感       | 新增 36px Bot 头像容器，渐变背景（主色→辅色）       |
| 8px 在线状态点，几乎不可见 | 7px 状态点 + 绿色 glow 发光效果                     |
| ElIcon 关闭按钮无样式      | 32px 点击区域，hover 灰色背景 + 圆角，带 aria-label |
| 无分割线                   | 底部 card-border 分割线                             |

### 2. 空状态 (Empty State)

| Before             | After                                               |
| ------------------ | --------------------------------------------------- |
| 单调 64px 圆圈容器 | 72px 双层结构：内层 emoji + 外层脉冲动画光环        |
| 单行灰字提示       | 双行排版：标题 `Art Bot`（粗体） + 模型名用主色高亮 |
| 无动画             | `ring-pulse` 3s 脉冲动画（缩放+透明度）             |

### 3. 消息气泡 (Message Bubbles)

| Before                    | After                                                         |
| ------------------------- | ------------------------------------------------------------- |
| 简单背景色，无视觉层次    | Bot 气泡 `rounded-tl` 缺口设计，Me 气泡 `rounded-tr` 缺口设计 |
| 无入场动画                | `msg-enter` 25ms 淡入+上移动画                                |
| Avatar 无阴影             | `shadow-xs` 微阴影                                            |
| 文字色直接用 `text-g-900` | 统一使用 `--text-primary` 语义令牌                            |

### 4. 分隔条 (Resize Bar)

| Before                  | After                                   |
| ----------------------- | --------------------------------------- |
| 4px 高，12px 容器       | 5px 高，16px 容器（更大的可拖拽热区）   |
| 通过 `group` 伪类 hover | 直接 `:hover` / `:active` 触发展宽+变色 |
| 拖拽中颜色不明显        | `resizing` 类主色高亮                   |

### 5. 工具栏 (Toolbar)

| Before                     | After                                               |
| -------------------------- | --------------------------------------------------- |
| `!w-39` (156px) 选择器     | `!w-[148px]` 紧凑宽度                               |
| `!mx-0.5` (2px) 分隔线间距 | `!mx-1` (4px) 分隔线间距，专用 `toolbar-divider` 类 |

### 6. 输入卡片 (Input Card)

| Before | After |
| --- | --- |
| 发送按钮 `!rounded-lg !px-5` | 统一 `chat-send-btn` 类：`radius-md` + `min-width: 64px` + `height: 36px` |
| 按钮无最小宽度 | 停止/发送按钮统一尺寸，切换按钮时不 layout shift |
| `hidden` 类隐藏文件上传 input | `sr-only` 可访问隐藏（屏幕阅读器可读） |
| shortcut hint `opacity: 0.7` | `opacity: 0.65` + `user-select: none` |

### 7. 底部区域 (Footer)

| Before       | After                                                 |
| ------------ | ----------------------------------------------------- |
| 无顶部分割线 | `border-top` 使用 `--art-card-border`                 |
| 无底色       | `background: var(--default-box-color)` 独立于抽屉背景 |

## 设计令牌合规

- 所有颜色均通过 `--art-*` / `--text-*` / `--el-*` 令牌引用
- 暗色模式通过 `.dark` 选择器覆盖，自动适配
- 圆角使用 `--radius-sm`(6px) / `--radius-md`(8px) / `--radius-lg`(12px)
- 阴影使用 `--shadow-xs`
- 过渡动画统一 `0.15s-0.3s ease`
- 主色调使用 `oklch(0.7 0.23 260)` 即 `--art-primary`

## JS 逻辑

- 零改动，仅 HTML 结构 + CSS 变化
