import request from '@/utils/request'

export interface UserLoginRequest {
  username: string
  password: string
}

export interface UserLoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export interface UserInfo {
  id: string
  username: string
  email: string
  full_name?: string
  department?: string
  permission_level: string
  is_active: boolean
  is_superuser: boolean
  avatar_url?: string
  description?: string
  created_at: string
  updated_at: string
  last_login_at?: string
}

export interface UserDetailResponse extends UserInfo {
  permissions: string[]
}

export interface UserCreate {
  username: string
  email: string
  password: string
  full_name?: string
  department?: string
  permission_level?: string
}

export interface TokenRefreshRequest {
  refresh_token: string
}

export interface TokenRefreshResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface LogoutRequest {
  refresh_token?: string
}

export interface MessageResponse {
  message: string
  success: boolean
}

export const authApi = {
  login: (data: UserLoginRequest) => {
    return request.post<UserLoginResponse>('/auth/login', data)
  },

  register: (data: UserCreate) => {
    return request.post<UserInfo>('/auth/register', data)
  },

  getMe: () => {
    return request.get<UserDetailResponse>('/auth/me')
  },

  logout: (data?: LogoutRequest) => {
    return request.post<MessageResponse>('/auth/logout', data)
  },

  refreshToken: (data: TokenRefreshRequest) => {
    return request.post<TokenRefreshResponse>('/auth/refresh', data)
  },

  getPermissions: () => {
    return request.get<{
      user_id: string
      username: string
      permission_level: string
      permissions: string[]
      is_admin: boolean
      is_super_admin: boolean
    }>('/auth/permissions')
  }
}
