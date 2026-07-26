"""
动态节点加载器
===============

移植自 panda_plugins.utils.work_node_loader.py
改动：
  - 修改默认扫描路径为 backend/modules/work_nodes/
  - 移除 common.logging.system_logger 依赖，改用 logging.getLogger
  - 移除 setup_logging() 调用
"""

import importlib.util
import logging
import os
import pathlib
import sys

logger = logging.getLogger(__name__)

# 默认扫描的节点目录（相对于项目根目录）
_WORK_NODES_REL = "backend/modules/work_nodes"


def load_all_nodes() -> None:
    """从默认节点目录加载所有工作节点

    扫描 backend/modules/work_nodes/ 目录下的所有 .py 文件，
    动态导入并注册到 ALL_WORK_NODES。
    """
    # 解析项目根目录
    current_file = pathlib.Path(__file__).resolve()
    project_root = current_file.parent.parent.parent.parent  # backend/modules/workflow_engine/ → project root
    nodes_folder = os.path.join(str(project_root), _WORK_NODES_REL)

    if not os.path.exists(nodes_folder):
        logger.warning("NodeLoader: nodes folder does not exist: %s", nodes_folder)
        os.makedirs(nodes_folder, exist_ok=True)
        return

    load_all_nodes_from_folder(nodes_folder)


def load_all_nodes_from_folder(folder_path: str) -> None:
    """从指定目录动态导入所有工作节点模块

    递归扫描目录下的所有 .py 文件，动态导入并注册。
    节点通过 @work_node 装饰器在导入时自动注册到 ALL_WORK_NODES。

    Args:
        folder_path: 节点文件所在目录路径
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
