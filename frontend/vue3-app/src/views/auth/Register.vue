<template>
  <div class="register-container">
    <el-card class="register-card">
      <template #header>
        <div class="card-header">
          <h2>{{ t('auth.registerTitle') }}</h2>
        </div>
      </template>
      <el-form :model="registerForm" :rules="rules" ref="registerFormRef" label-width="0">
        <el-form-item prop="username">
          <el-input
            v-model="registerForm.username"
            :placeholder="t('auth.username')"
            prefix-icon="User"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="email">
          <el-input
            v-model="registerForm.email"
            :placeholder="t('auth.email')"
            prefix-icon="Message"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="fullName">
          <el-input
            v-model="registerForm.fullName"
            :placeholder="t('auth.fullName')"
            prefix-icon="UserFilled"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="department">
          <el-input
            v-model="registerForm.department"
            :placeholder="t('auth.department')"
            prefix-icon="OfficeBuilding"
            size="large"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="registerForm.password"
            type="password"
            :placeholder="t('auth.password')"
            prefix-icon="Lock"
            size="large"
            show-password
          />
          <div class="password-hint">{{ t('auth.passwordRequirements') }}</div>
        </el-form-item>
        <el-form-item prop="confirmPassword">
          <el-input
            v-model="registerForm.confirmPassword"
            type="password"
            :placeholder="t('auth.confirmPassword')"
            prefix-icon="Lock"
            size="large"
            show-password
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" style="width: 100%" :loading="authStore.isLoading" @click="handleRegister">
            {{ t('common.register') }}
          </el-button>
        </el-form-item>
      </el-form>
      <div class="register-footer">
        <router-link to="/login">{{ t('auth.hasAccount') }} {{ t('common.login') }}</router-link>
      </div>
    </el-card>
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

const registerFormRef = ref<FormInstance>()

const registerForm = reactive({
  username: '',
  email: '',
  fullName: '',
  department: '',
  password: '',
  confirmPassword: '',
})

const validateConfirmPassword = (rule: any, value: any, callback: any) => {
  if (value !== registerForm.password) {
    callback(new Error(t('auth.passwordMismatch')))
  } else {
    callback()
  }
}

const rules = reactive<FormRules>({
  username: [{ required: true, message: t('auth.username') + ' ' + t('common.required'), trigger: 'blur' }],
  email: [
    { required: true, message: t('auth.email') + ' ' + t('common.required'), trigger: 'blur' },
    { type: 'email', message: t('auth.email') + ' invalid', trigger: 'blur' },
  ],
  password: [{ required: true, message: t('auth.password') + ' ' + t('common.required'), trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: t('auth.confirmPassword') + ' ' + t('common.required'), trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' },
  ],
})

const handleRegister = async () => {
  if (!registerFormRef.value) return
  
  await registerFormRef.value.validate(async (valid) => {
    if (valid) {
      try {
        await authStore.register({
          username: registerForm.username,
          email: registerForm.email,
          password: registerForm.password,
          full_name: registerForm.fullName || undefined,
          department: registerForm.department || undefined,
        })
        ElMessage.success(t('auth.registerSuccess'))
        router.push('/login')
      } catch (error: any) {
        console.error('Registration error:', error)
      }
    }
  })
}
</script>

<style scoped lang="scss">
.register-container {
  width: 100%;
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.register-card {
  width: 400px;
  max-width: 100%;

  .card-header {
    text-align: center;

    h2 {
      margin: 0;
      color: #333;
    }
  }

  .password-hint {
    font-size: 12px;
    color: #666;
    margin-top: 5px;
  }
}

.register-footer {
  text-align: center;
  margin-top: 20px;

  a {
    color: #409eff;
    text-decoration: none;
  }
}
</style>
