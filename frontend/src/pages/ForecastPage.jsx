import React, { useState, useRef } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import client from '../api/client'
import PlotlyChart from '../components/PlotlyChart'

const MODEL_LABELS = {
  moving_average: 'Moving Average',
  exponential_smoothing: 'Exponential Smoothing',
  sarima: 'SARIMA',
}

const MODEL_COLORS = {
  moving_average: 'text-blue-600',
  exponential_smoothing: 'text-red-600',
  sarima: 'text-green-600',
}

export default function ForecastPage() {
  const queryClient = useQueryClient()
  const [selectedServiceId, setSelectedServiceId] = useState(null)
  const [uploadStatus, setUploadStatus] = useState(null)
  const [forecastPeriods, setForecastPeriods] = useState(6)
  const fileRef = useRef(null)

  const { data: services = [] } = useQuery({
    queryKey: ['services'],
    queryFn: () => client.get('/catalogue/').then(r => r.data),
  })

  const { data: forecastResults, isLoading: resultsLoading } = useQuery({
    queryKey: ['forecast-results', selectedServiceId],
    queryFn: () => client.get(`/forecasting/results/${selectedServiceId}`).then(r => r.data),
    enabled: !!selectedServiceId,
  })

  const { data: chartData, isLoading: chartLoading } = useQuery({
    queryKey: ['forecast-chart', selectedServiceId],
    queryFn: () => client.get(`/forecasting/chart/${selectedServiceId}`).then(r => r.data),
    enabled: !!selectedServiceId,
  })

  const uploadMutation = useMutation({
    mutationFn: async (file) => {
      const formData = new FormData()
      formData.append('file', file)
      return client.post('/demand/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      }).then(r => r.data)
    },
    onSuccess: (data) => {
      setUploadStatus({ type: 'success', data })
      queryClient.invalidateQueries(['services'])
    },
    onError: (err) => {
      setUploadStatus({ type: 'error', message: err.response?.data?.detail || err.message })
    }
  })

  const runMutation = useMutation({
    mutationFn: () => client.post(`/forecasting/run/${selectedServiceId}?forecast_periods=${forecastPeriods}`).then(r => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries(['forecast-results', selectedServiceId])
      queryClient.invalidateQueries(['forecast-chart', selectedServiceId])
    }
  })

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    if (file) {
      setUploadStatus(null)
      uploadMutation.mutate(file)
    }
  }

  const handleDownload = () => {
    if (!selectedServiceId) return
    const token = localStorage.getItem('token')
    const url = `/api/forecasting/download/${selectedServiceId}`
    const a = document.createElement('a')
    a.href = url
    a.setAttribute('download', `forecast_${selectedServiceId}.csv`)
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }

  const bestModel = forecastResults?.models?.reduce((best, m) => {
    if (!best || (m.mape !== null && m.mape < best.mape)) return m
    return best
  }, null)?.model

  return (
    <div className="p-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Forecasting</h1>
        <p className="text-gray-500 text-sm mt-1">Upload demand data and run AI forecasting models</p>
      </div>

      {/* Upload Section */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Upload Historical Demand CSV</h2>
        <p className="text-sm text-gray-500 mb-4">
          CSV columns required: <code className="bg-gray-100 px-1 rounded">service_name</code>,{' '}
          <code className="bg-gray-100 px-1 rounded">period</code> (YYYY-MM),{' '}
          <code className="bg-gray-100 px-1 rounded">transaction_count</code>
        </p>
        <div
          className="border-2 border-dashed border-gray-300 rounded-xl p-8 text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <p className="text-4xl mb-2">📁</p>
          <p className="text-gray-600 font-medium">Click to upload CSV file</p>
          <p className="text-gray-400 text-sm mt-1">or drag and drop</p>
          <input
            ref={fileRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={handleFileChange}
          />
        </div>

        {uploadMutation.isPending && (
          <div className="mt-3 text-blue-600 text-sm flex items-center gap-2">
            <span className="animate-spin">⚙️</span> Uploading...
          </div>
        )}
        {uploadStatus?.type === 'success' && (
          <div className="mt-3 bg-green-50 border border-green-200 rounded-lg p-3 text-sm text-green-700">
            Uploaded: {uploadStatus.data.records_created} created, {uploadStatus.data.records_updated} updated.
            {uploadStatus.data.errors.length > 0 && (
              <ul className="mt-1 list-disc list-inside text-red-600">
                {uploadStatus.data.errors.map((e, i) => <li key={i}>{e}</li>)}
              </ul>
            )}
          </div>
        )}
        {uploadStatus?.type === 'error' && (
          <div className="mt-3 bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-600">
            {uploadStatus.message}
          </div>
        )}
      </div>

      {/* Forecast Controls */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Run Forecast</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div>
            <label className="label">Select Service</label>
            <select
              className="input-field"
              value={selectedServiceId || ''}
              onChange={e => setSelectedServiceId(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">-- Choose a service --</option>
              {services.map(s => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Forecast Periods (months)</label>
            <input
              type="number"
              min="1"
              max="24"
              className="input-field"
              value={forecastPeriods}
              onChange={e => setForecastPeriods(Number(e.target.value))}
            />
          </div>
          <div className="flex items-end">
            <button
              className="btn-primary w-full"
              onClick={() => runMutation.mutate()}
              disabled={!selectedServiceId || runMutation.isPending}
            >
              {runMutation.isPending ? '⚙️ Running...' : '▶ Run All Models'}
            </button>
          </div>
        </div>

        {runMutation.isError && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-red-600 text-sm">
            {runMutation.error?.response?.data?.detail || runMutation.error?.message}
          </div>
        )}
        {runMutation.isSuccess && (
          <div className="bg-green-50 border border-green-200 rounded-lg p-3 text-green-700 text-sm">
            Forecast completed. Best model: <strong>{runMutation.data?.auto_best?.replace('_', ' ')}</strong>
          </div>
        )}
      </div>

      {/* Results Table */}
      {selectedServiceId && forecastResults && (
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Forecast Results — {forecastResults.service_name}
            </h2>
            <button className="btn-secondary text-sm" onClick={handleDownload}>
              ⬇ Download CSV
            </button>
          </div>

          {!forecastResults.models?.length ? (
            <p className="text-gray-400 text-sm">No results yet. Run the forecast above.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="table-header">Model</th>
                    <th className="table-header text-right">MAE</th>
                    <th className="table-header text-right">RMSE</th>
                    <th className="table-header text-right">MAPE (%)</th>
                    <th className="table-header">Forecast Periods</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {forecastResults.models.map((m, i) => (
                    <tr key={i} className={`hover:bg-gray-50 ${m.model === bestModel ? 'bg-green-50' : ''}`}>
                      <td className="table-cell font-medium">
                        <span className={MODEL_COLORS[m.model] || ''}>
                          {MODEL_LABELS[m.model] || m.model}
                        </span>
                        {m.model === bestModel && (
                          <span className="ml-2 text-xs bg-green-200 text-green-800 px-1.5 py-0.5 rounded font-semibold">
                            BEST
                          </span>
                        )}
                      </td>
                      <td className="table-cell text-right">{m.mae?.toFixed(2) ?? '—'}</td>
                      <td className="table-cell text-right">{m.rmse?.toFixed(2) ?? '—'}</td>
                      <td className="table-cell text-right">
                        {m.mape !== null && m.mape !== undefined ? `${m.mape.toFixed(2)}%` : '—'}
                      </td>
                      <td className="table-cell text-xs text-gray-500">
                        {m.periods?.join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Forecast Chart */}
      {selectedServiceId && (
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Forecast Chart</h2>
          {chartLoading ? (
            <div className="h-64 flex items-center justify-center text-gray-400">
              <span className="animate-spin mr-2">⚙️</span> Loading chart...
            </div>
          ) : chartData ? (
            <PlotlyChart
              data={chartData.data}
              layout={{ ...chartData.layout, height: 400 }}
              className="h-96"
            />
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              Run forecast to see chart
            </div>
          )}
        </div>
      )}
    </div>
  )
}
