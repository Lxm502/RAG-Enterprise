<template>
  <div class="document-list">
    <div class="search-section">
      <el-form :model="searchForm" inline class="search-form">
        <el-form-item :label="t('document.keyword')">
          <el-input 
            v-model="searchForm.keyword" 
            :placeholder="t('document.searchHint')"
            clearable
            style="width: 200px"
          />
        </el-form-item>
        <el-form-item :label="t('document.tags')">
          <el-select 
            v-model="searchForm.tags" 
            multiple 
            clearable
            filterable
            allow-create
            default-first-option
            collapse-tags
            collapse-tags-tooltip
            :placeholder="t('document.selectTags')"
            style="width: 250px"
          >
            <el-option 
              v-for="tag in tagOptions" 
              :key="tag" 
              :label="tag" 
              :value="tag" 
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">{{ t('common.search') }}</el-button>
          <el-button @click="handleReset">{{ t('common.reset') }}</el-button>
        </el-form-item>
      </el-form>
    </div>

    <div v-if="hasSearched" class="search-results">
      <div class="list-header">
        <div class="header-actions">
          <ExportButton
            :buttonText="t('export.export')"
            :excelText="t('export.exportExcel')"
            :show-pdf="false"
            :disabled="documents.length === 0"
            :on-export-excel="handleExportDocumentsToExcel"
          />
          <div class="view-toggle">
            <el-radio-group v-model="viewMode" size="small">
              <el-radio-button value="grid">
                <el-icon><Grid /></el-icon>
              </el-radio-button>
              <el-radio-button value="list">
                <el-icon><List /></el-icon>
              </el-radio-button>
            </el-radio-group>
          </div>
        </div>
      </div>

      <div v-if="loading" class="loading-container">
        <el-loading-spinner />
      </div>

      <div v-else-if="documents.length === 0" class="empty-container">
        <el-empty :description="t('document.noDocuments')" />
      </div>

      <div v-else-if="viewMode === 'grid'" class="grid-view">
        <div v-for="doc in documents" :key="doc.id" class="grid-item">
          <DocumentCard
            :document="doc"
            @delete="handleDelete"
            @preview="handlePreview"
            @edit="handleEdit"
          />
        </div>
      </div>

      <el-table v-else :data="documents" class="list-view" stripe>
        <el-table-column :label="t('document.filename')" prop="filename" min-width="200">
          <template #default="{ row }">
            <div class="filename-cell">
              <el-icon v-if="row.filename.toLowerCase().endsWith('.pdf')" class="file-icon"><Document /></el-icon>
              <el-icon v-else-if="row.filename.toLowerCase().endsWith('.doc') || row.filename.toLowerCase().endsWith('.docx')" class="file-icon"><Files /></el-icon>
              <el-icon v-else-if="row.filename.toLowerCase().endsWith('.md')" class="file-icon"><Reading /></el-icon>
              <el-icon v-else class="file-icon"><Document /></el-icon>
              <span class="filename">{{ row.filename }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('document.tags')" prop="tags" min-width="200">
          <template #default="{ row }">
            <div class="tags-cell">
              <el-tag
                v-for="(tag, index) in (row.tags || [])"
                :key="index"
                size="small"
                class="table-tag"
              >
                {{ tag }}
              </el-tag>
              <span v-if="!row.tags || row.tags.length === 0" class="no-tags">
                {{ t('document.noTags') }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('document.size')" prop="file_size" width="120">
          <template #default="{ row }">
            {{ formatFileSize(row.file_size) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('document.uploadTime')" prop="created_at" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('common.operation')" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="handlePreview(row)">
              {{ t('document.preview') }}
            </el-button>
            <el-button link type="primary" size="small" @click="handleEdit(row)">
              {{ t('common.edit') }}
            </el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">
              {{ t('common.delete') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-else class="search-hint-container">
      <el-empty :description="t('document.searchHint')" />
    </div>

    <DocumentEditDialog
      v-model="documentEditDialogVisible"
      :document="currentEditDocument"
      @save:success="handleDocumentSaved"
    />

    <el-dialog v-model="confidentialDeleteDialogVisible" title="确认删除" width="400px">
      <div class="confirm-content">
        <el-icon class="warning-icon"><Warning /></el-icon>
        <p>{{ t('document.confidentialDeleteConfirm') }}</p>
      </div>
      <template #footer>
        <el-button @click="confidentialDeleteDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="danger" @click="confirmConfidentialDelete">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="secretDeleteDialogVisible" title="确认删除绝密文档" width="400px">
      <div class="confirm-content">
        <el-icon class="warning-icon"><Warning /></el-icon>
        <p>{{ t('document.secretDeleteConfirm') }}</p>
        <p style="color: #E6A23C; font-size: 13px;">此操作不可撤销！</p>
      </div>
      <template #footer>
        <el-button @click="secretDeleteDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="danger" @click="confirmSecretDelete">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Grid, List, Document, Files, Reading, Warning } from '@element-plus/icons-vue'
import { documentApi, type DocumentResponse } from '@/api/document'
import { ExportService, type DocumentExport } from '@/utils/export'
import { ExportButton } from '@/components/common'
import DocumentCard from './DocumentCard.vue'
import DocumentEditDialog from './DocumentEditDialog.vue'

const { t } = useI18n()

const emit = defineEmits<{
  preview: [document: DocumentResponse]
}>()

const documents = ref<DocumentResponse[]>([])
const loading = ref(false)
const hasSearched = ref(false)
const viewMode = ref<'grid' | 'list'>('grid')
const documentEditDialogVisible = ref(false)
const currentEditDocument = ref<DocumentResponse | null>(null)
const confidentialDeleteDialogVisible = ref(false)
const secretDeleteDialogVisible = ref(false)
const pendingDeleteDocument = ref<DocumentResponse | null>(null)

const searchForm = ref({
  keyword: '',
  tags: [] as string[]
})

const tagOptions = ref<string[]>([])

const handleSearch = async () => {
  loading.value = true
  hasSearched.value = true
  
  try {
    const response = await documentApi.search({
      query: searchForm.value.keyword || undefined,
      tags: searchForm.value.tags.length > 0 ? searchForm.value.tags : undefined
    })
    documents.value = response.documents
  } catch (error) {
    ElMessage.error(t('document.loadFailed'))
  } finally {
    loading.value = false
  }
}

const handleReset = () => {
  searchForm.value = {
    keyword: '',
    tags: []
  }
  documents.value = []
  hasSearched.value = false
}

const handleDelete = async (documentId: string) => {
  // 根据 ID 查找完整的文档对象
  const document = documents.value.find(doc => doc.id === documentId)
  if (!document) {
    ElMessage.error(t('document.notFound'))
    return
  }
  
  pendingDeleteDocument.value = document
  
  const permLevel = document.permission_level.toUpperCase()
  if (permLevel === 'CONFIDENTIAL') {
    confidentialDeleteDialogVisible.value = true
    return
  }
  
  if (permLevel === 'SECRET') {
    secretDeleteDialogVisible.value = true
    return
  }
  
  try {
    await documentApi.delete(document.id)
    ElMessage.success(t('document.deleteSuccess'))
    await handleSearch()
  } catch (error: any) {
    const errorMsg = error.response?.data?.detail || error.message || '删除失败'
    ElMessage.error(errorMsg)
  }
}

const confirmConfidentialDelete = async () => {
  if (!pendingDeleteDocument.value) return

  try {
    await documentApi.delete(pendingDeleteDocument.value.id, true)
    ElMessage.success(t('document.deleteSuccess'))
    confidentialDeleteDialogVisible.value = false
    await handleSearch()
  } catch (error: any) {
    const errorMsg = error.response?.data?.detail || error.message || '删除失败'
    ElMessage.error(errorMsg)
  }
}

const confirmSecretDelete = async () => {
  if (!pendingDeleteDocument.value) return

  try {
    await documentApi.delete(pendingDeleteDocument.value.id, true)
    ElMessage.success(t('document.deleteSuccess'))
    secretDeleteDialogVisible.value = false
    await handleSearch()
  } catch (error: any) {
    const errorMsg = error.response?.data?.detail || error.message || '删除失败'
    ElMessage.error(errorMsg)
  }
}

const handlePreview = (document: DocumentResponse) => {
  emit('preview', document)
}

const handleEdit = (document: DocumentResponse) => {
  currentEditDocument.value = document
  documentEditDialogVisible.value = true
}

const handleDocumentSaved = (updatedDocument: DocumentResponse) => {
  const index = documents.value.findIndex(doc => doc.id === updatedDocument.id)
  if (index !== -1) {
    documents.value[index] = updatedDocument
  }
}

const handleExportDocumentsToExcel = async () => {
  const exportDocs: DocumentExport[] = documents.value.map(doc => ({
    id: doc.id,
    filename: doc.filename,
    file_size: doc.file_size,
    chunk_count: doc.chunk_count,
    created_at: doc.created_at
  }))
  await ExportService.exportDocumentsToExcel(exportDocs, '文档列表')
}

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatDate = (dateStr: string): string => {
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const getSecurityLevelType = (level: string): string => {
  const levelUpper = level.toUpperCase()
  const types: Record<string, string> = {
    'PUBLIC': 'success',
    'INTERNAL': 'info',
    'CONFIDENTIAL': 'warning',
    'SECRET': 'danger'
  }
  return types[levelUpper] || 'info'
}

const getSecurityLevelLabel = (level: string): string => {
  const levelUpper = level.toUpperCase()
  const labels: Record<string, string> = {
    'PUBLIC': '公开',
    'INTERNAL': '内部',
    'CONFIDENTIAL': '机密',
    'SECRET': '绝密'
  }
  return labels[levelUpper] || level
}

onMounted(async () => {
  try {
    const tagsResponse = await documentApi.getTags()
    if (tagsResponse.tags) {
      tagOptions.value = tagsResponse.tags
    }
  } catch (error) {
    console.error('Failed to load tags:', error)
  }
})

const loadDocuments = handleSearch

defineExpose({
  handleSearch,
  loadDocuments
})
</script>

<style scoped lang="scss">
.document-list {
  .search-section {
    margin-bottom: 20px;
    padding: 16px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
    background-color: var(--el-fill-color-blank);

    .search-form {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: flex-end;

      .el-form-item {
        margin-bottom: 0;
        margin-right: 12px;
      }
    }
  }

  .search-hint-container {
    padding: 60px 0;
  }

  .list-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
    gap: 16px;

    .header-actions {
      display: flex;
      align-items: center;
      gap: 12px;
    }
  }

  .loading-container,
  .empty-container {
    padding: 60px 0;
  }

  .grid-view {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 20px;
  }

  .list-view {
    .filename-cell {
      display: flex;
      align-items: center;
      gap: 8px;

      .file-icon {
        color: var(--el-color-primary);
        font-size: 18px;
      }

      .filename {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }

    .tags-cell {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;

      .table-tag {
        margin-right: 0;
      }

      .no-tags {
        font-size: 12px;
        color: var(--el-text-color-placeholder);
      }
    }
  }

  .confirm-content {
    text-align: center;
    padding: 20px 0;

    .warning-icon {
      font-size: 48px;
      color: var(--el-color-warning);
      margin-bottom: 16px;
    }

    p {
      font-size: 14px;
      color: var(--el-text-color-regular);
      margin: 8px 0;
    }
  }
}
</style>
