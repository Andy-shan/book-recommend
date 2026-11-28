<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import BookCard from '@/components/BookCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useBookStore } from '@/stores/book'
import { useUserStore } from '@/stores/user'

const bookStore = useBookStore()
const userStore = useUserStore()
const router = useRouter()

const loading = ref(false)
const failed = ref(false)

const books = computed(() => bookStore.hotBooks)

async function load(force = false): Promise<void> {
  loading.value = true
  failed.value = false
  try {
    await bookStore.fetchHotBooks(12, force)
  } catch {
    // 具体错误提示由 axios 拦截器统一弹出，这里只标记页面状态
    failed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section>
    <div class="hero">
      <div class="hero__text">
        <p class="hero__eyebrow">全站评分加权榜</p>
        <h1 class="page-title">本周热门图书</h1>
        <p class="page-subtitle">
          热门分（hot_score）由贝叶斯平均计算：评分人数越多、平均分越高越靠前，
          避免「只有 1 个 5 星」的新书压过口碑榜。
        </p>
      </div>
      <div class="hero__actions">
        <el-button :loading="loading" @click="load(true)">刷新榜单</el-button>
        <el-button
          type="primary"
          @click="router.push({ name: userStore.isLoggedIn ? 'recommend' : 'login' })"
        >
          {{ userStore.isLoggedIn ? '看我的推荐' : '登录后看个性化推荐' }}
        </el-button>
      </div>
    </div>

    <div v-loading="loading" class="hot-area">
      <div v-if="books.length" class="book-grid">
        <BookCard
          v-for="(book, index) in books"
          :key="book.id"
          :book="book"
          :badge="`#${index + 1}`"
          :reason="book.reason"
        />
      </div>
      <EmptyState
        v-else-if="!loading"
        :title="failed ? '榜单加载失败' : '榜单还是空的'"
        :description="failed ? '请确认后端服务已启动，然后点下方按钮重试' : '先往数据库里灌一些图书与评分数据'"
      >
        <el-button type="primary" plain @click="load(true)">重新加载</el-button>
      </EmptyState>
    </div>

    <el-alert
      class="hero-note"
      type="info"
      :closable="false"
      show-icon
      title="想看得更准？给 3-5 本书打星后，「为我推荐」会切换到 ItemCF 协同过滤，按相似图书口味推荐。"
    />
  </section>
</template>

<style scoped>
.hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 22px 24px;
  margin-bottom: 20px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: linear-gradient(120deg, #ffffff 0%, #f2f8f4 100%);
  box-shadow: var(--shadow-sm);
}

.hero__eyebrow {
  margin: 0 0 6px;
  color: var(--brand);
  font-size: 12px;
  letter-spacing: 1px;
}

.hero__text .page-subtitle {
  max-width: 560px;
  margin-bottom: 0;
}

.hero__actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
}

.hot-area {
  min-height: 240px;
}

.hero-note {
  margin-top: 20px;
}

@media (max-width: 720px) {
  .hero {
    flex-direction: column;
    padding: 18px;
  }

  .hero__actions {
    width: 100%;
  }

  .hero__actions :deep(.el-button) {
    flex: 1;
  }
}
</style>
