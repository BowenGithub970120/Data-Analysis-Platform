import os
import re
from pathlib import Path

# 要替换的 Emoji 映射表
EMOJI_MAP = {
    "[OK]": "[OK]",
    "[FAIL]": "[FAIL]",
    "[WARN]": "[WARN]",
    "[START]": "[START]",
    "[PKG]": "[PKG]",
    "[BLOCKER]": "[BLOCKER]",
    "[SUGGESTION]": "[SUGGESTION]",
    "[NIT]": "[NIT]",
    "[INFO]": "[INFO]",
    "[CRITICAL]": "[CRITICAL]",
    "[MEAT]": "[MEAT]",
    "[MEAT]": "[MEAT]",
    "[SHEEP]": "[SHEEP]",
    "[COW]": "[COW]",
    "[MONEY]": "[MONEY]",
    "[SKIP]": "[SKIP]"
}

# 编译正则表达式
emoji_pattern = re.compile("|".join(map(re.escape, EMOJI_MAP.keys())))

def replace_emojis_in_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 检查是否包含需要替换的 Emoji
        if not emoji_pattern.search(content):
            return False
            
        # 替换 Emoji
        new_content = emoji_pattern.sub(lambda m: EMOJI_MAP[m.group(0)], content)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
            
        return True
    except Exception as e:
        print(f"处理文件 {file_path} 时出错: {e}")
        return False

def main():
    project_root = Path(__file__).parent.parent
    
    # 需要扫描的目录和文件类型
    target_dirs = ['scripts', 'backend', 'deploy']
    target_exts = ['.py']
    
    modified_count = 0
    
    for target_dir in target_dirs:
        dir_path = project_root / target_dir
        if not dir_path.exists():
            continue
            
        for root, _, files in os.walk(dir_path):
            for file in files:
                if any(file.endswith(ext) for ext in target_exts):
                    file_path = Path(root) / file
                    if replace_emojis_in_file(file_path):
                        print(f"已修改: {file_path.relative_to(project_root)}")
                        modified_count += 1
                        
    print(f"\n完成！共修改了 {modified_count} 个文件。")

if __name__ == "__main__":
    main()
