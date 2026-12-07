<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  task: {
    type: Object,
    default: null,
  },
  canGenerate: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'generate', 'confirm'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const summaries = computed(() => props.task?.summaries ?? [])
const latest = computed(() => summaries.value[summaries.value.length - 1] ?? null)
const readonly = computed(() => props.task?.status === '已完成')

const selectedIndex = ref(0)
const current = computed(() => summaries.value[selectedIndex.value] ?? latest.value ?? null)

watch(
  () => [props.modelValue, summaries.value.length],
  ([open]) => {
    if (open && summaries.value.length) selectedIndex.value = summaries.value.length - 1
  },
)

const canConfirm = computed(
  () => !readonly.value && latest.value?.status === '待医生确认',
)
</script>

<template>
  <el-drawer v-model="visible" class="summary-drawer" size="720px" :append-to-body="false">
    <template #header>
      <div class="summary-head">
        <div class="summary-head__main">
          <h2 class="summary-head__title">阶段性总结</h2>
          <p class="summary-head__meta">{{ task?.topic }}</p>
        </div>
        <el-tag
          v-if="current"
          class="summary-status"
          :type="current.status === '已确认' ? 'success' : 'warning'"
          effect="plain"
          round
        >
          AI 生成 · {{ current.status }}
        </el-tag>
      </div>
    </template>

    <div v-if="task" class="summary-body">
      <p v-if="!summaries.length" class="summary-empty">
        尚未生成阶段性总结。点击下方「生成阶段性总结」基于当前讨论生成演示总结。
      </p>

      <template v-else>
        <div class="summary-versions">
          <button
            v-for="(item, index) in summaries"
            :key="item.id"
            type="button"
            class="summary-version"
            :class="{ 'summary-version--active': index === selectedIndex }"
            @click="selectedIndex = index"
          >
            <span>版本 {{ item.version }}</span>
            <span class="summary-version__status">{{ item.status }}</span>
          </button>
        </div>

        <p v-if="current" class="summary-meta">
          生成时间：{{ current.createdAt }}
          <span v-if="current.confirmedAt"> · 确认时间：{{ current.confirmedAt }}</span>
        </p>

        <template v-if="current">
          <section class="summary-section">
            <h3>当前讨论概况</h3>
            <p class="summary-text">{{ current.content.overview }}</p>
          </section>

          <section class="summary-section">
            <h3>已形成的共识</h3>
            <ul class="summary-list">
              <li v-for="item in current.content.consensus" :key="item">{{ item }}</li>
            </ul>
          </section>

          <section class="summary-section">
            <h3>存在的意见分歧</h3>
            <ul v-if="current.content.disagreements.length" class="summary-list">
              <li v-for="item in current.content.disagreements" :key="item">{{ item }}</li>
            </ul>
            <p v-else class="summary-text summary-text--muted">暂无未解决的分歧。</p>
          </section>

          <section class="summary-section">
            <h3>待解决问题</h3>
            <ul v-if="current.content.openQuestions.length" class="summary-list">
              <li v-for="item in current.content.openQuestions" :key="item">{{ item }}</li>
            </ul>
            <p v-else class="summary-text summary-text--muted">暂无待解决问题。</p>
          </section>

          <section class="summary-section">
            <h3>下一步建议</h3>
            <ul class="summary-list">
              <li v-for="item in current.content.nextSteps" :key="item">{{ item }}</li>
            </ul>
          </section>
        </template>
      </template>

      <p class="summary-note">总结由 AI 模拟生成，仅用于演示，需医生确认后生效。</p>
    </div>

    <template #footer>
      <div class="summary-actions">
        <el-button
          v-if="!summaries.length"
          type="primary"
          :disabled="!canGenerate"
          @click="$emit('generate')"
        >
          生成阶段性总结
        </el-button>
        <el-button v-else :disabled="!canGenerate" @click="$emit('generate')">
          重新生成
        </el-button>
        <el-button v-if="canConfirm" type="success" @click="$emit('confirm')">
          确认总结
        </el-button>
        <el-button @click="visible = false">关闭</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.summary-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.summary-head__title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.summary-head__meta {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.summary-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.summary-empty {
  margin: 0;
  padding: 24px 16px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.summary-versions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.summary-version {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 5px 10px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border: 1px solid var(--mb-border);
  border-radius: 999px;
}

.summary-version--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.summary-version__status {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.summary-version--active .summary-version__status {
  color: var(--mb-accent);
}

.summary-meta {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.summary-section h3 {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.summary-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
}

.summary-text--muted {
  color: var(--mb-text-muted);
}

.summary-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.summary-note {
  margin: 8px 0 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

.summary-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}
</style>
