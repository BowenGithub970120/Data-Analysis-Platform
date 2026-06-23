<template>
  <canvas ref="canvasRef" class="auth-network-canvas" :style="{ opacity: isDark ? 0.65 : 0.5 }" />
</template>

<script setup lang="ts">
  /*
  PandaAI 风格 Canvas 背景 — 100 节点 + 连线 + 鼠标跟随光晕
  1:1 复刻 pandaai.online 交互：
  - 100 节点散布 + 缓慢漂移
  - 近距离连线 (距离 < 200px)
  - 鼠标排斥 (半径 200px)
  - 鼠标跟随光晕 (跟随光标 80px 柔光)
  - 节点亮度随鼠标距离渐变
*/
  import { ref, onMounted, onUnmounted } from 'vue'

  const isDark = ref(document.documentElement.classList.contains('dark'))
  const canvasRef = ref<HTMLCanvasElement | null>(null)

  interface Node {
    x: number
    y: number
    vx: number
    vy: number
    r: number
    baseX: number
    baseY: number
    twinklePhase: number
    twinkleSpeed: number
  }

  const NODE_COUNT = 100
  const CONNECT_DIST = 200
  const MOUSE_RADIUS = 200
  const DRIFT_SPEED = 0.3

  let nodes: Node[] = []
  let mouseX = -9999
  let mouseY = -9999
  let rafId = 0
  let ctx: CanvasRenderingContext2D
  let w = 0
  let h = 0
  let observer: MutationObserver | null = null
  let frame = 0

  function createNodes(cw: number, ch: number): Node[] {
    return Array.from({ length: NODE_COUNT }, () => {
      const x = Math.random() * cw
      const y = Math.random() * ch
      return {
        x,
        y,
        vx: 0,
        vy: 0,
        // 10% 的节点是"亮星"，半径更大
        r: Math.random() < 0.1 ? 2 + Math.random() * 2 : 0.8 + Math.random() * 1.4,
        baseX: x,
        baseY: y,
        twinklePhase: Math.random() * Math.PI * 2,
        twinkleSpeed: 0.02 + Math.random() * 0.04
      }
    })
  }

  function initCanvas() {
    const canvas = canvasRef.value
    if (!canvas) return
    ctx = canvas.getContext('2d')!
    resize()
    nodes = createNodes(w, h)
    rafId = requestAnimationFrame(draw)
  }

  function resize() {
    const canvas = canvasRef.value
    if (!canvas) return
    const dpr = Math.min(devicePixelRatio, 2)
    w = window.innerWidth
    h = window.innerHeight
    canvas.width = w * dpr
    canvas.height = h * dpr
    canvas.style.width = w + 'px'
    canvas.style.height = h + 'px'
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  }

  function draw() {
    const canvas = canvasRef.value
    if (!canvas || !ctx) return
    frame++

    ctx.clearRect(0, 0, w, h)

    // === 1. 鼠标跟随柔光 ===
    if (mouseX > -9990 && mouseY > -9990) {
      const glow = ctx.createRadialGradient(mouseX, mouseY, 0, mouseX, mouseY, 120)
      glow.addColorStop(0, 'rgba(130, 160, 240, 0.06)')
      glow.addColorStop(0.5, 'rgba(100, 140, 220, 0.03)')
      glow.addColorStop(1, 'rgba(0, 0, 0, 0)')
      ctx.fillStyle = glow
      ctx.fillRect(0, 0, w, h)
    }

    // === 2. 更新节点位置 ===
    for (const n of nodes) {
      // 随机漂移
      n.vx += (Math.random() - 0.5) * 0.05
      n.vy += (Math.random() - 0.5) * 0.05
      n.vx *= 0.985
      n.vy *= 0.985

      // 鼠标排斥
      const dx = mouseX - n.x
      const dy = mouseY - n.y
      const dist = Math.hypot(dx, dy)
      if (dist < MOUSE_RADIUS && dist > 1) {
        const force = ((MOUSE_RADIUS - dist) / MOUSE_RADIUS) * 1.0
        n.vx -= (dx / dist) * force
        n.vy -= (dy / dist) * force
      }

      n.x += n.vx
      n.y += n.vy

      // 边界回弹
      if (n.x < 0) {
        n.x = 0
        n.vx *= -0.5
      }
      if (n.x > w) {
        n.x = w
        n.vx *= -0.5
      }
      if (n.y < 0) {
        n.y = 0
        n.vy *= -0.5
      }
      if (n.y > h) {
        n.y = h
        n.vy *= -0.5
      }
    }

    // === 3. 绘制连线 ===
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i],
          b = nodes[j]
        const dx = a.x - b.x,
          dy = a.y - b.y
        const dist = Math.hypot(dx, dy)
        if (dist < CONNECT_DIST) {
          const alpha = (1 - dist / CONNECT_DIST) * 0.18
          ctx.beginPath()
          ctx.moveTo(a.x, a.y)
          ctx.lineTo(b.x, b.y)
          ctx.strokeStyle = `rgba(120, 160, 230, ${alpha})`
          ctx.lineWidth = 0.5
          ctx.stroke()
        }
      }
    }

    // === 4. 绘制节点 ===
    for (const n of nodes) {
      n.twinklePhase += n.twinkleSpeed
      const twinkle = 0.7 + 0.3 * Math.sin(n.twinklePhase)

      const ddx = mouseX - n.x,
        ddy = mouseY - n.y
      const mouseDist = Math.hypot(ddx, ddy)
      const brightness = mouseDist < MOUSE_RADIUS ? 0.5 + (1 - mouseDist / MOUSE_RADIUS) * 0.5 : 0.5

      const isBright = n.r >= 2
      const coreAlpha = isBright ? 0.9 * brightness * twinkle : 0.55 * brightness

      // 多层光晕 (模拟星星发光)
      // 外层大光晕
      ctx.beginPath()
      ctx.arc(n.x, n.y, n.r * 4, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(100, 140, 220, ${0.04 * brightness})`
      ctx.fill()

      // 中层光晕
      ctx.beginPath()
      ctx.arc(n.x, n.y, n.r * 2, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(130, 170, 235, ${0.1 * brightness})`
      ctx.fill()

      // 核心
      ctx.beginPath()
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(180, 210, 255, ${coreAlpha})`
      ctx.fill()

      // 亮星额外高光
      if (isBright) {
        ctx.beginPath()
        ctx.arc(n.x, n.y, n.r * 0.5, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(220, 235, 255, ${0.8 * brightness * twinkle})`
        ctx.fill()
      }
    }

    rafId = requestAnimationFrame(draw)
  }

  function onMouseMove(e: MouseEvent) {
    mouseX = e.clientX
    mouseY = e.clientY
  }

  function onMouseLeave() {
    mouseX = -9999
    mouseY = -9999
  }

  function onThemeChange() {
    isDark.value = document.documentElement.classList.contains('dark')
  }

  onMounted(() => {
    initCanvas()
    window.addEventListener('mousemove', onMouseMove)
    document.addEventListener('mouseleave', onMouseLeave)
    window.addEventListener('resize', resize)
    observer = new MutationObserver(onThemeChange)
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  })

  onUnmounted(() => {
    cancelAnimationFrame(rafId)
    window.removeEventListener('mousemove', onMouseMove)
    document.removeEventListener('mouseleave', onMouseLeave)
    window.removeEventListener('resize', resize)
    observer?.disconnect()
  })
</script>

<style scoped>
  .auth-network-canvas {
    position: fixed;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    transition: opacity 0.6s ease;
  }
</style>
