import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi, type UserInfo, type UserDetailResponse } from '@/api/auth'

const ACCESS_TOKEN_KEY = 'access_token'
const REFRESH_TOKEN_KEY = 'refresh_token'
const USER_KEY = 'user_info'

export interface Permission {
  user_id: string
  username: string
  permission_level: string
  permissions: string[]
  is_admin: boolean
  is_super_admin: boolean
}

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY))
  const refreshToken = ref<string | null>(localStorage.getItem(REFRESH_TOKEN_KEY))
  const user = ref<UserInfo | null>(null)
  const permissions = ref<Permission | null>(null)
  const isLoading = ref(false)

  const isAuthenticated = computed(() => !!accessToken.value)
  const isAdmin = computed(() => permissions.value?.is_admin || false)
  const isSuperAdmin = computed(() => permissions.value?.is_super_admin || false)
  const permissionLevel = computed(() => permissions.value?.permission_level || 'P1')
  
  const isP3OrAbove = computed(() => {
    const level = permissionLevel.value
    const levelOrder = ['P1', 'P2', 'P3', 'P4', 'Admin', 'SuperAdmin']
    const currentIndex = levelOrder.indexOf(level)
    const p3Index = levelOrder.indexOf('P3')
    return currentIndex >= p3Index
  })
  
  const isP4OrAbove = computed(() => {
    const level = permissionLevel.value
    const levelOrder = ['P1', 'P2', 'P3', 'P4', 'Admin', 'SuperAdmin']
    const currentIndex = levelOrder.indexOf(level)
    const p4Index = levelOrder.indexOf('P4')
    return currentIndex >= p4Index
  })

  const setTokens = (access: string, refresh: string) => {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  }

  const setUser = (newUser: UserInfo) => {
    user.value = newUser
    localStorage.setItem(USER_KEY, JSON.stringify(newUser))
  }

  const setPermissions = (newPermissions: Permission) => {
    permissions.value = newPermissions
  }

  const clearAuth = () => {
    accessToken.value = null
    refreshToken.value = null
    user.value = null
    permissions.value = null
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }

  const login = async (username: string, password: string) => {
    isLoading.value = true
    try {
      const response: any = await authApi.login({ username, password })
      setTokens(response.access_token, response.refresh_token)
      setUser(response.user)
      
      await fetchUserInfo()
      await fetchPermissions()
      
      return response
    } finally {
      isLoading.value = false
    }
  }

  const register = async (data: {
    username: string
    email: string
    password: string
    full_name?: string
    department?: string
    permission_level?: string
  }) => {
    isLoading.value = true
    try {
      const response = await authApi.register(data)
      return response
    } finally {
      isLoading.value = false
    }
  }

  const fetchUserInfo = async () => {
    try {
      const response: any = await authApi.getMe()
      setUser(response)
      return response
    } catch (error) {
      console.error('Failed to fetch user info:', error)
      throw error
    }
  }

  const fetchPermissions = async () => {
    try {
      const response: any = await authApi.getPermissions()
      setPermissions(response)
      return response
    } catch (error) {
      console.error('Failed to fetch permissions:', error)
      throw error
    }
  }

  const refreshTokens = async () => {
    if (!refreshToken.value) {
      throw new Error('No refresh token available')
    }
    
    try {
      const response: any = await authApi.refreshToken({
        refresh_token: refreshToken.value
      })
      setTokens(response.access_token, response.refresh_token)
      return response
    } catch (error) {
      clearAuth()
      throw error
    }
  }

  const logout = async () => {
    try {
      if (refreshToken.value) {
        await authApi.logout({ refresh_token: refreshToken.value })
      }
    } catch (error) {
      console.error('Logout API call failed:', error)
    } finally {
      clearAuth()
    }
  }

  const initializeFromStorage = () => {
    const savedUser = localStorage.getItem(USER_KEY)
    if (savedUser) {
      try {
        user.value = JSON.parse(savedUser)
      } catch (error) {
        console.error('Failed to parse saved user:', error)
        localStorage.removeItem(USER_KEY)
      }
    }
  }

  const hasPermission = (permission: string) => {
    if (!permissions.value) return false
    return permissions.value.permissions.includes(permission)
  }

  return {
    accessToken,
    refreshToken,
    user,
    permissions,
    isLoading,
    isAuthenticated,
    isAdmin,
    isSuperAdmin,
    permissionLevel,
    isP3OrAbove,
    isP4OrAbove,
    setTokens,
    setUser,
    setPermissions,
    clearAuth,
    login,
    register,
    fetchUserInfo,
    fetchPermissions,
    refreshTokens,
    logout,
    initializeFromStorage,
    hasPermission
  }
})
