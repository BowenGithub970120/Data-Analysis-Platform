/**
 * 自动修复 Vue 模板中的多行事件处理程序（改进版）
 * 
 * 使用方法：node scripts/fix-vue-events-v2.mjs
 */

import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function fixVueFile(filePath) {
  let content = fs.readFileSync(filePath, 'utf-8')
  let modified = false
  
  // 匹配 @event="
  //        line1
  //        line2
  //      "  的格式
  const lines = content.split('\n')
  const newLines = []
  let inMultilineEvent = false
  let eventName = ''
  let eventBody = []
  
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    
    // 检测多行事件处理程序开始
    const startMatch = line.match(/^(\s*)(@\w+)="\s*$/)
    if (startMatch && !inMultilineEvent) {
      inMultilineEvent = true
      eventName = startMatch[2]
      eventBody = []
      newLines.push(line)
      continue
    }
    
    // 检测多行事件处理程序结束
    if (inMultilineEvent) {
      const endMatch = line.match(/^(\s*)"\s*$/)
      if (endMatch) {
        // 处理事件体
        const calls = eventBody
          .map(l => l.trim())
          .filter(l => l && !l.startsWith('//'))
          .map(l => l.replace(/;?\s*$/, ''))
          .join('; ')
        
        if (calls) {
          modified = true
          // 替换为单行
          newLines[newLines.length - 1] = `${startMatch?.[1] || ''}${eventName}="${calls}"`
        }
        
        inMultilineEvent = false
        eventName = ''
        eventBody = []
        continue
      } else {
        eventBody.push(line)
        continue
      }
    }
    
    newLines.push(line)
  }
  
  if (modified) {
    fs.writeFileSync(filePath, newLines.join('\n'), 'utf-8')
    return true
  }
  
  return false
}

function walkDir(dir) {
  const files = fs.readdirSync(dir)
  let fixedCount = 0
  
  for (const file of files) {
    const fullPath = path.join(dir, file)
    const stat = fs.statSync(fullPath)
    
    if (stat.isDirectory()) {
      if (file === 'node_modules' || file === 'dist' || file === '.git') {
        continue
      }
      fixedCount += walkDir(fullPath)
    } else if (file.endsWith('.vue')) {
      try {
        const fixed = fixVueFile(fullPath)
        if (fixed) {
          console.log(`✅ 修复: ${path.relative(process.cwd(), fullPath)}`)
          fixedCount++
        }
      } catch (err) {
        console.error(`❌ 错误: ${fullPath}`, err.message)
      }
    }
  }
  
  return fixedCount
}

console.log('🔧 开始修复 Vue 模板中的多行事件处理程序...\n')
const srcDir = path.join(__dirname, '..', 'src')
const totalFixed = walkDir(srcDir)
console.log(`\n✅ 完成！共修复 ${totalFixed} 个文件`)
