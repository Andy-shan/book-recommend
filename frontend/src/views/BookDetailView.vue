<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import { getBook } from '@/api/books'
import { addFavorite, createComment, deleteComment, removeFavorite, upsertRating } from '@/api/user'
import EmptyState from '@/components/EmptyState.vue'
import BookCover from '@/components/BookCover.vue'
import { useBookStore } from '@/stores/book'
import { useUserStore } from '@/stores/user'
import type { BookDetail } from '@/types/models'

const route = useRoute()
const router = useRouter()
const bookStore = useBookStore()
const userStore = useUserStore()

const detail = ref<BookDetail | null>(null)
/** 本地评分值：el-rate 的 v-model 需要 number，详情里的 my_rating 可能是 null */
const myScore = ref(0)
const loading = ref(false)
const submitting = ref(false)
const commentText = ref('')
const commenting = ref(false)

const bookId = computed(() => Number(route.params.id))
const canDeleteComment = (userId: number): boolean => userStore.userInfo?.id === userId

/** 需要登录的操作统一先过这层：未登录就带 redirect 跳登录页 */
function requireLogin(): boolean {
  if (userStore.isLoggedIn) return true
  ElMessage.warning('请先登录')
  void router.push({ name: 'login', query: { redirect: route.fullPath } })
  return false
}

async function load(): Promise<void> {
  loading.value = true
  try {
    const data = await getBook(bookId.value)
    detail.value = data
    myScore.value = data.my_rating ?? 0
  } catch {
    detail.value = null
  } finally {
    loading.value = false
  }
}

/** 写操作后：清前端列表缓存（后端详情缓存由信号失效）并重新拉详情 */
async function refreshAfterWrite(): Promise<void> {
  bookStore.clearListCache()
  bookStore.clearHotCache()
  await load()
}

async function onRateChange(score: number): Promise<void> {
  if (!requireLogin()) {
    // 未登录时 el-rate 已经把本地值改了，这里回滚成服务端返回的原值
    myScore.value = detail.value?.my_rating ?? 0
    return
  }
  submitting.value = true
  try {
    await upsertRating(bookId.value, score)
    ElMessage.success(`已为《${detail.value?.title ?? ''}》打 ${score} 星`)
    await refreshAfterWrite()
  } catch {
    // 错误提示由拦截器统一处理
  } finally {
    submitting.value = false
  }
}

async function toggleFavorite(): Promise<void> {
  if (!requireLogin() || !detail.value) return
  const favorite = detail.value.is_favorite
  try {
    if (favorite) {
      await removeFavorite(bookId.value)
      ElMessage.success('已取消收藏')
    } else {
      await addFavorite(bookId.value)
      ElMessage.success('已加入收藏')
    }
    await refreshAfterWrite()
  } catch {
    // 同上
  }
}

async function submitComment(): Promise<void> {
  const content = commentText.value.trim()
  if (!requireLogin()) return
  if (!content) {
    ElMessage.warning('评论内容不能为空')
    return
  }
  if (content.length > 500) {
    ElMessage.warning('评论最多 500 字')
    return
  }
  commenting.value = true
  try {
    await createComment(bookId.value, content)
    commentText.value = ''
    ElMessage.success('评论已发布')
    await refreshAfterWrite()
  } catch {
    // 同上
  } finally {
    commenting.value = false
  }
}

async function removeMyComment(commentId: number): Promise<void> {
  try {
    await ElMessageBox.confirm('确定删除这条评论吗？', '删除评论', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return // 用户取消
  }
  try {
    await deleteComment(commentId)
    ElMessage.success('评论已删除')
    await refreshAfterWrite()
  } catch {
    // 同上
  }
}

function formatTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

onMounted(() => {
  if (Number.isNaN(bookId.value)) {
    void router.replace({ name: 'books' })
    return
  }
  void load()
})
</script>

<template>
  <section class="detail">
    <div class="detail__back">
      <el-button text @click="router.push({ name: 'books' })">← 返回图书列表</el-button>
    </div>

    <div v-loading="loading">
      <template v-if="detail">
        <div class="head surface">
          <div class="head__cover">
            <BookCover
              :title="detail.title"
              :author="detail.author"
              :category="detail.category"
              :cover-url="detail.cover_url"
            />
          </div>

          <div class="head__info">
            <h1 class="head__title">{{ detail.title }}</h1>
            <p class="head__author">作者：{{ detail.author || '佚名' }}</p>
            <div class="head__meta">
              <el-tag v-if="detail.category" type="success" effect="plain">{{ detail.category }}</el-tag>
              <el-tag v-for="tag in detail.tags" :key="tag" type="info" effect="plain" size="small">
                {{ tag }}
              </el-tag>
              <span v-if="detail.isbn" class="muted">ISBN {{ detail.isbn }}</span>
            </div>

            <div class="head__score">
              <el-rate :model-value="detail.avg_rating" disabled allow-half />
              <strong class="head__avg">{{ detail.rating_count ? detail.avg_rating.toFixed(1) : '暂无评分' }}</strong>
              <span class="muted">{{ detail.rating_count }} 人评分</span>
            </div>

            <div class="head__actions">
              <span class="head__label">我的评分</span>
              <el-rate v-model="myScore" :disabled="submitting" @change="onRateChange" />
              <el-button
                :type="detail.is_favorite ? 'success' : 'default'"
                plain
                @click="toggleFavorite"
              >
                {{ detail.is_favorite ? '已收藏' : '收藏' }}
              </el-button>
              <el-button
                v-if="userStore.isLoggedIn"
                text
                type="primary"
                @click="router.push({ name: 'recommend' })"
              >
                看相似推荐
              </el-button>
            </div>
          </div>
        </div>

        <div class="block surface">
          <h2 class="section-title">内容简介</h2>
          <p class="block__text">{{ detail.description || '这本书还没有简介。' }}</p>
        </div>

        <div class="block surface">
          <h2 class="section-title">读者评论（{{ detail.comments.length }}）</h2>

          <div class="comment-form">
            <el-input
              v-model="commentText"
              type="textarea"
              :rows="3"
              maxlength="500"
              show-word-limit
              :placeholder="userStore.isLoggedIn ? '说说你的阅读感受…' : '登录后即可发表评论'"
              :disabled="!userStore.isLoggedIn"
            />
            <div class="comment-form__footer">
              <el-button
                v-if="!userStore.isLoggedIn"
                type="primary"
                plain
                @click="router.push({ name: 'login', query: { redirect: route.fullPath } })"
              >
                去登录
              </el-button>
              <el-button v-else type="primary" :loading="commenting" @click="submitComment">
                发表评论
              </el-button>
            </div>
          </div>

          <ul v-if="detail.comments.length" class="comments">
            <li v-for="comment in detail.comments" :key="comment.id" class="comments__item">
              <el-avatar :size="32">{{ (comment.user.display_name || comment.user.username).slice(0, 1) }}</el-avatar>
              <div class="comments__body">
                <div class="comments__head">
                  <span class="comments__name">{{ comment.user.display_name || comment.user.username }}</span>
                  <span class="muted">{{ formatTime(comment.created_at) }}</span>
                  <el-button
                    v-if="canDeleteComment(comment.user.id)"
                    text
                    type="danger"
                    size="small"
                    @click="removeMyComment(comment.id)"
                  >
                    删除
                  </el-button>
                </div>
                <p class="comments__content">{{ comment.content }}</p>
              </div>
            </li>
          </ul>
          <EmptyState v-else title="还没有评论" description="来当第一个留下读后感的人" />
        </div>
      </template>

      <EmptyState
        v-else-if="!loading"
        title="图书不存在或已下架"
        description="可能是链接里的 ID 不对"
      >
        <el-button type="primary" plain @click="router.push({ name: 'books' })">回图书列表</el-button>
      </EmptyState>
    </div>
  </section>
</template>

<style scoped>
.detail__back {
  margin-bottom: 6px;
}

.head {
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  gap: 26px;
  padding: 22px;
}

.head__cover {
  overflow: hidden;
  aspect-ratio: 3 / 4;
  border-radius: 10px;
  background: linear-gradient(135deg, #eef1f4, #e2e7ea);
}

.head__title {
  margin: 0 0 6px;
  font-size: 22px;
  line-height: 1.35;
}

.head__author {
  margin: 0 0 10px;
  color: var(--text-muted);
  font-size: 13px;
}

.head__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  font-size: 12px;
}

.head__score {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}

.head__avg {
  color: #d98c00;
  font-size: 18px;
}

.head__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px dashed var(--border);
}

.head__label {
  color: var(--text-muted);
  font-size: 13px;
}

.block {
  margin-top: 18px;
  padding: 18px 22px 22px;
}

.block .section-title {
  margin-top: 0;
}

.block__text {
  margin: 0;
  color: #3a4149;
  line-height: 1.9;
  white-space: pre-wrap;
}

.comment-form {
  margin-bottom: 18px;
  padding: 14px;
  border-radius: 10px;
  background: #f8f9fa;
}

.comment-form__footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

.comments {
  margin: 0;
  padding: 0;
  list-style: none;
}

.comments__item {
  display: flex;
  gap: 12px;
  padding: 14px 0;
  border-top: 1px solid var(--border);
}

.comments__body {
  flex: 1;
  min-width: 0;
}

.comments__head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 4px;
  font-size: 12px;
}

.comments__name {
  font-weight: 600;
}

.comments__content {
  margin: 0;
  color: #3a4149;
  line-height: 1.75;
  white-space: pre-wrap;
}

@media (max-width: 720px) {
  .head {
    grid-template-columns: 120px minmax(0, 1fr);
    gap: 16px;
    padding: 16px;
  }

  .head__title {
    font-size: 18px;
  }
}
</style>
