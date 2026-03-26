<template>
  <div class="message-item" :class="{ 'user-message': message.role === 'user' }">
    <div class="message-avatar">
      <el-icon v-if="message.role === 'user'"><User /></el-icon>
      <el-icon v-else><ChatDotRound /></el-icon>
    </div>
    <div class="message-content-wrapper">
      <div class="message-bubble">
        <div 
          v-if="message.role === 'assistant'" 
          class="message-text markdown-body"
          v-html="renderedContent"
        ></div>
        <div v-else class="message-text">
          {{ message.content }}
        </div>
        <div v-if="message.isStreaming" class="typing-indicator">
          <span class="dot"></span>
          <span class="dot"></span>
          <span class="dot"></span>
        </div>
      </div>
      <div v-if="message.sources && message.sources.length > 0" class="message-sources">
        <el-divider content-position="left">{{ t('chat.sources') }}</el-divider>
        <SourceCard 
          v-for="(source, index) in message.sources" 
          :key="index" 
          :source="source"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { User, ChatDotRound } from '@element-plus/icons-vue'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'
import 'highlight.js/styles/github.css'
import SourceCard from './SourceCard.vue'
import type { ChatMessage } from '@/api/chat'

interface Props {
  message: ChatMessage
}

const props = defineProps<Props>()
const { t } = useI18n()

const md: MarkdownIt = new MarkdownIt({
  highlight: function (str: string, lang: string): string {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return '<pre class="hljs"><code>' +
               hljs.highlight(str, { language: lang, ignoreIllegals: true }).value +
               '</code></pre>'
      } catch (__) {}
    }
    return '<pre class="hljs"><code>' + (md as any).utils.escapeHtml(str) + '</code></pre>'
  },
  breaks: true,
  linkify: true
})

const renderedContent = computed(() => {
  return md.render(props.message.content)
})
</script>

<style scoped lang="scss">
.message-item {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  align-items: flex-start;

  &.user-message {
    flex-direction: row-reverse;

    .message-content-wrapper {
      align-items: flex-end;
    }

    .message-bubble {
      background: var(--el-color-primary);
      color: white;
    }
  }

  .message-avatar {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    background: var(--el-color-primary-light-7);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;

    .el-icon {
      font-size: 20px;
      color: var(--el-color-primary);
    }
  }

  .message-content-wrapper {
    flex: 1;
    display: flex;
    flex-direction: column;
    max-width: 80%;
  }

  .message-bubble {
    padding: 12px 16px;
    border-radius: 12px;
    background: var(--el-bg-color-page);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
    position: relative;

    .message-text {
      font-size: 15px;
      line-height: 1.6;
      word-wrap: break-word;
      word-break: break-word;

      &.markdown-body {
        :deep(h1), :deep(h2), :deep(h3), :deep(h4), :deep(h5), :deep(h6) {
          margin-top: 16px;
          margin-bottom: 8px;
          font-weight: 600;
        }

        :deep(h1) { font-size: 1.5em; }
        :deep(h2) { font-size: 1.25em; }
        :deep(h3) { font-size: 1.1em; }

        :deep(p) {
          margin: 8px 0;
        }

        :deep(ul), :deep(ol) {
          padding-left: 24px;
          margin: 8px 0;
        }

        :deep(li) {
          margin: 4px 0;
        }

        :deep(code) {
          background: var(--el-color-primary-light-9);
          padding: 2px 6px;
          border-radius: 4px;
          font-size: 0.9em;
        }

        :deep(pre) {
          background: #f6f8fa;
          padding: 12px;
          border-radius: 8px;
          overflow-x: auto;
          margin: 12px 0;

          code {
            background: none;
            padding: 0;
          }
        }

        :deep(blockquote) {
          border-left: 4px solid var(--el-color-primary);
          padding-left: 12px;
          margin: 12px 0;
          color: var(--el-text-color-secondary);
        }

        :deep(a) {
          color: var(--el-color-primary);
          text-decoration: none;

          &:hover {
            text-decoration: underline;
          }
        }

        :deep(table) {
          border-collapse: collapse;
          width: 100%;
          margin: 12px 0;

          th, td {
            border: 1px solid var(--el-border-color);
            padding: 8px 12px;
            text-align: left;
          }

          th {
            background: var(--el-color-primary-light-9);
          }
        }
      }
    }

    .typing-indicator {
      display: inline-flex;
      gap: 4px;
      margin-top: 4px;

      .dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--el-color-primary);
        animation: typing 1.4s infinite;
        animation-fill-mode: both;

        &:nth-child(2) {
          animation-delay: 0.2s;
        }

        &:nth-child(3) {
          animation-delay: 0.4s;
        }
      }
    }
  }

  .message-sources {
    margin-top: 12px;
  }
}

@keyframes typing {
  0%, 80%, 100% {
    transform: scale(0);
  }
  40% {
    transform: scale(1);
  }
}
</style>
