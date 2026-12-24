<template>
  <div class="me-container">
    <a-card class="me-card" :bordered="false">
      <div class="page-head">
        <h2 class="title">账号与设置</h2>
        <p class="subtitle">管理当前账号、服务端连接、AI 模型来源与界面外观</p>
      </div>
      <div class="sections-stack">
        <AccountPanel />
        <ConnectionPanel />
        <AiModelPanel />
        <ThemePanel />
        <AboutPanel />
      </div>
    </a-card>
  </div>
</template>

<script setup lang="ts">
import AccountPanel from '../../components/settings/AccountPanel.vue';
import ConnectionPanel from '../../components/settings/ConnectionPanel.vue';
import AiModelPanel from '../../components/settings/AiModelPanel.vue';
import ThemePanel from '../../components/settings/ThemePanel.vue';
import AboutPanel from '../../components/settings/AboutPanel.vue';
</script>

<style scoped>
.me-container {
  display: flex;
  justify-content: center;
  padding: 24px 16px calc(28px + env(safe-area-inset-bottom));
  min-height: calc(100vh - 72px);
}

.me-card {
  width: 100%;
  max-width: 680px;
  background: var(--bg-card-color);
  border-radius: 16px;
  box-shadow: 0 16px 40px var(--shadow-color);
  border: 1px solid var(--border-color);
  padding: 24px;
  height: fit-content;
}

.page-head {
  margin-bottom: 18px;
}

.title {
  font-size: 22px;
  font-weight: 700;
  margin: 0 0 4px;
  color: var(--text-color);
}

.subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.sections-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

@media (max-width: 768px) {
  .me-container {
    padding: 12px 12px calc(24px + env(safe-area-inset-bottom));
  }

  .me-card {
    padding: 16px;
    border-radius: 14px;
  }

  .title {
    font-size: 19px;
  }
}
</style>
