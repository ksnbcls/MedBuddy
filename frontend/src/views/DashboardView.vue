<script setup>
import { computed } from 'vue'
import { ElMessage } from 'element-plus'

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

// 以下统计、待办与会诊记录均为演示数据，仅用于展示页面布局
const stats = [
  {
    key: 'cases',
    label: '病例总数',
    value: '1,286',
    unit: '例',
    trend: '较上周 +6.4%',
    icon: 'FolderOpened',
    tone: 'teal',
  },
  {
    key: 'mdt',
    label: '待处理会诊',
    value: '12',
    unit: '项',
    trend: '其中加急 3 项',
    icon: 'ChatLineSquare',
    tone: 'amber',
  },
  {
    key: 'reports',
    label: '待审核报告',
    value: '8',
    unit: '份',
    trend: '今日新增 2 份',
    icon: 'DocumentChecked',
    tone: 'violet',
  },
  {
    key: 'today',
    label: '今日新增病例',
    value: '23',
    unit: '例',
    trend: '较昨日 +4 例',
    icon: 'DataLine',
    tone: 'slate',
  },
]

const todos = [
  {
    id: 1,
    type: '会诊邀请',
    title: '呼吸内科 · 张明远的会诊邀请',
    time: '今天 14:30',
    level: 'danger',
  },
  {
    id: 2,
    type: '报告审核',
    title: '胸部 CT 报告待复核（3 份）',
    time: '今天 16:00',
    level: 'warning',
  },
  {
    id: 3,
    type: '病例随访',
    title: '糖尿病复诊随访提醒（5 位患者）',
    time: '明天 09:00',
    level: 'info',
  },
  {
    id: 4,
    type: '意见冲突',
    title: '两版诊断意见存在分歧，等待裁决',
    time: '待处理',
    level: 'danger',
  },
]

const records = [
  {
    id: 'MDT-20260312-01',
    patient: '王建国',
    topic: '反复胸痛伴气短 2 周',
    experts: '王医生 · 赵主任',
    status: '进行中',
    statusType: 'primary',
    time: '今天 10:20',
  },
  {
    id: 'MDT-20260312-02',
    patient: '李秀兰',
    topic: '甲状腺结节性质评估',
    experts: '王医生 · 陈副主任',
    status: '待专家确认',
    statusType: 'warning',
    time: '今天 09:05',
  },
  {
    id: 'MDT-20260311-07',
    patient: '周志强',
    topic: '慢性肾病分期与用药调整',
    experts: '孙主任 · 王医生',
    status: '已完成',
    statusType: 'success',
    time: '昨天 16:40',
  },
  {
    id: 'MDT-20260311-03',
    patient: '陈晓梅',
    topic: '不明原因发热的鉴别诊断',
    experts: '王医生 · 刘主任 · 赵主任',
    status: '已归档',
    statusType: 'info',
    time: '昨天 11:15',
  },
]

function notifyDemo() {
  ElMessage.info('演示数据：该操作尚未接入业务功能')
}
</script>

<template>
  <section class="dashboard mb-page">
    <header class="welcome mb-panel">
      <div class="welcome__body">
        <div class="welcome__meta">
          <el-tag size="small" effect="plain" round class="welcome__role">医生/专家端 · 工作台</el-tag>
          <span class="welcome__date">{{ today }}</span>
        </div>
        <h1 class="welcome__title">{{ greeting }}，欢迎回到 MedBuddy</h1>
        <p class="welcome__desc">
          这里汇总今天的病例、会诊与报告待办，帮助你快速进入工作状态。
        </p>
      </div>

      <div class="welcome__demo">
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
        <span>当前为演示账号，统计与列表均为模拟数据</span>
      </div>
    </header>

    <section class="stat-grid">
      <article
        v-for="item in stats"
        :key="item.key"
        class="stat-card mb-panel"
        :class="`stat-card--${item.tone}`"
      >
        <div class="stat-card__top">
          <span class="stat-card__icon">
            <el-icon :size="18"><component :is="item.icon" /></el-icon>
          </span>
          <span class="stat-card__label">{{ item.label }}</span>
        </div>
        <p class="stat-card__value">
          {{ item.value }}<span class="stat-card__unit">{{ item.unit }}</span>
        </p>
        <p class="stat-card__trend">{{ item.trend }}</p>
      </article>
    </section>

    <div class="dashboard__columns">
      <section class="panel mb-panel">
        <header class="panel__head">
          <h2 class="panel__title">待办事项</h2>
          <el-tag size="small" effect="plain" round>{{ todos.length }} 项待处理</el-tag>
        </header>

        <ul class="todo-list">
          <li v-for="todo in todos" :key="todo.id" class="todo-item">
            <el-tag :type="todo.level" size="small" effect="plain">{{ todo.type }}</el-tag>
            <div class="todo-item__body">
              <p class="todo-item__title">{{ todo.title }}</p>
              <p class="todo-item__time">{{ todo.time }}</p>
            </div>
            <el-button link size="small" type="primary" @click="notifyDemo">处理</el-button>
          </li>
        </ul>
      </section>

      <section class="panel mb-panel">
        <header class="panel__head">
          <h2 class="panel__title">最近会诊记录</h2>
          <el-button link size="small" type="primary" @click="$router.push('/mdt-records')">
            查看全部
          </el-button>
        </header>

        <ul class="record-list">
          <li v-for="record in records" :key="record.id" class="record-item">
            <div class="record-item__body">
              <p class="record-item__topic">{{ record.topic }}</p>
              <p class="record-item__meta">
                {{ record.patient }} · {{ record.experts }} · {{ record.time }}
              </p>
            </div>
            <el-tag :type="record.statusType" size="small" effect="plain" round>
              {{ record.status }}
            </el-tag>
          </li>
        </ul>
      </section>
    </div>

    <p class="dashboard__note">
      页面中的统计数字、待办与会诊记录均为演示数据，用于展示布局层级，暂未接入真实业务接口。
    </p>
  </section>
</template>

<style scoped>
.dashboard {
  padding-bottom: 8px;
}

.welcome {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 24px 26px;
  background:
    radial-gradient(120% 160% at 100% 0%, var(--mb-accent-soft), transparent 62%),
    var(--mb-surface);
}

.welcome__meta {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 12px;
}

.welcome__role {
  color: var(--mb-accent);
  border-color: var(--mb-accent);
}

.welcome__date {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.welcome__title {
  margin: 0 0 8px;
  font-size: 22px;
  font-weight: 600;
  color: var(--mb-text);
}

.welcome__desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.welcome__demo {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 8px;
  align-items: flex-end;
  max-width: 220px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
  text-align: right;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 20px;
}

.stat-card__top {
  display: flex;
  gap: 10px;
  align-items: center;
}

.stat-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
}

.stat-card--teal .stat-card__icon {
  color: var(--mb-tone-teal);
  background-color: var(--mb-tone-teal-bg);
}

.stat-card--amber .stat-card__icon {
  color: var(--mb-tone-amber);
  background-color: var(--mb-tone-amber-bg);
}

.stat-card--violet .stat-card__icon {
  color: var(--mb-tone-violet);
  background-color: var(--mb-tone-violet-bg);
}

.stat-card--slate .stat-card__icon {
  color: var(--mb-tone-slate);
  background-color: var(--mb-tone-slate-bg);
}

.stat-card__label {
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.stat-card__value {
  font-size: 28px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.stat-card__unit {
  margin-left: 4px;
  font-size: 12px;
  font-weight: 400;
  color: var(--mb-text-muted);
}

.stat-card__trend {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.dashboard__columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
  gap: 16px;
}

.panel {
  padding: 20px 22px;
}

.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.panel__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.todo-item,
.record-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 13px 0;
  border-bottom: 1px dashed var(--mb-border);
}

.todo-item:last-child,
.record-item:last-child {
  border-bottom: none;
}

.todo-item__body,
.record-item__body {
  flex: 1;
  min-width: 0;
}

.todo-item__title,
.record-item__topic {
  overflow: hidden;
  font-size: 14px;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.todo-item__time,
.record-item__meta {
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.record-item {
  align-items: center;
}

.dashboard__note {
  padding: 0 2px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

@media (max-width: 1320px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1200px) {
  .dashboard__columns {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1080px) {
  .welcome {
    flex-direction: column;
    gap: 16px;
  }

  .welcome__demo {
    align-items: flex-start;
    max-width: none;
    text-align: left;
  }
}
</style>
