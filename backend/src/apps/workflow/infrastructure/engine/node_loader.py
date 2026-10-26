"""
动态节点加载器（**插件路径**，非内置节点注册路径）
==================================================

⚠️ 装配契约（ADR-055）：**内置节点的注册路径是
``infrastructure/nodes/__init__.py`` 的显式 import**（触发 ``@work_node`` 装饰器）。
本模块只负责**外部插件目录**的可选扫描，两者不并存、不互相替代。

历史故障（2026-10-25 架构审计 v2 P0-1）：本模块曾被当作内置节点注册路径，
但它扫描的目录 ``backend/modules/work_nodes`` 早已不存在，且失败时
"建空目录 + warning + return"——于是注册表恒空、41 个节点不可达，
而端点仍返回 HTTP 200 + 空列表，契约测试判绿。

现在的行为：
- 插件目录不存在 → info 日志后返回（**不再往源码树里建空目录**）
- 插件目录存在但一个模块都没加载成功 → raise（目录在却全坏 = 装配问题，必须暴露）
"""

import importlib.util
import logging
import os
import pathlib
import sys

logger = logging.getLogger(__name__)

# 外部插件节点目录（相对项目根目录）。内置节点不在这里，见 ADR-055。
_WORK_NODES_REL = "backend/modules/work_nodes"


def load_all_nodes() -> None:
    """从插件目录加载外部工作节点（内置节点见 nodes/__init__.py）"""
    current_file = pathlib.Path(__file__).resolve()
    project_root = current_file.parent.parent.parent.parent
    nodes_folder = os.path.join(str(project_root), _WORK_NODES_REL)

    if not os.path.exists(nodes_folder):
        logger.info(
            "NodeLoader: 插件节点目录不存在，跳过（内置节点由 infrastructure/nodes 显式注册）: %s",
            nodes_folder,
        )
        return

    load_all_nodes_from_folder(nodes_folder)


def load_all_nodes_from_folder(folder_path: str) -> None:
    """从指定目录动态导入所有工作节点模块

    递归扫描目录下的所有 .py 文件，动态导入并注册。
    节点通过 @work_node 装饰器在导入时自动注册到 ALL_WORK_NODES。

    Args:
        folder_path: 节点文件所在目录路径

    Raises:
        RuntimeError: 目录存在但一个模块都未加载成功（装配问题必须暴露）
    """
    loaded_count = 0
    failed_count = 0

    for root, _dirs, files in os.walk(folder_path):
        # 将子目录添加到 sys.path
        if root not in sys.path:
            sys.path.append(root)

        for fname in files:
            if fname.endswith(".py") and not fname.startswith("__"):
                fpath = os.path.join(root, fname)
                rel_path = os.path.relpath(fpath, folder_path)
                modulename = os.path.splitext(rel_path)[0].replace(os.path.sep, ".")

                if modulename in sys.modules:
                    continue

                spec = importlib.util.spec_from_file_location(modulename, fpath)
                if spec is None or spec.loader is None:
                    logger.warning("NodeLoader: cannot create spec for %s", fpath)
                    continue

                module = importlib.util.module_from_spec(spec)
                try:
                    spec.loader.exec_module(module)
                    loaded_count += 1
                    logger.debug("NodeLoader: loaded %s from %s", modulename, fpath)
                except Exception as e:
                    failed_count += 1
                    logger.error("NodeLoader: failed to load %s from %s: %s", modulename, fpath, e)

    logger.info("NodeLoader: from %s — loaded %d nodes, failed %d nodes", folder_path, loaded_count, failed_count)

    if loaded_count == 0 and failed_count > 0:
        raise RuntimeError(
            f"NodeLoader: 插件节点目录 {folder_path} 存在但全部 {failed_count} 个模块加载失败——"
            "插件装配断裂，必须修复（不再静默跳过）"
        )
