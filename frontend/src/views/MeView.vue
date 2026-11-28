<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  deleteComment,
  deleteRating,
  fetchMeSummary,
  listComments,
  listFavorites,
  listMyRatings,
  removeFavorite,
  updateRating,
} from '@/api/user'
import EmptyState from '@/components/EmptyState.vue'
import { useUserStore } from '@/stores/user'
import type { Comment as CommentModel, Favorite, MeSummary, Rating } from '@/types/models'

type TabKey = 'ratings' | 'favorites' | 'comments'

const userStore = useUserStore()
const router = useRouter()

const activeTab = ref<TabKey>('ratings')
const summary = ref<MeSummary | null>(null)
const ratings = ref<Rating[]>([])
const favorites = ref<Favorite[]>([])
const comments = ref<CommentModel[]>([])
const loading = ref(false)
const pageSize = 10

const paging = reactive<Record<TabKey, number>>({ ratings: 1, favorites: 1, comments: 1 })
const totals = reactive<Record<TabKey, number>>({ ratings: 0, favorites: 0, comments: 0 })

const editVisible = ref(false)
const saving = ref(false)
const editForm = reactive({ nickname: '', email: '', bio: '' })

const joinedAt = computed(() => {
  const raw = userStore.userInfo?.date_joined
  if (!raw) return ''
  const date = new Date(raw)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('zh-CN')
})

const statCards = computed(() => [
  { label: '我的评分', value: summary.value?.rating_count ?? 0, tab: 'ratings' as TabKey },
  { label: '我的收藏', value: summary.value?.favorite_count ?? 0, tab: 'favorites' as TabKey },
  { label: '我的评论', value: summary.value?.comment_count ?? 0, tab: 'comments' as TabKey },
  { label: '平均打星', value: summary.value?.avg_score ? summary.value.avg_score.toFixed(2) : '—', tab: null },
])

async function loadSummary(): Promise<void> {
  try {
    summary.value = await fetchMeSummary()
  } catch {
    summary.value = null
  }
}

async function loadTab(tab: TabKey = activeTab.value): Promise<void> {
  loading.value = true
  try {
    const params = { page: paging[tab], page_size: pageSize }
    if (tab === 'ratings') {
      const data = await listMyRatings(params)
      ratings.value = data.results
      totals.ratings = data.count
    } else if (tab === 'favorites') {
      const data = await listFavorites(params)
      favorites.value = data.results
      totals.favorites = data.count
    } else {
      const data = await listComments({ ...params, mine: 1 })
      comments.value = data.results
      totals.comments = data.count
    }
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    loading.value = false
  }
}

/** 列表里直接改分数：改完刷新统计与推荐（后端会失效该用户的推荐缓存） */
async function onScoreChange(rating: Rating): Promise<void> {
  try {
    await updateRating(rating.id, rating.score)
    ElMessage.success('评分已更新')
    await loadSummary()
  } catch {
    await loadTab('ratings')
  }
}

async function removeRating(rating: Rating): Promise<void> {
  try {
    await ElMessageBox.confirm(`删除对《${rating.book.title}》的评分？`, '删除评分', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteRating(rating.id)
    ElMessage.success('评分已删除')
    await Promise.all([loadSummary(), loadTab('ratings')])
  } catch {
    // 同上
  }
}

async function cancelFavorite(item: Favorite): Promise<void> {
  try {
    await removeFavorite(item.book.id)
    ElMessage.success('已取消收藏')
    await Promise.all([loadSummary(), loadTab('favorites')])
  } catch {
    // 同上
  }
}

async function removeComment(item: CommentModel): Promise<void> {
  try {
    await ElMessageBox.confirm('确定删除这条评论吗？', '删除评论', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteComment(item.id)
    ElMessage.success('评论已删除')
    await Promise.all([loadSummary(), loadTab('comments')])
  } catch {
    // 同上
  }
}

function onPageChange(tab: TabKey, page: number): void {
  paging[tab] = page
  void loadTab(tab)
}

/** 分页回调单独包一层：Element Plus 只传 page，tab 由具体列表决定 */
function onRatingsPage(page: number): void {
  onPageChange('ratings', page)
}

function onFavoritesPage(page: number): void {
  onPageChange('favorites', page)
}

function onCommentsPage(page: number): void {
  onPageChange('comments', page)
}

/** 统计卡片点击切换标签页 */
function selectTab(tab: TabKey | null): void {
  if (tab) activeTab.value = tab
}

function openEdit(): void {
  editForm.nickname = userStore.userInfo?.nickname ?? ''
  editForm.email = userStore.userInfo?.email ?? ''
  editForm.bio = userStore.userInfo?.bio ?? ''
  editVisible.value = true
}

async function saveProfile(): Promise<void> {
  saving.value = true
  try {
    await userStore.updateProfile({
      nickname: editForm.nickname.trim(),
      email: editForm.email.trim(),
      bio: editForm.bio.trim(),
    })
    editVisible.value = false
  } catch {
    // 同上
  } finally {
    saving.value = false
  }
}

function formatTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

watch(activeTab, (tab) => {
  void loadTab(tab)
})

onMounted(async () => {
  if (!userStore.userInfo) await userStore.loadMe()
  await Promise.all([loadSummary(), loadTab()])
})
</script>

<template>
  <section>
    <div class="profile surface">
      <el-avatar :size="64" :src="userStore.userInfo?.avatar || undefined">
        {{ (userStore.displayName || '读').slice(0, 1) }}
      </el-avatar>
      <div class="profile__info">
        <h1 class="profile__name">{{ userStore.displayName }}</h1>
        <p class="muted profile__meta">
          @{{ userStore.userInfo?.username }}
          <span v-if="joinedAt"> · 加入于 {{ joinedAt }}</span>
        </p>
        <p v-if="userStore.userInfo?.bio" class="profile__bio">{{ userStore.userInfo.bio }}</p>
      </div>
      <div class="profile__actions">
        <el-button @click="openEdit">编辑资料</el-button>
        <el-button type="primary" plain @click="router.push({ name: 'recommend' })">看推荐</el-button>
      </div>
    </div>

    <div class="stats">
      <div
        v-for="card in statCards"
        :key="card.label"
        class="stats__item surface"
        :class="{ 'is-link': card.tab }"
        @click="selectTab(card.tab)"
      >
        <span class="stats__value">{{ card.value }}</span>
        <span class="stats__label">{{ card.label }}</span>
      </div>
    </div>

    <div class="surface tabs">
      <el-tabs v-model="activeTab">
        <el-tab-pane :label="`我的评分（${totals.ratings}）`" name="ratings">
          <div v-loading="loading" class="tab-body">
            <ul v-if="ratings.length" class="rows">
              <li v-for="item in ratings" :key="item.id" class="rows__item">
                <div class="rows__cover" @click="router.push({ name: 'book-detail', params: { id: String(item.book.id) } })">
                  <img v-if="item.book.cover_url" :src="item.book.cover_url" :alt="item.book.title" />
                  <span v-else>{{ item.book.title.slice(0, 1) }}</span>
                </div>
                <div class="rows__main">
                  <router-link class="rows__title" :to="{ name: 'book-detail', params: { id: String(item.book.id) } }">
                    {{ item.book.title }}
                  </router-link>
                  <p class="rows__sub muted">
                    {{ item.book.author }} · 全站 {{ item.book.rating_count ? item.book.avg_rating.toFixed(1) : '暂无' }} 分
                  </p>
                  <div class="rows__rate">
                    <el-rate v-model="item.score" @change="onScoreChange(item)" />
                    <span class="muted">{{ formatTime(item.created_at) }}</span>
                  </div>
                </div>
                <el-button text type="danger" @click="removeRating(item)">删除</el-button>
              </li>
            </ul>
            <EmptyState v-else-if="!loading" title="还没有评分" description="去图书列表挑几本打星吧">
              <el-button type="primary" plain @click="router.push({ name: 'books' })">去打分</el-button>
            </EmptyState>

            <div v-if="totals.ratings > pageSize" class="tab-pager">
              <el-pagination
                small
                background
                layout="prev, pager, next"
                :total="totals.ratings"
                :page-size="pageSize"
                :current-page="paging.ratings"
                @current-change="onRatingsPage"
              />
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`我的收藏（${totals.favorites}）`" name="favorites">
          <div v-loading="loading" class="tab-body">
            <ul v-if="favorites.length" class="rows">
              <li v-for="item in favorites" :key="item.id" class="rows__item">
                <div class="rows__cover" @click="router.push({ name: 'book-detail', params: { id: String(item.book.id) } })">
                  <img v-if="item.book.cover_url" :src="item.book.cover_url" :alt="item.book.title" />
                  <span v-else>{{ item.book.title.slice(0, 1) }}</span>
                </div>
                <div class="rows__main">
                  <router-link class="rows__title" :to="{ name: 'book-detail', params: { id: String(item.book.id) } }">
                    {{ item.book.title }}
                  </router-link>
                  <p class="rows__sub muted">{{ item.book.author }} · 收藏于 {{ formatTime(item.created_at) }}</p>
                </div>
                <el-button text type="danger" @click="cancelFavorite(item)">取消收藏</el-button>
              </li>
            </ul>
            <EmptyState v-else-if="!loading" title="还没有收藏" description="在详情页点「收藏」即可加入这里" />

            <div v-if="totals.favorites > pageSize" class="tab-pager">
              <el-pagination
                small
                background
                layout="prev, pager, next"
                :total="totals.favorites"
                :page-size="pageSize"
                :current-page="paging.favorites"
                @current-change="onFavoritesPage"
              />
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`我的评论（${totals.comments}）`" name="comments">
          <div v-loading="loading" class="tab-body">
            <ul v-if="comments.length" class="comment-rows">
              <li v-for="item in comments" :key="item.id" class="comment-rows__item">
                <router-link class="comment-rows__book" :to="{ name: 'book-detail', params: { id: String(item.book.id) } }">
                  《{{ item.book.title }}》
                </router-link>
                <p class="comment-rows__content">{{ item.content }}</p>
                <div class="comment-rows__footer">
                  <span class="muted">{{ formatTime(item.created_at) }}</span>
                  <el-button text type="danger" size="small" @click="removeComment(item)">删除</el-button>
                </div>
              </li>
            </ul>
            <EmptyState v-else-if="!loading" title="还没有评论" description="在图书详情页留下你的读后感" />

            <div v-if="totals.comments > pageSize" class="tab-pager">
              <el-pagination
                small
                background
                layout="prev, pager, next"
                :total="totals.comments"
                :page-size="pageSize"
                :current-page="paging.comments"
                @current-change="onCommentsPage"
              />
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="editVisible" title="编辑资料" width="420px">
      <el-form label-position="top">
        <el-form-item label="昵称">
          <el-input v-model="editForm.nickname" maxlength="30" show-word-limit />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="editForm.email" placeholder="用于账号联系" />
        </el-form-item>
        <el-form-item label="个人简介">
          <el-input v-model="editForm.bio" type="textarea" :rows="3" maxlength="120" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveProfile">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.profile {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 22px;
}

.profile__info {
  flex: 1;
  min-width: 0;
}

.profile__name {
  margin: 0 0 4px;
  font-size: 20px;
}

.profile__meta {
  margin: 0;
  font-size: 12px;
}

.profile__bio {
  margin: 8px 0 0;
  color: #3a4149;
  font-size: 13px;
}

.profile__actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0;
}

.stats__item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
}

.stats__item.is-link {
  cursor: pointer;
}

.stats__item.is-link:hover {
  border-color: var(--brand);
}

.stats__value {
  font-size: 22px;
  font-weight: 600;
  line-height: 1.2;
}

.stats__label {
  color: var(--text-muted);
  font-size: 12px;
}

.tabs {
  padding: 8px 18px 18px;
}

.tab-body {
  min-height: 160px;
  padding-top: 6px;
}

.rows {
  margin: 0;
  padding: 0;
  list-style: none;
}

.rows__item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.rows__cover {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 70px;
  overflow: hidden;
  border-radius: 6px;
  background: #eef1f4;
  color: var(--brand);
  cursor: pointer;
}

.rows__cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.rows__main {
  flex: 1;
  min-width: 0;
}

.rows__title {
  font-weight: 600;
}

.rows__title:hover {
  color: var(--brand);
}

.rows__sub {
  margin: 2px 0;
  font-size: 12px;
}

.rows__rate {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.tab-pager {
  display: flex;
  justify-content: center;
  margin-top: 14px;
}

.comment-rows {
  margin: 0;
  padding: 0;
  list-style: none;
}

.comment-rows__item {
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.comment-rows__book {
  color: var(--brand);
  font-size: 13px;
  font-weight: 600;
}

.comment-rows__content {
  margin: 6px 0;
  line-height: 1.75;
}

.comment-rows__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
}

@media (max-width: 720px) {
  .profile {
    flex-wrap: wrap;
  }

  .stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
