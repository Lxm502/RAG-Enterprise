<template>
  <div class="no-permission">
    <div class="content">
      <el-icon class="icon"><Lock /></el-icon>
      <h2>{{ t('errors.noPermission') }}</h2>
      <p>{{ t('errors.noPermissionDesc') }}</p>
      <el-button type="primary" @click="goBack">{{ t('common.back') }}</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Lock } from '@element-plus/icons-vue'

const router = useRouter()
const { t } = useI18n()

const goBack = () => {
  router.push('/')
}
</script>

<style scoped lang="scss">
.no-permission {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 400px;

  .content {
    text-align: center;
    padding: 40px;

    .icon {
      font-size: 80px;
      color: var(--el-color-danger);
      margin-bottom: 24px;
    }

    h2 {
      font-size: 24px;
      color: var(--el-text-color-primary);
      margin-bottom: 16px;
    }

    p {
      font-size: 14px;
      color: var(--el-text-color-secondary);
      margin-bottom: 24px;
    }
  }
}
</style>
