import request from '@/utils/request'

export interface SourceDocument {
  content: string
  source: string
  score: number
  page?: number
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: SourceDocument[]
  isStreaming?: boolean
}

export interface ChatRequest {
  question: string
  conversation_id?: string
  chat_history?: ChatMessage[]
  top_k?: number
  score_threshold?: number
}

export interface ChatResponse {
  answer: string
  sources: SourceDocument[]
  conversation_id: string
  retrieval_time_ms: number
  total_time_ms: number
}

export interface ChatStreamChunk {
  type: 'content' | 'sources' | 'done' | 'error'
  content?: string
  sources?: SourceDocument[]
  conversation_id?: string
  error?: string
}

export const chatAPI = {
  completions: async (data: ChatRequest): Promise<ChatResponse> => {
    return request.post('/chat/completions', data)
  },

  stream: async (
    data: ChatRequest,
    onChunk: (chunk: ChatStreamChunk) => void,
    onError: (error: Error) => void
  ): Promise<void> => {
    try {
      const authStore = (await import('@/stores/auth')).useAuthStore()
      const response = await fetch(
        `${import.meta.env.VITE_API_BASE_URL || '/api'}/chat/stream`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${authStore.accessToken}`
          },
          body: JSON.stringify(data)
        }
      )

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const reader = response.body?.getReader()
      const decoder = new TextDecoder()

      if (!reader) {
        throw new Error('No response body')
      }

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const chunk = decoder.decode(value)
        const lines = chunk.split('\n').filter(line => line.trim())

        for (const line of lines) {
          try {
            const parsed = JSON.parse(line) as ChatStreamChunk
            onChunk(parsed)
          } catch (e) {
            console.error('Failed to parse stream chunk:', line, e)
          }
        }
      }
    } catch (error) {
      onError(error as Error)
    }
  },

  getConversation: async (conversationId: string) => {
    return request.get(`/chat/conversations/${conversationId}`)
  },

  clearConversation: async (conversationId: string) => {
    return request.delete(`/chat/conversations/${conversationId}`)
  }
}
