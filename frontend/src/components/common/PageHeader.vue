<script setup>
defineProps({
  title: {
    type: String,
    required: true,
  },
  description: {
    type: String,
    default: '',
  },
})
</script>

<template>
  <header class="page-header">
    <div class="page-header__text">
      <h1 class="page-header__title">{{ title }}</h1>
      <p v-if="description" class="page-header__desc">{{ description }}</p>
    </div>

    <div class="page-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
}

.page-header__text {
  min-width: 0;
}

.page-header__title {
  margin: 0 0 6px;
  font-size: 20px;
  font-weight: 600;
  line-height: 1.3;
  color: var(--mb-text);
}

.page-header__desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.page-header__actions {
  display: flex;
  flex: none;
  gap: 10px;
  align-items: center;
}

@media (max-width: 1080px) {
  .page-header {
    flex-wrap: wrap;
  }
}
</style>
