<script setup>
import { useRouter } from 'vue-router'
import { useRoleStore } from '@/stores/role'

const router = useRouter()
const roleStore = useRoleStore()
</script>

<template>
  <section class="notfound">
    <div class="notfound__card mb-panel">
      <p class="notfound__code">404</p>
      <h1 class="notfound__title">页面不存在</h1>
      <p class="notfound__desc">你访问的地址没有对应页面，或该功能尚未开放。</p>
      <div class="notfound__actions">
        <el-button type="primary" @click="router.push(roleStore.homePath)">
          返回{{ roleStore.currentRole.shortLabel }}首页
        </el-button>
        <el-button @click="router.back()">返回上一页</el-button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.notfound {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 56px - 80px);
}

.notfound__card {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  max-width: 480px;
  padding: 44px 40px;
  text-align: center;
}

.notfound__code {
  font-size: 56px;
  font-weight: 700;
  line-height: 1;
  color: var(--mb-accent);
  letter-spacing: 0.04em;
}

.notfound__title {
  margin: 16px 0 8px;
  font-size: 20px;
  font-weight: 600;
  color: var(--mb-text);
}

.notfound__desc {
  margin: 0;
  font-size: 14px;
  color: var(--mb-text-secondary);
}

.notfound__actions {
  display: flex;
  gap: 12px;
  margin-top: 24px;
}
</style>
