<template>
  <div class="login-container">
    <div class="login-card">
      <div class="card-header">
        <h2>{{ t('auth.loginTitle') }}</h2>
        <p v-if="authStore.user" class="welcome-text">{{ t('common.welcome') }}, {{ authStore.user.username }}!</p>
      </div>
      
      <el-form :model="loginForm" :rules="rules" ref="loginFormRef" label-width="0" class="login-form">
        <el-form-item prop="username">
          <el-input
            v-model="loginForm.username"
            :placeholder="t('auth.username')"
            prefix-icon="User"
            size="large"
            class="form-input"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="loginForm.password"
            type="password"
            :placeholder="t('auth.password')"
            prefix-icon="Lock"
            size="large"
            show-password
            class="form-input"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-form-item>
          <el-button 
            type="primary" 
            size="large" 
            class="login-btn"
            :loading="authStore.isLoading" 
            @click="handleLogin"
          >
            {{ t('common.login') }}
          </el-button>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import type { FormInstance, FormRules } from 'element-plus'

const router = useRouter()
const { t } = useI18n()
const authStore = useAuthStore()

const loginFormRef = ref<FormInstance>()

const loginForm = reactive({
  username: '',
  password: '',
})

const rules = reactive<FormRules>({
  username: [{ required: true, message: t('auth.username') + ' is required', trigger: 'blur' }],
  password: [{ required: true, message: t('auth.password') + ' is required', trigger: 'blur' }],
})

const handleLogin = async () => {
  if (!loginFormRef.value) return
  
  await loginFormRef.value.validate(async (valid) => {
    if (valid) {
      try {
        await authStore.login(loginForm.username, loginForm.password)
        ElMessage.success(t('auth.loginSuccess'))
        router.push('/')
      } catch (error: any) {
        console.error('Login error:', error)
      }
    }
  })
}
</script>

<style scoped lang="scss">
.login-container {
  width: 100%;
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.login-card {
  width: 420px;
  background: var(--el-bg-color);
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
  overflow: hidden;

  .card-header {
    text-align: center;
    padding: 32px 40px 24px;

    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .welcome-text {
      margin-top: 8px;
      color: var(--el-text-color-secondary);
      font-size: 14px;
    }
  }
  
  .login-form {
    padding: 0 40px 32px;
    
    .form-input {
      :deep(.el-input__wrapper) {
        border-radius: 8px;
      }
    }
    
    .login-btn {
      width: 100%;
      height: 44px;
      border-radius: 8px;
      font-size: 16px;
      font-weight: 500;
    }
  }
}
</style>
