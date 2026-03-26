<template>
  <div class="input-box">
    <div class="input-wrapper">
      <el-input
        v-model="inputText"
        type="textarea"
        :rows="1"
        autosize
        :placeholder="t('chat.inputPlaceholder')"
        :disabled="disabled"
        @keydown="handleKeydown"
        class="chat-input"
      />
      <div class="input-actions">
        <el-button
          type="primary"
          :icon="Promotion"
          :loading="loading"
          :disabled="!inputText.trim() || disabled"
          @click="handleSend"
          class="send-button"
        >
          {{ t('chat.send') }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Promotion } from '@element-plus/icons-vue'

interface Props {
  loading?: boolean
  disabled?: boolean
}

interface Emits {
  (e: 'send', message: string): void
}

const props = withDefaults(defineProps<Props>(), {
  loading: false,
  disabled: false
})

const emit = defineEmits<Emits>()
const { t } = useI18n()
const inputText = ref('')

const handleSend = () => {
  if (!inputText.value.trim() || props.loading || props.disabled) return
  
  emit('send', inputText.value)
  inputText.value = ''
}

const handleKeydown = (event: KeyboardEvent) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    handleSend()
  }
}
</script>

<style scoped lang="scss">
.input-box {
  padding: 16px 20px;
  background: var(--el-bg-color);
  border-top: 1px solid var(--el-border-color-lighter);

  .input-wrapper {
    max-width: 1200px;
    margin: 0 auto;
    display: flex;
    gap: 12px;
    align-items: flex-end;

    .chat-input {
      flex: 1;

      :deep(.el-textarea__inner) {
        border-radius: 12px;
        resize: none;
        max-height: 150px;
        overflow-y: auto;
        font-size: 15px;
        line-height: 1.5;
      }
    }

    .input-actions {
      display: flex;
      gap: 8px;

      .send-button {
        border-radius: 10px;
        padding: 10px 20px;
        height: auto;
      }
    }
  }
}
</style>
