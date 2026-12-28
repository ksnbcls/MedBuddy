<script setup>
import { computed } from 'vue'
import { Moon, Sunny } from '@element-plus/icons-vue'
import { useAppStore } from '@/stores/app'

const appStore = useAppStore()
const isDark = computed(() => appStore.theme === 'dark')
</script>

<template>
  <div class="auth-layout">
    <aside class="auth-visual">
      <div class="auth-visual__glow"></div>
      <div class="auth-brand">
        <span class="auth-brand__mark">+</span>
        <div>
          <strong>MedBuddy</strong>
          <span>多智能体 AI 问诊平台</span>
        </div>
      </div>

      <div class="auth-visual__content">
        <p class="auth-visual__eyebrow">MULTI-AGENT HEALTHCARE</p>
        <h1>让每一次问诊<br />都有据可循</h1>
        <p class="auth-visual__desc">
          统一管理病例与会诊任务，协调多智能体协作分析，连接患者、医生与平台管理者。
        </p>
        <ul class="auth-features">
          <li><span>01</span>AI 多智能体辅助问诊与意见整合</li>
          <li><span>02</span>病例、报告与会诊过程集中追溯</li>
          <li><span>03</span>医生/专家与患者的分角色协作空间</li>
        </ul>
      </div>

      <p class="auth-visual__footer">毕业设计演示项目 · 业务展示数据为虚构</p>
    </aside>

    <main class="auth-main">
      <div class="auth-main__toolbar">
        <span class="auth-main__demo">API 登录</span>
        <el-button
          class="auth-theme-btn"
          text
          circle
          :aria-label="isDark ? '切换为浅色主题' : '切换为深色主题'"
          @click="appStore.toggleTheme()"
        >
          <el-icon><Sunny v-if="isDark" /><Moon v-else /></el-icon>
        </el-button>
      </div>

      <div class="auth-card">
        <slot />
      </div>

      <p class="auth-main__note">
        正式登录调用后端接口；本地 Mock 预览仅用于开发环境，与正式登录隔离。
      </p>
    </main>
  </div>
</template>

<style scoped>
.auth-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(420px, 0.85fr);
  width: 100%;
  min-height: 100vh;
  background-color: var(--mb-bg);
}

.auth-visual {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 40px 52px;
  overflow: hidden;
  background:
    radial-gradient(90% 80% at 15% 15%, var(--mb-accent-soft), transparent 60%),
    linear-gradient(150deg, var(--mb-surface), var(--mb-bg));
  border-right: 1px solid var(--mb-border);
}

.auth-visual__glow {
  position: absolute;
  right: -120px;
  bottom: -140px;
  width: 380px;
  height: 380px;
  background: radial-gradient(circle, var(--mb-accent-soft), transparent 70%);
  border-radius: 50%;
}

.auth-brand {
  position: relative;
  z-index: 1;
  display: flex;
  gap: 12px;
  align-items: center;
}

.auth-brand__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  font-size: 24px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 11px;
}

.auth-brand strong {
  display: block;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.auth-brand > div span {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.auth-visual__content {
  position: relative;
  z-index: 1;
  max-width: 520px;
  padding: 48px 0;
}

.auth-visual__eyebrow {
  margin: 0 0 14px;
  font-size: 11px;
  letter-spacing: 0.18em;
  color: var(--mb-accent);
}

.auth-visual h1 {
  margin: 0;
  font-size: clamp(34px, 3.4vw, 48px);
  font-weight: 600;
  line-height: 1.25;
  color: var(--mb-text);
}

.auth-visual__desc {
  max-width: 460px;
  margin: 18px 0 0;
  font-size: 14px;
  line-height: 1.9;
  color: var(--mb-text-secondary);
}

.auth-features {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 30px 0 0;
  padding: 0;
  list-style: none;
}

.auth-features li {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.auth-features span {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  font-size: 10px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 7px;
}

.auth-visual__footer {
  position: relative;
  z-index: 1;
  margin: 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.auth-main {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 56px 40px 40px;
}

.auth-main__toolbar {
  position: absolute;
  top: 22px;
  right: 28px;
  display: flex;
  gap: 10px;
  align-items: center;
}

.auth-main__demo {
  padding: 2px 9px;
  font-size: 11px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.auth-card {
  width: 100%;
  max-width: 420px;
}

.auth-main__note {
  margin: 26px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
  text-align: center;
}

@media (max-width: 1024px) {
  .auth-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .auth-visual {
    display: none;
  }

  .auth-main {
    min-height: 100vh;
    padding: 80px 24px 40px;
  }
}

@media (max-width: 480px) {
  .auth-main {
    padding: 72px 18px 32px;
  }
}
</style>
