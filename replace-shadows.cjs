const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const baseDir = 'C:/Users/Scarcity/Desktop/Data-analysis';

// Get all files with box-shadow
const result = execSync(
  `grep -rl "box-shadow:" src/ --include="*.vue" --include="*.scss" --include="*.css" 2>/dev/null`,
  { cwd: baseDir, encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 }
);

const files = result.trim().split('\n').filter(f => f);

// Replacement pairs [pattern, replacement]
const replacements = [
  // === inset with white highlight ===
  ['inset 0 1px 0 rgb(255 255 255 / 80%)', 'inset 0 1px 0 rgba(255,255,255,0.08)'],
  ['inset 0 1px 0 rgb(255 255 255 / 70%)', 'inset 0 1px 0 rgba(255,255,255,0.07)'],
  ['inset 0 1px 0 rgb(255 255 255 / 68%)', 'inset 0 1px 0 rgba(255,255,255,0.07)'],
  ['inset 0 1px 0 rgb(255 255 255 / 65%)', 'inset 0 1px 0 rgba(255,255,255,0.07)'],
  ['inset 0 1px 0 rgb(255 255 255 / 62%)', 'inset 0 1px 0 rgba(255,255,255,0.06)'],
  ['inset 0 1px 0 rgb(255 255 255 / 58%)', 'inset 0 1px 0 rgba(255,255,255,0.06)'],
  ['inset 0 1px 0 rgb(255 255 255 / 6%)', 'inset 0 1px 0 rgba(255,255,255,0.06)'],
  ['inset 0 1px 0 rgb(255 255 255 / 4%)', 'inset 0 1px 0 rgba(255,255,255,0.04)'],
  ['inset 0 1px 0 rgb(255 255 255 / 3%)', 'inset 0 1px 0 rgba(255,255,255,0.03)'],

  // === glow effects ===
  ['0 0 8px 2px rgb(64 158 255 / 60%)', '0 0 8px 2px var(--art-primary)'],
  ['0 0 6px 1px rgb(103 194 58 / 60%)', '0 0 6px 1px var(--art-success)'],
  ['0 0 6px 1px rgb(245 108 108 / 60%)', '0 0 6px 1px var(--art-error)'],
  ['0 0 6px rgba(103, 194, 58, 0.5)', '0 0 6px var(--art-success)'],
  ['0 0 6px oklch(78% 0.17 166.1deg / 40%)', '0 0 6px var(--art-success)'],
  ['0 0 4px rgb(34 197 94 / 50%)', '0 0 4px var(--art-success)'],

  // === ring effects ===
  ['0 0 0 3px rgb(245 158 11 / 18%)', '0 0 0 3px var(--art-warning)'],
  ['0 0 0 4px rgb(59 130 246 / 12%)', '0 0 0 4px var(--art-primary)'],
  ['0 0 0 4px rgb(59 130 246 / 15%)', '0 0 0 4px var(--art-primary)'],
  ['0 0 0 3px rgb(64 158 255 / 10%)', '0 0 0 3px var(--art-primary)'],
  ['0 0 0 3px rgb(80 130 230 / 12%) !important', '0 0 0 3px var(--art-primary) !important'],
  ['0 0 0 1px rgb(245 158 11 / 45%)', '0 0 0 1px var(--art-warning)'],

  // === hover glow primary ===
  ['0 2px 8px rgb(59 130 246 / 25%)', '0 2px 8px var(--art-primary)'],
  ['0 4px 12px rgb(59 130 246 / 35%)', '0 4px 12px var(--art-primary)'],
  ['0 2px 8px rgb(59 130 246 / 20%)', '0 2px 8px var(--art-primary)'],
  ['0 4px 12px rgb(37 99 235 / 25%)', '0 4px 12px var(--art-primary)'],
  ['0 12px 28px rgb(37 99 235 / 12%)', '0 12px 28px var(--art-primary)'],
  ['0 12px 28px rgb(37 99 235 / 16%)', '0 12px 28px var(--art-primary)'],
  ['0 12px 28px rgb(59 130 246 / 15%)', '0 12px 28px var(--art-primary)'],
  ['0 12px 28px rgb(59 130 246 / 20%)', '0 12px 28px var(--art-primary)'],
  ['0 12px 28px rgb(245 158 11 / 14%)', '0 12px 28px var(--art-warning)'],
  ['0 2px 8px rgb(37 99 235 / 20%)', '0 2px 8px var(--art-primary)'],
  ['0 10px 18px rgb(37 99 235 / 18%)', '0 10px 18px var(--art-primary)'],
  ['0 2px 6px rgb(37 99 235 / 12%)', '0 2px 6px var(--art-primary)'],
  ['0 4px 12px rgb(64 158 255 / 15%)', '0 4px 12px var(--art-primary)'],
  ['0 4px 12px rgb(64 158 255 / 30%)', '0 4px 12px var(--art-primary)'],
  ['0 6px 16px rgb(64 158 255 / 40%)', '0 6px 16px var(--art-primary)'],
  ['0 2px 8px rgb(64 158 255 / 10%)', '0 2px 8px var(--art-primary)'],
  ['0 2px 8px rgb(64 158 255 / 8%)', '0 2px 8px var(--art-primary)'],
  ['0 2px 8px rgb(64 158 255 / 30%)', '0 2px 8px var(--art-primary)'],
  ['0 4px 12px rgb(64 158 255 / 50%)', '0 4px 12px var(--art-primary)'],
  ['0 1px 3px rgb(64 158 255 / 30%)', '0 1px 3px var(--art-primary)'],

  // === error glow ===
  ['0 1px 3px rgb(239 68 68 / 30%)', '0 1px 3px var(--art-error)'],

  // === profit-analysis ===
  ['0 4px 12px rgb(102 126 234 / 30%)', '0 4px 12px var(--art-primary)'],
  ['0 4px 12px rgb(255 255 255 / 40%)', '0 4px 12px rgba(255,255,255,0.40)'],
  ['0 4px 16px rgb(103 194 58 / 15%)', '0 4px 16px var(--art-success)'],

  // === color-mix patterns ===
  ['0 14px 28px color-mix(in srgb, #000 20%, transparent)', 'var(--shadow-lg)'],
  ['0 16px 34px color-mix(in srgb, #000 20%, transparent)', 'var(--shadow-xl)'],
  ['0 14px 28px color-mix(in srgb, var(--art-gray-900) 5%, transparent)', 'var(--shadow-lg)'],
  ['0 16px 34px color-mix(in srgb, var(--art-gray-900) 5%, transparent)', 'var(--shadow-xl)'],

  // === shadow-xl ===
  ['0 24px 80px rgb(0 0 0 / 50%)', 'var(--shadow-xl)'],
  ['0 20px 60px rgb(0 0 0 / 30%)', 'var(--shadow-xl)'],
  ['0 12px 40px rgb(0 0 0 / 15%)', 'var(--shadow-xl)'],
  ['0 12px 40px rgb(0 0 0 / 40%)', 'var(--shadow-xl)'],

  // === shadow-lg ===
  ['0 18px 50px rgb(15 23 42 / 8%)', 'var(--shadow-lg)'],
  ['0 14px 30px rgb(15 23 42 / 10%)', 'var(--shadow-lg)'],
  ['0 12px 28px rgb(15 23 42 / 14%)', 'var(--shadow-lg)'],
  ['0 12px 24px rgb(15 23 42 / 8%)', 'var(--shadow-lg)'],
  ['0 10px 24px rgb(15 23 42 / 8%)', 'var(--shadow-lg)'],
  ['0 10px 24px rgb(15 23 42 / 6%)', 'var(--shadow-lg)'],
  ['0 8px 32px rgb(0 0 0 / 10%)', 'var(--shadow-lg)'],
  ['0 8px 32px rgb(0 0 0 / 15%)', 'var(--shadow-lg)'],
  ['0 8px 24px rgb(0 0 0 / 12%)', 'var(--shadow-lg)'],
  ['0 8px 24px rgb(0 0 0 / 30%)', 'var(--shadow-lg)'],
  ['0 8px 24px rgb(64 87 167 / 12%)', 'var(--shadow-lg)'],
  ['0 8px 18px rgb(15 23 42 / 6%)', 'var(--shadow-lg)'],
  ['0 4px 16px rgb(0 0 0 / 20%)', 'var(--shadow-lg)'],
  ['0 2px 16px rgb(0 0 0 / 35%)', 'var(--shadow-lg)'],

  // === shadow-md ===
  ['0 10px 24px rgb(0 0 0 / 8%)', 'var(--shadow-md)'],
  ['0 4px 16px rgb(0 0 0 / 10%)', 'var(--shadow-md)'],
  ['0 4px 16px rgb(0 0 0 / 12%)', 'var(--shadow-md)'],
  ['0 4px 16px rgb(15 23 42 / 5%)', 'var(--shadow-md)'],
  ['0 4px 16px rgb(0 0 0 / 6%)', 'var(--shadow-md)'],
  ['0 4px 12px rgb(0 0 0 / 15%)', 'var(--shadow-md)'],
  ['0 4px 12px rgb(0 0 0 / 10%)', 'var(--shadow-md)'],
  ['0 4px 12px rgb(0 0 0 / 8%)', 'var(--shadow-md)'],
  ['0 4px 12px rgb(0 0 0 / 6%)', 'var(--shadow-md)'],
  ['0 4px 12px rgba(0, 0, 0, 0.15)', 'var(--shadow-md)'],
  ['0 2px 8px rgb(0 0 0 / 15%)', 'var(--shadow-md)'],
  ['0 2px 8px rgb(0 0 0 / 20%)', 'var(--shadow-md)'],
  ['0 2px 8px rgb(0 0 0 / 10%)', 'var(--shadow-md)'],
  ['0 6px 16px rgba(0, 0, 0, 0.06)', 'var(--shadow-md)'],
  ['0 4px 8px rgb(0 0 0 / 20%)', 'var(--shadow-md)'],
  ['0 4px 8px rgb(0 0 0 / 8%)', 'var(--shadow-md)'],
  ['0 10px 24px rgb(15 23 42 / 6%)', 'var(--shadow-md)'],

  // === shadow-sm ===
  ['0 2px 12px rgb(0 0 0 / 6%)', 'var(--shadow-sm)'],
  ['0 2px 12px rgb(0 0 0 / 8%)', 'var(--shadow-sm)'],
  ['0 2px 8px rgb(0 0 0 / 6%)', 'var(--shadow-sm)'],
  ['0 2px 8px rgb(0 0 0 / 8%)', 'var(--shadow-sm)'],
  ['0 2px 4px rgb(0 0 0 / 15%)', 'var(--shadow-sm)'],
  ['0 4px 16px rgb(0 0 0 / 6%)', 'var(--shadow-sm)'],
  ['0 4px 6px -1px rgb(0 0 0 / 0.1)', 'var(--shadow-sm)'],
  ['0 2px 12px var(--art-gray-300)', 'var(--shadow-sm)'],

  // === shadow-xs ===
  ['0 2px 8px rgb(0 0 0 / 4%)', 'var(--shadow-xs)'],
  ['0 1px 4px rgb(0 0 0 / 4%)', 'var(--shadow-xs)'],
  ['0 1px 4px rgba(0, 0, 0, 0.04)', 'var(--shadow-xs)'],
  ['0px 0px 4px 0px rgba(0, 0, 0, 0.04) !important', 'var(--shadow-xs) !important'],

  // === scroll shadows ===
  ['2px 0 8px 0 rgba(0, 0, 0, 0.08)', 'var(--shadow-sm)'],
  ['-2px 0 8px 0 rgba(0, 0, 0, 0.08)', 'var(--shadow-sm)'],
  ['2px 0 8px 0 rgba(0, 0, 0, 0.2)', 'var(--shadow-md)'],
  ['-2px 0 8px 0 rgba(0, 0, 0, 0.2)', 'var(--shadow-md)'],

  // === side shadow ===
  ['4px 0 24px rgb(0 0 0 / 15%)', 'var(--shadow-lg)'],

  // === art settings panel ===
  ['0 0 30px rgb(0 0 0 / 10%) !important', 'var(--shadow-lg) !important'],
  ['0 0 8px 0 rgb(0 0 0 / 10%)', 'var(--shadow-md)'],

  // === tailwind oklch glows ===
  ['0 0 20px -5px oklch(0.7 0.23 260 / 0.3)', '0 0 20px -5px var(--art-primary)'],
  ['0 0 20px -5px oklch(0.78 0.17 166.1 / 0.3)', '0 0 20px -5px var(--art-success)'],

  // === monitor rules ===
  ['0 0 6px rgba(var(--el-color-primary-rgb, 103, 194, 58), 0.53)', '0 0 6px var(--art-success)'],

  // === quant-common inset ring ===
  ['inset 0 0 0 1px rgb(59 130 246 / 24%)', 'inset 0 0 0 1px var(--art-primary)'],

  // === crawl console special ===
  ['inset 0 0 16px rgb(0 0 0 / 15%)', 'inset 0 0 16px rgba(0,0,0,0.15)'],

  // === var(--shadow-*, fallback) cleanup ===
  ['var(--shadow-sm, 0 1px 2px rgb(0 0 0 / 6%))', 'var(--shadow-sm)'],
  ['var(--shadow-sm, 0 1px 3px 0 rgb(0 0 0 / 4%))', 'var(--shadow-sm)'],
];

let totalChanges = 0;
let modifiedFiles = 0;

for (const file of files) {
  const filePath = path.join(baseDir, file);
  if (!fs.existsSync(filePath)) continue;

  let content = fs.readFileSync(filePath, 'utf8');
  let fileChanged = false;

  for (const [pattern, replacement] of replacements) {
    if (content.includes(pattern)) {
      content = content.split(pattern).join(replacement);
      fileChanged = true;
      totalChanges++;
    }
  }

  if (fileChanged) {
    fs.writeFileSync(filePath, content, 'utf8');
    modifiedFiles++;
    console.log(`MODIFIED: ${file}`);
  }
}

console.log(`\n=== SUMMARY ===`);
console.log(`Files modified: ${modifiedFiles}`);
console.log(`Total replacements: ${totalChanges}`);
