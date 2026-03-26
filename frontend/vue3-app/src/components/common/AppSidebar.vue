<template>
  <el-aside :width="isCollapse ? '64px' : '200px'" class="app-sidebar">
    <div class="collapse-toggle" @click="handleCollapse">
      <el-icon><Fold v-if="!isCollapse" /><Expand v-else /></el-icon>
    </div>
    <div class="logo">
      <div class="logo-content">
        <el-dropdown v-if="!isCollapse" @command="handleCommand" class="user-dropdown">
          <span class="user-info">
            <el-icon><User /></el-icon>
            <span class="username">{{ authStore.user?.username }}</span>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="theme">
                <el-icon><Moon /></el-icon>
                {{ themeStore.isDark ? t('theme.light') : t('theme.dark') }}
              </el-dropdown-item>
              <el-dropdown-item command="locale">
                <el-icon><Platform /></el-icon>
                {{ currentLocale === 'zh-CN' ? t('language.en') : t('language.zh') }}
              </el-dropdown-item>
              <el-dropdown-item command="logout" divided>
                <el-icon><SwitchButton /></el-icon>
                {{ t('common.logout') }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <h2 v-if="!isCollapse" class="rag-title">RAG</h2>
        <h2 v-else class="rag-title">RAG</h2>
      </div>
    </div>
    <el-menu
      :default-active="activeMenu"
      :collapse="isCollapse"
      router
      :background-color="menuBackgroundColor"
      :text-color="menuTextColor"
      :active-text-color="menuActiveColor"
    >
      <el-menu-item index="/chat">
        <el-icon><ChatDotRound /></el-icon>
        <template #title>{{ t('menu.chat') }}</template>
      </el-menu-item>
      <el-menu-item v-if="canAccessDocumentManagement" index="/document">
        <el-icon><Document /></el-icon>
        <template #title>{{ t('menu.document') }}</template>
      </el-menu-item>
      <el-menu-item index="/knowledge-base">
        <el-icon><Reading /></el-icon>
        <template #title>{{ t('menu.knowledgeBase') }}</template>
      </el-menu-item>
      <el-menu-item index="/analytics">
        <el-icon><DataLine /></el-icon>
        <template #title>{{ t('menu.analytics') }}</template>
      </el-menu-item>
      <el-menu-item index="/user-management">
        <el-icon><User /></el-icon>
        <template #title>{{ t('menu.userManagement') }}</template>
      </el-menu-item>
      <el-menu-item index="/settings">
        <el-icon><Setting /></el-icon>
        <template #title>{{ t('menu.settings') }}</template>
      </el-menu-item>
    </el-menu>
  </el-aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { useThemeStore } from '@/stores/theme'
import { useAuthStore } from '@/stores/auth'
import {
  ChatDotRound,
  Document,
  Reading,
  DataLine,
  User,
  Setting,
  Moon,
  Platform,
  SwitchButton,
  Fold,
  Expand,
} from '@element-plus/icons-vue'

const props = defineProps<{
  isCollapse: boolean
}>()

const emit = defineEmits<{
  (e: 'toggle-collapse'): void
}>()

const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()
const themeStore = useThemeStore()
const authStore = useAuthStore()

const activeMenu = computed(() => route.path)
const currentLocale = computed(() => locale.value)

const canAccessDocumentManagement = computed(() => {
  return authStore.isP3OrAbove
})

const menuBackgroundColor = computed(() => 
  themeStore.isDark ? '#1a1a1a' : '#304156'
)

const menuTextColor = computed(() => 
  themeStore.isDark ? '#a0a0a0' : '#bfcbd9'
)

const menuActiveColor = computed(() => '#409eff')

const handleCollapse = () => {
  emit('toggle-collapse')
}

const handleCommand = async (command: string) => {
  if (command === 'theme') {
    themeStore.toggleTheme()
  } else if (command === 'locale') {
    const newLocale = currentLocale.value === 'zh-CN' ? 'en-US' : 'zh-CN'
    locale.value = newLocale
    localStorage.setItem('locale', newLocale)
  } else if (command === 'logout') {
    await authStore.logout()
    ElMessage.success(t('auth.logoutSuccess'))
    router.push('/login')
  }
}
</script>

<style scoped lang="scss">
.app-sidebar {
  transition: width 0.3s;
  overflow-x: hidden;

  .collapse-toggle {
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    background-color: #1f2d3d;
    cursor: pointer;
    transition: background-color 0.3s;
    
    &:hover {
      background-color: #2c3e50;
    }
    
    .el-icon {
      font-size: 18px;
    }
  }

  .logo {
    height: 60px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    background-color: #263445;
    transition: background-color 0.3s;
    
    .logo-content {
      display: flex;
      align-items: center;
      justify-content: space-between;
      width: 100%;
      padding: 0 12px;
      gap: 8px;
      
      .user-dropdown {
        flex: 1;
        display: flex;
        justify-content: flex-start;
      }
      
      .rag-title {
        font-size: 18px;
        margin: 0;
        flex: 0 0 auto;
      }
    }

    .user-info {
      display: flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
      font-size: 14px;

      .username {
        max-width: 80px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }
  }
}

:deep(.dark) {
  .app-sidebar {
    .logo {
      background-color: #0f0f0f;
    }
  }
}
</style>
