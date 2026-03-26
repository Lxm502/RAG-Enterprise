import { defineStore } from 'pinia'
import { ref } from 'vue'
import { chatAPI, type ChatMessage, type SourceDocument } from '@/api/chat'

export const useChatStore = defineStore('chat', () => {
  const messages = ref<ChatMessage[]>([])
  const conversationId = ref<string | null>(null)
  const isStreaming = ref(false)
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  const addMessage = (message: ChatMessage) => {
    messages.value.push(message)
  }

  const updateLastMessage = (content: string, sources?: SourceDocument[]) => {
    if (messages.value.length > 0) {
      const lastMessage = messages.value[messages.value.length - 1]
      lastMessage.content = content
      if (sources) {
        lastMessage.sources = sources
      }
    }
  }

  const clearMessages = () => {
    messages.value = []
    conversationId.value = null
    error.value = null
  }

  const sendMessage = async (question: string) => {
    if (!question.trim() || isStreaming.value) return

    error.value = null
    isLoading.value = true
    isStreaming.value = true

    addMessage({
      role: 'user',
      content: question
    })

    const assistantMessage: ChatMessage = {
      role: 'assistant',
      content: '',
      isStreaming: true
    }
    addMessage(assistantMessage)

    try {
      await chatAPI.stream(
        {
          question,
          conversation_id: conversationId.value || undefined,
          chat_history: messages.value.slice(0, -1),
          top_k: 5,
          score_threshold: 0.5
        },
        (chunk) => {
          switch (chunk.type) {
            case 'content':
              if (chunk.content) {
                updateLastMessage(assistantMessage.content + chunk.content)
              }
              break
            case 'sources':
              if (chunk.sources) {
                updateLastMessage(assistantMessage.content, chunk.sources)
              }
              break
            case 'done':
              if (chunk.conversation_id) {
                conversationId.value = chunk.conversation_id
              }
              break
            case 'error':
              error.value = chunk.error || 'Unknown error'
              updateLastMessage(`抱歉，处理请求时出错了：${chunk.error || '未知错误'}`)
              break
          }
        },
        (err) => {
          error.value = err.message || 'Stream error'
          updateLastMessage(`抱歉，处理请求时出错了：${err.message || '未知错误'}`)
        }
      )
    } catch (err) {
      const errorMsg = (err as Error).message || 'Failed to send message'
      error.value = errorMsg
      updateLastMessage(`抱歉，发送消息失败：${errorMsg}`)
    } finally {
      isLoading.value = false
      isStreaming.value = false
      if (messages.value.length > 0) {
        messages.value[messages.value.length - 1].isStreaming = false
      }
    }
  }

  const loadConversation = async (convId: string) => {
    try {
      isLoading.value = true
      const data: any = await chatAPI.getConversation(convId)
      conversationId.value = convId
      messages.value = data.messages || []
      error.value = null
    } catch (err) {
      error.value = (err as Error).message || 'Failed to load conversation'
    } finally {
      isLoading.value = false
    }
  }

  const clearConversation = async () => {
    if (conversationId.value) {
      try {
        await chatAPI.clearConversation(conversationId.value)
      } catch (err) {
        console.error('Failed to clear conversation:', err)
      }
    }
    clearMessages()
  }

  return {
    messages,
    conversationId,
    isStreaming,
    isLoading,
    error,
    addMessage,
    updateLastMessage,
    clearMessages,
    sendMessage,
    loadConversation,
    clearConversation
  }
})
