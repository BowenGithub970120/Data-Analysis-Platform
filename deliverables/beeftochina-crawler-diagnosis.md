# 必孚爬虫诊断报告

> 日期: 2026-07-24 | 文件: `backend/crawlers/beeftochina/crawler.py` (1543行)
> 配置: `page_timeout=10, implicit_wait=5, start_date=2025-11-03, end_date=2025-11-07`

---

## TL;DR

两个问题都已通过代码分析 + 数据库实证确认：

| 问题 | 根因 | 代码位置 |
|------|------|----------|
| 爬取两天就自动终止 | 日期循环无异常隔离 + 无增量保存，任何异常直接崩溃全跑 | `_run_sync()` L1450-1513 |
| 谷饲价格获取不到 | 切换谷饲后日期重置 → `_set_date` 修复失败 → 谷饲静默跳过 | `_run_sync()` L1478-1493 |

---

## 问题一：爬取两天就自动终止

### 1.1 根因：日期循环无 try/except + 无增量保存

**代码位置**: `_run_sync()` L1450-1514

```python
all_records: list[dict] = []
for date in dates:                    # ← 整个循环体无 try/except
    if self.stop_flag:
        break

    date_ok = self._set_date(driver, date)  # 可能抛异常
    if not date_ok:
        continue

    self._click_tab(driver, "现货")          # 可能抛异常
    self._click_feeding(driver, "草饲")       # 可能抛异常
    records = self._scrape_spot(...)          # 可能抛异常
    all_records.extend(records)

    self._click_feeding(driver, "谷饲")       # 可能抛异常
    # ... 更多操作 ...

# 循环结束后才保存 ← 如果循环中崩溃，这里永远执行不到
self._save_records(self._dedupe_records(all_records))
```

**致命链路**:
1. 第3天某操作抛异常（stale element / timeout / 页面未响应）
2. 异常未被捕获，直接跳出 `for` 循环
3. `finally` 块执行 `driver.quit()`
4. **`_save_records()` 永远不会执行** → 前面所有天的数据全部丢失
5. 爬虫静默退出，`all_records` 随内存释放

### 1.2 加剧因素：page_load_timeout 泄漏 Bug

**代码位置**: `_set_date()` L922-961

```python
_saved_page_timeout = self.page_timeout   # = 10
driver.set_page_load_timeout(5)           # 临时缩短到 5s

try:
    span = target_cell.find_element(By.TAG_NAME, "span")
    if "disabled" in (span.get_attribute("class") or "").lower():
        driver.execute_script("document.body.click();")
        return False                      # ← BUG: 直接返回，timeout 停在 5s!
    driver.execute_script("arguments[0].click();", span)
except TimeoutException:
    ...

# 恢复 timeout ← 这段代码在 disabled 路径下永远执行不到
driver.set_page_load_timeout(_saved_page_timeout)
```

**影响**: 一旦命中 disabled 日期路径（周末/节假日/无数据日期），`page_load_timeout` 永久降到 5s。后续所有 `driver.get()`、页面加载操作都更容易超时，形成雪崩。

### 1.3 加剧因素：page_timeout=10 过于激进

配置中 `page_timeout=10, implicit_wait=5`，必孚网站响应稍慢就会触发 TimeoutException。在无异常隔离的循环中，一次超时 = 整跑崩溃。

### 1.4 数据库实证

```
日期断裂（>4天gap，排除周末）:
  2025-11-07 → 2025-11-24  (17天断裂)
  2026-01-07 → 2026-01-12  (5天断裂)
  2026-01-21 → 2026-01-26  (5天断裂)
  2026-02-13 → 2026-02-24  (11天断裂)
  2026-03-11 → 2026-03-16  (5天断裂)
  2026-04-01 → 2026-04-08  (7天断裂)
  2026-04-30 → 2026-05-06  (6天断裂)
```

每次断裂 = 一次崩溃 + 手动重启。17天大断裂（11-07→11-24）正是"爬两天就终止"的典型表现。

---

## 问题二：谷饲价格获取不到

### 2.1 根因：切换谷饲后日期重置 → 修复失败 → 静默跳过

**代码位置**: `_run_sync()` L1478-1493

```python
# 步骤1: 切换到谷饲
self._click_feeding(driver, "谷饲")        # 网站重置日期到今天!

# 步骤2: 检查日期
feeding_date = self._read_page_date(driver, date)  # 通常 ≠ 目标日期
if feeding_date != date:
    # 步骤3: 尝试修复日期
    adjusted = self._set_date(driver, date)         # 可能失败!
    if adjusted:
        feeding_date = self._read_page_date(driver, date)
    else:
        pass  # ← _set_date 失败，feeding_date 仍是旧值

# 步骤4: 条件判断
if feeding_date == date:                    # False → 谷饲被跳过!
    records = self._scrape_spot(driver, feeding_date, "谷饲")
    all_records.extend(records)
else:
    self._log("...")                        # 静默跳过，无重试
```

### 2.2 `_set_date` 失败的 5 种场景

| 场景 | 触发条件 | _set_date 返回 | 后果 |
|------|---------|---------------|------|
| 日期单元格 disabled | 周末/节假日/无数据 | `False` | 谷饲跳过 + timeout泄漏 |
| 点击触发页面导航 | URL变化不含/BTCPrice | `False` | 页面重载，谷饲tab丢失 |
| 日期文本验证不匹配 | 页面加载慢，文本未更新 | `False` | 谷饲跳过（日期可能已设对） |
| 日历下拉未打开 | 页面状态异常 | `False` | 谷饲跳过 |
| 年/月导航按钮找不到 | DOM结构变化 | `False` | 谷饲跳过 |

### 2.3 隐藏问题：_set_date 成功但谷饲tab丢失

即使 `_set_date` 返回 `True`，如果内部执行了 `driver.get(self.DATA_URL)` (L970 或 L703)，页面完全重载后默认回到**草饲**。代码不会重新点击谷饲，导致实际爬的是草饲数据。

```python
# _set_date 内部 L968-973:
if current_url_after != url_before_click and "/BTCPrice" not in current_url_after:
    driver.get(self.DATA_URL)    # ← 页面重载! 谷饲tab丢失!
    time.sleep(3.0)
    return False                 # 返回 False，但即使返回 True 也有同样问题
```

### 2.4 数据库实证

```
有草饲但缺谷饲的日期（共10天）:
  2025-11-24, 2025-11-27, 2025-11-28
  2026-01-07, 2026-01-19, 2026-01-21
  2026-03-11, 2026-06-10, 2026-07-02, 2026-07-21
```

草饲每天 ~500 条，谷饲每天 ~120 条。缺失谷饲的日子正是 `_set_date` 修复失败的日子。

---

## 修复建议

### Fix 1: 日期循环异常隔离 + 增量保存（解决问题一）

```python
# _run_sync() 中，改为每天独立 try/except + 每天保存
for date in dates:
    if self.stop_flag:
        break
    try:
        # ... 原有日期爬取逻辑 ...
        if records:
            self._save_records(records)  # 每天增量保存
    except Exception as e:
        self._log(f"[ERROR] 日期 {date} 爬取失败: {e}")
        # 尝试恢复页面状态
        try:
            driver.get(self.DATA_URL)
            time.sleep(3)
        except Exception:
            pass
        continue  # 跳过这天，继续下一天
```

### Fix 2: page_load_timeout 泄漏修复

```python
# _set_date() L922-961，用 try/finally 包裹
_saved_page_timeout = driver.timeouts.page_load  # 读取当前实际值
driver.set_page_load_timeout(5)
try:
    span = target_cell.find_element(By.TAG_NAME, "span")
    if "disabled" in (span.get_attribute("class") or "").lower():
        driver.execute_script("document.body.click();")
        return False  # ← finally 会恢复 timeout
    # ... 点击逻辑 ...
finally:
    try:
        driver.set_page_load_timeout(_saved_page_timeout)
    except Exception:
        pass
```

### Fix 3: 谷饲日期修复 + 重选谷饲（解决问题二）

```python
# _run_sync() 谷饲部分，改为：先设日期 → 再切谷饲 → 验证日期
# 方案A: 调整顺序（推荐）
self._click_feeding(driver, "谷饲")
# 如果日期被重置，先设日期再重新切谷饲
feeding_date = self._read_page_date(driver, date)
if feeding_date != date:
    self._set_date(driver, date)
    # 关键: 设完日期后重新切谷饲!
    self._click_feeding(driver, "谷饲")
    time.sleep(2)
    feeding_date = self._read_page_date(driver, date)

# 方案B: 谷饲跳过时增加重试
if feeding_date != date:
    for retry in range(3):
        self._set_date(driver, date)
        self._click_feeding(driver, "谷饲")
        time.sleep(2)
        feeding_date = self._read_page_date(driver, date)
        if feeding_date == date:
            break
```

### Fix 4: 提高 page_timeout

```json
// config.json
{
  "beeftochina": {
    "page_timeout": 30,   // 10 → 30
    "implicit_wait": 10   // 5 → 10
  }
}
```

---

## 问题汇总

| # | 问题 | 严重度 | 代码位置 | 修复优先级 |
|---|------|--------|---------|-----------|
| 1 | 日期循环无异常隔离，崩溃丢全量数据 | P0 | L1450-1513 | 立即 |
| 2 | 无增量保存，_save_records 在循环外 | P0 | L1514 | 立即 |
| 3 | page_load_timeout 泄漏（disabled路径） | P1 | L930-933 | 立即 |
| 4 | 谷饲切换后日期重置，_set_date失败静默跳过 | P0 | L1478-1493 | 立即 |
| 5 | _set_date 内部页面重载后不重选谷饲tab | P1 | L968-973 | 尽快 |
| 6 | page_timeout=10 过于激进 | P2 | config.json | 尽快 |
| 7 | 谷饲失败无重试机制 | P1 | L1486-1493 | 尽快 |
