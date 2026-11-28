/** 数据洞察：与后端 apps.analytics 的聚合结构一一对应 */

import { get } from '@/api/request'

export interface AnalyticsOverview {
  books: number
  users: number
  rated_users: number
  ratings: number
  comments: number
  favorites: number
  avg_score: number
  /** 评分矩阵稀疏度（已评分格子 / 全部格子，百分比） */
  density_percent: number
  top_category: string
}

export interface RatingBucket {
  score: number
  count: number
  ratio: number
}

export interface RatingDistribution {
  total: number
  buckets: RatingBucket[]
}

export interface CategoryStat {
  name: string
  book_count: number
  rating_count: number
  avg_rating: number
}

export interface CategoryDistribution {
  total: number
  items: CategoryStat[]
}

export interface TagPair {
  a: string
  b: string
  count: number
}

export interface TagCooccurrence {
  labels: string[]
  matrix: number[][]
  top_pairs: TagPair[]
}

export interface UserSegment {
  name: string
  count: number
  ratio: number
}

export interface UserSegments {
  total: number
  segments: UserSegment[]
}

export interface SimilarPair {
  a_id: number
  b_id: number
  a_title: string
  b_title: string
  similarity: number
  common_users: number
}

export interface SimilarPairs {
  total: number
  items: SimilarPair[]
}

export interface TopBook {
  id: number
  title: string
  author: string
  category: string
  avg_rating: number
  rating_count: number
}

export interface TopBooks {
  total: number
  items: TopBook[]
}

export interface AnalyticsDashboard {
  generated_at: string
  overview: AnalyticsOverview
  rating_distribution: RatingDistribution
  category_distribution: CategoryDistribution
  tag_cooccurrence: TagCooccurrence
  user_segments: UserSegments
  similar_pairs: SimilarPairs
  top_books: TopBooks
}

/** 一次拿全部面板数据（后端整份聚合结果有 10 分钟缓存） */
export function fetchDashboard(): Promise<AnalyticsDashboard> {
  return get<AnalyticsDashboard>('/analytics/dashboard/')
}
