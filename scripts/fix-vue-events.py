#!/usr/bin/env python3
"""
修复 Vue 模板中的多行事件处理程序

将：
  @click="
    fn1()
    fn2()
  "
改为：
  @click="fn1(); fn2()"
"""

import os
import re
import sys

def fix_multiline_events(content):
    """
    修复多行事件处理程序
    匹配 @event="\n ... \n" 的模式
    """
    lines = content.split('\n')
    result = []
    i = 0
    modified = False
    
    while i < len(lines):
        line = lines[i]
        
        # 检测多行事件处理程序的开始
        # 匹配 @event=" 后面直接换行的模式
        match = re.match(r'^(\s*)(@[\w-]+)="\s*$', line)
        
        if match:
            indent = match.group(1)
            event = match.group(2)
            
            # 收集事件处理程序体
            body_lines = []
            i += 1
            
            # 读取直到找到结束的引号
            while i < len(lines):
                body_line = lines[i]
                
                # 检查是否是结束行（只有引号和空白）
                end_match = re.match(r'^(\s*)"\s*$', body_line)
                if end_match:
                    # 找到了结束引号
                    break
                
                # 收集正文
                body_lines.append(body_line)
                i += 1
            
            # 处理事件体
            if body_lines:
                # 提取所有函数调用/赋值语句
                calls = []
                for bl in body_lines:
                    bl_stripped = bl.strip()
                    if bl_stripped and not bl_stripped.startswith('//'):
                        # 移除末尾的分号（如果有的话）
                        bl_clean = bl_stripped.rstrip(';')
                        if bl_clean:
                            calls.append(bl_clean)
                
                if calls:
                    # 构建单行事件处理程序
                    new_line = f'{indent}{event}="{"(); ".join(calls)}()"'
                    # 如果没有括号，添加分号
                    if '(' not in calls[0]:
                        new_line = f'{indent}{event}="{" ; ".join(calls)}"'
                    result.append(new_line)
                    modified = True
                    i += 1  # 跳过结束引号行
                    continue
        
        # 如果不是多行事件处理程序，保持原样
        result.append(line)
        i += 1
    
    return '\n'.join(result), modified

def fix_file(file_path):
    """修复单个文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        new_content, modified = fix_multiline_events(content)
        
        if modified:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return True
        
        return False
    except Exception as e:
        print(f'❌ 错误 {file_path}: {e}', file=sys.stderr)
        return False

def main():
    """主函数"""
    src_dir = os.path.join(os.path.dirname(__file__), '..', 'src')
    fixed_count = 0
    
    print('🔧 开始修复 Vue 文件中的多行事件处理程序...\n')
    
    for root, dirs, files in os.walk(src_dir):
        # 跳过特定目录
        dirs[:] = [d for d in dirs if d not in ('node_modules', 'dist', '.git')]
        
        for file in files:
            if file.endswith('.vue'):
                file_path = os.path.join(root, file)
                if fix_file(file_path):
                    rel_path = os.path.relpath(file_path, os.path.join(os.path.dirname(__file__), '..'))
                    print(f'✅ {rel_path}')
                    fixed_count += 1
    
    print(f'\n✅ 完成！共修复 {fixed_count} 个文件')

if __name__ == '__main__':
    main()
