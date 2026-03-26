import request from '@/utils/request'

export type RetrievalMode = 'vector' | 'bm25' | 'hybrid'

export interface RetrievalResult {
  content: string
  source: string
  score: number
  vector_score?: number
  bm25_score?: number
  rerank_score?: number
  final_score?: number
  parent_content?: string
  metadata?: Record<string, any>
}

export interface RetrievalRequest {
  query: string
  top_k?: number
  use_rerank?: boolean
  score_threshold?: number
  mode?: RetrievalMode | RetrievalMode[]
}

export interface RetrievalResponse {
  results: RetrievalResult[]
  total: number
  retrieval_time_ms: number
}

export interface HealthComponent {
  status: string
  provider?: string
  model?: string
  device?: string
  dimension?: number
  host?: string
  collection?: string
  points_count?: number
  indexed_docs?: number
  error?: string
}

export interface RetrievalHealthResponse {
  status: string
  message: string
  components: Record<string, HealthComponent>
}

export const retrievalApi = {
  search: (params: RetrievalRequest) => {
    return request.post('/retrieval/search', params) as Promise<RetrievalResponse>
  },

  health: () => {
    return request.get('/retrieval/health') as Promise<RetrievalHealthResponse>
  }
}
