/** 图书相关接口：列表 / 详情 / 热门榜 / 分类 / 标签 */

import { get } from '@/api/request'
import type { Book, BookDetail, Category, HotBook, Paginated, Tag } from '@/types/models'

export interface BookQuery {
  page?: number
  page_size?: number
  /** 匹配书名、作者、简介 */
  search?: string
  /** 分类 ID */
  category?: number
  /** 标签 ID */
  tag?: number
  /** 平均分下限 */
  min_rating?: number
  /** 排序：-avg_rating / -rating_count / -created_at / title */
  ordering?: string
}

export function listBooks(params: BookQuery = {}): Promise<Paginated<Book>> {
  return get<Paginated<Book>>('/books/', params as Record<string, unknown>)
}

export function getBook(id: number): Promise<BookDetail> {
  return get<BookDetail>(`/books/${id}/`)
}

/** 热门榜（首页用），返回带 hot_score 与 reason 的条目 */
export function listHotBooks(limit = 10): Promise<{ count: number; results: HotBook[] }> {
  return get<{ count: number; results: HotBook[] }>('/books/hot/', { limit })
}

export function listCategories(): Promise<Category[]> {
  return get<Category[]>('/categories/')
}

export function listTags(): Promise<Tag[]> {
  return get<Tag[]>('/tags/')
}
