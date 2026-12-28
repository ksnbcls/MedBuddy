<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AuthLayout from '@/layouts/AuthLayout.vue'
import { DEMO_ACCOUNTS } from '@/mock/auth/accounts'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref(null)
const loading = ref(false)
const form = reactive({
  account: '',
  password: '',
})

const rules = {
  account: [{ required: true, message: '请输入账号或手机号', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
}

function fillDemo(account) {
  form.account = account.account
  form.password = account.password
}

async function handleLogin() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await authStore.login({ account: form.account, password: form.password })
    ElMessage.success(`欢迎回来，${authStore.user.name}`)
    await router.push(authStore.homePath)
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

function handlePreviewLogin() {
  try {
    authStore.loginPreview({ account: form.account, password: form.password })
    ElMessage.success('已进入本地 Mock 预览')
    router.push(authStore.homePath)
  } catch (error) {
    ElMessage.error(error.message)
  }
}
</script>

<template>
  <AuthLayout>
    <div class="auth-head">
      <p class="auth-eyebrow">WELCOME BACK</p>
      <h2>登录 MedBuddy</h2>
      <p>登录后将根据账号角色进入对应工作台。</p>
    </div>

    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent>
      <el-form-item label="账号 / 手机号" prop="account">
        <el-input
          v-model="form.account"
          size="large"
          placeholder="请输入手机号或医生/管理员账号"
          autocomplete="username"
        />
      </el-form-item>
      <el-form-item label="密码" prop="password">
        <el-input
          v-model="form.password"
          size="large"
          type="password"
          show-password
          placeholder="请输入密码"
          autocomplete="current-password"
          @keyup.enter="handleLogin"
        />
      </el-form-item>

      <div class="auth-inline">
        <span class="auth-inline__hint">患者可使用手机号登录</span>
        <RouterLink class="auth-link" to="/forgot-password">忘记密码？</RouterLink>
      </div>

      <el-button
        class="auth-submit"
        type="primary"
        size="large"
        :loading="loading"
        @click="handleLogin"
      >
        登 录
      </el-button>
    </el-form>

    <p class="auth-switch">
      还没有账号？
      <RouterLink class="auth-link" to="/register">注册患者账号</RouterLink>
    </p>

    <div v-if="authStore.previewAvailable" class="demo-box">
      <div class="demo-box__head">
        <span>本地 Mock 账号</span>
        <span>点击可自动填充</span>
      </div>
      <button
        v-for="item in DEMO_ACCOUNTS"
        :key="item.account"
        type="button"
        class="demo-account"
        @click="fillDemo(item)"
      >
        <span class="demo-account__role">{{ item.label }}</span>
        <span class="demo-account__main">{{ item.account }} / {{ item.password }}</span>
        <span class="demo-account__desc">{{ item.description }}</span>
      </button>
      <p class="demo-box__note">
        Mock 预览不调用后端，仅用于开发环境页面调试；正式登录仍使用上方按钮。
      </p>
      <el-button
        class="demo-box__preview"
        size="small"
        type="info"
        plain
        @click="handlePreviewLogin"
      >
        使用已填账号进入 Mock 预览
      </el-button>
    </div>
  </AuthLayout>
</template>

<style scoped>
.auth-head {
  margin-bottom: 22px;
}

.auth-eyebrow {
  margin: 0 0 8px;
  font-size: 10px;
  letter-spacing: 0.16em;
  color: var(--mb-accent);
}

.auth-head h2 {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  color: var(--mb-text);
}

.auth-head p:last-child {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

.auth-inline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: -2px 0 18px;
}

.auth-inline__hint {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.auth-link {
  font-size: 12px;
  color: var(--mb-accent);
}

.auth-submit {
  width: 100%;
}

.auth-switch {
  margin: 18px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
}

.demo-box {
  padding: 14px;
  margin-top: 24px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.demo-box__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.demo-box__head span:first-child {
  font-weight: 600;
  color: var(--mb-text-secondary);
}

.demo-account {
  display: grid;
  grid-template-columns: 74px minmax(0, 1fr);
  gap: 2px 8px;
  width: 100%;
  padding: 7px 0;
  text-align: left;
  background: transparent;
  border: none;
  border-top: 1px dashed var(--mb-border);
}

.demo-account__role {
  grid-row: span 2;
  align-self: center;
  font-size: 11px;
  color: var(--mb-text-secondary);
}

.demo-account__main {
  font-size: 12px;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.demo-account__desc {
  overflow: hidden;
  font-size: 10px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.demo-account:hover .demo-account__main {
  color: var(--mb-accent);
}

.demo-box__note {
  margin: 8px 0 0;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.demo-box__preview {
  width: 100%;
  margin-top: 10px;
}
</style>
