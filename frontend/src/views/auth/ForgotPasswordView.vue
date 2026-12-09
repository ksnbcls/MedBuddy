<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AuthLayout from '@/layouts/AuthLayout.vue'
import VerifyCodeButton from '@/components/auth/VerifyCodeButton.vue'
import { MOCK_CODE } from '@/mock/auth/accounts'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref(null)
const loading = ref(false)
const form = reactive({
  phone: '',
  code: '',
  password: '',
  confirm: '',
})

function validateConfirm(rule, value, callback) {
  if (!value) callback(new Error('请再次输入新密码'))
  else if (value !== form.password) callback(new Error('两次输入的新密码不一致'))
  else callback()
}

const rules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
  code: [
    { required: true, message: '请输入验证码', trigger: 'blur' },
    { len: 6, message: '验证码为 6 位数字', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '新密码至少 6 位', trigger: 'blur' },
  ],
  confirm: [{ validator: validateConfirm, trigger: 'blur' }],
}

async function handleReset() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await authStore.resetPassword({
      phone: form.phone,
      password: form.password,
      code: form.code,
    })
    ElMessage.success('密码已重置，请使用新密码登录')
    await router.push('/login')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout>
    <div class="auth-head">
      <p class="auth-eyebrow">RESET PASSWORD</p>
      <h2>找回密码</h2>
      <p>通过手机号验证后重置密码。管理员账号不支持自助找回。</p>
    </div>

    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent>
      <el-form-item label="手机号" prop="phone">
        <el-input
          v-model="form.phone"
          size="large"
          placeholder="请输入注册手机号"
          maxlength="11"
          autocomplete="tel"
        />
      </el-form-item>

      <el-form-item label="验证码" prop="code">
        <div class="code-row">
          <el-input
            v-model="form.code"
            size="large"
            placeholder="演示验证码 123456"
            maxlength="6"
            autocomplete="one-time-code"
          />
          <VerifyCodeButton :phone="form.phone" scene="reset" />
        </div>
      </el-form-item>

      <el-form-item label="新密码" prop="password">
        <el-input
          v-model="form.password"
          size="large"
          type="password"
          show-password
          placeholder="至少 6 位新密码"
          autocomplete="new-password"
        />
      </el-form-item>

      <el-form-item label="确认新密码" prop="confirm">
        <el-input
          v-model="form.confirm"
          size="large"
          type="password"
          show-password
          placeholder="请再次输入新密码"
          autocomplete="new-password"
          @keyup.enter="handleReset"
        />
      </el-form-item>

      <el-button
        class="auth-submit"
        type="primary"
        size="large"
        :loading="loading"
        @click="handleReset"
      >
        重置密码
      </el-button>
    </el-form>

    <p class="auth-switch">
      想起密码了？
      <RouterLink class="auth-link" to="/login">返回登录</RouterLink>
    </p>

    <div class="demo-hint">
      <p>演示验证码固定为 <strong>{{ MOCK_CODE }}</strong>，不发送真实短信。</p>
      <p>患者与医生演示账号可重置；管理员请联系系统管理员。</p>
    </div>
  </AuthLayout>
</template>

<style scoped>
.auth-head {
  margin-bottom: 20px;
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

.code-row {
  display: flex;
  gap: 6px;
  align-items: center;
  width: 100%;
}

.code-row .el-input {
  flex: 1;
}

.auth-submit {
  width: 100%;
}

.auth-switch {
  margin: 16px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
}

.auth-link {
  font-size: 12px;
  color: var(--mb-accent);
}

.demo-hint {
  padding: 12px 14px;
  margin-top: 20px;
  font-size: 11px;
  line-height: 1.8;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.demo-hint p {
  margin: 0;
}

.demo-hint strong {
  color: var(--mb-accent);
}
</style>
