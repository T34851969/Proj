<template>
  <section class="setting-section">
    <div class="section-head">
      <div class="section-title">
        <api-outlined class="section-icon" />
        <span>AI 模型来源</span>
      </div>
      <a-tag :color="mode === 'custom' ? 'purple' : 'default'" class="mode-tag">
        {{ mode === 'custom' ? '自带 Key' : '跟随服务器' }}
      </a-tag>
    </div>

    <a-radio-group :value="mode" button-style="solid" @change="(e: any) => setMode(e.target.value)">
      <a-radio-button value="server">跟随服务器（需登录）</a-radio-button>
      <a-radio-button value="custom">自带 Key（BYOK）</a-radio-button>
    </a-radio-group>

    <template v-if="mode === 'custom'">
      <div class="preset-bar">
        <span class="preset-label">快速填入：</span>
        <a-button
          v-for="preset in MODEL_PRESETS"
          :key="preset.name"
          size="small"
          @click="applyPreset(preset)"
        >
          {{ preset.name }}
        </a-button>
      </div>

      <div class="custom-fields">
        <a-input
          v-model:value="cfg.apiUrl"
          placeholder="如 https://api.deepseek.com/v1/chat/completions"
          addon-before="API URL"
        />
        <a-input-password
          v-model:value="cfg.apiKey"
          placeholder="sk-..."
          addon-before="API Key"
        />
        <a-input
          v-model:value="cfg.model"
          placeholder="如 deepseek-chat / qwen-plus"
          addon-before="模型名"
        />
      </div>

      <p class="field-tip">
        Key 仅保存在当前设备本地；发起简历生成或 AI 对话时随请求经服务器当次转发，服务端不会落库存储。
      </p>
    </template>

    <template v-else>
      <p class="field-tip">
        使用服务端统一托管的大模型接口（由运营者在「简历智能体 → 模型服务」中配置），登录账号后即可直接使用。
      </p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue';
import { message } from 'ant-design-vue';
import { ApiOutlined } from '@ant-design/icons-vue';

const LS_MODE = 'aiModelMode';
const LS_CFG = 'aiCustomLlm';

interface ModelPreset {
  name: string;
  apiUrl: string;
  model: string;
}

const MODEL_PRESETS: ModelPreset[] = [
  {
    name: 'DeepSeek',
    apiUrl: 'https://api.deepseek.com/v1/chat/completions',
    model: 'deepseek-chat',
  },
  {
    name: '阿里云百炼 Qwen',
    apiUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
    model: 'qwen-plus',
  },
  {
    name: 'OpenAI',
    apiUrl: 'https://api.openai.com/v1/chat/completions',
    model: 'gpt-4o-mini',
  },
];

const mode = ref<'server' | 'custom'>('server');
const cfg = reactive({ apiUrl: '', apiKey: '', model: '' });

function setMode(v: 'server' | 'custom') {
  mode.value = v;
  // 持久化模式开关，切回 server 时保留本机已填的 custom 配置避免误删
  localStorage.setItem(LS_MODE, v);
  if (v === 'custom') {
    localStorage.setItem(LS_CFG, JSON.stringify(cfg));
  }
}

function applyPreset(preset: ModelPreset) {
  cfg.apiUrl = preset.apiUrl;
  cfg.model = preset.model;
  localStorage.setItem(LS_CFG, JSON.stringify(cfg));
  message.success(`已填入 ${preset.name} 默认地址与模型名，请补充 API Key`);
}

onMounted(() => {
  const savedMode = localStorage.getItem(LS_MODE);
  if (savedMode === 'custom' || savedMode === 'server') {
    mode.value = savedMode;
  }
  try {
    const saved = JSON.parse(localStorage.getItem(LS_CFG) || 'null');
    if (saved) Object.assign(cfg, saved);
  } catch {
    /* ignore */
  }
});

watch(
  cfg,
  () => {
    if (mode.value === 'custom') {
      localStorage.setItem(LS_CFG, JSON.stringify(cfg));
    }
  },
  { deep: true }
);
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

.mode-tag {
  margin: 0;
}

.preset-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.preset-label {
  font-size: 12px;
  color: var(--text-muted);
}

.custom-fields {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field-tip {
  font-size: 12px;
  color: var(--text-muted);
  margin: 0;
  line-height: 1.55;
}
</style>
