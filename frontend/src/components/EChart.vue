<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import type { EChartsType } from 'echarts/core'

import echarts from '@/plugins/echarts'
import type { ChartOption } from '@/types/echarts'

/**
 * ECharts 容器组件。
 *
 * - 挂载后初始化实例，`ResizeObserver` 跟随容器尺寸自动 resize（窗口缩放、栅格换列都生效）；
 * - `option` 变化时 `setOption(..., true)` 整体替换（图表结构简单，不需要增量合并）；
 * - 卸载时断开监听并 dispose，避免路由切换后实例泄漏；
 * - 用 `shallowRef`，不把 ECharts 实例做成深层响应式对象（性能坑）。
 */
const props = withDefaults(defineProps<{ option: ChartOption; height?: string }>(), { height: '300px' })

const container = ref<HTMLDivElement>()
const instance = shallowRef<EChartsType>()
let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  instance.value = echarts.init(container.value)
  instance.value.setOption(props.option)
  observer = new ResizeObserver(() => instance.value?.resize())
  observer.observe(container.value)
})

watch(
  () => props.option,
  (option) => instance.value?.setOption(option, true),
  { deep: true },
)

onBeforeUnmount(() => {
  observer?.disconnect()
  instance.value?.dispose()
})
</script>

<template>
  <div ref="container" class="echart" :style="{ height }" />
</template>

<style scoped>
.echart {
  width: 100%;
}
</style>
