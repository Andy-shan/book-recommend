/** 与后端 serializer 一一对应的 TypeScript 类型定义 */

/** 统一分页结构（后端 StandardPagination） */
export interface Paginated<T> {
  count: number
  results: T[]
  page: number
  page_size: number
  total_pages: number
}

/** 统一错误体 */
export interface ApiError {
  code: string
  message: string
  detail: unknown
}

export interface Category {
  id: number
  name: string
  slug: string
  description: string
  book_count: number
}

export interface Tag {
  id: number
  name: string
}

/** 图书卡片（列表/嵌套展示） */
export interface Book {
  id: number
  title: string
  author: string
  cover_url: string
  avg_rating: number
  category: string | null
  rating_count: number
  tags: string[]
  created_at: string
}

export interface BookComment {
  id: number
  content: string
  created_at: string
  user: {
    id: number
    username: string
    display_name: string
  }
}

/** 图书详情 */
export interface BookDetail extends Book {
  isbn: string | null
  description: string
  comments: BookComment[]
  my_rating: number | null
  is_favorite: boolean
  updated_at: string
}

/** 热门榜条目（在图书卡片上追加榜单信息） */
export interface HotBook extends Book {
  hot_score: number
  reason: string
}

export interface User {
  id: number
  username: string
  nickname: string
  display_name: string
  avatar: string
  bio: string
  email: string
  is_staff: boolean
  date_joined: string
}

export interface TokenPair {
  access: string
  refresh: string
  user: User
}

export interface Rating {
  id: number
  book: Book
  score: number
  created_at: string
  updated_at: string
}

export interface Favorite {
  id: number
  book: Book
  created_at: string
}

export interface Comment {
  id: number
  book: Book
  user: {
    id: number
    username: string
    display_name: string
  }
  content: string
  created_at: string
}

/** 推荐条目：reason 是"为什么推荐" */
export interface RecommendItem {
  book: Book
  score: number
  reason: string
  source: 'itemcf' | 'hot'
}

export interface RecommendResponse {
  count: number
  results: RecommendItem[]
  strategy: 'itemcf' | 'hot'
  cached: boolean
}

export interface MeSummary {
  rating_count: number
  favorite_count: number
  comment_count: number
  avg_score: number
}
