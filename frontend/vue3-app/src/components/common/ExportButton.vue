<template>
  <div class="export-button-wrapper">
    <el-dropdown
      @command="handleCommand"
      :disabled="disabled || isExporting"
    >
      <el-button
        type="primary"
        :icon="Download"
        :loading="isExporting"
        :disabled="disabled"
      >
        {{ buttonText }}
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="excel" :disabled="!showExcel">
            <el-icon><Document /></el-icon>
            {{ excelText }}
          </el-dropdown-item>
          <el-dropdown-item command="pdf" :disabled="!showPdf">
            <el-icon><Files /></el-icon>
            {{ pdfText }}
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>

    <el-dialog
      v-model="progressDialogVisible"
      :title="t('export.exporting')"
      width="400px"
      :close-on-click-modal="false"
      :close-on-press-escape="false"
      :show-close="false"
    >
      <div class="progress-content">
        <el-progress
          :percentage="progress"
          :status="progressStatus"
          :stroke-width="20"
        />
        <p class="progress-message">{{ progressMessage }}</p>
      </div>
      <template #footer>
        <el-button
          v-if="progressStatus === 'success' || progressStatus === 'exception'"
          @click="progressDialogVisible = false"
        >
          {{ t('common.close') }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Download, Document, Files } from '@element-plus/icons-vue'
import { ExportService, type ExportProgress } from '@/utils/export'

const { t } = useI18n()

const props = withDefaults(defineProps<{
  buttonText?: string
  excelText?: string
  pdfText?: string
  showExcel?: boolean
  showPdf?: boolean
  disabled?: boolean
  onExportExcel?: () => Promise<void>
  onExportPdf?: () => Promise<void>
}>(), {
  buttonText: '',
  excelText: '',
  pdfText: '',
  showExcel: true,
  showPdf: true,
  disabled: false
})

const emit = defineEmits<{
  (e: 'export-excel'): void
  (e: 'export-pdf'): void
}>()

const progressDialogVisible = ref(false)
const currentProgress = ref<ExportProgress>({
  type: 'excel',
  status: 'idle',
  progress: 0,
  message: ''
})

const isExporting = computed(() => currentProgress.value.status === 'exporting')
const progress = computed(() => currentProgress.value.progress)
const progressMessage = computed(() => currentProgress.value.message)
const progressStatus = computed(() => {
  if (currentProgress.value.status === 'completed') return 'success'
  if (currentProgress.value.status === 'error') return 'exception'
  return undefined
})

const handleCommand = async (command: string) => {
  currentProgress.value = {
    type: command as 'excel' | 'pdf',
    status: 'exporting',
    progress: 0,
    message: t('export.preparing')
  }
  progressDialogVisible.value = true

  ExportService.setProgressHandler((progress) => {
    currentProgress.value = progress
  })

  try {
    if (command === 'excel') {
      if (props.onExportExcel) {
        await props.onExportExcel()
      } else {
        emit('export-excel')
      }
    } else if (command === 'pdf') {
      if (props.onExportPdf) {
        await props.onExportPdf()
      } else {
        emit('export-pdf')
      }
    }
  } catch (error) {
    currentProgress.value = {
      ...currentProgress.value,
      status: 'error',
      progress: 0,
      message: t('export.error')
    }
  }
}

watch(currentProgress, (newValue) => {
  if (newValue.status === 'completed' || newValue.status === 'error') {
    setTimeout(() => {
      if (newValue.status === 'completed') {
        progressDialogVisible.value = false
      }
    }, 1500)
  }
})
</script>

<style scoped lang="scss">
.export-button-wrapper {
  .progress-content {
    padding: 20px 0;
    
    .progress-message {
      margin-top: 16px;
      text-align: center;
      color: var(--el-text-color-regular);
      font-size: 14px;
    }
  }
}
</style>
