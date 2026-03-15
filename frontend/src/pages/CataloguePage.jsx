import React, { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import client from '../api/client'

function Modal({ title, onClose, children }) {
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl">✕</button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  )
}

function ServiceForm({ defaultValues, onSubmit, loading, error }) {
  const { register, handleSubmit, formState: { errors } } = useForm({
    defaultValues: defaultValues || {
      channels: [],
      effective_date: new Date().toISOString().split('T')[0]
    }
  })

  const channelOptions = ['Online', 'Walk-in', 'Mobile', 'Phone', 'Email']

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <div>
        <label className="label">Service Name</label>
        <input className="input-field" {...register('name', { required: true })} />
      </div>
      <div>
        <label className="label">Owner Department</label>
        <input className="input-field" {...register('owner', { required: true })} />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">SLA Hours</label>
          <input type="number" step="0.5" min="0.5" className="input-field"
            {...register('sla_hours', { required: true, valueAsNumber: true })} />
        </div>
        <div>
          <label className="label">AHT (minutes)</label>
          <input type="number" step="0.5" min="0.5" className="input-field"
            {...register('aht_minutes', { required: true, valueAsNumber: true })} />
        </div>
      </div>
      <div>
        <label className="label">Channels</label>
        <div className="grid grid-cols-3 gap-2">
          {channelOptions.map(ch => (
            <label key={ch} className="flex items-center gap-2 text-sm cursor-pointer">
              <input type="checkbox" value={ch} {...register('channels')} />
              {ch}
            </label>
          ))}
        </div>
      </div>
      <div>
        <label className="label">Effective Date</label>
        <input type="date" className="input-field"
          {...register('effective_date', { required: true })} />
      </div>
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-red-600 text-sm">
          {error}
        </div>
      )}
      <button type="submit" className="btn-primary w-full" disabled={loading}>
        {loading ? 'Saving...' : 'Save Service'}
      </button>
    </form>
  )
}

export default function CataloguePage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [filterOwner, setFilterOwner] = useState('')
  const [showAddModal, setShowAddModal] = useState(false)
  const [editService, setEditService] = useState(null)
  const [historyService, setHistoryService] = useState(null)
  const [deleteService, setDeleteService] = useState(null)
  const [formError, setFormError] = useState('')

  const { data: services = [], isLoading } = useQuery({
    queryKey: ['services', filterOwner],
    queryFn: () => {
      const params = filterOwner ? `?owner=${encodeURIComponent(filterOwner)}` : ''
      return client.get(`/catalogue/${params}`).then(r => r.data)
    }
  })

  const { data: history = [] } = useQuery({
    queryKey: ['service-history', historyService?.name],
    queryFn: () => client.get(`/catalogue/${encodeURIComponent(historyService.name)}/history`).then(r => r.data),
    enabled: !!historyService
  })

  const createMutation = useMutation({
    mutationFn: (data) => client.post('/catalogue/', data).then(r => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries(['services'])
      setShowAddModal(false)
      setFormError('')
    },
    onError: (err) => setFormError(err.response?.data?.detail || err.message)
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }) => client.put(`/catalogue/${id}`, data).then(r => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries(['services'])
      setEditService(null)
      setFormError('')
    },
    onError: (err) => setFormError(err.response?.data?.detail || err.message)
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => client.delete(`/catalogue/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries(['services'])
      setDeleteService(null)
    }
  })

  const filtered = services.filter(s =>
    s.name.toLowerCase().includes(search.toLowerCase()) ||
    s.owner.toLowerCase().includes(search.toLowerCase())
  )

  const owners = [...new Set(services.map(s => s.owner))].sort()

  return (
    <div className="p-8 space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Service Catalogue</h1>
          <p className="text-gray-500 text-sm mt-1">Manage municipality services and their parameters</p>
        </div>
        <button className="btn-primary" onClick={() => { setShowAddModal(true); setFormError('') }}>
          + Add Service
        </button>
      </div>

      {/* Filters */}
      <div className="flex gap-4">
        <input
          className="input-field max-w-xs"
          placeholder="Search services..."
          value={search}
          onChange={e => setSearch(e.target.value)}
        />
        <select
          className="input-field max-w-xs"
          value={filterOwner}
          onChange={e => setFilterOwner(e.target.value)}
        >
          <option value="">All Departments</option>
          {owners.map(o => <option key={o} value={o}>{o}</option>)}
        </select>
      </div>

      {/* Table */}
      <div className="card p-0 overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center text-gray-400">Loading services...</div>
        ) : !filtered.length ? (
          <div className="p-8 text-center text-gray-400">No services found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="table-header">Service Name</th>
                  <th className="table-header">Owner</th>
                  <th className="table-header text-right">SLA (hrs)</th>
                  <th className="table-header text-right">AHT (min)</th>
                  <th className="table-header">Channels</th>
                  <th className="table-header text-right">Version</th>
                  <th className="table-header">Effective Date</th>
                  <th className="table-header">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.map(s => (
                  <tr key={s.id} className="hover:bg-gray-50">
                    <td className="table-cell font-medium">{s.name}</td>
                    <td className="table-cell text-gray-500">{s.owner}</td>
                    <td className="table-cell text-right">{s.sla_hours}</td>
                    <td className="table-cell text-right">{s.aht_minutes}</td>
                    <td className="table-cell">
                      <div className="flex flex-wrap gap-1">
                        {(s.channels || []).map(ch => (
                          <span key={ch} className="bg-blue-50 text-blue-700 text-xs px-2 py-0.5 rounded-full">{ch}</span>
                        ))}
                      </div>
                    </td>
                    <td className="table-cell text-right text-gray-500">v{s.version}</td>
                    <td className="table-cell text-gray-500">{s.effective_date}</td>
                    <td className="table-cell">
                      <div className="flex gap-2">
                        <button
                          className="text-blue-600 hover:text-blue-800 text-xs font-medium"
                          onClick={() => { setEditService(s); setFormError('') }}
                        >
                          Edit
                        </button>
                        <button
                          className="text-gray-500 hover:text-gray-700 text-xs font-medium"
                          onClick={() => setHistoryService(s)}
                        >
                          History
                        </button>
                        <button
                          className="text-red-500 hover:text-red-700 text-xs font-medium"
                          onClick={() => setDeleteService(s)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Modal */}
      {showAddModal && (
        <Modal title="Add New Service" onClose={() => setShowAddModal(false)}>
          <ServiceForm
            onSubmit={(data) => {
              if (typeof data.channels === 'string') data.channels = [data.channels]
              data.channels = Array.isArray(data.channels) ? data.channels.filter(Boolean) : []
              createMutation.mutate(data)
            }}
            loading={createMutation.isPending}
            error={formError}
          />
        </Modal>
      )}

      {/* Edit Modal */}
      {editService && (
        <Modal title={`Edit Service — ${editService.name}`} onClose={() => setEditService(null)}>
          <ServiceForm
            defaultValues={{
              ...editService,
              effective_date: editService.effective_date
            }}
            onSubmit={(data) => {
              if (typeof data.channels === 'string') data.channels = [data.channels]
              data.channels = Array.isArray(data.channels) ? data.channels.filter(Boolean) : []
              updateMutation.mutate({ id: editService.id, data })
            }}
            loading={updateMutation.isPending}
            error={formError}
          />
        </Modal>
      )}

      {/* History Modal */}
      {historyService && (
        <Modal title={`Version History — ${historyService.name}`} onClose={() => setHistoryService(null)}>
          {!history.length ? (
            <p className="text-gray-400 text-sm">No history found.</p>
          ) : (
            <div className="space-y-3">
              {history.map((v, i) => (
                <div
                  key={i}
                  className={`p-3 rounded-lg border ${v.is_active ? 'border-blue-200 bg-blue-50' : 'border-gray-200 bg-gray-50'}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">Version {v.version}</span>
                    {v.is_active && (
                      <span className="text-xs bg-blue-200 text-blue-800 px-2 py-0.5 rounded font-medium">Active</span>
                    )}
                  </div>
                  <p className="text-xs text-gray-500 mt-1">Owner: {v.owner}</p>
                  <p className="text-xs text-gray-500">SLA: {v.sla_hours}h | AHT: {v.aht_minutes}min</p>
                  <p className="text-xs text-gray-500">Effective: {v.effective_date}</p>
                  <p className="text-xs text-gray-500">Created: {new Date(v.created_at).toLocaleDateString()}</p>
                </div>
              ))}
            </div>
          )}
        </Modal>
      )}

      {/* Delete Confirmation Modal */}
      {deleteService && (
        <Modal title="Confirm Deletion" onClose={() => setDeleteService(null)}>
          <p className="text-gray-600 text-sm mb-6">
            Are you sure you want to delete <strong>{deleteService.name}</strong>?
            This will soft-delete the service (historical data is preserved).
          </p>
          <div className="flex gap-3">
            <button
              className="btn-danger flex-1"
              onClick={() => deleteMutation.mutate(deleteService.id)}
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
            </button>
            <button className="btn-secondary flex-1" onClick={() => setDeleteService(null)}>
              Cancel
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}
