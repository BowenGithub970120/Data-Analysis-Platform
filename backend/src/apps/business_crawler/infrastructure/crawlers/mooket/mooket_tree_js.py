"""牧集 Arco 树虚拟滚动相关页面 JS 片段。"""

_TREE_SCROLL_TOP_FN = """() => {
  const t = document.querySelector('.detail-left .arco-tree');
  return t ? t.scrollTop : -1;
}"""

# 读取当前渲染窗口内的全部节点，并标注窗口内的分类归属（最近的 level-0 前驱文本，
# 窗口内没有 level-0 前驱时为 null）。虚拟滚动下滚过分类根节点后窗口里不再有
# level-0，跨滚动步的分类归属由 Python 侧持续追踪。
_TREE_WINDOW_FN = """() => {
  const all = Array.from(document.querySelectorAll('.detail-left .arco-tree-node'));
  let cat = null;
  return all.map(n => {
    const level = n.getAttribute('data-level') || '';
    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
    if (level === '0') cat = text;
    return {
      level,
      text,
      sku: n.getAttribute('packagecode') || '',
      cat: level === '0' ? text : cat
    };
  });
}"""

_TREE_SCROLL_BY_FN = """(delta) => {
  const t = document.querySelector('.detail-left .arco-tree');
  if (!t) return -1;
  t.scrollTop += delta;
  return t.scrollTop;
}"""

_TREE_SCROLL_TO_FN = """(top) => {
  const t = document.querySelector('.detail-left .arco-tree');
  if (t) t.scrollTop = top;
}"""

_TREE_AT_BOTTOM_FN = """() => {
  const t = document.querySelector('.detail-left .arco-tree');
  return !t || t.scrollTop + t.clientHeight >= t.scrollHeight - 2;
}"""

# 在当前 DOM 中按 level+text 找产地节点，读取其后的 level-2 叶子 SKU。
# 产地叶子默认折叠，只有点击展开后才渲染进 DOM；按文本查找而非下标，
# 避免虚拟滚动重建 DOM 后索引错位。
_ORIGIN_LEAF_SKUS_FN = """(payload) => {
  const all = Array.from(document.querySelectorAll('.detail-left .arco-tree-node'));
  const rootIdx = all.findIndex(n =>
    n.getAttribute('data-level') === '0' &&
    (n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '').includes(payload.target)
  );
  const start = rootIdx < 0 ? 0 : rootIdx + 1;
  const textOf = n => n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
  for (let i = start; i < all.length; i++) {
    const n = all[i];
    if (n.getAttribute('data-level') === '0') break;
    if (n.getAttribute('data-level') === '1' && textOf(n) === payload.text) {
      const out = [];
      for (let j = i + 1; j < all.length; j++) {
        const lv = all[j].getAttribute('data-level');
        if (lv === '0' || lv === '1') break;
        out.push(all[j].getAttribute('packagecode') || '');
      }
      return out;
    }
  }
  return [];
}"""

# 在页面上下文内按 level+text 查找并点击节点（title 或 switcher）。
# 不能用 Playwright 的 nth(idx).click()：它会自动滚动到元素，虚拟滚动重建 DOM
# 后早前算出的 idx 已指向别的节点。
_CLICK_SCOPED_ORIGIN_FN = """(payload) => {
  const all = Array.from(document.querySelectorAll('.detail-left .arco-tree-node'));
  const rootIdx = all.findIndex(n =>
    n.getAttribute('data-level') === '0' &&
    (n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '').includes(payload.target)
  );
  const start = rootIdx < 0 ? 0 : rootIdx + 1;
  const textOf = n => n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
  for (let i = start; i < all.length; i++) {
    const n = all[i];
    if (n.getAttribute('data-level') === '0') break;
    if (n.getAttribute('data-level') === '1' && textOf(n) === payload.text) {
      const targetEl = payload.part === 'switcher'
        ? n.querySelector('.arco-tree-node-switcher')
        : n.querySelector('.arco-tree-node-title');
      const el = targetEl || n;
      el.scrollIntoView({ block: 'center' });
      el.click();
      return true;
    }
  }
  return false;
}"""
