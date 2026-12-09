<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { ChatDotRound, CircleCheck, Moon, Phone, Sunny } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import DoctorProfileEditDialog from '@/components/doctor/DoctorProfileEditDialog.vue'
import { defaultPreferences, doctorProfile, maskPhone } from '@/mock/doctor/profile'
import { useAppStore } from '@/stores/app'

const appStore = useAppStore()

const profile = reactive({
  ...doctorProfile,
  specialties: [...doctorProfile.specialties],
})
const preferences = reactive({ ...defaultPreferences })
const editVisible = ref(false)

const maskedPhone = computed(() => maskPhone(profile.phone))
const theme = computed(() => appStore.theme)

function selectTheme(value) {
  appStore.setTheme(value)
}

function handleSave(data) {
  Object.assign(profile, data)
  ElMessage.success('资料已保存（本地演示）')
}
</script>

<template>
  <section class="profile mb-page">
    <PageHeader title="个人中心" description="查看并维护个人资料、账号状态与通知偏好">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="profile-hero mb-panel">
      <div class="hero-identity">
        <span class="hero-avatar">{{ profile.name.slice(0, 1) }}</span>
        <div class="hero-main">
          <div class="hero-name-row">
            <h1 class="hero-name">{{ profile.name }}</h1>
            <span class="status-pill">{{ profile.status }}</span>
          </div>
          <p class="hero-role">{{ profile.title }} · {{ profile.department }}</p>
          <div class="hero-contact">
            <span class="hero-contact__item">
              <el-icon><Phone /></el-icon>
              {{ maskedPhone }}
            </span>
            <span class="hero-contact__item">
              <el-icon><ChatDotRound /></el-icon>
              {{ profile.email }}
            </span>
          </div>
        </div>
      </div>

      <div class="hero-aside">
        <div class="hero-facts">
          <div class="hero-fact">
            <span>工号</span>
            <strong>{{ profile.employeeNo }}</strong>
          </div>
          <div class="hero-fact">
            <span>入职时间</span>
            <strong>{{ profile.joinedAt }}</strong>
          </div>
        </div>
        <el-button class="profile-edit-btn" type="primary" @click="editVisible = true">
          编辑资料
        </el-button>
      </div>
    </section>

    <div class="profile-layout">
      <div class="profile-col">
        <section class="mb-panel panel">
          <header class="panel-head">
            <h2>执业信息</h2>
            <span class="panel-hint">身份与执业基础资料</span>
          </header>

          <dl class="info-grid">
            <div class="info-item">
              <dt>性别</dt>
              <dd>{{ profile.gender }}</dd>
            </div>
            <div class="info-item">
              <dt>所属科室</dt>
              <dd>{{ profile.department }}</dd>
            </div>
            <div class="info-item">
              <dt>职称</dt>
              <dd>{{ profile.title }}</dd>
            </div>
            <div class="info-item">
              <dt>工号</dt>
              <dd>{{ profile.employeeNo }}</dd>
            </div>
            <div class="info-item">
              <dt>入职时间</dt>
              <dd>{{ profile.joinedAt }}</dd>
            </div>
            <div class="info-item">
              <dt>账号状态</dt>
              <dd><span class="status-pill status-pill--inline">{{ profile.status }}</span></dd>
            </div>
          </dl>
        </section>

        <section class="mb-panel panel">
          <header class="panel-head">
            <h2>关于我</h2>
            <span class="panel-hint">个人简介与擅长领域</span>
          </header>

          <div class="about-block">
            <h3>个人简介</h3>
            <p class="about-text">{{ profile.bio }}</p>
          </div>

          <div class="about-block about-block--tags">
            <h3>擅长领域</h3>
            <ul class="specialty-list">
              <li v-for="item in profile.specialties" :key="item" class="specialty-tag">
                {{ item }}
              </li>
            </ul>
          </div>
        </section>
      </div>

      <div class="profile-col">
        <section class="mb-panel panel">
          <header class="panel-head">
            <h2>账号信息</h2>
          </header>

          <div class="account-list">
            <div class="account-row">
              <span>账号角色</span>
              <strong>{{ profile.accountRole }}</strong>
            </div>
            <div class="account-row">
              <span>登录账号</span>
              <strong>{{ profile.loginAccount }}</strong>
            </div>
            <div class="account-row">
              <span>最近登录</span>
              <strong>{{ profile.lastLogin }}</strong>
            </div>
            <div class="account-row">
              <span>账号状态</span>
              <span class="status-pill">{{ profile.status }}</span>
            </div>
          </div>

          <p class="panel-note">密码修改、二次验证等安全能力将在后续版本开放。</p>
        </section>

        <section class="mb-panel panel">
          <header class="panel-head">
            <h2>偏好设置</h2>
            <span class="panel-hint">通知与界面主题</span>
          </header>

          <div class="pref-group">
            <div class="pref-row">
              <div class="pref-copy">
                <p class="pref-title">消息通知</p>
                <p class="pref-desc">会诊邀请、会诊报告审核等站内提醒</p>
              </div>
              <el-switch v-model="preferences.messageNotify" />
            </div>
            <div class="pref-row">
              <div class="pref-copy">
                <p class="pref-title">邮件通知</p>
                <p class="pref-desc">重要会诊与归档结果的邮件推送</p>
              </div>
              <el-switch v-model="preferences.emailNotify" />
            </div>
            <div class="pref-row">
              <div class="pref-copy">
                <p class="pref-title">每周摘要</p>
                <p class="pref-desc">每周一收到工作概览与待办提醒</p>
              </div>
              <el-switch v-model="preferences.weeklyDigest" />
            </div>
          </div>

          <div class="pref-group pref-group--theme">
            <h3 class="pref-group__title">界面主题</h3>
            <div class="theme-options">
              <button
                type="button"
                class="theme-option"
                :class="{ 'theme-option--active': theme === 'dark' }"
                @click="selectTheme('dark')"
              >
                <el-icon><Moon /></el-icon>
                <span>深色主题</span>
                <el-icon v-if="theme === 'dark'" class="theme-check"><CircleCheck /></el-icon>
              </button>
              <button
                type="button"
                class="theme-option"
                :class="{ 'theme-option--active': theme === 'light' }"
                @click="selectTheme('light')"
              >
                <el-icon><Sunny /></el-icon>
                <span>浅色主题</span>
                <el-icon v-if="theme === 'light'" class="theme-check"><CircleCheck /></el-icon>
              </button>
            </div>
            <p class="panel-note">主题偏好会保存到本地，刷新页面后仍然生效。</p>
          </div>
        </section>
      </div>
    </div>

    <DoctorProfileEditDialog v-model="editVisible" :doctor="profile" @save="handleSave" />
  </section>
</template>

<style scoped>
.profile {
  padding-bottom: 8px;
}

/* 医生身份展示区 */
.profile-hero {
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  padding: 26px 28px;
  background:
    radial-gradient(120% 180% at 100% 0%, var(--mb-accent-soft), transparent 58%),
    var(--mb-surface);
}

.hero-identity {
  display: flex;
  gap: 18px;
  align-items: center;
  min-width: 0;
}

.hero-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 76px;
  height: 76px;
  font-size: 30px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 20px;
}

.hero-main {
  min-width: 0;
}

.hero-name-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.hero-name {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: 0.01em;
  color: var(--mb-text);
}

.hero-role {
  margin: 6px 0 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.hero-contact {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  margin-top: 10px;
}

.hero-contact__item {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.hero-contact__item .el-icon {
  color: var(--mb-accent);
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  font-size: 11px;
  font-weight: 500;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.status-pill::before {
  width: 5px;
  height: 5px;
  content: '';
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.status-pill--inline {
  font-size: 12px;
}

.hero-aside {
  display: flex;
  flex: none;
  gap: 22px;
  align-items: center;
}

.hero-facts {
  display: flex;
  gap: 26px;
}

.hero-fact {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.hero-fact span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.hero-fact strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

/* 内容自上而下排列，避免左右栏高度不一致造成底部错位 */
.profile-layout {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.profile-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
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

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px 28px;
  margin: 0;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.info-item dt {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item dd {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text);
  overflow-wrap: break-word;
}

.about-block h3 {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.about-block + .about-block {
  padding-top: 18px;
  margin-top: 18px;
  border-top: 1px solid var(--mb-border);
}

.about-text {
  max-width: 860px;
  margin: 0;
  font-size: 13px;
  line-height: 1.9;
  color: var(--mb-text-secondary);
}

.specialty-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
}

.specialty-tag {
  padding: 5px 13px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 999px;
}

.account-list {
  display: flex;
  flex-direction: column;
}

.account-row {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 11px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
  border-bottom: 1px solid var(--mb-border);
}

.account-row:last-child {
  border-bottom: none;
}

.account-row strong {
  font-weight: 500;
  color: var(--mb-text);
  text-align: right;
  overflow-wrap: anywhere;
}

.panel-note {
  margin: 12px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.pref-group + .pref-group {
  padding-top: 18px;
  margin-top: 18px;
  border-top: 1px solid var(--mb-border);
}

.pref-row {
  display: flex;
  gap: 14px;
  align-items: center;
  justify-content: space-between;
  padding: 11px 0;
  border-bottom: 1px solid var(--mb-border);
}

.pref-row:last-child {
  border-bottom: none;
}

.pref-copy {
  min-width: 0;
}

.pref-title {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.pref-desc {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--mb-text-muted);
}

.pref-group__title {
  margin: 0 0 12px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.theme-options {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.theme-option {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 11px 13px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    color 0.16s ease;
}

.theme-option:hover {
  color: var(--mb-text);
  border-color: var(--mb-border-strong);
}

.theme-option--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.theme-option .el-icon {
  font-size: 15px;
}

.theme-check {
  margin-left: auto;
}

@media (max-width: 900px) {
  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .profile-hero {
    flex-direction: column;
    align-items: flex-start;
    gap: 18px;
  }

  .hero-aside {
    width: 100%;
    justify-content: space-between;
  }
}

@media (max-width: 640px) {
  .hero-avatar {
    width: 60px;
    height: 60px;
    font-size: 24px;
    border-radius: 16px;
  }

  .hero-name {
    font-size: 20px;
  }

  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .hero-aside {
    flex-direction: column;
    align-items: stretch;
    gap: 14px;
  }

  .profile-edit-btn {
    width: 100%;
  }
}
</style>
