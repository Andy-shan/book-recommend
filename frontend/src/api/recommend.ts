/** 推荐接口：GET /api/recommend/?limit=10 */

import { get } from '@/api/request'
import type { RecommendResponse } from '@/types/models'

/**
 * 获取个性化推荐。
 *
 * 后端逻辑：先查 Redis `rec:user:{id}`，未命中实时计算（ItemCF，冷启动回落热门榜）并回填。
 * 返回的 `cached` 表示本次是否命中缓存，`strategy` 表示 itemcf / hot。
 */
export function getRecommendations(limit = 10): Promise<RecommendResponse> {
  return get<RecommendResponse>('/recommend/', { limit })
}
