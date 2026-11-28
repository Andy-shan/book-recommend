<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { getRecommendations } from '@/api/recommend'
import BookCard from '@/components/BookCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import type { RecommendResponse } from '@/types/models'

const router = useRouter()
const data = ref<RecommendResponse | null>(null)
const limit = ref(10)
const loading = ref(false)

const isItemCF = computed(() => data.value?.strategy === 'itemcf')

const strategyText = computed(() => {
  if (!data.value) return ''
  return isItemCF.value
    ? 'ItemCF 协同过滤：找出与你已评分图书最相似的候选，按相似度加权预测分数排序'
    : '冷启动：你的评分记录不足，先用「评分人数 + 平均分」贝叶斯加权热门榜兜底'
})

/** 卡片角标：ItemCF 展示预测星级，热门榜展示热门分 */
function badgeOf(source: 'itemcf' | 'hot', score: number): string {
  return source === 'itemcf' ? `预测 ${score.toFixed(1)} 分` : `热门分 ${score.toFixed(2)}`
}

async function load(): Promise<void> {
  loading.value = true
  try {
    data.value = await getRecommendations(limit.value)
  } catch {
    data.value = null
  } finally {
    loading.value = false
  }
}

watch(limit, () => {
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <section>
    <div class="rec-head">
      <div>
        <h1 class="page-title">为我推荐</h1>
        <p class="page-subtitle">
          结果写入 Redis <code>rec:user:{你的ID}</code>（TTL 24h），命中缓存直接返回，未命中实时计算并回填。
        </p>
      </div>
      <div class="rec-head__actions">
        <el-select v-model="limit" style="width: 120px">
          <el-option :value="10" label="10 本" />
          <el-option :value="20" label="20 本" />
          <el-option :value="30" label="30 本" />
        </el-select>
        <el-button :loading="loading" @click="load">重新拉取</el-button>
      </div>
    </div>

    <el-alert
      v-if="data"
      class="rec-alert"
      :type="isItemCF ? 'success' : 'warning'"
      :closable="false"
      show-icon
    >
      <template #title>
        当前策略：{{ isItemCF ? 'ItemCF 协同过滤' : '热门榜冷启动' }}
        <el-tag size="small" effect="plain" class="rec-alert__tag">
          {{ data.cached ? '命中缓存' : '实时计算' }}
        </el-tag>
      </template>
      <p class="rec-alert__text">{{ strategyText }}</p>
    </el-alert>

    <div v-loading="loading" class="rec-area">
      <div v-if="data && data.results.length" class="book-grid">
        <BookCard
          v-for="item in data.results"
          :key="item.book.id"
          :book="item.book"
          :badge="badgeOf(item.source, item.score)"
          :reason="item.reason"
        />
      </div>
      <EmptyState
        v-else-if="!loading"
        title="暂时没有可推荐的书"
        description="可能是你已经给全部图书打过分了，先去图书列表逛逛吧"
      >
        <el-button type="primary" plain @click="router.push({ name: 'books' })">去图书列表</el-button>
      </EmptyState>
    </div>

    <el-alert
      class="rec-note"
      type="info"
      :closable="false"
      show-icon
      title="每条推荐都带 reason：ItemCF 给出「因为你对某本已评分图书的相似度贡献」，热门榜给出评分人数与平均分依据。"
    />
  </section>
</template>

<style scoped>
.rec-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.rec-head__actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
}

.rec-alert__tag {
  margin-left: 6px;
}

.rec-alert__text {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.7;
}

.rec-area {
  min-height: 240px;
  margin-top: 18px;
}

.rec-note {
  margin-top: 20px;
}

@media (max-width: 720px) {
  .rec-head {
    flex-direction: column;
  }
}
</style>
