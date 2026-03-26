<template>
  <el-container class="main-layout">
    <AppSidebar :is-collapse="isCollapse" @toggle-collapse="isCollapse = !isCollapse" />
    <el-container>
      <AppHeader :is-collapse="isCollapse" />
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AppHeader from '@/components/common/AppHeader.vue'
import AppSidebar from '@/components/common/AppSidebar.vue'

const isCollapse = ref(false)
</script>

<style scoped lang="scss">
.main-layout {
  height: 100%;
}

.main-content {
  background-color: var(--bg-page, #f0f2f5);
  padding: 20px;
  transition: background-color 0.3s;
  overflow-y: auto;
}

:deep(.dark) {
  .main-content {
    background-color: #1a1a1a;
  }
}
</style>
