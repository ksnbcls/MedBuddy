<script setup>
import { computed } from 'vue'
import PagePlaceholder from '@/components/PagePlaceholder.vue'
import DoctorProfileView from '@/views/doctor/DoctorProfileView.vue'
import { useRoleStore } from '@/stores/role'

const roleStore = useRoleStore()
const isDoctor = computed(() => roleStore.role === 'doctor')
</script>

<template>
  <DoctorProfileView v-if="isDoctor" />
  <PagePlaceholder
    v-else
    title="个人中心"
    description="当前角色暂未开放个人中心，切换到医生/专家端可查看医生资料。"
  />
</template>
