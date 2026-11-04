import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig({
  plugins: [vue()],
  test: {
    globals: true,
    // 全仓并行负载下个别测试（含 vi.waitFor({timeout:2000}) 与真实微任务等待）
    // 可能超过 vitest 默认 5000ms 文件级超时导致偶发 flake；放宽至 10000ms，
    // 比默认宽松、仍合理，可消除既有超时 flake（如 cattle-global WASDE 测试）。
    testTimeout: 10000,
    // Windows + 默认 forks 池下，多个 worker 会并发写 vite-node 的同一 tmp 缓存
    // 文件，触发 EPERM unhandled error（本环境沙箱 / 部分 CI 尤为明显），使全量
    // 测试出现「全部通过但 exit 1」。线程池共享进程内写入队列，行为等价且稳定。
    // 实测：全量 154 文件 / 3265 用例，threads 池 46s 全绿且无 EPERM。
    pool: 'threads',
    environment: 'happy-dom',
    include: ['src/**/*.test.ts', 'src/**/*.spec.ts', 'tests/**/*.spec.ts'],
    setupFiles: ['./vitest.setup.ts'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json', 'html'],
      include: [
        'src/views/**/*.{ts,vue}',
        'src/utils/**/*.{ts,vue}',
        'src/api/**/*.ts',
        'src/stores/**/*.ts',
        'src/components/**/*.vue',
        'src/hooks/**/*.ts',
        'src/composables/**/*.ts'
      ],
      exclude: ['**/__tests__/**', '**/*.d.ts', '**/types.ts', '**/index.ts'],
      thresholds: {
        lines: 15,
        functions: 15,
        perFile: false
      }
    }
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      '@views': path.resolve(__dirname, './src/views'),
      '@imgs': path.resolve(__dirname, './src/assets/images'),
      '@icons': path.resolve(__dirname, './src/assets/icons'),
      '@utils': path.resolve(__dirname, './src/utils'),
      '@stores': path.resolve(__dirname, './src/store'),
      '@styles': path.resolve(__dirname, './src/assets/styles')
    }
  },
  define: {
    __APP_VERSION__: JSON.stringify('1.0.0')
  }
})
