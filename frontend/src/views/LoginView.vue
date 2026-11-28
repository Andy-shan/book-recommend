<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { FormInstance, FormRules } from 'element-plus'

import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()
const route = useRoute()

const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive({
  username: '',
  password: '',
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
}

/** 一键填入演示账号，方便本地验收 */
function fillDemoAccount(): void {
  form.username = 'user048'
  form.password = 'pass123456'
}

async function onSubmit(): Promise<void> {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await userStore.login(form.username.trim(), form.password)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    await router.replace(redirect || '/')
  } catch {
    // 错误提示已由 axios 拦截器统一弹出
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="auth">
    <div class="auth__intro">
      <h1 class="page-title">登录书海</h1>
      <p class="page-subtitle">
        登录后即可评分、收藏、评论，并获得基于你阅读口味的个性化推荐。
      </p>
      <ul class="auth__points">
        <li>ItemCF 协同过滤，按相似图书推荐</li>
        <li>没有评分记录时自动走热门榜</li>
        <li>每条推荐都附带「为什么推荐」</li>
      </ul>
    </div>

    <el-card class="auth__card" shadow="never">
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        @submit.prevent="onSubmit"
      >
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="请输入用户名" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="请输入密码"
            autocomplete="current-password"
            @keyup.enter="onSubmit"
          />
        </el-form-item>

        <el-button type="primary" class="auth__submit" :loading="submitting" @click="onSubmit">
          登录
        </el-button>
        <div class="auth__footer">
          <span class="muted">还没有账号？</span>
          <router-link :to="{ name: 'register' }">去注册</router-link>
          <el-button text type="primary" @click="fillDemoAccount">填入演示账号</el-button>
        </div>
      </el-form>
    </el-card>
  </section>
</template>

<style scoped>
.auth {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 40px;
  align-items: center;
  padding: 32px 0;
}

.auth__points {
  margin: 16px 0 0;
  padding-left: 18px;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 2;
}

.auth__card {
  border-radius: var(--radius);
}

.auth__submit {
width: 100%;
}

.auth__footer {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  font-size: 13px;
}

@media (max-width: 720px) {
  .auth {
    grid-template-columns: 1fr;
    gap: 18px;
  }
}
</style>
