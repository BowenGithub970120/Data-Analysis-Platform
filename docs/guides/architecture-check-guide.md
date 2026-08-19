# 架构审查自动化工具 - 安装和使用指南

## 📦 已创建的文件

1. **`scripts/architecture_check.py`** - 架构规则检查工具
2. **`.pre-commit-config.yaml`** - Pre-commit框架配置文件
3. **`scripts/pre-commit`** - 备选的Git钩子脚本

---

## 🚀 安装方法

### 方法1：使用pre-commit框架（推荐）

```bash
# 1. 安装pre-commit
pip install pre-commit

# 2. 安装Git钩子
pre-commit install

# 3. 测试运行（检查所有模块）
pre-commit run --all-files
```

### 方法2：手动安装Git钩子（备选）

```bash
# 复制钩子脚本到.git/hooks目录
cp scripts/pre-commit .git/hooks/pre-commit

# 添加执行权限
chmod +x .git/hooks/pre-commit
```

---

## 🔧 使用方法

### 检查单个模块

```bash
python scripts/architecture_check.py backtest
python scripts/architecture_check.py market_data
```

### 检查所有模块

```bash
python scripts/architecture_check.py --all
```

### 提交时自动检查

安装pre-commit后，每次`git commit`会自动运行架构检查。

如果检查失败，提交会被阻止，并显示错误信息。

**跳过检查（不推荐）**：

```bash
git commit --no-verify
```

---

## 📋 检查内容

架构检查工具会检查以下项目：

1. ✅ **DDD分层目录** - 是否存在domain/、application/、infrastructure/、api/
2. ✅ **各层必需文件** - 如entities.py、command_handlers.py等
3. ✅ **CQRS模式** - command_handlers.py和query_handlers.py是否实现
4. ⚠️ **依赖方向** - 上层是否错误依赖了下层
5. ⚠️ **测试文件** - 是否存在对应的测试文件
6. ✅ **架构模式声明** - 读取 `__architecture_pattern__` 变量，支持 `standard` 和 `service-only` 两种模式

### 架构模式声明

模块可在 `__init__.py` 中声明架构模式变体：

```python
# backend/src/apps/scheduler/__init__.py
__architecture_pattern__ = "service-only"
```

| 模式 | 说明 | CQRS 检查 | 必需文件 |
| --- | --- | --- | --- |
| `standard`（默认） | 标准 DDD + CQRS | ✅ 执行 | entities/value_objects/repositories + commands/queries/handlers |
| `service-only` | 服务类模式 | ❌ 跳过 | entities + services + repositories + controllers |

---

## 📊 检查结果示例

### ✅ 通过（backtest模块）

```
============================================================
检查模块: backtest
============================================================

[1/5] 检查DDD分层目录...
  ✅ domain/
  ✅ application/
  ...

✅ 架构检查通过!

检查完成: 1 个模块
  ❌ 错误: 0
  ⚠️  警告: 0
```

### ⚠️ 警告（market_data模块）

```
⚠️  发现 15 个警告:
  ⚠️  层级目录为空: domain/
  ⚠️  domain/entities.py 不存在
  ...
```

---

## 🔧 自定义检查规则

编辑 `scripts/architecture_check.py` 文件，修改以下常量：

```python
# DDD分层规范
REQUIRED_LAYERS = ['domain', 'application', 'infrastructure', 'api']

# 各层必需的文件
LAYER_REQUIRED_FILES = {
    'domain': ['entities.py', 'value_objects.py', 'repositories.py'],
    'application': ['commands.py', 'queries.py', 'command_handlers.py', 'query_handlers.py'],
    ...
}
```

---

## 📝 架构规则文档

完整的架构规范请参考：`docs/architecture-rules.md`

---

## 🚨 常见问题

### Q: 检查失败，如何修复？

A: 根据错误提示，补充缺少的文件或修正依赖方向。参考`docs/architecture-rules.md`中的示例。

### Q: 如何临时跳过检查？

A: 使用 `git commit --no-verify`，但不推荐。

### Q: 如何更新检查规则？

A: 直接编辑 `scripts/architecture_check.py` 文件。

---

## ✅ 完成！

现在你的项目有了自动化的架构审查工具。每次提交代码前，都会自动检查是否遵循DDD架构规范。
