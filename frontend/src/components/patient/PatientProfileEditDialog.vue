<script setup>
import { computed, reactive, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  profile: {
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
  address: '',
})

const rules = {
  name: [
    { required: true, message: '请输入姓名', trigger: 'blur' },
    { min: 2, max: 20, message: '姓名长度为 2 到 20 个字符', trigger: 'blur' },
  ],
  phone: [
    { required: true, message: '请输入联系电话', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.profile) return
    form.name = props.profile.name
    form.phone = props.profile.phone
    form.address = props.profile.address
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
    address: form.address.trim(),
  })
  close()
}
</script>

<template>
  <el-dialog v-model="visible" class="patient-edit-dialog" title="编辑个人资料" width="520px" :append-to-body="false">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="84px">
      <el-form-item label="姓名" prop="name">
        <el-input v-model="form.name" placeholder="请输入姓名" maxlength="20" />
      </el-form-item>
      <el-form-item label="联系电话" prop="phone">
        <el-input v-model="form.phone" placeholder="请输入 11 位手机号" maxlength="11" />
      </el-form-item>
      <el-form-item label="联系地址" prop="address">
        <el-input v-model="form.address" placeholder="请输入联系地址" maxlength="60" />
      </el-form-item>
    </el-form>

    <p class="dialog-note">身份证号与患者编号为系统信息，暂不支持修改。</p>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.dialog-note {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}
</style>
