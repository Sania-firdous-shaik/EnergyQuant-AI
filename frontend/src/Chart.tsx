import { useEffect, useRef } from 'react'
import { init, use } from 'echarts/core'
import { LineChart, BarChart, ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { Row } from './api'

use([LineChart, BarChart, ScatterChart, GridComponent, TooltipComponent, LegendComponent, DataZoomComponent, CanvasRenderer])
const colors = ['#147971', '#5575a0', '#9d7541', '#a7b6b2', '#839492']

export function Chart({ rows, fields, label, unit, type = 'line', x = 'timestamp' }:
  { rows: Row[]; fields: string[]; label: string; unit?: string; type?: 'line' | 'bar' | 'scatter'; x?: string }) {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!host.current || !rows.length) return
    const chart = init(host.current)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(host.current)
    chart.setOption({
      color: colors,
      animation: false,
      textStyle: { fontFamily: 'IBM Plex Sans, system-ui', color: '#52666a' },
      grid: { left: 62, right: 25, top: unit ? 31 : 17, bottom: fields.length > 1 ? 64 : 44 },
      tooltip: { trigger: type === 'scatter' ? 'item' : 'axis', confine: true },
      legend: fields.length > 1 ? { bottom: 0, icon: 'roundRect', textStyle: { color: '#52666a' } } : undefined,
      xAxis: type === 'scatter' ? { type: 'value', name: x } : {
        type: 'category', data: rows.map(row => String(row[x] ?? '')), boundaryGap: type === 'bar',
        axisLabel: { hideOverlap: true, formatter: (value: string) => /^\d{4}-\d{2}-\d{2}T/.test(value) ? value.slice(5, 10) + ' ' + value.slice(11, 16) : value },
        axisLine: { lineStyle: { color: '#c8d2cf' } }, axisTick: { show: false },
      },
      yAxis: { type: 'value', name: unit, scale: true, splitLine: { lineStyle: { color: '#e3eae6' } } },
      dataZoom: rows.length > 75 && type !== 'scatter' ? [{ type: 'inside' }, { type: 'slider', bottom: fields.length > 1 ? 27 : 5, height: 11, showDetail: false }] : undefined,
      series: fields.map((field, index) => ({
        type, name: field.replaceAll('_', ' '), showSymbol: false, symbolSize: 4,
        data: rows.map(row => type === 'scatter' ? [row[x], row[field]] : row[field]),
        lineStyle: { width: 1.7 }, areaStyle: type === 'line' && fields.length === 1 ? { opacity: .09, color: colors[index] } : undefined,
      })),
    })
    return () => { observer.disconnect(); chart.dispose() }
  }, [rows, fields, unit, type, x])
  if (!rows.length) return <div className="empty">No matching data available.</div>
  return <div className="chart" ref={host} role="img" aria-label={label}/>
}

export function AttributionChart({ rows, label, unit, summary = false }:
  { rows: {feature: string; value: number; input?: number; relative?: number}[];
    label: string; unit: string; summary?: boolean }) {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!host.current || !rows.length) return
    const chart = init(host.current)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(host.current)
    const names = [...new Set(rows.map(row => row.feature))].reverse()
    chart.setOption({
      animation: false, grid: {left: 157, right: 38, top: 12, bottom: 59},
      xAxis: {type: 'value', name: unit, nameLocation: 'middle', nameGap: 31},
      yAxis: {type: 'category', data: names, axisLabel: {width: 143, overflow: 'truncate'}},
      tooltip: summary ? {trigger: 'item', confine: true} : {trigger: 'axis', confine: true},
      series: summary ? [{
        type: 'scatter', name: 'Contribution', symbolSize: 5,
        dimensions: ['Contribution', 'Feature', 'Feature input'],
        data: rows.map(row => ({
          value: [row.value, row.feature, row.input],
          itemStyle: {opacity: .7, color: row.relative == null ? '#698589' :
            `hsl(${205 - 177 * row.relative} 49% 45%)`},
        })),
      }] : [{
        type: 'bar', name: 'Contribution', barMaxWidth: 18,
        data: [...rows].reverse().map(row => ({value: row.value,
          itemStyle: {color: row.value < 0 ? '#a75548' : '#147971'}})),
      }],
    })
    return () => {observer.disconnect(); chart.dispose()}
  }, [rows, label, unit, summary])
  return rows.length ? <div className="chart" style={{height: 360}} ref={host} role="img" aria-label={label}/> :
    <div className="empty">No attribution values are available.</div>
}
