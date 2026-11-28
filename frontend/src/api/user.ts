/** 个人域接口：资料统计 / 评分 / 评论 / 收藏 */

import { del, get, patch, post } from '@/api/request'
import type {
  Comment,
  Favorite,
  MeSummary,
  Paginated,
  Rating,
} from '@/types/models'

// ------------------------------------------------------------------ 统计
export function fetchMeSummary(): Promise<MeSummary> {
  return get<MeSummary>('/me/summary/')
}

// ------------------------------------------------------------------ 评分
/** 新建或改分（upsert）：同一本书再次提交会覆盖原分数 */
export function upsertRating(bookId: number, score: number): Promise<Rating> {
  return post<Rating>('/ratings/', { book_id: bookId, score })
}

export function updateRating(ratingId: number, score: number): Promise<Rating> {
  return patch<Rating>(`/ratings/${ratingId}/`, { score })
}

export function deleteRating(ratingId: number): Promise<void> {
  return del(`/ratings/${ratingId}/`)
}

export function listMyRatings(params: { page?: number; page_size?: number } = {}): Promise<Paginated<Rating>> {
  return get<Paginated<Rating>>('/ratings/', params)
}

// ------------------------------------------------------------------ 评论
export function listComments(
  params: { book?: number; mine?: number; page?: number; page_size?: number } = {},
): Promise<Paginated<Comment>> {
  return get<Paginated<Comment>>('/comments/', params as Record<string, unknown>)
}

export function createComment(bookId: number, content: string): Promise<Comment> {
  return post<Comment>('/comments/', { book_id: bookId, content })
}

export function deleteComment(commentId: number): Promise<void> {
  return del(`/comments/${commentId}/`)
}

// ------------------------------------------------------------------ 收藏
export function listFavorites(params: { page?: number; page_size?: number } = {}): Promise<Paginated<Favorite>> {
  return get<Paginated<Favorite>>('/favorites/', params)
}

export function addFavorite(bookId: number): Promise<Favorite> {
  return post<Favorite>('/favorites/', { book_id: bookId })
}

/** 取消收藏（幂等，未收藏也返回 204） */
export function removeFavorite(bookId: number): Promise<void> {
  return del(`/favorites/${bookId}/`)
}
