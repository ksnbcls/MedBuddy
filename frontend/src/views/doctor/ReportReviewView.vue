<script setup>
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import ReportReviewApiView from './ReportReviewApiView.vue'
import ReportReviewPreviewView from './ReportReviewPreviewView.vue'

const authStore = useAuthStore()

// 真实登录严格走 API 页面；只有显式进入开发 Mock 预览时才使用本地演示页面。
const currentView = computed(() =>
  authStore.isPreviewSession ? ReportReviewPreviewView : ReportReviewApiView,
)
</script>

<template>
  <component :is="currentView" :key="authStore.sessionMode || 'api'" />
</template>
