<script setup lang="ts">
import type { InterviewSessionMeta } from '../../../types/interview'
defineProps<{ items: InterviewSessionMeta[] }>()
const open = defineModel<boolean>('open')
defineEmits<{ load: [id:string]; remove: [id:string] }>()
</script>
<template>
  <a-drawer v-model:open="open" title="面试历史记录" placement="right" width="min(380px, 95vw)">
    <a-empty v-if="!items.length" description="暂无面试记录" />
    <article v-for="s in items" :key="s.id">
      <h3>{{ s.title }}</h3>
      <p>{{ new Date(s.updatedAt).toLocaleString() }} · 第 {{ s.currentTopicIndex + 1 }}/{{ s.maxQuestions }} 题</p>
      <a-button @click="$emit('load',s.id)">{{ s.status === 'completed' ? '查看复盘' : '继续面试' }}</a-button>
      <a-popconfirm title="删除本场面试和复盘？" @confirm="$emit('remove',s.id)"><a-button type="link" danger>删除</a-button></a-popconfirm>
      <a-divider />
    </article>
  </a-drawer>
</template>
