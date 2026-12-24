<script setup lang="ts">
import { resumeDataFromStore } from '../../../utils/resumeMapper'
import InterviewHistoryDrawer from './InterviewHistoryDrawer.vue'
import InterviewReportCard from './InterviewReportCard.vue'
import ReviewDrawer from './ReviewDrawer.vue'
import { useInterviewSession } from '../../../composables/useInterviewSession'
import { useResumeStore } from '../../../store'
import type { InterviewSessionMeta } from '../../../types/interview'
import { watch, ref, nextTick, computed, inject, type Ref } from "vue";
import { message as antdMessage } from "ant-design-vue";
import {
  FileSearchOutlined,
  AuditOutlined,
  ReloadOutlined,
  CopyOutlined,
  SendOutlined,
  StopOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
} from "@ant-design/icons-vue";
import { sendToQwenAIDialogue } from "../../../api/qwenAPI";
import type { DialogueHistory, AIDialogue } from "../../../types/aiDialogue";
import { safeMarked } from "@/utils/safeMarked";
import { addReportCards, dueReviewCards, readReviewCards } from '../../../utils/reviewSchedule'

interface ChatMessage extends AIDialogue {
  isError?: boolean;
}

const jd = inject<Ref<string>>("jd", ref(""));
const resumeProject = inject<Ref<string>>("resumeProject", ref(""));

const chatHistoryRef = ref<HTMLElement>();
const isLoading = ref(false);
// true 为经历深挖，false 为模拟面试，undefined 为未选择
const userChoose = ref<boolean | undefined>(undefined);
const inputText = ref("");
const messages = ref<ChatMessage[]>([]);
const interview = useInterviewSession()
const { session, transcript, last, history, drawer } = interview
const style = inject<Ref<InterviewSessionMeta['style']>>('interviewStyle')!
const whole = inject<Ref<boolean>>('useWholeResume')!
const store = useResumeStore()
const end = computed(() => Boolean(session.value?.report || last.value?.action === 'wrap_up'))
const conversation = computed<ChatMessage[]>(() => session.value ? transcript.value : messages.value)
const reviewOpen = ref(false)
const reviewVersion = ref(0)
const reviewDueCount = computed(() => {
  reviewVersion.value
  return dueReviewCards(readReviewCards()).length
})

// 用于支持「停止生成」与「重置对话」时丢弃在飞流回调
let activeRequestId = 0;

const hasStarted = computed(() => userChoose.value !== undefined && userChoose.value !== null);
const visibleMessages = computed(() =>
  conversation.value
    .map((msg, idx) => ({ msg, idx }))
    .filter(({ msg }) => msg.role !== "system")
);
const canEndInterview = computed(() => session.value && !session.value.report)
const canSend = computed(
  () => Boolean(inputText.value.trim()) && hasStarted.value && !isLoading.value && !end.value
);

const buildApiHistory = (list: ChatMessage[]): DialogueHistory =>
  list
    .filter((m) => !m.isError)
    .map((m) => ({ role: m.role, content: m.content }));

const scrollToBottom = async () => {
  await nextTick();
  if (chatHistoryRef.value) {
    chatHistoryRef.value.scrollTop = chatHistoryRef.value.scrollHeight;
  }
};

const formatMessage = (content: string) => {
  const cleaned = content
    .replace(/```resume[\s\S]*?```/g, "")
    .replace(/```岗位jd[\s\S]*?```/g, "");
  return safeMarked(cleaned);
};

const plainTextOf = (content: string) =>
  content
    .replace(/```resume[\s\S]*?```/g, "")
    .replace(/```岗位jd[\s\S]*?```/g, "")
    .trim();

const copyMessage = async (content: string) => {
  const text = plainTextOf(content);
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    antdMessage.success("已复制到剪贴板");
  } catch {
    antdMessage.warning("复制失败，请手动选中复制");
  }
};

const runDialogueRequest = async () => {
  const requestId = ++activeRequestId;
  isLoading.value = true;
  const payload = buildApiHistory(messages.value);

  try {
    await sendToQwenAIDialogue(payload, (responseText, isComplete, error) => {
      if (requestId !== activeRequestId) return;

      const last = messages.value[messages.value.length - 1];
      if (!last || last.role !== "assistant") {
        messages.value.push({
          role: "assistant",
          content: responseText,
          isError: Boolean(error),
        });
      } else {
        last.content = responseText;
        if (error) last.isError = true;
      }

      if (isComplete && !error) {
        const currentLast = messages.value[messages.value.length - 1];
        if (currentLast && currentLast.role === "assistant") {
          const match =
            currentLast.content.match(/```resume\s*([\s\S]*?)```/) ||
            (userChoose.value ? currentLast.content.match(/```([\s\S]*?)```/) : null);
          if (match) {
            resumeProject.value = match[1].trim();
            currentLast.content = currentLast.content.replace(
              /```resume[\s\S]*?```/g,
              "`已自动回填到右侧「当前经历」`"
            );
          }
        }
      }
      scrollToBottom();
    });
  } catch (err) {
    if (requestId !== activeRequestId) return;
    console.error("AI 处理失败:", err);
    messages.value.push({
      role: "assistant",
      content: "AI 处理失败，请检查服务端连接或模型配置后重试。",
      isError: true,
    });
  } finally {
    if (requestId === activeRequestId) {
      isLoading.value = false;
      scrollToBottom();
    }
  }
};

// 选择「经历深挖」或「模拟面试」
const choose = async (isExtend: boolean) => {
  if (isLoading.value) return;
  if (!isExtend) {
    if (jd.value.trim().length < 10 || (!whole.value && !resumeProject.value.trim())) {
      return antdMessage.warning('请填写至少 10 字的 JD，并选择整份简历或填写经历')
    }
    isLoading.value = true
    const ok = await interview.start({ jobDescription: jd.value.trim(), style: style.value,
      resumeData: whole.value ? resumeDataFromStore(store) : null,
      focusExperience: whole.value ? '' : resumeProject.value })
    isLoading.value = false
    if (ok) userChoose.value = false
    return
  }
  userChoose.value = true
  messages.value = []
  if (isExtend) {
    messages.value.push({
      role: "system",
      content:
        "你是一个AI助手，请根据用户输入的岗位jd以及工作/项目经历进行深度优化，你的身份是一个简历优化师，你可以通过查看我的岗位jd和我的经历不断询问我问题，你是主导者，要主导本次对话，每轮对话都要根据我的简历主动提出问题等我回复你，然后你不断修改简历，然后帮我优化我的简历，如果简历有优化，请使用```resume   ```进行包裹！一行为一条内容",
    });
    messages.value.push({
      role: "user",
      content: `您好，请读取我的这段项目/工作经历以及岗位jd！${"```resume" + resumeProject.value + " ```"}  ${"```岗位jd" + jd.value + " ```"}`,
    });
  }
  await scrollToBottom();
  await runDialogueRequest();
};

const sendMessage = async () => {
  const text = inputText.value.trim();
  if (!text || !canSend.value) return;
  if (session.value) {
    isLoading.value = true
    if (await interview.answer(text)) inputText.value = ''
    isLoading.value = false
    return
  }
  messages.value.push({ role: "user", content: text });
  inputText.value = "";
  await scrollToBottom();
  await runDialogueRequest();
};

const handleInputKeydown = (e: KeyboardEvent) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
};

// 停止当前流式输出
const stopGenerating = () => {
  if (!userChoose.value) return interview.stop()
  activeRequestId++;
  isLoading.value = false;
  const last = messages.value[messages.value.length - 1];
  if (last && last.role === "assistant" && !last.content.trim()) {
    messages.value.pop();
  }
};

// 失败消息一键重试
const retryLast = async () => {
  if (isLoading.value) return;
  const last = messages.value[messages.value.length - 1];
  if (last && last.isError) {
    messages.value.pop();
  }
  await runDialogueRequest();
};

watch(transcript, scrollToBottom)
watch(() => [session.value?.id, session.value?.report] as const, ([id, report]) => {
  if (id && report) {
    addReportCards(report, id)
    reviewVersion.value++
  }
}, { immediate: true })
async function endInterview() {
  isLoading.value = true
  await interview.finish()
  isLoading.value = false
  await scrollToBottom()
}
async function resumeInterview(id: string) {
  if (await interview.load(id)) {
    inputText.value = ''
    userChoose.value = false
    await scrollToBottom()
  }
}
async function removeInterview(id: string) {
  if (await interview.remove(id) && !session.value && userChoose.value === false) restart()
}

// 重置对话（随时可重开或切换模式）
const restart = () => {
  activeRequestId++;
  isLoading.value = false;
  messages.value = [];
  session.value = undefined
  userChoose.value = undefined;
  inputText.value = "";
};
</script>

<template>
  <div class="chat-container">
    <!-- 顶部轻工具栏 -->
    <div class="chat-toolbar">
      <div class="toolbar-left">
        <span class="toolbar-title">AI 深度交流</span>
        <a-tag v-if="hasStarted" color="blue" class="mode-tag">
          {{ userChoose ? "经历深挖" : "模拟面试" }}
        </a-tag>
      </div>
      <div class="toolbar-right">
        <a-button size="small" :disabled="isLoading" @click="interview.browse">历史记录</a-button>
        <a-button size="small" @click="reviewOpen = true">待复习 <a-badge :count="reviewDueCount" :overflow-count="99" /></a-button>
        <a-button
          v-if="canEndInterview"
          type="primary"
          size="small"
          :disabled="isLoading"
          @click="endInterview"
        >
          <template #icon><check-circle-outlined /></template>
          结束并评分
        </a-button>
        <a-popconfirm
          v-if="hasStarted && !isLoading"
          title="确定清空当前对话并重新选择模式吗？"
          ok-text="重置"
          cancel-text="取消"
          @confirm="restart"
        >
          <a-button size="small">
            <template #icon><reload-outlined /></template>
            重置对话
          </a-button>
        </a-popconfirm>
      </div>
    </div>

    <InterviewHistoryDrawer v-model:open="drawer" :items="history" @load="resumeInterview" @remove="removeInterview" />
    <ReviewDrawer :open="reviewOpen" @close="reviewOpen = false" @changed="reviewVersion++" />
    <div v-if="session && last" style="padding: 6px 18px">
      第 {{ last.topicIndex + 1 }}/{{ session.maxQuestions }} 题
      <a-tag color="blue">{{ session.report ? '已完成' : last.action === 'follow_up' ? '追问 ' + last.followUpDepth : last.action === 'wrap_up' ? '收尾' : '主问题' }}</a-tag>
      <a-progress :percent="100 * (last.topicIndex + 1) / session.maxQuestions" :show-info="false" />
    </div>
    <!-- 聊天内容区 -->
    <div class="chat-history" ref="chatHistoryRef">
      <!-- 未开始：空状态模式选择卡片 -->
      <div v-if="!hasStarted" class="empty-stage" id="ai-choose-content">
        <div class="empty-header">
          <h3>选择交流模式开始</h3>
          <p>先在右侧填写岗位 JD 与一段项目/工作经历（也可直接开始对话）</p>
        </div>
        <div class="mode-cards">
          <button type="button" class="mode-card" @click="choose(true)">
            <div class="mode-card-icon">
              <file-search-outlined />
            </div>
            <div class="mode-card-body">
              <div class="mode-card-title">经历深挖与润色</div>
              <div class="mode-card-desc">AI 逐轮追问项目细节，挖掘量化成果并自动回填右侧经历</div>
            </div>
          </button>
          <button type="button" class="mode-card" @click="choose(false)">
            <div class="mode-card-icon">
              <audit-outlined />
            </div>
            <div class="mode-card-body">
              <div class="mode-card-title">针对 JD 模拟面试</div>
              <div class="mode-card-desc">AI 扮演面试官逐题深挖拷打，结束可生成百分制评估报告</div>
            </div>
          </button>
        </div>
      </div>

      <!-- 对话消息列表 -->
      <template v-else>
        <div
          v-for="{ msg, idx } in visibleMessages"
          :key="idx"
          class="message-item"
          :class="[msg.role, { 'is-error': msg.isError }]"
        >
          <div class="message-content">
            <template v-if="msg.isError">
              <div class="error-bubble">
                <exclamation-circle-outlined class="error-icon" />
                <div class="error-body">
                  <div class="error-text">{{ msg.content }}</div>
                  <div class="error-actions">
                    <a-button size="small" type="primary" ghost :disabled="isLoading" @click="retryLast">
                      重试
                    </a-button>
                  </div>
                </div>
              </div>
            </template>
            <template v-else>
              <div class="message-text" v-html="formatMessage(msg.content)"></div>
              <div v-if="msg.role === 'assistant' && !isLoading" class="message-actions">
                <button type="button" class="msg-action-btn" @click="copyMessage(msg.content)">
                  <copy-outlined />
                  <span>复制</span>
                </button>
              </div>
            </template>
          </div>
        </div>

        <!-- 等待首字时的思考指示 -->
        <div
          v-if="isLoading && (!visibleMessages.length || visibleMessages[visibleMessages.length - 1].msg.role === 'user')"
          class="message-item assistant"
        >
          <div class="message-content">
            <div class="typing-indicator">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        </div>

        <InterviewReportCard v-if="session?.report" :report="session.report" />
      </template>
    </div>

    <!-- 底部输入区 -->
    <div class="chat-input" id="ai-chat-content">
      <a-textarea
        v-model:value="inputText"
        :auto-size="{ minRows: 2, maxRows: 5 }"
        :placeholder="hasStarted ? '输入回复，Enter 发送，Shift + Enter 换行...' : '请先在上方选择交流模式...'"
        :disabled="!hasStarted || isLoading || end"
        class="chat-textarea"
        @keydown="handleInputKeydown"
      />
      <div class="send-button">
        <a-button
          v-if="isLoading"
          danger
          type="primary"
          class="action-btn"
          @click="stopGenerating"
        >
          <template #icon><stop-outlined /></template>
          停止
        </a-button>
        <a-button
          v-else
          type="primary"
          class="action-btn"
          :disabled="!canSend"
          @click="sendMessage"
        >
          <template #icon><send-outlined /></template>
          发送
        </a-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  border-radius: 14px;
  overflow: hidden;
  background: var(--chat-bg);
}

/* 顶部轻工具栏 */
.chat-toolbar {
  flex-wrap: wrap;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-card-color);
  border-bottom: 1px solid var(--chat-border);
  flex-shrink: 0;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.toolbar-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color);
}

.mode-tag {
  margin: 0;
}

/* 消息滚动区 */
.chat-history {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 空状态模式选择卡片 */
.empty-stage {
  margin: auto 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
  padding: 16px 8px;
}

.empty-header {
  text-align: center;
}

.empty-header h3 {
  margin: 0 0 6px;
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color);
}

.empty-header p {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.mode-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  width: 100%;
  max-width: 560px;
}

.mode-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px;
  border-radius: 14px;
  background: var(--bg-card-color);
  border: 1px solid var(--border-color);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.mode-card:hover {
  border-color: var(--primary-color);
  box-shadow: 0 8px 24px var(--shadow-color);
  transform: translateY(-2px);
}

.mode-card:active {
  transform: translateY(0);
}

.mode-card-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 18px;
  color: var(--primary-color);
  background: rgba(81, 120, 156, 0.12);
}

.mode-card-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.mode-card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color);
}

.mode-card-desc {
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-muted);
}

/* 消息气泡 */
.message-item {
  display: flex;
  max-width: 85%;
}

.message-item.assistant {
  align-self: flex-start;
}

.message-item.user {
  align-self: flex-end;
}

.message-content {
  padding: 12px 16px;
  border-radius: 14px;
  min-width: 56px;
  max-width: 100%;
  overflow-wrap: break-word;
}

.assistant .message-content {
  background: var(--chat-ai-bubble);
  border-bottom-left-radius: 4px;
  color: var(--text-color);
  border: 1px solid var(--chat-border);
  box-shadow: 0 2px 8px var(--chat-bubble-shadow);
}

.user .message-content {
  background: var(--primary-color);
  color: #ffffff;
  border-bottom-right-radius: 4px;
  box-shadow: 0 4px 14px rgba(45, 91, 255, 0.18);
}

.user .message-text,
.user .message-text :deep(p),
.user .message-text :deep(li) {
  color: #ffffff;
}

.message-text {
  font-size: 14px;
  line-height: 1.65;
  word-break: break-word;
  max-width: 100%;
}

.message-text :deep(p) {
  margin: 0 0 8px;
}

.message-text :deep(p:last-child) {
  margin-bottom: 0;
}

.message-text :deep(pre) {
  background: var(--bg-color);
  padding: 10px 12px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 8px 0;
  border: 1px solid var(--chat-border);
  max-width: 100%;
  white-space: pre-wrap;
  word-break: break-all;
}

.message-text :deep(code) {
  background: var(--bg-color);
  padding: 2px 5px;
  border-radius: 4px;
  font-size: 13px;
}

.user .message-text :deep(code) {
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

/* 消息微操作 */
.message-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px dashed var(--chat-border);
}

.msg-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-muted);
  font-size: 12px;
  cursor: pointer;
  transition: color 0.15s ease, background 0.15s ease;
}

.msg-action-btn:hover {
  color: var(--primary-color);
  background: rgba(81, 120, 156, 0.1);
}

/* 错误提示气泡 */
.message-item.is-error .message-content {
  background: rgba(255, 77, 79, 0.08);
  border-color: rgba(255, 77, 79, 0.35);
}

.error-bubble {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.error-icon {
  color: #ff4d4f;
  font-size: 16px;
  margin-top: 3px;
  flex-shrink: 0;
}

.error-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.error-text {
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-color);
}

.error-actions {
  display: flex;
  gap: 8px;
}

/* 思考指示器 */
.typing-indicator {
  display: flex;
  gap: 5px;
  padding: 4px 2px;
  align-items: center;
}

.typing-indicator span {
  display: inline-block;
  width: 6px;
  height: 6px;
  background: var(--primary-color);
  opacity: 0.75;
  border-radius: 50%;
  animation: typing 1s infinite ease-in-out;
}

.typing-indicator span:nth-child(1) { animation-delay: 0.15s; }
.typing-indicator span:nth-child(2) { animation-delay: 0.3s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.45s; }

@keyframes typing {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-5px); }
}

/* 底部输入区 */
.chat-input {
  padding: 12px 16px;
  background: var(--bg-card-color);
  border-top: 1px solid var(--chat-border);
  display: flex;
  gap: 10px;
  align-items: flex-end;
  flex-shrink: 0;
}

.chat-textarea {
  flex: 1;
  border-radius: 10px;
}

.send-button {
  flex-shrink: 0;
}

.action-btn {
  height: 38px;
  padding: 0 18px;
  border-radius: 10px;
  font-weight: 500;
}

/* 面试评估卡片 */
.interview-result {
  text-align: center;
  width: 100%;
  padding: 12px 0;
}

.result-card {
  background: var(--chat-ai-bubble);
  border: 1px solid var(--chat-border);
  border-radius: 12px;
}

.result-content {
  text-align: left;
  padding: 8px;
  color: var(--text-color);
}

/* 滚动条 */
.chat-history::-webkit-scrollbar {
  width: 6px;
}

.chat-history::-webkit-scrollbar-track {
  background: transparent;
}

.chat-history::-webkit-scrollbar-thumb {
  background: var(--chat-border);
  border-radius: 3px;
}

@media (max-width: 768px) {
  .chat-container {
    min-height: 540px;
    border-radius: 0;
  }

  .chat-history {
    padding: 14px;
    gap: 12px;
  }

  .mode-cards {
    grid-template-columns: 1fr;
  }

  .message-item {
    max-width: 94%;
  }

  .chat-input {
    padding: 10px 12px;
  }
}
</style>
