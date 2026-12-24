<template>
  <section class="setting-section">
    <div class="section-head">
      <div class="section-title">
        <bg-colors-outlined class="section-icon" />
        <span>主题外观</span>
      </div>
    </div>

    <div class="theme-row">
      <a-radio-group
        :value="settingsStore.themeMode"
        button-style="solid"
        size="middle"
        @change="(e: any) => settingsStore.setThemeMode(e.target.value)"
      >
        <a-radio-button value="light">
          <span class="radio-label"><bulb-outlined /> 浅色</span>
        </a-radio-button>
        <a-radio-button value="dark">
          <span class="radio-label"><eye-outlined /> 深色</span>
        </a-radio-button>
        <a-radio-button value="system">
          <span class="radio-label"><desktop-outlined /> 跟随系统</span>
        </a-radio-button>
      </a-radio-group>
    </div>

    <p class="field-tip">
      {{
        settingsStore.themeMode === 'system'
          ? `跟随操作系统明暗偏好（当前系统：${settingsStore.isDark ? '深色' : '浅色'}）`
          : settingsStore.themeMode === 'dark'
          ? '已固定为深色主题'
          : '已固定为浅色主题'
      }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { BgColorsOutlined, BulbOutlined, EyeOutlined, DesktopOutlined } from '@ant-design/icons-vue';
import { useSettingsStore } from '../../store/useSettingsStore';

const settingsStore = useSettingsStore();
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

.theme-row {
  display: flex;
  align-items: center;
}

.radio-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.field-tip {
  font-size: 12px;
  color: var(--text-muted);
  margin: 0;
}
</style>
