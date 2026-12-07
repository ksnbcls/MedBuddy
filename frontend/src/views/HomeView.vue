<script setup>
const appName = 'MedBuddy'
</script>

<template>
  <main class="home">
    <section class="home__card">
      <p class="home__eyebrow">AI 问诊助手</p>
      <h1 class="home__title">{{ appName }}</h1>
      <p class="home__desc">前端工程已完成基础初始化，业务页面正在建设中。</p>
    </section>
  </main>
</template>

<style scoped>
.home {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  background-color: #f7f9f8;
  font-family:
    'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', Arial, sans-serif;
  color: #1f2937;
}

.home__card {
  width: 100%;
  max-width: 520px;
  padding: 40px 36px;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}

.home__eyebrow {
  margin: 0 0 12px;
  font-size: 13px;
  letter-spacing: 0.08em;
  color: #0f766e;
}

.home__title {
  margin: 0 0 12px;
  font-size: 30px;
  font-weight: 600;
  line-height: 1.2;
}

.home__desc {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
  color: #4b5563;
}
</style>
