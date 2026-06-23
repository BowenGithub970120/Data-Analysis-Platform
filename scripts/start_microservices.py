"""
微服务启动脚本
==============

同时启动所有微服务：
- API Gateway (8002)
- Quant Service (8003)
- Market Service (8004)
- System Service (8005)

用法：
    python scripts/start_microservices.py
"""

import os
import subprocess
import sys

# 服务配置
SERVICES = [
    {
        "name": "API Gateway",
        "port": 8002,
        "command": [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.microservices.api_gateway.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8002",
            "--reload",
        ],
    },
    {
        "name": "Quant Service",
        "port": 8003,
        "command": [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.microservices.quant_service.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8003",
            "--reload",
        ],
    },
    {
        "name": "Market Service",
        "port": 8004,
        "command": [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.microservices.market_service.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8004",
            "--reload",
        ],
    },
    {
        "name": "System Service",
        "port": 8005,
        "command": [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.microservices.system_service.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8005",
            "--reload",
        ],
    },
]


def main():
    """启动所有微服务"""
    print("=" * 60)
    print("ART 微服务启动脚本")
    print("=" * 60)
    print()

    processes = []

    try:
        for service in SERVICES:
            print(f"[启动] {service['name']} (端口 {service['port']})...")
            # 在新窗口中启动（Windows）
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_SHOW

                proc = subprocess.Popen(
                    service["command"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    startupinfo=startupinfo,
                    cwd=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                )
            else:
                proc = subprocess.Popen(
                    service["command"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
            processes.append((service["name"], proc))
            print(f"  ✓ {service['name']} 已启动 (PID: {proc.pid})")
            print()

        print("=" * 60)
        print("所有服务已启动！")
        print("=" * 60)
        print()
        print("服务地址：")
        for service in SERVICES:
            print(f"  - {service['name']}: http://localhost:{service['port']}")
        print()
        print("按 Ctrl+C 停止所有服务...")
        print()

        # 等待所有进程
        for name, proc in processes:
            proc.wait()

    except KeyboardInterrupt:
        print("\n\n正在停止所有服务...")
        for name, proc in processes:
            if proc.poll() is None:  # 如果进程还在运行
                proc.terminate()
                print(f"  - {name} 已停止")
        print("\n所有服务已停止。")


if __name__ == "__main__":
    main()
