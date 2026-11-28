/**
 * ECharts 按需引入。
 *
 * 全量 `import * as echarts from 'echarts'` 会把整包（含地图、关系图、3D 等本项目用不到的图表）
 * 打进产物；这里只注册实际用到的三种图 + 四个组件 + Canvas 渲染器。
 * 新增图表类型时，在本文件补一行 `echarts.use([...])` 即可，页面侧无需改动。
 */
import * as echarts from 'echarts/core'
import { BarChart, HeatmapChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent, VisualMapComponent } from 'echarts/components'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart,
  HeatmapChart,
  PieChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
  LabelLayout,
  CanvasRenderer,
])

export default echarts
