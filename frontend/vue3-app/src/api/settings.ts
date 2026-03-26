import request from '@/utils/request'

export interface UserSettings {
  id: number
  user_id: number
  theme: string
  language: string
  font_size: string
  enable_email_notifications: boolean
  enable_push_notifications: boolean
  enable_sound_notifications: boolean
  default_model?: string
  default_temperature: number
  auto_save_conversations: boolean
  default_top_k: number
  default_score_threshold: number
  created_at: string
  updated_at: string
}

export interface UserSettingsUpdate {
  theme?: string
  language?: string
  font_size?: string
  enable_email_notifications?: boolean
  enable_push_notifications?: boolean
  enable_sound_notifications?: boolean
  default_model?: string
  default_temperature?: number
  auto_save_conversations?: boolean
  default_top_k?: number
  default_score_threshold?: number
}

export interface SystemConfig {
  id: number
  config_key: string
  config_value?: string
  config_type: string
  description?: string
  is_public: boolean
  category: string
  created_at: string
  updated_at: string
}

export interface SystemConfigCreate {
  config_key: string
  config_value?: string
  config_type?: string
  description?: string
  is_public?: boolean
  category?: string
}

export interface SystemConfigUpdate {
  config_value?: string
  description?: string
  is_public?: boolean
  category?: string
}

export interface SystemConfigListResponse {
  total: number
  configs: SystemConfig[]
}

export interface MessageResponse {
  message: string
  success: boolean
}

export const settingsApi = {
  getUserSettings: () => {
    return request.get<UserSettings>('/settings/user')
  },

  updateUserSettings: (data: UserSettingsUpdate) => {
    return request.patch<UserSettings>('/settings/user', data)
  },

  getSystemConfigs: (params?: {
    skip?: number
    limit?: number
    category?: string
    is_public?: boolean
  }) => {
    return request.get<SystemConfigListResponse>('/settings/system', { params })
  },

  getPublicSystemConfigs: () => {
    return request.get<SystemConfigListResponse>('/settings/system/public')
  },

  getSystemConfig: (configKey: string) => {
    return request.get<SystemConfig>(`/settings/system/${configKey}`)
  },

  createSystemConfig: (data: SystemConfigCreate) => {
    return request.post<SystemConfig>('/settings/system', data)
  },

  updateSystemConfig: (configKey: string, data: SystemConfigUpdate) => {
    return request.patch<SystemConfig>(`/settings/system/${configKey}`, data)
  },

  deleteSystemConfig: (configKey: string) => {
    return request.delete<MessageResponse>(`/settings/system/${configKey}`)
  }
}
