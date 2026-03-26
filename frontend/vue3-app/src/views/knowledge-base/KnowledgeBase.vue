<template>
  <div class="knowledge-base-container">
    <div class="main-layout">
      <div class="settings-panel">
        <div class="panel-header">
          <span>{{ t('knowledgeBase.settings') }}</span>
        </div>
        
        <div class="settings-content">
          <div class="form-group">
            <label class="form-label">{{ t('knowledgeBase.retrievalMode') }}</label>
            <el-checkbox-group v-model="searchParams.mode" class="mode-group">
              <el-checkbox-button value="vector">{{ t('knowledgeBase.vectorSearch') }}</el-checkbox-button>
              <el-checkbox-button value="bm25">{{ t('knowledgeBase.bm25Search') }}</el-checkbox-button>
              <el-checkbox-button value="hybrid">{{ t('knowledgeBase.hybridSearch') }}</el-checkbox-button>
            </el-checkbox-group>
          </div>
          
          <div class="form-group">
            <label class="form-label">{{ t('knowledgeBase.topK') }}</label>
            <div class="number-control">
              <el-button class="control-btn" @click="decrementTopK">-</el-button>
              <el-input-number
                v-model="searchParams.top_k"
                :min="1"
                :max="50"
                :controls="false"
                class="number-input"
              />
              <el-button class="control-btn" @click="incrementTopK">+</el-button>
            </div>
          </div>
          
          <div class="form-group">
            <label class="form-label">{{ t('knowledgeBase.threshold') }}</label>
            <div class="number-control">
              <el-button class="control-btn" @click="decrementThreshold">-</el-button>
              <el-input-number
                v-model="searchParams.score_threshold"
                :min="0"
                :max="1"
                :step="0.01"
                :controls="false"
                :precision="2"
                class="number-input"
              />
              <el-button class="control-btn" @click="incrementThreshold">+</el-button>
            </div>
          </div>
          
          <div class="form-group inline-group">
            <label class="form-label">{{ t('knowledgeBase.useRerank') }}</label>
            <el-switch v-model="searchParams.use_rerank" />
          </div>
          
          <div class="action-buttons">
            <el-button type="primary" class="action-btn" @click="performSearch" :loading="searching">
              {{ t('knowledgeBase.search') }}
            </el-button>
            <el-button class="action-btn" @click="resetParams">
              {{ t('knowledgeBase.reset') }}
            </el-button>
          </div>
          
          <el-divider />
          
          <div class="health-section">
            <h4>{{ t('knowledgeBase.serviceHealth') }}</h4>
            <el-button type="primary" size="small" class="health-btn" @click="checkHealth" :loading="checkingHealth">
              {{ t('knowledgeBase.checkHealth') }}
            </el-button>
            
            <div v-if="healthStatus" class="health-status">
              <el-alert
                :type="healthStatus.status === 'ok' ? 'success' : 'error'"
                :title="healthStatus.message"
                show-icon
                :closable="false"
              />
              
              <div class="components-list">
                <div v-for="(component, name) in healthStatus.components" :key="name" class="component-item">
                  <div class="component-header">
                    <span class="component-name">{{ getComponentName(name) }}</span>
                    <el-tag :type="component.status === 'ok' ? 'success' : 'danger'" size="small">
                      {{ component.status }}
                    </el-tag>
                  </div>
                  <div v-if="component.status === 'ok'" class="component-details">
                    <div v-if="component.model">Model: {{ component.model }}</div>
                    <div v-if="component.points_count !== undefined">Points: {{ component.points_count }}</div>
                    <div v-if="component.indexed_docs !== undefined">Indexed docs: {{ component.indexed_docs }}</div>
                  </div>
                  <div v-else class="component-error">{{ component.error }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <div class="search-panel">
        <div class="panel-header">
          <span>{{ t('knowledgeBase.searchTest') }}</span>
        </div>
        
        <div class="search-content">
          <div class="search-input-wrapper">
            <el-input
              v-model="query"
              :placeholder="t('knowledgeBase.queryPlaceholder')"
              size="large"
              clearable
              @keyup.enter="performSearch"
              class="search-input"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
          </div>
          
          <div v-if="searchResults.length > 0" class="search-stats">
            <el-tag type="info">
              {{ t('knowledgeBase.foundResults', { count: searchResults.length, time: searchTime.toFixed(2) }) }}
            </el-tag>
          </div>
          
          <div class="search-results">
            <el-empty v-if="!searching && searchResults.length === 0 && query" :description="t('knowledgeBase.noResults')" />
            
            <div v-else-if="searching" class="loading-container">
              <el-icon class="is-loading" :size="40"><Loading /></el-icon>
              <p>{{ t('knowledgeBase.searching') }}</p>
            </div>
            
            <div v-else class="results-list">
              <div v-for="(result, index) in searchResults" :key="index" class="result-item">
                <div class="result-header">
                  <div class="result-title">
                    <el-tag type="primary" size="small">{{ index + 1 }}</el-tag>
                    <span class="source">{{ result.source }}</span>
                  </div>
                  <div class="scores">
                    <el-tooltip :content="t('knowledgeBase.vectorScore')">
                      <el-tag v-if="result.vector_score !== undefined" type="info" size="small">
                        V: {{ formatScore(result.vector_score) }}
                      </el-tag>
                    </el-tooltip>
                    <el-tooltip :content="t('knowledgeBase.bm25Score')">
                      <el-tag v-if="result.bm25_score !== undefined" type="warning" size="small">
                        B: {{ formatScore(result.bm25_score) }}
                      </el-tag>
                    </el-tooltip>
                    <el-tooltip :content="t('knowledgeBase.rerankScore')">
                      <el-tag v-if="result.rerank_score !== undefined" type="success" size="small">
                        R: {{ formatScore(result.rerank_score) }}
                      </el-tag>
                    </el-tooltip>
                    <el-tag type="danger" size="small">
                      {{ t('knowledgeBase.finalScore') }}: {{ formatScore(result.final_score || result.score) }}
                    </el-tag>
                  </div>
                </div>
                <div class="result-content">
                  <p>{{ result.content }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Search, Loading } from '@element-plus/icons-vue'
import { retrievalApi, RetrievalRequest, RetrievalResult, RetrievalHealthResponse } from '@/api/retrieval'
import { settingsApi } from '@/api/settings'

const { t } = useI18n()

const query = ref('')
const searching = ref(false)
const checkingHealth = ref(false)
const searchResults = ref<RetrievalResult[]>([])
const searchTime = ref(0)
const healthStatus = ref<RetrievalHealthResponse | null>(null)

const searchParams = reactive<RetrievalRequest>({
  query: '',
  top_k: 10,
  use_rerank: true,
  score_threshold: 0.1,
  mode: ['hybrid']
})

onMounted(async () => {
  try {
    const userSettings = await settingsApi.getUserSettings()
    if (userSettings) {
      searchParams.top_k = userSettings.default_top_k || 10
      searchParams.score_threshold = userSettings.default_score_threshold ?? 0.1
    }
  } catch (error) {
    console.warn('Failed to load user settings, using defaults:', error)
  }
})

const performSearch = async () => {
  if (!query.value.trim()) {
    ElMessage.warning(t('knowledgeBase.queryRequired'))
    return
  }

  searching.value = true
  searchResults.value = []

  try {
    const startTime = Date.now()
    const response = await retrievalApi.search({
      ...searchParams,
      query: query.value
    })

    searchTime.value = (Date.now() - startTime) / 1000
    searchResults.value = response.results

    ElMessage.success(t('knowledgeBase.searchSuccess'))
  } catch (error) {
    console.error('Search error:', error)
    ElMessage.error(t('knowledgeBase.searchError'))
  } finally {
    searching.value = false
  }
}

const resetParams = async () => {
  try {
    const userSettings = await settingsApi.getUserSettings()
    if (userSettings) {
      searchParams.top_k = userSettings.default_top_k || 10
      searchParams.score_threshold = userSettings.default_score_threshold ?? 0.1
    } else {
      searchParams.top_k = 10
      searchParams.score_threshold = 0.1
    }
  } catch (error) {
    console.warn('Failed to load user settings:', error)
    searchParams.top_k = 10
    searchParams.score_threshold = 0.1
  }
  searchParams.use_rerank = true
  searchParams.mode = ['hybrid']
  query.value = ''
  searchResults.value = []
}

const checkHealth = async () => {
  checkingHealth.value = true
  healthStatus.value = null

  try {
    const response = await retrievalApi.health()
    healthStatus.value = response
  } catch (error) {
    console.error('Health check error:', error)
    ElMessage.error(t('knowledgeBase.healthCheckError'))
  } finally {
    checkingHealth.value = false
  }
}

const formatScore = (score?: number) => {
  if (score === undefined) return '-'
  return score.toFixed(4)
}

const getComponentName = (name: string) => {
  const names: Record<string, string> = {
    embedding: t('knowledgeBase.component.embedding'),
    reranker: t('knowledgeBase.component.reranker'),
    vectorstore: t('knowledgeBase.component.vectorstore'),
    keyword_search: t('knowledgeBase.component.keywordSearch')
  }
  return names[name] || name
}

const incrementTopK = () => {
  if (searchParams.top_k < 50) {
    searchParams.top_k++
  }
}

const decrementTopK = () => {
  if (searchParams.top_k > 1) {
    searchParams.top_k--
  }
}

const incrementThreshold = () => {
  if (searchParams.score_threshold < 1) {
    searchParams.score_threshold = Math.min(1, searchParams.score_threshold + 0.01)
  }
}

const decrementThreshold = () => {
  if (searchParams.score_threshold > 0) {
    searchParams.score_threshold = Math.max(0, searchParams.score_threshold - 0.01)
  }
}
</script>

<style scoped lang="scss">
.knowledge-base-container {
  height: calc(100vh - 40px);
  padding: 16px;
  overflow: hidden;
  
  .main-layout {
    display: flex;
    gap: 16px;
    height: 100%;
  }
  
  .settings-panel {
    width: 260px;
    flex-shrink: 0;
    background: var(--el-bg-color);
    border-radius: 8px;
    border: 1px solid var(--el-border-color-lighter);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    
    .panel-header {
      padding: 16px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
    
    .settings-content {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      
      &::-webkit-scrollbar {
        width: 4px;
      }
      
      &::-webkit-scrollbar-thumb {
        background: var(--el-border-color);
        border-radius: 2px;
      }
    }
  }
  
  .search-panel {
    flex: 1;
    background: var(--el-bg-color);
    border-radius: 8px;
    border: 1px solid var(--el-border-color-lighter);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    
    .panel-header {
      padding: 16px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
    
    .search-content {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      display: flex;
      flex-direction: column;
    }
  }
  
  .form-group {
    margin-bottom: 20px;
    
    .form-label {
      display: block;
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-regular);
      margin-bottom: 8px;
    }
    
    &.inline-group {
      display: flex;
      align-items: center;
      justify-content: space-between;
      
      .form-label {
        margin-bottom: 0;
      }
    }
  }
  
  .mode-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
    
    :deep(.el-checkbox-button) {
      width: 100%;
      
      .el-checkbox-button__inner {
        width: 100%;
        text-align: center;
        height: 36px;
        line-height: 34px;
        padding: 0 12px;
        border-radius: 6px;
      }
    }
  }
  
  .number-control {
    display: flex;
    align-items: center;
    gap: 8px;
    
    .control-btn {
      width: 36px;
      height: 36px;
      padding: 0;
      border-radius: 6px;
    }
    
    .number-input {
      flex: 1;
      
      :deep(.el-input__wrapper) {
        height: 36px;
        border-radius: 6px;
      }
    }
  }
  
  .action-buttons {
    display: flex;
    gap: 8px;
    margin-top: 8px;
    
    .action-btn {
      flex: 1;
      height: 36px;
      border-radius: 6px;
      font-size: 14px;
    }
  }
  
  .health-section {
    h4 {
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      margin-bottom: 12px;
    }
    
    .health-btn {
      width: 100%;
      height: 32px;
      border-radius: 6px;
    }
    
    .health-status {
      margin-top: 12px;
      
      .components-list {
        margin-top: 12px;
        
        .component-item {
          padding: 12px;
          background: var(--el-fill-color-light);
          border-radius: 6px;
          margin-bottom: 8px;
          
          &:last-child {
            margin-bottom: 0;
          }
          
          .component-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
            
            .component-name {
              font-size: 13px;
              font-weight: 500;
              color: var(--el-text-color-primary);
            }
          }
          
          .component-details,
          .component-error {
            font-size: 12px;
            color: var(--el-text-color-secondary);
            line-height: 1.5;
          }
          
          .component-error {
            color: var(--el-color-danger);
          }
        }
      }
    }
  }
  
  .search-input-wrapper {
    margin-bottom: 16px;
    
    .search-input {
      :deep(.el-input__wrapper) {
        border-radius: 8px;
      }
    }
  }
  
  .search-stats {
    margin-bottom: 12px;
  }
  
  .search-results {
    flex: 1;
    overflow-y: auto;
    
    .loading-container {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 60px 20px;
      
      p {
        margin-top: 12px;
        color: var(--el-text-color-secondary);
        font-size: 14px;
      }
    }
    
    .results-list {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    
    .result-item {
      padding: 16px;
      background: var(--el-fill-color-lighter);
      border-radius: 8px;
      transition: all 0.2s ease;
      
      &:hover {
        background: var(--el-fill-color-light);
      }
      
      .result-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 10px;
        flex-wrap: wrap;
        gap: 8px;
        
        .result-title {
          display: flex;
          align-items: center;
          gap: 8px;
          
          .source {
            font-weight: 500;
            color: var(--el-text-color-primary);
            font-size: 14px;
          }
        }
        
        .scores {
          display: flex;
          gap: 4px;
          flex-wrap: wrap;
        }
      }
      
      .result-content {
        p {
          margin: 0;
          line-height: 1.7;
          color: var(--el-text-color-regular);
          font-size: 14px;
        }
      }
    }
  }
}
</style>
