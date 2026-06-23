with open(r"C:\Users\Scarcity\Desktop\Data-analysis\vite.config.ts", encoding="utf-8") as f:
    lines = f.readlines()

# 删除 357-401 行（1-indexed），即 356-400（0-indexed）
# 这些行是之前 broken additionalData 的残留
# 先确认这些行确实包含响应式 mixin 定义
problem_start = 356  # 0-indexed，对应 357 行
problem_end = 401  # 0-indexed（不含），对应 401 行

print(f"删除行 {problem_start + 1} 到 {problem_end}")
print("这些行的内容预览：")
for i in range(problem_start, min(problem_start + 5, len(lines))):
    print(f"  {i + 1}: {lines[i].rstrip()}")

# 删除
del lines[problem_start:problem_end]

with open(r"C:\Users\Scarcity\Desktop\Data-analysis\vite.config.ts", "w", encoding="utf-8") as f:
    f.writelines(lines)

print("[OK] 已删除残留行，vite.config.ts 应该恢复正常")
