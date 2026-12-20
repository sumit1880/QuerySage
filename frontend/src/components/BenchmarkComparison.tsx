import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { BenchmarkResponse } from '../types'

interface BenchmarkComparisonProps {
  canBenchmark: boolean
  benchmarking: boolean
  benchmark: BenchmarkResponse | null
  onRunBenchmark: () => void
}

export function BenchmarkComparison({
  canBenchmark,
  benchmarking,
  benchmark,
  onRunBenchmark,
}: BenchmarkComparisonProps) {
  const within2x =
    benchmark !== null && benchmark.ratio >= 0.5 && benchmark.ratio <= 2.0

  const chartData = benchmark
    ? [
        { name: 'Predicted', ms: benchmark.predicted_time_ms },
        { name: 'Actual (median)', ms: benchmark.actual_time_ms },
      ]
    : []

  const signedError = benchmark
    ? `${benchmark.prediction_error_ms >= 0 ? '+' : ''}${benchmark.prediction_error_ms.toFixed(2)} ms`
    : ''

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Benchmark Comparison
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Runs the query 4 times in PostgreSQL (1 warm-up + 3 measured EXPLAIN ANALYZE runs, 15 s timeout).
          </p>
        </div>

        <button
          type="button"
          onClick={onRunBenchmark}
          disabled={!canBenchmark || benchmarking}
          className="px-4 py-2 text-sm font-medium rounded-md bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer shrink-0"
        >
          {benchmarking ? 'Running benchmark...' : 'Run benchmark'}
        </button>
      </div>

      {!canBenchmark && !benchmark && (
        <p className="text-xs text-slate-500">
          Run Analyze on the current SQL query first to enable benchmarking.
        </p>
      )}

      {benchmarking && (
        <div className="text-sm text-slate-600 bg-slate-50 border border-slate-200 rounded-md p-4">
          Executing warm-up and 3 measured EXPLAIN ANALYZE runs...
        </div>
      )}

      {benchmark && !benchmarking && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`text-xs font-semibold px-2.5 py-1 rounded border ${
                  within2x
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                    : 'bg-amber-50 text-amber-800 border-amber-200'
                }`}
              >
                {within2x ? 'within 2x' : 'off by more than 2x'}
              </span>
              <span className="text-xs font-mono text-slate-600">
                ratio={benchmark.ratio.toFixed(3)}x
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="bg-slate-50 border border-slate-200 rounded p-3">
                <div className="text-xs text-slate-500">Predicted Time</div>
                <div className="font-mono font-semibold text-slate-900 mt-0.5">
                  {benchmark.predicted_time_ms.toFixed(2)} ms
                </div>
              </div>
              <div className="bg-slate-50 border border-slate-200 rounded p-3">
                <div className="text-xs text-slate-500">Actual Median Time</div>
                <div className="font-mono font-semibold text-slate-900 mt-0.5">
                  {benchmark.actual_time_ms.toFixed(3)} ms
                </div>
              </div>
              <div className="bg-slate-50 border border-slate-200 rounded p-3">
                <div className="text-xs text-slate-500">Signed Error</div>
                <div className="font-mono font-semibold text-slate-900 mt-0.5">
                  {signedError}
                </div>
              </div>
              <div className="bg-slate-50 border border-slate-200 rounded p-3">
                <div className="text-xs text-slate-500">Error Percent</div>
                <div className="font-mono font-semibold text-slate-900 mt-0.5">
                  {benchmark.error_pct.toFixed(2)}%
                </div>
              </div>
            </div>

            <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs bg-slate-50 border border-slate-200 rounded p-3">
              <div>
                <dt className="text-slate-500">Measured runs (ms)</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.run_times_ms.map((t) => t.toFixed(3)).join(', ')}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Warm-up (ms)</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.warmup_time_ms.toFixed(3)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Planning time (ms)</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.planning_time_ms ?? '-'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Actual rows</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.actual_rows?.toLocaleString() ?? '-'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Shared hit blocks</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.shared_hit_blocks?.toLocaleString() ?? '-'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Shared read blocks</dt>
                <dd className="font-mono text-slate-800">
                  {benchmark.shared_read_blocks?.toLocaleString() ?? '-'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-md p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">
              Predicted vs Actual (ms)
            </h3>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(v) => [`${Number(v).toFixed(2)} ms`, 'Time']} />
                  <Bar dataKey="ms" fill="#1e293b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
