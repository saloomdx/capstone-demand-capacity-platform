import React, { Suspense } from 'react'
import Plot from 'react-plotly.js'

export default function PlotlyChart({ data = [], layout = {}, config = {}, className = '' }) {
  const defaultLayout = {
    autosize: true,
    margin: { l: 50, r: 30, t: 50, b: 50 },
    plot_bgcolor: '#ffffff',
    paper_bgcolor: '#ffffff',
    font: { family: 'Inter, sans-serif', size: 12 },
    ...layout,
  }

  const defaultConfig = {
    responsive: true,
    displayModeBar: true,
    displaylogo: false,
    modeBarButtonsToRemove: ['sendDataToCloud'],
    ...config,
  }

  if (!data || data.length === 0) {
    return (
      <div className={`flex items-center justify-center h-48 bg-gray-50 rounded-lg border border-dashed border-gray-300 ${className}`}>
        <p className="text-gray-400 text-sm">No chart data available</p>
      </div>
    )
  }

  return (
    <div className={className}>
      <Plot
        data={data}
        layout={defaultLayout}
        config={defaultConfig}
        style={{ width: '100%', height: '100%' }}
        useResizeHandler
      />
    </div>
  )
}
