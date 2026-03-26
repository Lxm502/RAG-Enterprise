import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

export function useNetworkStatus() {
  const isOnline = ref(navigator.onLine)
  const router = useRouter()

  const handleOnline = () => {
    isOnline.value = true
    ElMessage.success('网络已连接')
    if (router.currentRoute.value.path === '/offline') {
      router.push('/')
    }
  }

  const handleOffline = () => {
    isOnline.value = false
    ElMessage.warning('您已离线，请检查网络连接')
    router.push('/offline')
  }

  onMounted(() => {
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
  })

  onUnmounted(() => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
  })

  return {
    isOnline
  }
}

export const isOnline = ref(navigator.onLine)

export function initNetworkListener(router: any) {
  const handleOnline = () => {
    isOnline.value = true
    ElMessage.success('网络已连接')
  }

  const handleOffline = () => {
    isOnline.value = false
    ElMessage.warning('您已离线，请检查网络连接')
    if (router.currentRoute.value.path !== '/offline' && 
        router.currentRoute.value.path !== '/login' && 
        router.currentRoute.value.path !== '/register') {
      router.push('/offline')
    }
  }

  window.addEventListener('online', handleOnline)
  window.addEventListener('offline', handleOffline)

  if (!navigator.onLine) {
    setTimeout(() => {
      router.push('/offline')
    }, 500)
  }

  return () => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
  }
}
