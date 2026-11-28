<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import type { BookQuery } from '@/api/books'
import BookCard from '@/components/BookCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useBookStore } from '@/stores/book'
import type { Book, Paginated } from '@/types/models'

const bookStore = useBookStore()

/** 页面筛选状态（category 用 null 表示「全部分类」） */
const query = reactive({
  search: '',
  category: null as number | null,
  ordering: '-rating_count',
  page: 1,
  pageSize: 20,
})

const result = ref<Paginated<Book> | null>(null)
const loading = ref(false)

const categories = computed(() => bookStore.categories)
const hasFilter = computed(() => Boolean(query.search.trim() || query.category))

const orderingOptions = [
  { value: '-rating_count', label: '评分人数最多' },
  { value: '-avg_rating', label: '平均分最高' },
  { value: '-created_at', label: '最新入库' },
  { value: 'title', label: '书名 A-Z' },
]

/** 组装后端查询参数：空值不传，避免后端把空串当成搜索词 */
function buildParams(): BookQuery {
  const params: BookQuery = {
    page: query.page,
    page_size: query.pageSize,
    ordering: query.ordering,
  }
  const keyword = query.search.trim()
  if (keyword) params.search = keyword
  if (query.category) params.category = query.category
  return params
}

async function load(force = false): Promise<void> {
  loading.value = true
  try {
    result.value = await bookStore.fetchBooks(buildParams(), force)
  } catch {
    result.value = null
  } finally {
    loading.value = false
  }
}

function search(): void {
  query.page = 1
  void load(true)
}

function reset(): void {
  query.search = ''
  query.category = null
  query.ordering = '-rating_count'
  query.page = 1
  void load(true)
}

function onPageChange(page: number): void {
  query.page = page
  void load()
}

onMounted(() => {
  void bookStore.ensureCategories()
  void load()
})
</script>

<template>
  <section>
    <div class="filter surface">
      <div class="filter__row">
        <el-input
          v-model="query.search"
          class="filter__search"
          placeholder="搜索书名 / 作者 / 简介"
          clearable
          @keyup.enter="search"
          @clear="search"
        />
        <el-select v-model="query.category" class="filter__select" placeholder="全部分类" clearable>
          <el-option
            v-for="item in categories"
            :key="item.id"
            :label="`${item.name}（${item.book_count}）`"
            :value="item.id"
          />
        </el-select>
        <el-select v-model="query.ordering" class="filter__select">
          <el-option
            v-for="item in orderingOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-button type="primary" @click="search">搜索</el-button>
        <el-button v-if="hasFilter" text @click="reset">重置</el-button>
      </div>
    </div>

    <div class="list-meta">
      <span v-if="result" class="muted">
        共 {{ result.count }} 本 · 第 {{ result.page }} / {{ result.total_pages }} 页
      </span>
      <span v-else class="muted">加载中…</span>
    </div>

    <div v-loading="loading" class="list-area">
      <div v-if="result && result.results.length" class="book-grid">
        <BookCard v-for="book in result.results" :key="book.id" :book="book" />
      </div>
      <EmptyState
        v-else-if="!loading"
        title="没有找到符合条件的图书"
        description="换个关键词，或者把分类筛选去掉试试"
      >
        <el-button type="primary" plain @click="reset">重置筛选条件</el-button>
      </EmptyState>
    </div>

    <div v-if="result && result.total_pages > 1" class="pager">
      <el-pagination
        layout="prev, pager, next, jumper"
        :total="result.count"
        :page-size="result.page_size"
        :current-page="result.page"
        background
        @current-change="onPageChange"
      />
    </div>
  </section>
</template>

<style scoped>
.filter {
  padding: 14px 16px;
}

.filter__row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.filter__search {
  width: 280px;
  min-width: 200px;
  flex: 1;
}

.filter__select {
  width: 168px;
}

.list-meta {
  display: flex;
  justify-content: space-between;
  margin: 14px 2px 12px;
  font-size: 12px;
}

.list-area {
  min-height: 220px;
}

.pager {
  display: flex;
  justify-content: center;
  margin-top: 26px;
}

@media (max-width: 720px) {
  .filter__search,
  .filter__select {
    width: 100%;
  }
}
</style>
