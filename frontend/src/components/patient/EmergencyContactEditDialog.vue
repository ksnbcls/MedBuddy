<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { relationOptions } from '@/mock/patient/profile'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  contact: {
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
  relation: '配偶',
  phone: '',
})

const rules = {
  name: [{ required: true, message: '请输入联系人姓名', trigger: 'blur' }],
  relation: [{ required: true, message: '请选择与本人关系', trigger: 'change' }],
  phone: [
    { required: true, message: '请输入联系人电话', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.contact) return
    form.name = props.contact.name
    form.relation = props.contact.relation
    form.phone = props.contact.phone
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
    relation: form.relation,
    phone: form.phone.trim(),
  })
  close()
}
</script>

<template>
  <el-dialog v-model="visible" class="emergency-edit-dialog" title="编辑紧急联系人" width="480px" :append-to-body="false">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
      <el-form-item label="联系人姓名" prop="name">
        <el-input v-model="form.name" placeholder="请输入联系人姓名" maxlength="20" />
      </el-form-item>
      <el-form-item label="与本人关系" prop="relation">
        <el-select v-model="form.relation" placeholder="请选择关系">
          <el-option
            v-for="item in relationOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="联系电话" prop="phone">
        <el-input v-model="form.phone" placeholder="请输入 11 位手机号" maxlength="11" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.emergency-edit-dialog :deep(.el-select) {
  width: 100%;
}
</style>
