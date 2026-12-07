<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppHeader from '@/components/AppHeader.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import { useAppStore } from '@/stores/app'

const appStore = useAppStore()
const route = useRoute()

const collapsed = computed(() => appStore.sidebarCollapsed)
</script>

<template>
  <div class="layout" :class="{ 'layout--collapsed': collapsed }">
    <aside class="layout__sidebar">
      <AppSidebar />
    </aside>

    <div class="layout__content">
      <AppHeader />

      <main class="layout__main">
        <RouterView v-slot="{ Component }">
          <transition name="page-fade" mode="out-in">
            <component :is="Component" :key="route.path" />
          </transition>
        </RouterView>
      </main>
    </div>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  width: 100%;
  height: 100vh;
  overflow: hidden;
  background-color: var(--mb-bg);
}

.layout__sidebar {
  flex: none;
  width: 232px;
  overflow: hidden;
  transition: width 0.22s ease;
}

.layout--collapsed .layout__sidebar {
  width: 64px;
}

.layout__content {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.layout__main {
  flex: 1;
  min-height: 0;
  padding: 24px 28px 32px;
  overflow-y: auto;
}

.page-fade-enter-active,
.page-fade-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.16s ease;
}

.page-fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.page-fade-leave-to {
  opacity: 0;
}

@media (max-width: 1080px) {
  .layout__main {
    padding: 20px;
  }
}
</style>
