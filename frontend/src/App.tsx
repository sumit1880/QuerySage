import { useEffect, useState } from 'react'
import {
  analyzeQuery,
  benchmarkQuery,
  formatApiError,
  getExamples,
  getHealth,
  getModelMetrics,
} from './api'
import { BenchmarkComparison } from './components/BenchmarkComparison'
import { ModelInfo } from './components/ModelInfo'
import { PlanAnalysis } from './components/PlanAnalysis'
import { PredictionSummary } from './components/PredictionSummary'
import { QueryEditor } from './components/QueryEditor'
import { Recommendations } from './components/Recommendations'
import type {
  AnalyzeResponse,
  BenchmarkResponse,
  ExampleItem,
  HealthResponse,
  ModelMetricsResponse,
} from './types'

const DEFAULT_SQL = 'SELECT * FROM orders WHERE customer_id = 150'

function StatusPill({ label, value }: { label: string; value: string }) {
  const ok = value === 'ok'
  return (
    <span
      className={`inline-flex items-center gap-1.5 text-xs font-mono px-2.5 py-1 rounded-full border ${
        ok
          ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
          : 'bg-amber-50 text-amber-800 border-amber-200'
      }`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-emerald-600' : 'bg-amber-600'}`}
      />
      {label}: {value}
    </span>
  )
}

export default function App() {
  const [sql, setSql] = useState<string>(DEFAULT_SQL)
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [examples, setExamples] = useState<ExampleItem[]>([])
  const [examplesLoading, setExamplesLoading] = useState<boolean>(true)
  const [metrics, setMetrics] = useState<ModelMetricsResponse | null>(null)
  const [metricsLoading, setMetricsLoading] = useState<boolean>(true)

  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null)
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null)
  const [analyzedSql, setAnalyzedSql] = useState<string | null>(null)

  const [analyzing, setAnalyzing] = useState<boolean>(false)
  const [benchmarking, setBenchmarking] = useState<boolean>(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch((err) => setErrorMsg(formatApiError(err)))

    getExamples()
      .then(setExamples)
      .catch((err) => setErrorMsg((prev) => prev ?? formatApiError(err)))
      .finally(() => setExamplesLoading(false))

    getModelMetrics()
      .then(setMetrics)
      .catch((err) => setErrorMsg((prev) => prev ?? formatApiError(err)))
      .finally(() => setMetricsLoading(false))
  }, [])

  function handleSqlChange(nextSql: string) {
    setSql(nextSql)
    if (analyzedSql !== null && nextSql !== analyzedSql) {
      setAnalysis(null)
      setBenchmark(null)
      setAnalyzedSql(null)
    }
  }

  async function handleAnalyze() {
    setErrorMsg(null)
    setAnalyzing(true)
    setBenchmark(null)
    try {
      const result = await analyzeQuery(sql)
      setAnalysis(result)
      setAnalyzedSql(sql)
    } catch (err) {
      setAnalysis(null)
      setAnalyzedSql(null)
      setErrorMsg(formatApiError(err))
    } finally {
      setAnalyzing(false)
    }
  }

  async function handleBenchmark() {
    if (!analysis || analyzedSql !== sql) return
    setErrorMsg(null)
    setBenchmarking(true)
    try {
      const result = await benchmarkQuery(sql)
      setBenchmark(result)
    } catch (err) {
      setErrorMsg(formatApiError(err))
    } finally {
      setBenchmarking(false)
    }
  }

  const canBenchmark = Boolean(analysis && analyzedSql === sql && !analyzing)

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              QuerySage - SQL Performance Advisor
            </h1>
            <p className="text-xs text-slate-500">
              PostgreSQL execution plan inspection, rule-based indexing advice, and runtime estimation
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {health ? (
              <>
                <StatusPill label="backend" value={health.status} />
                <StatusPill label="database" value={health.database} />
                <StatusPill label="model" value={health.model} />
              </>
            ) : (
              <span className="text-xs font-mono text-slate-500">Checking status...</span>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {errorMsg && (
          <div
            role="alert"
            className="bg-red-50 border border-red-300 text-red-900 rounded-lg px-4 py-3 flex items-start justify-between gap-4 text-sm"
          >
            <div>
              <span className="font-semibold">Error: </span>
              {errorMsg}
            </div>
            <button
              type="button"
              onClick={() => setErrorMsg(null)}
              className="text-xs font-semibold text-red-700 hover:text-red-900 shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        <QueryEditor
          sql={sql}
          onSqlChange={handleSqlChange}
          onAnalyze={handleAnalyze}
          analyzing={analyzing}
          examples={examples}
          examplesLoading={examplesLoading}
        />

        {analyzing && (
          <div className="bg-white border border-slate-200 rounded-lg p-5 text-sm text-slate-600 shadow-sm">
            Running SQL validation and PostgreSQL EXPLAIN...
          </div>
        )}

        {analysis && !analyzing && (
          <>
            <PredictionSummary analysis={analysis} />
            <Recommendations
              recommendations={analysis.recommendations ?? []}
              runtimeRecommendations={benchmark?.runtime_recommendations ?? []}
            />
            <BenchmarkComparison
              canBenchmark={canBenchmark}
              benchmarking={benchmarking}
              benchmark={benchmark}
              onRunBenchmark={handleBenchmark}
            />
            <PlanAnalysis
              features={analysis.features ?? {}}
              plan={benchmark?.actual_plan ?? analysis.plan}
            />
          </>
        )}

        <ModelInfo metrics={metrics} loading={metricsLoading} />
      </main>
    </div>
  )
}
