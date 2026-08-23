declare module '@wangeditor/editor-for-vue' {
  import type { DefineComponent } from 'vue'

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  export const Editor: DefineComponent<Record<string, unknown>, Record<string, unknown>, any>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  export const Toolbar: DefineComponent<Record<string, unknown>, Record<string, unknown>, any>
}
