<template>
  <div class="file-uploader">
    <div
      class="upload-area"
      :class="{ 'is-dragover': isDragover }"
      @click="handleClick"
      @dragover.prevent="handleDragOver"
      @dragleave.prevent="handleDragLeave"
      @drop.prevent="handleDrop"
    >
      <el-icon class="upload-icon"><Upload /></el-icon>
      <div class="upload-text">
        {{ t('document.dragFileHere') }}
        <el-link type="primary" @click.stop="handleClick">{{ t('document.clickUpload') }}</el-link>
      </div>
      <div class="upload-hint">
        {{ t('document.supportFormats') }}: PDF, Word, TXT, Markdown
      </div>
    </div>

    <input
      ref="fileInputRef"
      type="file"
      :multiple="multiple"
      :accept="acceptFormats"
      @change="handleFileChange"
      style="display: none"
    />

    <div class="form-section">
      <div class="form-row">
        <div class="form-item">
          <div class="form-label">
            {{ t('document.addTag') }}
            <span class="required-mark">*</span>
          </div>
          <div class="tag-input-wrapper">
            <el-tag
              v-for="(tag, index) in uploadTags"
              :key="index"
              closable
              @close="removeUploadTag(index)"
              class="upload-tag"
            >
              {{ tag }}
            </el-tag>
            <el-input
              v-model="tagInput"
              :placeholder="t('document.tagPlaceholder')"
              @keyup.enter="addUploadTag"
              class="tag-input"
              size="small"
            />
          </div>
        </div>

        <div class="form-item">
          <div class="form-label">
            {{ t('document.accessRoles') }}
            <span v-if="isAccessRolesRequired" class="required-mark">*</span>
            <span v-else class="optional-mark">({{ t('common.optional') }})</span>
          </div>
          <el-select
            v-model="selectedAccessRoles"
            multiple
            filterable
            allow-create
            default-first-option
            collapse-tags
            collapse-tags-tooltip
            :placeholder="t('document.selectAccessRoles')"
            class="full-width"
          >
            <el-option
              v-for="role in accessRoleOptions"
              :key="role"
              :label="role"
              :value="role"
            />
          </el-select>
        </div>
      </div>

      <div class="form-row">
        <div class="form-item">
          <div class="form-label">
            {{ t('document.securityLevel') }}
            <span class="required-mark">*</span>
          </div>
          <el-select
            v-model="permissionLevel"
            :placeholder="t('document.selectSecurityLevel')"
            class="full-width"
          >
            <el-option
              v-for="item in securityLevelOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </div>

        <div class="form-item">
          <div class="form-label">
            {{ t('document.departments') }}
            <span v-if="isDepartmentsRequired" class="required-mark">*</span>
            <span v-else class="optional-mark">({{ t('common.optional') }})</span>
          </div>
          <el-select
            v-model="selectedDepartments"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            :placeholder="t('document.selectDepartments')"
            class="full-width"
          >
            <el-option
              v-for="dept in departmentOptions"
              :key="dept"
              :label="dept"
              :value="dept"
            />
          </el-select>
        </div>
      </div>
    </div>

    <div v-if="uploadQueue.length > 0" class="upload-queue">
      <div v-for="item in uploadQueue" :key="item.id" class="upload-item">
        <div class="file-info">
          <el-icon v-if="item.file.type.includes('pdf')" class="file-icon"><Document /></el-icon>
          <el-icon v-else-if="item.file.type.includes('word') || item.file.name.endsWith('.doc') || item.file.name.endsWith('.docx')" class="file-icon"><Files /></el-icon>
          <el-icon v-else-if="item.file.name.endsWith('.md')" class="file-icon"><Reading /></el-icon>
          <el-icon v-else class="file-icon"><Document /></el-icon>
          <span class="file-name">{{ item.file.name }}</span>
          <span class="file-size">({{ formatFileSize(item.file.size) }})</span>
        </div>
        <div class="file-progress">
          <el-progress v-if="item.status === 'uploading'" :percentage="item.progress" :stroke-width="6" :status="item.progress >= 50 ? 'warning' : undefined" />
          <el-progress v-else-if="item.status === 'processing'" :percentage="item.progress" :stroke-width="6" status="warning" :indeterminate="true" />
          <el-icon v-else-if="item.status === 'success'" class="success-icon"><CircleCheck /></el-icon>
          <el-icon v-else-if="item.status === 'error'" class="error-icon"><CircleClose /></el-icon>
          <el-button v-if="item.status === 'pending' || item.status === 'error'" link type="danger" @click="removeFromQueue(item.id)">
            {{ t('common.delete') }}
          </el-button>
        </div>
      </div>
    </div>

    <div class="upload-actions">
      <el-button 
        type="primary" 
        :loading="isUploading" 
        @click="startUpload" 
        :disabled="!isFormValid || uploadQueue.filter(i => i.status === 'pending').length === 0"
      >
        {{ t('document.startUpload') }}
      </el-button>
      <el-button @click="clearQueue" :disabled="uploadQueue.length === 0">
        {{ t('document.clearQueue') }}
      </el-button>
      <div v-if="!isFormValid" class="upload-hint-text">
        <el-icon><Warning /></el-icon>
        <span>{{ uploadHintText }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Upload, Document, Files, Reading, CircleCheck, CircleClose, Warning } from '@element-plus/icons-vue'
import { documentApi } from '@/api/document'

const { t } = useI18n()

interface UploadItem {
  id: string
  file: File
  progress: number
  status: 'pending' | 'uploading' | 'processing' | 'success' | 'error'
}

const props = defineProps<{
  multiple?: boolean
  acceptFormats?: string
}>()

const emit = defineEmits<{
  uploadSuccess: [document: any]
  uploadComplete: []
}>()

const fileInputRef = ref<HTMLInputElement | null>(null)
const isDragover = ref(false)
const isUploading = ref(false)
const uploadQueue = ref<UploadItem[]>([])
const uploadTags = ref<string[]>([])
const tagInput = ref('')
const permissionLevel = ref<string>('')
const selectedDepartments = ref<string[]>([])
const selectedAccessRoles = ref<string[]>([])

const isAccessRolesRequired = computed(() => {
  return permissionLevel.value !== '' && permissionLevel.value !== 'PUBLIC' && permissionLevel.value !== 'SECRET'
})

const isDepartmentsRequired = computed(() => {
  return permissionLevel.value !== '' && permissionLevel.value !== 'PUBLIC' && permissionLevel.value !== 'SECRET'
})

const departmentOptions = ref<string[]>([
  '管理层',
  '人力资源部',
  '人力资源部经理',
  '财务部',
  '财务部经理',
  '研发部',
  '研发部经理',
  '数据部',
  '数据部经理',
  '产品部',
  '产品部经理',
  '市场部',
  '市场部经理',
  '销售部',
  '销售部经理',
  '客服部',
  '客服部经理',
  '供应链部',
  '供应链部经理',
  '法务部',
  '法务部经理',
  '信息技术部',
  '信息技术部经理',
  '行政部',
  '行政部经理',
  '运营部',
  '运营部经理'
])

const accessRoleOptions = ref<string[]>([
  'P1',
  'P2',
  'P3',
  'P4',
  '管理员',
  '销售经理',
  '行政经理',
  '财务经理',
  '人力资源经理',
  '研发经理',
  '数据经理',
  '产品经理',
  '市场经理',
  '客服经理',
  '供应链经理',
  '法务经理',
  '信息技术经理',
  '运营经理'
])

const securityLevelOptions = computed(() => [
  { value: 'PUBLIC', label: t('document.securityLevels.public') },
  { value: 'INTERNAL', label: t('document.securityLevels.internal') },
  { value: 'CONFIDENTIAL', label: t('document.securityLevels.confidential') },
  { value: 'SECRET', label: t('document.securityLevels.secret') }
])

const allowedExtensions = ['.pdf', '.doc', '.docx', '.txt', '.md']
const defaultAcceptFormats = '.pdf,.doc,.docx,.txt,.md'

const isFormValid = computed(() => {
  if (uploadTags.value.length === 0) return false
  if (!permissionLevel.value || permissionLevel.value.trim() === '') return false
  if (isDepartmentsRequired.value && selectedDepartments.value.length === 0) return false
  if (isAccessRolesRequired.value && selectedAccessRoles.value.length === 0) return false
  return true
})

const uploadHintText = computed(() => {
  const hints: string[] = []
  if (uploadTags.value.length === 0) hints.push(t('document.tagRequired'))
  if (!permissionLevel.value || permissionLevel.value.trim() === '') hints.push(t('document.securityLevelRequired'))
  if (isDepartmentsRequired.value && selectedDepartments.value.length === 0) hints.push(t('document.departmentRequired'))
  if (isAccessRolesRequired.value && selectedAccessRoles.value.length === 0) hints.push(t('document.accessRolesRequired'))
  return hints.join('、')
})

const handleClick = () => {
  fileInputRef.value?.click()
}

const handleDragOver = () => {
  isDragover.value = true
}

const handleDragLeave = () => {
  isDragover.value = false
}

const handleDrop = (e: DragEvent) => {
  isDragover.value = false
  const files = Array.from(e.dataTransfer?.files || [])
  addFilesToQueue(files)
}

const handleFileChange = (e: Event) => {
  const target = e.target as HTMLInputElement
  const files = Array.from(target.files || [])
  addFilesToQueue(files)
  target.value = ''
}

const addFilesToQueue = (files: File[]) => {
  for (const file of files) {
    const ext = '.' + file.name.split('.').pop()?.toLowerCase()
    if (!allowedExtensions.includes(ext)) {
      ElMessage.warning(t('document.unsupportedFormat', { filename: file.name }))
      continue
    }

    const exists = uploadQueue.value.some(item => 
      item.file.name === file.name && item.file.size === file.size
    )
    if (exists) {
      ElMessage.warning(t('document.fileExists', { filename: file.name }))
      continue
    }

    uploadQueue.value.push({
      id: Date.now().toString() + Math.random().toString(36).substr(2, 9),
      file,
      progress: 0,
      status: 'pending'
    })
  }
}

const removeFromQueue = (id: string) => {
  const index = uploadQueue.value.findIndex(item => item.id === id)
  if (index > -1) {
    uploadQueue.value.splice(index, 1)
  }
}

const addUploadTag = () => {
  const tag = tagInput.value.trim()
  if (tag && !uploadTags.value.includes(tag)) {
    uploadTags.value.push(tag)
    tagInput.value = ''
  }
}

const removeUploadTag = (index: number) => {
  uploadTags.value.splice(index, 1)
}

const startUpload = async () => {
  if (!isFormValid.value) {
    ElMessage.warning(uploadHintText.value)
    return
  }

  const pendingItems = uploadQueue.value.filter(item => item.status === 'pending')
  if (pendingItems.length === 0) {
    ElMessage.warning(t('document.noFilesToUpload'))
    return
  }

  isUploading.value = true

  for (const item of pendingItems) {
    try {
      item.status = 'uploading'
      item.progress = 0

      const result = await documentApi.upload(
        item.file,
        uploadTags.value,
        permissionLevel.value.toLowerCase(),
        selectedDepartments.value.length > 0 ? selectedDepartments.value : null,
        selectedAccessRoles.value.length > 0 ? selectedAccessRoles.value : null,
        (progressEvent) => {
          if (progressEvent.total) {
            item.progress = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          }
        }
      )

      item.status = 'processing'
      item.progress = 50

      await new Promise(resolve => setTimeout(resolve, 500))
      
      item.progress = 80
      
      await new Promise(resolve => setTimeout(resolve, 300))
      
      item.progress = 95
      
      await new Promise(resolve => setTimeout(resolve, 200))
      
      item.status = 'success'
      item.progress = 100
      
      emit('uploadSuccess', result)
      ElMessage.success(t('document.uploadSuccess', { filename: item.file.name }))
    } catch (error: any) {
      item.status = 'error'
      item.progress = 0
      
      const errorMsg = error.response?.data?.detail || error.message || '上传失败'
      const isDuplicate = error.response?.status === 409 || 
                          errorMsg.includes('重复') || 
                          errorMsg.includes('duplicate')
      
      if (isDuplicate) {
        ElMessage.warning(t('document.duplicateDocument', { filename: item.file.name }))
      } else {
        ElMessage.error(t('document.uploadFailed', { filename: item.file.name, error: errorMsg }))
      }
    }
  }

  isUploading.value = false
  emit('uploadComplete')
}

const clearQueue = () => {
  uploadQueue.value = []
}

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

onMounted(async () => {
  try {
    const deptResponse = await documentApi.getDepartments()
    if (deptResponse.departments) {
      departmentOptions.value = deptResponse.departments
    }
  } catch (error) {
    console.error('Failed to load departments:', error)
  }
  
  try {
    const rolesResponse = await documentApi.getAccessRoles()
    if (rolesResponse.access_roles) {
      accessRoleOptions.value = rolesResponse.access_roles
    }
  } catch (error) {
    console.error('Failed to load access roles:', error)
  }
})
</script>

<style scoped lang="scss">
.file-uploader {
  .upload-area {
    border: 2px dashed var(--el-border-color-darker);
    border-radius: 8px;
    padding: 30px;
    height: 167px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    cursor: pointer;
    transition: all 0.3s;
    background-color: var(--el-fill-color-lighter);

    &:hover,
    &.is-dragover {
      border-color: var(--el-color-primary);
      background-color: var(--el-color-primary-light-9);
    }

    .upload-icon {
      font-size: 36px;
      color: var(--el-color-primary);
      margin-bottom: 12px;
    }

    .upload-text {
      font-size: 14px;
      color: var(--el-text-color-regular);
      margin-bottom: 6px;

      .el-link {
        margin-left: 4px;
      }
    }

    .upload-hint {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }

  .form-section {
    margin-top: 20px;
    margin-bottom: 20px;
    padding: 16px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
    background-color: var(--el-fill-color-blank);
    width: 100%;

    .form-row {
      display: flex;
      gap: 20px;
      margin-bottom: 16px;

      &:last-child {
        margin-bottom: 0;
      }
    }

    .form-item {
      flex: 1;

      .form-label {
        font-size: 14px;
        font-weight: 500;
        color: var(--el-text-color-regular);
        margin-bottom: 8px;

        .required-mark {
          color: var(--el-color-danger);
          margin-left: 4px;
        }

        .optional-mark {
          font-size: 12px;
          color: var(--el-text-color-secondary);
          font-weight: normal;
          margin-left: 4px;
        }
      }

      .full-width {
        width: 100%;
      }
    }

    .tag-input-wrapper {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;

      .upload-tag {
        margin-right: 0;
      }

      .tag-input {
        flex: 1;
        min-width: 150px;
      }
    }
  }

  .upload-queue {
    margin-top: 20px;
    max-height: 300px;
    overflow-y: auto;

    .upload-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px;
      border: 1px solid var(--el-border-color-lighter);
      border-radius: 6px;
      margin-bottom: 12px;
      background-color: var(--el-fill-color-blank);

      &:last-child {
        margin-bottom: 0;
      }

      .file-info {
        display: flex;
        align-items: center;
        gap: 8px;
        flex: 1;

        .file-icon {
          font-size: 20px;
          color: var(--el-color-primary);
        }

        .file-name {
          font-size: 14px;
          color: var(--el-text-color-regular);
        }

        .file-size {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }

      .file-progress {
        display: flex;
        align-items: center;
        gap: 12px;
        width: 200px;

        .success-icon {
          color: var(--el-color-success);
          font-size: 24px;
        }

        .error-icon {
          color: var(--el-color-danger);
          font-size: 24px;
        }
      }
    }
  }

  .upload-actions {
    margin-top: 20px;
    display: flex;
    gap: 12px;
    align-items: center;
    flex-wrap: wrap;

    .upload-hint-text {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      color: var(--el-color-warning);
      margin-left: 8px;

      .el-icon {
        font-size: 16px;
      }
    }
  }
}
</style>
