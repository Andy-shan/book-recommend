<script setup lang="ts">
import { computed, ref } from 'vue'

/**
 * 书封组件：有真实封面就显示图片，没有就画一张「文字封面」。
 *
 * 为什么要有占位封面：seed 书目是真实书名，但拿不到可用的真实书封（豆瓣受限、
 * 公开封面源本机不可达），用随机风景图会让人误以为是真书封，所以改为按分类配色 +
 * 书名/作者排版生成——一眼能看出是占位，但不破坏界面观感。
 */
const props = defineProps<{
  title: string
  author: string
  category?: string | null
  coverUrl?: string | null
}>()

/** 分类 → 两种同系色，作为封面底色渐变 */
const PALETTE: Record<string, [string, string]> = {
  文学: ['#8a5a3b', '#5f3c26'],
  计算机: ['#2f6f4f', '#1f4a34'],
  历史: ['#6b5f43', '#403924'],
  经济管理: ['#42566b', '#2a3a4b'],
  心理学: ['#6a5470', '#463550'],
  科普: ['#33646f', '#204852'],
  艺术: ['#8c6034', '#5c3d1f'],
  哲学: ['#4d4a5f', '#302e3f'],
}

const failed = ref(false)
const showImage = computed(() => Boolean(props.coverUrl) && !failed.value)
const colors = computed<[string, string]>(() => PALETTE[props.category ?? ''] ?? ['#2f6f4f', '#214a36'])

/** 书名越长字号越小，避免撑破封面 */
const titleSize = computed(() => {
  const length = props.title.length
  if (length <= 4) return 'is-s'
  if (length <= 8) return 'is-m'
  if (length <= 13) return 'is-l'
  return 'is-xl'
})
</script>

<template>
  <div
    class="cover"
    :style="{ backgroundImage: `linear-gradient(150deg, ${colors[0]} 0%, ${colors[1]} 100%)` }"
  >
    <img
      v-if="showImage"
      class="cover__img"
      :src="coverUrl ?? ''"
      :alt="title"
      loading="lazy"
      @error="failed = true"
    />

    <div v-else class="cover__frame">
      <div class="cover__top">
        <span class="cover__category">{{ category || '图书' }}</span>
      </div>

      <h4 class="cover__title" :class="titleSize">{{ title }}</h4>

      <div class="cover__bottom">
        <span class="cover__author">{{ author }}</span>
        <span class="cover__brand">书海</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cover {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
}

.cover__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.cover__frame {
  position: absolute;
  inset: 9px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 10px 12px;
  border: 1px solid rgba(255, 255, 255, 0.42);
  color: #fdfcf8;
}

/* 纸纹：极淡的点阵，避免纯色显得死板 */
.cover__frame::before {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px);
  background-size: 5px 5px;
  content: '';
  pointer-events: none;
}

.cover__top,
.cover__bottom {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 10px;
  letter-spacing: 1px;
  opacity: 0.9;
}

.cover__category {
  padding-bottom: 3px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.45);
}

.cover__title {
  position: relative;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 4px 0;
  overflow: hidden;
  font-weight: 600;
  letter-spacing: 1px;
  line-height: 1.4;
  text-align: center;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.18);
  word-break: break-all;
}

.cover__title.is-s {
  font-size: 27px;
}

.cover__title.is-m {
  font-size: 19px;
}

.cover__title.is-l {
  font-size: 15px;
}

.cover__title.is-xl {
  font-size: 12px;
  line-height: 1.5;
}

.cover__author {
  overflow: hidden;
  max-width: 70%;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cover__brand {
  font-size: 9px;
  opacity: 0.65;
  letter-spacing: 2px;
}
</style>
