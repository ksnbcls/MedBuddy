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
const agreed = ref(false)
const form = reactive({
  phone: '',
  code: '',
  password: '',
  confirm: '',
})

function validateConfirm(rule, value, callback) {
  if (!value) callback(new Error('请再次输入密码'))
  else if (value !== form.password) callback(new Error('两次输入的密码不一致'))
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
    { required: true, message: '请设置密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
  confirm: [{ validator: validateConfirm, trigger: 'blur' }],
}

async function handleRegister() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  if (!agreed.value) {
    ElMessage.warning('请先阅读并同意演示用户协议')
    return
  }

  loading.value = true
  try {
    await authStore.registerPatient({
      phone: form.phone,
      password: form.password,
      code: form.code,
    })
    ElMessage.success(`注册成功，已为 ${form.phone} 创建独立患者档案`)
    await router.push('/home')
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
      <p class="auth-eyebrow">PATIENT SIGN UP</p>
      <h2>注册患者账号</h2>
      <p>仅向患者开放注册，医生/专家账号由平台管理员创建或审核。</p>
    </div>

    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent>
      <el-form-item label="手机号" prop="phone">
        <el-input
          v-model="form.phone"
          size="large"
          placeholder="请输入 11 位手机号"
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
          <VerifyCodeButton :phone="form.phone" scene="register" />
        </div>
      </el-form-item>

      <el-form-item label="设置密码" prop="password">
        <el-input
          v-model="form.password"
          size="large"
          type="password"
          show-password
          placeholder="至少 6 位密码"
          autocomplete="new-password"
        />
      </el-form-item>

      <el-form-item label="确认密码" prop="confirm">
        <el-input
          v-model="form.confirm"
          size="large"
          type="password"
          show-password
          placeholder="请再次输入密码"
          autocomplete="new-password"
          @keyup.enter="handleRegister"
        />
      </el-form-item>

      <el-checkbox v-model="agreed" class="agree-check">
        我已阅读并同意演示用户协议与隐私说明
      </el-checkbox>

      <el-button
        class="auth-submit"
        type="primary"
        size="large"
        :loading="loading"
        @click="handleRegister"
      >
        注册并登录
      </el-button>
    </el-form>

    <p class="auth-switch">
      已有账号？
      <RouterLink class="auth-link" to="/login">返回登录</RouterLink>
    </p>

    <div class="demo-hint">
      <p>演示验证码固定为 <strong>{{ MOCK_CODE }}</strong>，不发送真实短信。</p>
      <p>注册成功后将自动登录并创建独立患者档案（暂无健康数据）。</p>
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

.agree-check {
  margin-bottom: 16px;
  font-size: 12px;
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
