<script setup>
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import PatientConsultationApiView from './PatientConsultationApiView.vue'
import PatientConsultationPreviewView from './PatientConsultationPreviewView.vue'

const authStore = useAuthStore()

// 正式登录只进入真实 API 问诊；只有显式打开的本地 Mock 预览才使用演示页。
const currentView = computed(() =>
  authStore.isPreviewSession ? PatientConsultationPreviewView : PatientConsultationApiView,
)
</script>

<template>
  <component :is="currentView" :key="authStore.sessionMode || 'api'" />
</template>
