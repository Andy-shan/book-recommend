<script setup lang="ts">
/** 空/异常状态占位：无数据、加载失败时统一用它，避免各页面各写一套样式。 */
withDefaults(
  defineProps<{
    title?: string
    description?: string
  }>(),
  { title: '暂无数据', description: '' },
)
</script>

<template>
  <div class="empty-state">
    <el-empty :description="title">
      <template #image>
        <div class="empty-state__mark">书</div>
      </template>
      <p v-if="description" class="empty-state__desc">{{ description }}</p>
      <slot />
    </el-empty>
  </div>
</template>

<style scoped>
.empty-state {
  padding: 12px 0 4px;
}

.empty-state__mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 76px;
  height: 96px;
  margin: 0 auto;
  border: 1px dashed var(--border);
  border-radius: 8px;
  background: #fafbfc;
  color: var(--brand);
  font-size: 26px;
}

.empty-state__desc {
  margin: 0 0 10px;
  color: var(--text-muted);
  font-size: 13px;
}
</style>
