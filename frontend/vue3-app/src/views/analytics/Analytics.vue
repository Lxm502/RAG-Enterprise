<template>
  <div class="analytics-container">
    <el-card class="filter-card">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="开始时间">
          <el-date-picker
            v-model="filters.start_time"
            type="datetime"
            placeholder="选择开始时间"
            value-format="YYYY-MM-DDTHH:mm:ss"
          />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker
            v-model="filters.end_time"
            type="datetime"
            placeholder="选择结束时间"
            value-format="YYYY-MM-DDTHH:mm:ss"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchDashboardData">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
        <el-form-item>
          <el-switch v-model="autoRefresh" @change="toggleAutoRefresh" />
          <span style="margin-left: 8px">自动刷新 (30秒)</span>
        </el-form-item>
        <el-form-item>
          <ExportButton
            :button-text="t('export.export')"
            :excel-text="t('export.exportExcel')"
            :pdf-text="t('export.exportPDF')"
            :disabled="!dashboardData"
            :on-export-excel="exportToExcel"
            :on-export-pdf="exportToPDF"
          />
        </el-form-item>
      </el-form>
    </el-card>

    <el-row :gutter="20" class="stats-cards">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon query-icon">
              <el-icon :size="30"><DataLine /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ dashboardData?.statistics.total_count || 0 }}</div>
              <div class="stat-label">总查询次数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon time-icon">
              <el-icon :size="30"><Clock /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ dashboardData?.statistics.average_response_time_ms || 0 }}ms</div>
              <div class="stat-label">平均响应时间</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon doc-icon">
              <el-icon :size="30"><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ dashboardData?.document_statistics.total_documents || 0 }}</div>
              <div class="stat-label">文档总数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon error-icon">
              <el-icon :size="30"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ dashboardData?.statistics.error_rate || 0 }}%</div>
              <div class="stat-label">错误率</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="charts-row">
      <el-col :span="12">
        <el-card class="chart-card">
          <template #header>
            <div class="card-header">
              <span>查询趋势</span>
            </div>
          </template>
          <div ref="queryTrendChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card class="chart-card">
          <template #header>
            <div class="card-header">
              <span>性能指标</span>
            </div>
          </template>
          <div ref="performanceChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="charts-row">
      <el-col :span="12">
        <el-card class="chart-card">
          <template #header>
            <div class="card-header">
              <span>文档统计</span>
            </div>
          </template>
          <div ref="documentChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card class="chart-card">
          <template #header>
            <div class="card-header">
              <span>热门关键词</span>
            </div>
          </template>
          <div ref="keywordsChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { DataLine, Clock, Document, Warning } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { analyticsAPI, type DashboardData } from '@/api/analytics'
import { ExportService, type AnalyticsExport } from '@/utils/export'
import { ExportButton } from '@/components/common'

const queryTrendChartRef = ref<HTMLElement>()
const performanceChartRef = ref<HTMLElement>()
const documentChartRef = ref<HTMLElement>()
const keywordsChartRef = ref<HTMLElement>()

let queryTrendChart: echarts.ECharts | null = null
let performanceChart: echarts.ECharts | null = null
let documentChart: echarts.ECharts | null = null
let keywordsChart: echarts.ECharts | null = null

const dashboardData = ref<DashboardData | null>(null)
const autoRefresh = ref(false)
let refreshInterval: number | null = null

const filters = ref({
  start_time: '',
  end_time: ''
})

const fetchDashboardData = async () => {
  try {
    const params: any = {}
    if (filters.value.start_time) {
      params.start_time = filters.value.start_time
    }
    if (filters.value.end_time) {
      params.end_time = filters.value.end_time
    }
    dashboardData.value = await analyticsAPI.getDashboard(params)
    await nextTick()
    renderCharts()
  } catch (error) {
    ElMessage.error('获取数据失败')
    console.error(error)
  }
}

const resetFilters = () => {
  filters.value = { start_time: '', end_time: '' }
  fetchDashboardData()
}

const toggleAutoRefresh = (value: boolean) => {
  if (value) {
    refreshInterval = window.setInterval(() => {
      fetchDashboardData()
    }, 30000)
  } else {
    if (refreshInterval) {
      clearInterval(refreshInterval)
      refreshInterval = null
    }
  }
}

const renderQueryTrendChart = () => {
  if (!queryTrendChartRef.value || !dashboardData.value) return
  
  queryTrendChart = echarts.init(queryTrendChartRef.value)
  
  const trendData = dashboardData.value.query_trend.data
  const dates = trendData.map(item => {
    const date = new Date(item.date)
    return `${date.getMonth() + 1}/${date.getDate()}`
  })
  const counts = trendData.map(item => item.count)
  
  const option: echarts.EChartsOption = {
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: dates
    },
    yAxis: { type: 'value' },
    series: [{
      name: '查询次数',
      type: 'line',
      smooth: true,
      areaStyle: { opacity: 0.3 },
      data: counts,
      itemStyle: { color: '#409EFF' }
    }]
  }
  
  queryTrendChart.setOption(option)
}

const renderPerformanceChart = () => {
  if (!performanceChartRef.value || !dashboardData.value) return
  
  performanceChart = echarts.init(performanceChartRef.value)
  
  const perf = dashboardData.value.performance
  
  const option: echarts.EChartsOption = {
    tooltip: { trigger: 'item' },
    legend: { orient: 'vertical', left: 'left' },
    series: [{
      name: '响应时间分布',
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 2 },
      label: { show: false, position: 'center' },
      emphasis: {
        label: { show: true, fontSize: 20, fontWeight: 'bold' }
      },
      labelLine: { show: false },
      data: [
        { value: perf.avg_retrieval_time_ms, name: '检索时间', itemStyle: { color: '#409EFF' } },
        { value: perf.avg_rerank_time_ms, name: '重排时间', itemStyle: { color: '#67C23A' } },
        { value: Math.max(perf.avg_total_time_ms - perf.avg_retrieval_time_ms - perf.avg_rerank_time_ms, 0), name: '其他时间', itemStyle: { color: '#E6A23C' } }
      ]
    }]
  }
  
  performanceChart.setOption(option)
}

const renderDocumentChart = () => {
  if (!documentChartRef.value || !dashboardData.value) return
  
  documentChart = echarts.init(documentChartRef.value)
  
  const docStats = dashboardData.value.document_statistics
  const docTypes = Object.entries(docStats.documents_by_type || {}).map(([name, value]) => ({ name, value }))
  
  const option: echarts.EChartsOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'category', data: docTypes.map(d => d.name) },
    yAxis: { type: 'value' },
    series: [{
      name: '文档数量',
      type: 'bar',
      data: docTypes.map(d => d.value),
      itemStyle: { color: '#67C23A' },
      barWidth: '50%'
    }]
  }
  
  documentChart.setOption(option)
}

const renderKeywordsChart = () => {
  if (!keywordsChartRef.value || !dashboardData.value) return
  
  keywordsChart = echarts.init(keywordsChartRef.value)
  
  const keywords = dashboardData.value.popular_keywords.keywords.slice(0, 10).reverse()
  
  const option: echarts.EChartsOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: keywords.map(k => k.word) },
    series: [{
      name: '出现次数',
      type: 'bar',
      data: keywords.map(k => k.count),
      itemStyle: { color: '#E6A23C' },
      barWidth: '50%'
    }]
  }
  
  keywordsChart.setOption(option)
}

const renderCharts = () => {
  renderQueryTrendChart()
  renderPerformanceChart()
  renderDocumentChart()
  renderKeywordsChart()
}

const { t } = useI18n()

const exportToExcel = async () => {
  if (!dashboardData.value) return
  
  const exportData: AnalyticsExport = {
    statistics: dashboardData.value.statistics,
    document_statistics: dashboardData.value.document_statistics,
    query_trend: dashboardData.value.query_trend,
    popular_keywords: dashboardData.value.popular_keywords
  }
  
  await ExportService.exportAnalyticsToExcel(exportData, '数据分析报告')
}

const exportToPDF = async () => {
  try {
    const element = document.querySelector('.analytics-container') as HTMLElement
    if (!element) return
    
    await ExportService.exportElementToPDF(element, '数据分析报告')
  } catch (error) {
    console.error(error)
  }
}

const handleResize = () => {
  queryTrendChart?.resize()
  performanceChart?.resize()
  documentChart?.resize()
  keywordsChart?.resize()
}

onMounted(() => {
  fetchDashboardData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  queryTrendChart?.dispose()
  performanceChart?.dispose()
  documentChart?.dispose()
  keywordsChart?.dispose()
  window.removeEventListener('resize', handleResize)
  if (refreshInterval) {
    clearInterval(refreshInterval)
  }
})
</script>

<style scoped lang="scss">
.analytics-container {
  padding: 20px;
  height: 100%;
  overflow-y: auto;
}

.filter-card {
  margin-bottom: 20px;
  
  .filter-form {
    margin-bottom: 0;
  }
}

.stats-cards {
  margin-bottom: 20px;
}

.stat-card {
  .stat-content {
    display: flex;
    align-items: center;
    gap: 16px;
  }
  
  .stat-icon {
    width: 60px;
    height: 60px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: white;
  }
  
  .query-icon {
    background: linear-gradient(135deg, #409EFF, #66b1ff);
  }
  
  .time-icon {
    background: linear-gradient(135deg, #67C23A, #85ce61);
  }
  
  .doc-icon {
    background: linear-gradient(135deg, #E6A23A, #ebb563);
  }
  
  .error-icon {
    background: linear-gradient(135deg, #F56C6C, #f78989);
  }
  
  .stat-info {
    flex: 1;
  }
  
  .stat-value {
    font-size: 28px;
    font-weight: bold;
    color: #303133;
    margin-bottom: 4px;
  }
  
  .stat-label {
    font-size: 14px;
    color: #909399;
  }
}

.charts-row {
  margin-bottom: 20px;
}

.chart-card {
  .card-header {
    font-size: 16px;
    font-weight: 600;
    color: #303133;
  }
}

.chart-container {
  width: 100%;
  height: 350px;
}
</style>
