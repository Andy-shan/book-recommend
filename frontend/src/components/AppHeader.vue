<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'

import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()

const initial = computed(() => (userStore.displayName || '读').slice(0, 1))

function handleCommand(command: string): void {
  if (command === 'me') {
    router.push({ name: 'me' })
    return
  }
  if (command === 'logout') {
    void userStore.logout()
  }
}

onMounted(() => {
  if (userStore.isLoggedIn && !userStore.userInfo) {
    void userStore.loadMe()
  }
})
</script>

<template>
  <header class="app-header">
    <div class="app-header__inner">
      <router-link class="brand" :to="{ name: 'home' }">
        <span class="brand__mark">书</span>
        <span class="brand__name">书海</span>
      </router-link>

      <nav class="nav">
        <router-link class="nav__item" :to="{ name: 'home' }">热门</router-link>
        <router-link class="nav__item" :to="{ name: 'books' }">图书馆</router-link>
        <router-link class="nav__item" :to="{ name: 'recommend' }">为我推荐</router-link>
        <router-link class="nav__item" :to="{ name: 'analytics' }">数据洞察</router-link>
      </nav>

      <div class="actions">
        <template v-if="userStore.isLoggedIn">
          <el-dropdown trigger="click" @command="handleCommand">
            <span class="user-trigger">
              <el-avatar :size="26" :src="userStore.userInfo?.avatar || undefined">
                {{ initial }}
              </el-avatar>
              <span class="user-trigger__name">{{ userStore.displayName }}</span>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="me">个人中心</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
        <template v-else>
          <router-link :to="{ name: 'login' }">
            <el-button text>登录</el-button>
          </router-link>
          <router-link :to="{ name: 'register' }">
            <el-button type="primary" plain>注册</el-button>
          </router-link>
        </template>
      </div>
    </div>
  </header>
</template>
