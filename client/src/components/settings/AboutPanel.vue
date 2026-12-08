<template>
  <section class="setting-section">
    <div class="section-head">
      <div class="section-title">
        <info-circle-outlined class="section-icon" />
        <span>关于与本机数据</span>
      </div>
      <span class="version-badge">{{ runtimeLabel }} · v{{ appVersion }}</span>
    </div>

    <div class="about-actions">
      <a-button size="small" @click="resetOnboarding">重看新手引导</a-button>
      <a-popconfirm
        title="仅清理本机模板缓存与界面偏好，不会删除云端账号下的简历档案，确认继续？"
        ok-text="确认清理"
        cancel-text="取消"
        @confirm="clearLocalCache"
      >
        <a-button size="small">清理本机缓存</a-button>
      </a-popconfirm>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useRouter } from 'vue-router';
import { message } from 'ant-design-vue';
import { InfoCircleOutlined } from '@ant-design/icons-vue';
import { isTauriEnv } from '../../utils/auth';
import { useIsMobile } from '../../composables/useIsMobile';

const router = useRouter();
const { isMobile } = useIsMobile();

const appVersion = '1.2.0';
const runtimeLabel = computed(() => {
  if (isTauriEnv()) return isMobile.value ? 'Android 客户端' : '桌面客户端';
  return 'Web 浏览器';
});

const resetOnboarding = () => {
  localStorage.removeItem('isFirstVisit');
  message.success('已重置新手引导，返回首页刷新即可再次查看');
  router.push({ name: 'resume' });
};

const clearLocalCache = () => {
  const preserveKeys = new Set([
    'auth.token',
    'auth.user',
    'server.url',
    'server.auto',
    'aiModelMode',
    'aiCustomLlm',
    'themeMode',
    'theme',
    'resumeData',
    'resumeProfiles',
  ]);
  const toRemove: string[] = [];
  for (let i = 0; i < localStorage.length; i++) {
    const k = localStorage.key(i);
    if (k && !preserveKeys.has(k)) {
      toRemove.push(k);
    }
  }
  toRemove.forEach((k) => localStorage.removeItem(k));
  message.success('已清理本机临时缓存');
};
</script>

<style scoped>
.setting-section {
  padding: 16px;
  border-radius: 12px;
  background: var(--inset-bg);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.section-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color);
}

.section-icon {
  color: var(--primary-color);
  font-size: 15px;
}

.version-badge {
  font-size: 12px;
  color: var(--text-muted);
}

.about-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
</style>
