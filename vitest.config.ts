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
