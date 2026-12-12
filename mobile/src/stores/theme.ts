/**
 * 全局视觉主题状态管理（深空星图 Dark / 日光手账 Light）
 */

import { defineStore } from 'pinia'

export type ThemeMode = 'dark' | 'light'
const THEME_STORAGE_KEY = 'chufaya_theme_mode'

function applyThemeToDom(mode: ThemeMode): void {
  // #ifdef H5
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', mode)
    document.documentElement.style.colorScheme = mode
  }
  // #endif
}

export const useThemeStore = defineStore('theme', {
  state: () => ({
    mode: 'dark' as ThemeMode,
  }),
  getters: {
    isLight: (state) => state.mode === 'light',
    label: (state) => (state.mode === 'dark' ? '深空星图' : '日光手账'),
  },
  actions: {
    hydrate(): void {
      try {
        const saved = uni.getStorageSync(THEME_STORAGE_KEY)
        if (saved === 'light' || saved === 'dark') {
          this.mode = saved
        }
      } catch {
        this.mode = 'dark'
      }
      applyThemeToDom(this.mode)
    },
    setTheme(mode: ThemeMode): void {
      this.mode = mode
      try {
        uni.setStorageSync(THEME_STORAGE_KEY, mode)
      } catch {
        // 忽略存储异常
      }
      applyThemeToDom(mode)
    },
    toggleTheme(): void {
      this.setTheme(this.mode === 'dark' ? 'light' : 'dark')
    },
  },
})
