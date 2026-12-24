<script setup lang="ts">
import type { InterviewReport } from '../../../types/interview'
defineProps<{ report: InterviewReport }>()
const labels = { strong_hire: '强烈推荐', hire: '推荐', borderline: '待定', no_hire: '暂不推荐' }
</script>
<template>
  <a-card title="面试复盘" class="report">
    <h2>{{ report.overallScore }} 分 <a-tag color="blue">{{ labels[report.recommendation] }}</a-tag></h2>
    <p>{{ report.provider === 'llm' ? '模型评估' : '本地规则估算' }}</p>
    <div v-for="d in report.dimensions" :key="d.key">
      <strong>{{ d.name }} · {{ d.score }}/5</strong>
      <a-progress :percent="d.score * 20" :show-info="false" />
      <p>{{ d.comment }}</p>
    </div>
    <p>优势　{{ report.strengths.join('、') || '暂无' }}</p>
    <p>待改进　{{ report.weaknesses.join('、') || '暂无' }}</p>
    <h3>逐题点评</h3>
    <details v-for="(r, i) in report.turnReviews" :key="i">
      <summary>{{ i + 1 }} · {{ r.question }}（{{ r.score }} 分）</summary>
      <p>{{ r.answerSummary }}</p><p>建议　{{ r.improvedAnswerHint }}</p>
    </details>
    <h3>简历修改建议</h3><p v-for="s in report.resumeFeedbackSuggestions" :key="s">{{ s }}</p>
  </a-card>
</template>
<style scoped>
.report { flex:none; overflow-wrap:anywhere; }
summary { cursor:pointer; padding:8px 0; }
h3 { margin-top:16px; }
</style>
