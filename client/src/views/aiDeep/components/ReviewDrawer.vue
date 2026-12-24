<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { dueReviewCards, readReviewCards, scheduleReview, writeReviewCards, type ReviewCard, type ReviewGrade } from '../../../utils/reviewSchedule'
import { SESSION_CHANGED_EVENT } from '../../../utils/auth'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; changed: [] }>()
const cards = ref<ReviewCard[]>([])
const revealed = ref(false)
const now = ref(new Date())
const due = computed(() => dueReviewCards(cards.value, now.value))
const current = computed(() => due.value[0])

watch(() => props.open, open => {
  if (open) {
    cards.value = readReviewCards()
    now.value = new Date()
    revealed.value = false
  }
})

function grade(value: ReviewGrade) {
  if (!current.value) return
  const target = current.value
  cards.value = cards.value.map(card => card.id === target.id ? scheduleReview(card, value) : card)
  writeReviewCards(cards.value)
  now.value = new Date()
  revealed.value = false
  emit('changed')
}
function removeCurrent() {
  if (!current.value) return
  cards.value = cards.value.filter(card => card.id !== current.value?.id)
  writeReviewCards(cards.value)
  revealed.value = false
  emit('changed')
}
function dueLabel(value: string) {
  return new Date(value).toLocaleDateString('zh-CN', { year: 'numeric', month: 'short', day: 'numeric' })
}
function reloadForAccount() {
  if (!props.open) return
  cards.value = readReviewCards()
  now.value = new Date()
  revealed.value = false
}
onMounted(() => window.addEventListener(SESSION_CHANGED_EVENT, reloadForAccount))
onBeforeUnmount(() => window.removeEventListener(SESSION_CHANGED_EVENT, reloadForAccount))
</script>

<template>
  <a-drawer :open="open" title="面试待复习" placement="right" :width="420" @close="emit('close')">
    <div class="deck-summary">
      <strong>今日待复习 {{ due.length }} 张</strong>
      <span>清单共 {{ cards.length }} 张</span>
    </div>
    <template v-if="current">
      <a-card class="flashcard" :bordered="false">
        <div class="source">{{ current.sourceTitle }} · 第 {{ current.repetitions + 1 }} 轮</div>
        <h3>{{ current.question }}</h3>
        <div v-if="revealed" class="answer">{{ current.answer }}</div>
        <a-button v-else type="primary" block @click="revealed = true">显示参考要点</a-button>
        <div v-if="revealed" class="grade-actions">
          <a-button danger @click="grade(0)">忘了</a-button>
          <a-button @click="grade(3)">较难</a-button>
          <a-button type="primary" ghost @click="grade(4)">记得</a-button>
          <a-button type="primary" @click="grade(5)">很熟</a-button>
        </div>
        <div v-if="revealed" class="schedule-hint">评分后按 <a href="https://super-memory.com/english/ol/sm2.htm" target="_blank" rel="noopener noreferrer">SM-2 记忆曲线</a> 安排下次复习</div>
        <a-button type="link" danger class="remove" @click="removeCurrent">移除此卡片</a-button>
      </a-card>
    </template>
    <a-empty v-else :description="cards.length ? '今天的卡片已复习完' : '结束模拟面试后，弱项会自动加入清单'">
      <template #image><span class="empty-mark">✓</span></template>
    </a-empty>
    <div v-if="cards.length" class="upcoming">
      <h4>下一批复习</h4>
      <div v-for="card in cards.filter(item => !due.some(itemDue => itemDue.id === item.id)).slice(0, 5)" :key="card.id" class="upcoming-row">
        <span>{{ card.question }}</span><small>{{ dueLabel(card.dueAt) }}</small>
      </div>
    </div>
  </a-drawer>
</template>

<style scoped>
.deck-summary { display:flex; justify-content:space-between; gap:12px; margin-bottom:16px; color:var(--text-muted); }
.deck-summary strong { color:var(--text-color); }
.flashcard { background:var(--bg-color); border:1px solid var(--border-color); border-radius:14px; }
.source { color:var(--text-muted); font-size:12px; }
.flashcard h3 { margin:16px 0; font-size:18px; line-height:1.55; }
.answer { white-space:pre-wrap; background:var(--bg-card-color); border-radius:10px; padding:14px; line-height:1.7; }
.grade-actions { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:6px; margin-top:14px; }
.grade-actions :deep(.ant-btn) { padding-inline:6px; }
.schedule-hint { margin-top:10px; color:var(--text-muted); font-size:12px; text-align:center; }
.remove { padding-inline:0; margin-top:6px; }
.empty-mark { display:inline-flex; width:56px; height:56px; border-radius:50%; align-items:center; justify-content:center; background:var(--bg-color); color:var(--primary-color); font-size:32px; }
.upcoming { margin-top:24px; }
.upcoming h4 { margin-bottom:8px; }
.upcoming-row { display:flex; justify-content:space-between; gap:12px; padding:9px 0; border-bottom:1px solid var(--border-color); }
.upcoming-row span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.upcoming-row small { flex:none; color:var(--text-muted); }
</style>
