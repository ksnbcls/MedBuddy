<script setup>
import { computed } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import { getPatientHomeData } from '@/mock/patient/patientData'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const patient = computed(() => authStore.currentPatientProfile)
const home = computed(() => getPatientHomeData(patient.value?.id))

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const today = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long',
}).format(new Date())

const stats = computed(() => [
  {
    key: 'lastVisit',
    label: '最近就诊',
    value: home.value?.lastVisit ? home.value.lastVisit.slice(5, 10) : '—',
    unit: '',
    trend: home.value?.lastVisit
      ? `${home.value.lastVisit.slice(0, 10)} · 心血管内科`
      : '暂无就诊记录',
    icon: 'Calendar',
    tone: 'teal',
  },
  {
    key: 'followUp',
    label: '待复诊',
    value: home.value ? 1 : 0,
    unit: '项',
    trend: home.value
      ? `${home.value.followUp.date} · ${home.value.followUp.department}`
      : '暂无复诊安排',
    icon: 'AlarmClock',
    tone: 'amber',
  },
  {
    key: 'reports',
    label: '未读报告',
    value: home.value?.unreadReports ?? 0,
    unit: '份',
    trend: home.value ? '报告待查看' : '暂无未读报告',
    icon: 'Document',
    tone: 'violet',
  },
  {
    key: 'medication',
    label: '用药提醒',
    value: home.value?.medicationTimesPerDay ?? 0,
    unit: '次',
    trend: home.value ? '今日建议服药次数' : '暂无用药提醒',
    icon: 'Bell',
    tone: 'slate',
  },
])

const quickActions = [
  {
    path: '/consultation',
    title: 'AI 问诊',
    desc: '描述症状，获得初步健康建议',
    icon: 'ChatDotRound',
  },
  {
    path: '/my-treatment',
    title: '我的诊疗',
    desc: '查看问诊记录、病例与会诊安排',
    icon: 'ChatLineSquare',
  },
  {
    path: '/reports',
    title: '我的报告',
    desc: '查看问诊报告与会诊报告',
    icon: 'Document',
  },
]
</script>

<template>
  <section class="patient-home mb-page">
    <PageHeader title="首页" description="查看健康概览、就诊动态与快捷服务">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="welcome mb-panel">
      <div class="welcome__main">
        <div class="welcome__badges">
          <span class="health-pill">{{ home?.healthStatus?.label ?? '待完善' }}</span>
          <span class="welcome__note">
            {{ home?.healthStatus?.note ?? '完善健康档案后可获得更精准的健康建议' }}
          </span>
        </div>
        <h1 class="welcome__title">{{ greeting }}，{{ patient?.name }}</h1>
        <p class="welcome__date">{{ today }}</p>
        <p class="welcome__tip">
          {{ home?.healthTip ?? '您还没有就诊记录，可以先通过 AI 问诊描述症状，或完善个人健康档案。' }}
        </p>
      </div>

      <div class="welcome__side">
        <div class="welcome__metric">
          <span>最近就诊</span>
          <strong>{{ home?.lastVisit ?? '暂无就诊记录' }}</strong>
        </div>
        <div class="welcome__metric">
          <span>下次复诊</span>
          <strong v-if="home">{{ home.followUp.date }} · {{ home.followUp.department }}</strong>
          <strong v-else>暂无复诊安排</strong>
        </div>
      </div>
    </section>

    <section class="home-stats">
      <StatCard
        v-for="item in stats"
        :key="item.key"
        :title="item.label"
        :value="item.value"
        :unit="item.unit"
        :trend="item.trend"
        :icon="item.icon"
        :tone="item.tone"
      />
    </section>

    <section class="quick-actions">
      <RouterLink
        v-for="item in quickActions"
        :key="item.path"
        :to="item.path"
        class="quick-card mb-panel"
      >
        <span class="quick-card__icon">
          <el-icon :size="18"><component :is="item.icon" /></el-icon>
        </span>
        <span class="quick-card__text">
          <strong class="quick-card__title">{{ item.title }}</strong>
          <small class="quick-card__desc">{{ item.desc }}</small>
        </span>
        <el-icon class="quick-card__arrow"><ArrowRight /></el-icon>
      </RouterLink>
    </section>

    <div class="home-columns">
      <section class="mb-panel panel">
        <header class="panel-head">
          <h2>健康信息</h2>
          <span class="panel-hint">来自个人健康档案</span>
        </header>

        <div class="health-block">
          <h3>慢性疾病</h3>
          <div v-if="patient?.chronicDiseases?.length" class="tag-row">
            <el-tag
              v-for="item in patient.chronicDiseases"
              :key="item"
              size="small"
              effect="plain"
              round
            >
              {{ item }}
            </el-tag>
          </div>
          <p v-else class="empty-hint">暂无记录</p>
        </div>

        <div class="health-block">
          <h3>过敏史</h3>
          <div v-if="patient?.allergies?.length" class="tag-row">
            <el-tag
              v-for="item in patient.allergies"
              :key="item"
              size="small"
              type="danger"
              effect="plain"
              round
            >
              {{ item }}
            </el-tag>
          </div>
          <p v-else class="empty-hint">暂无记录</p>
        </div>

        <div class="health-metrics">
          <div class="health-metric">
            <span>身高</span>
            <strong>{{ patient?.height || '未填写' }}</strong>
          </div>
          <div class="health-metric">
            <span>体重</span>
            <strong>{{ patient?.weight || '未填写' }}</strong>
          </div>
          <div class="health-metric">
            <span>血型</span>
            <strong>{{ patient?.bloodType || '未填写' }}</strong>
          </div>
        </div>

        <div class="health-block health-block--history">
          <h3>既往病史</h3>
          <ul v-if="patient?.medicalHistory?.length" class="history-list">
            <li v-for="item in patient.medicalHistory" :key="item">{{ item }}</li>
          </ul>
          <p v-else class="empty-hint">暂无记录</p>
        </div>
      </section>

      <section class="mb-panel panel">
        <header class="panel-head">
          <h2>就诊动态</h2>
          <RouterLink class="panel-link" to="/my-treatment">
            查看全部
            <el-icon><ArrowRight /></el-icon>
          </RouterLink>
        </header>

        <el-timeline v-if="home?.visits?.length" class="visit-timeline">
          <el-timeline-item
            v-for="item in home.visits"
            :key="item.id"
            :timestamp="item.date"
            placement="top"
            :type="item.tagType === 'warning' ? 'warning' : 'primary'"
          >
            <div class="visit-item">
              <div class="visit-item__head">
                <strong>{{ item.title }}</strong>
                <el-tag :type="item.tagType" size="small" effect="plain" round>
                  {{ item.tag }}
                </el-tag>
              </div>
              <p class="visit-item__meta">{{ item.department }}</p>
            </div>
          </el-timeline-item>
        </el-timeline>

        <div v-else class="empty-state">
          <p class="empty-state__title">暂无就诊记录</p>
          <p class="empty-state__desc">完成首次 AI 问诊后，就诊动态会显示在这里。</p>
          <RouterLink class="empty-state__link" to="/consultation">前往 AI 问诊</RouterLink>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.patient-home {
  padding-bottom: 8px;
}

/* 欢迎区 */
.welcome {
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  padding: 26px 28px;
  background:
    radial-gradient(120% 180% at 100% 0%, var(--mb-accent-soft), transparent 58%),
    var(--mb-surface);
}

.welcome__main {
  min-width: 0;
}

.welcome__badges {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 10px;
}

.health-pill {
  padding: 2px 10px;
  font-size: 11px;
  font-weight: 500;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.welcome__note {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.welcome__title {
  margin: 0 0 6px;
  font-size: 24px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--mb-text);
}

.welcome__date {
  margin: 0;
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.welcome__tip {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

.welcome__side {
  display: flex;
  flex: none;
  gap: 28px;
  padding-left: 24px;
  border-left: 1px solid var(--mb-border);
}

.welcome__metric {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.welcome__metric span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.welcome__metric strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

/* 健康概览 */
.home-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

/* 快捷入口 */
.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.quick-card {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 16px 18px;
  color: var(--mb-text);
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.quick-card:hover {
  background-color: var(--mb-surface-muted);
  border-color: var(--mb-accent);
}

.quick-card__icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 10px;
}

.quick-card__text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.quick-card__title {
  font-size: 13px;
  font-weight: 600;
}

.quick-card__desc {
  overflow: hidden;
  font-size: 11px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quick-card__arrow {
  flex: none;
  margin-left: auto;
  color: var(--mb-text-muted);
}

/* 健康信息 + 就诊动态 */
.home-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
  gap: 16px;
  align-items: start;
}

.panel {
  padding: 22px 24px;
}

.panel-head {
  display: flex;
  gap: 10px;
  align-items: baseline;
  justify-content: space-between;
  padding-bottom: 14px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--mb-border);
}

.panel-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.panel-hint {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.panel-link {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  font-size: 12px;
  color: var(--mb-accent);
}

.health-block + .health-block {
  margin-top: 16px;
}

.health-block h3 {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.health-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  padding: 14px 0;
  margin: 16px 0;
  border-top: 1px solid var(--mb-border);
  border-bottom: 1px solid var(--mb-border);
}

.health-metric {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.health-metric span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.health-metric strong {
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text);
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.visit-timeline {
  padding-left: 4px;
}

.visit-item__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.visit-item__head strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.visit-item__meta {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.empty-hint {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.empty-state {
  padding: 24px 0 12px;
  text-align: center;
}

.empty-state__title {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.empty-state__desc {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.empty-state__link {
  display: inline-block;
  margin-top: 10px;
  font-size: 12px;
  color: var(--mb-accent);
}

@media (max-width: 1320px) {
  .home-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .welcome {
    flex-direction: column;
    align-items: flex-start;
    gap: 18px;
  }

  .welcome__side {
    width: 100%;
    padding-left: 0;
    border-left: none;
  }

  .home-columns {
    grid-template-columns: minmax(0, 1fr);
  }

  .quick-actions {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
