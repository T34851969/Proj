<template>
  <section class="setting-section">
    <div class="section-head">
      <div class="section-title">
        <cloud-server-outlined class="section-icon" />
        <span>服务端连接</span>
      </div>
      <a-tag :color="statusTagColor" class="status-tag">{{ statusTagText }}</a-tag>
    </div>

    <!-- 实时连接状态摘要 -->
    <div class="status-banner" :class="health.status.value">
      <span class="status-dot" />
      <div class="status-detail">
        <div class="status-line">
          <span class="endpoint-text">{{ effectiveEndpointLabel }}</span>
          <span v-if="lastLatencyMs !== null" class="latency-badge">{{ lastLatencyMs }} ms</span>
        </div>
        <div v-if="health.status.value === 'ok'" class="capability-tags">
          <span class="cap-item">
            模型服务：{{ health.info.value?.provider === 'llm-configured' ? '已配置' : '本地回退' }}
          </span>
          <span class="cap-sep">·</span>
          <span class="cap-item">
            向量检索：{{ embeddingLabel }}
          </span>
        </div>
      </div>
    </div>

    <!-- 地址输入与操作 -->
    <div class="server-row">
      <a-input
        v-model:value="serverUrlDraft"
        :placeholder="autoBase ? `留空则使用桌面内置服务 (${autoBase})` : '如 http://192.168.1.10:8000（同源部署可留空）'"
        allow-clear
        @press-enter="saveServerUrl"
      />
      <a-button :loading="testing" @click="testConnection">测试</a-button>
      <a-button type="primary" @click="saveServerUrl">保存</a-button>
    </div>

    <div class="footer-row">
      <p class="field-tip">
        {{ autoBase ? '桌面端已内置本机后端；如需连接团队远程服务器，请填写完整地址。' : '修改后立即生效；留空表示同源部署。' }}
      </p>
      <a-button
        v-if="autoBase && hasCustomOverride"
        type="link"
        size="small"
        class="restore-btn"
        @click="restoreBuiltIn"
      >
        恢复内置服务
      </a-button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { message } from 'ant-design-vue';
import { CloudServerOutlined } from '@ant-design/icons-vue';
import {
  clearSession,
  getAutoServerBase,
  getConfiguredServerBase,
  getServerBase,
  hasSession,
  setServerBase,
} from '../../utils/auth';
import { useBackendHealth } from '../../composables/useBackendHealth';

const autoBase = getAutoServerBase();
const serverUrlDraft = ref<string>(getConfiguredServerBase());
const testing = ref(false);
const lastLatencyMs = ref<number | null>(null);

const health = useBackendHealth();

const hasCustomOverride = computed(() => Boolean(getConfiguredServerBase()));

const effectiveEndpointLabel = computed(() => {
  const active = getServerBase();
  if (!active) return '当前使用同源服务端';
  if (autoBase && active === autoBase && !hasCustomOverride.value) {
    return `桌面内置服务 (${active.replace(/^https?:\/\//, '')})`;
  }
  return `远程服务端 (${active.replace(/^https?:\/\//, '')})`;
});

const statusTagColor = computed(() => {
  if (health.status.value === 'ok') return 'success';
  if (health.status.value === 'down') return 'error';
  return 'default';
});

const statusTagText = computed(() => {
  if (health.status.value === 'ok') return '已连接';
  if (health.status.value === 'down') return '未连接';
  return '检测中';
});

const embeddingLabel = computed(() => {
  const status = health.info.value?.embedding;
  if (status === 'ready') return '已就绪';
  if (status === 'loading') return '加载中';
  return '关键词模式';
});

function normalizeDraft(raw: string): string | null {
  const trimmed = raw.trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  const withProto = /^https?:\/\//i.test(trimmed) ? trimmed : `http://${trimmed}`;
  try {
    const parsed = new URL(withProto);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
    return withProto;
  } catch {
    return null;
  }
}

const testConnection = async () => {
  const normalized = normalizeDraft(serverUrlDraft.value);
  if (normalized === null) {
    message.error('服务端地址格式不正确，例如 http://192.168.1.10:8000');
    return;
  }
  const target = normalized || autoBase;
  testing.value = true;
  const start = performance.now();
  try {
    const resp = await fetch(`${target}/api/health`, {
      method: 'GET',
      signal: AbortSignal.timeout ? AbortSignal.timeout(5000) : undefined,
    });
    if (!resp.ok) {
      lastLatencyMs.value = null;
      message.error(`连接失败（HTTP ${resp.status}）`);
      return;
    }
    const cost = Math.max(1, Math.round(performance.now() - start));
    lastLatencyMs.value = cost;
    message.success(`连接成功（延迟 ${cost} ms）`);
  } catch {
    lastLatencyMs.value = null;
    message.error('无法连接到该服务端地址，请检查网络或服务是否已启动');
  } finally {
    testing.value = false;
  }
};

const saveServerUrl = async () => {
  const normalized = normalizeDraft(serverUrlDraft.value);
  if (normalized === null) {
    message.error('服务端地址格式不正确，例如 http://192.168.1.10:8000');
    return;
  }
  const prevEffective = getServerBase();
  setServerBase(normalized);
  serverUrlDraft.value = normalized;
  const nextEffective = getServerBase();

  if (prevEffective !== nextEffective && hasSession()) {
    // 切换不同服务端时清理旧服务器的登录态，避免 Token 误发到其他服务端
    clearSession();
    message.info('已切换服务端地址，原登录会话已清除，请在新服务端重新登录');
  } else {
    message.success('服务端地址已保存');
  }
  lastLatencyMs.value = null;
  await health.refresh();
};

const restoreBuiltIn = async () => {
  serverUrlDraft.value = '';
  await saveServerUrl();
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

.status-tag {
  margin: 0;
}

.status-banner {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--bg-card-color);
  border: 1px solid var(--border-color);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-muted);
  margin-top: 6px;
  flex-shrink: 0;
}

.status-banner.ok .status-dot {
  background: #52c41a;
}

.status-banner.down .status-dot {
  background: #ff4d4f;
}

.status-detail {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.status-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.endpoint-text {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.latency-badge {
  font-size: 11px;
  color: #52c41a;
  flex-shrink: 0;
}

.capability-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-muted);
  flex-wrap: wrap;
}

.cap-sep {
  opacity: 0.5;
}

.server-row {
  display: flex;
  gap: 8px;
}

.footer-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.field-tip {
  font-size: 12px;
  color: var(--text-muted);
  margin: 0;
}

.restore-btn {
  padding: 0;
  height: auto;
  font-size: 12px;
}
</style>
