/**
 * 图标优化脚本
 * 
 * 从项目中提取使用的图标，生成优化后的图标数据文件
 * 使用方法：node scripts/optimize-icons.js
 */

const fs = require('fs')
const path = require('path')

// 1. 扫描项目中使用的图标
function scanUsedIcons(srcDir) {
  const iconSet = new Set()
  
  function walk(dir) {
    const files = fs.readdirSync(dir)
    
    for (const file of files) {
      const fullPath = path.join(dir, file)
      const stat = fs.statSync(fullPath)
      
      if (stat.isDirectory()) {
        // 跳过 node_modules 和 dist
        if (file === 'node_modules' || file === 'dist' || file === '.git') {
          continue
        }
        walk(fullPath)
      } else if (file.endsWith('.vue') || file.endsWith('.ts') || file.endsWith('.tsx') || file.endsWith('.jsx')) {
        const content = fs.readFileSync(fullPath, 'utf-8')
        
        // 匹配 ri:icon-name 格式
        const matches = content.matchAll(/ri:[a-z0-9-]+/g)
        for (const match of matches) {
          iconSet.add(match[0])
        }
      }
    }
  }
  
  walk(srcDir)
  return Array.from(iconSet)
}

// 2. 从图标集 JSON 中提取使用的图标
function extractIcons(usedIcons, iconsJsonPath) {
  const iconsData = JSON.parse(fs.readFileSync(iconsJsonPath, 'utf-8'))
  const optimizedData = {
    prefix: iconsData.prefix,
    icons: {}
  }
  
  // 提取使用的图标
  for (const icon of usedIcons) {
    const iconName = icon.replace('ri:', '')
    if (iconsData.icons[iconName]) {
      optimizedData.icons[iconName] = iconsData.icons[iconName]
    }
  }
  
  // 复制 aliases（如果有）
  if (iconsData.aliases) {
    optimizedData.aliases = {}
    for (const icon of usedIcons) {
      const iconName = icon.replace('ri:', '')
      if (iconsData.aliases[iconName]) {
        optimizedData.aliases[iconName] = iconsData.aliases[iconName]
      }
    }
  }
  
  return optimizedData
}

// 主函数
function main() {
  console.log('🔍 扫描项目中使用的图标...')
  const usedIcons = scanUsedIcons(path.join(__dirname, '..', 'src'))
  console.log(`✅ 找到 ${usedIcons.length} 个使用的图标`)
  
  console.log('📦 提取图标数据...')
  const iconsJsonPath = path.join(__dirname, '..', 'node_modules', '@iconify-json', 'ri', 'icons.json')
  const optimizedData = extractIcons(usedIcons, iconsJsonPath)
  
  // 保存优化后的图标数据
  const outputPath = path.join(__dirname, '..', 'src', 'utils', 'ui', 'optimized-icons.json')
  fs.writeFileSync(outputPath, JSON.stringify(optimizedData, null, 2))
  
  const originalSize = fs.statSync(iconsJsonPath).size
  const optimizedSize = fs.statSync(outputPath).size
  
  console.log(`✅ 优化完成！`)
  console.log(`   原始大小: ${(originalSize / 1024).toFixed(2)} KB`)
  console.log(`   优化后大小: ${(optimizedSize / 1024).toFixed(2)} KB`)
  console.log(`   减少: ${((1 - optimizedSize / originalSize) * 100).toFixed(2)}%`)
  console.log(`   输出: ${outputPath}`)
}

main()
