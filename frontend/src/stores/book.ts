import { ref } from 'vue'
import { defineStore } from 'pinia'

import * as booksApi from '@/api/books'
import type { BookQuery } from '@/api/books'
import type { Book, Category, HotBook, Paginated, Tag } from '@/types/models'

/**
 * 图书状态：分类/标签字典、热门榜、列表结果缓存。
 *
 * 列表缓存以查询参数序列化为 key，翻页/筛选来回切换时避免重复请求；
 * 用户修改数据后调用 `clearListCache()` 即可失效。
 */
export const useBookStore = defineStore('book', () => {
  const categories = ref<Category[]>([])
  const tags = ref<Tag[]>([])
  const hotBooks = ref<HotBook[]>([])
  const hotLoaded = ref(false)

  /** 列表缓存：key = JSON(查询参数) */
  const listCache = ref<Record<string, Paginated<Book>>>({})

  function cacheKey(params: BookQuery): string {
    const normalized = Object.entries(params)
      .filter(([, value]) => value !== undefined && value !== null && value !== '')
      .sort(([a], [b]) => a.localeCompare(b))
    return JSON.stringify(Object.fromEntries(normalized))
  }

  /** 分类字典（只请求一次） */
  async function ensureCategories(force = false): Promise<Category[]> {
    if (!force && categories.value.length) return categories.value
    categories.value = await booksApi.listCategories()
    return categories.value
  }

  /** 标签字典（只请求一次） */
  async function ensureTags(force = false): Promise<Tag[]> {
    if (!force && tags.value.length) return tags.value
    tags.value = await booksApi.listTags()
    return tags.value
  }

  /** 热门榜（首页/详情页侧栏共用） */
  async function fetchHotBooks(limit = 10, force = false): Promise<HotBook[]> {
    if (!force && hotLoaded.value) return hotBooks.value
    const data = await booksApi.listHotBooks(limit)
    hotBooks.value = data.results
    hotLoaded.value = true
    return hotBooks.value
  }

  /** 图书列表（带缓存） */
  async function fetchBooks(params: BookQuery = {}, force = false): Promise<Paginated<Book>> {
    const key = cacheKey(params)
    if (!force && listCache.value[key]) return listCache.value[key]
    const data = await booksApi.listBooks(params)
    listCache.value[key] = data
    return data
  }

  function clearListCache(): void {
    listCache.value = {}
  }

  function clearHotCache(): void {
    hotBooks.value = []
    hotLoaded.value = false
  }

  return {
    categories,
    tags,
    hotBooks,
    hotLoaded,
    listCache,
    ensureCategories,
    ensureTags,
    fetchHotBooks,
    fetchBooks,
    clearListCache,
    clearHotCache,
  }
})
