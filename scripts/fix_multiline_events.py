"""Fix multi-line event handlers in Vue files for vite v7 compatibility."""

import glob
import re


def fix_file(filepath):
    with open(filepath, encoding="utf-8") as f:
        content = f.read()

    updated = content
    changed = False

    # Match @event="\n  code\n  code\n"  patterns (2 or 3 lines)
    patterns = [
        r'(@\w+)="[\s]*\n[\s]*([^\n;"]+)[\s]*\n[\s]*([^\n;"]+)[\s]*\n[\s]*"',
        r'(@\w+)="[\s]*\n[\s]*([^\n;"]+)[\s]*\n[\s]*([^\n;"]+)[\s]*\n[\s]*([^\n;"]+)[\s]*\n[\s]*"',
    ]

    for regex in patterns:
        while True:
            m = re.search(regex, updated)
            if not m:
                break
            event = m.group(1)
            lines = [g.strip().rstrip(";") for g in m.groups()[1:] if g.strip()]
            replacement = f'{event}="{"; ".join(lines)}"'
            updated = updated[: m.start()] + replacement + updated[m.end() :]
            changed = True

    if changed:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"Fixed: {filepath}")
    return changed


vue_files = glob.glob("src/**/*.vue", recursive=True)
fixed = 0
for f in vue_files:
    if fix_file(f):
        fixed += 1
print(f"Total fixed: {fixed}")
