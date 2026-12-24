<script setup lang="ts">
import { computed } from 'vue'
import type { GeneratedResumeResponse, KnowledgeHit } from '../../../types/agent'

const props = defineProps<{
  generatedResult: GeneratedResumeResponse | null
  templateCount: number
  pageLoading: boolean
  isAdmin: boolean
  lastRunRagEnabled: boolean
}>()
defineEmits<{ apply: []; edit: [] }>()

const knowledgeHits = computed<KnowledgeHit[]>(() => props.generatedResult?.meta.knowledgeHits ?? []);

const PROVIDER_LABELS: Record<string, string> = {
  llm: "AI 大模型生成",
  "local-fallback": "本地模板回退生成",
};

function providerLabel(provider: string) {
  return PROVIDER_LABELS[provider] || provider;
}
</script>

<template>
  <section class="right-panel">
    <div class="result-header">
      <div>
        <h2>生成结果预览</h2>
        <p>生成后可直接写回简历编辑器，再继续手工微调。</p>
      </div>
      <div class="result-actions">
        <a-button :disabled="!generatedResult" @click="$emit('apply')">应用到编辑器</a-button>
        <a-button type="primary" ghost :disabled="!generatedResult" @click="$emit('edit')">
          去简历编辑页
        </a-button>
      </div>
    </div>

    <a-spin :spinning="pageLoading">
      <div class="status-cards">
        <div class="mini-card">
          <span>模板数量</span>
          <strong>{{ templateCount }}</strong>
        </div>
        <div class="mini-card">
          <span>当前生成模式</span>
          <strong>{{ generatedResult ? providerLabel(generatedResult.meta.provider) : '未生成' }}</strong>
        </div>
      </div>

      <a-empty v-if="!generatedResult" description="还没有生成结果，确认档案信息后点击生成" />

      <template v-else>
        <a-alert
          v-if="generatedResult.meta.fallbackReason"
          type="warning"
          show-icon
          class="fallback-alert"
          :message="`本次为本地回退生成：${generatedResult.meta.fallbackReason}`"
          :description="isAdmin ? '在「模型服务」中配置可用的模型接口后即可获得 AI 生成结果。' : '可在「账号与设置」中配置自己的模型接口，或联系管理员配置后获得 AI 生成结果。'"
        />

        <div class="result-card">
          <div class="card-head">
            <h3>生成元信息</h3>
            <a-tag class="template-style-tag" color="blue">{{ generatedResult.meta.templateName }}</a-tag>
          </div>
          <p>生成提供方：{{ providerLabel(generatedResult.meta.provider) }}</p>

          <div class="kb-refs">
            <div class="kb-refs-title">
              <span>本次参考的知识库片段</span>
              <a-tag v-if="knowledgeHits.length" class="knowledge-hit-tag">{{ knowledgeHits.length }} 条</a-tag>
            </div>
            <p v-if="!lastRunRagEnabled" class="kb-refs-empty">
              本次未启用知识库参考。可在「生成策略」中打开 RAG 开关，让 AI 参考范文与岗位规范。
            </p>
            <p v-else-if="knowledgeHits.length === 0" class="kb-refs-empty">
              未命中相关参考资料。{{ isAdmin ? '可在「知识库管理」中补充目标岗位的范文或 JD。' : '可联系管理员补充目标岗位的范文或 JD。' }}
            </p>
            <ol v-else class="kb-refs-list">
              <li v-for="(item, index) in knowledgeHits" :key="`${item.documentId}-${index}`" class="kb-ref-item">
                <div class="kb-ref-head">
                  <a-tooltip :title="`相关度排名第 ${index + 1}（匹配分 ${item.score}，仅用于本次结果内排序）`">
                    <span class="kb-ref-rank">{{ index + 1 }}</span>
                  </a-tooltip>
                  <strong class="kb-ref-name">{{ item.documentName }}</strong>
                  <a-tag v-if="item.category" class="knowledge-hit-tag">{{ item.category }}</a-tag>
                  <span v-if="index === 0" class="kb-ref-top">最相关</span>
                </div>
                <p v-if="item.snippet" class="kb-ref-snippet">{{ item.snippet }}</p>
              </li>
            </ol>
          </div>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>个人总结</h3>
          </div>
          <p class="multiline">{{ generatedResult.resumeData.summary }}</p>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>基本信息</h3>
          </div>
          <div class="info-grid">
            <div><span>姓名</span><strong>{{ generatedResult.resumeData.personalInfo.name || '-' }}</strong></div>
            <div><span>岗位</span><strong>{{ generatedResult.resumeData.personalInfo.applicationPosition || '-' }}</strong></div>
            <div><span>学校</span><strong>{{ generatedResult.resumeData.personalInfo.university || '-' }}</strong></div>
            <div><span>专业</span><strong>{{ generatedResult.resumeData.personalInfo.major || '-' }}</strong></div>
          </div>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>教育经历</h3>
          </div>
          <div v-for="item in generatedResult.resumeData.education" :key="item.id" class="result-item">
            <strong>{{ item.school || '未填写学校' }}</strong>
            <span>{{ item.degree }} {{ item.major }}</span>
            <small>{{ item.startDate }} - {{ item.endDate }}</small>
          </div>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>项目经历</h3>
          </div>
          <a-empty v-if="generatedResult.resumeData.projects.length === 0" description="暂无项目经历" />
          <div v-for="item in generatedResult.resumeData.projects" :key="item.id" class="result-item">
            <strong>{{ item.projectName }}</strong>
            <span>{{ item.role }}</span>
            <small>{{ item.startDate }} - {{ item.endDate }}</small>
            <p class="multiline">{{ item.description }}</p>
          </div>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>工作经历</h3>
          </div>
          <a-empty v-if="generatedResult.resumeData.workExperience.length === 0" description="暂无工作经历" />
          <div v-for="item in generatedResult.resumeData.workExperience" :key="item.id" class="result-item">
            <strong>{{ item.company }}</strong>
            <span>{{ item.position }}</span>
            <small>{{ item.startDate }} - {{ item.endDate }}</small>
            <p class="multiline">{{ item.description }}</p>
          </div>
        </div>

        <div class="result-card">
          <div class="card-head">
            <h3>技能与奖项</h3>
          </div>
          <div class="tag-list">
            <a-tag v-for="item in generatedResult.resumeData.skills" :key="item.id" class="skill-tag" color="cyan">
              {{ item.skillName }}
            </a-tag>
          </div>
          <div class="result-item" v-for="item in generatedResult.resumeData.honors" :key="item.id">
            <strong>{{ item.honorName }}</strong>
            <p class="multiline">{{ item.description }}</p>
          </div>
        </div>
      </template>
    </a-spin>
  </section>
</template>

<style scoped>
.right-panel {
  border-radius: 22px;
  border: 1px solid var(--border-color);
  background: var(--panel-gradient);
  box-shadow: var(--panel-shadow);
}

.right-panel {
  padding: 22px;
  overflow-y: auto;
}

.result-header {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.result-header h2,
.card-head h3,
.result-item strong,
.mini-card strong {
  margin: 0;
  color: var(--text-color);
}

.result-header p,
.result-card > p {
  margin: 6px 0 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.card-head,
.result-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.result-card,
.mini-card {
  border-radius: 14px;
  border: 1px solid var(--border-color);
  background: var(--inset-bg-strong);
}

.result-card {
  padding: 16px;
}

.result-card + .result-card {
  margin-top: 14px;
}

.result-item p {
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--text-muted);
}

.status-cards,
.info-grid {
  display: grid;
  gap: 12px;
}

.mini-card,
.info-grid > div {
  padding: 14px;
  border-radius: 14px;
  background: var(--inset-bg-strong);
  border: 1px solid var(--border-color);
}

.mini-card span,
.info-grid span {
  display: block;
  margin-bottom: 8px;
  color: var(--text-muted);
  font-size: 12px;
}

.mini-card strong,
.info-grid strong {
  color: var(--text-color);
  font-size: 15px;
}

.result-item span,
.result-item small {
  margin: 4px 0 0;
  display: block;
  color: var(--text-muted);
}

.result-header {
  margin-bottom: 18px;
}

.fallback-alert {
  margin-bottom: 14px;
}

.status-cards {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin-bottom: 16px;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.template-style-tag,
.knowledge-hit-tag,
.skill-tag {
  border: 1px solid var(--border-color) !important;
  background: var(--inset-bg-strong) !important;
  color: var(--text-color) !important;
}

.result-item + .result-item {
  margin-top: 12px;
}

.kb-refs {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--border-color);
}

.kb-refs-title {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-color);
  font-weight: 600;
  font-size: 14px;
}

.kb-refs-empty {
  margin: 8px 0 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.kb-refs-list {
  margin: 10px 0 0;
  padding: 0;
  list-style: none;
}

.kb-ref-item {
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--inset-bg);
  border: 1px solid var(--border-color);
}

.kb-ref-item + .kb-ref-item {
  margin-top: 8px;
}

.kb-ref-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.kb-ref-rank {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--primary-color);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  cursor: help;
}

.kb-ref-name {
  min-width: 0;
  color: var(--text-color);
  word-break: break-all;
}

.kb-ref-head .knowledge-hit-tag {
  margin: 0;
}

.kb-ref-top {
  color: var(--primary-color);
  font-size: 12px;
}

.kb-ref-snippet {
  margin: 6px 0 0;
  padding-left: 10px;
  border-left: 3px solid var(--border-color);
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 768px) {
  .right-panel {
      padding: 14px;
      border-radius: 14px;
    }

  .right-panel {
      margin-top: 12px;
    }

  .result-header,
  .card-head,
  .result-actions {
      align-items: stretch;
      flex-direction: column;
    }

  .result-header h2 {
      font-size: 20px;
    }

  .status-cards,
  .info-grid {
      grid-template-columns: 1fr;
    }

  .result-actions :deep(.ant-btn) {
      width: 100%;
    }
}
</style>
