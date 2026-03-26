<template>
  <div class="message-list" ref="listRef">
    <div v-if="messages.length === 0" class="empty-state">
      <el-empty :description="t('chat.emptyMessage')">
        <template #image>
          <el-icon :size="80"><ChatLineSquare /></el-icon>
        </template>
      </el-empty>
    </div>
    <div v-else class="messages-container">
      <MessageItem 
        v-for="(message, index) in messages" 
        :key="index" 
        :message="message"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ChatLineSquare } from '@element-plus/icons-vue'
import MessageItem from './MessageItem.vue'
import type { ChatMessage } from '@/api/chat'

interface Props {
  messages: ChatMessage[]
}

const props = defineProps<Props>()
const { t } = useI18n()
const listRef = ref<HTMLElement | null>(null)

const scrollToBottom = () => {
  nextTick(() => {
    if (listRef.value) {
      listRef.value.scrollTop = listRef.value.scrollHeight
    }
  })
}

watch(
  () => props.messages,
  () => {
    scrollToBottom()
  },
  { deep: true }
)

onMounted(() => {
  scrollToBottom()
})
</script>

<style scoped lang="scss">
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  scroll-behavior: smooth;

  .empty-state {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;

    .el-empty {
      .el-icon {
        color: var(--el-color-primary-light-5);
      }
    }
  }

  .messages-container {
    max-width: 1200px;
    margin: 0 auto;
  }
}

.message-list::-webkit-scrollbar {
  width: 6px;
}

.message-list::-webkit-scrollbar-track {
  background: var(--el-bg-color-page);
}

.message-list::-webkit-scrollbar-thumb {
  background: var(--el-border-color-dark);
  border-radius: 3px;
}

.message-list::-webkit-scrollbar-thumb:hover {
  background: var(--el-border-color-darker);
}
</style>
