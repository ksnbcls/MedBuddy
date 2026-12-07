<script setup>
import { computed, reactive, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  doctor: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue', 'save'])

const formRef = ref(null)
const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
const form = reactive({
  name: '',
  phone: '',
  email: '',
  bio: '',
  specialties: [],
})

const specialtyOptions = ['冠心病', '高血压', '心律失常', '心力衰竭', '高脂血症', '心脏康复']

const rules = {
  name: [
    { required: true, message: '请输入姓名', trigger: 'blur' },
    { min: 2, max: 20, message: '姓名长度为 2 到 20 个字符', trigger: 'blur' },
  ],
  phone: [
    { required: true, message: '请输入联系电话', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' },
  ],
  bio: [{ required: true, message: '请输入个人简介', trigger: 'blur' }],
  specialties: [
    { type: 'array', required: true, message: '请至少选择一个擅长领域', trigger: 'change' },
  ],
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.doctor) return

    form.name = props.doctor.name
    form.phone = props.doctor.phone
    form.email = props.doctor.email
    form.bio = props.doctor.bio
    form.specialties = [...props.doctor.specialties]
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
    phone: form.phone.trim(),
    email: form.email.trim(),
    bio: form.bio.trim(),
    specialties: [...form.specialties],
  })
  close()
}
</script>

<template>
  <el-dialog v-model="visible" class="profile-edit-dialog" title="编辑资料" width="560px" :append-to-body="false">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="84px">
      <el-form-item label="姓名" prop="name">
        <el-input v-model="form.name" placeholder="请输入姓名" maxlength="20" />
      </el-form-item>

      <el-form-item label="联系电话" prop="phone">
        <el-input v-model="form.phone" placeholder="请输入 11 位手机号" maxlength="11" />
      </el-form-item>

      <el-form-item label="邮箱" prop="email">
        <el-input v-model="form.email" placeholder="请输入邮箱" maxlength="60" />
      </el-form-item>

      <el-form-item label="擅长领域" prop="specialties">
        <el-select
          v-model="form.specialties"
          multiple
          filterable
          allow-create
          default-first-option
          placeholder="请选择或输入擅长领域"
        >
          <el-option
            v-for="item in specialtyOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="个人简介" prop="bio">
        <el-input
          v-model="form.bio"
          type="textarea"
          :rows="3"
          maxlength="200"
          show-word-limit
          placeholder="请简要介绍专业背景与诊疗特色"
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.profile-edit-dialog :deep(.el-select) {
  width: 100%;
}
</style>
