<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import PatientConsultationRecords from './PatientConsultationRecords.vue'
import PatientMdtCenterView from './PatientMdtCenterView.vue'
import { useAuthStore } from '@/stores/auth'

const TAB_KEYS = ['records', 'mdt']
const TAB_ITEMS = [
  { key: 'records', label: '问诊记录' },
  { key: 'mdt', label: '会诊中心' },
]

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

function tabFromQuery(value) {
  const raw = Array.isArray(value) ? value[0] : value
  return TAB_KEYS.includes(raw) ? raw : 'records'
}

const activeTab = ref(tabFromQuery(route.query.tab))
const headerTag = computed(() => {
  if (activeTab.value === 'records') {
    return authStore.isPreviewSession
      ? { label: 'Mock 预览', type: 'info' }
      : { label: '真实 API', type: 'success' }
  }
  return { label: '演示数据', type: 'warning' }
})

function selectTab(key) {
  if (!TAB_KEYS.includes(key)) return
  activeTab.value = key
  if (route.query.tab === key) return
  router
    .replace({ name: 'my-treatment', query: { ...route.query, tab: key } })
    .catch(() => {})
}

watch(
  () => route.query.tab,
  (value) => {
    activeTab.value = tabFromQuery(value)
  },
)
</script>

<template>
  <section class="patient-treatment mb-page">
    <PageHeader
      title="我的诊疗"
      description="集中查看 AI 问诊记录与多学科会诊安排"
    >
      <template #actions>
        <el-tag :type="headerTag.type" effect="plain" round>
          {{ headerTag.label }}
        </el-tag>
      </template>
    </PageHeader>

    <nav class="care-tabs" aria-label="我的诊疗分类">
      <button
        v-for="tab in TAB_ITEMS"
        :key="tab.key"
        type="button"
        class="care-tab"
        :class="{ 'care-tab--active': activeTab === tab.key }"
        @click="selectTab(tab.key)"
      >
        {{ tab.label }}
      </button>
    </nav>

    <PatientConsultationRecords v-if="activeTab === 'records'" />
    <PatientMdtCenterView v-else embedded />
  </section>
</template>

<style scoped>
.patient-treatment {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.care-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: flex-start;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.care-tab {
  padding: 7px 16px;
  font-size: 13px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.care-tab:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
}

.care-tab--active {
  font-weight: 600;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}
</style>
