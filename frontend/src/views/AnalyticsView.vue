<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { ChartOption } from '@/types/echarts'
import { ElMessage } from 'element-plus'

import { fetchDashboard } from '@/api/analytics'
import type { AnalyticsDashboard } from '@/api/analytics'
import EChart from '@/components/EChart.vue'
import EmptyState from '@/components/EmptyState.vue'

const BRAND = '#2f6f4f'
const PALETTE = ['#2f6f4f', '#4c8c6b', '#78a892', '#a8c6b4', '#d98c00', '#e2ab5f', '#6b7480', '#9aa3ad']

const data = ref<AnalyticsDashboard | null>(null)
const loading = ref(false)
const failed = ref(false)

async function load(force = false): Promise<void> {
  loading.value = true
  failed.value = false
  try {
    data.value = await fetchDashboard()
    if (force) {
      // 后端整份面板有 10 分钟缓存，这里只是给用户一个「确实重新拉了」的反馈
      ElMessage.success('已重新拉取')
    }
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}

const statCards = computed(() => {
  const o = data.value?.overview
  if (!o) return []
  return [
    { label: '图书总数', value: o.books.toLocaleString(), hint: `最大分类：${o.top_category}` },
    { label: '注册用户', value: o.users.toLocaleString(), hint: `其中 ${o.rated_users} 人打过分` },
    { label: '评分条数', value: o.ratings.toLocaleString(), hint: '用于协同过滤的样本量' },
    { label: '平均评分', value: o.avg_score.toFixed(2), hint: '全部评分算术平均' },
    { label: '矩阵稀疏度', value: `${o.density_percent}%`, hint: '已评分格子 / 用户×图书' },
    { label: '评论 / 收藏', value: `${o.comments} / ${o.favorites}`, hint: '非评分类互动' },
  ]
})

const ratingOption = computed<ChartOption>(() => {
  const buckets = data.value?.rating_distribution.buckets ?? []
  return {
    color: [BRAND],
    tooltip: { trigger: 'axis' },
    grid: { left: 44, right: 20, top: 28, bottom: 30 },
    xAxis: { type: 'category', data: buckets.map((bucket) => `${bucket.score} 星`) },
    yAxis: { type: 'value', name: '条数', splitLine: { lineStyle: { color: '#eef1f4' } } },
    series: [
      {
        type: 'bar',
        barWidth: 30,
        data: buckets.map((bucket) => bucket.count),
        itemStyle: { borderRadius: [6, 6, 0, 0], color: BRAND },
        label: { show: true, position: 'top', formatter: '{c}' },
      },
    ],
  }
})

const categoryPieOption = computed<ChartOption>(() => {
  const items = data.value?.category_distribution.items ?? []
  return {
    color: PALETTE,
    tooltip: { trigger: 'item', formatter: '{b}：{c} 本（{d}%）' },
    legend: { bottom: 0, type: 'scroll', itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11 } },
    series: [
      {
        type: 'pie',
        radius: ['40%', '64%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#fff', borderWidth: 1, borderRadius: 6 },
        label: { formatter: '{b}\n{d}%', fontSize: 11 },
        data: items.map((item) => ({ name: item.name, value: item.book_count })),
      },
    ],
  }
})

const categoryAvgOption = computed<ChartOption>(() => {
  const items = [...(data.value?.category_distribution.items ?? [])].sort((a, b) => b.avg_rating - a.avg_rating)
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 76, right: 46, top: 16, bottom: 24 },
    xAxis: { type: 'value', max: 5, name: '均分', nameTextStyle: { fontSize: 11 } },
    yAxis: { type: 'category', inverse: true, data: items.map((item) => item.name), axisLabel: { fontSize: 11 } },
    series: [
      {
        type: 'bar',
        barWidth: 14,
        data: items.map((item) => item.avg_rating),
        itemStyle: { borderRadius: [0, 6, 6, 0], color: '#4c8c6b' },
        label: { show: true, position: 'right', formatter: '{c}', fontSize: 11 },
      },
    ],
  }
})

const tagHeatmapOption = computed<ChartOption>(() => {
  const tagData = data.value?.tag_cooccurrence
  if (!tagData) return {}
  const max = Math.max(1, ...tagData.matrix.flat())
  const cells: [number, number, number][] = []
  tagData.matrix.forEach((row, rowIndex) => {
    row.forEach((value, columnIndex) => {
      cells.push([columnIndex, rowIndex, value])
    })
  })
  return {
    tooltip: { position: 'top' },
    grid: { left: 76, right: 24, top: 20, bottom: 96 },
    xAxis: { type: 'category', data: tagData.labels, axisLabel: { rotate: 36, interval: 0, fontSize: 11 } },
    yAxis: { type: 'category', data: tagData.labels, axisLabel: { fontSize: 11 } },
    visualMap: {
      min: 0,
      max,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 6,
      inRange: { color: ['#f4f9f6', '#a8c6b4', BRAND] },
      textStyle: { fontSize: 11 },
    },
    series: [
      {
        type: 'heatmap',
        data: cells,
        label: { show: true, fontSize: 10 },
        emphasis: { itemStyle: { shadowBlur: 6, shadowColor: 'rgba(0,0,0,0.25)' } },
      },
    ],
  }
})

const segmentOption = computed<ChartOption>(() => {
  const segments = data.value?.user_segments.segments ?? []
  return {
    color: ['#c9d3cd', '#a8c6b4', '#4c8c6b', BRAND],
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人（{d}%）' },
    legend: { bottom: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11 } },
    series: [
      {
        type: 'pie',
        radius: ['46%', '68%'],
        center: ['50%', '44%'],
        itemStyle: { borderColor: '#fff', borderWidth: 1, borderRadius: 6 },
        label: { formatter: '{d}%', fontSize: 11 },
        data: segments.map((segment) => ({ name: segment.name, value: segment.count })),
      },
    ],
  }
})

const hotTagPairs = computed(() => data.value?.tag_cooccurrence.top_pairs ?? [])
const pairs = computed(() => data.value?.similar_pairs.items ?? [])
const topBooks = computed(() => data.value?.top_books.items ?? [])

onMounted(() => {
  void load()
})
</script>

<template>
  <section>
    <div class="head">
      <div>
        <h1 class="page-title">数据洞察</h1>
        <p class="page-subtitle">
          从 {{ data?.overview.books ?? 0 }} 本图书、{{ data?.overview.ratings ?? 0 }} 条评分里挖出的分布与结构。
          <span v-if="data" class="muted">（生成于 {{ data.generated_at }}，缓存 10 分钟）</span>
        </p>
      </div>
      <el-button :loading="loading" @click="load(true)">重新拉取</el-button>
    </div>

    <div v-if="statCards.length" class="stats">
      <div v-for="card in statCards" :key="card.label" class="stats__item surface">
        <span class="stats__value">{{ card.value }}</span>
        <span class="stats__label">{{ card.label }}</span>
        <span class="stats__hint">{{ card.hint }}</span>
      </div>
    </div>

    <div v-loading="loading" class="charts">
      <template v-if="data">
        <div class="card surface">
          <h2 class="card__title">评分分布</h2>
          <p class="card__desc">1-5 星各多少条。分布越集中在 4-5 星，说明样本偏「好评」，ItemCF 的相似度也更容易拉开差距。</p>
          <EChart :option="ratingOption" height="300px" />
        </div>

        <div class="card surface">
          <h2 class="card__title">用户分层</h2>
          <p class="card__desc">按评分条数分层：0 条走热门榜冷启动，1-5 条为轻度，6-20 条为活跃，20 条以上为重度。</p>
          <EChart :option="segmentOption" height="300px" />
        </div>

        <div class="card surface">
          <h2 class="card__title">分类图书占比</h2>
          <p class="card__desc">采集入库后各分类的实际分布（含「未分类」，用于发现关键词映射的盲区）。</p>
          <EChart :option="categoryPieOption" height="320px" />
        </div>

        <div class="card surface">
          <h2 class="card__title">各分类平均评分</h2>
          <p class="card__desc">按评分条数加权：分类均分 = Σ图书评分总分 / Σ图书评分人数，样本少的分类波动更大。</p>
          <EChart :option="categoryAvgOption" height="320px" />
        </div>

        <div class="card card--wide surface">
          <h2 class="card__title">标签共现热力图</h2>
          <p class="card__desc">格子数字 = 同时带有这两个标签的图书数，对角线是该标签的图书总数。共现高的一对标签，可作为「组合推荐」的候选维度。</p>
          <EChart :option="tagHeatmapOption" height="440px" />
          <div v-if="hotTagPairs.length" class="pairs-inline">
            <span class="muted">共现最多：</span>
            <span v-for="pair in hotTagPairs.slice(0, 6)" :key="`${pair.a}-${pair.b}`" class="tag-pill">
              {{ pair.a }} × {{ pair.b }} · {{ pair.count }} 本
            </span>
          </div>
        </div>

        <div class="card card--wide surface">
          <h2 class="card__title">ItemCF 高相似书对</h2>
          <p class="card__desc">余弦相似度 ≥ 0 且至少 3 个共同评分用户（只被 1 人评过的书对相似度恒为 1.0，属噪声已过滤）。这是「为什么推荐」的直接依据。</p>
          <el-table :data="pairs" size="small" empty-text="暂无满足条件的书对">
            <el-table-column type="index" label="#" width="48" />
            <el-table-column prop="a_title" label="图书 A" min-width="180" show-overflow-tooltip />
            <el-table-column prop="b_title" label="图书 B" min-width="180" show-overflow-tooltip />
            <el-table-column label="余弦相似度" width="130">
              <template #default="{ row }">
                <span class="sim">{{ (row.similarity * 100).toFixed(1) }}%</span>
              </template>
            </el-table-column>
            <el-table-column prop="common_users" label="共同评分用户" width="120" align="center" />
          </el-table>
        </div>

        <div class="card card--wide surface">
          <h2 class="card__title">高分口碑榜</h2>
          <p class="card__desc">至少 3 人评分，按平均分降序；仅 1-2 人打 5 星的书不会上榜（与热门分的贝叶斯平均口径一致）。</p>
          <el-table :data="topBooks" size="small">
            <el-table-column type="index" label="#" width="48" />
            <el-table-column prop="title" label="书名" min-width="200" show-overflow-tooltip />
            <el-table-column prop="author" label="作者" min-width="150" show-overflow-tooltip />
            <el-table-column prop="category" label="分类" width="100" />
            <el-table-column label="平均分" width="100">
              <template #default="{ row }">
                <span class="sim">{{ row.avg_rating.toFixed(2) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="rating_count" label="评分人数" width="100" align="center" />
          </el-table>
        </div>
      </template>

      <EmptyState
        v-else-if="!loading"
        :title="failed ? '数据加载失败' : '暂无可分析的数据'"
        :description="failed ? '请确认后端服务已启动（8000 端口），然后重试' : '先跑一遍 seed_data.py 或 crawl_books 灌些数据'"
      >
        <el-button type="primary" plain @click="load(true)">重新加载</el-button>
      </EmptyState>
    </div>
  </section>
</template>

<style scoped>
.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.head .page-subtitle {
  margin-bottom: 0;
}

.stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.stats__item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
}

.stats__value {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.25;
}

.stats__label {
  color: var(--text-strong);
  font-size: 12px;
}

.stats__hint {
  color: var(--text-muted);
  font-size: 11px;
  line-height: 1.5;
}

.charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  min-height: 200px;
}

.card {
  padding: 18px 20px 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--card-bg);
  box-shadow: var(--shadow-sm);
}

.card--wide {
  grid-column: 1 / -1;
}

.card__title {
  margin: 0 0 4px;
  font-size: 15px;
  font-weight: 600;
}

.card__desc {
  margin: 0 0 10px;
  color: var(--text-muted);
  font-size: 12px;
  line-height: 1.7;
}

.pairs-inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.tag-pill {
  padding: 2px 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--brand-light);
  color: var(--brand);
  font-size: 12px;
  line-height: 18px;
}

.sim {
  color: var(--brand);
  font-weight: 600;
}

@media (max-width: 1080px) {
  .stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .charts {
    grid-template-columns: 1fr;
  }

  .stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .head {
    flex-direction: column;
  }
}
</style>
