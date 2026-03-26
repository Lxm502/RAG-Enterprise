<template>
  <div class="chat-box">
    <div class="chat-header">
      <div class="header-title">
        <el-icon class="title-icon"><ChatDotRound /></el-icon>
        <span>{{ t('chat.title') }}</span>
      </div>
      <div class="header-actions">
        <ExportButton
          :buttonText="t('export.export')"
          :excelText="t('export.exportExcel')"
          :pdfText="t('export.exportPDF')"
          :disabled="messages.length === 0"
          :on-export-excel="handleExportChatToExcel"
          :on-export-pdf="handleExportChatToPDF"
        />
        <el-button
          type="danger"
          :icon="Delete"
          circle
          size="small"
          class="clear-btn"
          @click="handleClearConversation"
          :disabled="messages.length === 0 || isStreaming"
        />
      </div>
    </div>
    <div class="chat-content">
      <MessageList :messages="messages" />
    </div>
    <div class="chat-input-area">
      <InputBox 
        :loading="isLoading"
        :disabled="isStreaming"
        @send="handleSendMessage"
      />
    </div>
    <el-alert
      v-if="error"
      :title="t('chat.error')"
      type="error"
      :description="error"
      show-icon
      :closable="true"
      @close="error = null"
      class="error-alert"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ChatDotRound, Delete } from '@element-plus/icons-vue'
import { useChatStore } from '@/stores/chat'
import { ExportService, type ChatMessageExport } from '@/utils/export'
import MessageList from './MessageList.vue'
import InputBox from './InputBox.vue'
import { ExportButton } from '@/components/common'

const { t } = useI18n()
const chatStore = useChatStore()

const messages = computed(() => chatStore.messages)
const isLoading = computed(() => chatStore.isLoading)
const isStreaming = computed(() => chatStore.isStreaming)
const error = computed(() => chatStore.error)

const handleSendMessage = async (message: string) => {
  await chatStore.sendMessage(message)
}

const handleClearConversation = async () => {
  try {
    await ElMessageBox.confirm(
      t('chat.clearConfirm'),
      t('chat.clearTitle'),
      {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      }
    )
    await chatStore.clearConversation()
    ElMessage.success(t('chat.clearSuccess'))
  } catch {
  }
}

const handleExportChatToExcel = async () => {
  const exportMessages: ChatMessageExport[] = messages.value.map(msg => ({
    role: msg.role,
    content: msg.content,
    timestamp: new Date().toLocaleString('zh-CN')
  }))
  await ExportService.exportChatToExcel(exportMessages, '对话记录')
}

const handleExportChatToPDF = async () => {
  const exportMessages: ChatMessageExport[] = messages.value.map(msg => ({
    role: msg.role,
    content: msg.content,
    timestamp: new Date().toLocaleString('zh-CN')
  }))
  await ExportService.exportChatToPDF(exportMessages, '对话记录')
}
</script>

<style scoped lang="scss">
.chat-box {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--el-bg-color);
  position: relative;
  border-radius: 8px;
  overflow: hidden;

  .chat-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 16px 20px;
    border-bottom: 1px solid var(--el-border-color-lighter);
    background: var(--el-bg-color);

    .header-title {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);

      .title-icon {
        color: var(--el-color-primary);
        font-size: 20px;
      }
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
      
      .clear-btn {
        width: 32px;
        height: 32px;
      }
    }
  }

  .chat-content {
    flex: 1;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }

  .chat-input-area {
    flex-shrink: 0;
    border-top: 1px solid var(--el-border-color-lighter);
  }

  .error-alert {
    position: absolute;
    bottom: 100px;
    left: 20px;
    right: 20px;
    max-width: 500px;
    margin: 0 auto;
    border-radius: 8px;
  }
}
</style>
