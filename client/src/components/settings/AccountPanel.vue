<template>
  <section class="setting-section">
    <div class="section-head">
      <div class="section-title">
        <user-outlined class="section-icon" />
        <span>当前账号</span>
      </div>
      <a-tag v-if="session" :color="session.role === 'admin' ? 'gold' : 'blue'" class="role-tag">
        {{ session.role === 'admin' ? '运营者' : '普通用户' }}
      </a-tag>
    </div>

    <div v-if="session" class="account-card">
      <div class="account-meta">
        <div class="avatar-circle">{{ session.username.slice(0, 1).toUpperCase() }}</div>
        <div class="account-text">
          <div class="account-name">{{ session.username }}</div>
          <div class="account-sub">
            {{ session.email || '已登录 · 简历档案支持云端同步' }}
          </div>
        </div>
      </div>
      <div class="account-actions">
        <a-button size="small" @click="openPasswordModal">
          <template #icon><key-outlined /></template>
          修改密码
        </a-button>
        <a-popconfirm
          title="确定退出当前账号吗？本机未上传的草稿仍会保留。"
          ok-text="退出登录"
          cancel-text="取消"
          @confirm="handleLogout"
        >
          <a-button danger ghost size="small" :loading="loggingOut">
            <template #icon><logout-outlined /></template>
            退出
          </a-button>
        </a-popconfirm>
      </div>
    </div>

    <div v-else class="account-card is-guest">
      <div class="account-meta">
        <div class="avatar-circle guest">?</div>
        <div class="account-text">
          <div class="account-name">未登录（匿名浏览）</div>
          <div class="account-sub">登录后可多设备同步简历档案，并使用服务器统一配置的 AI 服务</div>
        </div>
      </div>
      <div class="account-actions">
        <a-button type="primary" size="small" @click="goAuth">注册 / 登录</a-button>
      </div>
    </div>

    <!-- 自助修改密码弹窗 -->
    <a-modal
      v-model:open="pwdModalOpen"
      title="修改登录密码"
      ok-text="确认修改"
      cancel-text="取消"
      :confirm-loading="savingPwd"
      @ok="submitPassword"
    >
      <a-form layout="vertical" class="pwd-form">
        <a-form-item label="原密码" required>
          <a-input-password v-model:value="pwdForm.oldPassword" placeholder="请输入当前密码" />
        </a-form-item>
        <a-form-item label="新密码" required extra="至少 8 位，需同时包含字母与数字">
          <a-input-password v-model:value="pwdForm.newPassword" placeholder="请输入新密码" />
        </a-form-item>
        <a-form-item label="确认新密码" required>
          <a-input-password
            v-model:value="pwdForm.confirmPassword"
            placeholder="请再次输入新密码"
            @press-enter="submitPassword"
          />
        </a-form-item>
      </a-form>
    </a-modal>
  </section>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { message } from 'ant-design-vue';
import { UserOutlined, KeyOutlined, LogoutOutlined } from '@ant-design/icons-vue';
import { changeMyPassword, logoutAccount, type ApiError } from '../../api/agentAPI';
import { clearSession } from '../../utils/auth';
import { useSessionUser } from '../../composables/useSessionUser';

const emit = defineEmits<{ (e: 'session-change'): void }>();
const router = useRouter();
const { user: session } = useSessionUser();

const loggingOut = ref(false);
const pwdModalOpen = ref(false);
const savingPwd = ref(false);
const pwdForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
});

const handleLogout = async () => {
  loggingOut.value = true;
  try {
    await logoutAccount();
    emit('session-change');
    message.success('已退出登录');
    router.push({ name: 'auth' });
  } finally {
    loggingOut.value = false;
  }
};

const goAuth = () => {
  clearSession();
  router.push({ name: 'auth' });
};

const openPasswordModal = () => {
  pwdForm.oldPassword = '';
  pwdForm.newPassword = '';
  pwdForm.confirmPassword = '';
  pwdModalOpen.value = true;
};

const submitPassword = async () => {
  if (!pwdForm.oldPassword) {
    message.warning('请输入原密码');
    return;
  }
  if (pwdForm.newPassword.length < 8 || !/[a-zA-Z]/.test(pwdForm.newPassword) || !/\d/.test(pwdForm.newPassword)) {
    message.warning('新密码至少 8 位，且需同时包含字母和数字');
    return;
  }
  if (pwdForm.newPassword !== pwdForm.confirmPassword) {
    message.warning('两次输入的新密码不一致');
    return;
  }
  if (pwdForm.newPassword === pwdForm.oldPassword) {
    message.warning('新密码不能与原密码相同');
    return;
  }

  savingPwd.value = true;
  try {
    await changeMyPassword(pwdForm.oldPassword, pwdForm.newPassword);
    pwdModalOpen.value = false;
    message.success('密码修改成功');
  } catch (err) {
    const apiErr = err as ApiError;
    message.error(apiErr?.message || '密码修改失败，请检查原密码是否正确');
  } finally {
    savingPwd.value = false;
  }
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

.role-tag {
  margin: 0;
}

.account-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.account-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  flex: 1;
}

.avatar-circle {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--primary-color);
  color: #ffffff;
  font-size: 16px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.avatar-circle.guest {
  background: var(--bg-elevated);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

.account-text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.account-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-sub {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.45;
}

.account-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.pwd-form {
  margin-top: 12px;
}
</style>
