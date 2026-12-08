<template>
  <!-- 个人信息:主栏为页眉,侧栏为纵向名片,通栏布局由 SchemaRenderer 单独渲染 -->
  <div v-if="sectionKey === 'personalInfo'" class="sr-profile" :class="[`sr-profile--${area}`, `sr-profile--${headerStyle}`]">
    <div v-if="showAvatar" class="sr-avatar" :class="`sr-avatar--${schema.header.avatarShape}`">
      <img :src="info.avatar" alt="头像" />
    </div>
    <div class="sr-profile-main">
      <h1 v-if="info.name" class="sr-name">{{ info.name }}</h1>
      <p v-if="info.applicationPosition" class="sr-position">求职意向:{{ info.applicationPosition }}</p>
      <ul v-if="contacts.length" class="sr-contacts">
        <li v-for="item in contacts" :key="item.key">
          <i :class="item.icon" aria-hidden="true"></i><span>{{ item.text }}</span>
        </li>
      </ul>
    </div>
  </div>

  <section v-else-if="hasContent" class="sr-section" :class="`sr-section--${sectionKey}`">
    <h2 class="sr-title"><span>{{ sectionLabels[sectionKey] }}</span></h2>

    <template v-if="sectionKey === 'education'">
      <div v-for="edu in education" :key="edu.id" class="sr-item">
        <div class="sr-item-head">
          <strong>{{ edu.school }}</strong>
          <span v-if="edu.startDate" class="sr-date">{{ edu.startDate }} - {{ edu.endDate || '至今' }}</span>
        </div>
        <div v-if="edu.major || edu.degree" class="sr-sub">{{ [edu.major, edu.degree].filter(Boolean).join(' · ') }}</div>
      </div>
    </template>

    <template v-else-if="sectionKey === 'workExperience'">
      <div v-for="work in workExperience" :key="work.id" class="sr-item">
        <div class="sr-item-head">
          <strong>{{ work.company }}</strong>
          <span v-if="work.startDate" class="sr-date">{{ work.startDate }} - {{ work.endDate || '至今' }}</span>
        </div>
        <div v-if="work.position" class="sr-sub">{{ work.position }}</div>
        <div class="sr-rich" v-html="safeMarked(work.description)"></div>
      </div>
    </template>

    <template v-else-if="sectionKey === 'projects'">
      <div v-for="project in projects" :key="project.id" class="sr-item">
        <div class="sr-item-head">
          <strong>{{ project.projectName }}</strong>
          <span v-if="project.startDate" class="sr-date">{{ project.startDate }} - {{ project.endDate || '至今' }}</span>
        </div>
        <div v-if="project.role" class="sr-sub">{{ project.role }}</div>
        <div v-if="project.briefIntroduction" class="sr-rich sr-brief" v-html="safeMarked(project.briefIntroduction)"></div>
        <div class="sr-rich" v-html="safeMarked(project.description)"></div>
      </div>
    </template>

    <template v-else-if="sectionKey === 'skills'">
      <div class="sr-skills">
        <div v-for="skill in skills" :key="skill.id" class="sr-skill sr-rich" v-html="safeMarked(skill.skillName)"></div>
      </div>
    </template>

    <template v-else-if="sectionKey === 'honors'">
      <div v-for="honor in honors" :key="honor.id" class="sr-honor">
        <span class="sr-rich" v-html="safeMarked(honor.honorName)"></span>
        <span v-if="honor.date" class="sr-date">{{ honor.date }}</span>
      </div>
    </template>

    <template v-else-if="sectionKey === 'summary'">
      <div class="sr-rich" v-html="safeMarked(summary)"></div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { safeMarked } from '@/utils/safeMarked';
import { sectionLabels } from '@/constants/sectionLabels';
import type { SectionKey } from '@/types/resume';
import type { TemplateSchema } from '@/types/template';
import type { ResumeView } from './resumeView';

const props = defineProps<{
  sectionKey: SectionKey;
  resume: ResumeView;
  schema: TemplateSchema;
  area: 'main' | 'side';
}>();

const filled = (...values: unknown[]) => values.some((v) => typeof v === 'string' ? v.trim() !== '' : Boolean(v));

const info = computed(() => props.resume.personalInfo);
const headerStyle = computed(() => (props.area === 'side' ? 'center' : props.schema.header.style));
const showAvatar = computed(() => props.schema.header.showAvatar && Boolean(info.value.avatar));

const contacts = computed(() => {
  const p = info.value;
  const rows: Array<{ key: string; icon: string; text: string }> = [
    { key: 'gender', icon: 'fas fa-user', text: p.gender },
    { key: 'age', icon: 'fas fa-birthday-cake', text: p.age ? `${p.age}岁` : '' },
    { key: 'politicalStatus', icon: 'fas fa-flag', text: p.politicalStatus },
    { key: 'phone', icon: 'fas fa-phone', text: p.phone },
    { key: 'email', icon: 'fas fa-envelope', text: p.email },
    { key: 'university', icon: 'fas fa-university', text: p.university },
    { key: 'major', icon: 'fas fa-graduation-cap', text: p.major },
    { key: 'website', icon: 'fas fa-globe', text: p.website },
  ];
  return rows.filter((r) => filled(r.text));
});

// 编辑器会为每个分区预置一条空记录,空记录不渲染(避免空标题/空卡片)
const education = computed(() => props.resume.education.filter((e) => filled(e.school, e.major, e.degree)));
const workExperience = computed(() => props.resume.workExperience.filter((w) => filled(w.company, w.position, w.description)));
const projects = computed(() => props.resume.projects.filter((p) => filled(p.projectName, p.role, p.description, p.briefIntroduction)));
const skills = computed(() => props.resume.skills.filter((s) => filled(s.skillName)));
const honors = computed(() => props.resume.honors.filter((h) => filled(h.honorName)));
const summary = computed(() => props.resume.summary);

const hasContent = computed(() => {
  switch (props.sectionKey) {
    case 'education': return education.value.length > 0;
    case 'workExperience': return workExperience.value.length > 0;
    case 'projects': return projects.value.length > 0;
    case 'skills': return skills.value.length > 0;
    case 'honors': return honors.value.length > 0;
    case 'summary': return filled(summary.value);
    default: return false;
  }
});
</script>
