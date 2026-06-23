"""
实时监控 Scrapy 子进程 - 捕获完整 stdout/stderr 输出
直接调用 article_scheduler 触发爬取，同时读取子进程输出
"""

import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

# 设置路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend", "beef_crawler"))

# 禁用所有警告
import warnings  # noqa: E402

warnings.filterwarnings("ignore")

# 设置日志级别以只看到关键信息
os.environ["LOG_LEVEL"] = "INFO"

# 获取 python

python_exe = sys.executable

print(f"Python: {python_exe}")
print(f"Working dir: {os.getcwd()}")
print(f"sys.path[0]: {sys.path[0]}")

# 读取实际的 _SCRAPY_SCRIPT_TEMPLATE
with open(
    os.path.join(os.path.dirname(__file__), "backend", "beef_crawler", "schedulers", "article_scheduler.py"),
    encoding="utf-8",
) as f:
    content = f.read()

# 提取 _DEFAULT_SPIDER_TIMEOUT 和 _PER_SPIDER_TIMEOUTS
import re  # noqa: E402

default_timeout_match = re.search(r"_DEFAULT_SPIDER_TIMEOUT\s*=\s*(\d+)", content)
per_timeout_match = re.search(r"_PER_SPIDER_TIMEOUTS\s*=\s*\{(.+?)\}", content, re.DOTALL)
default_spider_timeout = int(default_timeout_match.group(1)) if default_timeout_match else 120
per_spider_timeouts = {}
if per_timeout_match:
    timeout_block = per_timeout_match.group(1)
    pairs = re.findall(r"""['"](\w+)['"]\s*:\s*(\d+)""", timeout_block)
    for k, v in pairs:
        per_spider_timeouts[k] = int(v)
print(f"超时配置: 默认={default_spider_timeout}s, 单独={per_spider_timeouts}")

# 提取 _SCRAPY_SCRIPT_TEMPLATE
template_match = re.search(r'_SCRAPY_SCRIPT_TEMPLATE\s*=\s*"""(.*?)"""', content, re.DOTALL)
if template_match:
    script_template = template_match.group(1)
else:
    # 尝试从 heredoc 风格的赋值中提取
    lines = content.split("\n")
    template_lines = []
    in_template = False
    for line in lines:
        if (
            '"""' in line
            and "_SCRAPY_SCRIPT_TEMPLATE" in content[max(0, content.find(line) - 200) : content.find(line) + 200]
        ):
            if not in_template:
                # 检查引号在行中的位置
                quote_count = line.count('"""')
                if quote_count >= 2:
                    # 整行都是模板
                    template_lines.append(line[line.find('"""') + 3 : line.rfind('"""')])
                    continue
                elif quote_count == 1:
                    in_template = True
                    template_lines.append(line[line.find('"""') + 3 :] + "\n")
            else:
                # 模板结束
                template_lines.append(line[: line.find('"""')] + "\n")
                in_template = False
                break
        elif in_template:
            template_lines.append(line + "\n")

    # 更简单的方法：直接从原始文件搜索
    print("直接读取子进程脚本模板...")

# 直接导入并使用 article_scheduler 的常量
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

# 重新读取，不使用 re，直接从 article_scheduler.py 读取 _SCRAPY_SCRIPT_TEMPLATE
with open(
    os.path.join(os.path.dirname(__file__), "backend", "beef_crawler", "schedulers", "article_scheduler.py"),
    encoding="utf-8",
) as f:
    content = f.read()

# 找 _SCRAPY_SCRIPT_TEMPLATE 的值（heredoc 格式）
# 格式是 _SCRAPY_SCRIPT_TEMPLATE = """...template..."""
start = content.find('_SCRAPY_SCRIPT_TEMPLATE = """')
if start == -1:
    start = content.find("_SCRAPY_SCRIPT_TEMPLATE = '''")
    triple = "'''"
else:
    triple = '"""'

if start != -1:
    start = content.find(triple, start) + 3
    end = content.find(triple, start)
    script_template = content[start:end]
    print(f"模板长度: {len(script_template)} 字符")
    print(f"模板前100字符: {script_template[:100]}")
else:
    print("无法找到 _SCRAPY_SCRIPT_TEMPLATE")
    sys.exit(1)

# 渲染模板
global_limit = 10
per_spider_limits = {}

script_content = script_template.format(
    global_limit=global_limit,
    per_spider_limits=json.dumps(per_spider_limits),
    default_spider_timeout=default_spider_timeout,
    per_spider_timeouts=json.dumps(per_spider_timeouts),
)

# 写入临时文件
import tempfile  # noqa: E402

tmp_path = os.path.join(tempfile.gettempdir(), "scrapy_monitor_test.py")
with open(tmp_path, "w", encoding="utf-8") as f:
    f.write(script_content)

print(f"\n临时脚本: {tmp_path}")
print(f"Backend目录: {os.path.join(os.path.dirname(__file__), 'backend')}")

# 构建环境
env = os.environ.copy()
pythonpath = env.get("PYTHONPATH", "")
env["PYTHONPATH"] = f"{os.path.join(os.path.dirname(__file__), 'backend')}{os.pathsep}{pythonpath}"

print(f"\nPYTHONPATH: {env['PYTHONPATH'][:200]}...")

# 启动进程
import contextlib  # noqa: E402
import subprocess  # noqa: E402

proc = subprocess.Popen(
    [python_exe, tmp_path],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    cwd=os.path.join(os.path.dirname(__file__), "backend"),
    env=env,
    stdin=subprocess.DEVNULL,
)

print(f"\n子进程 PID: {proc.pid}")
print("\n=== 实时捕获输出 ===")
print("(等待最多 120 秒，按 Ctrl+C 可提前结束)\n")

# 实时读取
stdout_data = b""
stderr_data = b""
stdout_thread_running = True
stderr_thread_running = True


def read_stdout():
    global stdout_data, stdout_thread_running
    try:
        # 分块读取
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                break
            stdout_data += chunk
            sys.stdout.write(chunk.decode("utf-8", errors="replace"))
            sys.stdout.flush()
    except Exception:
        pass
    stdout_thread_running = False


def read_stderr():
    global stderr_data, stderr_thread_running
    try:
        while True:
            chunk = proc.stderr.read(4096)
            if not chunk:
                break
            stderr_data += chunk
            sys.stderr.write(chunk.decode("utf-8", errors="replace"))
            sys.stderr.flush()
    except Exception:
        pass
    stderr_thread_running = False


t_out = threading.Thread(target=read_stdout, daemon=True)
t_err = threading.Thread(target=read_stderr, daemon=True)
t_out.start()
t_err.start()

start_time = time.time()
try:
    while proc.poll() is None:
        elapsed = int(time.time() - start_time)
        if elapsed % 10 == 0 and elapsed > 0:
            print(f"\n[已运行 {elapsed}s，仍在等待...]")
        if elapsed > 120:
            print("\n[超过 120s，超时，终止进程]")
            proc.kill()
            break
        time.sleep(1)
finally:
    proc.wait()
    time.sleep(0.5)

t_out.join(timeout=2)
t_err.join(timeout=2)

elapsed = time.time() - start_time
print(f"\n=== 进程结束，耗时 {elapsed:.1f}s，退出码: {proc.returncode} ===")

# 读取剩余数据
remaining_out = proc.stdout.read() if proc.stdout else b""
remaining_err = proc.stderr.read() if proc.stderr else b""
if remaining_out:
    print("\n[剩余 stdout]:")
    print(remaining_out.decode("utf-8", errors="replace"))
if remaining_err:
    print("\n[剩余 stderr]:")
    print(remaining_err.decode("utf-8", errors="replace"))

# 清理
with contextlib.suppress(Exception):
    os.unlink(tmp_path)

# 解析输出
stdout_text = (stdout_data + remaining_out).decode("utf-8", errors="replace")
print("\n=== 完整 stdout ===")
print(stdout_text)

# 查找 JSON 行
for line in reversed(stdout_text.splitlines()):
    line = line.strip()
    if line.startswith("["):
        try:
            results = json.loads(line)
            print(f"\n[OK] 找到结果: {len(results)} 个 spider")
            for r in results:
                print(f"  {r.get('spider')}: status={r.get('status')}, items={r.get('items')}")
        except json.JSONDecodeError:
            pass

print("\n完成。")
