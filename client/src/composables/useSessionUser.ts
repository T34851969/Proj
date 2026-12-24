import { computed, onScopeDispose, ref } from 'vue';
import { getSessionUser, SESSION_CHANGED_EVENT, type SessionUser } from '../utils/auth';

/**
 * 响应式当前登录用户:同窗口登录/退出/令牌失效(SESSION_CHANGED_EVENT)
 * 与其他窗口改动 localStorage(storage 事件)都会即时刷新,
 * 避免"切账号后仍按旧角色渲染管理入口"。
 */
export function useSessionUser() {
  const user = ref<SessionUser | null>(getSessionUser());
  const refresh = () => {
    user.value = getSessionUser();
  };

  if (typeof window !== 'undefined') {
    window.addEventListener(SESSION_CHANGED_EVENT, refresh);
    window.addEventListener('storage', refresh);
    onScopeDispose(() => {
      window.removeEventListener(SESSION_CHANGED_EVENT, refresh);
      window.removeEventListener('storage', refresh);
    });
  }

  const isAdmin = computed(() => user.value?.role === 'admin');
  return { user, isAdmin, refresh };
}
