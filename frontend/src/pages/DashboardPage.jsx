import React from 'react'
import { useQuery } from '@tanstack/react-query'
import client from '../api/client'
import SLABadge from '../components/SLABadge'
import PlotlyChart from '../components/PlotlyChart'

function StatCard({ label, value, color, icon }) {
  return (
    <div className="card flex items-center gap-4">
      <div className={`w-12 h-12 rounded-xl flex items-center justify-center text-2xl ${color}`}>
        {icon}
      </div>
      <div>
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-3xl font-bold text-gray-900">{value}</p>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { data: summary, isLoading: summaryLoading, error: summaryError } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: () => client.get('/dashboard/summary').then(r => r.data),
  })

  const { data: recommendations, isLoading: recsLoading } = useQuery({
    queryKey: ['dashboard-recommendations'],
    queryFn: () => client.get('/dashboard/recommendations').then(r => r.data),
  })

  const { data: heatmap } = useQuery({
    queryKey: ['dashboard-heatmap'],
    queryFn: () => client.get('/dashboard/heatmap').then(r => r.data),
  })

  if (summaryLoading) {
    return (
      <div className="p-8 flex items-center justify-center h-full">
        <div className="text-center">
          <div className="animate-spin text-4xl mb-3">⚙️</div>
          <p className="text-gray-500">Loading dashboard...</p>
        </div>
      </div>
    )
  }

  if (summaryError) {
    return (
      <div className="p-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-600">
          Failed to load dashboard. {summaryError.response?.data?.detail || summaryError.message}
        </div>
      </div>
    )
  }

  return (
    <div className="p-8 space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 text-sm mt-1">Overview of demand, capacity and service performance</p>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Total Services"
          value={summary?.total_services ?? 0}
          icon="📋"
          color="bg-blue-50"
        />
        <StatCard
          label="Overloaded"
          value={summary?.overloaded_count ?? 0}
          icon="🔴"
          color="bg-red-50"
        />
        <StatCard
          label="At Risk"
          value={summary?.at_risk_count ?? 0}
          icon="🟡"
          color="bg-yellow-50"
        />
        <StatCard
          label="OK"
          value={summary?.ok_count ?? 0}
          icon="🟢"
          color="bg-green-50"
        />
      </div>

      {/* Ranked Services Table */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Services Ranked by Capacity Gap
        </h2>
        {!summary?.ranked_services?.length ? (
          <div className="text-center py-8 text-gray-400">
            <p className="text-lg mb-2">No capacity results yet</p>
            <p className="text-sm">Run forecasting and capacity computation to see results here.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="table-header">Service</th>
                  <th className="table-header">Period</th>
                  <th className="table-header text-right">Available (min)</th>
                  <th className="table-header text-right">Required (min)</th>
                  <th className="table-header text-right">Gap (min)</th>
                  <th className="table-header text-right">Required FTE</th>
                  <th className="table-header">Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {summary.ranked_services.map((row, i) => (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="table-cell font-medium">{row.service_name}</td>
                    <td className="table-cell text-gray-500">{row.period}</td>
                    <td className="table-cell text-right">{row.available_min?.toFixed(0)}</td>
                    <td className="table-cell text-right">{row.required_min?.toFixed(0)}</td>
                    <td className={`table-cell text-right font-semibold ${row.gap < 0 ? 'text-red-600' : 'text-green-600'}`}>
                      {row.gap?.toFixed(0)}
                    </td>
                    <td className="table-cell text-right">{row.required_fte?.toFixed(1)}</td>
                    <td className="table-cell">
                      <SLABadge risk={row.sla_risk} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Recommendations */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Recommendations
          {recommendations?.total > 0 && (
            <span className="ml-2 bg-orange-100 text-orange-700 text-xs font-medium px-2 py-0.5 rounded-full">
              {recommendations.total}
            </span>
          )}
        </h2>
        {recsLoading ? (
          <p className="text-gray-400 text-sm">Loading recommendations...</p>
        ) : !recommendations?.recommendations?.length ? (
          <div className="text-center py-8 text-gray-400">
            <p className="text-lg mb-1">No recommendations</p>
            <p className="text-sm">All services appear to be within capacity limits.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {recommendations.recommendations.map((rec, i) => (
              <div
                key={i}
                className={`flex gap-3 p-4 rounded-lg border ${
                  rec.severity === 'critical'
                    ? 'bg-red-50 border-red-200'
                    : 'bg-yellow-50 border-yellow-200'
                }`}
              >
                <span className="text-lg shrink-0">
                  {rec.severity === 'critical' ? '🚨' : '⚠️'}
                </span>
                <div>
                  <p className={`text-sm font-medium ${rec.severity === 'critical' ? 'text-red-800' : 'text-yellow-800'}`}>
                    {rec.message}
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5 capitalize">{rec.type}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Heatmap */}
      {heatmap && heatmap.data?.length > 0 && (
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Capacity Gap Heatmap</h2>
          <PlotlyChart
            data={heatmap.data}
            layout={{ ...heatmap.layout, height: 400 }}
            className="h-96"
          />
        </div>
      )}
    </div>
  )
}
