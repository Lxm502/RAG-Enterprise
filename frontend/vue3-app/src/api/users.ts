import request from '@/utils/request'

export interface UserResponse {
  id: number
  username: string
  email: string
  full_name?: string
  department?: string
  permission_level: string
  is_active: boolean
  is_superuser: boolean
  avatar_url?: string
  created_at: string
  updated_at: string
  last_login_at?: string
}

export interface UserDetailResponse extends UserResponse {
  description?: string
  permissions: string[]
}

export interface UserListResponse {
  total: number
  users: UserResponse[]
}

export interface UserUpdate {
  email?: string
  full_name?: string
  department?: string
  avatar_url?: string
  description?: string
  is_active?: boolean
}

export interface UserPasswordUpdate {
  old_password?: string
  new_password: string
}

export interface UserPermissionUpdate {
  permission_level: string
}

export interface UserCreate {
  username: string
  email: string
  password: string
  full_name?: string
  department?: string
  permission_level?: string
}

export interface MessageResponse {
  message: string
  success: boolean
}

export const usersApi = {
  getUsers: (params?: { skip?: number; limit?: number; is_active?: boolean }) => {
    return request.get<UserListResponse>('/users', { params })
  },

  getUser: (userId: number) => {
    return request.get<UserDetailResponse>(`/users/${userId}`)
  },

  updateUser: (userId: number, data: UserUpdate) => {
    return request.patch<UserResponse>(`/users/${userId}`, data)
  },

  updateUserPassword: (userId: number, data: UserPasswordUpdate) => {
    return request.put<MessageResponse>(`/users/${userId}/password`, data)
  },

  updateUserPermission: (userId: number, data: UserPermissionUpdate) => {
    return request.put<UserResponse>(`/users/${userId}/permission`, data)
  },

  deleteUser: (userId: number) => {
    return request.delete<MessageResponse>(`/users/${userId}`)
  },

  createUser: (data: UserCreate) => {
    return request.post<UserResponse>('/users', data)
  }
}
