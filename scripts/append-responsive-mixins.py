FILE = r"C:\Users\Scarcity\Desktop\Data-analysis\src\assets\styles\core\mixin.scss"

append = """

// ============================================================
// 响应式断点 Mixin（内联定义，避免 @use 路径解析问题）
// ============================================================
// 使用硬编码像素值，不依赖 $breakpoints map

/// 移动优先：≥ 指定断点
@mixin respond-above($bp) {
  @if $bp == xs  { @media (min-width: 480px)  { @content; } }
  @if $bp == sm  { @media (min-width: 640px)  { @content; } }
  @if $bp == md  { @media (min-width: 768px)  { @content; } }
  @if $bp == ml  { @media (min-width: 960px)  { @content; } }
  @if $bp == lg  { @media (min-width: 1024px) { @content; } }
  @if $bp == xl  { @media (min-width: 1280px) { @content; } }
  @if $bp == 2xl { @media (min-width: 1536px) { @content; } }
  @if $bp == 3xl { @media (min-width: 1920px) { @content; } }
}

/// 桌面优先：≤ 指定断点
@mixin respond-below($bp) {
  @if $bp == xs            { @media (max-width: 479.98px)  { @content; } }
  @if $bp == sm            { @media (max-width: 639.98px)  { @content; } }
  @if $bp == md            { @media (max-width: 767.98px)  { @content; } }
  @if $bp == ml            { @media (max-width: 959.98px)  { @content; } }
  @if $bp == lg            { @media (max-width: 1023.98px) { @content; } }
  @if $bp == xl            { @media (max-width: 1279.98px) { @content; } }
  @if $bp == 2xl          { @media (max-width: 1535.98px) { @content; } }
  @if $bp == 3xl          { @media (max-width: 1919.98px) { @content; } }
  @if $bp == sidebar_collapse { @media (max-width: 1179.98px) { @content; } }
  @if $bp == mobile_sidebar  { @media (max-width: 799.98px)  { @content; } }
}

/// 断点范围
@mixin respond-between($lower, $upper) {
  @if $lower == xs  and $upper == sm  { @media (min-width: 480px)  and (max-width: 639.98px)  { @content; } }
  @if $lower == xs  and $upper == md  { @media (min-width: 480px)  and (max-width: 767.98px)  { @content; } }
  @if $lower == sm  and $upper == md  { @media (min-width: 640px)  and (max-width: 767.98px)  { @content; } }
  @if $lower == sm  and $upper == lg  { @media (min-width: 640px)  and (max-width: 1023.98px) { @content; } }
  @if $lower == md  and $upper == lg  { @media (min-width: 768px)  and (max-width: 1023.98px) { @content; } }
  @if $lower == md  and $upper == xl  { @media (min-width: 768px)  and (max-width: 1279.98px) { @content; } }
  @if $lower == lg  and $upper == xl  { @media (min-width: 1024px) and (max-width: 1279.98px) { @content; } }
  @if $lower == lg  and $upper == 2xl { @media (min-width: 1024px) and (max-width: 1535.98px) { @content; } }
}

// --- 便捷快捷方式 ---

@mixin respond-xs       { @include respond-above(xs)  { @content; } }
@mixin respond-sm       { @include respond-above(sm)  { @content; } }
@mixin respond-md       { @include respond-above(md)  { @content; } }
@mixin respond-ml       { @include respond-above(ml)  { @content; } }
@mixin respond-lg       { @include respond-above(lg)  { @content; } }
@mixin respond-xl       { @include respond-above(xl)  { @content; } }
@mixin respond-2xl      { @include respond-above(2xl) { @content; } }
@mixin respond-below-xs  { @include respond-below(xs)  { @content; } }
@mixin respond-below-sm  { @include respond-below(sm)  { @content; } }
@mixin respond-below-md  { @include respond-below(md)  { @content; } }
@mixin respond-below-ml  { @include respond-below(ml)  { @content; } }
"""

with open(FILE, "a", encoding="utf-8") as f:
    f.write(append)

print("[OK] 已追加响应式 mixin 到 mixin.scss")
