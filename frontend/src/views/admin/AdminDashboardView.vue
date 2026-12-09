<script setup>
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { adminOverview } from '@/mock/admin/overview'
</script>

<template>
  <section class="admin-dashboard mb-page">
    <PageHeader title="管理工作台" description="平台运行概览、待办事项与系统状态">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="dashboard-stats">
      <StatCard
        v-for="item in adminOverview.stats"
        :key="item.key"
        :title="item.label"
        :value="item.value"
        :unit="item.unit"
        :trend="item.trend"
        :icon="item.icon"
        :tone="item.tone"
      />
    </section>

    <section class="mb-panel status-panel">
      <header class="panel-head">
        <h2>系统状态</h2>
        <span class="panel-hint">模拟运行状态，仅用于界面演示</span>
      </header>
      <div class="status-grid">
        <div v-for="item in adminOverview.systemStatus" :key="item.name" class="status-item">
          <div class="status-item__head">
            <span class="status-dot"></span>
            <strong>{{ item.name }}</strong>
            <StatusTag :status="item.status" />
          </div>
          <p class="status-item__note">{{ item.note }}</p>
        </div>
      </div>
    </section>

    <div class="dashboard-columns">
      <section class="mb-panel panel">
        <header class="panel-head">
          <h2>待审核专家</h2>
          <RouterLink class="panel-link" to="/experts-admin">
            前往处理
            <el-icon><ArrowRight /></el-icon>
          </RouterLink>
        </header>

        <ul class="pending-list">
          <li v-for="item in adminOverview.pendingExperts" :key="item.id" class="pending-item">
            <span class="pending-avatar">{{ item.name.slice(0, 1) }}</span>
            <div class="pending-main">
              <p class="pending-name">
                {{ item.name }}
                <span class="pending-dept">{{ item.title }} · {{ item.department }}</span>
              </p>
              <p class="pending-meta">
                {{ item.organization }} · 申请于 {{ item.appliedAt }}
              </p>
            </div>
            <StatusTag :status="item.status" />
          </li>
        </ul>

        <p v-if="!adminOverview.pendingExperts.length" class="panel-empty">暂无待审核专家。</p>
      </section>

      <section class="mb-panel panel">
        <header class="panel-head">
          <h2>最近审计日志</h2>
          <RouterLink class="panel-link" to="/audit-logs">
            查看全部
            <el-icon><ArrowRight /></el-icon>
          </RouterLink>
        </header>

        <ul class="log-list">
          <li v-for="item in adminOverview.recentLogs" :key="item.id" class="log-item">
            <span class="log-time">{{ item.time.slice(5) }}</span>
            <div class="log-main">
              <p class="log-action">
                {{ item.operator }} · {{ item.action }}
              </p>
              <p class="log-meta">{{ item.module }} · {{ item.target }}</p>
            </div>
            <StatusTag :status="item.result" />
          </li>
        </ul>
      </section>
    </div>
  </section>
</template>

<style scoped>
.admin-dashboard {
  padding-bottom: 8px;
}

.dashboard-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.panel {
  padding: 20px 22px;
}

.panel-head {
  display: flex;
  gap: 10px;
  align-items: baseline;
  justify-content: space-between;
  padding-bottom: 14px;
  margin-bottom: 14px;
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

.status-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.status-item {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.status-item__head {
  display: flex;
  gap: 8px;
  align-items: center;
}

.status-item__head strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.status-item__head :deep(.el-tag) {
  margin-left: auto;
}

.status-dot {
  width: 7px;
  height: 7px;
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.status-item__note {
  margin: 6px 0 0 15px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.dashboard-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.pending-list,
.log-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
}

.pending-item {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.pending-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.pending-main {
  flex: 1;
  min-width: 0;
}

.pending-name {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.pending-dept {
  margin-left: 6px;
  font-size: 11px;
  font-weight: 400;
  color: var(--mb-text-muted);
}

.pending-meta {
  margin: 3px 0 0;
  overflow: hidden;
  font-size: 11px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log-item {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 9px 0;
  border-bottom: 1px dashed var(--mb-border);
}

.log-item:last-child {
  border-bottom: none;
}

.log-time {
  flex: none;
  font-size: 11px;
  color: var(--mb-text-muted);
  font-variant-numeric: tabular-nums;
}

.log-main {
  flex: 1;
  min-width: 0;
}

.log-action {
  margin: 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--mb-text);
}

.log-meta {
  margin: 3px 0 0;
  overflow: hidden;
  font-size: 11px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-empty {
  margin: 0;
  padding: 16px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
  text-align: center;
}

@media (max-width: 1320px) {
  .dashboard-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .dashboard-columns,
  .status-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
