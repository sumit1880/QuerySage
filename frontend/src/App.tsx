import { useEffect, useState } from 'react'
import { getHealth, type HealthResponse } from './api'

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getHealth()
      .then((data) => setHealth(data))
      .catch((err: Error) => setError(err.message))
  }, [])

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
      <h1 className="text-3xl font-bold text-slate-800 mb-4">QuerySage</h1>
      {error && (
        <div className="text-red-600 font-mono text-sm">
          Backend error: {error}
        </div>
      )}
      {health && (
        <div className="bg-white border border-slate-200 rounded p-4 shadow-sm font-mono text-sm">
          <div>Backend: {health.status}</div>
          <div>Database: {health.database}</div>
        </div>
      )}
      {!health && !error && (
        <div className="text-slate-500 font-mono text-sm">Loading health...</div>
      )}
    </div>
  )
}
