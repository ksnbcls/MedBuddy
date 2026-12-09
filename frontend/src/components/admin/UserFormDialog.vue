<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { userRoleOptions } from '@/mock/admin/users'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  user: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'save'])

const formRef = ref(null)
const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const form = reactive({
  name: '',
  role: '患者',
  phone: '',
  email: '',
})

const rules = {
  name: [
    { required: true, message: '请输入姓名', trigger: 'blur' },
    { min: 2, max: 20, message: '姓名长度为 2 到 20 个字符', trigger: 'blur' },
  ],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
  email: [
    {
      pattern: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
      message: '请输入正确的邮箱地址',
      trigger: 'blur',
    },
  ],
}

const title = computed(() => (props.user ? '编辑用户' : '新增用户'))

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    form.name = props.user?.name ?? ''
    form.role = props.user?.role ?? '患者'
    form.phone = props.user?.phone?.replace(/\D/g, '') ?? ''
    form.email = props.user?.email ?? ''
    formRef.value?.clearValidate()
  },
)

function close() {
  emit('update:modelValue', false)
}

async function handleSubmit() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  emit('save', {
    name: form.name.trim(),
    role: form.role,
    phone: form.phone.trim(),
    email: form.email.trim(),
  })
  close()
}
</script>

<template>
  <el-dialog v-model="visible" class="admin-user-dialog" :title="title" width="520px" :append-to-body="false">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="76px">
      <el-form-item label="姓名" prop="name">
        <el-input v-model="form.name" placeholder="请输入姓名" maxlength="20" />
      </el-form-item>
      <el-form-item label="角色" prop="role">
        <el-select v-model="form.role" placeholder="请选择角色">
          <el-option v-for="item in userRoleOptions" :key="item" :label="item" :value="item" />
        </el-select>
      </el-form-item>
      <el-form-item label="手机号" prop="phone">
        <el-input v-model="form.phone" placeholder="请输入 11 位手机号" maxlength="11" />
      </el-form-item>
      <el-form-item label="邮箱" prop="email">
        <el-input v-model="form.email" placeholder="选填，用于演示" maxlength="60" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.admin-user-dialog :deep(.el-select) {
  width: 100%;
}
</style>
