<template>
  <div class="settings-container">
    <div class="settings-panel">
      <div class="panel-header">
        <span>{{ t('settings.title') }}</span>
      </div>
      
      <div class="panel-content">
        <el-tabs v-model="activeTab" class="settings-tabs">
          <el-tab-pane :label="t('settings.appearance')" name="appearance">
            <div class="form-section">
              <div class="form-group">
                <label class="form-label">{{ t('settings.theme') }}</label>
                <el-radio-group v-model="formData.theme" class="radio-group">
                  <el-radio-button value="light">{{ t('settings.themeLight') }}</el-radio-button>
                  <el-radio-button value="dark">{{ t('settings.themeDark') }}</el-radio-button>
                </el-radio-group>
              </div>
              
              <div class="form-group">
                <label class="form-label">{{ t('settings.language') }}</label>
                <el-select v-model="formData.language" class="form-select">
                  <el-option label="中文" value="zh-CN" />
                  <el-option label="English" value="en-US" />
                </el-select>
              </div>
              
              <div class="form-group">
                <label class="form-label">{{ t('settings.fontSize') }}</label>
                <el-radio-group v-model="formData.font_size" class="radio-group">
                  <el-radio-button value="small">{{ t('settings.fontSizeSmall') }}</el-radio-button>
                  <el-radio-button value="medium">{{ t('settings.fontSizeMedium') }}</el-radio-button>
                  <el-radio-button value="large">{{ t('settings.fontSizeLarge') }}</el-radio-button>
                </el-radio-group>
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane :label="t('settings.notifications')" name="notifications">
            <div class="form-section">
              <div class="form-group inline-group">
                <label class="form-label">{{ t('settings.emailNotifications') }}</label>
                <el-switch v-model="formData.enable_email_notifications" />
              </div>
              
              <div class="form-group inline-group">
                <label class="form-label">{{ t('settings.pushNotifications') }}</label>
                <el-switch v-model="formData.enable_push_notifications" />
              </div>
              
              <div class="form-group inline-group">
                <label class="form-label">{{ t('settings.soundNotifications') }}</label>
                <el-switch v-model="formData.enable_sound_notifications" />
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane :label="t('settings.chatSettings')" name="chat">
            <div class="form-section">
              <div class="form-group">
                <label class="form-label">{{ t('settings.defaultTemperature') }}</label>
                <div class="slider-wrapper">
                  <el-slider
                    v-model="formData.default_temperature"
                    :min="0"
                    :max="1"
                    :step="0.1"
                    :show-input
                  />
                </div>
              </div>
              
              <div class="form-group inline-group">
                <label class="form-label">{{ t('settings.autoSaveConversations') }}</label>
                <el-switch v-model="formData.auto_save_conversations" />
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane :label="t('settings.retrievalSettings')" name="retrieval">
            <div class="form-section">
              <div class="form-group">
                <label class="form-label">{{ t('settings.defaultTopK') }}</label>
                <el-input-number
                  v-model="formData.default_top_k"
                  :min="1"
                  :max="20"
                  class="form-number"
                />
              </div>
              
              <div class="form-group">
                <label class="form-label">{{ t('settings.defaultScoreThreshold') }}</label>
                <div class="slider-wrapper">
                  <el-slider
                    v-model="formData.default_score_threshold"
                    :min="0"
                    :max="1"
                    :step="0.05"
                    :show-input
                  />
                </div>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>
        
        <div class="action-bar">
          <el-button type="primary" class="save-btn" :loading="settingsStore.isSaving" @click="handleSave">
            {{ t('settings.saveSettings') }}
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { useSettingsStore } from '@/stores/settings'
import type { UserSettingsUpdate } from '@/api/settings'

const { t, locale } = useI18n()
const settingsStore = useSettingsStore()

const activeTab = ref('appearance')

const formData = reactive({
  theme: 'light',
  language: 'zh-CN',
  font_size: 'medium',
  enable_email_notifications: true,
  enable_push_notifications: true,
  enable_sound_notifications: false,
  default_temperature: 0.7,
  auto_save_conversations: true,
  default_top_k: 5,
  default_score_threshold: 0.5,
})

const loadSettings = async () => {
  try {
    const settings = await settingsStore.fetchSettings()
    if (settings) {
      Object.assign(formData, {
        theme: settings.theme,
        language: settings.language,
        font_size: settings.font_size,
        enable_email_notifications: settings.enable_email_notifications,
        enable_push_notifications: settings.enable_push_notifications,
        enable_sound_notifications: settings.enable_sound_notifications,
        default_temperature: settings.default_temperature,
        auto_save_conversations: settings.auto_save_conversations,
        default_top_k: settings.default_top_k,
        default_score_threshold: settings.default_score_threshold,
      })
    }
  } catch (error) {
    console.error('Failed to load settings:', error)
  }
}

const handleSave = async () => {
  try {
    const updateData: UserSettingsUpdate = {
      theme: formData.theme,
      language: formData.language,
      font_size: formData.font_size,
      enable_email_notifications: formData.enable_email_notifications,
      enable_push_notifications: formData.enable_push_notifications,
      enable_sound_notifications: formData.enable_sound_notifications,
      default_temperature: formData.default_temperature,
      auto_save_conversations: formData.auto_save_conversations,
      default_top_k: formData.default_top_k,
      default_score_threshold: formData.default_score_threshold,
    }
    await settingsStore.updateSettings(updateData)
  } catch (error) {
    console.error('Failed to save settings:', error)
  }
}

onMounted(() => {
  loadSettings()
  settingsStore.initialize()
})
</script>

<style scoped lang="scss">
.settings-container {
  height: 100%;
  padding: 16px;
  overflow-y: auto;
  
  .settings-panel {
    max-width: 800px;
    margin: 0 auto;
    background: var(--el-bg-color);
    border-radius: 8px;
    border: 1px solid var(--el-border-color-lighter);
    overflow: hidden;
    
    .panel-header {
      padding: 16px 20px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
    
    .panel-content {
      padding: 20px;
    }
  }
  
  .settings-tabs {
    :deep(.el-tabs__header) {
      margin-bottom: 24px;
    }
    
    :deep(.el-tabs__item) {
      font-size: 14px;
      padding: 0 16px;
    }
  }
  
  .form-section {
    max-width: 500px;
  }
  
  .form-group {
    margin-bottom: 24px;
    
    &:last-child {
      margin-bottom: 0;
    }
    
    .form-label {
      display: block;
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-regular);
      margin-bottom: 10px;
    }
    
    &.inline-group {
      display: flex;
      align-items: center;
      justify-content: space-between;
      
      .form-label {
        margin-bottom: 0;
      }
    }
  }
  
  .radio-group {
    :deep(.el-radio-button__inner) {
      padding: 8px 20px;
      border-radius: 6px;
    }
  }
  
  .form-select {
    width: 200px;
  }
  
  .form-input {
    width: 100%;
    max-width: 300px;
  }
  
  .form-number {
    width: 150px;
  }
  
  .slider-wrapper {
    width: 100%;
    max-width: 300px;
  }
  
  .action-bar {
    margin-top: 32px;
    padding-top: 20px;
    border-top: 1px solid var(--el-border-color-lighter);
    
    .save-btn {
      min-width: 120px;
      height: 36px;
      border-radius: 6px;
    }
  }
}
</style>
