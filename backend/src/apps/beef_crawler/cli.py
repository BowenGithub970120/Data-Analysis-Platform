"""
backend/cli.py — 命令行工具函数

import logging

logger = logging.getLogger(__name__)

将 run_server.py 中的 CLI 辅助功能集中到此处，
使 run_server.py 专注于服务启动逻辑。

支持的命令：
  python run_server.py --stop           # 停止服务
  python run_server.py --status         # 查看服务状态
  python run_server.py --add-sample     # 添加示例数据
  python run_server.py --build-frontend # 构建前端
"""

import logging

logger = logging.getLogger(__name__)


import os

import psutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PID_FILE = os.path.join(PROJECT_ROOT, ".server.pid")


# ── PID 文件管理 ─────────────────────────────────────────────────────


def write_pid(pid: int) -> None:
    """写入 PID 文件"""
    with open(PID_FILE, "w") as f:
        f.write(str(pid))


def read_pid() -> int | None:
    """读取 PID 文件，文件不存在或内容无效时返回 None"""
    try:
        with open(PID_FILE) as f:
            return int(f.read().strip())
    except Exception as _exc:
        logger.exception("Suppressed error in cli")
        return None


def remove_pid() -> None:
    """删除 PID 文件（静默失败）"""
    try:
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
    except Exception as _exc:
        logger.exception("Suppressed error in cli")
        pass


def is_process_running(pid: int) -> bool:
    """检查 PID 对应的 Python 进程是否仍在运行"""
    try:
        proc = psutil.Process(pid)
        return proc.is_running() and "python" in proc.name().lower()
    except Exception as _exc:
        logger.exception("Suppressed error in cli")
        return False


# ── CLI 命令实现 ──────────────────────────────────────────────────────


def stop_server() -> None:
    """停止正在运行的服务进程"""
    pid = read_pid()
    if not pid:
        logger.info("未找到 PID 文件，尝试查找 Python 进程...")
        stopped = False
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                cmdline = " ".join(proc.info["cmdline"] or [])
                if "python" in proc.info["name"].lower() and "run_server.py" in cmdline:
                    logger.info(f"终止进程 {proc.info['pid']}: {cmdline[:80]}...")
                    proc.terminate()
                    stopped = True
            except Exception as _exc:
                logger.exception("Suppressed error in cli")
                pass
        logger.info("已发送终止信号，等待进程关闭..." if stopped else "未找到运行中的服务进程")
        return

    if is_process_running(pid):
        logger.info(f"停止服务 (PID: {pid})...")
        try:
            proc = psutil.Process(pid)
            proc.terminate()
            try:
                proc.wait(timeout=5)
                logger.info("服务已停止")
            except psutil.TimeoutExpired:
                logger.info("进程未响应，强制结束...")
                proc.kill()
                logger.info("服务已强制停止")
        except Exception as e:
            logger.info(f"停止服务时出错: {e}")
    else:
        logger.info(f"进程 {pid} 未运行")

    remove_pid()


def show_status() -> None:
    """显示服务运行状态"""
    pid = read_pid()
    if pid and is_process_running(pid):
        try:
            proc = psutil.Process(pid)
            logger.info(f"服务运行中 (PID: {pid})")
            logger.info(f"  启动时间: {proc.create_time()}")
            logger.info(f"  内存使用: {proc.memory_info().rss / 1024 / 1024:.1f} MB")
            logger.info(f"  CPU使用率: {proc.cpu_percent(interval=0.1)}%")
        except Exception as e:
            logger.warning(f"获取进程信息失败: {e}")
    else:
        logger.info("服务未运行")
        if pid:
            remove_pid()


def add_sample_data() -> None:
    """向数据库写入示例企业数据（用于演示/测试）"""
    from beef_crawler import database as db

    logger.info("初始化数据库...")
    db.init_monitor_db()

    cifer_enterprises = [
        {
            "source": "海关总署CIFER查询",
            "enterprise_name": "JBS S/A",
            "register_no": "BRA-001",
            "country": "巴西",
            "region": "",
            "product_category": "牛肉产品",
            "product_types": "冷冻牛肉、牛肉罐头",
            "status": "暂停进口",
            "url": "https://ciferquery.singlewindow.cn/enterprise/BRA-001",
            "publish_time": "2024-01-15",
        },
        {
            "source": "海关总署CIFER查询",
            "enterprise_name": "CARGILL MEAT SOLUTIONS CORP",
            "register_no": "USA-001",
            "country": "美国",
            "region": "",
            "product_category": "牛肉产品",
            "product_types": "冷冻牛肉",
            "status": "正常",
            "url": "https://ciferquery.singlewindow.cn/enterprise/USA-001",
            "publish_time": "2024-02-20",
        },
        {
            "source": "海关总署CIFER查询",
            "enterprise_name": "AURORA DAIRY GROUP",
            "register_no": "AUS-001",
            "country": "澳大利亚",
            "region": "",
            "product_category": "牛肉产品",
            "product_types": "冷冻牛肉、冰鲜牛肉",
            "status": "正常",
            "url": "https://ciferquery.singlewindow.cn/enterprise/AUS-001",
            "publish_time": "2024-03-10",
        },
    ]
    meat_enterprises = [
        {
            "source": "输华肉类产品名单",
            "enterprise_name": "FRIGORIFICO GUARANI S.A.C.",
            "register_no": "PY-001",
            "country": "巴拉圭",
            "region": "南美洲",
            "product_category": "输华肉类",
            "product_types": "冷冻牛肉",
            "status": "正常",
            "url": "https://example.com/meat-enterprise/PY-001",
            "publish_time": "2024-01-01",
        },
        {
            "source": "输华肉类产品名单",
            "enterprise_name": "ESTABLECIMIENTO FRIGORIFICO MODELO S.A.",
            "register_no": "AR-001",
            "country": "阿根廷",
            "region": "南美洲",
            "product_category": "输华肉类",
            "product_types": "冷冻牛肉、冰鲜牛肉",
            "status": "正常",
            "url": "https://example.com/meat-enterprise/AR-001",
            "publish_time": "2024-01-15",
        },
        {
            "source": "输华肉类产品名单",
            "enterprise_name": "COPERATIVE CAARBEKE B.V.",
            "register_no": "NL-001",
            "country": "荷兰",
            "region": "欧洲",
            "product_category": "输华肉类",
            "product_types": "冷冻牛肉",
            "status": "暂停进口",
            "url": "https://example.com/meat-enterprise/NL-001",
            "publish_time": "2024-02-01",
        },
    ]

    logger.info("添加示例企业数据...")
    all_ents = cifer_enterprises + meat_enterprises
    for ent in all_ents:
        db.insert_monitor_enterprise(ent)
        loc = ent.get("country") or ent.get("region", "")
        logger.info(f"  添加: {ent['enterprise_name']} ({loc})")
    logger.info(f"\n总计: {len(all_ents)} 条企业数据")


def build_frontend() -> None:
    """构建前端（已合并到主项目，请在项目根目录执行 pnpm build）"""
    logger.info("[INFO] 爬虫服务不再维护独立前端。")
    logger.info("[INFO] 请在项目根目录执行: pnpm build")


def print_usage() -> None:
    """打印命令行使用说明"""
    logger.info("""
使用方法:
  python run_server.py                  # 启动服务
  python run_server.py --stop           # 停止服务
  python run_server.py --status         # 查看服务状态
  python run_server.py --add-sample     # 添加示例数据
  python run_server.py --build-frontend # 构建前端
""")
