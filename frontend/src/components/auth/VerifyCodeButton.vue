<script setup>
import { onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  phone: {
    type: String,
    default: '',
  },
  scene: {
    type: String,
    default: 'register',
  },
})

const authStore = useAuthStore()
const countdown = ref(0)
let timer = null

function startCountdown() {
  countdown.value = 60
  timer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) {
      clearInterval(timer)
      timer = null
    }
  }, 1000)
}

function handleSend() {
  if (countdown.value > 0) return

  try {
    const code = authStore.sendCode(props.phone, props.scene)
    startCountdown()
    ElMessage.success(`演示验证码：${code}（固定验证码，仅用于本地演示）`)
  } catch (error) {
    ElMessage.error(error.message)
  }
}

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <el-button
    class="verify-code-btn"
    :disabled="countdown > 0"
    text
    type="primary"
    @click="handleSend"
  >
    {{ countdown > 0 ? `${countdown}s 后重试` : '获取验证码' }}
  </el-button>
</template>

<style scoped>
.verify-code-btn {
  flex: none;
  padding: 0 4px;
  font-size: 12px;
}
</style>
