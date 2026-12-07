<script setup>
import { computed, reactive, ref, watch } from 'vue'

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

const emit = defineEmits(['update:modelValue', 'generate', 'save', 'confirm'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const opinions = computed(() => props.task?.finalOpinions ?? [])
const latest = computed(() => opinions.value[opinions.value.length - 1] ?? null)

const selectedIndex = ref(0)
const current = computed(() => opinions.value[selectedIndex.value] ?? latest.value ?? null)

const readonly = computed(() => props.task?.status === '已归档')
const isConfirmed = computed(() => current.value?.status === '已确认')
const statusType = computed(() => {
  if (current.value?.status === '已确认') return 'success'
  if (current.value?.status === '审核中') return 'primary'
  return 'warning'
})

const editing = ref(false)
const showAiOriginal = ref(false)

const draft = reactive({
  caseSummary: '',
  specialistOpinions: '',
  doctorDiscussion: '',
  analysis: '',
  risks: '',
  followUp: '',
})

function contentOf(opinion) {
  return opinion.reviewContent ?? opinion.content
}

const displayContent = computed(() => {
  if (!current.value) return null
  return showAiOriginal.value ? current.value.content : contentOf(current.value)
})

const canEdit = computed(
  () => Boolean(current.value) && !readonly.value && !isConfirmed.value,
)
const canConfirm = computed(
  () => Boolean(current.value) && current.value.status === '审核中' && !readonly.value,
)
const canRegenerate = computed(
  () =>
    props.canGenerate &&
    !readonly.value &&
    !isConfirmed.value &&
    !current.value?.reviewContent,
)

watch(
  () => [props.modelValue, opinions.value.length],
  ([open]) => {
    if (open && opinions.value.length) {
      selectedIndex.value = opinions.value.length - 1
    }
    editing.value = false
    showAiOriginal.value = false
  },
)

watch(current, () => {
  editing.value = false
  showAiOriginal.value = false
})

function startEdit() {
  const content = contentOf(current.value)
  draft.caseSummary = content.caseSummary
  draft.specialistOpinions = content.specialistOpinions.join('\n')
  draft.doctorDiscussion = content.doctorDiscussion.join('\n')
  draft.analysis = content.analysis
  draft.risks = content.risks.join('\n')
  draft.followUp = content.followUp.join('\n')
  editing.value = true
  showAiOriginal.value = false
}

function splitLines(value) {
  return value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

function saveEdit() {
  emit('save', {
    id: current.value.id,
    content: {
      caseSummary: draft.caseSummary.trim(),
      specialistOpinions: splitLines(draft.specialistOpinions),
      doctorDiscussion: splitLines(draft.doctorDiscussion),
      analysis: draft.analysis.trim(),
      risks: splitLines(draft.risks),
      followUp: splitLines(draft.followUp),
    },
  })
  editing.value = false
}

function cancelEdit() {
  editing.value = false
}
</script>

<template>
  <el-drawer v-model="visible" class="final-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div class="final-head">
        <div class="final-head__main">
          <h2 class="final-head__title">最终综合意见</h2>
          <p class="final-head__meta">{{ task?.topic }}</p>
        </div>
        <el-tag v-if="current" class="final-status" :type="statusType" effect="plain" round>
          AI 生成 · {{ current.status }}
        </el-tag>
      </div>
    </template>

    <div v-if="task" class="final-body">
      <p v-if="!opinions.length" class="final-empty">
        尚未生成最终综合意见。需先完成阶段性总结或推进到总结阶段后，由主智能体整合会诊过程生成。
      </p>

      <template v-else>
        <div class="final-versions">
          <button
            v-for="(item, index) in opinions"
            :key="item.id"
            type="button"
            class="final-version"
            :class="{ 'final-version--active': index === selectedIndex }"
            @click="selectedIndex = index"
          >
            <span>版本 {{ item.version }}</span>
            <span class="final-version__status">{{ item.status }}</span>
          </button>
        </div>

        <div v-if="!editing && current.reviewContent" class="final-tabs">
          <button
            type="button"
            class="final-tab"
            :class="{ 'final-tab--active': !showAiOriginal }"
            @click="showAiOriginal = false"
          >
            医生审核版本
          </button>
          <button
            type="button"
            class="final-tab"
            :class="{ 'final-tab--active': showAiOriginal }"
            @click="showAiOriginal = true"
          >
            AI 原始版本
          </button>
        </div>

        <p v-if="current" class="final-meta">
          生成时间：{{ current.createdAt }} · 关联会诊：{{ current.taskId }}
          <span class="final-meta__source">来源：{{ current.source }}</span>
        </p>
        <p v-if="current?.reviewedAt" class="final-meta">
          审核医生：{{ current.reviewedBy }} · {{ current.reviewedAt }}
        </p>
        <p v-if="current?.confirmedAt" class="final-meta final-meta--done">
          确认医生：{{ current.confirmedBy }} · {{ current.confirmedAt }} · 版本 {{ current.version }}
        </p>

        <p v-if="readonly" class="final-banner">该会诊已归档，最终综合意见只读。</p>
        <p v-else-if="isConfirmed" class="final-banner final-banner--done">
          最终意见已确认，不可修改。
        </p>
        <p v-else-if="current?.status === '待医生审核'" class="final-banner">
          请先「编辑审核」并保存审核版本，再确认最终意见。
        </p>

        <template v-if="editing">
          <section class="final-section">
            <h3>病例摘要</h3>
            <textarea v-model="draft.caseSummary" class="final-edit-input" rows="3"></textarea>
          </section>
          <section class="final-section">
            <h3>专科分析意见</h3>
            <textarea
              v-model="draft.specialistOpinions"
              class="final-edit-input"
              rows="4"
              placeholder="每行一条"
            ></textarea>
          </section>
          <section class="final-section">
            <h3>医生讨论意见</h3>
            <textarea
              v-model="draft.doctorDiscussion"
              class="final-edit-input"
              rows="4"
              placeholder="每行一条"
            ></textarea>
          </section>
          <section class="final-section">
            <h3>综合分析与建议</h3>
            <textarea v-model="draft.analysis" class="final-edit-input" rows="3"></textarea>
          </section>
          <section class="final-section">
            <h3>尚存分歧与风险</h3>
            <textarea
              v-model="draft.risks"
              class="final-edit-input"
              rows="3"
              placeholder="每行一条"
            ></textarea>
          </section>
          <section class="final-section">
            <h3>后续建议</h3>
            <textarea
              v-model="draft.followUp"
              class="final-edit-input"
              rows="3"
              placeholder="每行一条"
            ></textarea>
          </section>
        </template>

        <template v-else-if="displayContent">
          <section class="final-section">
            <h3>病例摘要</h3>
            <p class="final-text">{{ displayContent.caseSummary }}</p>
          </section>
          <section class="final-section">
            <h3>专科分析意见</h3>
            <ul class="final-list">
              <li v-for="item in displayContent.specialistOpinions" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section class="final-section">
            <h3>医生讨论意见</h3>
            <ul class="final-list">
              <li v-for="item in displayContent.doctorDiscussion" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section class="final-section">
            <h3>综合分析与建议</h3>
            <p class="final-text">{{ displayContent.analysis }}</p>
          </section>
          <section class="final-section">
            <h3>尚存分歧与风险</h3>
            <ul class="final-list final-list--risk">
              <li v-for="item in displayContent.risks" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section class="final-section">
            <h3>后续建议</h3>
            <ul class="final-list">
              <li v-for="item in displayContent.followUp" :key="item">{{ item }}</li>
            </ul>
          </section>
        </template>
      </template>

      <p class="final-note">最终综合意见由 AI 模拟生成，医生审核确认后作为会诊归档内容。</p>
    </div>

    <template #footer>
      <div class="final-actions">
        <el-button
          v-if="!opinions.length"
          type="primary"
          :disabled="!canGenerate"
          @click="$emit('generate')"
        >
          生成最终综合意见
        </el-button>

        <template v-else>
          <el-button v-if="canEdit && !editing" type="primary" plain @click="startEdit">
            编辑审核
          </el-button>
          <template v-if="editing">
            <el-button type="primary" @click="saveEdit">保存修改</el-button>
            <el-button @click="cancelEdit">取消</el-button>
          </template>
          <el-button
            v-if="canEdit && !editing"
            :disabled="!canRegenerate"
            @click="$emit('generate')"
          >
            重新生成
          </el-button>
          <el-button
            v-if="canEdit && !editing"
            type="success"
            :disabled="!canConfirm"
            @click="$emit('confirm', current.id)"
          >
            确认最终意见
          </el-button>
        </template>

        <el-button @click="visible = false">关闭</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.final-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.final-head__title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.final-head__meta {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.final-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.final-empty {
  margin: 0;
  padding: 24px 16px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.final-versions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.final-version {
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

.final-version--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.final-version__status {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.final-version--active .final-version__status {
  color: var(--mb-accent);
}

.final-tabs {
  display: flex;
  gap: 6px;
  padding: 3px;
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.final-tab {
  flex: 1;
  padding: 5px 10px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  border-radius: 999px;
}

.final-tab--active {
  color: var(--mb-text);
  background-color: var(--mb-surface);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}

.final-meta {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.final-meta__source {
  display: block;
  margin-top: 2px;
}

.final-meta--done {
  color: var(--el-color-success);
}

.final-banner {
  margin: 0;
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border-left: 3px solid var(--mb-accent);
  border-radius: 4px;
}

.final-banner--done {
  border-left-color: var(--el-color-success);
}

.final-section h3 {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.final-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
}

.final-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.final-list--risk li::marker {
  color: var(--el-color-danger);
}

.final-edit-input {
  width: 100%;
  padding: 8px 10px;
  font: inherit;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  outline: none;
  resize: vertical;
}

.final-edit-input:focus {
  border-color: var(--mb-accent);
}

.final-note {
  margin: 8px 0 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

.final-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: flex-end;
}
</style>
