<template>
  <div v-if="visible" class="loading-spinner" :class="{ fullscreen: fullscreen }">
    <div class="spinner-container">
      <div class="spinner"></div>
      <p v-if="text" class="loading-text">{{ text }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'

interface Props {
  visible?: boolean
  text?: string
  fullscreen?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  visible: true,
  text: '',
  fullscreen: false,
})

const { t } = useI18n()
const loadingText = props.text || t('common.loading')
</script>

<style scoped lang="scss">
.loading-spinner {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;

  &.fullscreen {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: rgba(255, 255, 255, 0.9);
    z-index: 9999;
  }

  .spinner-container {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 15px;
  }

  .spinner {
    width: 40px;
    height: 40px;
    border: 4px solid #f3f3f3;
    border-top: 4px solid #409eff;
    border-radius: 50%;
    animation: spin 1s linear infinite;
  }

  .loading-text {
    margin: 0;
    font-size: 14px;
    color: var(--text-primary, #303133);
  }
}

@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

:deep(.dark) {
  .loading-spinner {
    &.fullscreen {
      background-color: rgba(26, 26, 26, 0.9);
    }

    .loading-text {
      color: #e0e0e0;
    }

    .spinner {
      border-color: #2a2a2a;
      border-top-color: #409eff;
    }
  }
}
</style>
