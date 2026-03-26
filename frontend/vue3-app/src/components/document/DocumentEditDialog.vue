<template>
  <el-dialog
    v-model="visible"
    :title="t('document.edit')"
    width="600px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div class="document-edit-dialog">
      <el-form :model="formData" label-width="100px">
        <el-form-item :label="t('document.filename')">
          <el-input :value="currentDocument?.filename" disabled />
        </el-form-item>

        <el-form-item :label="t('document.tags')">
          <div class="tags-edit-wrapper">
            <el-tag
              v-for="(tag, index) in formData.tags"
              :key="index"
              closable
              @close="removeTag(index)"
              class="edit-tag"
            >
              {{ tag }}
            </el-tag>
            <el-input
              v-model="newTagInput"
              :placeholder="t('document.tagPlaceholder')"
              @keyup.enter="addTag"
              class="tag-input"
              size="small"
            >
              <template #append>
                <el-button :icon="Plus" @click="addTag" />
              </template>
            </el-input>
          </div>
        </el-form-item>

        <el-form-item :label="t('document.securityLevel')">
          <el-select v-model="formData.permission_level" class="full-width">
            <el-option
              v-for="item in securityLevelOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item :label="t('document.departments')">
          <span v-if="isDepartmentsRequired" class="required-mark">*</span>
          <span v-else class="optional-mark">({{ t('common.optional') }})</span>
          <el-select
            v-model="formData.departments"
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
        </el-form-item>

        <el-form-item :label="t('document.accessRoles')">
          <span v-if="isAccessRolesRequired" class="required-mark">*</span>
          <span v-else class="optional-mark">({{ t('common.optional') }})</span>
          <el-select
            v-model="formData.access_roles"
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
        </el-form-item>
      </el-form>
    </div>
    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">
          {{ t('common.save') }}
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { documentApi, type DocumentResponse } from '@/api/document'

const { t } = useI18n()

const props = defineProps<{
  modelValue: boolean
  document: DocumentResponse | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'save:success': [document: DocumentResponse]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const currentDocument = ref<DocumentResponse | null>(null)
const formData = ref({
  tags: [] as string[],
  departments: [] as string[],
  access_roles: [] as string[],
  permission_level: ''
})
const newTagInput = ref('')
const saving = ref(false)
const departmentOptions = ref<string[]>([])
const accessRoleOptions = ref<string[]>([])

const securityLevelOptions = computed(() => [
  { value: 'PUBLIC', label: t('document.securityLevels.public') },
  { value: 'INTERNAL', label: t('document.securityLevels.internal') },
  { value: 'CONFIDENTIAL', label: t('document.securityLevels.confidential') },
  { value: 'SECRET', label: t('document.securityLevels.secret') }
])

const isDepartmentsRequired = computed(() => {
  return formData.value.permission_level !== '' &&
         formData.value.permission_level !== 'PUBLIC' &&
         formData.value.permission_level !== 'SECRET'
})

const isAccessRolesRequired = computed(() => {
  return formData.value.permission_level !== '' &&
         formData.value.permission_level !== 'PUBLIC' &&
         formData.value.permission_level !== 'SECRET'
})

watch(() => props.document, (doc) => {
  if (doc) {
    currentDocument.value = doc
    formData.value = {
      tags: [...(doc.tags || [])],
      departments: [...(doc.departments || [])],
      access_roles: [...(doc.access_roles || [])],
      permission_level: doc.permission_level?.toUpperCase() || 'INTERNAL'
    }
  }
}, { immediate: true })

const addTag = () => {
  const tag = newTagInput.value.trim()
  if (tag && !formData.value.tags.includes(tag)) {
    formData.value.tags.push(tag)
    newTagInput.value = ''
  }
}

const removeTag = (index: number) => {
  formData.value.tags.splice(index, 1)
}

const handleSave = async () => {
  if (!currentDocument.value) return

  if (formData.value.tags.length === 0) {
    ElMessage.warning(t('document.tagRequired'))
    return
  }

  if (!formData.value.permission_level) {
    ElMessage.warning(t('document.securityLevelRequired'))
    return
  }

  if (isDepartmentsRequired.value && formData.value.departments.length === 0) {
    ElMessage.warning(t('document.departmentRequired'))
    return
  }

  if (isAccessRolesRequired.value && formData.value.access_roles.length === 0) {
    ElMessage.warning(t('document.accessRolesRequired'))
    return
  }

  saving.value = true
  try {
    const updateData = {
      tags: formData.value.tags,
      departments: formData.value.departments,
      access_roles: formData.value.access_roles,
      permission_level: formData.value.permission_level.toLowerCase()
    }

    const updatedDoc = await documentApi.update(currentDocument.value.id, updateData)
    ElMessage.success(t('common.success'))
    emit('save:success', updatedDoc)
    handleClose()
  } catch (error: any) {
    const errorMsg = error.response?.data?.detail || error.message || '更新失败'
    ElMessage.error(errorMsg)
  } finally {
    saving.value = false
  }
}

const handleClose = () => {
  visible.value = false
  newTagInput.value = ''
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
.document-edit-dialog {
  .tags-edit-wrapper {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    min-height: 40px;

    .edit-tag {
      margin-right: 0;
    }

    .tag-input {
      flex: 1;
      min-width: 150px;
    }
  }

  .full-width {
    width: 100%;
  }
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
