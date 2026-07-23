#!/usr/bin/env python3
"""
批量更新 API 导入路径
从 @/api/xxx 更新为 @/api/业务域/xxx
"""

from pathlib import Path

base_path = Path(__file__).resolve().parent.parent / "src"

# 定义替换规则
replacements = {
    "@/api/backtrader": "@/api/quant/backtrader",
    "@/api/comparison": "@/api/quant/comparison",
    "@/api/factor": "@/api/quant/factor",
    "@/api/paper-trade": "@/api/quant/paper-trade",
    "@/api/strategy": "@/api/quant/strategy",
    "@/api/quant-analysis": "@/api/quant/quant-analysis",
    "@/api/quant-monitor": "@/api/quant/quant-monitor",
    "@/api/market-data": "@/api/market/market-data",
    "@/api/market-insight": "@/api/market/market-insight",
    "@/api/mooket-data": "@/api/market/mooket-data",
    "@/api/beefo-data": "@/api/market/beefo-data",
    "@/api/realtime": "@/api/market/realtime",
    "@/api/beef-cattle": "@/api/market/beef-cattle",
    "@/api/data-center": "@/api/market/data-center",
    "@/api/market-sktime": "@/api/sktime/market-sktime",
    "@/api/performance": "@/api/performance/performance",
    "@/api/profit-analysis": "@/api/performance/profit-analysis",
    "@/api/break-even-analysis": "@/api/performance/break-even-analysis",
    "@/api/gateway": "@/api/gateway/gateway",
    "@/api/monitor": "@/api/monitoring/monitor",
    "@/api/alerts": "@/api/monitoring/alerts",
    "@/api/auth": "@/api/system/auth",
    "@/api/common": "@/api/system/common",
    "@/api/security": "@/api/system/security",
    "@/api/system-manage": "@/api/system/system-manage",
    "@/api/crawler-manage": "@/api/system/crawler-manage",
    "@/api/inventory": "@/api/system/inventory",
    "@/api/article-sqlite": "@/api/system/article-sqlite",
    "@/api/ai-chat": "@/api/system/ai-chat",
    "@/api/baseData": "@/api/system/baseData",
}


def update_file(file_path):
    """更新单个文件"""
    updated = False
    new_lines = []

    with open(file_path, encoding="utf-8") as f:
        lines = f.readlines()

    for line in lines:
        new_line = line
        for old_path, new_path in replacements.items():
            if old_path in line:
                new_line = new_line.replace(old_path, new_path)
                updated = True
                break
        new_lines.append(new_line)

    if updated:
        with open(file_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print(f"Updated: {file_path}")

    return updated


def main():
    # 获取所有需要检查的文件（排除 node_modules）
    extensions = ["*.ts", "*.vue"]
    files_to_check = []

    for ext in extensions:
        files_to_check.extend(base_path.rglob(ext))

    files_to_check = [f for f in files_to_check if "node_modules" not in str(f)]

    print(f"Total files to check: {len(files_to_check)}")

    updated_files = 0

    for file_path in files_to_check:
        if update_file(file_path):
            updated_files += 1

    print(f"\nTotal files updated: {updated_files}")
    print("Import path update completed!")


if __name__ == "__main__":
    main()
