<template>
  <div class="user-management-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>{{ t('userManagement.title') }}</span>
          <el-button type="primary" @click="handleAddUser">
            <el-icon><Plus /></el-icon>
            {{ t('userManagement.addUser') }}
          </el-button>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          v-model="searchQuery"
          :placeholder="t('userManagement.searchPlaceholder')"
          clearable
          @input="handleSearch"
          style="width: 400px"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
      </div>

      <el-table
        v-loading="loading"
        :data="filteredUsers"
        style="width: 100%"
      >
        <el-table-column :label="t('userManagement.fullName')" min-width="120">
          <template #default="{ row }">
            <div class="user-info">
              <el-avatar :size="32" :src="row.avatar_url">{{ row.username[0]?.toUpperCase() }}</el-avatar>
              <span class="username">{{ row.username }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column :prop="t('userManagement.email')" label="邮箱" min-width="180" />
        <el-table-column :prop="t('userManagement.department')" label="部门" min-width="120">
          <template #default="{ row }">
            {{ row.department || '-' }}
          </template>
        </el-table-column>
        <el-table-column :prop="t('userManagement.permissionLevel')" label="权限级别" min-width="140">
          <template #default="{ row }">
            <el-tag :type="getPermissionTagType(row.permission_level)">
              {{ getPermissionLevelLabel(row.permission_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column :prop="t('userManagement.status')" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? t('userManagement.active') : t('userManagement.inactive') }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column :prop="t('userManagement.lastLogin')" label="最后登录" width="180">
          <template #default="{ row }">
            {{ row.last_login_at ? formatDate(row.last_login_at) : '-' }}
          </template>
        </el-table-column>
        <el-table-column :label="t('userManagement.actions')" fixed="right" width="100" align="right">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button link type="primary" @click="handleEdit(row)">
                {{ t('userManagement.edit') }}
              </el-button>
              <el-button link type="danger" @click="handleDelete(row)">
                {{ t('userManagement.delete') }}
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadUsers"
          @current-change="loadUsers"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="userDialogVisible"
      :title="isEdit ? t('userManagement.edit') : t('userManagement.addUser')"
      width="600px"
      @close="resetUserForm"
    >
      <el-form
        ref="userFormRef"
        :model="userForm"
        :rules="userFormRules"
        label-width="140px"
      >
        <el-form-item :label="t('userManagement.userForm.username')" prop="username">
          <el-input 
            v-model="userForm.username" 
            :disabled="isEdit" 
            :placeholder="t('userManagement.userForm.usernamePlaceholder')"
          />
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.email')" prop="email">
          <el-input v-model="userForm.email" type="email" />
        </el-form-item>
        <el-form-item v-if="!isEdit" :label="t('userManagement.userForm.password')" prop="password">
          <el-input v-model="userForm.password" type="password" show-password />
        </el-form-item>
        <el-form-item v-if="!isEdit" :label="t('userManagement.userForm.confirmPassword')" prop="confirmPassword">
          <el-input v-model="userForm.confirmPassword" type="password" show-password />
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.department')" prop="department">
          <el-select
            v-model="userForm.department"
            filterable
            allow-create
            default-first-option
            :placeholder="t('userManagement.userForm.selectDepartment')"
            style="width: 100%"
          >
            <el-option
              v-for="dept in departments"
              :key="dept"
              :label="dept"
              :value="dept"
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.permissionLevel')" prop="permission_level">
          <el-select v-model="userForm.permission_level" placeholder="选择权限级别" style="width: 100%">
            <el-option
              v-for="level in permissionLevels"
              :key="level"
              :label="getPermissionLevelLabel(level)"
              :value="level"
            />
          </el-select>
        </el-form-item>
        <el-form-item v-if="isEdit" :label="t('userManagement.resetPassword')" prop="reset_password">
          <el-input v-model="userForm.new_password" type="password" show-password :placeholder="t('userManagement.userForm.passwordPlaceholder')" />
        </el-form-item>
        <el-form-item v-if="isEdit" :label="t('userManagement.userForm.confirmPassword')" prop="confirm_password_reset">
          <el-input v-model="userForm.confirm_password_reset" type="password" show-password :placeholder="t('userManagement.userForm.confirmPasswordPlaceholder')" />
        </el-form-item>
        <el-form-item v-if="isEdit" :label="t('userManagement.userForm.isActive')" prop="is_active">
          <el-switch v-model="userForm.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="userDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" @click="handleSaveUser">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="permissionDialogVisible"
      :title="t('userManagement.permission')"
      width="500px"
    >
      <el-form :model="permissionForm" label-width="120px">
        <el-form-item :label="t('userManagement.username')">
          <span>{{ selectedUser?.username }}</span>
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.permissionLevel')" prop="permission_level">
          <el-select v-model="permissionForm.permission_level" placeholder="选择权限级别" style="width: 100%">
            <el-option
              v-for="level in permissionLevels"
              :key="level"
              :label="getPermissionLevelLabel(level)"
              :value="level"
              :disabled="!canSetPermissionLevel(level)"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="permissionDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" @click="handleSavePermission">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="passwordDialogVisible"
      :title="t('userManagement.resetPassword')"
      width="500px"
    >
      <el-form
        ref="passwordFormRef"
        :model="passwordForm"
        :rules="passwordFormRules"
        label-width="120px"
      >
        <el-form-item :label="t('userManagement.username')">
          <span>{{ selectedUser?.username }}</span>
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.password')" prop="new_password">
          <el-input v-model="passwordForm.new_password" type="password" show-password />
        </el-form-item>
        <el-form-item :label="t('userManagement.userForm.confirmPassword')" prop="confirmPassword">
          <el-input v-model="passwordForm.confirmPassword" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" @click="handleSavePassword">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { usersApi, type UserResponse, type UserUpdate, type UserCreate } from '@/api/users'

const { t } = useI18n()
const authStore = useAuthStore()

const loading = ref(false)
const users = ref<UserResponse[]>([])
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

const userDialogVisible = ref(false)
const permissionDialogVisible = ref(false)
const passwordDialogVisible = ref(false)

const isEdit = ref(false)
const selectedUser = ref<UserResponse | null>(null)

const userFormRef = ref<FormInstance>()
const passwordFormRef = ref<FormInstance>()

const userForm = ref({
  id: 0,
  username: '',
  email: '',
  password: '',
  confirmPassword: '',
  department: '',
  permission_level: 'P1',
  is_active: true,
  new_password: '',
  confirm_password_reset: ''
})

const permissionForm = ref({
  permission_level: 'P1'
})

const passwordForm = ref({
  new_password: '',
  confirmPassword: ''
})

const permissionLevels = ['P1', 'P2', 'P3', 'P4', 'Admin', 'SuperAdmin']

const departments = [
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
]

const validatePassword = (rule: any, value: any, callback: any) => {
  const regex = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{6,}$/
  if (!value) {
    callback(new Error(t('userManagement.userForm.passwordRequired')))
  } else if (!regex.test(value)) {
    callback(new Error(t('userManagement.userForm.passwordRequirements')))
  } else {
    callback()
  }
}

const validateConfirmPassword = (rule: any, value: any, callback: any) => {
  if (!value) {
    callback(new Error(t('userManagement.userForm.passwordRequired')))
  } else if (value !== userForm.value.password) {
    callback(new Error(t('userManagement.userForm.passwordMismatch')))
  } else {
    callback()
  }
}

const validateConfirmPasswordReset = (rule: any, value: any, callback: any) => {
  if (!value) {
    callback(new Error(t('userManagement.userForm.passwordRequired')))
  } else if (value !== passwordForm.value.new_password) {
    callback(new Error(t('userManagement.userForm.passwordMismatch')))
  } else {
    callback()
  }
}

const userFormRules = computed<FormRules>(() => ({
  username: [
    { required: true, message: t('userManagement.userForm.usernameRequired'), trigger: 'blur' },
    { min: 2, max: 50, message: t('userManagement.userForm.usernameTooShort'), trigger: 'blur' }
  ],
  email: [
    { required: true, message: t('userManagement.userForm.emailRequired'), trigger: 'blur' },
    { type: 'email', message: t('userManagement.userForm.emailInvalid'), trigger: 'blur' }
  ],
  password: isEdit.value ? [] : [
    { required: true, validator: validatePassword, trigger: 'blur' }
  ],
  confirmPassword: isEdit.value ? [] : [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' }
  ]
}))

const passwordFormRules = computed<FormRules>(() => ({
  new_password: [
    { required: true, validator: validatePassword, trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPasswordReset, trigger: 'blur' }
  ]
}))

const filteredUsers = computed(() => {
  if (!searchQuery.value) return users.value
  const query = searchQuery.value.toLowerCase()
  return users.value.filter(user =>
    user.username.toLowerCase().includes(query) ||
    user.email.toLowerCase().includes(query) ||
    (user.full_name && user.full_name.toLowerCase().includes(query))
  )
})

const loadUsers = async () => {
  loading.value = true
  try {
    const skip = (currentPage.value - 1) * pageSize.value
    const response = await usersApi.getUsers({ skip, limit: pageSize.value })
    users.value = response.users
    total.value = response.total
  } catch (error) {
    ElMessage.error(t('userManagement.loadFailed'))
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  currentPage.value = 1
}

const getPermissionLevelLabel = (level: string) => {
  const key = `userManagement.permissionLevels.${level}` as any
  return t(key)
}

const getPermissionTagType = (level: string) => {
  const typeMap: Record<string, any> = {
    'P1': 'info',
    'P2': '',
    'P3': 'warning',
    'P4': 'primary',
    'Admin': 'danger',
    'SuperAdmin': 'danger'
  }
  return typeMap[level] || ''
}

const canSetPermissionLevel = (level: string) => {
  if (authStore.isSuperAdmin) return true
  if (authStore.isAdmin) {
    return !['Admin', 'SuperAdmin'].includes(level)
  }
  return false
}

const handleAddUser = () => {
  isEdit.value = false
  resetUserForm()
  userDialogVisible.value = true
}

const handleEdit = (user: UserResponse) => {
  isEdit.value = true
  selectedUser.value = user
  userForm.value = {
    id: user.id,
    username: user.username,
    email: user.email,
    password: '',
    confirmPassword: '',
    department: user.department || '',
    permission_level: user.permission_level,
    is_active: user.is_active,
    new_password: '',
    confirm_password_reset: ''
  }
  userDialogVisible.value = true
}

const handleEditPermission = (user: UserResponse) => {
  selectedUser.value = user
  permissionForm.value.permission_level = user.permission_level
  permissionDialogVisible.value = true
}

const handleResetPassword = (user: UserResponse) => {
  selectedUser.value = user
  passwordForm.value = { new_password: '', confirmPassword: '' }
  passwordDialogVisible.value = true
}

const handleDelete = async (user: UserResponse) => {
  try {
    await ElMessageBox.confirm(
      t('userManagement.confirmDelete', { username: user.username }),
      t('common.confirm'),
      {
        confirmButtonText: t('common.delete'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      }
    )
    await usersApi.deleteUser(user.id)
    ElMessage.success(t('userManagement.deleteSuccess'))
    loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(t('userManagement.deleteFailed'))
    }
  }
}

const handleSaveUser = async () => {
  if (!userFormRef.value) return
  await userFormRef.value.validate(async (valid) => {
    if (valid) {
      try {
        if (isEdit.value) {
          const updateData: UserUpdate = {
            email: userForm.value.email,
            full_name: userForm.value.full_name || undefined,
            department: userForm.value.department || undefined,
            is_active: userForm.value.is_active
          }
          await usersApi.updateUser(userForm.value.id, updateData)
          await usersApi.updateUserPermission(userForm.value.id, {
            permission_level: userForm.value.permission_level
          })
          if (userForm.value.new_password) {
            if (userForm.value.new_password !== userForm.value.confirm_password_reset) {
              ElMessage.error(t('userManagement.userForm.passwordMismatch'))
              return
            }
            await usersApi.updateUserPassword(userForm.value.id, {
              new_password: userForm.value.new_password
            })
          }
          ElMessage.success(t('userManagement.updateSuccess'))
        } else {
          const createData: UserCreate = {
            username: userForm.value.username,
            email: userForm.value.email,
            password: userForm.value.password,
            department: userForm.value.department || undefined,
            permission_level: userForm.value.permission_level
          }
          await usersApi.createUser(createData)
          ElMessage.success(t('userManagement.createSuccess'))
        }
        userDialogVisible.value = false
        loadUsers()
      } catch (error) {
        ElMessage.error(isEdit.value ? t('userManagement.updateFailed') : t('userManagement.createFailed'))
      }
    }
  })
}

const handleSavePermission = async () => {
  if (!selectedUser.value) return
  try {
    await usersApi.updateUserPermission(selectedUser.value.id, {
      permission_level: permissionForm.value.permission_level
    })
    ElMessage.success(t('userManagement.permissionUpdateSuccess'))
    permissionDialogVisible.value = false
    loadUsers()
  } catch (error) {
    ElMessage.error(t('userManagement.permissionUpdateFailed'))
  }
}

const handleSavePassword = async () => {
  if (!passwordFormRef.value || !selectedUser.value) return
  await passwordFormRef.value.validate(async (valid) => {
    if (valid) {
      try {
        await usersApi.updateUserPassword(selectedUser.value.id, {
          new_password: passwordForm.value.new_password
        })
        ElMessage.success(t('userManagement.passwordResetSuccess'))
        passwordDialogVisible.value = false
      } catch (error) {
        ElMessage.error(t('userManagement.passwordResetFailed'))
      }
    }
  })
}

const resetUserForm = () => {
  userForm.value = {
    id: 0,
    username: '',
    email: '',
    password: '',
    confirmPassword: '',
    department: '',
    permission_level: 'P1',
    is_active: true,
    new_password: '',
    confirm_password_reset: ''
  }
  userFormRef.value?.resetFields()
}

const formatDate = (dateString: string) => {
  return new Date(dateString).toLocaleString()
}

onMounted(() => {
  loadUsers()
})
</script>

<style scoped lang="scss">
.user-management-container {
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.toolbar {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;

  .username {
    font-weight: 500;
  }
}

.action-buttons {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

:deep(.el-table__row) {
  &.current-row {
    background-color: transparent !important;
    
    > td.el-table__cell {
      background-color: transparent !important;
    }
  }
}

:deep(.el-table) {
  .el-table__body-wrapper {
    .el-table__row {
      &:hover {
        > td.el-table__cell {
          background-color: var(--el-table-row-hover-bg-color) !important;
        }
      }
    }
  }
}
</style>
