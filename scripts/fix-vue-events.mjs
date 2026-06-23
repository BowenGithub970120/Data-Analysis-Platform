/**
 * 自动修复 Vue 模板中的多行事件处理程序
 * 
 * 将多行语法：
 *   @click="
 *     fn1()
 *     fn2()
 *   "
 * 
 * 改为单行语法：
 *   @click="fn1(); fn2()"
 * 
 * 使用方法：node scripts/fix-vue-events.mjs
 */

import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function fixVueFile(filePath) {
  let content = fs.readFileSync(filePath, 'utf-8')
  let modified = false
  
  // 匹配多行事件处理程序（@event="\n ... \n"）
  // 这是一个简化的正则，可能不会匹配所有情况
  const multilineEventRegex = /(@\w+)=["']\n([\s\S]*?)\n\s*["']/g
  
  const newContent = content.replace(multilineEventRegex, (match, event, body) => {
    // 提取函数调用
    const calls = body
      .split('\n')
      .map(line => line.trim())
      .filter(line => line && !line.startsWith('//'))
      .map(line => line.replace(/;?\s*$/, ''))
      .join('; ')
    
    if (calls) {
      modified = true
      return `${event}="${calls}"`
    }
    
    return match
  })
  
  if (modified) {
    fs.writeFileSync(filePath, newContent, 'utf-8')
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
      // 跳过 node_modules 和 dist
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
