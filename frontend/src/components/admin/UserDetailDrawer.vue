<script setup>
import { computed } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  user: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
</script>

<template>
  <el-drawer v-model="visible" class="admin-user-drawer" size="640px" :append-to-body="false">
    <template #header>
      <div v-if="user" class="drawer-head">
        <div>
          <h2 class="drawer-title">{{ user.name }}</h2>
          <span class="drawer-meta">{{ user.id }} · {{ user.role }}</span>
        </div>
        <StatusTag :status="user.status" />
      </div>
    </template>

    <div v-if="user" class="drawer-body">
      <div class="info-grid">
        <div class="info-item">
          <span>用户编号</span>
          <strong>{{ user.id }}</strong>
        </div>
        <div class="info-item">
          <span>账号角色</span>
          <strong>{{ user.role }}</strong>
        </div>
        <div class="info-item">
          <span>手机号</span>
          <strong>{{ user.phone }}</strong>
        </div>
        <div class="info-item">
          <span>邮箱</span>
          <strong>{{ user.email }}</strong>
        </div>
        <div class="info-item">
          <span>注册时间</span>
          <strong>{{ user.registeredAt }}</strong>
        </div>
        <div class="info-item">
          <span>最近登录</span>
          <strong>{{ user.lastLogin }}</strong>
        </div>
        <div v-if="user.department" class="info-item">
          <span>所属科室</span>
          <strong>{{ user.department }}</strong>
        </div>
      </div>

      <p class="drawer-note">以上用户信息为虚构演示数据。</p>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.drawer-title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-meta {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 24px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}

.info-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
  overflow-wrap: anywhere;
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
