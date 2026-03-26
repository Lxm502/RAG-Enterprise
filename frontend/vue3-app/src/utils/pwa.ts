import { ElMessageBox, ElMessage } from 'element-plus'

export function registerSW() {
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', async () => {
      try {
        let registerSWFunc: any
        try {
          const module = await import('virtual:pwa-register')
          registerSWFunc = module.registerSW
        } catch (e) {
          console.log('PWA 虚拟模块不可用，使用简化版本')
          return
        }
        
        const updateSW = registerSWFunc({
          onNeedRefresh() {
            ElMessageBox.confirm(
              '发现新版本，是否立即更新？',
              '更新提示',
              {
                confirmButtonText: '立即更新',
                cancelButtonText: '稍后再说',
                type: 'info',
              }
            )
              .then(() => {
                updateSW(true)
              })
              .catch(() => {})
          },
          onOfflineReady() {
            ElMessage.success('应用已准备好离线使用')
          },
          onRegisteredSW(swUrl: string, registration: ServiceWorkerRegistration) {
            console.log('Service Worker 已注册:', swUrl)
            setInterval(() => {
              registration.update()
            }, 60 * 60 * 1000)
          },
          onRegisterError(error: Error) {
            console.error('Service Worker 注册失败:', error)
          },
        })
      } catch (error) {
        console.error('PWA 注册失败:', error)
      }
    })
  }
}

export function checkForUpdate() {
  if ('serviceWorker' in navigator && navigator.serviceWorker.controller) {
    navigator.serviceWorker.getRegistration().then((registration) => {
      if (registration) {
        registration.update()
      }
    })
  }
}
