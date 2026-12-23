<script lang="ts" setup>
import { inject, type Ref, ref, computed } from "vue";
import { message } from "ant-design-vue";
import { useResumeStore } from "../../../store";
import { useChatPresets } from "../../../composables/useChatPresets";

const style = inject<Ref<string>>("interviewStyle")!;
const whole = inject<Ref<boolean>>("useWholeResume")!;
const resumeStore = useResumeStore();

interface ExperienceOption {
  label: string;
  value: string;
}

const selectedExperience = ref<string>();

// 响应式构建经历列表，切换简历档案或编辑内容后自动同步
const experienceOptions = computed<ExperienceOption[]>(() => {
  const list: ExperienceOption[] = [];
  resumeStore.projects.forEach((item) => {
    const title = item.projectName || "未命名项目";
    list.push({
      label: `项目: ${title}`,
      value: `项目简介：${item.briefIntroduction || ""}\n项目描述：${item.description || ""}`,
    });
  });
  resumeStore.workExperience.forEach((item) => {
    const title = item.company || "未命名公司";
    list.push({
      label: `工作: ${title}`,
      value: `公司名称：${item.company || ""}\n职位：${item.position || ""}\n工作内容：${item.description || ""}`,
    });
  });
  return list;
});

const jd = inject<Ref<string>>("jd");
const resumeProject = inject<Ref<string>>("resumeProject");

const handleExperienceChange = (value: string) => {
  if (resumeProject) {
    resumeProject.value = value;
  }
};

// ---- 预设档案 ----
const { presets, save, remove } = useChatPresets();
const activePresetId = ref<string | null>(null);
const saveOpen = ref(false);
const saveName = ref("");

const presetOptions = computed(() =>
  presets.value.map((p) => ({ label: p.name, value: p.id }))
);

function applyPreset(id: string) {
  const preset = presets.value.find((p) => p.id === id);
  if (!preset || !jd || !resumeProject) return;
  jd.value = preset.jd;
  resumeProject.value = preset.experience;
  activePresetId.value = id;
  message.success(`已应用预设「${preset.name}」`);
}

function openSave() {
  saveName.value = "";
  saveOpen.value = true;
}

function confirmSave() {
  if (!jd?.value && !resumeProject?.value) {
    message.warning("JD 与经历都为空，没有可保存的内容");
    return;
  }
  const preset = save(saveName.value, jd?.value ?? "", resumeProject?.value ?? "");
  activePresetId.value = preset.id;
  saveOpen.value = false;
  message.success(`已保存预设「${preset.name}」`);
}

function removeCurrent() {
  if (!activePresetId.value) return;
  remove(activePresetId.value);
  activePresetId.value = null;
  message.success("预设已删除");
}
</script>

<template>
  <div class="data-input">
    <!-- 预设档案管理 -->
    <div class="preset-section">
      <div class="input-header">
        <span class="header-title">预设档案</span>
        <span class="header-sub">保存常用的岗位与经历组合</span>
      </div>
      <div class="preset-row">
        <a-select
          :value="undefined"
          placeholder="加载已保存的预设…"
          :options="presetOptions"
          class="preset-select"
          @change="(v: any) => applyPreset(String(v))"
        />
        <a-button size="small" @click="openSave">存为预设</a-button>
        <a-button v-if="activePresetId" size="small" danger ghost @click="removeCurrent">删除</a-button>
      </div>
    </div>

    <div class="input-section">
      <div class="input-header">
        <span class="header-title">岗位 JD</span>
        <span class="header-sub">岗位要求</span>
      </div>
      <a-textarea v-model:value="jd" placeholder="粘贴目标岗位的职位描述（JD）..." class="custom-textarea" />
    </div>

    <div class="select-section">
      <label>使用整份当前简历（模拟面试） <a-switch v-model:checked="whole" /></label>
      <span class="header-title">面试官风格</span>
      <a-select v-model:value="style" :options="[
        { value:'gentle', label:'温和引导' }, { value:'technical', label:'技术深挖' },
        { value:'stress', label:'压力拷打' }, { value:'hr', label:'HR' }]" />
    </div>
    <!-- 选项框-用户可以选择一段经历来进行问答 -->
    <div class="select-section">
      <div class="input-header">
        <span class="header-title">从简历导入经历</span>
        <span class="header-sub">选择一段经历进行深挖或拷打</span>
      </div>
      <a-select
        v-model:value="selectedExperience"
        placeholder="请选择项目或工作经历"
        :options="experienceOptions"
        allow-clear
        @change="(v: any) => v && handleExperienceChange(String(v))"
      />
    </div>

    <div class="input-section" id="input-value">
      <div class="input-header">
        <span class="header-title">当前经历</span>
        <span class="header-sub">建议一次深挖一段经历</span>
      </div>
      <a-textarea
        v-model:value="resumeProject"
        placeholder="输入或从上方选择一段项目 / 实习 / 工作经历..."
        class="custom-textarea"
      />
    </div>

    <!-- 存为预设弹窗 -->
    <a-modal v-model:open="saveOpen" title="存为预设档案" ok-text="保存" cancel-text="取消" @ok="confirmSave">
      <a-input v-model:value="saveName" placeholder="预设名称，如：字节前端-秋招" :maxlength="30" />
    </a-modal>
  </div>
</template>

<style scoped>
.data-input {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px;
  background: var(--bg-card-color);
  overflow-y: auto;
}

.input-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.header-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-color);
}

.header-sub {
  font-size: 12px;
  color: var(--text-muted);
}

.preset-section,
.select-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
}

.preset-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.preset-select {
  flex: 1;
  min-width: 0;
}

.input-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 120px;
}

.custom-textarea {
  flex: 1;
  height: 100% !important;
  resize: none;
}
</style>
