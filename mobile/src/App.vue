<script setup lang="ts">
import { onLaunch, onShow, onHide } from '@dcloudio/uni-app'
import { useAuthStore } from '@/stores/auth'
import { useNetworkStore } from '@/stores/network'
import { useThemeStore } from '@/stores/theme'
import { useUploadQueueStore } from '@/stores/uploadQueue'

onLaunch(() => {
  const authStore = useAuthStore()
  const uploadQueueStore = useUploadQueueStore()
  const networkStore = useNetworkStore()
  const themeStore = useThemeStore()
  themeStore.hydrate()
  authStore.hydrate()
  uploadQueueStore.hydrate()
  networkStore.initNetworkMonitor()
})

onShow(() => {
  // 回到前台时确保网络监听已初始化
  useNetworkStore().initNetworkMonitor()
})

onHide(() => {
  // 应用切入后台
})
</script>

<style lang="scss">
@import '@/styles/theme.scss';
</style>
