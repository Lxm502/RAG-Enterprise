<template>
  <div class="offline-container">
    <div class="offline-content">
      <div class="offline-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M1 1l22 22M16.72 11.06A10.94 10.94 0 0 1 19 12.55M5 12.55a10.94 10.94 0 0 1 5.17-2.39M10.71 5.05A16 16 0 0 1 22.58 9M1.42 9a15.91 15.91 0 0 1 4.7-2.88M8.53 16.11a6 6 0 0 1 6.95 0" />
        </svg>
      </div>
      <h1>您已离线</h1>
      <p>请检查您的网络连接，然后刷新页面</p>
      <el-button type="primary" @click="checkConnection" :loading="checking">
        检查网络连接
      </el-button>
      <div v-if="hasCachedData" class="cached-info">
        <p>📦 您有缓存的内容可以查看</p>
        <el-button @click="goToCachedContent">查看缓存内容</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

const router = useRouter()
const checking = ref(false)
const hasCachedData = ref(false)

const checkConnection = async () => {
  checking.value = true
  try {
    if (navigator.onLine) {
      ElMessage.success('网络已连接，正在刷新...')
      setTimeout(() => window.location.reload(), 1500)
    } else {
      ElMessage.warning('仍然没有网络连接，请检查后重试')
    }
  } finally {
    checking.value = false
  }
}

const goToCachedContent = () => {
  router.push('/')
}

const updateOnlineStatus = () => {
  if (navigator.onLine) {
    ElMessage.success('网络已连接，正在刷新...')
    setTimeout(() => window.location.reload(), 1500)
  }
}

onMounted(() => {
  window.addEventListener('online', updateOnlineStatus)
  window.addEventListener('offline', () => {})
  hasCachedData.value = 'caches' in window
})

onUnmounted(() => {
  window.removeEventListener('online', updateOnlineStatus)
  window.removeEventListener('offline', () => {})
})
</script>

<style scoped lang="scss">
.offline-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.offline-content {
  text-align: center;
  padding: 40px;
  max-width: 500px;
}

.offline-icon {
  width: 120px;
  height: 120px;
  margin: 0 auto 30px;
  opacity: 0.9;

  svg {
    width: 100%;
    height: 100%;
  }
}

h1 {
  font-size: 2.5rem;
  margin-bottom: 15px;
  font-weight: 700;
}

p {
  font-size: 1.1rem;
  margin-bottom: 30px;
  opacity: 0.9;
}

.cached-info {
  margin-top: 30px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 12px;

  p {
    margin-bottom: 15px;
  }
}
</style>
