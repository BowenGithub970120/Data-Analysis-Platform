"""调试：检查某一天所有图片的文件名"""
from pathlib import Path

OUTPUT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output")

# 检查国际冷链 2026 年 5 月 29 日的所有图片
acc_dir = OUTPUT_ROOT / "国际冷链" / "2026"
if acc_dir.exists():
    # 查找以 2026-05-29 开头的文件
    may29 = list(acc_dir.glob("2026-05-29_*"))
    print(f"2026-05-29 开头的文件: {len(may29)}")
    for f in sorted(may29):
        print(f"  {f.name}")
    
    # 再看 5月附近几天
    for d in range(15, 32):
        date = f"2026-05-{d:02d}"
        files = list(acc_dir.glob(f"{date}_*"))
        if files:
            print(f"\n{date}: {len(files)} 张")
            for f in sorted(files)[:5]:
                print(f"  {f.name}")

# 先检查非价格类文章那 43 张移到哪了
target_dir = OUTPUT_ROOT / "非价格类图片"
if target_dir.exists():
    files = list(target_dir.iterdir())
    print(f"\n\n非价格类图片目录: {len(files)} 张")
    for f in sorted(files)[:20]:
        print(f"  {f.name}")
