import request from '@/utils/request'

export interface StatisticsData {
  total_count: number
  type_counts: Record<string, number>
  average_response_time_ms: number
  error_count: number
  error_rate: number
}

export interface QueryTrendItem {
  date: string
  count: number
}

export interface QueryTrendData {
  interval: string
  data: QueryTrendItem[]
}

export interface PerformanceMetrics {
  avg_retrieval_time_ms: number
  avg_rerank_time_ms: number
  avg_total_time_ms: number
  max_total_time_ms: number
  min_total_time_ms: number
  avg_retrieved_docs: number
  avg_reranked_docs: number
  avg_final_docs: number
}

export interface DocumentStatistics {
  total_documents: number
  documents_by_type: Record<string, number>
  documents_by_status: Record<string, number>
  total_size_bytes: number
  avg_size_bytes: number
}

export interface KeywordItem {
  word: string
  count: number
}

export interface PopularKeywords {
  keywords: KeywordItem[]
}

export interface DashboardData {
  statistics: StatisticsData
  query_trend: QueryTrendData
  performance: PerformanceMetrics
  document_statistics: DocumentStatistics
  popular_keywords: PopularKeywords
}

export const analyticsAPI = {
  getStatistics: async (params?: {
    start_time?: string
    end_time?: string
  }): Promise<StatisticsData> => {
    return request.get('/query-logs/statistics', { params })
  },

  getQueryTrend: async (params?: {
    start_time?: string
    end_time?: string
    interval?: 'hour' | 'day' | 'week' | 'month'
  }): Promise<QueryTrendData> => {
    return request.get('/query-logs/query-trend', { params })
  },

  getPerformanceMetrics: async (params?: {
    start_time?: string
    end_time?: string
  }): Promise<PerformanceMetrics> => {
    return request.get('/query-logs/performance-metrics', { params })
  },

  getDocumentStatistics: async (): Promise<DocumentStatistics> => {
    return request.get('/query-logs/document-statistics')
  },

  getPopularKeywords: async (params?: {
    start_time?: string
    end_time?: string
    limit?: number
  }): Promise<PopularKeywords> => {
    return request.get('/query-logs/popular-keywords', { params })
  },

  getDashboard: async (params?: {
    start_time?: string
    end_time?: string
  }): Promise<DashboardData> => {
    return request.get('/query-logs/dashboard', { params })
  }
}
