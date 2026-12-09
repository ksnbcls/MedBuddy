<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheck, Document, Location, Moon, Phone, Sunny } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PatientProfileEditDialog from '@/components/patient/PatientProfileEditDialog.vue'
import EmergencyContactEditDialog from '@/components/patient/EmergencyContactEditDialog.vue'
import { maskPhone } from '@/mock/patient/profile'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const appStore = useAppStore()
const authStore = useAuthStore()

const profile = computed(() => authStore.currentPatientProfile)

const maskedPhone = computed(() =>
  profile.value?.phone ? maskPhone(profile.value.phone) : '未填写',
)
const maskedContactPhone = computed(() =>
  profile.value?.emergencyContact?.phone
    ? maskPhone(profile.value.emergencyContact.phone)
    : '未设置',
)
const theme = computed(() => appStore.theme)
const healthLabel = computed(() => {
  const hasHealthInfo =
    profile.value?.allergies?.length || profile.value?.chronicDiseases?.length
  return hasHealthInfo ? '需关注' : '待完善'
})

const editVisible = ref(false)
const contactVisible = ref(false)

function selectTheme(value) {
  appStore.setTheme(value)
}

function handleProfileSave(data) {
  authStore.updatePatientProfile(data)
  ElMessage.success('个人资料已保存（本地演示）')
}

function handleContactSave(data) {
  authStore.updatePatientProfile({ emergencyContact: { ...data } })
  ElMessage.success('紧急联系人已保存（本地演示）')
}

const passwordVisible = ref(false)
const passwordForm = reactive({ current: '', next: '', confirm: '' })
const passwordError = ref('')

function openPassword() {
  passwordForm.current = ''
  passwordForm.next = ''
  passwordForm.confirm = ''
  passwordError.value = ''
  passwordVisible.value = true
}

function submitPassword() {
  if (!passwordForm.current) {
    passwordError.value = '请输入当前密码'
    return
  }
  if (passwordForm.next.length < 6) {
    passwordError.value = '新密码至少需要 6 位'
    return
  }
  if (passwordForm.next !== passwordForm.confirm) {
    passwordError.value = '两次输入的新密码不一致'
    return
  }

  passwordError.value = ''
  passwordVisible.value = false
  ElMessage.success('密码修改已模拟提交（不会真实生效）')
}
</script>

<template>
  <section v-if="profile" class="patient-profile mb-page">
    <PageHeader title="个人中心" description="查看并维护个人资料、健康档案与账户设置">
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
            <span class="health-pill">{{ healthLabel }}</span>
          </div>
          <p class="hero-role">
            患者编号 {{ profile.id }} · {{ profile.gender }}
            <template v-if="profile.age"> · {{ profile.age }} 岁</template>
          </p>
          <div class="hero-contact">
            <span class="hero-contact__item">
              <el-icon><Phone /></el-icon>
              {{ maskedPhone }}
            </span>
            <span class="hero-contact__item">
              <el-icon><Document /></el-icon>
              {{ profile.idCard }}
            </span>
            <span class="hero-contact__item">
              <el-icon><Location /></el-icon>
              {{ profile.address }}
            </span>
          </div>
        </div>
      </div>

      <el-button class="edit-profile-btn" type="primary" @click="editVisible = true">
        编辑资料
      </el-button>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>健康档案</h2>
        <span class="panel-hint">来自就诊记录与个人档案</span>
      </header>

      <div class="health-grid">
        <div class="health-block">
          <h3>过敏史</h3>
          <div v-if="profile.allergies.length" class="tag-row">
            <el-tag
              v-for="item in profile.allergies"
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

        <div class="health-block">
          <h3>慢性病史</h3>
          <div v-if="profile.chronicDiseases.length" class="tag-row">
            <el-tag
              v-for="item in profile.chronicDiseases"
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
      </div>

      <div class="health-metrics">
        <div class="health-metric">
          <span>身高</span>
          <strong>{{ profile.height }}</strong>
        </div>
        <div class="health-metric">
          <span>体重</span>
          <strong>{{ profile.weight }}</strong>
        </div>
        <div class="health-metric">
          <span>血型</span>
          <strong>{{ profile.bloodType }}</strong>
        </div>
        <div class="health-metric">
          <span>建档时间</span>
          <strong>{{ profile.registeredAt }}</strong>
        </div>
      </div>

      <div class="health-grid">
        <div class="health-block">
          <h3>既往病史</h3>
          <ul v-if="profile.medicalHistory.length" class="history-list">
            <li v-for="item in profile.medicalHistory" :key="item">{{ item }}</li>
          </ul>
          <p v-else class="empty-hint">暂无记录</p>
        </div>

        <div class="health-block">
          <h3>手术史</h3>
          <ul v-if="profile.surgeries.length" class="history-list">
            <li v-for="item in profile.surgeries" :key="item">{{ item }}</li>
          </ul>
          <p v-else class="empty-hint">暂无记录</p>
        </div>
      </div>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>紧急联系人</h2>
        <el-button class="edit-contact-btn" text type="primary" @click="contactVisible = true">
          编辑
        </el-button>
      </header>

      <div class="contact-grid">
        <div class="contact-item">
          <span>联系人姓名</span>
          <strong>{{ profile.emergencyContact.name || '未设置' }}</strong>
        </div>
        <div class="contact-item">
          <span>与本人关系</span>
          <strong>{{ profile.emergencyContact.relation || '未设置' }}</strong>
        </div>
        <div class="contact-item">
          <span>联系电话</span>
          <strong>{{ maskedContactPhone }}</strong>
        </div>
      </div>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>账户设置</h2>
        <span class="panel-hint">通知偏好与隐私控制</span>
      </header>

      <div class="setting-group">
        <h3>通知偏好</h3>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">消息通知</p>
            <p class="setting-desc">问诊回复、报告更新等站内提醒</p>
          </div>
          <el-switch v-model="profile.preferences.messageNotify" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">报告提醒</p>
            <p class="setting-desc">新报告生成后及时通知</p>
          </div>
          <el-switch v-model="profile.preferences.reportNotify" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">复诊提醒</p>
            <p class="setting-desc">复诊前 1 天发送提醒</p>
          </div>
          <el-switch v-model="profile.preferences.followUpNotify" />
        </div>
      </div>

      <div class="setting-group">
        <h3>隐私设置</h3>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">允许医生查看完整病历</p>
            <p class="setting-desc">会诊时向接诊医生共享历史病例</p>
          </div>
          <el-switch v-model="profile.privacy.shareRecords" />
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">参与匿名科研</p>
            <p class="setting-desc">去标识化数据用于医学研究</p>
          </div>
          <el-switch v-model="profile.privacy.allowResearch" />
        </div>
      </div>

      <div class="setting-group">
        <h3>账户安全</h3>
        <div class="setting-row">
          <div class="setting-copy">
            <p class="setting-title">登录密码</p>
            <p class="setting-desc">建议定期更换密码，保护账户安全</p>
          </div>
          <el-button class="password-btn" @click="openPassword">修改密码</el-button>
        </div>
      </div>
    </section>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>主题设置</h2>
        <span class="panel-hint">深色 / 浅色</span>
      </header>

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
      <p class="panel-note">主题偏好保存到本地，刷新页面后仍然生效。</p>
    </section>

    <PatientProfileEditDialog
      v-model="editVisible"
      :profile="profile"
      @save="handleProfileSave"
    />
    <EmergencyContactEditDialog
      v-model="contactVisible"
      :contact="profile.emergencyContact"
      @save="handleContactSave"
    />

    <el-dialog
      v-model="passwordVisible"
      class="password-dialog"
      title="修改密码"
      width="460px"
      :append-to-body="false"
    >
      <div class="password-form">
        <label class="password-field">
          <span>当前密码</span>
          <el-input v-model="passwordForm.current" type="password" show-password placeholder="请输入当前密码" />
        </label>
        <label class="password-field">
          <span>新密码</span>
          <el-input v-model="passwordForm.next" type="password" show-password placeholder="至少 6 位" />
        </label>
        <label class="password-field">
          <span>确认新密码</span>
          <el-input v-model="passwordForm.confirm" type="password" show-password placeholder="请再次输入新密码" />
        </label>
      </div>
      <p v-if="passwordError" class="password-error">{{ passwordError }}</p>
      <p class="password-note">演示环境，密码修改为模拟交互，不会真实生效。</p>

      <template #footer>
        <el-button @click="passwordVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPassword">确认修改</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.patient-profile {
  padding-bottom: 8px;
}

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
  color: var(--mb-text);
}

.health-pill {
  padding: 2px 9px;
  font-size: 11px;
  font-weight: 500;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.hero-role {
  margin: 6px 0 0;
  font-size: 13px;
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

.health-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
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
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 16px 0;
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
  font-size: 12px;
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
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.empty-hint {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.contact-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.contact-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.contact-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.contact-item strong {
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text);
}

.setting-group + .setting-group {
  padding-top: 18px;
  margin-top: 18px;
  border-top: 1px solid var(--mb-border);
}

.setting-group h3 {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.setting-row {
  display: flex;
  gap: 16px;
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

.theme-options {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  max-width: 520px;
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

.panel-note {
  margin: 12px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.password-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.password-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.password-error {
  margin: 8px 0 0;
  font-size: 12px;
  color: var(--el-color-danger);
}

.password-note {
  margin: 8px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

@media (max-width: 1080px) {
  .profile-hero {
    flex-direction: column;
    align-items: flex-start;
    gap: 18px;
  }

  .health-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .contact-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .hero-avatar {
    width: 60px;
    height: 60px;
    font-size: 24px;
    border-radius: 16px;
  }

  .hero-name {
    font-size: 20px;
  }

  .health-grid,
  .contact-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .theme-options {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
