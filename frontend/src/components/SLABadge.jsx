import React from 'react'

const RISK_STYLES = {
  Overloaded: 'bg-red-100 text-red-700 border border-red-300',
  'At Risk':  'bg-yellow-100 text-yellow-700 border border-yellow-300',
  OK:         'bg-green-100 text-green-700 border border-green-300',
}

const RISK_ICONS = {
  Overloaded: '🔴',
  'At Risk':  '🟡',
  OK:         '🟢',
}

export default function SLABadge({ risk }) {
  const style = RISK_STYLES[risk] || 'bg-gray-100 text-gray-600 border border-gray-300'
  const icon = RISK_ICONS[risk] || '⚪'

  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium ${style}`}>
      <span>{icon}</span>
      {risk || 'Unknown'}
    </span>
  )
}
