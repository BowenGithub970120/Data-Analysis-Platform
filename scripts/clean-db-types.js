const fs = require('fs')

const filePath = 'types/database.generated.ts'
// 以 UTF-16LE 读取（Windows PowerShell 输出默认编码）
let content = fs.readFileSync(filePath, 'utf16le')

// 找正常内容结尾：'} as const' 之后紧跟 \r\n 就是污染起点
const marker = '} as const'
const markerPos = content.indexOf(marker)
if (markerPos === -1) {
  console.error('找不到 } as const，文件格式可能已变')
  process.exit(1)
}

// 污染起点 = marker 结尾 + \r\n
const cleanEnd = markerPos + marker.length + 2 // +2 for \r\n
const clean = content.substring(0, cleanEnd)

console.log('原文件长度(chars):', content.length)
console.log('截断位置:', cleanEnd)
console.log('清洗后长度(chars):', clean.length)
console.log('末尾80字符:', JSON.stringify(clean.slice(-80)))

// 写回 UTF-16LE
fs.writeFileSync(filePath, clean, 'utf16le')
console.log('写入完成:', filePath)
