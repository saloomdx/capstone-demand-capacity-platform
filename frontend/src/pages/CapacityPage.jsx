import React, { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import client from '../api/client'
import SLABadge from '../components/SLABadge'
import PlotlyChart from '../components/PlotlyChart'

export default function CapacityPage() {
  const queryClient = useQueryClient()
  const [selectedServiceId, setSelectedServiceId] = useState(null)
  const [scenarioMultiplier, setScenarioMultiplier] = useState(1.0)
  const [computeResult, setComputeResult] = useState(null)
  const [computeError, setComputeError] = useState(null)
  const [resourceMsg, setResourceMsg] = useState(null)

  const { register: regRes, handleSubmit: handleResSubmit, reset: resetRes } = useForm()

  const { data: services = [] } = useQuery({
    queryKey: ['services'],
    queryFn: () => client.get('/catalogue/').then(r => r.data),
  })

  const { data: resources = [], isLoading: resLoading } = useQuery({
    queryKey: ['resources'],
    queryFn: () => client.get('/capacity/resources').then(r => r.data),
  })

  const { data: capacityResults = [] } = useQuery({
    queryKey: ['capacity-results', selectedServiceId],
    queryFn: () => client.get(`/capacity/results${selectedServiceId ? `?service_id=${selectedServiceId}` : ''}`).then(r => r.data),
    enabled: true,
  })

  const createResourceMutation = useMutation({
    mutationFn: (data) => client.post('/capacity/resources', data).then(r => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries(['resources'])
      resetRes()
      setResourceMsg({ type: 'success', text: 'Resource configuration saved.' })
    },
    onError: (err) => {
      setResourceMsg({ type: 'error', text: err.response?.data?.detail || err.message })
    }
  })

  const computeMutation = useMutation({
    mutationFn: () => client.post(
      `/capacity/compute/${selectedServiceId}?scenario_multiplier=${scenarioMultiplier}`
    ).then(r => r.data),
    onSuccess: (data) => {
      setComputeResult(data)
      setComputeError(null)
      queryClient.invalidateQueries(['capacity-results'])
    },
    onError: (err) => {
      setComputeError(err.response?.data?.detail || err.message)
    }
  })

  // Build bar chart for available vs required
  const buildBarChart = (results) => {
    if (!results?.length) return null
    const periods = results.map(r => r.period)
    return {
      data: [
        {
          x: periods,
          y: results.map(r => r.available_min),
          type: 'bar',
          name: 'Available (min)',
          marker: { color: '#3b82f6' }
        },
        {
          x: periods,
          y: results.map(r => r.required_min),
          type: 'bar',
          name: 'Required (min)',
          marker: { color: '#ef4444' }
        }
      ],
      layout: {
        title: 'Available vs Required Capacity',
        barmode: 'group',
        xaxis: { title: 'Period' },
        yaxis: { title: 'Minutes' },
        height: 350,
      }
    }
  }

  const currentResults = computeResult?.results || capacityResults.filter(r => !selectedServiceId || r.service_id === Number(selectedServiceId))
  const barChart = buildBarChart(currentResults)

  return (
    <div className="p-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Capacity Planning</h1>
        <p className="text-gray-500 text-sm mt-1">Configure resources and compute capacity requirements</p>
      </div>

      {/* Resource Configuration */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Department Resource Configuration</h2>
        <form onSubmit={handleResSubmit(d => createResourceMutation.mutate(d))} className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          <div>
            <label className="label">Department</label>
            <input
              className="input-field"
              placeholder="e.g. Planning Department"
              {...regRes('department', { required: true })}
            />
          </div>
          <div>
            <label className="label">Staff Count</label>
            <input
              type="number"
              min="1"
              className="input-field"
              placeholder="25"
              {...regRes('staff_count', { required: true, valueAsNumber: true })}
            />
          </div>
          <div>
            <label className="label">Work Minutes / Day</label>
            <input
              type="number"
              min="60"
              max="720"
              className="input-field"
              defaultValue={480}
              {...regRes('work_minutes_per_day', { required: true, valueAsNumber: true })}
            />
          </div>
          <div>
            <label className="label">Utilization (%)</label>
            <input
              type="number"
              min="0.1"
              max="1.0"
              step="0.01"
              className="input-field"
              defaultValue={0.85}
              {...regRes('utilization_pct', { required: true, valueAsNumber: true })}
            />
          </div>
          <div className="md:col-span-2 xl:col-span-4">
            <button
              type="submit"
              className="btn-primary"
              disabled={createResourceMutation.isPending}
            >
              {createResourceMutation.isPending ? 'Saving...' : 'Save Resource Config'}
            </button>
            {resourceMsg && (
              <span className={`ml-3 text-sm ${resourceMsg.type === 'success' ? 'text-green-600' : 'text-red-600'}`}>
                {resourceMsg.text}
              </span>
            )}
          </div>
        </form>
      </div>

      {/* Resources Table */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Current Resource Configurations</h2>
        {resLoading ? (
          <p className="text-gray-400 text-sm">Loading...</p>
        ) : !resources.length ? (
          <p className="text-gray-400 text-sm">No resources configured yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="table-header">Department</th>
                  <th className="table-header text-right">Staff</th>
                  <th className="table-header text-right">Work Min/Day</th>
                  <th className="table-header text-right">Utilization</th>
                  <th className="table-header text-right">Effective Cap (min/day)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {resources.map(r => (
                  <tr key={r.id} className="hover:bg-gray-50">
                    <td className="table-cell font-medium">{r.department}</td>
                    <td className="table-cell text-right">{r.staff_count}</td>
                    <td className="table-cell text-right">{r.work_minutes_per_day}</td>
                    <td className="table-cell text-right">{(r.utilization_pct * 100).toFixed(0)}%</td>
                    <td className="table-cell text-right font-semibold">
                      {(r.staff_count * r.work_minutes_per_day * r.utilization_pct).toFixed(0)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Compute Section */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Compute Capacity</h2>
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
            <label className="label">Scenario Multiplier</label>
            <select
              className="input-field"
              value={scenarioMultiplier}
              onChange={e => setScenarioMultiplier(Number(e.target.value))}
            >
              <option value={1.0}>Baseline (1.0x)</option>
              <option value={1.15}>Annual Growth (1.15x)</option>
              <option value={1.2}>Peak Season (1.2x)</option>
              <option value={1.5}>High Growth (1.5x)</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              className="btn-primary w-full"
              onClick={() => computeMutation.mutate()}
              disabled={!selectedServiceId || computeMutation.isPending}
            >
              {computeMutation.isPending ? '⚙️ Computing...' : '⚡ Compute Capacity'}
            </button>
          </div>
        </div>

        {computeError && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-red-600 text-sm">
            {computeError}
          </div>
        )}
      </div>

      {/* Results Table */}
      {currentResults?.length > 0 && (
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">
            Capacity Results
            {computeResult?.service_name && (
              <span className="ml-2 text-gray-500 text-sm font-normal">— {computeResult.service_name}</span>
            )}
          </h2>
          <div className="overflow-x-auto mb-6">
            <table className="min-w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="table-header">Period</th>
                  <th className="table-header text-right">Forecast Demand</th>
                  <th className="table-header text-right">Available (min)</th>
                  <th className="table-header text-right">Required (min)</th>
                  <th className="table-header text-right">Gap (min)</th>
                  <th className="table-header text-right">Required FTE</th>
                  <th className="table-header">SLA Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {currentResults.map((r, i) => (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="table-cell font-medium">{r.period}</td>
                    <td className="table-cell text-right">{r.forecast_demand?.toFixed(0) ?? '—'}</td>
                    <td className="table-cell text-right">{r.available_min?.toFixed(0)}</td>
                    <td className="table-cell text-right">{r.required_min?.toFixed(0)}</td>
                    <td className={`table-cell text-right font-semibold ${r.gap < 0 ? 'text-red-600' : 'text-green-600'}`}>
                      {r.gap?.toFixed(0)}
                    </td>
                    <td className="table-cell text-right">{r.required_fte?.toFixed(1)}</td>
                    <td className="table-cell">
                      <SLABadge risk={r.sla_risk} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Bar Chart */}
          {barChart && (
            <PlotlyChart
              data={barChart.data}
              layout={barChart.layout}
              className="h-80"
            />
          )}
        </div>
      )}
    </div>
  )
}
