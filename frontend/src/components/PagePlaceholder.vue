<script setup>
import { FirstAidKit } from '@element-plus/icons-vue'

defineProps({
  title: {
    type: String,
    default: '功能模块',
  },
  description: {
    type: String,
    default: '',
  },
})
</script>

<template>
  <section class="placeholder">
    <div class="placeholder__card mb-panel">
      <div class="placeholder__icon">
        <el-icon :size="26"><FirstAidKit /></el-icon>
      </div>

      <el-tag class="placeholder__tag" size="small" effect="plain" round>模块建设中</el-tag>

      <h1 class="placeholder__title">{{ title }}</h1>
      <p class="placeholder__desc">{{ description || '该模块尚未开发，将在后续阶段逐步接入。' }}</p>

      <p class="placeholder__hint">
        本阶段完成公共框架、主题系统与医生/专家工作台，其余页面统一使用占位页。
      </p>
    </div>
  </section>
</template>

<style scoped>
.placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 56px - 80px);
}

.placeholder__card {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  max-width: 560px;
  padding: 44px 40px;
  text-align: center;
}

.placeholder__icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  margin-bottom: 18px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 16px;
}

.placeholder__tag {
  margin-bottom: 14px;
  color: var(--mb-text-muted);
  border-color: var(--mb-border-strong);
}

.placeholder__title {
  margin: 0 0 10px;
  font-size: 20px;
  font-weight: 600;
  color: var(--mb-text);
}

.placeholder__desc {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.placeholder__hint {
  margin: 18px 0 0;
  padding-top: 16px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
