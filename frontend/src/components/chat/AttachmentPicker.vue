<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, Paperclip, Picture } from '@element-plus/icons-vue'
import {
  DOCUMENT_ACCEPT,
  IMAGE_ACCEPT,
  buildAttachment,
  formatFileSize,
  validateFiles,
} from '@/utils/attachments'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])

const documentInput = ref(null)
const imageInput = ref(null)

async function handleFiles(event) {
  const input = event.target
  const files = Array.from(input.files ?? [])
  input.value = ''
  if (!files.length) return

  const { accepted, errors } = validateFiles(files)
  if (errors.length) ElMessage.error(errors[0])
  if (!accepted.length) return

  const attachments = await Promise.all(accepted.map((file) => buildAttachment(file)))
  emit('update:modelValue', [...props.modelValue, ...attachments])
}

function removeAttachment(id) {
  emit(
    'update:modelValue',
    props.modelValue.filter((item) => item.id !== id),
  )
}
</script>

<template>
  <div class="attach-picker">
    <ul v-if="modelValue.length" class="attach-preview">
      <li v-for="item in modelValue" :key="item.id" class="attach-preview__item">
        <img v-if="item.isImage" :src="item.url" :alt="item.name" class="attach-preview__image" />
        <span v-else class="attach-preview__file">
          <el-icon><Document /></el-icon>
          <span class="attach-preview__meta">
            <strong>{{ item.name }}</strong>
            <small>{{ formatFileSize(item.size) }}</small>
          </span>
        </span>
        <button
          type="button"
          class="attach-preview__remove"
          aria-label="移除附件"
          @click="removeAttachment(item.id)"
        >
          ×
        </button>
      </li>
    </ul>

    <div class="attach-actions">
      <el-tooltip content="添加文档" placement="top">
        <button
          type="button"
          class="attach-btn"
          aria-label="添加文档"
          :disabled="disabled"
          @click="documentInput?.click()"
        >
          <el-icon><Paperclip /></el-icon>
        </button>
      </el-tooltip>
      <el-tooltip content="添加图片" placement="top">
        <button
          type="button"
          class="attach-btn"
          aria-label="添加图片"
          :disabled="disabled"
          @click="imageInput?.click()"
        >
          <el-icon><Picture /></el-icon>
        </button>
      </el-tooltip>
      <input
        ref="documentInput"
        type="file"
        multiple
        hidden
        :accept="DOCUMENT_ACCEPT"
        @change="handleFiles"
      />
      <input
        ref="imageInput"
        type="file"
        multiple
        hidden
        :accept="IMAGE_ACCEPT"
        @change="handleFiles"
      />
    </div>
  </div>
</template>

<style scoped>
.attach-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0 0 8px;
  padding: 0;
  list-style: none;
}

.attach-preview__item {
  position: relative;
  display: flex;
  align-items: center;
  max-width: 220px;
  padding: 5px 6px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.attach-preview__image {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: 6px;
}

.attach-preview__file {
  display: flex;
  gap: 6px;
  align-items: center;
  min-width: 0;
  font-size: 16px;
  color: var(--mb-accent);
}

.attach-preview__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.attach-preview__meta strong {
  overflow: hidden;
  font-size: 11px;
  font-weight: 500;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attach-preview__meta small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.attach-preview__remove {
  flex: none;
  width: 18px;
  height: 18px;
  margin-left: 4px;
  font-size: 14px;
  line-height: 1;
  color: var(--mb-text-muted);
  border-radius: 50%;
}

.attach-preview__remove:hover {
  color: var(--el-color-danger);
  background-color: var(--mb-surface);
}

.attach-actions {
  display: flex;
  gap: 4px;
  align-items: center;
  margin-bottom: 6px;
}

.attach-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  font-size: 15px;
  color: var(--mb-text-muted);
  border-radius: 6px;
}

.attach-btn:hover:not(:disabled) {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.attach-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
</style>
