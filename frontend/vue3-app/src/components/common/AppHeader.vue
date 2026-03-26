<template>
  <el-header class="app-header">
    <div class="header-left"></div>
    <div class="header-right"></div>
  </el-header>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useThemeStore } from '@/stores/theme'

const props = defineProps<{
  isCollapse: boolean
}>()

const themeStore = useThemeStore()
</script>

<style scoped lang="scss">
.app-header {
  background-color: var(--header-bg-color, #fff);
  border-bottom: 1px solid var(--border-color, #e6e6e6);
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
  transition: background-color 0.3s, border-color 0.3s;

  .header-left,
  .header-right {
    flex: 1;
    display: flex;
    align-items: center;
  }

  .header-left {
    justify-content: flex-start;
  }

  .header-right {
    justify-content: flex-end;
  }
}

:deep(.dark) {
  .app-header {
    background-color: #1f1f1f;
    border-color: #3a3a3a;
  }
}
</style>
