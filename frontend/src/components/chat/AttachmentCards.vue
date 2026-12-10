<script setup>
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Document } from '@element-plus/icons-vue'
import { formatFileSize } from '@/utils/attachments'

const props = defineProps({
  attachments: { type: Array, default: () => [] },
})

const imageUrls = computed(() =>
  props.attachments.filter((item) => item.isImage).map((item) => item.url),
)

function openDocument(item) {
  if (item.url) {
    const link = document.createElement('a')
    link.href = item.url
    link.download = item.name
    link.target = '_blank'
    link.rel = 'noopener'
    link.click()
    return
  }
  ElMessage.info('当前为本地演示附件，仅展示文件信息')
}
</script>

<template>
  <div v-if="attachments.length" class="chat-attachments">
    <template v-for="item in attachments" :key="item.id">
      <el-image
        v-if="item.isImage"
        class="chat-attachment__image"
        :src="item.url"
        :preview-src-list="imageUrls"
        :initial-index="imageUrls.indexOf(item.url)"
        fit="cover"
        preview-teleported
      />
      <button
        v-else
        type="button"
        class="chat-attachment__file"
        @click="openDocument(item)"
      >
        <el-icon class="chat-attachment__icon"><Document /></el-icon>
        <span class="chat-attachment__meta">
          <strong>{{ item.name }}</strong>
          <small>{{ formatFileSize(item.size) }}</small>
        </span>
      </button>
    </template>
  </div>
</template>

<style scoped>
.chat-attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}

.chat-attachment__image {
  width: 120px;
  height: 90px;
  cursor: zoom-in;
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.chat-attachment__file {
  display: flex;
  gap: 8px;
  align-items: center;
  max-width: 260px;
  padding: 8px 10px;
  text-align: left;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.chat-attachment__file:hover {
  border-color: var(--mb-accent);
}

.chat-attachment__icon {
  flex: none;
  font-size: 18px;
  color: var(--mb-accent);
}

.chat-attachment__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.chat-attachment__meta strong {
  overflow: hidden;
  font-size: 11px;
  font-weight: 500;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-attachment__meta small {
  font-size: 10px;
  color: var(--mb-text-muted);
}
</style>
