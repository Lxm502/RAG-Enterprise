<template>
  <div class="chat-container">
    <ChatBox />
  </div>
</template>

<script setup lang="ts">
import ChatBox from '@/components/chat/ChatBox.vue'
</script>

<style scoped lang="scss">
.chat-container {
  height: 100%;
  display: flex;
  flex-direction: column;
}
</style>
