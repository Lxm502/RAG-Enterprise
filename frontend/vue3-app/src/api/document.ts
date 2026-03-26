import request from '@/utils/request'

export interface DocumentResponse {
  id: string
  filename: string
  content_type?: string
  file_size: number
  chunk_count: number
  created_at: string
  status: string
  tags: string[]
  permission_level?: string
  departments?: string[]
  access_roles?: string[]
  owner_id?: number
}

export interface DocumentListResponse {
  total: number
  documents: DocumentResponse[]
}

export interface DepartmentListResponse {
  departments: string[]
  user_department: string | null
}

export interface AccessRolesResponse {
  access_roles: string[]
}

export interface TagsListResponse {
  tags: string[]
}

export interface DeleteConfirmationResponse {
  id: number
  document_id: number
  document_name: string
  requested_by: string
  created_at: string
  status: string
}

export interface DeleteResult {
  success: boolean
  message?: string
  require_confirmation?: boolean
  require_admin_confirmation?: boolean
  confirmation_id?: number
  reason?: string
}

export interface DocumentContentResponse {
  id: string
  filename: string
  content: string
  truncated: boolean
}

export interface DocumentUpdateRequest {
  tags?: string[]
  departments?: string[]
  access_roles?: string[]
  permission_level?: string
}

export interface SearchParams {
  query?: string
  tags?: string[]
  departments?: string[]
  permission_levels?: string[]
}

export const documentApi = {
  upload: async (
    file: File,
    tags: string[],
    permissionLevel: string,
    departments: string[] | null = null,
    accessRoles: string[] | null = null,
    onUploadProgress?: (progressEvent: any) => void
  ): Promise<DocumentResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('tags', tags.join(','))
    formData.append('permission_level', permissionLevel)
    if (departments && departments.length > 0) {
      formData.append('departments', departments.join(','))
    }
    if (accessRoles && accessRoles.length > 0) {
      formData.append('access_roles', accessRoles.join(','))
    }
    
    return request.post('/documents/upload', formData, {
      headers: {
    'Content-Type': 'multipart/form-data'
  },
      onUploadProgress
    })
  },

  search: async (params: SearchParams): Promise<DocumentListResponse> => {
    return request.post('/documents/search', params)
  },

  getDepartments: async (): Promise<DepartmentListResponse> => {
    return request.get('/documents/meta/departments')
  },

  getAccessRoles: async (): Promise<AccessRolesResponse> => {
    return request.get('/documents/meta/access-roles')
  },

  getTags: async (): Promise<TagsListResponse> => {
    return request.get('/documents/meta/tags')
  },

  updateTags: (documentId: string, tags: string[]): Promise<DocumentResponse> => {
    return request.put(`/documents/${documentId}/tags`, { tags })
  },

  list: (skip: number = 0, limit: number = 100): Promise<DocumentListResponse> => {
    return request.get('/documents/', {
      params: { skip, limit }
    })
  },

  delete: (documentId: string, confirm: boolean = false): Promise<DeleteResult> => {
    return request.delete(`/documents/${documentId}`, {
      params: { confirm }
    })
  },

  confirmDelete: (confirmationId: number): Promise<{ message: string; success: boolean }> => {
    return request.post(`/documents/delete-confirm/${confirmationId}`)
  },

  getPendingDeleteConfirmations: async (limit: number = 50, offset: number = 0): Promise<DeleteConfirmationResponse[]> => {
    return request.get('/documents/delete-confirmations/pending', {
      params: { limit, offset }
    })
  },

  get: (documentId: string): Promise<DocumentResponse> => {
    return request.get(`/documents/${documentId}`)
  },

  checkDuplicate: (file: File): Promise<{ is_duplicate: boolean; message?: string }> => {
    const formData = new FormData()
    formData.append('file', file)
    return request.post('/documents/check-duplicate', formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    })
  },

  getContent: (documentId: string): Promise<DocumentContentResponse> => {
    return request.get(`/documents/${documentId}/content`)
  },

  update: (documentId: string, updateData: DocumentUpdateRequest): Promise<DocumentResponse> => {
    return request.put(`/documents/${documentId}`, updateData)
  }
}
