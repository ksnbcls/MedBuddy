<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import { cloneSettings } from '@/mock/admin/settings'

const settings = ref(cloneSettings())

function resetSettings() {
  settings.value = cloneSettings()
  ElMessage.success('已恢复默认设置（本地演示）')
}

function saveSettings() {
  ElMessage.success('系统设置已保存（本地演示，不会提交后端）')
}
</script>

<template>
  <section class="admin-settings mb-page">
    <PageHeader title="系统设置" description="配置平台基础参数、通知策略与安全规则">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>基础参数</h2>
        <span class="panel-hint">平台展示名称与流程时限</span>
      </header>
      <div class="setting-grid">
        <div class="setting-field setting-field--wide">
          <label for="platform-name">平台名称</label>
          <el-input id="platform-name" v-model="settings.basic.platformName" maxlength="40" />
        </div>
        <div class="setting-field">
          <label>会诊超时时间（分钟）</label>
          <el-input-number
            v-model="settings.basic.mdtTimeout"
            :min="10"
            :max="120"
            :step="5"
          />
        </div>
        <div class="setting-field">
          <label>会诊报告审核时限（小时）</label>
          <el-input-number
            v-model="settings.basic.reportReviewHours"
            :min="4"
            :max="72"
            :step="4"
          />
        </div>
        <div class="setting-field setting-field--switch">
          <div class="setting-copy">
            <p class="setting-title">维护模式</p>
            <p class="setting-desc">开启后仅管理员可访问管理端（演示开关）</p>
          </div>
          <el-switch v-model="settings.basic.maintenanceMode" />
        </div>
      </div>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>通知配置</h2>
        <span class="panel-hint">管理员接收的系统提醒</span>
      </header>
      <div class="switch-list">
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">专家入驻申请提醒</p>
            <p class="setting-desc">有新的专家申请时发送通知</p>
          </div>
          <el-switch v-model="settings.notifications.expertApply" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">会诊报告审核超时提醒</p>
            <p class="setting-desc">会诊报告超过审核时限时发送通知</p>
          </div>
          <el-switch v-model="settings.notifications.reportOverdue" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">系统异常告警</p>
            <p class="setting-desc">服务状态异常时发送告警</p>
          </div>
          <el-switch v-model="settings.notifications.systemAlert" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">每周运营摘要</p>
            <p class="setting-desc">每周一发送平台运行摘要</p>
          </div>
          <el-switch v-model="settings.notifications.weeklyDigest" />
        </div>
      </div>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>安全策略</h2>
        <span class="panel-hint">登录与密码规则</span>
      </header>
      <div class="setting-grid">
        <div class="setting-field">
          <label>登录失败锁定次数</label>
          <el-input-number v-model="settings.security.loginFailLimit" :min="3" :max="10" />
        </div>
        <div class="setting-field">
          <label>密码有效期（天）</label>
          <el-input-number
            v-model="settings.security.passwordExpireDays"
            :min="30"
            :max="180"
            :step="30"
          />
        </div>
        <div class="setting-field setting-field--switch">
          <div class="setting-copy">
            <p class="setting-title">强制多因素认证</p>
            <p class="setting-desc">管理员登录时要求二次验证（演示开关）</p>
          </div>
          <el-switch v-model="settings.security.forceMfa" />
        </div>
      </div>
    </section>

    <div class="page-actions">
      <el-button @click="resetSettings">恢复默认</el-button>
      <el-button type="primary" @click="saveSettings">保存设置</el-button>
    </div>
  </section>
</template>

<style scoped>
.admin-settings {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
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

.setting-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px 24px;
}

.setting-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.setting-field label {
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.setting-field--wide {
  grid-column: span 2;
}

.setting-field--switch {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0;
}

.setting-copy {
  min-width: 0;
}

.setting-title {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.setting-desc {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.switch-list {
  display: flex;
  flex-direction: column;
}

.setting-row {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--mb-border);
}

.setting-row:last-child {
  border-bottom: none;
}

.page-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}

@media (max-width: 1080px) {
  .setting-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .setting-field--wide {
    grid-column: span 2;
  }
}

@media (max-width: 720px) {
  .setting-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .setting-field--wide {
    grid-column: auto;
  }
}
</style>
