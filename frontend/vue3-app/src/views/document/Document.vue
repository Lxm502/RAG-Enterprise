<template>
  <div class="document-container">
    <div class="document-layout">
      <div class="upload-panel">
        <div class="panel-header">
          <el-icon class="header-icon"><Upload /></el-icon>
          <span>{{ t('document.uploadDocument') }}</span>
        </div>
        <div class="panel-content">
          <FileUploader
            :multiple="true"
            @upload-success="handleUploadSuccess"
            @upload-complete="handleUploadComplete"
          />
        </div>
      </div>
      
      <div class="list-panel">
        <div class="panel-header">
          <el-icon class="header-icon"><Files /></el-icon>
          <span>{{ t('document.documentList') }}</span>
        </div>
        <div class="panel-content">
          <DocumentList
            ref="documentListRef"
            @preview="handlePreview"
          />
        </div>
      </div>
    </div>

    <el-dialog
      v-model="previewDialogVisible"
      :title="previewDocument?.filename"
      width="90%"
      :close-on-click-modal="false"
      class="preview-dialog"
      top="5vh"
    >
      <div class="preview-content">
        <div v-if="previewLoading" class="loading-container">
          <el-loading-spinner />
        </div>
        <div v-else-if="previewError" class="error-container">
          <el-empty :description="previewError" />
        </div>
        <div v-else class="text-preview">
          <el-input
            v-model="previewContent"
            type="textarea"
            :rows="30"
            readonly
            class="preview-textarea"
          />
        </div>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="previewDialogVisible = false">{{ t('common.close') }}</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'

import { Upload, Files } from '@element-plus/icons-vue'
import FileUploader from '@/components/document/FileUploader.vue'
import DocumentList from '@/components/document/DocumentList.vue'
import { documentApi, type DocumentResponse } from '@/api/document'

const { t } = useI18n()

const documentListRef = ref<InstanceType<typeof DocumentList> | null>(null)
const previewDialogVisible = ref(false)
const previewDocument = ref<DocumentResponse | null>(null)
const previewContent = ref('')
const previewLoading = ref(false)
const previewError = ref('')

const loadPreviewContent = async () => {
  if (!previewDocument.value) return
  
  previewLoading.value = true
  previewError.value = ''
  previewContent.value = ''
  
  try {
    const result = await documentApi.getContent(previewDocument.value.id)
    previewContent.value = result.content
  } catch (error: any) {
    previewError.value = error.response?.data?.detail || error.message || '加载文档内容失败'
  } finally {
    previewLoading.value = false
  }
}

watch(previewDialogVisible, (visible) => {
  if (visible) {
    loadPreviewContent()
  } else {
    previewContent.value = ''
    previewError.value = ''
  }
})

const handleUploadSuccess = (_document: DocumentResponse) => {
  documentListRef.value?.loadDocuments()
}

const handleUploadComplete = () => {
}

const handlePreview = (document: DocumentResponse) => {
  previewDocument.value = document
  previewDialogVisible.value = true
}
</script>

<style scoped lang="scss">
.document-container {
  height: 100%;
  padding: 16px;
  
  .document-layout {
    display: flex;
    gap: 16px;
    height: calc(100vh - 120px);
  }
  
  .upload-panel,
  .list-panel {
    flex: 1;
    background: var(--el-bg-color);
    border-radius: 8px;
    border: 1px solid var(--el-border-color-lighter);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    
    .panel-header {
      padding: 16px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      
      .header-icon {
        color: var(--el-color-primary);
        font-size: 18px;
      }
    }
    
    .panel-content {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      
      &::-webkit-scrollbar {
        width: 4px;
      }
      
      &::-webkit-scrollbar-thumb {
        background: var(--el-border-color);
        border-radius: 2px;
      }
    }
  }
  
  .preview-dialog {
    :deep(.el-dialog) {
      height: 90vh;
      display: flex;
      flex-direction: column;
      margin-top: 5vh !important;
    }

    :deep(.el-dialog__body) {
      flex: 1;
      overflow: hidden;
      padding: 20px;
    }

    .preview-content {
      height: 100%;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
    }

    .text-preview {
      width: 100%;
      height: 100%;
      flex: 1;
      display: flex;

      .preview-textarea {
        width: 100%;
        height: 100% !important;
        flex: 1;

        :deep(.el-textarea__inner) {
          height: 100% !important;
          resize: none;
        }
      }
    }
  }
}
</style>
