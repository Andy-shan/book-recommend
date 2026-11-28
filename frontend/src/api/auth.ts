/** 认证相关接口：注册 / 登录 / 刷新 / 登出 / 当前用户资料 */

import { get, patch, post } from '@/api/request'
import type { TokenPair, User } from '@/types/models'

export interface LoginPayload {
  username: string
  password: string
}

export interface RegisterPayload {
  username: string
  password: string
  nickname?: string
  email?: string
}

export type ProfilePayload = Partial<Pick<User, 'nickname' | 'avatar' | 'bio' | 'email'>>

export function login(payload: LoginPayload): Promise<TokenPair> {
  return post<TokenPair>('/auth/login/', payload)
}

export function register(payload: RegisterPayload): Promise<TokenPair> {
  return post<TokenPair>('/auth/register/', payload)
}

export function refreshAccessToken(refresh: string): Promise<{ access: string }> {
  return post<{ access: string }>('/auth/refresh/', { refresh })
}

export function logout(): Promise<void> {
  return post<void>('/auth/logout/')
}

export function fetchMe(): Promise<User> {
  return get<User>('/me/')
}

export function updateMe(payload: ProfilePayload): Promise<User> {
  return patch<User>('/me/', payload)
}
