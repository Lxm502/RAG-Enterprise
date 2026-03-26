<template>
  <el-card class="source-card" shadow="hover" :body-style="{ padding: '12px' }">
    <div class="source-header">
      <span class="source-title">
        <el-icon><Document /></el-icon>
        {{ sourceName }}
      </span>
      <el-tag :type="scoreType" size="small">
        {{ formattedScore }}
      </el-tag>
    </div>
    <div class="source-content" v-if="!expanded">
      {{ truncatedContent }}
    </div>
    <div class="source-content full" v-else>
      {{ source.content }}
    </div>
    <div class="source-footer">
      <el-link type="primary" :underline="false" @click="expanded = !expanded">
        {{ expanded ? t('chat.collapse') : t('chat.expand') }}
      </el-link>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Document } from '@element-plus/icons-vue'
import type { SourceDocument } from '@/api/chat'

interface Props {
  source: SourceDocument
}

const props = defineProps<Props>()
const { t } = useI18n()
const expanded = ref(false)

const sourceName = computed(() => {
  const name = props.source.source
  const page = props.source.page
  return page ? `${name} (p.${page})` : name
})

const formattedScore = computed(() => {
  return (props.source.score * 100).toFixed(0) + '%'
})

const scoreType = computed(() => {
  const score = props.source.score
  if (score >= 0.8) return 'success'
  if (score >= 0.6) return 'warning'
  return 'danger'
})

const truncatedContent = computed(() => {
  const content = props.source.content
  if (content.length <= 200) return content
  return content.slice(0, 200) + '...'
})
</script>

<style scoped lang="scss">
.source-card {
  margin-bottom: 8px;
  border-radius: 8px;

  .source-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;

    .source-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-weight: 500;
      font-size: 14px;
      color: var(--el-text-color-primary);
    }
  }

  .source-content {
    font-size: 13px;
    color: var(--el-text-color-secondary);
    line-height: 1.6;
    max-height: 80px;
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;

    &.full {
      max-height: none;
      display: block;
      -webkit-line-clamp: unset;
    }
  }

  .source-footer {
    margin-top: 8px;
    text-align: right;
  }
}
</style>
