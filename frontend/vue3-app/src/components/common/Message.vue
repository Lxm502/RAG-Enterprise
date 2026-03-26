<template>
  <el-message
    ref="messageRef"
    :message="props.message"
    :type="props.type"
    :duration="props.duration"
    :show-close="props.showClose"
    :center="props.center"
    :icon="props.icon"
    :offset="props.offset"
    :id="props.id"
    :z-index="props.zIndex"
  />
</template>

<script setup lang="ts">
import { ref } from 'vue'

interface Props {
  message: string
  type?: 'success' | 'warning' | 'info' | 'error'
  duration?: number
  showClose?: boolean
  center?: boolean
  icon?: any
  offset?: number
  id?: string
  zIndex?: number
}

const props = withDefaults(defineProps<Props>(), {
  type: 'info',
  duration: 3000,
  showClose: false,
  center: false,
  offset: 20,
})

const messageRef = ref()
</script>

<style scoped lang="scss">
</style>
