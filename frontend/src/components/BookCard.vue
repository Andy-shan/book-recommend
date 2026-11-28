<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import BookCover from '@/components/BookCover.vue'
import type { Book } from '@/types/models'

/**
 * 图书卡片：封面 + 书名 + 评分 + 标签（可选附加角标/推荐理由）。
 *
 * 首页热门榜、列表页、推荐页共用同一个组件，靠 `badge` / `reason` 两个可选属性表达差异。
 */
const props = withDefaults(
  defineProps<{
    book: Book
    /** 左上角角标，如「#1」「预测 4.2 分」 */
    badge?: string
    /** 推荐理由（推荐页使用） */
    reason?: string
    /** 是否展示标签行 */
    showTags?: boolean
  }>(),
  { badge: '', reason: '', showTags: true },
)

const router = useRouter()

const visibleTags = computed(() => props.book.tags.slice(0, 3))

function openDetail(): void {
  void router.push({ name: 'book-detail', params: { id: String(props.book.id) } })
}
</script>

<template>
  <article class="book-card" @click="openDetail">
    <div class="book-card__cover">
      <BookCover
        :title="book.title"
        :author="book.author"
        :category="book.category"
        :cover-url="book.cover_url"
      />
      <span v-if="badge" class="book-card__badge">{{ badge }}</span>
    </div>

    <div class="book-card__body">
      <h3 class="book-card__title" :title="book.title">{{ book.title }}</h3>
      <p class="book-card__author">{{ book.author || '佚名' }}</p>

      <div class="book-card__score">
        <el-rate :model-value="book.avg_rating" disabled allow-half size="small" />
        <span class="book-card__avg">{{ book.rating_count ? book.avg_rating.toFixed(1) : '暂无' }}</span>
        <span class="book-card__count">({{ book.rating_count }})</span>
      </div>

      <div v-if="showTags && visibleTags.length" class="book-card__tags">
        <el-tag v-for="tag in visibleTags" :key="tag" size="small" type="info" effect="plain">
          {{ tag }}
        </el-tag>
      </div>

      <p v-if="reason" class="book-card__reason">{{ reason }}</p>
    </div>
  </article>
</template>

<style scoped>
.book-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--card-bg);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.book-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}

.book-card__cover {
  position: relative;
  aspect-ratio: 3 / 4;
  background: linear-gradient(135deg, #eef1f4, #e2e7ea);
}

.book-card__badge {
  position: absolute;
  top: 8px;
  right: 8px;
  padding: 1px 8px;
  border-radius: 999px;
  background: rgba(47, 111, 79, 0.92);
  color: #fff;
  font-size: 11px;
  line-height: 18px;
}

.book-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px 12px;
}

.book-card__title {
  display: -webkit-box;
  margin: 0;
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.book-card__author {
  margin: 0;
  overflow: hidden;
  color: var(--text-muted);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.book-card__score {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.book-card__avg {
  color: #d98c00;
  font-weight: 600;
}

.book-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}

.book-card__reason {
  margin: 4px 0 0;
  color: var(--brand);
  font-size: 12px;
  line-height: 1.5;
}
</style>
