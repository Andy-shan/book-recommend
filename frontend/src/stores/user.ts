import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'

import * as authApi from '@/api/auth'
import { tokenStorage } from '@/api/request'
import type { RegisterPayload } from '@/api/auth'
import type { User } from '@/types/models'

/**
 * 用户状态：token、当前用户信息、登录/注册/登出。
 *
 * token 同时写入 localStorage（刷新页面保持登录态），并保存在 ref 里驱动 UI。
 */
export const useUserStore = defineStore('user', () => {
  const accessToken = ref<string>(tokenStorage.getAccess())
  const userInfo = ref<User | null>(null)
  const loading = ref(false)

  const isLoggedIn = computed(() => Boolean(accessToken.value))
  const displayName = computed(() => userInfo.value?.display_name || userInfo.value?.username || '读者')

  /** 登录并写入 token */
  async function login(username: string, password: string): Promise<void> {
    loading.value = true
    try {
      const pair = await authApi.login({ username, password })
      tokenStorage.set(pair.access, pair.refresh)
      accessToken.value = pair.access
      userInfo.value = pair.user
      ElMessage.success(`欢迎回来，${pair.user.display_name || pair.user.username}`)
    } finally {
      loading.value = false
    }
  }

  /** 注册（后端注册成功即签发 token，所以直接进入已登录态） */
  async function register(payload: RegisterPayload): Promise<void> {
    loading.value = true
    try {
      const pair = await authApi.register(payload)
      tokenStorage.set(pair.access, pair.refresh)
      accessToken.value = pair.access
      userInfo.value = pair.user
      ElMessage.success('注册成功，已自动登录')
    } finally {
      loading.value = false
    }
  }

  /** 拉取当前用户信息（已登录时才发请求） */
  async function loadMe(): Promise<void> {
    if (!accessToken.value) {
      userInfo.value = null
      return
    }
    try {
      userInfo.value = await authApi.fetchMe()
    } catch {
      // 401 由响应拦截器统一处理（清 token + 跳登录），这里只吞掉异常
      userInfo.value = null
    }
  }

  /** 更新个人资料 */
  async function updateProfile(payload: authApi.ProfilePayload): Promise<void> {
    userInfo.value = await authApi.updateMe(payload)
    ElMessage.success('资料已更新')
  }

  /** 退出登录：先通知后端（失败也无所谓），再清本地状态 */
  async function logout(): Promise<void> {
    try {
      await authApi.logout()
    } catch {
      // 无状态 JWT，后端不可达也允许本地登出
    }
    tokenStorage.clear()
    accessToken.value = ''
    userInfo.value = null
    ElMessage.success('已退出登录')
  }

  return {
    accessToken,
    userInfo,
    loading,
    isLoggedIn,
    displayName,
    login,
    register,
    loadMe,
    updateProfile,
    logout,
  }
})
