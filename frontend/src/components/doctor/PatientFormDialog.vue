<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { patientStatusOptions } from '@/mock/doctor/patients'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'submit'])

const formRef = ref(null)

function createEmptyForm() {
  return {
    name: '',
    gender: '男',
    age: 40,
    phone: '',
    status: '正常',
    address: '',
  }
}

const form = reactive(createEmptyForm())

const rules = {
  name: [
    { required: true, message: '请输入患者姓名', trigger: 'blur' },
    { min: 2, max: 20, message: '姓名长度为 2 到 20 个字符', trigger: 'blur' },
  ],
  gender: [{ required: true, message: '请选择性别', trigger: 'change' }],
  age: [
    { required: true, message: '请输入年龄', trigger: 'change' },
    { type: 'number', min: 0, max: 120, message: '年龄需在 0 到 120 之间', trigger: 'change' },
  ],
  phone: [
    { required: true, message: '请输入联系电话', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入 11 位有效手机号', trigger: 'blur' },
  ],
  status: [{ required: true, message: '请选择患者状态', trigger: 'change' }],
}

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

watch(
  () => props.modelValue,
  (open) => {
    if (!open) formRef.value?.resetFields()
  },
)

async function handleSubmit() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  emit('submit', { ...form })
  emit('update:modelValue', false)
}
</script>

<template>
  <el-dialog v-model="visible" class="patient-form-dialog" title="新增患者" width="560px">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="88px">
      <el-form-item label="姓名" prop="name">
        <el-input v-model="form.name" placeholder="请输入患者姓名" maxlength="20" />
      </el-form-item>

      <el-form-item label="性别" prop="gender">
        <el-radio-group v-model="form.gender">
          <el-radio value="男">男</el-radio>
          <el-radio value="女">女</el-radio>
          <el-radio value="其他">其他</el-radio>
        </el-radio-group>
      </el-form-item>

      <el-form-item label="年龄" prop="age">
        <el-input-number v-model="form.age" :min="0" :max="120" controls-position="right" />
      </el-form-item>

      <el-form-item label="联系电话" prop="phone">
        <el-input v-model="form.phone" placeholder="请输入 11 位手机号" maxlength="11" />
      </el-form-item>

      <el-form-item label="患者状态" prop="status">
        <el-select v-model="form.status" placeholder="请选择患者状态">
          <el-option
            v-for="item in patientStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="地址" prop="address">
        <el-input v-model="form.address" placeholder="选填，用于演示展示" maxlength="60" />
      </el-form-item>
    </el-form>

    <p class="form-note">保存后仅添加到本地演示列表，不会提交到服务器。</p>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.patient-form-dialog :deep(.el-input-number) {
  width: 160px;
}

.form-note {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}
</style>
