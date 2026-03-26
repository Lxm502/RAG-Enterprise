import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { settingsApi, type UserSettings, type UserSettingsUpdate } from '@/api/settings'
import { useI18n } from 'vue-i18n'
import { useThemeStore } from './theme'
import { ElMessage } from 'element-plus'

const SETTINGS_KEY = 'user_settings'

export const useSettingsStore = defineStore('settings', () => {
  const themeStore = useThemeStore()
  const { locale } = useI18n()

  const settings = ref<UserSettings | null>(null)
  const isLoading = ref(false)
  const isSaving = ref(false)

  const loadFromStorage = () => {
    const savedSettings = localStorage.getItem(SETTINGS_KEY)
    if (savedSettings) {
      try {
        settings.value = JSON.parse(savedSettings)
      } catch (error) {
        console.error('Failed to parse saved settings:', error)
        localStorage.removeItem(SETTINGS_KEY)
      }
    }
  }

  const saveToStorage = () => {
    if (settings.value) {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings.value))
    }
  }

  const applySettings = (newSettings: UserSettings) => {
    if (newSettings.theme) {
      themeStore.setTheme(newSettings.theme as 'light' | 'dark')
    }
    if (newSettings.language) {
      locale.value = newSettings.language
    }
  }

  const fetchSettings = async () => {
    isLoading.value = true
    try {
      const response = await settingsApi.getUserSettings() as UserSettings
      settings.value = response
      saveToStorage()
      applySettings(response)
      return response
    } catch (error) {
      console.error('Failed to fetch settings:', error)
      loadFromStorage()
      if (settings.value) {
        applySettings(settings.value)
      }
      throw error
    } finally {
      isLoading.value = false
    }
  }

  const updateSettings = async (updateData: UserSettingsUpdate) => {
    isSaving.value = true
    try {
      const response = await settingsApi.updateUserSettings(updateData) as UserSettings
      settings.value = response
      saveToStorage()
      applySettings(response)
      ElMessage.success('设置保存成功')
      return response
    } catch (error) {
      console.error('Failed to update settings:', error)
      ElMessage.error('设置保存失败')
      throw error
    } finally {
      isSaving.value = false
    }
  }

  const updateSetting = async (key: keyof UserSettingsUpdate, value: any) => {
    if (settings.value) {
      const updateData: UserSettingsUpdate = { [key]: value }
      return await updateSettings(updateData)
    }
  }

  watch(settings, (newSettings) => {
    if (newSettings) {
      saveToStorage()
    }
  }, { deep: true })

  const initialize = () => {
    loadFromStorage()
    if (settings.value) {
      applySettings(settings.value)
    }
  }

  return {
    settings,
    isLoading,
    isSaving,
    fetchSettings,
    updateSettings,
    updateSetting,
    initialize
  }
})
