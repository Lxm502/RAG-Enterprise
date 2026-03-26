<template>
  <el-dialog
    v-model="visible"
    :title="t('document.editTags')"
    width="500px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div class="tag-edit-dialog">
      <div class="current-tags">
        <el-tag
          v-for="(tag, index) in localTags"
          :key="index"
          closable
          @close="removeTag(index)"
          class="edit-tag"
        >
          {{ tag }}
        </el-tag>
      </div>
      <div class="tag-input-row">
        <el-input
          v-model="newTagInput"
          :placeholder="t('document.tagPlaceholder')"
          @keyup.enter="addTag"
          size="default"
        >
          <template #append>
            <el-button :icon="Plus" @click="addTag" />
          </template>
        </el-input>
      </div>
    </div>
    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">
          {{ t('document.saveTags') }}
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { documentApi, type DocumentResponse } from '@/api/document'

const { t } = useI18n()

const props = defineProps<{
  modelValue: boolean
  document: DocumentResponse | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'save:success': [document: DocumentResponse]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const localTags = ref<string[]>([])
const newTagInput = ref('')
const saving = ref(false)

watch(() => props.document, (doc) => {
  if (doc) {
    localTags.value = [...(doc.tags || [])]
  }
}, { immediate: true })

const addTag = () => {
  const tag = newTagInput.value.trim()
  if (tag && !localTags.value.includes(tag)) {
    localTags.value.push(tag)
    newTagInput.value = ''
  }
}

const removeTag = (index: number) => {
  localTags.value.splice(index, 1)
}

const handleSave = async () => {
  if (!props.document) return

  saving.value = true
  try {
    const updatedDoc = await documentApi.updateTags(props.document.id, localTags.value)
    ElMessage.success(t('document.saveTagsSuccess'))
    emit('save:success', updatedDoc)
    handleClose()
  } catch (error) {
    ElMessage.error(t('document.saveTagsFailed'))
  } finally {
    saving.value = false
  }
}

const handleClose = () => {
  visible.value = false
  newTagInput.value = ''
}
</script>

<style scoped lang="scss">
.tag-edit-dialog {
  .current-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    min-height: 40px;
    padding: 8px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 4px;
    background-color: var(--el-fill-color-blank);
    margin-bottom: 16px;

    .edit-tag {
      margin-right: 0;
    }
  }

  .tag-input-row {
    width: 100%;
  }
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
