<template>
  <el-card class="document-card" :body-style="{ padding: '16px' }">
    <div class="card-content">
      <div class="file-type-icon">
        <el-icon v-if="isPdf" size="40"><Document /></el-icon>
        <el-icon v-else-if="isWord" size="40"><Files /></el-icon>
        <el-icon v-else-if="isMarkdown" size="40"><Reading /></el-icon>
        <el-icon v-else size="40"><Document /></el-icon>
      </div>
      <div class="file-info">
        <div class="file-name" :title="document.filename">{{ document.filename }}</div>
        <div class="file-meta">
          <span class="file-size">{{ formatFileSize(document.file_size) }}</span>
          <span class="file-chunks">{{ document.chunk_count }} {{ t('document.chunks') }}</span>
        </div>
        <div class="file-tags" v-if="document.tags && document.tags.length > 0">
          <el-tag v-for="(tag, index) in document.tags" :key="index" size="small" class="doc-tag">
            {{ tag }}
          </el-tag>
        </div>
        <div class="file-date">{{ formatDate(document.created_at) }}</div>
      </div>
    </div>
    <div class="card-actions">
      <el-button link type="primary" :icon="View" @click="handlePreview">
        {{ t('document.preview') }}
      </el-button>
      <el-button link type="primary" :icon="Edit" @click="handleEdit">
        {{ t('common.edit') }}
      </el-button>
      <el-button link type="danger" :icon="Delete" @click="handleDelete">
        {{ t('common.delete') }}
      </el-button>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessageBox } from 'element-plus'
import { Document, Files, Reading, View, Delete, Edit } from '@element-plus/icons-vue'
import type { DocumentResponse } from '@/api/document'

const { t } = useI18n()

const props = defineProps<{
  document: DocumentResponse
}>()

const emit = defineEmits<{
  delete: [documentId: string]
  preview: [document: DocumentResponse]
  edit: [document: DocumentResponse]
}>()

const isPdf = computed(() => props.document.filename.toLowerCase().endsWith('.pdf'))
const isWord = computed(() => props.document.filename.toLowerCase().endsWith('.doc') || props.document.filename.toLowerCase().endsWith('.docx'))
const isMarkdown = computed(() => props.document.filename.toLowerCase().endsWith('.md'))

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

const handlePreview = () => {
  emit('preview', props.document)
}

const handleEdit = () => {
  emit('edit', props.document)
}

const handleDelete = async () => {
  try {
    await ElMessageBox.confirm(
      t('document.confirmDelete', { filename: props.document.filename }),
      t('common.confirm'),
      {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      }
    )
    emit('delete', props.document.id)
  } catch {
  }
}
</script>

<style scoped lang="scss">
.document-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  transition: all 0.3s;

  &:hover {
    transform: translateY(-4px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
  }

  .card-content {
    display: flex;
    gap: 12px;
    margin-bottom: 16px;
    flex: 1;

    .file-type-icon {
      flex-shrink: 0;
      color: var(--el-color-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      width: 64px;
      height: 64px;
      background-color: var(--el-color-primary-light-9);
      border-radius: 8px;
    }

    .file-info {
      flex: 1;
      display: flex;
      flex-direction: column;
      overflow: hidden;

      .file-name {
        font-size: 14px;
        font-weight: 500;
        color: var(--el-text-color-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        margin-bottom: 4px;
      }

      .file-meta {
        display: flex;
        gap: 12px;
        margin-bottom: 8px;

        .file-size,
        .file-chunks {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }

      .file-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
        margin-bottom: 4px;

        .doc-tag {
          margin-right: 0;
        }
      }

      .file-date {
        font-size: 12px;
        color: var(--el-text-color-placeholder);
      }
    }
  }

  .card-actions {
    display: flex;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--el-border-color-lighter);
  }
}
</style>
