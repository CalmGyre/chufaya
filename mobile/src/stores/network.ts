import { ref } from 'vue'
import { defineStore } from 'pinia'

export const useNetworkStore = defineStore('network', () => {
  const isConnected = ref(true)
  const networkType = ref<string>('unknown')
  let initialized = false

  function initNetworkMonitor(): void {
    if (initialized) return
    initialized = true

    try {
      uni.getNetworkType({
        success: (res) => {
          networkType.value = res.networkType || 'unknown'
          isConnected.value = res.networkType !== 'none'
        },
      })
    } catch {
      // ignore in non-standard environments
    }

    try {
      uni.onNetworkStatusChange((res) => {
        const wasConnected = isConnected.value
        isConnected.value = Boolean(res.isConnected)
        networkType.value = res.networkType || 'unknown'

        if (!res.isConnected && wasConnected) {
          uni.showToast({
            title: '当前网络已断开，部分功能暂不可用',
            icon: 'none',
            duration: 2600,
          })
        } else if (res.isConnected && !wasConnected) {
          uni.showToast({
            title: '网络已恢复连接',
            icon: 'none',
            duration: 1800,
          })
        }
      })
    } catch {
      // ignore if runtime does not support onNetworkStatusChange
    }
  }

  return {
    isConnected,
    networkType,
    initNetworkMonitor,
  }
})
