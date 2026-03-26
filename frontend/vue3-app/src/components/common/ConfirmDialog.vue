<template>
  <el-dialog
    v-model="dialogVisible"
    :title="title"
    :width="width"
    :close-on-click-modal="closeOnClickModal"
    :close-on-press-escape="closeOnPressEscape"
    :show-close="showClose"
    :center="center"
    @closed="handleClosed"
  >
    <div class="confirm-dialog-content">
      <el-icon v-if="showIcon" class="confirm-icon" :class="`icon-${type}`">
        <component :is="iconComponent" />
      </el-icon>
      <div class="confirm-message">
        <slot>
          {{ message }}
        </slot>
      </div>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <el-button v-if="showCancel" @click="handleCancel">
          {{ cancelText }}
        </el-button>
        <el-button type="primary" :loading="confirmLoading" @click="handleConfirm">
          {{ confirmText }}
        </el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  Warning,
  CircleCheck,
  CircleClose,
  InfoFilled,
} from '@element-plus/icons-vue'

interface Props {
  modelValue: boolean
  title?: string
  message?: string
  type?: 'warning' | 'success' | 'error' | 'info'
  confirmText?: string
  cancelText?: string
  width?: string | number
  closeOnClickModal?: boolean
  closeOnPressEscape?: boolean
  showClose?: boolean
  center?: boolean
  showCancel?: boolean
  showIcon?: boolean
  confirmLoading?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '',
  message: '',
  type: 'warning',
  confirmText: '',
  cancelText: '',
  width: '420px',
  closeOnClickModal: false,
  closeOnPressEscape: true,
  showClose: true,
  center: true,
  showCancel: true,
  showIcon: true,
  confirmLoading: false,
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'confirm'): void
  (e: 'cancel'): void
  (e: 'closed'): void
}>()

const { t } = useI18n()

const dialogVisible = ref(props.modelValue)

watch(
  () => props.modelValue,
  (val) => {
    dialogVisible.value = val
  }
)

watch(dialogVisible, (val) => {
  emit('update:modelValue', val)
})

const iconComponent = computed(() => {
  const iconMap: Record<string, any> = {
    warning: Warning,
    success: CircleCheck,
    error: CircleClose,
    info: InfoFilled,
  }
  return iconMap[props.type] || Warning
})

const confirmButtonText = computed(() => 
  props.confirmText || t('common.confirm')
)

const cancelButtonText = computed(() => 
  props.cancelText || t('common.cancel')
)

const dialogTitle = computed(() => 
  props.title || t('common.confirm')
)

const handleConfirm = () => {
  emit('confirm')
}

const handleCancel = () => {
  dialogVisible.value = false
  emit('cancel')
}

const handleClosed = () => {
  emit('closed')
}
</script>

<style scoped lang="scss">
.confirm-dialog-content {
  display: flex;
  align-items: flex-start;
  gap: 15px;

  .confirm-icon {
    font-size: 24px;
    flex-shrink: 0;

    &.icon-warning {
      color: #e6a23c;
    }

    &.icon-success {
      color: #67c23a;
    }

    &.icon-error {
      color: #f56c6c;
    }

    &.icon-info {
      color: #409eff;
    }
  }

  .confirm-message {
    flex: 1;
    font-size: 14px;
    color: var(--text-primary, #303133);
    line-height: 1.6;
  }
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
